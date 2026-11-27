from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.room_booking_demo.models.demo_loader import ROOMS


@tagged('post_install', '-at_install')
class TestRoomBookingDemo(TransactionCase):
    """Data demo sudah dimuat saat modul dipasang (post_init_hook)."""

    def test_demo_data_is_loaded_once(self):
        Booking = self.env['room.booking']
        before = Booking.search_count([])
        self.assertGreater(before, 100)
        self.assertFalse(self.env['room.booking.demo'].load())
        self.assertEqual(Booking.search_count([]), before)

    def test_every_demo_room_has_a_manager(self):
        rooms = self.env['room.room'].search([('code', 'in', [row[0] for row in ROOMS])])
        self.assertEqual(len(rooms), len(ROOMS))
        for room in rooms:
            self.assertTrue(room.manager_ids, room.name)

    def test_all_states_are_represented(self):
        states = set(self.env['room.booking'].search([]).mapped('state'))
        for state in ('submitted', 'approved', 'done', 'no_show', 'cancelled', 'rejected'):
            self.assertIn(state, states)

    def test_attendance_has_both_sources_and_respects_capacity(self):
        attendees = self.env['room.booking.attendee'].search([])
        self.assertEqual(set(attendees.mapped('source')), {'qr', 'manual'})
        for booking in attendees.booking_id:
            self.assertLessEqual(booking.attendee_count, booking.room_id.capacity)

    def test_demo_users_have_campus_roles(self):
        users = self.env['res.users'].search([('login', 'like', 'demo_%@kampus.demo')])
        self.assertEqual(set(users.mapped('room_campus_role')), {'student', 'lecturer', 'staff'})