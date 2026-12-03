from datetime import datetime, timedelta

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

START = datetime(2026, 12, 10, 8, 0)    # acara 08:00-10:00 UTC
END = datetime(2026, 12, 10, 10, 0)


@tagged('post_install', '-at_install')
class TestRoomBookingQrCheckin(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make_user(name, login, number=False):
            return Users.create({
                'name': name, 'login': login, 'email': login, 'room_campus_number': number,
                'groups_id': [(6, 0, [cls.env.ref('room_booking.group_room_booking_user').id])]})

        cls.owner = make_user('Pemohon QR', 'qr_owner@kampus.test')
        cls.budi = make_user('Budi QR', 'qr_budi@kampus.test', '9023001')
        cls.cici = make_user('Cici QR', 'qr_cici@kampus.test', '9023002')
        cls.dedi = make_user('Dedi QR', 'qr_dedi@kampus.test', '9023003')
        cls.no_number = make_user('Tanpa Nomor QR', 'qr_nonomor@kampus.test')
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang QR', 'code': 'QR-1', 'capacity': 2,
            'opening_hour': 0.0, 'closing_hour': 24.0})

    def _booking(self, state='approved'):
        booking = self.env['room.booking'].create({
            'room_id': self.room.id, 'user_id': self.owner.id, 'purpose': 'Tes QR',
            'attendees': 2, 'start_datetime': START, 'end_datetime': END})
        booking.write({'state': state})
        return booking

    def test_secret_is_created_once_and_reset_invalidates_codes(self):
        Booking = self.env['room.booking']
        booking = self._booking()
        self.assertFalse(booking.checkin_token)
        code = booking._checkin_code(START)
        secret = booking.checkin_token
        self.assertTrue(secret)
        self.assertEqual(booking._checkin_code(START), code)        # rahasia tidak dibuat ulang
        self.assertEqual(booking.checkin_token, secret)
        self.assertEqual(Booking._find_by_checkin_code(code, START), booking)
        booking._reset_checkin_token()
        self.assertNotEqual(booking._checkin_code(START), code)
        self.assertFalse(Booking._find_by_checkin_code(code, START))   # kode lama tidak berlaku lagi

    def test_unknown_or_malformed_code_finds_nothing(self):
        Booking = self.env['room.booking']
        booking = self._booking()
        code = booking._checkin_code(START)
        tampered = code[:-1] + ('0' if code[-1] != '0' else '1')
        for bad in ('tidak-ada', False, 'x' * 200, '1-xyz', '99999999-' + 'a' * 20, tampered):
            with self.subTest(code=bad):
                self.assertFalse(Booking._find_by_checkin_code(bad, START))

    def test_code_rotates_every_minute_and_the_previous_one_still_works(self):
        Booking = self.env['room.booking']
        booking = self._booking()
        first = booking._checkin_code(START)
        self.assertEqual(booking._checkin_code(START + timedelta(seconds=59)), first)
        second = booking._checkin_code(START + timedelta(seconds=60))
        self.assertNotEqual(second, first)
        self.assertEqual(Booking._find_by_checkin_code(first, START + timedelta(seconds=60)), booking)
        self.assertEqual(Booking._find_by_checkin_code(first, START + timedelta(seconds=119)), booking)
        self.assertFalse(Booking._find_by_checkin_code(first, START + timedelta(seconds=120)))
        self.assertFalse(Booking._find_by_checkin_code(second, START))   # kode jendela depan ditolak

    def test_rotation_length_follows_the_parameter(self):
        params = self.env['ir.config_parameter'].sudo()
        booking = self._booking()
        self.assertEqual(booking._checkin_seconds_left(START + timedelta(seconds=15)), 45)
        params.set_param('room_booking.qr_rotation_seconds', '30')
        self.assertEqual(booking._checkin_seconds_left(START + timedelta(seconds=10)), 20)
        self.assertNotEqual(booking._checkin_code(START), booking._checkin_code(START + timedelta(seconds=30)))
        params.set_param('room_booking.qr_rotation_seconds', '1')    # terlalu pendek: dibatasi 10 detik
        self.assertEqual(booking._checkin_window(START)[1], 10)

    def test_window_status(self):
        booking = self._booking()
        self.assertEqual(booking._qr_window_status(START - timedelta(minutes=16)), 'not_yet')
        self.assertEqual(booking._qr_window_status(START - timedelta(minutes=15)), 'open')
        self.assertEqual(booking._qr_window_status(END), 'open')
        self.assertEqual(booking._qr_window_status(END + timedelta(minutes=1)), 'closed')
        booking.write({'state': 'cancelled'})
        self.assertEqual(booking._qr_window_status(START), 'unavailable')

    def test_scan_records_name_and_number_from_the_account(self):
        booking = self._booking()
        attendee, already = booking._register_qr_attendee(self.budi, now=START)
        self.assertFalse(already)
        self.assertEqual(
            (attendee.name, attendee.identifier, attendee.user_id, attendee.source),
            ('Budi QR', '9023001', self.budi, 'qr'))
        self.assertEqual(booking.attendee_count, 1)

    def test_scanning_twice_does_not_duplicate(self):
        booking = self._booking()
        first, _already = booking._register_qr_attendee(self.budi, now=START)
        again, already = booking._register_qr_attendee(self.budi, now=START)
        self.assertTrue(already)
        self.assertEqual(again, first)
        self.assertEqual(booking.attendee_count, 1)

    def test_account_without_campus_number_is_rejected(self):
        booking = self._booking()
        with self.assertRaisesRegex(ValidationError, 'NIM'):
            booking._register_qr_attendee(self.no_number, now=START)
        self.assertEqual(booking.attendee_count, 0)

    def test_scan_outside_window_is_rejected(self):
        booking = self._booking()
        for now in (START - timedelta(hours=1), END + timedelta(minutes=5)):
            with self.assertRaises(ValidationError):
                booking._register_qr_attendee(self.budi, now=now)
        self.assertEqual(booking.attendee_count, 0)

    def test_scan_on_unapproved_booking_is_rejected(self):
        booking = self._booking('submitted')
        with self.assertRaises(ValidationError):
            booking._register_qr_attendee(self.budi, now=START)

    def test_scan_respects_room_capacity(self):
        booking = self._booking()
        booking._register_qr_attendee(self.budi, now=START)
        booking._register_qr_attendee(self.cici, now=START)
        with self.assertRaises(ValidationError):
            booking._register_qr_attendee(self.dedi, now=START)
        self.assertEqual(booking.attendee_count, 2)