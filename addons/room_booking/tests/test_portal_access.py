from datetime import datetime, timedelta

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from .common_api import PORTAL_GROUP, ApiHttpCase

APPROVER_GROUP = 'room_booking.group_room_booking_approver'


@tagged('post_install', '-at_install')
class TestPortalGroupAccess(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make(name, number, group_xmlid):
            login = '%s@kampus.test' % name.lower().replace(' ', '_')
            return Users.create({
                'name': name, 'login': login, 'email': login, 'room_campus_number': number,
                'groups_id': [(6, 0, [cls.env.ref(group_xmlid).id])]})

        cls.student = make('Mhs Portal Satu', '2024001', PORTAL_GROUP)
        cls.other = make('Mhs Portal Dua', '2024002', PORTAL_GROUP)
        cls.approver = make('Approver Portal Uji', '1980101', APPROVER_GROUP)
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Portal Uji', 'code': 'PTL-1', 'capacity': 10,
            'opening_hour': 0.0, 'closing_hour': 24.0, 'manager_ids': [(6, 0, [cls.approver.id])]})
        # 3 hari lagi pukul 03:00 UTC (di masa depan, jauh dari tengah malam)
        cls.start = (datetime.utcnow() + timedelta(days=3)).replace(hour=3, minute=0, second=0, microsecond=0)

    def _vals(self, days=0, **extra):
        start = self.start + timedelta(days=days)
        vals = {'room_id': self.room.id, 'purpose': 'Tes portal', 'attendees': 3,
                'start_datetime': start, 'end_datetime': start + timedelta(hours=2)}
        vals.update(extra)
        return vals

    def _approved_booking(self, owner, days):
        booking = self.env['room.booking'].create(self._vals(days=days, user_id=owner.id))
        booking.write({'state': 'approved'})
        return booking

    def test_group_gives_portal_user_type(self):
        self.assertTrue(self.student.share)
        self.assertTrue(self.student.has_group('base.group_portal'))
        self.assertFalse(self.student.has_group('base.group_user'))
        self.assertFalse(self.student.has_group('room_booking.group_room_booking_user'))
        self.assertFalse(self.student.has_group(APPROVER_GROUP))

    def test_portal_student_creates_and_submits_booking(self):
        # tanpa mail_notrack: pelacakan dan chatter harus jalan untuk pengguna portal
        booking = self.env['room.booking'].with_user(self.student).create(self._vals())
        self.assertEqual(booking.user_id, self.student)
        booking.action_submit()
        self.assertEqual(booking.state, 'submitted')
        todo = self.env['mail.activity'].search([
            ('res_model', '=', 'room.booking'), ('res_id', '=', booking.id), ('user_id', '=', self.approver.id)])
        self.assertTrue(todo, 'Approver harus menerima aktivitas persetujuan.')

    def test_portal_student_sees_only_own_bookings(self):
        mine = self.env['room.booking'].with_user(self.student).create(self._vals())
        theirs = self.env['room.booking'].create(self._vals(days=1, user_id=self.other.id))
        seen = self.env['room.booking'].with_user(self.student).search([])
        self.assertIn(mine, seen)
        self.assertNotIn(theirs, seen)
        with self.assertRaises(AccessError):
            theirs.with_user(self.student).read(['purpose'])
        self.assertIn(theirs, self.env['room.booking'].with_user(self.approver).search([]))

    def test_portal_student_cannot_approve(self):
        own = self.env['room.booking'].with_user(self.student).create(self._vals())
        own.action_submit()
        with self.assertRaises(AccessError):
            own.action_approve()

    def test_portal_student_cannot_change_rooms_or_delete_bookings(self):
        with self.assertRaises(AccessError):
            self.room.with_user(self.student).write({'name': 'Diubah'})
        draft = self.env['room.booking'].with_user(self.student).create(self._vals())
        with self.assertRaises(AccessError):
            draft.unlink()

    def test_portal_student_cannot_read_other_users_number(self):
        with self.assertRaises(AccessError):
            self.other.with_user(self.student).read(['room_campus_number'])
        with self.assertRaises(AccessError):
            self.env['res.users'].with_user(self.student).search_read(
                [('id', '=', self.other.id)], ['room_campus_number'])

    def test_portal_student_manages_attendees_only_on_own_bookings(self):
        Attendee = self.env['room.booking.attendee']
        own = self._approved_booking(self.student, 3)
        theirs = self._approved_booking(self.other, 4)
        attendee = Attendee.with_user(self.student).create(
            {'booking_id': own.id, 'name': 'Budi', 'identifier': '2024555'})
        self.assertEqual(attendee.booking_id, own)
        with self.assertRaises(AccessError):
            Attendee.with_user(self.student).create(
                {'booking_id': theirs.id, 'name': 'Siti', 'identifier': '2024556'})


@tagged('post_install', '-at_install')
class TestPortalRoomsApi(ApiHttpCase):
    """Daftar ruangan, slot, ketersediaan, dan nama penanggung jawab untuk mahasiswa portal."""
    api_user_group = PORTAL_GROUP

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.student = cls.create_api_user('Mhs Portal API', 'mhs_portal_api@kampus.test')
        cls.student.write({'room_campus_number': '2024100'})
        cls.other = cls.create_api_user('Mhs Portal Lain', 'mhs_portal_lain@kampus.test')
        cls.approver = cls.create_api_user(
            'Approver Portal API', 'appr_portal_api@kampus.test', group=APPROVER_GROUP)
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Portal API', 'code': 'PTL-API', 'capacity': 10,
            'opening_hour': 0.0, 'closing_hour': 24.0, 'manager_ids': [(6, 0, [cls.approver.id])]})
        # 1 Des 2026 pukul 09:00-11:00 WIB = 02:00-04:00 UTC, terisi oleh mahasiswa LAIN
        start = datetime(2026, 12, 1, 2)
        booking = cls.env['room.booking'].with_context(mail_notrack=True).create({
            'room_id': cls.room.id, 'user_id': cls.other.id, 'purpose': 'Milik orang lain',
            'attendees': 2, 'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        booking.write({'state': 'approved'})

    def test_profile_of_portal_student(self):
        self.api_login(self.student)
        data = self.api_get('/api/v1/me').json()['data']
        self.assertEqual((data['is_approver'], data['campus_number']), (False, '2024100'))

    def test_room_list_and_detail_show_manager_names(self):
        self.api_login(self.student)
        res = self.api_get('/api/v1/rooms', q='PTL-API')
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()['data']['items'][0]['managers'], ['Approver Portal API'])
        res = self.api_get('/api/v1/rooms/%d' % self.room.id)
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()['data']['managers'], ['Approver Portal API'])

    def test_meta_is_available(self):
        self.api_login(self.student)
        self.assertEqual(self.api_get('/api/v1/meta').status_code, 200)

    def test_slots_show_other_peoples_bookings_without_details(self):
        self.api_login(self.student)
        res = self.api_get('/api/v1/rooms/%d/slots' % self.room.id,
                           date_from='2026-12-01T00:00', date_to='2026-12-03T00:00')
        self.assertEqual(res.status_code, 200, res.text)
        items = res.json()['data']['items']
        self.assertEqual([item['status'] for item in items], ['approved'])
        self.assertEqual(set(items[0]), {'start', 'end', 'status', 'status_label'})

    def test_availability_counts_other_peoples_bookings(self):
        self.api_login(self.student)

        def available(start, end):
            res = self.api_get('/api/v1/rooms/available', start=start, end=end)
            self.assertEqual(res.status_code, 200, res.text)
            return [item['id'] for item in res.json()['data']['items']]

        self.assertNotIn(self.room.id, available('2026-12-01T09:30', '2026-12-01T10:30'))
        self.assertIn(self.room.id, available('2026-12-01T11:00', '2026-12-01T12:00'))

    def test_processed_by_shows_approver_name(self):
        start = datetime(2026, 12, 5, 2)
        booking = self.env['room.booking'].with_context(mail_notrack=True).create({
            'room_id': self.room.id, 'user_id': self.student.id, 'purpose': 'Milik sendiri',
            'attendees': 2, 'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        booking.write({'state': 'approved', 'approver_id': self.approver.id})
        self.api_login(self.student)
        res = self.api_get('/api/v1/bookings/%d' % booking.id)
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()['data']['processed_by'], 'Approver Portal API')