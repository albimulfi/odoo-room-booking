from datetime import datetime, time, timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestRoomBookingReport(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        cls.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', 'UTC')  # tes ini dihitung dalam UTC
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        g_user = cls.env.ref('room_booking.group_room_booking_user')
        g_approver = cls.env.ref('room_booking.group_room_booking_approver')
        cls.student = Users.create({
            'name': 'Mahasiswa Lap', 'login': 'lap_mhs@kampus.test', 'email': 'lap_mhs@kampus.test',
            'groups_id': [(6, 0, [g_user.id])]})
        cls.approver = Users.create({
            'name': 'Approver Lap', 'login': 'lap_app@kampus.test', 'email': 'lap_app@kampus.test',
            'groups_id': [(6, 0, [g_approver.id])]})
        cls.small = cls.env['room.room'].create({
            'name': 'Ruang Kecil', 'code': 'LAP-S', 'capacity': 10,
            'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.big = cls.env['room.room'].create({
            'name': 'Ruang Besar', 'code': 'LAP-B', 'capacity': 40,
            'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.day = datetime.combine(fields.Date.today() - timedelta(days=2), time(0, 0))

    def _booking(self, room, start_h, state, attendees=5):
        booking = self.env['room.booking'].create({
            'room_id': room.id, 'user_id': self.student.id, 'purpose': 'Tes laporan',
            'attendees': attendees,
            'start_datetime': self.day + timedelta(hours=start_h),
            'end_datetime': self.day + timedelta(hours=start_h + 2),
        })
        booking.write({'state': state})
        self.env.flush_all()   # kirim perubahan ke database, karena laporan membaca langsung dari sana
        return booking

    def _aggregate(self, room, aggregates):
        """Hitung agregat laporan untuk satu ruangan, tanpa pengelompokan."""
        rows = self.env['room.booking.report']._read_group(
            [('room_id', '=', room.id)], groupby=[], aggregates=aggregates)
        return rows[0]

    def test_draft_is_excluded_until_submitted(self):
        booking = self._booking(self.small, 9, 'draft')
        self.assertFalse(self.env['room.booking.report'].search([('booking_id', '=', booking.id)]))
        booking.write({'state': 'submitted'})
        self.env.flush_all()
        self.assertTrue(self.env['room.booking.report'].search([('booking_id', '=', booking.id)]))

    def test_booking_count_and_hours(self):
        self._booking(self.small, 8, 'done')
        self._booking(self.small, 11, 'approved')
        self._booking(self.small, 14, 'cancelled')
        self._booking(self.big, 9, 'done')
        count, hours = self._aggregate(self.small, ['nbr:sum', 'hours:sum'])
        self.assertEqual(count, 3)
        self.assertAlmostEqual(hours, 6.0)   # tiap booking berdurasi 2 jam
        count_big, = self._aggregate(self.big, ['nbr:sum'])
        self.assertEqual(count_big, 1)

    def test_attendance_rate_counts_only_finished_bookings(self):
        for hour in (8, 10, 12):
            self._booking(self.small, hour, 'done')
        self._booking(self.small, 14, 'no_show')
        self._booking(self.small, 16, 'rejected')      # tidak ikut dihitung
        self._booking(self.small, 18, 'approved')      # belum berlangsung, tidak ikut
        rate, attended, no_show = self._aggregate(
            self.small, ['attendance_rate:avg', 'attended:sum', 'no_show:sum'])
        self.assertAlmostEqual(rate, 0.75)             # 3 hadir dari 4 yang sudah berlangsung
        self.assertEqual(attended, 3)
        self.assertEqual(no_show, 1)

    def test_capacity_usage_averages_planned_attendance(self):
        self._booking(self.big, 8, 'approved', attendees=10)    # 10 / 40 = 0.25
        self._booking(self.big, 11, 'done', attendees=30)       # 30 / 40 = 0.75
        self._booking(self.big, 14, 'no_show', attendees=40)    # tidak ikut dihitung
        usage, = self._aggregate(self.big, ['capacity_usage:avg'])
        self.assertAlmostEqual(usage, 0.5)

    def test_only_approvers_can_read_report(self):
        self._booking(self.small, 9, 'submitted')
        with self.assertRaises(AccessError):
            self.env['room.booking.report'].with_user(self.student).search([])
        self.assertTrue(self.env['room.booking.report'].with_user(self.approver).search_count([]) >= 1)

    def test_group_by_month_works(self):
        self._booking(self.small, 9, 'done')
        data = self.env['room.booking.report']._read_group(
            [('room_id', '=', self.small.id)], groupby=['start_datetime:month'], aggregates=['nbr:sum'])
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0][1], 1)

    # ---------------- hari dan jam (R2) ----------------
    def _report_row_at(self, start):
        booking = self.env['room.booking'].create({
            'room_id': self.small.id, 'user_id': self.student.id, 'purpose': 'Tes jam',
            'attendees': 5, 'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        booking.write({'state': 'submitted'})
        self.env.flush_all()
        return self.env['room.booking.report'].search([('booking_id', '=', booking.id)])

    def _set_report_timezone(self, tz):
        self.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', tz)
        self.env['room.booking.report'].init()   # bangun ulang SQL view dengan zona waktu baru

    def test_weekday_and_hour_follow_campus_timezone(self):
        # 2026-10-14 02:00 UTC = Rabu 09:00 WIB
        self._set_report_timezone('Asia/Jakarta')
        row = self._report_row_at(datetime(2026, 10, 14, 2, 0))
        self.assertEqual(row.weekday, '3')
        self.assertEqual(row.hour_slot, '09:00')

    def test_weekday_rolls_over_with_timezone(self):
        # 2026-10-14 20:00 UTC = Kamis 03:00 WIB, hari berganti
        self._set_report_timezone('Asia/Jakarta')
        row = self._report_row_at(datetime(2026, 10, 14, 20, 0))
        self.assertEqual(row.weekday, '4')
        self.assertEqual(row.hour_slot, '03:00')

    def test_report_timezone_parameter_can_be_changed(self):
        self._set_report_timezone('UTC')
        row = self._report_row_at(datetime(2026, 10, 14, 2, 0))
        self.assertEqual(row.hour_slot, '02:00')

    def test_invalid_report_timezone_falls_back_to_jakarta(self):
        self._set_report_timezone('Bukan/ZonaWaktu')
        row = self._report_row_at(datetime(2026, 10, 14, 2, 0))
        self.assertEqual(row.hour_slot, '09:00')

    def test_report_uses_present_count(self):
        booking = self._booking(self.big, 8, 'approved', attendees=3)
        for i in range(2):
            self.env['room.booking.attendee'].create({
                'booking_id': booking.id, 'name': 'Peserta %s' % i, 'identifier': 'NIM%s' % i})
        booking.write({'state': 'done'})
        self.env.flush_all()
        row = self.env['room.booking.report'].search([('booking_id', '=', booking.id)])
        self.assertEqual(row.attendees, 3)
        self.assertEqual(row.present_count, 2)

