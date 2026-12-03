from datetime import datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import tagged

from .common_api import ApiHttpCase

START = datetime(2026, 12, 10, 8, 0)   # 08:00-10:00 UTC


@tagged('post_install', '-at_install')
class TestRoomBookingApiAttendance(ApiHttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.create_api_user('Pemohon Hadir API', 'hadir_api@kampus.test')
        cls.other = cls.create_api_user('Pengguna Lain API', 'lain_hadir_api@kampus.test')
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Hadir API', 'code': 'HDR-API', 'capacity': 3,
            'opening_hour': 0.0, 'closing_hour': 24.0})

    def _booking(self, state='approved', day=0):
        start = START + timedelta(days=day)
        booking = self.env['room.booking'].with_context(mail_notrack=True).create({
            'room_id': self.room.id, 'user_id': self.user.id, 'purpose': 'Tes kehadiran API',
            'attendees': 2, 'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        booking.write({'state': state})
        return booking

    def _add(self, booking, name='Budi', identifier='2023001', **extra):
        payload = {'name': name, 'identifier': identifier}
        payload.update(extra)
        return self.api_post('/api/v1/bookings/%d/attendees' % booking.id, payload)

    def test_requires_login(self):
        booking = self._booking()
        self.assertEqual(self._add(booking).status_code, 401)

    def test_add_and_list_attendees(self):
        booking = self._booking()
        self.api_login(self.user)
        res = self._add(booking)
        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()['data']['present'], 1)
        data = self.api_get('/api/v1/bookings/%d/attendees' % booking.id).json()['data']
        self.assertEqual([a['name'] for a in data['items']], ['Budi'])
        self.assertEqual(data['registered'], 2)
        self.assertEqual(data['items'][0]['source'], 'manual')

    def test_duplicate_identifier_gets_409_and_is_not_saved(self):
        booking = self._booking()
        self.api_login(self.user)
        self.assertEqual(self._add(booking).status_code, 201)
        res = self._add(booking, name='Budi lagi')
        self.assertEqual(res.status_code, 409, res.text)
        self.assertEqual(res.json()['error']['code'], 'duplicate')
        self.assertEqual(self.env['room.booking.attendee'].search_count([('booking_id', '=', booking.id)]), 1)

    def test_room_capacity_blocks_extra_attendee(self):
        booking = self._booking()
        self.api_login(self.user)
        for i in range(3):   # kapasitas ruangan 3
            self.assertEqual(self._add(booking, name='P%d' % i, identifier='N%d' % i).status_code, 201)
        res = self._add(booking, name='P4', identifier='N4')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()['error']['code'], 'validation_error')

    def test_attendance_not_allowed_before_approval(self):
        booking = self._booking('submitted')
        self.api_login(self.user)
        self.assertEqual(self._add(booking).status_code, 400)

    def test_validation_of_input(self):
        booking = self._booking()
        self.api_login(self.user)
        self.assertEqual(self._add(booking, name='').status_code, 400)

    def test_client_cannot_choose_the_source(self):
        booking = self._booking()
        self.api_login(self.user)
        for index, source in enumerate(('qr', 'card', 'ngawur')):
            res = self._add(booking, name='P%d' % index, identifier='S%d' % index, source=source)
            self.assertEqual(res.status_code, 201, res.text)
            self.assertEqual(res.json()['data']['attendee']['source'], 'manual')

    def test_same_name_without_number_is_rejected(self):
        booking = self._booking()
        self.api_login(self.user)
        self.assertEqual(self._add(booking, name='Tamu', identifier='').status_code, 201)
        res = self._add(booking, name=' tamu ', identifier='')
        self.assertEqual(res.status_code, 400, res.text)
        self.assertEqual(res.json()['error']['code'], 'validation_error')

    def test_other_user_cannot_see_or_add(self):
        booking = self._booking()
        self.api_login(self.other)
        self.assertEqual(self.api_get('/api/v1/bookings/%d/attendees' % booking.id).status_code, 404)
        self.assertEqual(self._add(booking).status_code, 404)

    def test_delete_attendee(self):
        booking = self._booking()
        self.api_login(self.user)
        attendee_id = self._add(booking).json()['data']['attendee']['id']
        res = self.api_delete('/api/v1/bookings/%d/attendees/%d' % (booking.id, attendee_id))
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()['data']['present'], 0)
        res = self.api_delete('/api/v1/bookings/%d/attendees/%d' % (booking.id, attendee_id))
        self.assertEqual(res.status_code, 404)

    def test_check_in_window(self):
        booking = self._booking()
        self.api_login(self.user)
        url = '/api/v1/bookings/%d/check-in' % booking.id
        with patch.object(fields.Datetime, 'now', return_value=START - timedelta(hours=2)):
            res = self.api_post(url)                       # terlalu awal
        self.assertEqual(res.status_code, 400, res.text)
        with patch.object(fields.Datetime, 'now', return_value=START - timedelta(minutes=5)):
            res = self.api_post(url)                       # dalam jendela check-in
            self.assertEqual(res.status_code, 200, res.text)
            self.assertTrue(res.json()['data']['checked_in_at'])
            self.assertFalse(res.json()['data']['can_check_in'])
            res = self.api_post(url)                       # check-in dua kali
        self.assertEqual(res.status_code, 400)