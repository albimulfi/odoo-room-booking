import functools
import logging
import math
import re
from datetime import datetime

import pytz
from psycopg2 import IntegrityError
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.http import request
from ..tools import campus_time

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


def require_json_content_type():
    """Tolak permintaan non-JSON. Ini sekaligus pengaman CSRF: situs lain tidak bisa
    mengirim application/json lintas situs tanpa izin CORS."""
    if request.httprequest.mimetype != 'application/json':
        raise ApiError('unsupported_media_type', 'Content-Type harus application/json.', 415)


def get_json_body():
    """Baca body permintaan sebagai objek JSON."""
    require_json_content_type()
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
                response = func(self, *args, **kwargs)
                # Constraint anti-bentrok di database ditunda sampai commit. Periksa sekarang supaya
                # pelanggarannya masih bisa dijawab sebagai JSON (lihat except IntegrityError),
                # lalu kembalikan ke mode tunda.
                request.env.flush_all()
                request.env.cr.execute('SET CONSTRAINTS ALL IMMEDIATE')
                request.env.cr.execute('SET CONSTRAINTS ALL DEFERRED')
                return response
            except ApiError as exc:
                request.env.cr.rollback()
                return json_error(exc.code, exc.message, exc.status)
            except AccessError as exc:
                request.env.cr.rollback()
                return json_error('forbidden', safe_access_message(exc), 403)
            except MissingError:
                request.env.cr.rollback()
                return json_error('not_found', 'Data tidak ditemukan.', 404)
            except UserError as exc:   # termasuk ValidationError (kapasitas, jam operasional, bentrok, dst.)
                request.env.cr.rollback()
                return json_error('validation_error', str(exc), 400)
            except IntegrityError as exc:
                request.env.cr.rollback()
                if exc.pgcode == '23P01':  # exclusion_violation: dua pengajuan berebut slot yang sama
                    return json_error(
                        'slot_conflict',
                        'Ruangan baru saja dipesan pada waktu tersebut. Silakan pilih waktu lain.', 409)
                if exc.pgcode == '23505':  # unique_violation
                    constraint = getattr(getattr(exc, 'diag', None), 'constraint_name', None) or ''
                    if constraint.endswith('attendee_seq_unique'):
                        # dua peserta berebut nomor urut terakhir; permintaan berikutnya melihat data baru
                        return json_error(
                            'busy', 'Banyak peserta mencatat kehadiran bersamaan. Silakan coba lagi.', 409)
                    return json_error(
                        'duplicate', 'Peserta ini sudah tercatat hadir (NIM / ID atau nama yang sama).', 409)
                _logger.exception('IntegrityError pada API room_booking')
                return json_error('server_error', 'Terjadi kesalahan pada server.', 500)
            except Exception:
                request.env.cr.rollback()
                _logger.exception('Error tak terduga pada API room_booking')
                return json_error('server_error', 'Terjadi kesalahan pada server.', 500)
        return wrapper
    return decorator


def _campus_tz():
    """Zona waktu kampus; waktu tanpa offset dari klien dianggap berada di sini."""
    return campus_time.tz(request.env)


def parse_datetime(value, name='waktu'):
    """ISO 8601 -> datetime UTC tanpa zona (format yang dipakai database Odoo).
    Tanpa offset, waktu dianggap berada di zona waktu kampus."""
    if not isinstance(value, str) or not value.strip():
        raise ApiError('invalid_datetime', 'Parameter %s wajib diisi (format ISO 8601).' % name)
    value = value.strip().replace('Z', '+00:00')
    # Tanda '+' pada URL yang tidak di-encode terbaca sebagai spasi: pulihkan.
    if 'T' in value and ' ' in value.split('T', 1)[1]:
        value = value.replace(' ', '+')
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        raise ApiError('invalid_datetime', 'Parameter %s bukan tanggal/waktu ISO 8601 yang valid.' % name)
    if dt.tzinfo is None:
        dt = _campus_tz().localize(dt)
    return dt.astimezone(pytz.utc).replace(tzinfo=None)


def format_datetime(dt):
    """datetime UTC dari database -> teks ISO 8601 di zona waktu pengguna."""
    if not dt:
        return None
    return pytz.utc.localize(dt).astimezone(_campus_tz()).isoformat(timespec='minutes')


def format_hour(value):
    """Jam bentuk desimal (8.5) -> '08:30'."""
    hours, minutes = divmod(int(round(value * 60)), 60)
    return '%02d:%02d' % (hours, minutes)


def get_int(params, name, default=None, minimum=None, maximum=None):
    raw = params.get(name)
    if raw in (None, ''):
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ApiError('invalid_parameter', 'Parameter %s harus berupa bilangan bulat.' % name)
    if minimum is not None and value < minimum:
        raise ApiError('invalid_parameter', 'Parameter %s minimal %s.' % (name, minimum))
    if maximum is not None and value > maximum:
        raise ApiError('invalid_parameter', 'Parameter %s maksimal %s.' % (name, maximum))
    return value


def get_int_list(params, name):
    """'1,2,3' -> [1, 2, 3]"""
    raw = params.get(name)
    if not raw:
        return []
    try:
        return [int(part) for part in str(raw).split(',') if part.strip()]
    except ValueError:
        raise ApiError('invalid_parameter', 'Parameter %s harus berupa daftar angka dipisah koma.' % name)


def get_location(body):
    """Koordinat opsional dari body check-in. None bila tidak dikirim; error 400 bila tidak masuk akal."""
    lat, lon, accuracy = body.get('latitude'), body.get('longitude'), body.get('accuracy')
    if lat is None and lon is None:
        return None

    def number(value, name, low, high):
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or not low <= value <= high):
            raise ApiError('invalid_parameter', 'Koordinat tidak valid: %s.' % name)
        return float(value)

    return {
        'latitude': number(lat, 'latitude', -90, 90),
        'longitude': number(lon, 'longitude', -180, 180),
        'accuracy': None if accuracy is None else number(accuracy, 'accuracy', 0, 1e7),
    }

GENERIC_ACCESS_MESSAGE = 'Anda tidak memiliki akses ke data atau aksi ini.'

# Pesan bawaan Odoo (berbahasa Inggris) memuat nama model teknis, nama grup, dan id. Jangan dikirim ke klien.
_TECHNICAL_ACCESS_MARKERS = re.compile(
    r"\([a-z0-9_]+(?:\.[a-z0-9_]+)+\)"        # nama model dalam kurung, mis. (room.booking)
    r"|contact your administrator|security restrictions|following groups|document type|\(id=|\buser:",
    re.IGNORECASE)


def safe_access_message(exc):
    """Pesan buatan kita (Indonesia) lewat apa adanya; pesan teknis bawaan Odoo diganti pesan umum
    dan aslinya dicatat di log server."""
    message = str(exc)
    if _TECHNICAL_ACCESS_MARKERS.search(message):
        _logger.info('AccessError disamarkan pada API: %s', message)
        return GENERIC_ACCESS_MESSAGE
    return message


def login_database(request_db):
    """Database untuk login API: hanya yang sudah dipilih server (dbfilter). `db` kiriman klien diabaikan,
    supaya endpoint ini tidak bisa dipakai menebak password di database lain atau mencari nama database."""
    if not request_db:
        raise ApiError(
            'no_database', 'Server belum dikunci ke satu database. Atur dbfilter pada konfigurasi Odoo.')
    return request_db