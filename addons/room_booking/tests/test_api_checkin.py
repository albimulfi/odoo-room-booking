from datetime import datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import tagged

from .common_api import ApiHttpCase

START = datetime(2026, 12, 10, 8, 0)
END = datetime(2026, 12, 10, 10, 0)
LAT, LON = -6.3100, 106.7950


@tagged('post_install', '-at_install')
class TestRoomBookingApiCheckin(ApiHttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner = cls.create_api_user('Pemohon QR API', 'qr_owner_api@kampus.test')
        cls.stranger = cls.create_api_user('Orang Lain QR', 'qr_stranger_api@kampus.test')
        cls.guest = cls.create_api_user('Peserta QR API', 'qr_guest_api@kampus.test')
        cls.guest.write({'room_campus_number': '9024001'})
        cls.no_number = cls.create_api_user('Tanpa NIM API', 'qr_nonim_api@kampus.test')
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang QR API', 'code': 'QR-API', 'capacity': 3,
            'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.booking = cls.env['room.booking'].create({
            'room_id': cls.room.id, 'user_id': cls.owner.id, 'purpose': 'Rapat QR',
            'attendees': 3, 'start_datetime': START, 'end_datetime': END})
        cls.booking.write({'state': 'approved'})

    def _at(self, moment):
        return patch.object(fields.Datetime, 'now', return_value=moment)

    def _code(self, moment):
        return self.booking._checkin_code(moment)

    def _scan(self, code, **body):
        return self.api_post('/api/v1/checkin/%s' % code, body)

    def test_qr_requires_login(self):
        res = self.api_get('/api/v1/bookings/%d/qr' % self.booking.id)
        self.assertEqual(res.status_code, 401)

    def test_owner_gets_qr_payload(self):
        self.api_login(self.owner)
        res = self.api_get('/api/v1/bookings/%d/qr' % self.booking.id)
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()['data']
        self.assertIn('/booking#/checkin/' + data['token'], data['url'])
        self.assertTrue(data['token'].startswith('%d-' % self.booking.id))
        self.assertTrue(data['image_url'].startswith('/report/barcode?'))
        self.assertEqual(data['rotates_every'], 60)
        self.assertTrue(1 <= data['expires_in'] <= 60)
        self.assertEqual(data['scanned'], 0)
        # kode yang baru dibagikan dikenali server
        self.assertEqual(self.api_get('/api/v1/checkin/%s' % data['token']).status_code, 200)

    def test_only_owner_can_get_qr(self):
        self.api_login(self.stranger)
        res = self.api_get('/api/v1/bookings/%d/qr' % self.booking.id)
        self.assertIn(res.status_code, (403, 404))

    def test_qr_unavailable_until_approved(self):
        self.booking.write({'state': 'cancelled'})
        self.api_login(self.owner)
        res = self.api_get('/api/v1/bookings/%d/qr' % self.booking.id)
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json()['error']['code'], 'qr_unavailable')

    def test_checkin_requires_login(self):
        code = self._code(START)
        with self._at(START):
            self.assertEqual(self.api_get('/api/v1/checkin/%s' % code).status_code, 401)
            self.assertEqual(self._scan(code).status_code, 401)
        self.assertFalse(self.booking.attendee_ids)

    def test_info_shows_status_and_who_you_are(self):
        self.api_login(self.guest)
        with self._at(START):
            res = self.api_get('/api/v1/checkin/%s' % self._code(START))
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()['data']
        self.assertEqual(data['status'], 'open')
        self.assertEqual(data['room'], 'Ruang QR API')
        self.assertEqual(data['you'], {'name': 'Peserta QR API', 'identifier': '9024001'})
        early = START - timedelta(hours=2)
        with self._at(early):
            res = self.api_get('/api/v1/checkin/%s' % self._code(early))
        self.assertEqual(res.json()['data']['status'], 'not_yet')

    def test_scan_uses_the_account_and_ignores_what_the_client_sends(self):
        self.api_login(self.guest)
        code = self._code(START)
        with self._at(START):
            res = self._scan(code, name='Nama Palsu', identifier='0000', source='manual')
            self.assertEqual(res.status_code, 201, res.text)
            data = res.json()['data']
            self.assertEqual((data['name'], data['identifier']), ('Peserta QR API', '9024001'))
            self.assertFalse(data['already_recorded'])
            again = self._scan(code)
            self.assertEqual(again.status_code, 200, again.text)
            self.assertTrue(again.json()['data']['already_recorded'])
        attendee = self.booking.attendee_ids
        self.assertEqual(len(attendee), 1)
        self.assertEqual((attendee.source, attendee.user_id), ('qr', self.guest))

    def test_scan_without_campus_number_is_rejected(self):
        self.api_login(self.no_number)
        with self._at(START):
            res = self._scan(self._code(START))
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()['error']['code'], 'validation_error')
        self.assertIn('NIM', res.json()['error']['message'])
        self.assertFalse(self.booking.attendee_ids)

    def test_scan_outside_window_is_rejected(self):
        self.api_login(self.guest)
        late = END + timedelta(hours=1)
        with self._at(late):
            res = self._scan(self._code(late))
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()['error']['code'], 'validation_error')
        self.assertFalse(self.booking.attendee_ids)

    def test_unknown_code_is_not_found(self):
        self.api_login(self.guest)
        self.assertEqual(self.api_get('/api/v1/checkin/tidak-ada').status_code, 404)
        self.assertEqual(self._scan('tidak-ada').status_code, 404)

    def test_reset_invalidates_old_code(self):
        old = self.booking._checkin_code()
        self.api_login(self.owner)
        res = self.api_post('/api/v1/bookings/%d/qr/reset' % self.booking.id)
        self.assertEqual(res.status_code, 200, res.text)
        self.assertNotEqual(res.json()['data']['token'], old)
        self.assertEqual(self.api_get('/api/v1/checkin/%s' % old).status_code, 404)

    def test_previous_code_is_accepted_once_and_older_ones_are_not(self):
        self.api_login(self.guest)
        code = self._code(START)
        with self._at(START + timedelta(seconds=60)):
            self.assertEqual(self.api_get('/api/v1/checkin/%s' % code).status_code, 200)
        with self._at(START + timedelta(seconds=120)):
            res = self.api_get('/api/v1/checkin/%s' % code)
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json()['error']['code'], 'not_found')

    def _geo_booking(self):
        room = self.env['room.room'].create({
            'name': 'Ruang Geo API', 'code': 'GEO-API', 'capacity': 5,
            'opening_hour': 0.0, 'closing_hour': 24.0,
            'checkin_geo_required': True, 'latitude': LAT, 'longitude': LON, 'geo_radius': 100})
        booking = self.env['room.booking'].create({
            'room_id': room.id, 'user_id': self.owner.id, 'purpose': 'Rapat Geo',
            'attendees': 3, 'start_datetime': START, 'end_datetime': END})
        booking.write({'state': 'approved'})
        return booking

    def test_info_tells_whether_location_is_required(self):
        geo_booking = self._geo_booking()
        self.api_login(self.guest)
        with self._at(START):
            plain = self.api_get('/api/v1/checkin/%s' % self._code(START))
            geo = self.api_get('/api/v1/checkin/%s' % geo_booking._checkin_code(START))
        self.assertFalse(plain.json()['data']['geo_required'])
        self.assertTrue(geo.json()['data']['geo_required'])

    def test_scan_without_location_is_rejected_when_required(self):
        geo_booking = self._geo_booking()
        self.api_login(self.guest)
        with self._at(START):
            res = self._scan(geo_booking._checkin_code(START))
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()['error']['code'], 'validation_error')
        self.assertIn('lokasi', res.json()['error']['message'])
        self.assertFalse(geo_booking.attendee_ids)

    def test_scan_far_away_is_rejected_and_near_is_accepted(self):
        geo_booking = self._geo_booking()
        code = geo_booking._checkin_code(START)
        self.api_login(self.guest)
        with self._at(START):
            far = self._scan(code, latitude=LAT + 0.01, longitude=LON, accuracy=10)
            self.assertEqual(far.status_code, 400, far.text)
            self.assertIn('radius', far.json()['error']['message'])
            self.assertFalse(geo_booking.attendee_ids)
            near = self._scan(code, latitude=LAT + 0.0003, longitude=LON, accuracy=10)
            self.assertEqual(near.status_code, 201, near.text)
        self.assertEqual(len(geo_booking.attendee_ids), 1)

    def test_invalid_coordinates_are_rejected(self):
        geo_booking = self._geo_booking()
        code = geo_booking._checkin_code(START)
        self.api_login(self.guest)
        bad_bodies = (
            {'latitude': 'abc', 'longitude': LON},
            {'latitude': 91, 'longitude': LON},
            {'latitude': LAT},                       # bujur tidak dikirim
            {'latitude': LAT, 'longitude': LON, 'accuracy': -5},
            {'latitude': True, 'longitude': LON},
        )
        with self._at(START):
            for body in bad_bodies:
                with self.subTest(body=body):
                    res = self._scan(code, **body)
                    self.assertEqual(res.status_code, 400, res.text)
                    self.assertEqual(res.json()['error']['code'], 'invalid_parameter')
        self.assertFalse(geo_booking.attendee_ids)

    def test_location_is_ignored_when_room_does_not_require_it(self):
        self.api_login(self.guest)
        with self._at(START):
            res = self._scan(self._code(START), latitude=LAT + 5, longitude=LON, accuracy=10)
        self.assertEqual(res.status_code, 201, res.text)

    def test_losing_a_simultaneous_check_in_gets_a_retryable_answer(self):
        # Peserta lain sudah memakai nomor urut 1. Patch membuat peserta ini ikut memilih nomor 1,
        # persis seperti dua permintaan serentak yang sama-sama melihat data lama.
        self.env['room.booking.attendee'].create({
            'booking_id': self.booking.id, 'name': 'Sudah Hadir', 'identifier': '9099001'})
        self.api_login(self.guest)
        attendee_model = type(self.env['room.booking.attendee'])
        with self._at(START), patch.object(attendee_model, '_first_free_seq', return_value=1):
            res = self._scan(self._code(START))
        self.assertEqual(res.status_code, 409, res.text)
        self.assertEqual(res.json()['error']['code'], 'busy')
        self.assertEqual(len(self.booking.attendee_ids), 1)
        with self._at(START):    # permintaan berikutnya melihat data terbaru dan berhasil
            retry = self._scan(self._code(START))
        self.assertEqual(retry.status_code, 201, retry.text)