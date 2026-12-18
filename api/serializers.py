import re
from datetime import date
from django.contrib.auth import get_user_model
from rest_framework import serializers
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

User = get_user_model()
USERNAME_PATTERN = re.compile(r'^[a-z0-9_.]{3,30}$')
MEAL_TIMES = ['Desayuno', 'Almuerzo', 'Cena', 'Snack', 'Hidratación']


class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField(min_length=2, max_length=120, trim_whitespace=True)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(min_length=8, max_length=128, write_only=True)

    def validate_email(self, value):
        clean = value.strip().lower()
        if User.objects.filter(email=clean).exists() or User.objects.filter(username=clean).exists():
            raise serializers.ValidationError('Este correo ya está registrado.')
        return clean


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(min_length=1, max_length=128, write_only=True)

    def validate_email(self, value):
        return value.strip().lower()


class RefreshInputSerializer(serializers.Serializer):
    refresh_token = serializers.CharField(required=False, allow_blank=False)
    refresh = serializers.CharField(required=False, allow_blank=False)

    def validate(self, attrs):
        token = attrs.get('refresh_token') or attrs.get('refresh')
        if not token:
            raise serializers.ValidationError({'refresh_token': 'Refresh token requerido.'})
        attrs['token'] = token.strip()
        return attrs


class ProfileSerializer(serializers.ModelSerializer):
    id = serializers.SerializerMethodField()
    sex = serializers.ChoiceField(choices=['male', 'female', 'other'], required=False, allow_null=True)
    activity_level = serializers.ChoiceField(choices=['sedentary', 'light', 'moderate', 'active', 'athlete'], required=False)
    goal = serializers.ChoiceField(choices=['lose_fat', 'maintain', 'gain_muscle', 'endurance'], required=False)
    weight_unit = serializers.ChoiceField(choices=['kg', 'lb'], required=False)
    height_cm = serializers.FloatField(min_value=80, max_value=250, required=False, allow_null=True)
    target_weight_kg = serializers.FloatField(min_value=25, max_value=350, required=False, allow_null=True)
    daily_step_goal = serializers.IntegerField(min_value=1000, max_value=100000, required=False)
    daily_water_goal_ml = serializers.IntegerField(min_value=500, max_value=15000, required=False)
    daily_active_minutes_goal = serializers.IntegerField(min_value=5, max_value=480, required=False)

    class Meta:
        model = Profile
        fields = [
            'id', 'full_name', 'username', 'bio', 'birth_date', 'sex',
            'height_cm', 'target_weight_kg', 'activity_level', 'goal',
            'weight_unit', 'daily_step_goal', 'daily_water_goal_ml',
            'daily_active_minutes_goal', 'avatar_url', 'updated_at',
        ]
        read_only_fields = ['id', 'avatar_url', 'updated_at']

    def get_id(self, obj):
        return str(obj.user_id)

    def to_internal_value(self, data):
        cleaned = dict(data)
        for key in ('full_name', 'username', 'bio', 'birth_date', 'sex', 'height_cm', 'target_weight_kg'):
            if isinstance(cleaned.get(key), str) and not cleaned[key].strip():
                cleaned[key] = None
        return super().to_internal_value(cleaned)

    def validate_username(self, value):
        if value is None:
            return None
        clean = value.strip().lower()
        if not USERNAME_PATTERN.match(clean):
            raise serializers.ValidationError('Usa entre 3 y 30 caracteres (letras, números, _ o .).')
        qs = Profile.objects.filter(username=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('Ese nombre de usuario ya está en uso.')
        return clean

    def validate_birth_date(self, value):
        if value and (value > date.today() or value < date(1900, 1, 1)):
            raise serializers.ValidationError('Fecha de nacimiento fuera de rango.')
        return value


class BodyMeasurementSerializer(serializers.ModelSerializer):
    weight_kg = serializers.FloatField(min_value=20, max_value=400)
    body_fat_pct = serializers.FloatField(min_value=2, max_value=70, required=False, allow_null=True)
    muscle_mass_kg = serializers.FloatField(min_value=10, max_value=200, required=False, allow_null=True)
    chest_cm = serializers.FloatField(min_value=30, max_value=250, required=False, allow_null=True)
    waist_cm = serializers.FloatField(min_value=30, max_value=250, required=False, allow_null=True)
    hip_cm = serializers.FloatField(min_value=30, max_value=250, required=False, allow_null=True)
    arm_cm = serializers.FloatField(min_value=10, max_value=100, required=False, allow_null=True)
    thigh_cm = serializers.FloatField(min_value=20, max_value=150, required=False, allow_null=True)
    calf_cm = serializers.FloatField(min_value=15, max_value=80, required=False, allow_null=True)
    neck_cm = serializers.FloatField(min_value=15, max_value=80, required=False, allow_null=True)

    class Meta:
        model = BodyMeasurement
        fields = [
            'id', 'weight_kg', 'body_fat_pct', 'muscle_mass_kg',
            'chest_cm', 'waist_cm', 'hip_cm', 'arm_cm', 'thigh_cm',
            'calf_cm', 'neck_cm', 'notes', 'recorded_at',
        ]
        read_only_fields = ['id', 'recorded_at']

    def to_internal_value(self, data):
        cleaned = dict(data)
        for key in (
            'body_fat_pct', 'muscle_mass_kg', 'chest_cm', 'waist_cm',
            'hip_cm', 'arm_cm', 'thigh_cm', 'calf_cm', 'neck_cm',
        ):
            if isinstance(cleaned.get(key), str) and not cleaned[key].strip():
                cleaned[key] = None
        return super().to_internal_value(cleaned)


class StrengthRoutineSerializer(serializers.ModelSerializer):
    name = serializers.CharField(min_length=1, max_length=120)
    exercises = serializers.ListField(min_length=1)

    class Meta:
        model = StrengthRoutine
        fields = ['id', 'name', 'exercises', 'created_at']
        read_only_fields = ['id', 'created_at']


class StrengthWorkoutSerializer(serializers.ModelSerializer):
    routine_name = serializers.CharField(min_length=1, max_length=120)
    duration_seconds = serializers.IntegerField(min_value=0, max_value=86400)
    total_volume_kg = serializers.FloatField(min_value=0)
    completed_sets = serializers.IntegerField(min_value=0, max_value=500)

    class Meta:
        model = StrengthWorkout
        fields = [
            'id', 'routine_id', 'routine_name', 'duration_seconds',
            'total_volume_kg', 'completed_sets', 'exercises_log', 'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class CardioRecordSerializer(serializers.ModelSerializer):
    activity_name = serializers.CharField(min_length=1, max_length=120)
    duration_min = serializers.IntegerField(min_value=1, max_value=1440)
    distance_km = serializers.FloatField(min_value=0, max_value=500)
    calories = serializers.IntegerField(min_value=0, max_value=20000)
    intensity = serializers.ChoiceField(choices=['Baja', 'Media', 'Alta'])

    class Meta:
        model = CardioRecord
        fields = ['id', 'activity_name', 'duration_min', 'distance_km', 'calories', 'intensity', 'notes', 'created_at']
        read_only_fields = ['id', 'created_at']


class NutritionHydrationSerializer(serializers.ModelSerializer):
    entry_type = serializers.ChoiceField(choices=['nutrition', 'hydration'])
    title = serializers.CharField(min_length=1, max_length=160)
    meal_time = serializers.ChoiceField(choices=MEAL_TIMES)
    water_ml = serializers.IntegerField(min_value=0, max_value=20000, default=0)
    calories = serializers.IntegerField(min_value=0, max_value=20000, default=0)
    protein_g = serializers.FloatField(min_value=0, max_value=1000, default=0)
    carbs_g = serializers.FloatField(min_value=0, max_value=1000, default=0)
    fat_g = serializers.FloatField(min_value=0, max_value=1000, default=0)

    class Meta:
        model = NutritionHydrationRecord
        fields = [
            'id', 'entry_type', 'title', 'meal_time', 'water_ml',
            'calories', 'protein_g', 'carbs_g', 'fat_g', 'notes', 'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class DailyStepLogSerializer(serializers.ModelSerializer):
    steps = serializers.IntegerField(min_value=0, max_value=500000)
    goal = serializers.IntegerField(min_value=1, max_value=500000, default=8000)

    class Meta:
        model = DailyStepLog
        fields = ['id', 'step_date', 'steps', 'goal', 'created_at']
        read_only_fields = ['id', 'created_at']


class FoodCatalogSerializer(serializers.ModelSerializer):
    name = serializers.CharField(min_length=2, max_length=120)
    category = serializers.ChoiceField(choices=MEAL_TIMES, default='Snack')
    serving_label = serializers.CharField(min_length=1, max_length=60, default='1 porción')
    serving_grams = serializers.FloatField(min_value=0.1, max_value=5000, required=False, allow_null=True)
    calories = serializers.IntegerField(min_value=0, max_value=10000)
    protein_g = serializers.FloatField(min_value=0, max_value=1000, default=0)
    carbs_g = serializers.FloatField(min_value=0, max_value=1000, default=0)
    fat_g = serializers.FloatField(min_value=0, max_value=1000, default=0)

    class Meta:
        model = FoodCatalogItem
        fields = [
            'id', 'name', 'category', 'serving_label', 'serving_grams',
            'calories', 'protein_g', 'carbs_g', 'fat_g', 'is_custom', 'created_at',
        ]
        read_only_fields = ['id', 'is_custom', 'created_at']

    def to_internal_value(self, data):
        cleaned = dict(data)
        if isinstance(cleaned.get('serving_grams'), str) and not cleaned['serving_grams'].strip():
            cleaned['serving_grams'] = None
        return super().to_internal_value(cleaned)