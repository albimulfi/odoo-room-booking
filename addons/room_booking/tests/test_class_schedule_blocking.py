from datetime import timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.room_booking.tools import campus_time


@tagged('post_install', '-at_install')
class TestClassScheduleBlocking(TransactionCase):
    """Jadwal kuliah menutup ruangan untuk booking kegiatan."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        cls.pic = Users.create({
            'name': 'PIC Kuliah', 'login': 'pic_kuliah@kampus.test', 'email': 'pic_kuliah@kampus.test',
            'groups_id': [(6, 0, [cls.env.ref('room_booking.group_room_booking_approver').id])]})
        cls.alice = Users.create({
            'name': 'Alice Kuliah', 'login': 'alice_kuliah@kampus.test', 'email': 'alice_kuliah@kampus.test',
            'groups_id': [(6, 0, [cls.env.ref('room_booking.group_room_booking_user').id])]})
        Room = cls.env['room.room']
        values = {'capacity': 40, 'opening_hour': 0.0, 'closing_hour': 24.0, 'manager_ids': [(6, 0, [cls.pic.id])]}
        cls.room = Room.create(dict(values, name='Kelas Kuliah', code='KLS-1'))
        cls.other_room = Room.create(dict(values, name='Kelas Kuliah Lain', code='KLS-2'))
        cls.day = fields.Date.today() + timedelta(days=30)
        cls.weekday = str(cls.day.weekday())
        # Kuliah 08:00-10:00 WIB pada hari itu, berlaku seminggu sebelum sampai seminggu sesudahnya.
        cls.schedule = cls.env['room.class.schedule'].create({
            'name': 'Algoritma - A', 'room_id': cls.room.id, 'weekday': cls.weekday,
            'start_time': 8.0, 'end_time': 10.0,
            'date_from': cls.day - timedelta(days=7), 'date_to': cls.day + timedelta(days=7)})

    def setUp(self):
        super().setUp()
        params = self.env['ir.config_parameter'].sudo()
        params.set_param('room_booking.timezone', 'Asia/Jakarta')
        params.set_param('room_booking.max_monthly_requests', '0')
        params.set_param('room_booking.buffer_minutes', '0')

    def _start(self, hour, day=None):
        """Jam `hour` (WIB) pada `day`, sebagai datetime UTC."""
        return campus_time.local_midnight_utc(self.env, day or self.day) + timedelta(hours=hour)

    def _booking(self, start_hour, end_hour, room=None, day=None):
        return self.env['room.booking'].create({
            'room_id': (room or self.room).id, 'user_id': self.alice.id, 'purpose': 'Tes jadwal kuliah',
            'attendees': 5, 'start_datetime': self._start(start_hour, day), 'end_datetime': self._start(end_hour, day)})

    def _submit(self, start_hour, end_hour, **kwargs):
        booking = self._booking(start_hour, end_hour, **kwargs)
        booking.with_user(self.alice).action_submit()
        return booking

    def test_overlapping_the_class_is_blocked(self):
        for start, end in ((9.0, 11.0), (7.0, 8.5), (8.0, 10.0), (8.5, 9.0)):
            with self.subTest(start=start, end=end), self.assertRaisesRegex(ValidationError, 'Algoritma - A'):
                self._submit(start, end)

    def test_adjacent_times_are_allowed(self):
        self._submit(10.0, 12.0)
        self._submit(6.0, 8.0)

    def test_other_weekday_dates_and_room_are_allowed(self):
        self._submit(8.0, 10.0, day=self.day + timedelta(days=1))    # hari lain
        self._submit(8.0, 10.0, day=self.day + timedelta(days=14))   # lewat tanggal berlaku
        self._submit(8.0, 10.0, room=self.other_room)                # ruangan lain

    def test_class_applies_on_the_last_day_of_the_range(self):
        with self.assertRaisesRegex(ValidationError, 'kuliah'):
            self._submit(8.0, 10.0, day=self.day + timedelta(days=7))

    def test_archived_class_does_not_block(self):
        self.schedule.write({'active': False})
        self._submit(8.0, 10.0)

    def test_class_day_follows_the_campus_timezone(self):
        # Kuliah 01:00-03:00 WIB: di UTC jatuh pada hari sebelumnya (18:00-20:00).
        self.env['room.class.schedule'].create({
            'name': 'Kuliah Pagi Buta', 'room_id': self.other_room.id, 'weekday': self.weekday,
            'start_time': 1.0, 'end_time': 3.0,
            'date_from': self.day, 'date_to': self.day})
        with self.assertRaisesRegex(ValidationError, 'Kuliah Pagi Buta'):
            self._submit(1.5, 2.5, room=self.other_room)

    def test_approval_is_blocked_when_the_class_was_added_after_submitting(self):
        late_room = self.env['room.room'].create({
            'name': 'Kelas Terlambat', 'code': 'KLS-3', 'capacity': 40, 'opening_hour': 0.0,
            'closing_hour': 24.0, 'manager_ids': [(6, 0, [self.pic.id])]})
        booking = self._submit(8.0, 10.0, room=late_room)
        self.env['room.class.schedule'].create({
            'name': 'Kuliah Susulan', 'room_id': late_room.id, 'weekday': self.weekday,
            'start_time': 8.0, 'end_time': 10.0, 'date_from': self.day, 'date_to': self.day})
        with self.assertRaisesRegex(ValidationError, 'Kuliah Susulan'):
            booking.with_user(self.pic).action_approve()

    def test_availability_excludes_a_room_during_class(self):
        def listed(start_hour, end_hour):
            wizard = self.env['room.availability.wizard'].new({
                'start_datetime': self._start(start_hour), 'end_datetime': self._start(end_hour), 'attendees': 1})
            return self.room in wizard.available_room_ids._origin

        self.assertFalse(listed(9.0, 11.0))
        self.assertTrue(listed(10.0, 11.0))