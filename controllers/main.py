from odoo import http
from odoo.exceptions import AccessDenied
from odoo.http import request

from .api_base import ApiError, api_endpoint, get_json_body, json_ok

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