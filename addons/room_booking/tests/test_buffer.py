from datetime import timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestBufferMinutes(TransactionCase):
    """Jeda persiapan antar booking di ruangan yang sama."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make_user(name, login, group):
            return Users.create({
                'name': name, 'login': login, 'email': login,
                'groups_id': [(6, 0, [cls.env.ref(group).id])]})

        cls.pic = make_user('PIC Jeda', 'pic_jeda@kampus.test', 'room_booking.group_room_booking_approver')
        cls.alice = make_user('Alice Jeda', 'alice_jeda@kampus.test', 'room_booking.group_room_booking_user')
        cls.bob = make_user('Bob Jeda', 'bob_jeda@kampus.test', 'room_booking.group_room_booking_user')
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Jeda', 'code': 'JEDA-1', 'capacity': 20,
            'opening_hour': 0.0, 'closing_hour': 24.0, 'manager_ids': [(6, 0, [cls.pic.id])]})
        # Booking Disetujui: 03:00-05:00 UTC, tiga hari lagi.
        cls.start = (fields.Datetime.now() + timedelta(days=3)).replace(
            hour=3, minute=0, second=0, microsecond=0)

    def setUp(self):
        super().setUp()
        self._set_buffer(30)
        self._booking(self.alice, self.start, state='approved')

    def _set_buffer(self, minutes):
        self.env['ir.config_parameter'].sudo().set_param('room_booking.buffer_minutes', str(minutes))

    def _booking(self, owner, start, hours=2, state='draft'):
        booking = self.env['room.booking'].create({
            'room_id': self.room.id, 'user_id': owner.id, 'purpose': 'Tes jeda', 'attendees': 5,
            'start_datetime': start, 'end_datetime': start + timedelta(hours=hours)})
        if state != 'draft':
            booking.write({'state': state})
        return booking

    def _submit(self, start):
        return self._booking(self.bob, start).with_user(self.bob).action_submit()

    def test_submit_too_close_after_is_blocked(self):
        # booking pertama selesai 05:00; mulai 05:15 kurang dari jeda 30 menit
        with self.assertRaisesRegex(ValidationError, 'jeda'):
            self._submit(self.start + timedelta(hours=2, minutes=15))

    def test_submit_too_close_before_is_blocked(self):
        # booking baru 00:45-02:45, selesai hanya 15 menit sebelum yang pertama mulai 03:00
        with self.assertRaisesRegex(ValidationError, 'jeda'):
            self._submit(self.start - timedelta(hours=2, minutes=15))

    def test_exactly_the_gap_is_allowed_on_both_sides(self):
        self._submit(self.start + timedelta(hours=2, minutes=30))   # mulai tepat 30 menit setelah selesai
        self._submit(self.start - timedelta(hours=2, minutes=30))   # selesai tepat 30 menit sebelum mulai

    def test_no_gap_when_parameter_is_zero_or_invalid(self):
        for value in ('0', '-10', 'abc'):
            with self.subTest(value=value):
                self._set_buffer(value)
                self._submit(self.start + timedelta(hours=2))   # berurutan rapat

    def test_availability_respects_the_gap(self):
        def listed(start):
            wizard = self.env['room.availability.wizard'].new({
                'start_datetime': start, 'end_datetime': start + timedelta(hours=1), 'attendees': 1})
            return self.room in wizard.available_room_ids._origin

        self.assertFalse(listed(self.start + timedelta(hours=2, minutes=15)))
        self.assertTrue(listed(self.start + timedelta(hours=2, minutes=30)))