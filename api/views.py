import time
from datetime import date, datetime, timezone as dt_timezone
from pathlib import Path
from typing import Literal
from uuid import UUID

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django.db.models import Q
from drf_spectacular.utils import extend_schema
from pydantic import BaseModel, ValidationError as PydanticValidationError
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .exceptions import axes_lockout_response
from .models import (
    BodyMeasurement,
    CardioRecord,
    DailyStepLog,
    FoodCatalogItem,
    NutritionHydrationRecord,
    Profile,
    StrengthRoutine,
    StrengthWorkout,
)
from .permissions import IsOwnerOrAdmin
from .serializers import (
    BodyMeasurementSerializer,
    CardioRecordSerializer,
    DailyStepLogSerializer,
    FoodCatalogSerializer,
    LoginSerializer,
    NutritionHydrationSerializer,
    ProfileSerializer,
    RefreshInputSerializer,
    RegisterSerializer,
    StrengthRoutineSerializer,
    StrengthWorkoutSerializer,
)

User = get_user_model()
MAX_PHOTO_BYTES = 5 * 1024 * 1024

ACTIVITY_MULTIPLIERS = {
    'sedentary': 1.2,
    'light': 1.375,
    'moderate': 1.55,
    'active': 1.725,
    'athlete': 1.9,
}

RECORD_CONFIG = {
    'strength_routines': (StrengthRoutine, StrengthRoutineSerializer, 'name'),
    'strength_workouts': (StrengthWorkout, StrengthWorkoutSerializer, 'routine_name'),
    'cardio_records': (CardioRecord, CardioRecordSerializer, 'activity_name'),
    'nutrition_hydration_records': (NutritionHydrationRecord, NutritionHydrationSerializer, 'title'),
    'daily_step_logs': (DailyStepLog, DailyStepLogSerializer, None),
    'food_catalog': (FoodCatalogItem, FoodCatalogSerializer, 'name'),
}


class FoodPhotoAnalysisSchema(BaseModel):
    is_food: bool
    dish_name: str
    estimated_portion: str
    calories: int
    protein_g: float
    carbs_g: float
    fat_g: float
    suggested_meal_time: Literal['Desayuno', 'Almuerzo', 'Cena', 'Snack', 'Hidratación']
    ingredients: list[str]
    confidence: Literal['alta', 'media', 'baja']
    notes: str


def _user_payload(user):
    profile = Profile.objects.filter(user=user).first()
    name = (profile.full_name if profile else None) or user.first_name or user.email.split('@')[0]
    return {
        'id': str(user.id),
        'email': user.email,
        'name': name,
    }


def _detect_image(raw_bytes: bytes):
    if raw_bytes.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg', 'jpg'
    if raw_bytes.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png', 'png'
    if len(raw_bytes) >= 12 and raw_bytes[:4] == b'RIFF' and raw_bytes[8:12] == b'WEBP':
        return 'image/webp', 'webp'
    return None


def _compute_metrics(profile: Profile, latest, previous):
    weight_kg = float(latest.weight_kg) if latest else None
    prev_weight_kg = float(previous.weight_kg) if previous else None
    height_cm = float(profile.height_cm) if profile.height_cm else None
    target_weight_kg = float(profile.target_weight_kg) if profile.target_weight_kg else None

    age = None
    if profile.birth_date:
        today = date.today()
        born = profile.birth_date
        age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))

    bmi = None
    if weight_kg and height_cm and height_cm > 0:
        height_m = height_cm / 100.0
        value = round(weight_kg / (height_m * height_m), 1)
        if value < 18.5:
            label = 'Bajo peso'
        elif value < 25:
            label = 'Normal'
        elif value < 30:
            label = 'Sobrepeso'
        else:
            label = 'Obesidad'
        bmi = {'value': value, 'label': label}

    weight_delta_kg = round(weight_kg - prev_weight_kg, 2) if weight_kg is not None and prev_weight_kg is not None else None
    distance_to_goal_kg = round(weight_kg - target_weight_kg, 2) if weight_kg is not None and target_weight_kg is not None else None

    bmr = None
    tdee = None
    if weight_kg and height_cm and age is not None and profile.sex in ('male', 'female'):
        offset = 5 if profile.sex == 'male' else -161
        bmr_val = (10 * weight_kg) + (6.25 * height_cm) - (5 * age) + offset
        bmr = round(bmr_val)
        tdee = round(bmr_val * ACTIVITY_MULTIPLIERS.get(profile.activity_level or 'moderate', 1.55))

    return {
        'age': age,
        'bmi': bmi,
        'weight_delta_kg': weight_delta_kg,
        'distance_to_goal_kg': distance_to_goal_kg,
        'bmr': bmr,
        'tdee': tdee,
    }


def _parse_uuid(value: str):
    try:
        return UUID(str(value))
    except ValueError:
        return None


class HealthView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: dict})
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
            return Response({'success': True, 'message': 'Backend de FitYav funcionando correctamente'})
        except Exception:
            return Response({'success': False, 'message': 'Error de conexión con la base de datos'}, status=503)


class RegisterView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=RegisterSerializer, responses={201: dict})
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        name = serializer.validated_data['name']
        email = serializer.validated_data['email']
        password = serializer.validated_data['password']

        user = User.objects.create_user(username=email, email=email, password=password, first_name=name)
        group, _ = Group.objects.get_or_create(name='usuario')
        user.groups.add(group)
        Profile.objects.create(user=user, full_name=name)

        return Response(
            {
                'success': True,
                'message': 'Cuenta creada correctamente. Ya puedes iniciar sesión.',
                'user': _user_payload(user),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    @extend_schema(request=LoginSerializer, responses={200: dict})
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']
        password = serializer.validated_data['password']

        user = authenticate(request=request, username=email, password=password)
        if getattr(request, 'axes_locked_out', False):
            return axes_lockout_response(request)

        if user is None:
            return Response(
                {'success': False, 'message': 'Correo o contraseña incorrectos.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        refresh = RefreshToken.for_user(user)
        access_str = str(refresh.access_token)
        refresh_str = str(refresh)

        return Response(
            {
                'success': True,
                'message': 'Inicio de sesión exitoso',
                'access_token': access_str,
                'refresh_token': refresh_str,
                'access': access_str,
                'refresh': refresh_str,
                'user': _user_payload(user),
            },
            status=status.HTTP_200_OK,
        )


class RefreshView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=RefreshInputSerializer, responses={200: dict})
    def post(self, request):
        input_ser = RefreshInputSerializer(data=request.data)
        input_ser.is_valid(raise_exception=True)

        raw_refresh = input_ser.validated_data['token']
        try:
            old_refresh = RefreshToken(raw_refresh)
            user_id = old_refresh.get('user_id')
            user = User.objects.get(pk=user_id)
        except (TokenError, User.DoesNotExist):
            return Response({'success': False, 'message': 'Sesión inválida o expirada.'}, status=401)

        token_ser = TokenRefreshSerializer(data={'refresh': raw_refresh})
        try:
            token_ser.is_valid(raise_exception=True)
        except TokenError:
            return Response({'success': False, 'message': 'Sesión inválida o expirada.'}, status=401)

        access_str = token_ser.validated_data['access']
        refresh_str = token_ser.validated_data.get('refresh', raw_refresh)

        return Response(
            {
                'success': True,
                'access_token': access_str,
                'refresh_token': refresh_str,
                'access': access_str,
                'refresh': refresh_str,
                'user': _user_payload(user),
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=RefreshInputSerializer, responses={200: dict})
    def post(self, request):
        raw_refresh = request.data.get('refresh_token') or request.data.get('refresh')
        if raw_refresh:
            try:
                token = RefreshToken(str(raw_refresh).strip())
                token.blacklist()
            except TokenError:
                pass
        return Response({'success': True, 'message': 'Sesión cerrada correctamente.'})


class DashboardView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: dict})
    def get(self, request):
        raw_date = request.query_params.get('date')
        if raw_date:
            try:
                target_date = date.fromisoformat(raw_date)
            except ValueError:
                return Response({'success': False, 'message': 'El parámetro date debe tener formato YYYY-MM-DD.'}, status=400)
        else:
            target_date = datetime.now(dt_timezone.utc).date()

        user = request.user
        routines = StrengthRoutineSerializer(StrengthRoutine.objects.filter(user=user)[:200], many=True).data
        workouts = StrengthWorkoutSerializer(StrengthWorkout.objects.filter(user=user)[:200], many=True).data
        cardio = CardioRecordSerializer(CardioRecord.objects.filter(user=user)[:200], many=True).data
        wellness = NutritionHydrationSerializer(NutritionHydrationRecord.objects.filter(user=user)[:300], many=True).data
        step_obj = DailyStepLog.objects.filter(user=user, step_date=target_date).first()

        return Response(
            {
                'success': True,
                'data': {
                    'strength_routines': routines,
                    'strength_workouts': workouts,
                    'cardio_records': cardio,
                    'nutrition_hydration_records': wellness,
                    'daily_step_log': DailyStepLogSerializer(step_obj).data if step_obj else None,
                },
            }
        )


class AnalyzeFoodPhotoView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(responses={200: dict})
    def post(self, request):
        api_key = (settings.GEMINI_API_KEY or '').strip()
        if not api_key:
            return Response({'success': False, 'message': 'Falta configurar GEMINI_API_KEY en el servidor.'}, status=503)

        photo = request.FILES.get('photo') or request.FILES.get('image')
        if not photo:
            return Response({'success': False, 'message': 'Adjunta una imagen en el campo "photo".'}, status=400)

        raw_bytes = photo.read(MAX_PHOTO_BYTES + 1)
        if not raw_bytes:
            return Response({'success': False, 'message': 'La imagen está vacía.'}, status=400)
        if len(raw_bytes) > MAX_PHOTO_BYTES:
            return Response({'success': False, 'message': 'La imagen supera el límite de 5 MB.'}, status=413)

        detected = _detect_image(raw_bytes)
        if not detected:
            return Response({'success': False, 'message': 'Formato no válido. Usa JPG, PNG o WebP.'}, status=400)

        mime_type, _ = detected
        try:
            from google import genai
            from google.genai import types
        except ImportError:
            return Response({'success': False, 'message': 'Falta google-genai en el backend.'}, status=503)

        prompt = (
            'Analiza la imagen y estima la información nutricional en español. '
            'Si no muestra comida ni bebida calórica, devuelve is_food=false y valores numéricos en 0. '
            'Reconoce platos ecuatorianos si aplica.'
        )

        try:
            client = genai.Client(api_key=api_key)
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=[prompt, types.Part.from_bytes(data=raw_bytes, mime_type=mime_type)],
                config=types.GenerateContentConfig(
                    response_mime_type='application/json',
                    response_schema=FoodPhotoAnalysisSchema,
                ),
            )
            parsed = getattr(response, 'parsed', None)
            if isinstance(parsed, FoodPhotoAnalysisSchema):
                analysis = parsed
            else:
                analysis = FoodPhotoAnalysisSchema.model_validate_json(response.text)
        except PydanticValidationError:
            return Response({'success': False, 'message': 'La IA devolvió un formato inesperado.'}, status=502)
        except Exception:
            return Response({'success': False, 'message': 'No se pudo analizar la foto con IA.'}, status=502)

        if not analysis.is_food:
            return Response({'success': False, 'message': analysis.notes or 'No se detectó comida en la imagen.'}, status=422)

        return Response({'success': True, 'data': analysis.model_dump(mode='json')})


class RecordListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, tabla):
        config = RECORD_CONFIG.get(tabla)
        if not config:
            return Response({'success': False, 'message': 'Tabla no permitida.'}, status=404)

        model, serializer_cls, search_field = config
        if tabla == 'food_catalog':
            qs = model.objects.filter(Q(user=request.user) | Q(is_custom=False, user__isnull=True))
        else:
            qs = model.objects.filter(user=request.user)

        search_term = (request.query_params.get('search') or request.query_params.get('q') or '').strip()
        if search_term and search_field:
            qs = qs.filter(**{f'{search_field}__icontains': search_term})

        category = (request.query_params.get('category') or '').strip()
        if tabla == 'food_catalog' and category:
            qs = qs.filter(category=category)

        raw_date = request.query_params.get('date')
        if raw_date and tabla == 'daily_step_logs':
            try:
                qs = qs.filter(step_date=date.fromisoformat(raw_date))
            except ValueError:
                return Response({'success': False, 'message': 'El parámetro date debe tener formato YYYY-MM-DD.'}, status=400)

        try:
            limit = min(max(int(request.query_params.get('limit', 200)), 1), 500)
            offset = max(int(request.query_params.get('offset', 0)), 0)
        except ValueError:
            return Response({'success': False, 'message': 'limit y offset deben ser numéricos.'}, status=400)

        items = qs[offset:offset + limit]
        return Response({'success': True, 'data': serializer_cls(items, many=True).data})

    def post(self, request, tabla):
        config = RECORD_CONFIG.get(tabla)
        if not config:
            return Response({'success': False, 'message': 'Tabla no permitida.'}, status=404)

        model, serializer_cls, _ = config
        serializer = serializer_cls(data=request.data)
        serializer.is_valid(raise_exception=True)

        if tabla == 'daily_step_logs':
            obj, _ = model.objects.update_or_create(
                user=request.user,
                step_date=serializer.validated_data['step_date'],
                defaults={
                    'steps': serializer.validated_data['steps'],
                    'goal': serializer.validated_data.get('goal', 8000),
                },
            )
            return Response(
                {
                    'success': True,
                    'message': 'Pasos sincronizados correctamente',
                    'data': serializer_cls(obj).data,
                },
                status=status.HTTP_200_OK,
            )

        extra = {'is_custom': True} if tabla == 'food_catalog' else {}
        obj = serializer.save(user=request.user, **extra)
        return Response(
            {
                'success': True,
                'message': 'Registro creado correctamente',
                'data': serializer_cls(obj).data,
            },
            status=status.HTTP_201_CREATED,
        )


class RecordDetailView(APIView):
    permission_classes = [IsAuthenticated, IsOwnerOrAdmin]

    def _get_object(self, request, tabla, record_id):
        config = RECORD_CONFIG.get(tabla)
        if not config:
            return None, None, Response({'success': False, 'message': 'Tabla no permitida.'}, status=404)

        parsed_id = _parse_uuid(record_id)
        if not parsed_id:
            return None, None, Response({'success': False, 'message': 'Identificador inválido.'}, status=400)

        model, serializer_cls, _ = config
        obj = model.objects.filter(pk=parsed_id).first()
        if not obj:
            return None, None, Response({'success': False, 'message': 'Registro no encontrado.'}, status=404)

        try:
            self.check_object_permissions(request, obj)
        except PermissionDenied:
            return None, None, Response({'success': False, 'message': 'No tienes permisos sobre este registro.'}, status=403)

        return obj, serializer_cls, None

    def get(self, request, tabla, record_id):
        obj, serializer_cls, error = self._get_object(request, tabla, record_id)
        if error:
            return error
        return Response({'success': True, 'data': serializer_cls(obj).data})

    def put(self, request, tabla, record_id):
        obj, serializer_cls, error = self._get_object(request, tabla, record_id)
        if error:
            return error
        serializer = serializer_cls(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return Response({'success': True, 'message': 'Registro actualizado correctamente', 'data': serializer_cls(updated).data})

    def patch(self, request, tabla, record_id):
        return self.put(request, tabla, record_id)

    def delete(self, request, tabla, record_id):
        obj, _, error = self._get_object(request, tabla, record_id)
        if error:
            return error
        obj.delete()
        return Response({'success': True, 'message': 'Registro eliminado correctamente'})


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]

    def get(self, request):
        profile, _ = Profile.objects.get_or_create(
            user=request.user,
            defaults={'full_name': request.user.first_name or request.user.email.split('@')[0]},
        )
        rows = list(BodyMeasurement.objects.filter(user=request.user)[:2])
        latest = rows[0] if len(rows) >= 1 else None
        previous = rows[1] if len(rows) >= 2 else None

        return Response(
            {
                'success': True,
                'data': {
                    'email': request.user.email,
                    'profile': ProfileSerializer(profile).data,
                    'latest_measurement': BodyMeasurementSerializer(latest).data if latest else None,
                    'metrics': _compute_metrics(profile, latest, previous),
                },
            }
        )

    def put(self, request):
        profile, _ = Profile.objects.get_or_create(user=request.user)
        serializer = ProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        saved = serializer.save()
        return Response({'success': True, 'message': 'Perfil actualizado', 'data': ProfileSerializer(saved).data})


class MeasurementListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            limit = min(max(int(request.query_params.get('limit', 30)), 1), 100)
        except ValueError:
            limit = 30
        rows = BodyMeasurement.objects.filter(user=request.user)[:limit]
        return Response({'success': True, 'data': BodyMeasurementSerializer(rows, many=True).data})

    def post(self, request):
        serializer = BodyMeasurementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save(user=request.user)
        return Response(
            {'success': True, 'message': 'Medición registrada', 'data': BodyMeasurementSerializer(obj).data},
            status=status.HTTP_201_CREATED,
        )


class MeasurementDetailView(APIView):
    permission_classes = [IsAuthenticated, IsOwnerOrAdmin]

    def delete(self, request, measurement_id):
        parsed_id = _parse_uuid(measurement_id)
        if not parsed_id:
            return Response({'success': False, 'message': 'Identificador inválido.'}, status=400)
        obj = BodyMeasurement.objects.filter(pk=parsed_id).first()
        if not obj:
            return Response({'success': False, 'message': 'Medición no encontrada.'}, status=404)
        try:
            self.check_object_permissions(request, obj)
        except PermissionDenied:
            return Response({'success': False, 'message': 'No tienes permisos sobre esta medición.'}, status=403)
        obj.delete()
        return Response({'success': True, 'message': 'Medición eliminada.'})


class AvatarView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        file = request.FILES.get('avatar')
        if not file:
            return Response({'success': False, 'message': 'Selecciona una imagen para subir.'}, status=400)
        raw_bytes = file.read(MAX_PHOTO_BYTES + 1)
        if not raw_bytes:
            return Response({'success': False, 'message': 'El archivo está vacío.'}, status=400)
        if len(raw_bytes) > MAX_PHOTO_BYTES:
            return Response({'success': False, 'message': 'La imagen supera los 5 MB.'}, status=413)
        detected = _detect_image(raw_bytes)
        if not detected:
            return Response({'success': False, 'message': 'Formato inválido. Usa JPG, PNG o WebP.'}, status=400)

        _, ext = detected
        profile, _ = Profile.objects.get_or_create(user=request.user)
        media_dir = Path(settings.MEDIA_ROOT) / 'avatars' / str(request.user.id)
        media_dir.mkdir(parents=True, exist_ok=True)

        if profile.avatar_path:
            old_file = Path(settings.MEDIA_ROOT) / profile.avatar_path
            if old_file.exists():
                old_file.unlink(missing_ok=True)

        filename = f'avatar_{int(time.time() * 1000)}.{ext}'
        rel_path = f'avatars/{request.user.id}/{filename}'
        (media_dir / filename).write_bytes(raw_bytes)

        public_url = request.build_absolute_uri(f'{settings.MEDIA_URL}{rel_path}')
        profile.avatar_path = rel_path
        profile.avatar_url = public_url
        profile.save(update_fields=['avatar_path', 'avatar_url', 'updated_at'])

        return Response({'success': True, 'message': 'Foto de perfil actualizada', 'data': {'avatar_url': public_url}})

    def delete(self, request):
        profile, _ = Profile.objects.get_or_create(user=request.user)
        if profile.avatar_path:
            old_file = Path(settings.MEDIA_ROOT) / profile.avatar_path
            if old_file.exists():
                old_file.unlink(missing_ok=True)
        profile.avatar_path = None
        profile.avatar_url = None
        profile.save(update_fields=['avatar_path', 'avatar_url', 'updated_at'])
        return Response({'success': True, 'message': 'Foto de perfil eliminada', 'data': {'avatar_url': None}})