from datetime import datetime

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from .common_api import ApiHttpCase

START = datetime(2026, 12, 21, 8, 0)
END = datetime(2026, 12, 21, 10, 0)

USER = 'room_booking.group_room_booking_user'
APPROVER = 'room_booking.group_room_booking_approver'
MANAGER = 'room_booking.group_room_booking_manager'


@tagged('post_install', '-at_install')
class TestCancelRoles(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make_user(name, login, group):
            return Users.create({
                'name': name, 'login': login, 'email': login,
                'groups_id': [(6, 0, [cls.env.ref(group).id])]})

        cls.owner = make_user('Pemohon Batal', 'batal_owner@kampus.test', USER)
        cls.outsider = make_user('Mahasiswa Lain', 'batal_outsider@kampus.test', USER)
        cls.pic = make_user('Pengelola Batal', 'batal_pic@kampus.test', APPROVER)
        cls.other_approver = make_user('Approver Lain', 'batal_other@kampus.test', APPROVER)
        cls.admin = make_user('Admin Batal', 'batal_admin@kampus.test', MANAGER)
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Batal', 'code': 'BTL-1', 'capacity': 5,
            'opening_hour': 0.0, 'closing_hour': 24.0, 'manager_ids': [(6, 0, [cls.pic.id])]})

    def _booking(self, state):
        booking = self.env['room.booking'].create({
            'room_id': self.room.id, 'user_id': self.owner.id, 'purpose': 'Tes batal',
            'attendees': 2, 'start_datetime': START, 'end_datetime': END})
        booking.write({'state': state})
        return booking

    def test_owner_can_cancel_and_reopen_own_booking(self):
        for state in ('draft', 'submitted', 'approved'):
            with self.subTest(state=state):
                booking = self._booking(state)
                booking.with_user(self.owner).action_cancel()
                self.assertEqual(booking.state, 'cancelled')
                booking.with_user(self.owner).action_set_draft()
                self.assertEqual(booking.state, 'draft')

    def test_room_manager_can_cancel_and_reopen_someone_elses_booking(self):
        booking = self._booking('approved')
        booking.with_user(self.pic).action_cancel()
        self.assertEqual(booking.state, 'cancelled')
        booking.with_user(self.pic).action_set_draft()
        self.assertEqual(booking.state, 'draft')

    def test_facility_admin_can_cancel_any_booking(self):
        booking = self._booking('approved')
        booking.with_user(self.admin).action_cancel()
        self.assertEqual(booking.state, 'cancelled')

    def test_approver_of_another_room_cannot_cancel_or_reopen(self):
        approved = self._booking('approved')
        with self.assertRaisesRegex(AccessError, 'pengelola'):
            approved.with_user(self.other_approver).action_cancel()
        self.assertEqual(approved.state, 'approved')
        cancelled = self._booking('cancelled')
        with self.assertRaises(AccessError):
            cancelled.with_user(self.other_approver).action_set_draft()
        self.assertEqual(cancelled.state, 'cancelled')

    def test_another_student_cannot_touch_the_booking(self):
        booking = self._booking('approved')
        with self.assertRaises(AccessError):
            booking.with_user(self.outsider).action_cancel()
        self.assertEqual(booking.state, 'approved')

    def test_can_manage_flag_follows_the_role(self):
        booking = self._booking('approved')
        expected = ((self.owner, True), (self.pic, True), (self.admin, True), (self.other_approver, False))
        for user, value in expected:
            with self.subTest(user=user.name):
                self.assertEqual(booking.with_user(user).can_manage, value)

    def test_internal_superuser_calls_are_not_blocked(self):
        booking = self._booking('approved')
        booking.with_user(self.other_approver).sudo().action_cancel()
        self.assertEqual(booking.state, 'cancelled')


@tagged('post_install', '-at_install')
class TestCancelRolesApi(ApiHttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner = cls.create_api_user('Pemohon Batal API', 'batal_owner_api@kampus.test')
        cls.pic = cls.create_api_user('Pengelola Batal API', 'batal_pic_api@kampus.test', APPROVER)
        cls.other_approver = cls.create_api_user('Approver Lain API', 'batal_other_api@kampus.test', APPROVER)
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Batal API', 'code': 'BTL-API', 'capacity': 5,
            'opening_hour': 0.0, 'closing_hour': 24.0, 'manager_ids': [(6, 0, [cls.pic.id])]})
        cls.booking = cls.env['room.booking'].with_context(mail_notrack=True).create({
            'room_id': cls.room.id, 'user_id': cls.owner.id, 'purpose': 'Tes batal API',
            'attendees': 2, 'start_datetime': START, 'end_datetime': END})
        cls.booking.write({'state': 'approved'})

    def _cancel(self):
        return self.api_post('/api/v1/bookings/%d/cancel' % self.booking.id)

    def _can_cancel(self):
        res = self.api_get('/api/v1/bookings/%d' % self.booking.id)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()['data']['can_cancel']

    def test_approver_of_another_room_gets_403(self):
        self.api_login(self.other_approver)
        self.assertFalse(self._can_cancel())
        res = self._cancel()
        self.assertEqual(res.status_code, 403, res.text)
        self.assertEqual(res.json()['error']['code'], 'forbidden')
        self.assertEqual(self.booking.state, 'approved')

    def test_room_manager_can_cancel(self):
        self.api_login(self.pic)
        self.assertTrue(self._can_cancel())
        res = self._cancel()
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(self.booking.state, 'cancelled')

    def test_owner_can_cancel(self):
        self.api_login(self.owner)
        self.assertTrue(self._can_cancel())
        self.assertEqual(self._cancel().status_code, 200)
        self.assertEqual(self.booking.state, 'cancelled')