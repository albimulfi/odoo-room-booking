import re

from datetime import date, datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import file_path


@tagged('post_install', '-at_install')
class TestRoomBookingBoard(TransactionCase):
    NOW = datetime(2026, 10, 14, 10, 0)    # Rabu, 14 Oktober 2026, 10:00 UTC

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        cls.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', 'UTC')  # tes ini dihitung dalam UTC
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        g_user = cls.env.ref('room_booking.group_room_booking_user')
        g_approver = cls.env.ref('room_booking.group_room_booking_approver')
        cls.student = Users.create({
            'name': 'Mahasiswa Board', 'login': 'board_mhs@kampus.test', 'email': 'board_mhs@kampus.test',
            'room_campus_role': 'student',
            'groups_id': [(6, 0, [g_user.id])]})
        cls.lecturer = Users.create({
            'name': 'Dosen Board', 'login': 'board_dosen@kampus.test', 'email': 'board_dosen@kampus.test',
            'room_campus_role': 'lecturer',
            'groups_id': [(6, 0, [g_user.id])]})
        cls.org = cls.env['room.organization'].create({'name': 'HIMA Board'})
        cls.approver = Users.create({
            'name': 'Approver Board', 'login': 'board_app@kampus.test', 'email': 'board_app@kampus.test',
            'groups_id': [(6, 0, [g_approver.id])]})
        cls.room_a = cls.env['room.room'].create({
            'name': 'Board A', 'code': 'BRD-A', 'capacity': 50, 'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.room_b = cls.env['room.room'].create({
            'name': 'Board B', 'code': 'BRD-B', 'capacity': 50, 'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.env['room.room'].search([('id', 'not in', (cls.room_a | cls.room_b).ids)]).write({'active': False})
        # Tes ini menghitung angka mutlak: kosongkan data yang sudah ada (misalnya data demo).
        # Perubahan ada di dalam transaksi tes dan dibatalkan otomatis di akhir kelas.
        cls.env.cr.execute('DELETE FROM room_booking_attendee')
        cls.env.cr.execute('DELETE FROM room_booking')
        cls.env.cr.execute('DELETE FROM room_class_schedule')
        cls.env.invalidate_all()

    def _booking(self, room, day_offset, start, end, state, user=None, organization=None):
        base = datetime(2026, 10, 14) + timedelta(days=day_offset)
        booking = self.env['room.booking'].create({
            'room_id': room.id, 'user_id': (user or self.student).id, 'purpose': 'Tes board', 'attendees': 5,
            'organization_id': organization.id if organization else False,
            'start_datetime': base + timedelta(hours=start), 'end_datetime': base + timedelta(hours=end)})
        booking.write({'state': state})
        return booking

    def _item(self, name, room_type):
        return self.env['room.room'].create({
            'name': name, 'code': 'ITM-%s' % name.replace(' ', '').upper(), 'room_type': room_type,
            'capacity': 10, 'opening_hour': 0.0, 'closing_hour': 24.0})

    def _prepare_data(self):
        self._booking(self.room_a, 0, 8, 9, 'done')            # hari ini, 1 jam
        self._booking(self.room_a, 0, 9.5, 11, 'approved')     # hari ini, sedang berlangsung, 1,5 jam
        self._booking(self.room_b, 0, 13, 14, 'submitted')     # hari ini, menunggu
        self._booking(self.room_b, 0, 6, 7, 'no_show')         # hari ini, tidak hadir
        self._booking(self.room_b, 0, 15, 16, 'cancelled')     # dihitung di status, bukan di pemakaian
        self._booking(self.room_a, -1, 9, 10, 'no_show')       # kemarin, bulan yang sama
        self._booking(self.room_a, -1, 11, 12, 'done')         # kemarin, bulan yang sama
        self._booking(self.room_a, -24, 9, 10, 'done')         # 20 September, bulan lalu
        self.env.flush_all()

    def _data(self, period='month', user=None):
        with patch.object(fields.Datetime, 'now', return_value=self.NOW):
            return self.env['room.booking.board'].with_user(user or self.approver).get_data(period)

    def test_only_approver_can_read(self):
        with self.assertRaises(AccessError):
            self._data(user=self.student)

    def test_unknown_period_is_rejected(self):
        with self.assertRaises(UserError):
            self._data('tahun_depan')

    def test_realtime_figures_reuse_today_dashboard(self):
        self._prepare_data()
        now = self._data()['now']
        self.assertEqual(now['today'], 4)       # selesai, disetujui, diajukan, tidak hadir
        self.assertEqual(now['ongoing'], 1)
        self.assertEqual(now['pending'], 1)

    def test_reading_the_board_does_not_create_dashboard_records(self):
        self._prepare_data()
        Dashboard = self.env['room.booking.dashboard'].sudo()
        before = Dashboard.search_count([])
        self._data()
        self._data('last_month')
        self.assertEqual(Dashboard.search_count([]), before)

    def test_average_capacity_usage_matches_the_report_rows(self):
        self._prepare_data()
        with patch.object(fields.Datetime, 'now', return_value=self.NOW):
            _first, start, end = self.env['room.booking.board']._period_bounds('month')
        rows = self.env['room.booking.report'].search([
            ('start_datetime', '>=', start), ('start_datetime', '<', end),
            ('state', 'in', ('approved', 'done'))])
        values = [value for value in rows.mapped('capacity_usage') if value]
        self.assertTrue(values)
        self.assertAlmostEqual(self._data()['stats']['avg_usage'], sum(values) / len(values), places=6)

    def test_average_capacity_usage_is_none_not_false_when_there_is_no_data(self):
        usage = self._data()['stats']['avg_usage']
        self.assertIsNone(usage)
        self.assertIsNot(usage, False)

    def test_this_month(self):
        self._prepare_data()
        data = self._data('month')
        self.assertEqual(data['period']['label'], 'Oktober 2026')
        stats = data['stats']
        self.assertEqual(stats['total'], 7)                      # semua selain Draft di bulan ini
        self.assertEqual(stats['done'], 2)
        self.assertEqual(stats['no_show'], 2)
        self.assertAlmostEqual(stats['attendance_rate'], 0.5)
        by_state = {row['state']: row['count'] for row in data['states']}
        self.assertEqual(by_state['cancelled'], 1)
        self.assertEqual(by_state['approved'], 1)
        self.assertEqual(len(data['rooms']), 1)                  # hanya yang Disetujui/Selesai
        self.assertEqual(data['rooms'][0]['name'], 'Board A')
        self.assertEqual(data['rooms'][0]['bookings'], 3)
        self.assertAlmostEqual(data['rooms'][0]['hours'], 3.5)

    def test_last_month(self):
        self._prepare_data()
        data = self._data('last_month')
        self.assertEqual(data['period']['label'], 'September 2026')
        self.assertEqual(data['stats']['total'], 1)
        self.assertAlmostEqual(data['stats']['attendance_rate'], 1.0)
        self.assertEqual([r['name'] for r in data['rooms']], ['Board A'])
        self.assertAlmostEqual(data['rooms'][0]['hours'], 1.0)

    def test_approval_queue(self):
        self._prepare_data()
        queue = self._data()['queue']
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue[0]['room'], 'Board B')
        self.assertTrue(queue[0]['reference'])

    def test_empty_period_has_no_rate(self):
        data = self._data('last_month')
        self.assertIsNone(data['stats']['attendance_rate'])
        self.assertIsNone(data['stats']['avg_usage'])
        self.assertEqual(data['rooms'], [])


    def test_rooms_are_ordered_by_hours(self):
        self._prepare_data()
        self._booking(self.room_b, 0, 16, 21, 'approved')   # 5 jam, lebih banyak dari Board A (3,5 jam)
        self.env.flush_all()
        names = [room['name'] for room in self._data()['rooms']]
        self.assertEqual(names, ['Board B', 'Board A'])

    def test_queue_is_limited_and_ordered_by_start(self):
        for hour in (14, 12, 10, 8, 6, 4, 2):    # sengaja tidak berurutan
            self._booking(self.room_b, 1, hour, hour + 1, 'submitted')
        self.env.flush_all()
        data = self._data()
        self.assertEqual(data['now']['pending'], 7)
        self.assertEqual([item['start_label'] for item in data['queue']], [
            '15 Okt 2026, 02:00', '15 Okt 2026, 04:00', '15 Okt 2026, 06:00',
            '15 Okt 2026, 08:00', '15 Okt 2026, 10:00'])

    def test_usage_by_requester_role(self):
        self._prepare_data()
        self._booking(self.room_b, 0, 16, 18, 'approved', user=self.lecturer)  # dosen, 2 jam
        self.env.flush_all()
        rows = {row['key']: row for row in self._data()['requesters']}
        self.assertEqual((rows['student']['bookings'], rows['student']['hours']), (3, 3.5))
        self.assertEqual((rows['lecturer']['bookings'], rows['lecturer']['hours']), (1, 2.0))
        self.assertEqual((rows['staff']['bookings'], rows['staff']['hours']), (0, 0.0))
        self.assertNotIn('other', rows)

    def test_requester_without_role_goes_to_other(self):
        self.student.room_campus_role = False
        self._prepare_data()
        rows = {row['key']: row for row in self._data()['requesters']}
        self.assertEqual(rows['other']['bookings'], 3)
        self.assertEqual(rows['student']['bookings'], 0)

    def test_organizations_ranking(self):
        self._prepare_data()
        self._booking(self.room_b, 0, 16, 18, 'approved', organization=self.org)
        self.env.flush_all()
        orgs = self._data()['organizations']
        self.assertEqual(len(orgs), 1)  # booking tanpa organisasi tidak ikut
        self.assertEqual((orgs[0]['name'], orgs[0]['bookings'], orgs[0]['hours']), ('HIMA Board', 1, 2.0))

    def test_period_dates_for_monthly_report_shortcut(self):
        period = self._data('month')['period']
        self.assertEqual((period['date_from'], period['date_to']), ('2026-10-01', '2026-10-14'))
        period = self._data('last_month')['period']
        self.assertEqual((period['date_from'], period['date_to']), ('2026-09-01', '2026-09-30'))

    def test_period_bounds_follow_campus_timezone(self):
        self.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', 'Asia/Jakarta')
        with patch.object(fields.Datetime, 'now', return_value=datetime(2026, 10, 14, 18, 0)):
            first, start, end = self.env['room.booking.board']._period_bounds('month')
        self.assertEqual(first.isoformat(), '2026-10-01')
        self.assertEqual(start, datetime(2026, 9, 30, 17, 0))
        self.assertEqual(end, datetime(2026, 10, 31, 17, 0))

    def test_class_hours_are_reported_separately(self):
        self._prepare_data()
        self.env['room.class.schedule'].create({
            'name': 'Algoritma', 'room_id': self.room_a.id, 'weekday': '2',    # Rabu 12:00-14:00
            'start_time': 12.0, 'end_time': 14.0,
            'date_from': date(2026, 10, 1), 'date_to': date(2026, 10, 31)})
        data = self._data('month')
        self.assertEqual(data['stats']['class_hours'], 4.0)                  # Rabu 7 dan 14 Oktober
        self.assertAlmostEqual(data['now']['class_occupancy'], 2 / 48.0)     # 2 jam dari 2 ruangan x 24 jam
        self.assertEqual(self._data('last_month')['stats']['class_hours'], 0.0)

    def test_occupancy_counts_rooms_only(self):
        self._prepare_data()
        before = self._data()['now']['occupancy']
        self.assertGreater(before, 0)
        projector = self._item('Proyektor', 'equipment')
        self._booking(projector, 0, 8, 20, 'approved')        # 12 jam hari ini, tetapi barang
        self.env.flush_all()
        self.assertAlmostEqual(self._data()['now']['occupancy'], before)

    def test_item_loans_are_counted_not_measured_in_hours(self):
        self._prepare_data()
        projector = self._item('Proyektor', 'equipment')
        car = self._item('Mobil Dinas', 'vehicle')
        self._booking(projector, 0, 8, 9, 'approved')
        self._booking(projector, 0, 10, 11, 'done')
        self._booking(car, -1, 8, 17, 'approved')              # kemarin, bulan yang sama
        self._booking(car, 0, 12, 13, 'submitted')             # belum disetujui: tidak dihitung
        self.env.flush_all()
        data = self._data()
        self.assertEqual(data['now']['item_loans'], 2)         # proyektor hari ini
        self.assertEqual(data['stats']['item_loans'], 3)
        self.assertEqual([(i['name'], i['loans']) for i in data['items']],
                         [('Proyektor', 2), ('Mobil Dinas', 1)])
        self.assertEqual(data['items'][0]['type_label'], 'Peralatan')

    def test_items_stay_out_of_room_rankings_and_hour_totals(self):
        self._prepare_data()
        baseline = self._data()
        bus = self._item('Bus Kampus', 'vehicle')
        self._booking(bus, 0, 6, 22, 'approved', organization=self.org)    # 16 jam
        self.env.flush_all()
        data = self._data()
        for key in ('rooms', 'requesters', 'organizations'):
            self.assertEqual(data[key], baseline[key], key)
        self.assertEqual(data['stats']['avg_usage'], baseline['stats']['avg_usage'])
        self.assertEqual(data['stats']['item_loans'], 1)

    def test_dashboard_template_only_reads_keys_the_board_returns(self):
        """Nama data yang dibaca tampilan harus ada di jawaban server; salah ketik baru terlihat di browser."""
        self._prepare_data()
        data = self._data()
        with open(file_path('room_booking_dashboard/static/src/xml/dashboard.xml'), encoding='utf-8') as handle:
            template = handle.read()
        paths = set(re.findall(r'state\.data\.(\w+)(?:\.(\w+))?', template))
        self.assertIn(('items', 'length'), paths)
        self.assertIn(('now', 'item_loans'), paths)
        for top, sub in sorted(paths):
            with self.subTest(path='%s.%s' % (top, sub)):
                self.assertIn(top, data)
                if sub and isinstance(data[top], dict):
                    self.assertIn(sub, data[top])