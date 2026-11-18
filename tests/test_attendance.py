from datetime import datetime, timedelta

from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestRoomBookingAttendance(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        g_user = cls.env.ref('room_booking.group_room_booking_user')
        g_approver = cls.env.ref('room_booking.group_room_booking_approver')
        cls.owner = Users.create({
            'name': 'Pemohon Hadir', 'login': 'hadir_a@kampus.test', 'email': 'hadir_a@kampus.test',
            'groups_id': [(6, 0, [g_user.id])]})
        cls.other = Users.create({
            'name': 'Pengguna Lain', 'login': 'hadir_b@kampus.test', 'email': 'hadir_b@kampus.test',
            'groups_id': [(6, 0, [g_user.id])]})
        cls.approver = Users.create({
            'name': 'Approver Hadir', 'login': 'hadir_c@kampus.test', 'email': 'hadir_c@kampus.test',
            'groups_id': [(6, 0, [g_approver.id])]})
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Hadir', 'code': 'HDR-1', 'capacity': 3, 'opening_hour': 0.0, 'closing_hour': 24.0})

    def _booking(self, state='approved', attendees=2, day=10):
        start = datetime(2026, 9, day, 8)
        booking = self.env['room.booking'].create({
            'room_id': self.room.id, 'user_id': self.owner.id, 'purpose': 'Tes kehadiran',
            'attendees': attendees, 'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        booking.write({'state': state})
        return booking

    def _attendee(self, booking, name='Budi', identifier=None, user=None):
        env = self.env if user is None else self.env(user=user)
        return env['room.booking.attendee'].create({
            'booking_id': booking.id, 'name': name, 'identifier': identifier})

    def test_attendees_are_counted(self):
        booking = self._booking()
        self._attendee(booking, 'Budi', '2023001')
        self._attendee(booking, 'Sari', '2023002')
        self.assertEqual(booking.attendee_count, 2)
        self.assertFalse(booking.over_registered)

    def test_attendance_allowed_on_approved_and_done(self):
        for state in ('approved', 'done'):
            self.assertTrue(self._attendee(self._booking(state), 'Budi'))

    def test_attendance_rejected_on_other_states(self):
        for state in ('draft', 'submitted', 'rejected', 'no_show', 'cancelled'):
            booking = self._booking(state)
            with self.assertRaises(ValidationError):
                self._attendee(booking, 'Budi')

    def test_room_capacity_blocks_extra_attendee(self):
        booking = self._booking(attendees=2)
        for i in range(3):                                 # kapasitas ruangan = 3
            self._attendee(booking, 'Peserta %s' % i, 'ID%s' % i)
        with self.assertRaises(ValidationError):
            self._attendee(booking, 'Peserta ke-4', 'ID4')
        self.assertEqual(booking.attendee_count, 3)

    def test_exceeding_registered_number_only_warns(self):
        booking = self._booking(attendees=2)               # terdaftar 2, kapasitas 3
        for i in range(3):
            self._attendee(booking, 'Peserta %s' % i, 'ID%s' % i)
        self.assertEqual(booking.attendee_count, 3)
        self.assertTrue(booking.over_registered)

    def test_same_identifier_cannot_attend_twice(self):
        booking = self._booking()
        self._attendee(booking, 'Budi', '2023001')
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError):
            with self.env.cr.savepoint():
                self._attendee(booking, 'Budi lagi', '2023001')

    def test_guests_without_identifier_are_allowed(self):
        booking = self._booking()
        self._attendee(booking, 'Tamu 1')
        self._attendee(booking, 'Tamu 2')
        self.assertEqual(booking.attendee_count, 2)

    def test_same_identifier_allowed_on_different_bookings(self):
        self._attendee(self._booking(day=10), 'Budi', '2023001')
        self._attendee(self._booking(day=11), 'Budi', '2023001')

    def test_owner_can_record_but_other_users_cannot_see_or_add(self):
        booking = self._booking()
        self._attendee(booking, 'Budi', '2023001', user=self.owner)
        Attendee = self.env['room.booking.attendee']
        self.assertEqual(len(Attendee.with_user(self.owner).search([('booking_id', '=', booking.id)])), 1)
        self.assertFalse(Attendee.with_user(self.other).search([('booking_id', '=', booking.id)]))
        with self.assertRaises(AccessError):
            self._attendee(booking, 'Penyusup', user=self.other)
        self.assertEqual(len(Attendee.with_user(self.approver).search([('booking_id', '=', booking.id)])), 1)

    def test_removing_attendee_updates_count(self):
        booking = self._booking()
        first = self._attendee(booking, 'Budi', '2023001')
        self._attendee(booking, 'Sari', '2023002')
        first.unlink()
        self.assertEqual(booking.attendee_count, 1)

    def test_attendees_follow_booking_when_deleted(self):
        booking = self._booking('draft')
        self.assertEqual(booking.attendee_count, 0)
        booking.unlink()

    def test_report_uses_present_count(self):
        booking = self._booking('approved', 3, 3)
        for i in range(2):
            self.env['room.booking.attendee'].create({
                'booking_id': booking.id,
                'name': 'Peserta %s' % i,
                'identifier': 'NIM%s' % i,
            })
        booking.state = 'done'
        self.env.flush_all()
        row = self.env['room.booking.report'].search([('booking_id', '=', booking.id)])
        self.assertEqual(row.attendees, 3)
        self.assertEqual(row.present_count, 2)