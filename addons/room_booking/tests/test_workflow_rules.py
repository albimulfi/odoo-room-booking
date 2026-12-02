from datetime import datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

FUTURE = (datetime.utcnow() + timedelta(days=3)).replace(hour=2, minute=0, second=0, microsecond=0)
FIXED = datetime(2026, 12, 10, 8, 0)    # booking dengan jam tetap untuk tes persetujuan terlambat


@tagged('post_install', '-at_install')
class TestWorkflowRules(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make(name, group_xmlid, role):
            login = '%s@kampus.test' % name.lower().replace(' ', '_')
            return Users.create({
                'name': name, 'login': login, 'email': login, 'room_campus_role': role,
                'groups_id': [(6, 0, [cls.env.ref(group_xmlid).id])]})

        cls.student = make('Mhs Aturan', 'room_booking.group_room_booking_user', 'student')
        cls.pic = make('PIC Aturan', 'room_booking.group_room_booking_approver', 'lecturer')
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Aturan', 'code': 'ATR-1', 'capacity': 20,
            'opening_hour': 0.0, 'closing_hour': 24.0, 'manager_ids': [(6, 0, [cls.pic.id])]})

    def _vals(self, start=FUTURE, **extra):
        vals = {
            'room_id': self.room.id, 'user_id': self.student.id, 'purpose': 'Tes aturan alur',
            'attendees': 5, 'start_datetime': start, 'end_datetime': start + timedelta(hours=2)}
        vals.update(extra)
        return vals

    def _booking(self, start=FUTURE, state='draft'):
        booking = self.env['room.booking'].create(self._vals(start))
        if state != 'draft':
            booking.write({'state': state})
        return booking

    # --- poin 6: jenis pemohon dicatat saat diajukan ---
    def test_role_is_taken_when_booking_is_created(self):
        self.assertEqual(self._booking().requester_role, 'student')

    def test_role_is_refreshed_on_submit_then_frozen(self):
        booking = self._booking()
        self.student.room_campus_role = 'staff'
        booking.with_user(self.student).action_submit()
        self.assertEqual(booking.requester_role, 'staff')
        self.student.room_campus_role = 'lecturer'
        self.assertEqual(booking.requester_role, 'staff')    # booking yang sudah diajukan tidak ikut berubah

    def test_user_cannot_set_role_by_hand(self):
        booking = self._booking()
        Booking = self.env['room.booking'].with_user(self.student)
        with self.assertRaises(AccessError):
            booking.with_user(self.student).write({'requester_role': 'lecturer'})
        with self.assertRaises(AccessError):
            Booking.create(self._vals(requester_role='lecturer'))
        spoofed = Booking.create(self._vals(requester_role=False))    # nilai kosong dari klien juga diabaikan
        self.assertEqual(spoofed.requester_role, 'student')

    # --- poin 10: persetujuan terlambat ---
    def test_approval_after_no_show_grace_is_refused(self):
        booking = self._booking(start=FIXED, state='submitted')
        with patch.object(fields.Datetime, 'now', return_value=FIXED + timedelta(minutes=30)):
            with self.assertRaises(ValidationError):
                booking.with_user(self.pic).action_approve()
        self.assertEqual(booking.state, 'submitted')

    def test_approval_within_grace_is_allowed(self):
        booking = self._booking(start=FIXED, state='submitted')
        with patch.object(fields.Datetime, 'now', return_value=FIXED + timedelta(minutes=10)):
            booking.with_user(self.pic).action_approve()
        self.assertEqual(booking.state, 'approved')

    def test_grace_follows_system_parameter(self):
        self.env['ir.config_parameter'].sudo().set_param('room_booking.noshow_grace_minutes', '60')
        booking = self._booking(start=FIXED, state='submitted')
        with patch.object(fields.Datetime, 'now', return_value=FIXED + timedelta(minutes=30)):
            booking.with_user(self.pic).action_approve()
        self.assertEqual(booking.state, 'approved')