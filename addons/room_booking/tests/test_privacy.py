from datetime import datetime, timedelta

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from .common_api import ApiHttpCase


@tagged('post_install', '-at_install')
class TestCampusNumberPrivacy(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make(name, number, group_xmlid):
            login = '%s@kampus.test' % name.lower().replace(' ', '_')
            return Users.create({
                'name': name, 'login': login, 'email': login, 'room_campus_number': number,
                'groups_id': [(6, 0, [cls.env.ref(group_xmlid).id])]})

        cls.student = make('Mhs Privasi', '2023001', 'room_booking.group_room_booking_user')
        cls.other = make('Mhs Lain Privasi', '2023002', 'room_booking.group_room_booking_user')
        cls.approver = make('Approver Privasi', '1980001', 'room_booking.group_room_booking_approver')
        cls.manager = make('Admin Privasi', '1970001', 'room_booking.group_room_booking_manager')
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Privasi', 'code': 'PRV-1', 'capacity': 10,
            'opening_hour': 0.0, 'closing_hour': 24.0})

    def test_plain_user_cannot_read_other_users_number(self):
        with self.assertRaises(AccessError):
            self.other.with_user(self.student).read(['room_campus_number'])
        with self.assertRaises(AccessError):
            self.env['res.users'].with_user(self.student).search_read(
                [('id', '=', self.other.id)], ['room_campus_number'])

    def test_approver_and_manager_can_read_numbers(self):
        for user in (self.approver, self.manager):
            self.assertEqual(self.student.with_user(user).room_campus_number, '2023001')

    def test_requester_number_on_booking_is_protected_too(self):
        start = datetime(2026, 12, 10, 8, 0)
        booking = self.env['room.booking'].create({
            'room_id': self.room.id, 'user_id': self.student.id, 'purpose': 'Tes privasi',
            'attendees': 2, 'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        with self.assertRaises(AccessError):
            booking.with_user(self.student).read(['requester_number'])
        row = booking.with_user(self.approver).read(['requester_number'])[0]
        self.assertEqual(row['requester_number'], '2023001')

    def test_discuss_app_is_hidden_from_plain_users(self):
        menu = self.env.ref('mail.menu_root_discuss')
        Menu = self.env['ir.ui.menu']
        self.assertFalse(Menu.with_user(self.student).search([('id', '=', menu.id)]))
        self.assertTrue(Menu.with_user(self.approver).search([('id', '=', menu.id)]))


@tagged('post_install', '-at_install')
class TestCampusNumberApi(ApiHttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.create_api_user('Mhs Privasi API', 'privasi_api@kampus.test')
        cls.user.write({'room_campus_number': '2023999'})

    def test_user_still_sees_own_number_in_profile(self):
        self.api_login(self.user)
        res = self.api_get('/api/v1/me')
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()['data']['campus_number'], '2023999')