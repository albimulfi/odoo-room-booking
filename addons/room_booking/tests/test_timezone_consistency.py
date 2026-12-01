from datetime import datetime, timedelta
from unittest.mock import patch
from odoo import fields

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from .common_api import ApiHttpCase

UTC_0100 = datetime(2026, 12, 10, 1, 0)   # 08:00 WIB
UTC_0900 = datetime(2026, 12, 10, 9, 0)   # 16:00 WIB


@tagged('post_install', '-at_install')
class TestCampusTimezone(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Zona waktu akun sengaja UTC: aturan bisnis tidak boleh mengikutinya.
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        cls.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', 'Asia/Jakarta')
        cls.user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pemohon Zona', 'login': 'zona@kampus.test', 'email': 'zona@kampus.test',
            'groups_id': [(6, 0, [cls.env.ref('room_booking.group_room_booking_user').id])]})
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Zona', 'code': 'ZONA-1', 'capacity': 20,
            'opening_hour': 8.0, 'closing_hour': 17.0})

    def _booking(self, start):
        return self.env['room.booking'].create({
            'room_id': self.room.id, 'user_id': self.user.id, 'purpose': 'Tes zona waktu',
            'attendees': 5, 'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})

    def test_booking_at_opening_hour_is_accepted_even_if_account_tz_is_utc(self):
        booking = self._booking(UTC_0100)      # 08:00-10:00 WIB
        self.assertTrue(booking)

    def test_booking_outside_campus_hours_is_rejected(self):
        # 09:00-11:00 UTC tampak di dalam 08-17 bila dibaca sebagai UTC, padahal 16:00-18:00 WIB.
        with self.assertRaises(ValidationError) as ctx:
            self._booking(UTC_0900)
        self.assertIn('16:00', ctx.exception.args[0])

    def test_is_open_between_uses_campus_timezone(self):
        self.assertTrue(self.room._is_open_between(UTC_0100, UTC_0100 + timedelta(hours=2)))
        self.assertFalse(self.room._is_open_between(UTC_0900, UTC_0900 + timedelta(hours=2)))

    def test_changing_the_parameter_changes_the_rule(self):
        self.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', 'UTC')
        self.assertTrue(self._booking(UTC_0900))   # 09:00-11:00 di dalam 08-17 bila kampus berzona UTC

    def test_email_shows_campus_time_not_user_time(self):
        booking = self._booking(UTC_0100)
        template = self.env.ref('room_booking.mail_template_booking_decision')
        mail = self.env['mail.mail'].browse(template.send_mail(booking.id, force_send=False))
        self.assertIn('10/12/2026 08:00', mail.body_html)

    def test_dashboard_day_boundaries_follow_campus_timezone(self):
        # 18:00 UTC = 01:00 WIB tanggal 15: bagi kampus "hari ini" sudah tanggal 15.
        with patch.object(fields.Datetime, 'now', return_value=datetime(2026, 10, 14, 18, 0)):
            _now, day_start, day_end, month_start = self.env['room.booking.dashboard']._bounds()
        self.assertEqual(day_start, datetime(2026, 10, 14, 17, 0))
        self.assertEqual(day_end, datetime(2026, 10, 15, 17, 0))
        self.assertEqual(month_start, datetime(2026, 9, 30, 17, 0))


@tagged('post_install', '-at_install')
class TestCampusTimezoneApi(ApiHttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', 'Asia/Jakarta')
        cls.user = cls.create_api_user('Pemohon Zona API', 'zona_api@kampus.test')   # zona waktu akun kosong
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Zona API', 'code': 'ZONA-API', 'capacity': 20,
            'opening_hour': 8.0, 'closing_hour': 17.0})

    def test_time_without_offset_is_read_as_campus_time(self):
        day = (datetime.utcnow() + timedelta(days=3)).strftime('%Y-%m-%d')
        self.api_login(self.user)
        res = self.api_post('/api/v1/bookings', {
            'room_id': self.room.id, 'start': day + 'T08:00', 'end': day + 'T10:00',
            'purpose': 'Tes zona API', 'attendees': 3, 'submit': False})
        self.assertEqual(res.status_code, 201, res.text)
        data = res.json()['data']
        self.assertEqual(data['start'], day + 'T08:00+07:00')
        booking = self.env['room.booking'].browse(data['id'])
        self.assertEqual(booking.start_datetime, datetime.strptime(day + ' 01:00', '%Y-%m-%d %H:%M'))