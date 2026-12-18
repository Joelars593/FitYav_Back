from django.http import JsonResponse
from rest_framework import status
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.views import exception_handler


def axes_lockout_response(request, credentials=None, *args, **kwargs):
    return JsonResponse(
        {
            'success': False,
            'message': 'Cuenta bloqueada temporalmente por demasiados intentos fallidos. Intenta en 15 minutos.',
        },
        status=429,
    )


def _first_error_message(data):
    if isinstance(data, dict):
        for key, value in data.items():
            if key == 'detail':
                return str(value)
            nested = _first_error_message(value)
            if nested:
                return f'Campo "{key}": {nested}' if key != 'non_field_errors' else nested
    if isinstance(data, list) and data:
        return _first_error_message(data[0])
    if data is not None:
        return str(data)
    return 'Error en la solicitud'


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return response

    if isinstance(exc, Throttled):
        response.data = {
            'success': False,
            'message': 'Demasiadas solicitudes. Espera un momento e intenta nuevamente.',
        }
        return response

    if isinstance(exc, (NotAuthenticated, AuthenticationFailed)):
        response.data = {
            'success': False,
            'message': 'Sesión inválida o expirada.',
        }
        return response

    if isinstance(exc, PermissionDenied):
        response.data = {
            'success': False,
            'message': 'No tienes permisos para realizar esta acción.',
        }
        return response

    if isinstance(exc, NotFound):
        response.data = {
            'success': False,
            'message': 'Registro no encontrado.',
        }
        return response

    if isinstance(exc, ValidationError):
        response.data = {
            'success': False,
            'message': _first_error_message(response.data),
            'errors': response.data,
        }
        return response

    response.data = {
        'success': False,
        'message': _first_error_message(response.data),
    }
    return response