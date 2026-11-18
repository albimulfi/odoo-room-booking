import functools
import logging

from odoo.exceptions import AccessError, MissingError, UserError
from odoo.http import request

_logger = logging.getLogger(__name__)


class ApiError(Exception):
    """Error yang sengaja dilempar endpoint, lengkap dengan kode dan status HTTP."""

    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def json_ok(data=None, status=200):
    return request.make_json_response({'ok': True, 'data': data}, status=status)


def json_error(code, message, status=400):
    return request.make_json_response(
        {'ok': False, 'error': {'code': code, 'message': message}}, status=status)


def get_json_body():
    """Baca body permintaan sebagai objek JSON; Content-Type wajib application/json."""
    if request.httprequest.mimetype != 'application/json':
        raise ApiError('unsupported_media_type', 'Content-Type harus application/json.', 415)
    try:
        body = request.get_json_data()
    except Exception:
        raise ApiError('invalid_json', 'Isi permintaan bukan JSON yang valid.')
    if not isinstance(body, dict):
        raise ApiError('invalid_json', 'Isi permintaan harus berupa objek JSON.')
    return body


def api_endpoint(login_required=True):
    """Pembungkus endpoint: cek login dan ubah semua error menjadi JSON seragam."""

    def decorator(func):
        @functools.wraps(func)
        def wrapper(self, *args, **kwargs):
            try:
                if login_required and request.env.user._is_public():
                    raise ApiError('unauthorized', 'Silakan login terlebih dahulu.', 401)
                return func(self, *args, **kwargs)
            except ApiError as exc:
                request.env.cr.rollback()
                return json_error(exc.code, exc.message, exc.status)
            except AccessError as exc:
                request.env.cr.rollback()
                return json_error('forbidden', str(exc), 403)
            except MissingError as exc:
                request.env.cr.rollback()
                return json_error('not_found', str(exc), 404)
            except UserError as exc:   # termasuk ValidationError (kapasitas, jam operasional, bentrok, dst.)
                request.env.cr.rollback()
                return json_error('validation_error', str(exc), 400)
            except Exception:
                request.env.cr.rollback()
                _logger.exception('Error tak terduga pada API room_booking')
                return json_error('server_error', 'Terjadi kesalahan pada server.', 500)
        return wrapper
    return decorator