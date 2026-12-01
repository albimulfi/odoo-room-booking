from datetime import date, datetime

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from ..tools import campus_time


@tagged('post_install', '-at_install')
class TestCampusTime(TransactionCase):

    def _set(self, value):
        self.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', value)

    def test_default_is_jakarta_when_parameter_is_missing(self):
        self.env['ir.config_parameter'].sudo().search([('key', '=', 'room_booking.timezone')]).unlink()
        self.assertEqual(campus_time.tz_name(self.env), 'Asia/Jakarta')

    def test_unknown_value_falls_back_to_jakarta(self):
        self._set('Bukan/ZonaWaktu')
        self.assertEqual(campus_time.tz_name(self.env), 'Asia/Jakarta')

    def test_parameter_can_be_changed(self):
        self._set('Asia/Makassar')
        self.assertEqual(campus_time.tz_name(self.env), 'Asia/Makassar')

    def test_to_local(self):
        self._set('Asia/Jakarta')
        local = campus_time.to_local(self.env, datetime(2026, 12, 10, 1, 0))
        self.assertEqual((local.day, local.hour), (10, 8))

    def test_local_midnight_utc(self):
        self._set('Asia/Jakarta')
        self.assertEqual(campus_time.local_midnight_utc(self.env, date(2026, 12, 10)),
                         datetime(2026, 12, 9, 17, 0))