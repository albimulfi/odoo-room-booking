from datetime import datetime, timedelta

from odoo.tests import tagged

from .common_api import ApiHttpCase

START = datetime(2026, 12, 10, 8, 0)   # 08:00-10:00 UTC


@tagged('post_install', '-at_install')
class TestRoomBookingApiCalendar(ApiHttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.create_api_user('Pemohon Kalender API', 'kalender_api@kampus.test')
        cls.other = cls.create_api_user('Pengguna Lain Kalender', 'lain_kalender_api@kampus.test')
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Kalender API', 'code': 'KAL-API', 'capacity': 10, 'location': 'Gedung Uji',
            'opening_hour': 0.0, 'closing_hour': 24.0})

    def _booking(self, state='approved'):
        # Tiap booking dalam satu test memakai hari berbeda supaya tidak saling bentrok.
        offset = getattr(self, '_booking_count', 0)
        self._booking_count = offset + 1
        start = START + timedelta(days=offset)
        booking = self.env['room.booking'].with_context(mail_notrack=True).create({
            'room_id': self.room.id, 'user_id': self.user.id, 'purpose': 'Tes kalender, dengan; tanda baca',
            'attendees': 4, 'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        booking.write({'state': state})
        return booking

    def _ics(self, booking):
        return self.api_get('/api/v1/bookings/%d/ics' % booking.id)

    def test_requires_login(self):
        self.assertEqual(self._ics(self._booking()).status_code, 401)

    def test_approved_booking_downloads_calendar_file(self):
        booking = self._booking()
        self.api_login(self.user)
        res = self._ics(booking)
        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(res.headers['Content-Type'].startswith('text/calendar'))
        disposition = res.headers['Content-Disposition']
        self.assertIn('attachment', disposition)
        self.assertIn(booking.name.replace('/', '-') + '.ics', disposition)
        body = res.text.replace('\r\n ', '')   # lepas lipatan baris panjang
        lines = body.split('\r\n')
        self.assertEqual(lines[0], 'BEGIN:VCALENDAR')
        for expected in ('DTSTART:20261210T080000Z', 'DTEND:20261210T100000Z', 'STATUS:CONFIRMED',
                         r'SUMMARY:Tes kalender\, dengan\; tanda baca',
                         r'LOCATION:Ruang Kalender API (KAL-API)\, Gedung Uji'):
            self.assertIn(expected, lines)

    def test_submitted_booking_is_tentative(self):
        booking = self._booking(state='submitted')
        self.api_login(self.user)
        res = self._ics(booking)
        self.assertEqual(res.status_code, 200, res.text)
        self.assertIn('STATUS:TENTATIVE', res.text.split('\r\n'))

    def test_draft_and_cancelled_bookings_have_no_calendar_file(self):
        self.api_login(self.user)
        for state in ('draft', 'cancelled', 'rejected'):
            res = self._ics(self._booking(state=state))
            self.assertEqual(res.status_code, 409, state)
            self.assertEqual(res.json()['error']['code'], 'calendar_unavailable')

    def test_other_users_booking_is_not_found(self):
        booking = self._booking()
        self.api_login(self.other)
        self.assertEqual(self._ics(booking).status_code, 404)

    def test_detail_exposes_can_add_to_calendar(self):
        self.api_login(self.user)
        for state, expected in (('approved', True), ('submitted', True), ('draft', False), ('done', False)):
            booking = self._booking(state=state)
            data = self.api_get('/api/v1/bookings/%d' % booking.id).json()['data']
            self.assertIs(data['can_add_to_calendar'], expected, state)