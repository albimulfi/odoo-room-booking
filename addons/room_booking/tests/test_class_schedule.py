from datetime import date

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestClassSchedule(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Room = cls.env['room.room']
        cls.room = Room.create({'name': 'Kelas Jadwal', 'code': 'JDW-1', 'capacity': 40})
        cls.other_room = Room.create({'name': 'Kelas Jadwal Lain', 'code': 'JDW-2', 'capacity': 40})

    def _schedule(self, **extra):
        values = {
            'name': 'Algoritma - A', 'room_id': self.room.id, 'weekday': '0',
            'start_time': 8.0, 'end_time': 10.0,
            'date_from': date(2026, 9, 1), 'date_to': date(2027, 1, 15)}
        values.update(extra)
        return self.env['room.class.schedule'].create(values)

    def test_valid_schedule_is_saved(self):
        schedule = self._schedule()
        self.assertEqual(schedule.weekday, '0')
        self.assertTrue(schedule.active)

    def test_end_must_be_after_start_and_within_the_day(self):
        for start, end in ((10.0, 8.0), (8.0, 8.0), (-1.0, 8.0), (8.0, 25.0)):
            with self.subTest(start=start, end=end), self.assertRaises(ValidationError):
                self._schedule(start_time=start, end_time=end)
        self._schedule(start_time=22.0, end_time=24.0)   # sampai tengah malam masih boleh

    def test_date_to_cannot_be_before_date_from(self):
        with self.assertRaises(ValidationError):
            self._schedule(date_from=date(2027, 1, 15), date_to=date(2026, 9, 1))

    def test_overlap_in_same_room_weekday_and_dates_is_blocked(self):
        self._schedule()
        with self.assertRaisesRegex(ValidationError, 'bertumpuk'):
            self._schedule(name='Basis Data - B', start_time=9.0, end_time=11.0)

    def test_non_overlapping_schedules_are_allowed(self):
        self._schedule()
        self._schedule(name='Sambung', start_time=10.0, end_time=12.0)                   # berurutan rapat
        self._schedule(name='Hari lain', weekday='1')                                    # hari berbeda
        self._schedule(name='Ruang lain', room_id=self.other_room.id)                    # ruangan berbeda
        self._schedule(name='Semester lain', date_from=date(2027, 2, 1), date_to=date(2027, 6, 30))

    def test_archived_schedule_does_not_clash(self):
        self._schedule().write({'active': False})
        self._schedule(name='Pengganti')

    def test_normal_user_can_read_but_not_change(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pengguna Jadwal', 'login': 'pengguna_jadwal@kampus.test', 'email': 'pengguna_jadwal@kampus.test',
            'groups_id': [(6, 0, [self.env.ref('room_booking.group_room_booking_user').id])]})
        schedule = self._schedule()
        self.assertEqual(schedule.with_user(user).name, 'Algoritma - A')
        with self.assertRaises(AccessError):
            schedule.with_user(user).write({'name': 'Diubah'})
        with self.assertRaises(AccessError):
            self.env['room.class.schedule'].with_user(user).create({
                'name': 'Liar', 'room_id': self.room.id, 'weekday': '2', 'start_time': 8.0, 'end_time': 9.0,
                'date_from': date(2026, 9, 1), 'date_to': date(2027, 1, 15)})