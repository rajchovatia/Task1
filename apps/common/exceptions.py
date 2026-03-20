from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is not None:
        error_code = _get_error_code(response.status_code)
        error_data = {
            'error': {
                'code': error_code,
                'message': _get_error_message(exc, response),
                'details': response.data if isinstance(response.data, dict) else {'detail': response.data},
            }
        }
        response.data = error_data

    return response


def _get_error_code(status_code):
    code_map = {
        400: 'validation_error',
        401: 'authentication_error',
        403: 'permission_denied',
        404: 'not_found',
        405: 'method_not_allowed',
        429: 'rate_limit_exceeded',
        500: 'server_error',
    }
    return code_map.get(status_code, 'error')


def _get_error_message(exc, response):
    if hasattr(exc, 'detail'):
        if isinstance(exc.detail, str):
            return exc.detail
        if isinstance(exc.detail, list):
            return exc.detail[0] if exc.detail else 'An error occurred.'
    return 'An error occurred.'


