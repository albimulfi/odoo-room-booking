from odoo import fields, http
from odoo.exceptions import AccessDenied
from odoo.http import request

from ..models.room_room import ROOM_TYPES
from .api_base import (
    ApiError, api_endpoint, format_datetime, get_int, get_int_list,
    get_json_body, json_ok, parse_datetime)
from .serializers import room_to_dict

API_VERSION = '1'
API_PREFIX = '/api/v1'


class RoomBookingApi(http.Controller):

    @staticmethod
    def _profile(user):
        role_field = user._fields['room_campus_role']
        role_labels = dict(role_field.selection) if isinstance(role_field.selection, list) else {}
        return {
            'id': user.id,
            'name': user.name,
            'login': user.login,
            'campus_role': user.room_campus_role or None,
            'campus_role_label': role_labels.get(user.room_campus_role) or None,
            'campus_number': user.room_campus_number or None,
            'is_approver': user.has_group('room_booking.group_room_booking_approver'),
        }

    @staticmethod
    def _get_room_type(params):
        room_type = params.get('room_type') or False
        if room_type and room_type not in dict(ROOM_TYPES):
            raise ApiError('invalid_parameter', 'room_type tidak dikenal. Pilihan: %s.' % ', '.join(dict(ROOM_TYPES)))
        return room_type

    @staticmethod
    def _get_room(room_id):
        room = request.env['room.room'].search([('id', '=', room_id)], limit=1)
        if not room:
            raise ApiError('not_found', 'Ruangan tidak ditemukan.', 404)
        return room

    @http.route(API_PREFIX + '/ping', type='http', auth='public', methods=['GET'], csrf=False)
    @api_endpoint(login_required=False)
    def ping(self):
        return json_ok({'status': 'ok', 'api_version': API_VERSION})

    @http.route(API_PREFIX + '/auth/login', type='http', auth='public', methods=['POST'], csrf=False)
    @api_endpoint(login_required=False)
    def login(self):
        body = get_json_body()
        login = (body.get('login') or '').strip()
        password = body.get('password') or ''
        if not login or not password:
            raise ApiError('missing_credentials', 'Login dan password wajib diisi.')
        db = request.db or body.get('db')
        if not db:
            raise ApiError('no_database', 'Database tidak ditentukan.')
        try:
            uid = request.session.authenticate(db, login, password)
        except AccessDenied:
            raise ApiError('invalid_credentials', 'Login atau password salah.', 401)
        request.update_env(user=uid)
        return json_ok(self._profile(request.env.user))

    @http.route(API_PREFIX + '/auth/logout', type='http', auth='public', methods=['POST'], csrf=False)
    @api_endpoint(login_required=False)
    def logout(self):
        request.session.logout(keep_db=True)
        return json_ok({'logged_out': True})

    @http.route(API_PREFIX + '/me', type='http', auth='public', methods=['GET'], csrf=False)
    @api_endpoint()
    def me(self):
        return json_ok(self._profile(request.env.user))

    @http.route(API_PREFIX + '/rooms', type='http', auth='public', methods=['GET'], csrf=False)
    @api_endpoint()
    def rooms(self, **params):
        domain = []
        query = (params.get('q') or '').strip()
        if query:
            domain += ['|', ('name', 'ilike', query), ('code', 'ilike', query)]
        room_type = self._get_room_type(params)
        if room_type:
            domain.append(('room_type', '=', room_type))
        min_capacity = get_int(params, 'min_capacity', minimum=1)
        if min_capacity:
            domain.append(('capacity', '>=', min_capacity))
        for tag_id in get_int_list(params, 'facility_ids'):   # semua fasilitas harus dimiliki
            domain.append(('facility_tag_ids', 'in', [tag_id]))
        limit = get_int(params, 'limit', default=50, minimum=1, maximum=100)
        offset = get_int(params, 'offset', default=0, minimum=0)
        Room = request.env['room.room']
        return json_ok({
            'items': [room_to_dict(room) for room in Room.search(domain, limit=limit, offset=offset)],
            'total': Room.search_count(domain),
            'limit': limit,
            'offset': offset,
        })

    @http.route(API_PREFIX + '/rooms/<int:room_id>', type='http', auth='public', methods=['GET'], csrf=False)
    @api_endpoint()
    def room_detail(self, room_id):
        return json_ok(room_to_dict(self._get_room(room_id), detail=True))