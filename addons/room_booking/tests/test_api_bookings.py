from datetime import datetime, timedelta

from odoo.tests import tagged

from .common_api import ApiHttpCase

from unittest.mock import patch


def _iso(dt):
    return dt.strftime('%Y-%m-%dT%H:%M:%SZ')


@tagged('post_install', '-at_install')
class TestRoomBookingApiBookings(ApiHttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.create_api_user('Pemohon API', 'pemohon_api@kampus.test')
        cls.other = cls.create_api_user('Pemohon Lain', 'lain_api@kampus.test')
        cls.pic = cls.create_api_user(
            'PIC API', 'pic_api@kampus.test', group='room_booking.group_room_booking_approver')
        Room = cls.env['room.room']
        cls.room = Room.create({'name': 'Ruang Booking API', 'code': 'BK-API', 'capacity': 10,
                                'opening_hour': 0.0, 'closing_hour': 24.0,
                                'manager_ids': [(6, 0, [cls.pic.id])]})
        # 3 hari lagi pukul 03:00 UTC (di masa depan, jauh dari tengah malam)
        cls.start = (datetime.utcnow() + timedelta(days=3)).replace(
            hour=3, minute=0, second=0, microsecond=0)

    def _payload(self, **extra):
        data = {
            'room_id': self.room.id, 'start': _iso(self.start),
            'end': _iso(self.start + timedelta(hours=2)),
            'purpose': 'Tes API booking', 'purpose_type': 'meeting', 'attendees': 5,
        }
        data.update(extra)
        return data

    def _count(self, purpose):
        return self.env['room.booking'].search_count([('purpose', '=', purpose)])

    def test_requires_login(self):
        self.assertEqual(self.api_post('/api/v1/bookings', self._payload()).status_code, 401)
        self.assertEqual(self.api_get('/api/v1/bookings').status_code, 401)

    def test_create_and_submit(self):
        self.api_login(self.user)
        res = self.api_post('/api/v1/bookings', self._payload())
        self.assertEqual(res.status_code, 201, res.text)
        data = res.json()['data']
        self.assertEqual(data['state'], 'submitted')
        self.assertEqual(data['approvers'], ['PIC API'])
        booking = self.env['room.booking'].browse(data['id'])
        self.assertEqual(booking.user_id, self.user)

    def test_create_as_draft_then_submit(self):
        self.api_login(self.user)
        res = self.api_post('/api/v1/bookings', self._payload(submit=False, purpose='Draf API'))
        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()['data']['state'], 'draft')
        booking_id = res.json()['data']['id']
        res = self.api_post('/api/v1/bookings/%d/submit' % booking_id)
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()['data']['state'], 'submitted')

    def test_over_capacity_is_rejected_and_nothing_is_saved(self):
        self.api_login(self.user)
        res = self.api_post('/api/v1/bookings', self._payload(attendees=99, purpose='Kelebihan'))
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()['error']['code'], 'validation_error')
        self.assertEqual(self._count('Kelebihan'), 0)

    def test_overlap_with_approved_is_rejected_and_draft_is_rolled_back(self):
        self.api_login(self.user)
        res = self.api_post('/api/v1/bookings', self._payload())
        self.assertEqual(res.status_code, 201)
        self.env['room.booking'].browse(res.json()['data']['id']).write({'state': 'approved'})
        res = self.api_post('/api/v1/bookings', self._payload(purpose='Bentrok API'))
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self._count('Bentrok API'), 0)

    def test_overlapping_pending_requests_are_both_accepted(self):
        self.api_login(self.user)
        self.assertEqual(self.api_post('/api/v1/bookings', self._payload(purpose='Pengajuan 1')).status_code, 201)
        self.api_login(self.other)
        res = self.api_post('/api/v1/bookings', self._payload(purpose='Pengajuan 2'))
        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()['data']['state'], 'submitted')

    def test_database_conflict_is_reported_as_409(self):
        """Meniru dua persetujuan serentak: cek Python 'tidak melihat' booking Disetujui lain
        (LOCKING_STATES dikosongkan selama permintaan), tetapi constraint database tetap menolaknya."""
        self.api_login(self.user)
        first = self.api_post('/api/v1/bookings', self._payload(purpose='Pertama'))
        self.assertEqual(first.status_code, 201)
        self.env['room.booking'].browse(first.json()['data']['id']).write({'state': 'approved'})

        def approve_instead_of_submit(records):
            records._workflow_write({'state': 'approved'})

        Booking = type(self.env['room.booking'])
        with patch('odoo.addons.room_booking.models.room_booking.LOCKING_STATES', ()), \
                patch.object(Booking, 'action_submit', approve_instead_of_submit):
            res = self.api_post('/api/v1/bookings', self._payload(purpose='Bentrok DB'))
        self.assertEqual(res.status_code, 409, res.text)
        self.assertEqual(res.json()['error']['code'], 'slot_conflict')
        self.assertEqual(self._count('Bentrok DB'), 0)

    def test_past_start_is_rejected_and_nothing_is_saved(self):
        self.api_login(self.user)
        past = datetime.utcnow() - timedelta(days=2)
        res = self.api_post('/api/v1/bookings', self._payload(
            start=_iso(past), end=_iso(past + timedelta(hours=1)), purpose='Masa lalu'))
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self._count('Masa lalu'), 0)

    def test_missing_fields(self):
        self.api_login(self.user)
        payload = self._payload()
        del payload['purpose']
        res = self.api_post('/api/v1/bookings', payload)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()['error']['code'], 'missing_field')

    def test_list_contains_only_own_bookings(self):
        other_booking = self.env['room.booking'].with_context(mail_notrack=True).create({
            'room_id': self.room.id, 'user_id': self.other.id, 'purpose': 'Milik orang lain',
            'attendees': 2, 'start_datetime': self.start + timedelta(days=1),
            'end_datetime': self.start + timedelta(days=1, hours=2)})
        self.api_login(self.user)
        self.assertEqual(self.api_post('/api/v1/bookings', self._payload()).status_code, 201)
        items = self.api_get('/api/v1/bookings').json()['data']['items']
        self.assertEqual({item['purpose'] for item in items}, {'Tes API booking'})
        # booking milik orang lain tampak "tidak ditemukan", bukan "dilarang"
        self.assertEqual(self.api_get('/api/v1/bookings/%d' % other_booking.id).status_code, 404)

    def test_cancel_own_booking_and_not_others(self):
        other_booking = self.env['room.booking'].with_context(mail_notrack=True).create({
            'room_id': self.room.id, 'user_id': self.other.id, 'purpose': 'Jangan dibatalkan',
            'attendees': 2, 'start_datetime': self.start + timedelta(days=1),
            'end_datetime': self.start + timedelta(days=1, hours=2)})
        self.api_login(self.user)
        booking_id = self.api_post('/api/v1/bookings', self._payload()).json()['data']['id']
        res = self.api_post('/api/v1/bookings/%d/cancel' % booking_id)
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()['data']['state'], 'cancelled')
        self.assertEqual(self.api_post('/api/v1/bookings/%d/cancel' % booking_id).status_code, 400)
        self.assertEqual(self.api_post('/api/v1/bookings/%d/cancel' % other_booking.id).status_code, 404)

    def test_state_filter_and_meta(self):
        self.api_login(self.user)
        self.api_post('/api/v1/bookings', self._payload(submit=False, purpose='Hanya draf'))
        items = self.api_get('/api/v1/bookings', state='draft').json()['data']['items']
        self.assertEqual([item['purpose'] for item in items], ['Hanya draf'])
        self.assertEqual(self.api_get('/api/v1/bookings', state='ngawur').status_code, 400)
        meta = self.api_get('/api/v1/meta').json()['data']
        self.assertIn('student_activity', {p['value'] for p in meta['purpose_types']})

    def test_room_without_manager_cannot_be_submitted(self):
        free = self.env['room.room'].create({
            'name': 'Ruang Tanpa PIC API', 'code': 'BK-FREE', 'capacity': 10,
            'opening_hour': 0.0, 'closing_hour': 24.0})
        self.api_login(self.user)
        res = self.api_post('/api/v1/bookings', self._payload(room_id=free.id, purpose='Tanpa PIC'))
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()['error']['code'], 'validation_error')
        self.assertEqual(self._count('Tanpa PIC'), 0)

    def test_meta_reports_checkin_window(self):
        self.api_login(self.user)
        self.assertEqual(self.api_get('/api/v1/meta').json()['data']['checkin_early_minutes'], 15)
        self.env['ir.config_parameter'].sudo().set_param('room_booking.checkin_early_minutes', '30')
        self.assertEqual(self.api_get('/api/v1/meta').json()['data']['checkin_early_minutes'], 30)