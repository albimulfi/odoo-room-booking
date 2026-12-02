import base64
from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import file_open

HEADER = 'ruangan,hari,mulai,selesai,keterangan,tanggal_mulai,tanggal_selesai,semester'


@tagged('post_install', '-at_install')
class TestClassScheduleImport(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Room = cls.env['room.room']
        cls.room_one = Room.create({'name': 'Kelas Impor Satu', 'code': 'IMP-1', 'capacity': 40})
        cls.room_two = Room.create({'name': 'Kelas Impor Dua', 'code': 'IMP-2', 'capacity': 40})
        cls.Schedule = cls.env['room.class.schedule']

    def _import(self, text, encoding='utf-8'):
        wizard = self.env['room.class.schedule.import'].create({
            'file': base64.b64encode(text.encode(encoding)), 'filename': 'jadwal.csv'})
        return wizard.action_import()

    def _count(self):
        return self.Schedule.search_count([('room_id', 'in', (self.room_one | self.room_two).ids)])

    def test_valid_file_creates_schedules(self):
        self._import(HEADER + '\n'
                     'IMP-1,Senin,07:30,09:10,Algoritma - A,2026-09-01,2027-01-15,Ganjil 2026/2027\n'
                     'Kelas Impor Dua,Rabu,9:10,10:50,Basis Data - B,2026-09-01,2027-01-15,\n')
        first = self.Schedule.search([('name', '=', 'Algoritma - A')])
        self.assertEqual(
            (first.room_id, first.weekday, first.start_time, first.end_time, first.semester),
            (self.room_one, '0', 7.5, 9 + 10 / 60.0, 'Ganjil 2026/2027'))
        self.assertEqual((first.date_from, first.date_to), (date(2026, 9, 1), date(2027, 1, 15)))
        second = self.Schedule.search([('name', '=', 'Basis Data - B')])
        self.assertEqual((second.room_id, second.weekday, second.semester), (self.room_two, '2', False))

    def test_semicolon_bom_and_alternative_formats(self):
        text = '\ufeff' + HEADER.replace(',', ';') + '\n' \
            "imp-1;JUM'AT;08.00;10:00;Kalkulus;01/09/2026;15-01-2027;\n"
        self._import(text)
        schedule = self.Schedule.search([('name', '=', 'Kalkulus')])
        self.assertEqual((schedule.weekday, schedule.start_time), ('4', 8.0))
        self.assertEqual((schedule.date_from, schedule.date_to), (date(2026, 9, 1), date(2027, 1, 15)))

    def test_errors_are_reported_per_line_and_nothing_is_saved(self):
        text = HEADER + '\n' \
            'IMP-1,Senin,07:30,09:10,Baris baik,2026-09-01,2027-01-15,\n' \
            'XXX,Senin,10:00,11:00,Ruangan salah,2026-09-01,2027-01-15,\n' \
            'IMP-1,Selasa,7 pagi,11:00,Jam salah,2026-09-01,2027-01-15,\n'
        with self.assertRaises(UserError) as caught:
            self._import(text)
        message = caught.exception.args[0]
        self.assertIn('Baris 3', message)
        self.assertIn('Baris 4', message)
        self.assertNotIn('Baris 2', message)
        self.assertEqual(self._count(), 0)

    def test_overlap_inside_the_file_is_reported(self):
        text = HEADER + '\n' \
            'IMP-1,Senin,07:30,09:10,Pertama,2026-09-01,2027-01-15,\n' \
            'IMP-1,Senin,09:00,10:00,Bertumpuk,2026-09-01,2027-01-15,\n'
        with self.assertRaisesRegex(UserError, 'Baris 3.*bertumpuk'):
            self._import(text)
        self.assertEqual(self._count(), 0)

    def test_importing_the_same_file_twice_is_rejected(self):
        text = HEADER + '\nIMP-1,Senin,07:30,09:10,Algoritma - A,2026-09-01,2027-01-15,\n'
        self._import(text)
        with self.assertRaisesRegex(UserError, 'bertumpuk'):
            self._import(text)
        self.assertEqual(self._count(), 1)

    def test_missing_required_column(self):
        with self.assertRaisesRegex(UserError, 'selesai'):
            self._import('ruangan,hari,mulai,keterangan,tanggal_mulai,tanggal_selesai\n')

    def test_empty_data_is_rejected(self):
        with self.assertRaises(UserError):
            self._import(HEADER + '\n\n')

    def test_only_facility_admin_can_import(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pengguna Impor', 'login': 'pengguna_impor@kampus.test', 'email': 'pengguna_impor@kampus.test',
            'groups_id': [(6, 0, [self.env.ref('room_booking.group_room_booking_user').id])]})
        with self.assertRaises(AccessError):
            self.env['room.class.schedule.import'].with_user(user).create({
                'file': base64.b64encode(HEADER.encode()), 'filename': 'jadwal.csv'})

    def test_example_file_has_the_expected_columns(self):
        with file_open('room_booking/static/description/contoh_jadwal_kuliah.csv') as handle:
            header = handle.readline().strip().lstrip('\ufeff')
        self.assertEqual(header, HEADER)

    def test_excel_file_gets_a_clear_message(self):
        wizard = self.env['room.class.schedule.import'].create({
            'file': base64.b64encode(b'PK\x03\x04 isi berkas xlsx'), 'filename': 'jadwal.xlsx'})
        with self.assertRaisesRegex(UserError, 'Excel'):
            wizard.action_import()