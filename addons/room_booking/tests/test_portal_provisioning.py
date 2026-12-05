from datetime import datetime, timedelta

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

PORTAL_GROUP = 'room_booking.group_room_booking_portal'
USER_GROUP = 'room_booking.group_room_booking_user'
APPROVER_GROUP = 'room_booking.group_room_booking_approver'


@tagged('post_install', '-at_install')
class TestPortalProvisioning(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make(name, role, number, group_xmlid):
            login = '%s@kampus.test' % name.lower().replace(' ', '_')
            return Users.create({
                'name': name, 'login': login, 'email': login, 'room_campus_role': role,
                'room_campus_number': number, 'groups_id': [(6, 0, [cls.env.ref(group_xmlid).id])]})

        cls.student = make('Mhs Konversi Satu', 'student', '2024401', USER_GROUP)
        cls.student2 = make('Mhs Konversi Dua', 'student', '2024402', USER_GROUP)
        cls.lecturer = make('Dosen Konversi', 'lecturer', '1990401', USER_GROUP)
        cls.odd_approver = make('Approver Konversi', 'student', '1980401', APPROVER_GROUP)

    def _convert(self, users, actor=None):
        return users.with_user(actor or self.admin).action_make_room_portal()

    def assertPortal(self, user):
        self.assertTrue(user.share)
        self.assertTrue(user.has_group('base.group_portal'))
        self.assertTrue(user.has_group(PORTAL_GROUP))
        self.assertFalse(user.has_group('base.group_user'))
        self.assertFalse(user.has_group(USER_GROUP))

    def test_internal_students_become_portal_and_keep_their_data(self):
        result = self._convert(self.student | self.student2)
        self.assertEqual(result['tag'], 'display_notification')
        self.assertIn('2 akun dijadikan', result['params']['message'])
        for user in (self.student, self.student2):
            self.assertPortal(user)
            self.assertEqual(user.room_campus_role, 'student')
        self.assertEqual(self.student.room_campus_number, '2024401')

    def test_existing_bookings_stay_with_the_student(self):
        room = self.env['room.room'].create({
            'name': 'Ruang Konversi', 'code': 'KNV-1', 'capacity': 10,
            'opening_hour': 0.0, 'closing_hour': 24.0})
        start = (datetime.utcnow() + timedelta(days=3)).replace(hour=3, minute=0, second=0, microsecond=0)
        booking = self.env['room.booking'].create({
            'room_id': room.id, 'user_id': self.student.id, 'purpose': 'Sebelum konversi', 'attendees': 2,
            'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        self._convert(self.student)
        self.assertEqual(booking.with_user(self.student).purpose, 'Sebelum konversi')
        found = self.env['room.booking'].with_user(self.student).search([('id', '=', booking.id)])
        self.assertEqual(found, booking)

    def test_accounts_that_are_already_portal_are_skipped(self):
        self._convert(self.student)
        result = self._convert(self.student)
        self.assertIn('0 akun dijadikan', result['params']['message'])
        self.assertIn('1 akun sudah portal', result['params']['message'])
        self.assertPortal(self.student)

    def test_refuses_non_students_and_changes_nothing(self):
        with self.assertRaises(UserError) as caught:
            self._convert(self.student | self.lecturer)
        self.assertIn('Dosen Konversi (bukan mahasiswa)', str(caught.exception))
        self.assertFalse(self.student.share)
        self.assertTrue(self.student.has_group(USER_GROUP))

    def test_refuses_approvers_and_administrators(self):
        with self.assertRaises(UserError) as caught:
            self._convert(self.odd_approver)
        self.assertIn('Approver Konversi (Approver atau administrator)', str(caught.exception))
        self.assertFalse(self.odd_approver.share)
        self.admin.room_campus_role = 'student'
        other_admin = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Admin Kedua', 'login': 'admin_kedua@kampus.test', 'room_campus_role': 'student',
            'groups_id': [(6, 0, [self.env.ref('base.group_system').id])]})
        with self.assertRaises(UserError):
            self._convert(other_admin)

    def test_refuses_own_account(self):
        self.student.write({'groups_id': [(4, self.env.ref('base.group_erp_manager').id)]})
        with self.assertRaises(UserError) as caught:
            self._convert(self.student, actor=self.student)
        self.assertIn('akun Anda sendiri', str(caught.exception))

    def test_requires_administrator_rights(self):
        with self.assertRaises(AccessError):
            self._convert(self.student, actor=self.lecturer)
        self.assertFalse(self.student.share)

    def test_server_action_runs_the_conversion(self):
        action = self.env.ref('room_booking.action_res_users_make_room_portal')
        self.assertEqual(action.binding_model_id.model, 'res.users')
        action.with_context(active_model='res.users', active_ids=self.student.ids,
                            active_id=self.student.id).run()
        self.assertPortal(self.student)

    def test_csv_import_with_portal_group_creates_portal_students(self):
        header = ['name', 'login', 'email', 'room_campus_role', 'room_campus_number', 'groups_id/id']
        rows = [
            ['Mhs Impor Satu', 'mhs.impor1@kampus.test', 'mhs.impor1@kampus.test', 'student', '2024501', PORTAL_GROUP],
            ['Mhs Impor Dua', 'mhs.impor2@kampus.test', 'mhs.impor2@kampus.test', 'student', '2024502', PORTAL_GROUP],
        ]
        result = self.env['res.users'].with_context(no_reset_password=True).load(header, rows)
        self.assertFalse(result['messages'], result['messages'])
        users = self.env['res.users'].browse(result['ids'])
        self.assertEqual(len(users), 2)
        for user in users:
            self.assertPortal(user)
            self.assertEqual(user.room_campus_role, 'student')