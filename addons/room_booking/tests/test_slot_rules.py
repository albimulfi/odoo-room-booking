from datetime import timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestSlotRules(TransactionCase):
    """Hanya booking Disetujui yang mengunci slot."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make_user(name, login, group):
            return Users.create({
                'name': name, 'login': login, 'email': login,
                'groups_id': [(6, 0, [cls.env.ref(group).id])]})

        cls.pic = make_user('PIC Slot', 'pic_slot@kampus.test', 'room_booking.group_room_booking_approver')
        cls.alice = make_user('Alice Slot', 'alice_slot@kampus.test', 'room_booking.group_room_booking_user')
        cls.bob = make_user('Bob Slot', 'bob_slot@kampus.test', 'room_booking.group_room_booking_user')
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Slot', 'code': 'SLOT-1', 'capacity': 20,
            'opening_hour': 0.0, 'closing_hour': 24.0, 'manager_ids': [(6, 0, [cls.pic.id])]})
        cls.start = (fields.Datetime.now() + timedelta(days=3)).replace(
            hour=3, minute=0, second=0, microsecond=0)

    def _booking(self, owner, offset_minutes=0, state='draft'):
        start = self.start + timedelta(minutes=offset_minutes)
        booking = self.env['room.booking'].create({
            'room_id': self.room.id, 'user_id': owner.id, 'purpose': 'Tes aturan slot', 'attendees': 5,
            'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        if state != 'draft':
            booking.write({'state': state})
        return booking

    def _available_rooms(self):
        wizard = self.env['room.availability.wizard'].new({
            'start_datetime': self.start, 'end_datetime': self.start + timedelta(hours=2), 'attendees': 1})
        return wizard.available_room_ids._origin

    def test_pending_requests_do_not_block_each_other(self):
        first = self._booking(self.alice, state='submitted')
        second = self._booking(self.bob, state='submitted')
        self.assertEqual((first.state, second.state), ('submitted', 'submitted'))

    def test_submit_is_blocked_by_approved_booking(self):
        self._booking(self.alice, state='approved')
        for offset in (0, 60, -60):   # sama persis, bentrok sebagian di akhir dan di awal
            with self.subTest(offset=offset):
                draft = self._booking(self.bob, offset)
                with self.assertRaises(ValidationError):
                    draft.with_user(self.bob).action_submit()

    def test_approving_rejects_the_competing_request(self):
        first = self._booking(self.alice, state='submitted')
        second = self._booking(self.bob, 60, state='submitted')
        first.with_user(self.pic).action_approve()
        self.assertEqual((first.state, second.state), ('approved', 'rejected'))

    def test_writing_approved_over_an_approved_booking_is_blocked(self):
        self._booking(self.alice, state='approved')
        second = self._booking(self.bob, 60)
        with self.assertRaises(ValidationError):
            second.write({'state': 'approved'})

    def test_room_with_only_pending_requests_is_still_listed(self):
        self._booking(self.alice, state='submitted')
        self.assertIn(self.room, self._available_rooms())

    def test_room_with_approved_booking_is_not_listed(self):
        self._booking(self.alice, state='approved')
        self.assertNotIn(self.room, self._available_rooms())
