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
        cls.owner = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pemohon QR', 'login': 'qr_owner@kampus.test', 'email': 'qr_owner@kampus.test',
            'groups_id': [(6, 0, [cls.env.ref('room_booking.group_room_booking_user').id])]})
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang QR', 'code': 'QR-1', 'capacity': 2,
            'opening_hour': 0.0, 'closing_hour': 24.0})

    def _booking(self, state='approved'):
        booking = self.env['room.booking'].create({
            'room_id': self.room.id, 'user_id': self.owner.id, 'purpose': 'Tes QR',
            'attendees': 2, 'start_datetime': START, 'end_datetime': END})
        booking.write({'state': state})
        return booking

    def test_token_is_created_once_and_found(self):
        booking = self._booking()
        self.assertFalse(booking.checkin_token)
        booking._ensure_checkin_token()
        token = booking.checkin_token
        self.assertTrue(token)
        booking._ensure_checkin_token()
        self.assertEqual(booking.checkin_token, token)
        self.assertEqual(self.env['room.booking']._find_by_checkin_token(token), booking)
        booking._reset_checkin_token()
        self.assertNotEqual(booking.checkin_token, token)
        self.assertFalse(self.env['room.booking']._find_by_checkin_token(token))

    def test_unknown_or_empty_token_finds_nothing(self):
        Booking = self.env['room.booking']
        self.assertFalse(Booking._find_by_checkin_token('tidak-ada'))
        self.assertFalse(Booking._find_by_checkin_token(False))
        self.assertFalse(Booking._find_by_checkin_token('x' * 200))

    def test_window_status(self):
        booking = self._booking()
        self.assertEqual(booking._qr_window_status(START - timedelta(minutes=16)), 'not_yet')
        self.assertEqual(booking._qr_window_status(START - timedelta(minutes=15)), 'open')
        self.assertEqual(booking._qr_window_status(END), 'open')
        self.assertEqual(booking._qr_window_status(END + timedelta(minutes=1)), 'closed')
        booking.write({'state': 'cancelled'})
        self.assertEqual(booking._qr_window_status(START), 'unavailable')

    def test_scan_records_attendee_with_qr_source(self):
        booking = self._booking()
        attendee, already = booking._register_qr_attendee('Budi', '2023001', now=START)
        self.assertFalse(already)
        self.assertEqual(attendee.source, 'qr')
        self.assertEqual(booking.attendee_count, 1)

    def test_scanning_twice_does_not_duplicate(self):
        booking = self._booking()
        first, _already = booking._register_qr_attendee('Budi', '2023001', now=START)
        again, already = booking._register_qr_attendee('Budi', '2023001', now=START)
        self.assertTrue(already)
        self.assertEqual(again, first)
        self.assertEqual(booking.attendee_count, 1)

    def test_scan_outside_window_is_rejected(self):
        booking = self._booking()
        for now in (START - timedelta(hours=1), END + timedelta(minutes=5)):
            with self.assertRaises(ValidationError):
                booking._register_qr_attendee('Budi', '2023001', now=now)
        self.assertEqual(booking.attendee_count, 0)

    def test_scan_on_unapproved_booking_is_rejected(self):
        booking = self._booking('submitted')
        with self.assertRaises(ValidationError):
            booking._register_qr_attendee('Budi', '2023001', now=START)

    def test_scan_respects_room_capacity(self):
        booking = self._booking()
        booking._register_qr_attendee('A', '1', now=START)
        booking._register_qr_attendee('B', '2', now=START)
        with self.assertRaises(ValidationError):
            booking._register_qr_attendee('C', '3', now=START)
        self.assertEqual(booking.attendee_count, 2)