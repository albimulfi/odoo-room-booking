from datetime import datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestRoomBookingDashboard(TransactionCase):
    NOW = datetime(2026, 10, 14, 10, 0)    # Rabu, 14 Oktober 2026, 10:00 UTC

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        cls.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', 'UTC')   # tes ini dihitung dalam UTC
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        g_user = cls.env.ref('room_booking.group_room_booking_user')
        g_approver = cls.env.ref('room_booking.group_room_booking_approver')
        cls.student = Users.create({
            'name': 'Mahasiswa Dash', 'login': 'dash_mhs@kampus.test', 'email': 'dash_mhs@kampus.test',
            'groups_id': [(6, 0, [g_user.id])]})
        cls.approver = Users.create({
            'name': 'Approver Dash', 'login': 'dash_app@kampus.test', 'email': 'dash_app@kampus.test',
            'groups_id': [(6, 0, [g_approver.id])]})
        cls.room_a = cls.env['room.room'].create({
            'name': 'Dash A', 'code': 'DASH-A', 'capacity': 50, 'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.room_b = cls.env['room.room'].create({
            'name': 'Dash B', 'code': 'DASH-B', 'capacity': 50, 'opening_hour': 0.0, 'closing_hour': 24.0})
        # nonaktifkan ruangan lain agar penyebut okupansi (jam buka) bisa dipastikan
        cls.env['room.room'].search([('id', 'not in', (cls.room_a | cls.room_b).ids)]).write({'active': False})

    def _booking(self, room, day_offset, start, end, state):
        """start dan end dalam jam (boleh pecahan), relatif terhadap tanggal NOW + day_offset."""
        base = datetime(2026, 10, 14) + timedelta(days=day_offset)
        booking = self.env['room.booking'].create({
            'room_id': room.id, 'user_id': self.student.id, 'purpose': 'Tes dashboard', 'attendees': 5,
            'start_datetime': base + timedelta(hours=start), 'end_datetime': base + timedelta(hours=end)})
        booking.write({'state': state})
        return booking

    def _prepare_data(self):
        self._booking(self.room_a, 0, 8, 9, 'done')            # hari ini, 1 jam
        self._booking(self.room_a, 0, 9.5, 11, 'approved')     # hari ini, sedang berlangsung, 1,5 jam
        self._booking(self.room_b, 0, 13, 14, 'submitted')     # hari ini, menunggu
        self._booking(self.room_b, 0, 6, 7, 'no_show')         # hari ini, tidak hadir
        self._booking(self.room_b, 0, 15, 16, 'cancelled')     # tidak dihitung
        self._booking(self.room_a, -1, 9, 10, 'no_show')       # kemarin, bulan yang sama
        self._booking(self.room_a, -1, 11, 12, 'done')         # kemarin, bulan yang sama
        self._booking(self.room_a, -24, 9, 10, 'done')         # bulan lalu, tidak dihitung
        self.env.flush_all()

    def _dashboard(self):
        return self.env['room.booking.dashboard'].with_user(self.approver).create({})

    def test_counts_for_today(self):
        self._prepare_data()
        with patch.object(fields.Datetime, 'now', return_value=self.NOW):
            dash = self._dashboard()
            self.assertEqual(dash.today_count, 4)       # selesai, disetujui, diajukan, tidak hadir
            self.assertEqual(dash.ongoing_count, 1)     # yang 09:30 - 11:00
            self.assertEqual(dash.pending_count, 1)     # yang diajukan (ruangan tanpa pengelola)

    def test_month_figures(self):
        self._prepare_data()
        with patch.object(fields.Datetime, 'now', return_value=self.NOW):
            dash = self._dashboard()
            self.assertEqual(dash.no_show_month, 2)                 # hari ini + kemarin
            self.assertAlmostEqual(dash.attendance_rate_month, 0.5)  # 2 hadir dari 4 yang sudah berlangsung

    def test_occupancy_today(self):
        self._prepare_data()
        with patch.object(fields.Datetime, 'now', return_value=self.NOW):
            dash = self._dashboard()
            # terpakai: 1 jam (selesai) + 1,5 jam (disetujui) dari 2 ruangan x 24 jam
            self.assertAlmostEqual(dash.occupancy_today, 2.5 / 48.0)

    def test_buttons_open_matching_bookings(self):
        self._prepare_data()
        with patch.object(fields.Datetime, 'now', return_value=self.NOW):
            dash = self._dashboard()
            Booking = self.env['room.booking']
            self.assertEqual(Booking.search_count(dash.action_view_today()['domain']), dash.today_count)
            self.assertEqual(Booking.search_count(dash.action_view_ongoing()['domain']), dash.ongoing_count)
            self.assertEqual(Booking.search_count(dash.action_view_pending()['domain']), dash.pending_count)
            self.assertEqual(Booking.search_count(dash.action_view_no_show()['domain']), dash.no_show_month)

    def test_empty_day_gives_zeroes(self):
        with patch.object(fields.Datetime, 'now', return_value=self.NOW):
            dash = self._dashboard()
            self.assertEqual((dash.today_count, dash.ongoing_count, dash.pending_count), (0, 0, 0))
            self.assertEqual(dash.attendance_rate_month, 0.0)
            self.assertEqual(dash.occupancy_today, 0.0)

    def test_only_approvers_can_open_dashboard(self):
        with self.assertRaises(AccessError):
            self.env['room.booking.dashboard'].with_user(self.student).create({})