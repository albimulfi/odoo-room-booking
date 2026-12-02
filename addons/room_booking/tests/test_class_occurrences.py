from datetime import date, datetime

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestClassOccurrences(TransactionCase):
    """Penguraian jadwal berulang menjadi kejadian per tanggal."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Room = cls.env['room.room']
        cls.room = Room.create({'name': 'Kelas Kejadian', 'code': 'KJD-1', 'capacity': 40})
        cls.other_room = Room.create({'name': 'Kelas Kejadian Lain', 'code': 'KJD-2', 'capacity': 40})
        cls.Schedule = cls.env['room.class.schedule']

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('room_booking.timezone', 'Asia/Jakarta')

    def _schedule(self, **extra):
        values = {
            'name': 'Algoritma - A', 'room_id': self.room.id, 'weekday': '0',   # Senin
            'start_time': 7.5, 'end_time': 9.0,
            'date_from': date(2026, 12, 1), 'date_to': date(2026, 12, 31)}
        values.update(extra)
        return self.Schedule.create(values)

    def _occurrences(self, start, end, room=None):
        return self.Schedule._occurrences((room or self.room).ids, start, end)

    def test_weekly_dates_inside_the_range(self):
        self._schedule()
        found = self._occurrences(datetime(2026, 12, 1), datetime(2026, 12, 31))
        # Senin di Desember 2026: 7, 14, 21, 28. 07:30 WIB = 00:30 UTC.
        self.assertEqual([o['start'] for o in found], [
            datetime(2026, 12, 7, 0, 30), datetime(2026, 12, 14, 0, 30),
            datetime(2026, 12, 21, 0, 30), datetime(2026, 12, 28, 0, 30)])
        self.assertEqual(found[0]['end'], datetime(2026, 12, 7, 2, 0))

    def test_validity_range_limits_the_dates(self):
        self._schedule(date_to=date(2026, 12, 14))
        found = self._occurrences(datetime(2026, 12, 1), datetime(2026, 12, 31))
        self.assertEqual(len(found), 2)

    def test_only_occurrences_touching_the_window_are_returned(self):
        self._schedule()
        self.assertEqual(len(self._occurrences(datetime(2026, 12, 7, 1, 0), datetime(2026, 12, 7, 1, 30))), 1)
        self.assertEqual(len(self._occurrences(datetime(2026, 12, 7, 2, 0), datetime(2026, 12, 7, 3, 0))), 0)

    def test_other_room_and_archived_schedules_are_not_returned(self):
        schedule = self._schedule()
        self.assertFalse(self._occurrences(datetime(2026, 12, 1), datetime(2026, 12, 31), room=self.other_room))
        schedule.write({'active': False})
        self.assertFalse(self._occurrences(datetime(2026, 12, 1), datetime(2026, 12, 31)))

    def test_occurrence_time_follows_the_campus_timezone(self):
        self._schedule(start_time=1.0, end_time=3.0)   # Senin 01:00-03:00 WIB
        found = self._occurrences(datetime(2026, 12, 1), datetime(2026, 12, 10))
        self.assertEqual(found[0]['start'], datetime(2026, 12, 6, 18, 0))   # Minggu 18:00 UTC
        self.assertEqual(found[0]['end'], datetime(2026, 12, 6, 20, 0))

    def test_hours_between_sums_the_occurrences(self):
        self._schedule()   # Senin 07:30-09:00 = 1,5 jam; Senin di Desember 2026: 7, 14, 21, 28
        total = self.Schedule._hours_between(self.room.ids, datetime(2026, 12, 1), datetime(2026, 12, 31))
        self.assertAlmostEqual(total, 6.0)

    def test_hours_between_clips_to_the_window(self):
        self._schedule()   # 7 Des 00:30-02:00 UTC
        total = self.Schedule._hours_between(self.room.ids, datetime(2026, 12, 7, 1, 0), datetime(2026, 12, 7, 3, 0))
        self.assertAlmostEqual(total, 1.0)