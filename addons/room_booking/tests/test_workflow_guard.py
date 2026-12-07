from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestBookingWorkflowGuard(TransactionCase):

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

        cls.student = make('Mhs Penjaga', 'room_booking.group_room_booking_user')
        cls.pic = make('PIC Penjaga', 'room_booking.group_room_booking_approver')
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Penjaga', 'code': 'GRD-1', 'capacity': 20,
            'opening_hour': 0.0, 'closing_hour': 24.0,
            'manager_ids': [(6, 0, [cls.pic.id])]})
        cls.start = (fields.Datetime.now() + timedelta(days=3)).replace(
            hour=3, minute=0, second=0, microsecond=0)

    def _vals(self, **extra):
        vals = {
            'room_id': self.room.id, 'user_id': self.student.id, 'purpose': 'Tes penjaga',
            'attendees': 5, 'start_datetime': self.start,
            'end_datetime': self.start + timedelta(hours=2)}
        vals.update(extra)
        return vals

    def _booking(self, state='draft'):
        booking = self.env['room.booking'].create(self._vals())
        if state != 'draft':
            booking.write({'state': state})   # env test berjalan sebagai superuser
        return booking

    def test_student_cannot_approve_own_booking_with_write(self):
        booking = self._booking(state='submitted')
        with self.assertRaises(AccessError):
            booking.with_user(self.student).write({'state': 'approved'})
        self.assertEqual(booking.state, 'submitted')

    def test_context_flag_from_client_does_not_bypass_guard(self):
        booking = self._booking(state='submitted')
        with self.assertRaises(AccessError):
            booking.with_user(self.student).with_context(
                room_booking_workflow=True).write({'state': 'approved'})
        self.assertEqual(booking.state, 'submitted')

    def test_other_workflow_fields_are_protected(self):
        booking = self._booking(state='submitted')
        now = fields.Datetime.now()
        for vals in ({'approver_id': self.pic.id}, {'check_in_datetime': now},
                     {'reject_reason': 'x'}, {'submitted_datetime': now},
                     {'checkin_token': 'abc'}, {'reminder_sent': True}):
            with self.assertRaises(AccessError, msg=str(vals)):
                booking.with_user(self.student).write(vals)

    def test_student_cannot_create_booking_already_approved(self):
        with self.assertRaises(AccessError):
            self.env['room.booking'].with_user(self.student).create(self._vals(state='approved'))

    def test_student_can_create_and_edit_own_draft(self):
        booking = self.env['room.booking'].with_user(self.student).create(self._vals())
        booking.with_user(self.student).write({'purpose': 'Judul baru', 'attendees': 6})
        self.assertEqual(booking.purpose, 'Judul baru')
        self.assertEqual(booking.state, 'draft')

    def test_core_fields_are_locked_after_submit(self):
        booking = self._booking(state='submitted')
        with self.assertRaises(UserError):
            booking.with_user(self.student).write({'attendees': 15})
        self.assertEqual(booking.attendees, 5)

    def test_normal_workflow_still_works_for_regular_users(self):
        booking = self._booking()
        booking.with_user(self.student).action_submit()
        self.assertEqual(booking.state, 'submitted')
        booking.with_user(self.pic).action_approve()
        self.assertEqual(booking.state, 'approved')
        self.assertEqual(booking.approver_id, self.pic)
        booking.with_user(self.student).action_cancel()
        self.assertEqual(booking.state, 'cancelled')
        booking.with_user(self.student).action_set_draft()
        self.assertEqual(booking.state, 'draft')
        booking.with_user(self.student).write({'attendees': 7})
        self.assertEqual(booking.attendees, 7)