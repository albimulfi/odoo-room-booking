from datetime import date, datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestRoomBookingMonthlyReport(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        cls.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', 'UTC')  # tes ini dihitung dalam UTC
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        g_user = cls.env.ref('room_booking.group_room_booking_user')
        g_approver = cls.env.ref('room_booking.group_room_booking_approver')
        cls.student = Users.create({
            'name': 'Mahasiswa Bln', 'login': 'bln_mhs@kampus.test', 'email': 'bln_mhs@kampus.test',
            'groups_id': [(6, 0, [g_user.id])]})
        cls.approver = Users.create({
            'name': 'Approver Bln', 'login': 'bln_app@kampus.test', 'email': 'bln_app@kampus.test',
            'groups_id': [(6, 0, [g_approver.id])]})
        Room = cls.env['room.room']
        cls.big = Room.create({'name': 'Ruang Besar', 'code': 'BLN-B', 'capacity': 100,
                               'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.small = Room.create({'name': 'Ruang Kecil', 'code': 'BLN-S', 'capacity': 10,
                                 'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.mid = Room.create({'name': 'Ruang Sedang', 'code': 'BLN-M', 'capacity': 20,
                               'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.idle = Room.create({'name': 'Ruang Sepi', 'code': 'BLN-I', 'capacity': 5,
                                'opening_hour': 0.0, 'closing_hour': 24.0})
        # nonaktifkan ruangan lain agar daftar "tidak dipakai" bisa dipastikan
        Room.search([('id', 'not in', (cls.big | cls.small | cls.mid | cls.idle).ids)]).write({'active': False})
        cls.org = cls.env['room.organization'].create({'name': 'HIMA Tes'})

    def setUp(self):
        super().setUp()
        # jam tersibuk dihitung dalam UTC agar hasilnya mudah dipastikan
        self.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', 'UTC')
        self.env['room.booking.report'].init()

    def _booking(self, room, day, hour, state, attendees, org=None, purpose_type='other'):
        start = datetime(2026, 9, day, hour)
        booking = self.env['room.booking'].create({
            'room_id': room.id, 'user_id': self.student.id, 'purpose': 'Tes laporan bulanan',
            'attendees': attendees, 'purpose_type': purpose_type,
            'organization_id': org.id if org else False,
            'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        booking.write({'state': state})
        return booking

    def _prepare_data(self):
        # Ruang Besar: 3 terpakai (20 peserta dari 100), 1 tidak hadir -> keterisian 20%
        self._booking(self.big, 10, 8, 'done', 20, org=self.org)
        self._booking(self.big, 11, 8, 'approved', 20, org=self.org)
        self._booking(self.big, 12, 8, 'done', 20)
        self._booking(self.big, 13, 8, 'no_show', 20)
        # Ruang Kecil: 3 terpakai (10 peserta dari 10), 1 tidak hadir -> keterisian 100%
        self._booking(self.small, 10, 8, 'done', 10, org=self.org, purpose_type='seminar')
        self._booking(self.small, 11, 8, 'done', 10, purpose_type='seminar')
        self._booking(self.small, 12, 8, 'done', 10, purpose_type='seminar')
        self._booking(self.small, 13, 8, 'no_show', 10)
        # Ruang Sedang: hanya 2 booking terpakai -> data belum cukup
        self._booking(self.mid, 10, 13, 'done', 10)
        self._booking(self.mid, 11, 13, 'done', 10)
        self._booking(self.mid, 14, 13, 'rejected', 10)
        self._booking(self.mid, 15, 13, 'cancelled', 10)
        self._booking(self.mid, 16, 13, 'submitted', 10)
        # Di luar periode: tidak boleh ikut dihitung
        self._booking(self.small, 30, 8, 'done', 10)
        self.env['room.booking'].create({
            'room_id': self.small.id, 'user_id': self.student.id, 'purpose': 'Bulan lain', 'attendees': 10,
            'start_datetime': datetime(2026, 10, 2, 8), 'end_datetime': datetime(2026, 10, 2, 10)}
        ).write({'state': 'done'})
        self.env.flush_all()

    def _wizard(self, date_from=date(2026, 9, 1), date_to=date(2026, 9, 29)):
        return self.env['room.booking.monthly.wizard'].with_user(self.approver).create({
            'date_from': date_from, 'date_to': date_to})

    def test_summary_numbers(self):
        self._prepare_data()
        data = self._wizard()._get_report_data()
        self.assertEqual(data['total'], 13)            # 4 + 4 + 5, tanpa yang di luar periode
        self.assertEqual(data['approved_total'], 10)   # 1 disetujui + 7 selesai + 2 tidak hadir
        self.assertEqual((data['rejected'], data['cancelled'], data['pending']), (1, 1, 1))
        self.assertEqual((data['done'], data['no_show']), (7, 2))
        self.assertEqual(data['attendance_rate'], '78%')   # 7 / 9
        self.assertEqual(data['used_hours'], '16,0')       # 8 booking terpakai x 2 jam

    def test_room_table_and_capacity_verdicts(self):
        self._prepare_data()
        rooms = {r['name']: r for r in self._wizard()._get_report_data()['rooms']}
        big, small, mid = rooms['Ruang Besar'], rooms['Ruang Kecil'], rooms['Ruang Sedang']
        self.assertEqual((big['bookings'], big['usage'], big['attendance']), (3, '20%', '67%'))
        self.assertIn('Terlalu besar', big['verdict'])
        self.assertEqual((small['bookings'], small['usage'], small['attendance']), (3, '100%', '75%'))
        self.assertIn('Hampir penuh', small['verdict'])
        self.assertEqual((mid['bookings'], mid['attendance']), (2, '100%'))
        self.assertEqual(mid['verdict'], 'Data belum cukup')

    def test_unused_rooms_are_listed(self):
        self._prepare_data()
        self.assertEqual(self._wizard()._get_report_data()['unused_rooms'], ['Ruang Sepi'])

    def test_organizations_and_purposes(self):
        self._prepare_data()
        data = self._wizard()._get_report_data()
        orgs = {o['name']: o['bookings'] for o in data['organizations']}
        self.assertEqual(orgs.get('HIMA Tes'), 3)
        self.assertEqual(orgs.get('Tanpa organisasi / unit'), 7)    # 10 disetujui - 3 milik HIMA
        purposes = {p['name']: p['bookings'] for p in data['purposes']}
        self.assertEqual(purposes.get('Seminar / Workshop'), 3)

    def test_peak_hours_use_report_timezone(self):
        self._prepare_data()
        peak = self._wizard()._get_report_data()['peak']
        self.assertTrue(1 <= len(peak) <= 3)
        self.assertEqual(peak[0]['bookings'], 2)      # dua ruangan terpakai pada hari dan jam yang sama
        self.assertIn('08:00', peak[0]['label'])

    def test_empty_period(self):
        data = self._wizard(date(2026, 1, 1), date(2026, 1, 31))._get_report_data()
        self.assertEqual(data['total'], 0)
        self.assertEqual(data['attendance_rate'], '-')
        self.assertEqual(data['rooms'], [])
        self.assertEqual(len(data['unused_rooms']), 4)

    def test_default_period_is_previous_month(self):
        with patch.object(fields.Date, 'context_today', return_value=date(2026, 10, 14)):
            wiz = self.env['room.booking.monthly.wizard'].with_user(self.approver).create({})
        self.assertEqual((wiz.date_from, wiz.date_to), (date(2026, 9, 1), date(2026, 9, 30)))

    def test_period_validation(self):
        with self.assertRaises(ValidationError):
            self._wizard(date(2026, 9, 30), date(2026, 9, 1))
        with self.assertRaises(ValidationError):
            self._wizard(date(2024, 1, 1), date(2026, 1, 1))

    def test_only_approvers_can_open_wizard(self):
        with self.assertRaises(AccessError):
            self.env['room.booking.monthly.wizard'].with_user(self.student).create({})

    def test_report_renders_with_data(self):
        self._prepare_data()
        wiz = self._wizard()
        html, _fmt = self.env['ir.actions.report'].with_user(self.approver)._render_qweb_html(
            'room_booking_report.report_monthly', wiz.ids)
        html = html.decode()
        for text in ('Laporan Penggunaan Ruangan dan Fasilitas', '1 September 2026', 'Ruang Besar',
                     'Terlalu besar untuk kebutuhan nyata', 'Ruang Sepi', 'HIMA Tes', 'Approver Bln'):
            self.assertIn(text, html)

    def test_print_action_goes_straight_to_report_even_for_admin(self):
        # tanpa config=False, admin pada perusahaan baru akan disuguhi dialog pengaturan layout dokumen
        wiz = self.env['room.booking.monthly.wizard'].create({
            'date_from': date(2026, 9, 1), 'date_to': date(2026, 9, 30)})
        self.assertTrue(self.env.is_admin())
        action = wiz.action_print()
        self.assertEqual(action['type'], 'ir.actions.report')
        self.assertEqual(action['report_name'], 'room_booking_report.report_monthly')
        self.assertEqual(action['context']['active_ids'], wiz.ids)

    def test_period_bounds_follow_campus_timezone(self):
        self.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', 'Asia/Jakarta')
        wiz = self._wizard(date(2026, 9, 1), date(2026, 9, 30))
        self.assertEqual(wiz._utc_bounds(), (datetime(2026, 8, 31, 17, 0), datetime(2026, 9, 30, 17, 0)))

    def test_class_hours_are_reported_separately(self):
        self.env['room.class.schedule'].create({
            'name': 'Algoritma', 'room_id': self.big.id, 'weekday': '1',    # Selasa 08:00-10:00
            'start_time': 8.0, 'end_time': 10.0,
            'date_from': date(2026, 9, 1), 'date_to': date(2026, 9, 30)})
        data = self._wizard()._get_report_data()
        self.assertEqual(data['class_hours'], '10,0')    # Selasa 1, 8, 15, 22, 29 September x 2 jam
        self.assertEqual(data['used_hours'], '0,0')      # tidak ikut jam booking

    def test_class_hours_follow_the_chosen_period(self):
        self.env['room.class.schedule'].create({
            'name': 'Algoritma', 'room_id': self.big.id, 'weekday': '1',
            'start_time': 8.0, 'end_time': 10.0,
            'date_from': date(2026, 9, 1), 'date_to': date(2026, 9, 30)})
        data = self._wizard(date(2026, 9, 1), date(2026, 9, 14))._get_report_data()
        self.assertEqual(data['class_hours'], '4,0')     # Selasa 1 dan 8 September

    def test_class_hours_per_room_and_class_only_rooms(self):
        self._prepare_data()
        for room in (self.big, self.idle):
            self.env['room.class.schedule'].create({
                'name': 'Kuliah %s' % room.name, 'room_id': room.id, 'weekday': '1',    # Selasa 08:00-10:00
                'start_time': 8.0, 'end_time': 10.0,
                'date_from': date(2026, 9, 1), 'date_to': date(2026, 9, 30)})
        data = self._wizard()._get_report_data()
        rooms = {r['name']: r for r in data['rooms']}
        self.assertEqual(rooms['Ruang Besar']['class_hours'], '10,0')
        self.assertEqual(rooms['Ruang Kecil']['class_hours'], '0,0')
        idle = rooms['Ruang Sepi']                                    # tanpa booking, tetapi dipakai kuliah
        self.assertEqual((idle['bookings'], idle['class_hours'], idle['usage']), (0, '10,0', '-'))
        self.assertEqual(idle['verdict'], 'Hanya dipakai kuliah rutin')
        self.assertEqual(data['unused_rooms'], [])
        self.assertEqual(data['class_hours'], '20,0')

    def test_items_are_reported_apart_from_rooms(self):
        Room = self.env['room.room']
        specs = (('Proyektor Tes', 'BLN-P', 'equipment'), ('Mobil Tes', 'BLN-C', 'vehicle'),
                 ('Kamera Tes', 'BLN-K', 'equipment'))
        projector, car, _camera = (Room.create({
            'name': name, 'code': code, 'room_type': room_type, 'capacity': 10,
            'opening_hour': 0.0, 'closing_hour': 24.0}) for name, code, room_type in specs)
        self._booking(projector, 10, 8, 'done', 2)
        self._booking(projector, 11, 8, 'approved', 2)
        self._booking(car, 10, 8, 'done', 2)
        self.env.flush_all()
        data = self._wizard()._get_report_data()
        self.assertEqual(data['items'], [
            {'name': 'Proyektor Tes', 'type': 'Peralatan', 'loans': 2},
            {'name': 'Mobil Tes', 'type': 'Kendaraan', 'loans': 1}])
        self.assertEqual(data['unused_items'], ['Kamera Tes'])
        self.assertEqual(data['item_total'], 3)
        self.assertEqual(data['total'], 3)               # peminjaman tetap pengajuan booking
        self.assertEqual(data['used_hours'], '0,0')      # tetapi bukan jam ruangan
        self.assertEqual(data['rooms'], [])
        self.assertEqual(len(data['unused_rooms']), 4)   # hanya empat ruangan, tanpa barang
        self.assertEqual(data['peak'], [])

    def test_report_shows_class_hours_column_and_items_section(self):
        self._prepare_data()
        html, _fmt = self.env['ir.actions.report'].with_user(self.approver)._render_qweb_html(
            'room_booking_report.report_monthly', self._wizard().ids)
        html = html.decode()
        for text in ('Jam kuliah</th>', '3. Peminjaman peralatan dan kendaraan',
                     'Tidak ada peminjaman peralatan atau kendaraan pada periode ini.',
                     '4. Organisasi / unit teratas', '6. Jam tersibuk'):
            self.assertIn(text, html)