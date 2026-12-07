from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestRoomBookingApproval(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make(name, group_xmlid):
            login = '%s@kampus.test' % name.lower().replace(' ', '_')
            return Users.create({
                'name': name, 'login': login, 'email': login,
                'groups_id': [(6, 0, [cls.env.ref(group_xmlid).id])]})

        cls.student = make('Mhs Setuju', 'room_booking.group_room_booking_user')
        cls.pic = make('PIC Setuju', 'room_booking.group_room_booking_approver')
        cls.other_pic = make('PIC Lain', 'room_booking.group_room_booking_approver')
        cls.facility_admin = make('Admin Fasilitas Setuju', 'room_booking.group_room_booking_manager')
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang PIC', 'code': 'APR-1', 'capacity': 20,
            'opening_hour': 0.0, 'closing_hour': 24.0,
            'manager_ids': [(6, 0, [cls.pic.id])]})
        cls.free_room = cls.env['room.room'].create({
            'name': 'Ruang Tanpa PIC', 'code': 'APR-2', 'capacity': 20,
            'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.start = (fields.Datetime.now() + timedelta(days=3)).replace(
            hour=3, minute=0, second=0, microsecond=0)

    def _booking(self, room=None, owner=None, state='draft'):
        booking = self.env['room.booking'].create({
            'room_id': (room or self.room).id, 'user_id': (owner or self.student).id,
            'purpose': 'Tes persetujuan', 'attendees': 5,
            'start_datetime': self.start, 'end_datetime': self.start + timedelta(hours=2)})
        if state != 'draft':
            booking.write({'state': state})
        return booking

    def test_submit_is_blocked_when_room_has_no_manager(self):
        booking = self._booking(self.free_room)
        with self.assertRaises(ValidationError):
            booking.with_user(self.student).action_submit()
        self.assertEqual(booking.state, 'draft')

    def test_submit_works_when_room_has_manager(self):
        booking = self._booking()
        booking.with_user(self.student).action_submit()
        self.assertEqual(booking.state, 'submitted')

    def test_only_room_manager_can_approve(self):
        booking = self._booking(state='submitted')
        with self.assertRaises(AccessError):
            booking.with_user(self.other_pic).action_approve()
        booking.with_user(self.pic).action_approve()
        self.assertEqual(booking.state, 'approved')
        self.assertEqual(booking.approver_id, self.pic)

    def test_facility_admin_can_approve_any_room(self):
        booking = self._booking(state='submitted')
        booking.with_user(self.facility_admin).action_approve()
        self.assertEqual(booking.state, 'approved')

    def test_manager_cannot_approve_own_booking(self):
        booking = self._booking(owner=self.pic, state='submitted')
        self.assertFalse(booking.with_user(self.pic).can_approve)
        with self.assertRaises(AccessError):
            booking.with_user(self.pic).action_approve()
        self.assertEqual(booking.state, 'submitted')

    def test_facility_admin_can_approve_own_booking(self):
        booking = self._booking(owner=self.facility_admin, state='submitted')
        booking.with_user(self.facility_admin).action_approve()
        self.assertEqual(booking.state, 'approved')

    def test_manager_booking_own_room_notifies_facility_admins(self):
        booking = self._booking(owner=self.pic)
        booking.with_user(self.pic).action_submit()
        notified = booking.sudo().activity_ids.user_id
        self.assertIn(self.facility_admin, notified)
        self.assertNotIn(self.pic, notified)