from urllib.parse import urlencode

from odoo import fields, http
from odoo.exceptions import AccessDenied
from odoo.http import request

from ..models.room_booking import PURPOSE_TYPES
from ..models.room_room import ROOM_TYPES
from ..tools import ical
from .api_base import (
    ApiError, api_endpoint, format_datetime, get_int, get_int_list,
    get_json_body, json_ok, parse_datetime, require_json_content_type)
from .serializers import CALENDAR_STATES, attendee_to_dict, booking_to_dict, booking_to_event, room_to_dict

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
            'campus_number': user.sudo().room_campus_number or None,   # pemilik boleh melihat NIM/NIP-nya sendiri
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

    @staticmethod
    def _get_booking(booking_id):
        booking = request.env['room.booking'].search([('id', '=', booking_id)], limit=1)
        if not booking:
            raise ApiError('not_found', 'Booking tidak ditemukan.', 404)
        return booking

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

    @http.route(API_PREFIX + '/rooms/available', type='http', auth='public', methods=['GET'], csrf=False)
    @api_endpoint()
    def rooms_available(self, **params):
        start = parse_datetime(params.get('start'), 'start')
        end = parse_datetime(params.get('end'), 'end')
        if end <= start:
            raise ApiError('invalid_range', 'Waktu selesai harus setelah waktu mulai.')
        attendees = get_int(params, 'attendees', default=1, minimum=1)
        # Memakai ulang logika wizard "Cari Ruangan Kosong": record sementara (new) di memori,
        # tidak ada yang disimpan ke database.
        wizard = request.env['room.availability.wizard'].new({
            'start_datetime': start,
            'end_datetime': end,
            'attendees': attendees,
            'room_type': self._get_room_type(params),
            'facility_tag_ids': [(6, 0, get_int_list(params, 'facility_ids'))],
        })
        rooms = wizard.available_room_ids._origin
        return json_ok({
            'start': format_datetime(start),
            'end': format_datetime(end),
            'total': len(rooms),
            'items': [room_to_dict(room) for room in rooms],
        })

    @http.route(API_PREFIX + '/rooms/<int:room_id>/slots', type='http', auth='public',
                methods=['GET'], csrf=False)
    @api_endpoint()
    def room_slots(self, room_id, **params):
        room = self._get_room(room_id)
        if params.get('date_from'):
            date_from = parse_datetime(params['date_from'], 'date_from')
        else:
            date_from = fields.Datetime.now()
        if params.get('date_to'):
            date_to = parse_datetime(params['date_to'], 'date_to')
        else:
            date_to = fields.Datetime.add(date_from, days=7)
        if date_to <= date_from:
            raise ApiError('invalid_range', 'date_to harus setelah date_from.')
        if (date_to - date_from).days > 62:
            raise ApiError('invalid_range', 'Rentang maksimal 62 hari.')
        # Model slot adalah SQL view tanpa data pemesan, jadi aman dibaca semua pengguna.
        slots = request.env['room.booking.slot'].search([
            ('room_id', '=', room.id),
            ('start_datetime', '<', date_to),
            ('end_datetime', '>', date_from),
        ], order='start_datetime')
        labels = {'approved': 'Terisi', 'submitted': 'Menunggu persetujuan'}
        items = [{
            'start': format_datetime(slot.start_datetime),
            'end': format_datetime(slot.end_datetime),
            'status': slot.state,
            'status_label': labels.get(slot.state),
        } for slot in slots]
        # Jadwal kuliah rutin tampil sebagai blok terpisah ('class'), bukan booking.
        for occurrence in request.env['room.class.schedule']._occurrences(room.ids, date_from, date_to):
            items.append({
                'start': format_datetime(occurrence['start']),
                'end': format_datetime(occurrence['end']),
                'status': 'class',
                'status_label': 'Jadwal kuliah',
                'title': occurrence['schedule'].name,
            })
        items.sort(key=lambda item: item['start'])
        return json_ok({
            'room_id': room.id,
            'date_from': format_datetime(date_from),
            'date_to': format_datetime(date_to),
            'items': items,
        })

    @http.route(API_PREFIX + '/meta', type='http', auth='public', methods=['GET'], csrf=False)
    @api_endpoint()
    def meta(self):
        env = request.env
        return json_ok({
            'room_types': [{'value': key, 'label': label} for key, label in ROOM_TYPES],
            'purpose_types': [{'value': key, 'label': label} for key, label in PURPOSE_TYPES],
            'booking_states': [
                {'value': key, 'label': label} for key, label in env['room.booking']._fields['state'].selection],
            'organizations': [{'id': org.id, 'name': org.name} for org in env['room.organization'].search([])],
            'facilities': [{'id': tag.id, 'name': tag.name} for tag in env['room.facility.tag'].search([])],
        })

    @http.route(API_PREFIX + '/bookings', type='http', auth='public', methods=['POST'], csrf=False)
    @api_endpoint()
    def booking_create(self):
        body = get_json_body()
        room_id = get_int(body, 'room_id', minimum=1)
        if not room_id:
            raise ApiError('missing_field', 'room_id wajib diisi.')
        room = self._get_room(room_id)
        start = parse_datetime(body.get('start'), 'start')
        end = parse_datetime(body.get('end'), 'end')
        purpose = (body.get('purpose') or '').strip()
        if not purpose:
            raise ApiError('missing_field', 'purpose (nama kegiatan) wajib diisi.')
        purpose_type = body.get('purpose_type') or 'other'
        if purpose_type not in dict(PURPOSE_TYPES):
            raise ApiError('invalid_parameter', 'purpose_type tidak dikenal. Lihat /api/v1/meta.')
        submit = body.get('submit', True)
        if not isinstance(submit, bool):
            raise ApiError('invalid_parameter', 'submit harus true atau false.')
        vals = {
            'room_id': room.id,
            'start_datetime': start,
            'end_datetime': end,
            'purpose': purpose,
            'purpose_type': purpose_type,
            'attendees': get_int(body, 'attendees', default=1, minimum=1),
            'notes': (body.get('notes') or '').strip() or False,
        }
        org_id = get_int(body, 'organization_id', minimum=1)
        if org_id:
            org = request.env['room.organization'].search([('id', '=', org_id)], limit=1)
            if not org:
                raise ApiError('not_found', 'Organisasi tidak ditemukan.', 404)
            vals['organization_id'] = org.id
        # Pemohon selalu pengguna yang sedang login (user_id tidak bisa diisi dari luar).
        booking = request.env['room.booking'].create(vals)
        if submit:
            booking.action_submit()
        return json_ok(booking_to_dict(booking), status=201)

    @http.route(API_PREFIX + '/bookings', type='http', auth='public', methods=['GET'], csrf=False)
    @api_endpoint()
    def booking_list(self, **params):
        # "Booking saya": selalu milik pengguna yang login, termasuk bila ia approver.
        domain = [('user_id', '=', request.env.user.id)]
        Booking = request.env['room.booking']
        state = params.get('state')
        if state:
            if state not in dict(Booking._fields['state'].selection):
                raise ApiError('invalid_parameter', 'state tidak dikenal. Lihat /api/v1/meta.')
            domain.append(('state', '=', state))
        if params.get('date_from'):
            domain.append(('start_datetime', '>=', parse_datetime(params['date_from'], 'date_from')))
        if params.get('date_to'):
            domain.append(('start_datetime', '<', parse_datetime(params['date_to'], 'date_to')))
        limit = get_int(params, 'limit', default=50, minimum=1, maximum=100)
        offset = get_int(params, 'offset', default=0, minimum=0)
        return json_ok({
            'items': [booking_to_dict(b) for b in Booking.search(domain, limit=limit, offset=offset)],
            'total': Booking.search_count(domain),
            'limit': limit,
            'offset': offset,
        })

    @http.route(API_PREFIX + '/bookings/<int:booking_id>', type='http', auth='public',
                methods=['GET'], csrf=False)
    @api_endpoint()
    def booking_detail(self, booking_id):
        return json_ok(booking_to_dict(self._get_booking(booking_id)))

    @http.route(API_PREFIX + '/bookings/<int:booking_id>/ics', type='http', auth='public',
                methods=['GET'], csrf=False)
    @api_endpoint()
    def booking_ics(self, booking_id):
        booking = self._get_booking(booking_id)
        if booking.state not in CALENDAR_STATES:
            raise ApiError(
                'calendar_unavailable',
                'Berkas kalender hanya tersedia untuk booking yang diajukan atau disetujui.', 409)
        content = ical.build_calendar([booking_to_event(booking)])
        filename = booking.name.replace('/', '-')
        return request.make_response(content, headers=[
            ('Content-Type', 'text/calendar; charset=utf-8'),
            ('Content-Disposition', 'attachment; filename="%s.ics"' % filename),
            ('Cache-Control', 'no-store'),
        ])

    @http.route(API_PREFIX + '/bookings/<int:booking_id>/submit', type='http', auth='public',
                methods=['POST'], csrf=False)
    @api_endpoint()
    def booking_submit(self, booking_id):
        require_json_content_type()
        booking = self._get_booking(booking_id)
        booking.action_submit()
        return json_ok(booking_to_dict(booking))

    @http.route(API_PREFIX + '/bookings/<int:booking_id>/cancel', type='http', auth='public',
                methods=['POST'], csrf=False)
    @api_endpoint()
    def booking_cancel(self, booking_id):
        require_json_content_type()
        booking = self._get_booking(booking_id)
        booking.action_cancel()
        return json_ok(booking_to_dict(booking))

    @http.route(API_PREFIX + '/bookings/<int:booking_id>/check-in', type='http', auth='public',
                methods=['POST'], csrf=False)
    @api_endpoint()
    def booking_check_in(self, booking_id):
        require_json_content_type()
        booking = self._get_booking(booking_id)
        booking.action_check_in()
        return json_ok(booking_to_dict(booking))

    @http.route(API_PREFIX + '/bookings/<int:booking_id>/attendees', type='http', auth='public',
                methods=['GET'], csrf=False)
    @api_endpoint()
    def attendee_list(self, booking_id):
        booking = self._get_booking(booking_id)
        attendees = booking.attendee_ids.sorted(key=lambda a: (a.checkin_datetime, a.id))
        return json_ok({
            'booking_id': booking.id,
            'registered': booking.attendees,
            'present': booking.attendee_count,
            'over_registered': booking.over_registered,
            'items': [attendee_to_dict(a) for a in attendees],
        })

    @http.route(API_PREFIX + '/bookings/<int:booking_id>/attendees', type='http', auth='public',
                methods=['POST'], csrf=False)
    @api_endpoint()
    def attendee_add(self, booking_id):
        body = get_json_body()
        booking = self._get_booking(booking_id)
        name = (body.get('name') or '').strip()
        if not name:
            raise ApiError('missing_field', 'name wajib diisi.')
        Attendee = request.env['room.booking.attendee']
        source = body.get('source') or 'manual'
        if source not in dict(Attendee._fields['source'].selection):
            raise ApiError('invalid_parameter', 'source harus salah satu dari: manual, qr, card.')
        attendee = Attendee.create({
            'booking_id': booking.id,
            'name': name,
            'identifier': (body.get('identifier') or '').strip() or False,
            'source': source,
        })
        return json_ok({
            'attendee': attendee_to_dict(attendee),
            'registered': booking.attendees,
            'present': booking.attendee_count,
            'over_registered': booking.over_registered,
        }, status=201)

    @http.route(API_PREFIX + '/bookings/<int:booking_id>/attendees/<int:attendee_id>',
                type='http', auth='public', methods=['DELETE'], csrf=False)
    @api_endpoint()
    def attendee_delete(self, booking_id, attendee_id):
        require_json_content_type()
        booking = self._get_booking(booking_id)
        attendee = request.env['room.booking.attendee'].search(
            [('id', '=', attendee_id), ('booking_id', '=', booking.id)], limit=1)
        if not attendee:
            raise ApiError('not_found', 'Data peserta tidak ditemukan.', 404)
        attendee.unlink()
        return json_ok({'deleted': True, 'present': booking.attendee_count})

    # ------------------------------------------------------------------
    # QR check-in peserta
    # ------------------------------------------------------------------
    @staticmethod
    def _qr_payload(booking):
        code = booking._checkin_code()
        base = request.env['ir.config_parameter'].sudo().get_param('room_booking.public_base_url') \
               or request.httprequest.host_url
        url = '%s/booking#/checkin/%s' % (base.rstrip('/'), code)
        opens, closes = booking._qr_window()
        return {
            'booking_id': booking.id,
            'token': code,
            'url': url,
            'image_url': '/report/barcode?' + urlencode(
                {'barcode_type': 'QR', 'value': url, 'width': 280, 'height': 280}),
            'expires_in': booking._checkin_seconds_left(),
            'rotates_every': booking._checkin_window()[1],
            'opens_at': format_datetime(opens),
            'closes_at': format_datetime(closes),
            'scanned': len(booking.attendee_ids.filtered(lambda a: a.source == 'qr')),
        }

    def _get_owned_booking(self, booking_id):
        """QR hanya untuk pemohon booking itu sendiri."""
        booking = self._get_booking(booking_id)
        if booking.user_id != request.env.user:
            raise ApiError('forbidden', 'Hanya pemohon yang dapat melihat QR booking ini.', 403)
        if booking.state not in ('approved', 'done'):
            raise ApiError('qr_unavailable', 'QR tersedia setelah booking disetujui.', 409)
        return booking

    @staticmethod
    def _get_booking_by_token(token):
        booking = request.env['room.booking']._find_by_checkin_code(token)
        if not booking:
            raise ApiError(
                'not_found', 'Kode check-in tidak dikenali atau sudah kedaluwarsa. '
                             'Pindai QR yang sedang tampil di layar.', 404)
        return booking

    @http.route(API_PREFIX + '/bookings/<int:booking_id>/qr', type='http', auth='public',
                methods=['GET'], csrf=False)
    @api_endpoint()
    def booking_qr(self, booking_id):
        return json_ok(self._qr_payload(self._get_owned_booking(booking_id)))

    @http.route(API_PREFIX + '/bookings/<int:booking_id>/qr/reset', type='http', auth='public',
                methods=['POST'], csrf=False)
    @api_endpoint()
    def booking_qr_reset(self, booking_id):
        require_json_content_type()
        booking = self._get_owned_booking(booking_id)
        booking._reset_checkin_token()
        return json_ok(self._qr_payload(booking))

    @http.route(API_PREFIX + '/checkin/<string:token>', type='http', auth='public',
                methods=['GET'], csrf=False)
    @api_endpoint(login_required=False)
    def checkin_info(self, token):
        booking = self._get_booking_by_token(token)
        return json_ok({
            'room': booking.room_id.name,
            'purpose': booking.purpose,
            'start': format_datetime(booking.start_datetime),
            'end': format_datetime(booking.end_datetime),
            'status': booking._qr_window_status(),
        })

    @http.route(API_PREFIX + '/checkin/<string:token>', type='http', auth='public',
                methods=['POST'], csrf=False)
    @api_endpoint(login_required=False)
    def checkin_submit(self, token):
        body = get_json_body()
        booking = self._get_booking_by_token(token)
        name = (body.get('name') or '').strip()
        identifier = (body.get('identifier') or '').strip()
        if not name:
            raise ApiError('missing_field', 'Nama wajib diisi.')
        if not identifier:
            raise ApiError('missing_field', 'NIM / NIP wajib diisi.')
        if len(name) > 120 or len(identifier) > 40:
            raise ApiError('invalid_parameter', 'Nama maksimal 120 karakter dan NIM / NIP maksimal 40 karakter.')
        attendee, already = booking._register_qr_attendee(name, identifier)
        return json_ok({
            'name': attendee.name,
            'identifier': attendee.identifier,
            'already_recorded': already,
            'checked_in_at': format_datetime(attendee.checkin_datetime),
        }, status=200 if already else 201)