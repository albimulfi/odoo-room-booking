from datetime import date, datetime
from unittest.mock import patch

from odoo import fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestClassScheduleInTodayDashboard(TransactionCase):
    MONDAY = datetime(2026, 12, 7, 3, 0)    # Senin 7 Des 2026, 10:00 WIB
    TUESDAY = datetime(2026, 12, 8, 3, 0)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        cls.room = cls.env['room.room'].create({
            'name': 'Kelas Dashboard', 'code': 'DSB-1', 'capacity': 40, 'opening_hour': 8.0, 'closing_hour': 18.0})
        cls.env['room.room'].search([('id', '!=', cls.room.id)]).write({'active': False})
        cls.env['room.class.schedule'].create({
            'name': 'Algoritma', 'room_id': cls.room.id, 'weekday': '0',    # Senin 08:00-10:00
            'start_time': 8.0, 'end_time': 10.0,
            'date_from': date(2026, 9, 1), 'date_to': date(2027, 1, 15)})

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', 'Asia/Jakarta')

    def _figures(self, now):
        with patch.object(fields.Datetime, 'now', return_value=now):
            dash = self.env['room.booking.dashboard'].create({})
            return dash.class_hours_today, dash.class_occupancy_today, dash.occupancy_today

    def test_class_hours_and_occupancy_today(self):
        hours, class_occupancy, occupancy = self._figures(self.MONDAY)
        self.assertAlmostEqual(hours, 2.0)
        self.assertAlmostEqual(class_occupancy, 0.2)    # 2 jam dari 10 jam buka
        self.assertEqual(occupancy, 0.0)                # kuliah bukan booking kegiatan

    def test_no_class_on_other_weekday(self):
        hours, class_occupancy, _occupancy = self._figures(self.TUESDAY)
        self.assertEqual((hours, class_occupancy), (0.0, 0.0))

    def test_events_do_not_change_class_figures(self):
        # Booking kegiatan Senin 12:00-14:00 WIB = 05:00-07:00 UTC
        booking = self.env['room.booking'].create({
            'room_id': self.room.id, 'user_id': self.env.user.id, 'purpose': 'Rapat', 'attendees': 5,
            'start_datetime': datetime(2026, 12, 7, 5, 0), 'end_datetime': datetime(2026, 12, 7, 7, 0)})
        booking.write({'state': 'approved'})
        hours, class_occupancy, occupancy = self._figures(self.MONDAY)
        self.assertAlmostEqual(occupancy, 0.2)          # hanya booking kegiatan
        self.assertAlmostEqual(class_occupancy, 0.2)    # hanya kuliah

    def test_equipment_does_not_dilute_class_occupancy(self):
        before = self._figures(self.MONDAY)
        self.env['room.room'].create({
            'name': 'Proyektor Dashboard', 'code': 'DSB-PRJ', 'room_type': 'equipment',
            'capacity': 1, 'opening_hour': 0.0, 'closing_hour': 24.0})
        self.assertEqual(self._figures(self.MONDAY), before)    # penyebut tetap hanya ruangan

    def test_form_title_is_readable(self):
        dash = self.env['room.booking.dashboard'].create({})
        self.assertEqual(dash.display_name, 'Kondisi Hari Ini')

    def test_opening_the_menu_again_reuses_the_users_record(self):
        Dashboard = self.env['room.booking.dashboard']
        first = Dashboard.action_open_dashboard()['res_id']
        second = Dashboard.action_open_dashboard()['res_id']
        self.assertEqual(first, second)