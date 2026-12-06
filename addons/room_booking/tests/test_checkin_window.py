from datetime import datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

START = datetime(2026, 12, 10, 8, 0)
END = datetime(2026, 12, 10, 10, 0)
PARAM = 'room_booking.checkin_early_minutes'


@tagged('post_install', '-at_install')
class TestCheckinWindowParameter(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        cls.owner = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pemohon Jendela', 'login': 'jendela_owner@kampus.test',
            'email': 'jendela_owner@kampus.test',
            'groups_id': [(6, 0, [cls.env.ref('room_booking.group_room_booking_user').id])]})
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Jendela', 'code': 'JND-1', 'capacity': 5,
            'opening_hour': 0.0, 'closing_hour': 24.0})

    def _booking(self):
        booking = self.env['room.booking'].create({
            'room_id': self.room.id, 'user_id': self.owner.id, 'purpose': 'Tes jendela',
            'attendees': 2, 'start_datetime': START, 'end_datetime': END})
        booking.write({'state': 'approved'})
        return booking

    def _param(self, value):
        self.env['ir.config_parameter'].sudo().set_param(PARAM, value)

    def _check_in(self, booking, minutes_before):
        moment = START - timedelta(minutes=minutes_before)
        with patch.object(fields.Datetime, 'now', return_value=moment):
            booking.action_check_in()

    def test_value_and_fallbacks(self):
        Booking = self.env['room.booking']
        self._param(False)
        self.assertEqual(Booking._get_checkin_early_minutes(), 15)
        self._param('30')
        self.assertEqual(Booking._get_checkin_early_minutes(), 30)
        self._param('0')
        self.assertEqual(Booking._get_checkin_early_minutes(), 0)
        self._param('abc')
        self.assertEqual(Booking._get_checkin_early_minutes(), 15)
        self._param('-5')
        self.assertEqual(Booking._get_checkin_early_minutes(), 0)

    def test_default_window_is_fifteen_minutes(self):
        self._param(False)
        booking = self._booking()
        with self.assertRaises(ValidationError):
            self._check_in(booking, 20)
        self._check_in(booking, 10)
        self.assertTrue(booking.check_in_datetime)

    def test_longer_window_opens_check_in_earlier(self):
        self._param('30')
        booking = self._booking()
        with self.assertRaises(ValidationError) as cm:
            self._check_in(booking, 40)
        self.assertIn('30 menit', str(cm.exception))
        self._check_in(booking, 20)
        self.assertTrue(booking.check_in_datetime)

    def test_zero_window_opens_at_start(self):
        self._param('0')
        booking = self._booking()
        with self.assertRaises(ValidationError):
            self._check_in(booking, 1)
        self._check_in(booking, 0)
        self.assertTrue(booking.check_in_datetime)

    def test_qr_window_follows_the_parameter(self):
        self._param('30')
        booking = self._booking()
        self.assertEqual(booking._qr_window()[0], START - timedelta(minutes=30))
        self.assertEqual(booking._qr_window_status(START - timedelta(minutes=20)), 'open')
        self.assertEqual(booking._qr_window_status(START - timedelta(minutes=40)), 'not_yet')