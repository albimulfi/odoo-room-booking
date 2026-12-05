import json
from datetime import datetime, timedelta

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from .common_api import PORTAL_GROUP, ApiHttpCase

APPROVER_GROUP = 'room_booking.group_room_booking_approver'
USER_GROUP = 'room_booking.group_room_booking_user'


def _future_start():
    return (datetime.utcnow() + timedelta(days=3)).replace(hour=3, minute=0, second=0, microsecond=0)


@tagged('post_install', '-at_install')
class TestPortalDataLeaks(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make(name, number, group_xmlid):
            login = '%s@kampus.test' % name.lower().replace(' ', '_')
            return Users.create({
                'name': name, 'login': login, 'email': login, 'room_campus_number': number,
                'groups_id': [(6, 0, [cls.env.ref(group_xmlid).id])]})

        cls.student = make('Mhs Bocor Satu', '2024201', PORTAL_GROUP)
        cls.other = make('Mhs Bocor Dua', '2024202', PORTAL_GROUP)
        cls.lecturer = make('Dosen Bocor', '1990201', USER_GROUP)
        cls.approver = make('Approver Bocor', '1980201', APPROVER_GROUP)
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Bocor', 'code': 'BCR-1', 'capacity': 10,
            'opening_hour': 0.0, 'closing_hour': 24.0, 'manager_ids': [(6, 0, [cls.approver.id])]})
        cls.start = _future_start()

    def _vals(self, days=0, **extra):
        start = self.start + timedelta(days=days)
        vals = {'room_id': self.room.id, 'purpose': 'Tes bocor', 'attendees': 3,
                'start_datetime': start, 'end_datetime': start + timedelta(hours=2)}
        vals.update(extra)
        return vals

    def _approved(self, owner, days):
        booking = self.env['room.booking'].create(self._vals(days=days, user_id=owner.id))
        booking.write({'state': 'approved'})
        return booking

    def assertHidden(self, getter):
        """Hasilnya kosong, atau pengambilannya ditolak (AccessError): keduanya berarti tidak bocor."""
        try:
            result = getter()
        except AccessError:
            return
        self.assertFalse(result)

    # --- akun dan kontak -------------------------------------------------
    def test_portal_sees_only_own_user_record(self):
        Users = self.env['res.users'].with_user(self.student)
        ids = [self.student.id, self.other.id, self.approver.id, self.lecturer.id]
        self.assertEqual(Users.search([('id', 'in', ids)]), self.student)
        with self.assertRaises(AccessError):
            self.other.with_user(self.student).read(['login'])

    def test_portal_cannot_list_partners_of_other_users(self):
        Partner = self.env['res.partner'].with_user(self.student)
        others = (self.other | self.approver | self.lecturer).partner_id
        self.assertFalse(Partner.search([('id', 'in', others.ids)]))
        self.assertTrue(Partner.search([('id', '=', self.student.partner_id.id)]))

    # --- NIM / NIP -------------------------------------------------------
    def test_portal_cannot_search_by_campus_number(self):
        Users = self.env['res.users'].with_user(self.student)
        with self.assertRaises(AccessError):
            Users.search([('room_campus_number', '=', '2024202')])
        with self.assertRaises(AccessError):
            Users.search_count([('room_campus_number', 'like', '2024')])
        with self.assertRaises(AccessError):
            Users.read_group([('room_campus_number', 'like', '2024')], ['id:count'], [])

    def test_internal_user_without_approver_role_cannot_search_by_campus_number(self):
        with self.assertRaises(AccessError):
            self.env['res.users'].with_user(self.lecturer).search([('room_campus_number', '=', '2024201')])

    def test_approver_can_still_search_by_campus_number(self):
        found = self.env['res.users'].with_user(self.approver).search([('room_campus_number', '=', '2024201')])
        self.assertEqual(found, self.student)

    # --- pemohon booking -------------------------------------------------
    def test_requester_cannot_assign_booking_to_someone_else(self):
        Booking = self.env['room.booking']
        with self.assertRaises(AccessError):
            Booking.with_user(self.student).create(self._vals(user_id=self.other.id))
        mine = Booking.with_user(self.student).create(self._vals())
        with self.assertRaises(AccessError):
            mine.write({'user_id': self.other.id})
        mine.write({'purpose': 'Judul baru', 'user_id': self.student.id})   # akun sendiri tetap boleh
        self.assertEqual(mine.purpose, 'Judul baru')

    def test_approver_can_still_book_on_behalf_of_someone(self):
        booking = self.env['room.booking'].with_user(self.approver).create(self._vals(user_id=self.student.id))
        self.assertEqual(booking.user_id, self.student)

    # --- peserta ---------------------------------------------------------
    def test_attendee_server_fields_cannot_be_set_over_rpc(self):
        Attendee = self.env['room.booking.attendee'].with_user(self.student)
        own = self._approved(self.student, 3)
        theirs = self._approved(self.other, 4)
        for extra in ({'source': 'qr'}, {'user_id': self.other.id}, {'seq': 2}):
            with self.assertRaises(AccessError):
                Attendee.create(dict({'booking_id': own.id, 'name': 'Palsu', 'identifier': '2024600'}, **extra))
        attendee = Attendee.create({'booking_id': own.id, 'name': 'Budi', 'identifier': '2024555'})
        self.assertEqual((attendee.source, attendee.seq, attendee.user_id), ('manual', 1, self.env['res.users']))
        attendee.write({'name': 'Budi Santoso'})   # field biasa tetap boleh
        for change in ({'source': 'qr'}, {'seq': 3}, {'user_id': self.other.id}, {'booking_id': theirs.id}):
            with self.assertRaises(AccessError):
                attendee.write(change)

    def test_portal_cannot_read_other_attendees(self):
        theirs = self._approved(self.other, 4)
        self.env['room.booking.attendee'].create({'booking_id': theirs.id, 'name': 'Siti', 'identifier': '2024700'})
        self.assertHidden(lambda: self.env['room.booking.attendee'].with_user(self.student).search(
            [('booking_id', '=', theirs.id)]))

    # --- obrolan, pengikut, aktivitas pada booking orang lain --------------
    def test_portal_cannot_read_chatter_of_other_bookings(self):
        theirs = self._approved(self.other, 4)
        theirs.message_post(body='Catatan untuk booking ini')
        theirs.activity_schedule('mail.mail_activity_data_todo', user_id=self.approver.id, summary='Tindak lanjut')
        domain_msg = [('model', '=', 'room.booking'), ('res_id', '=', theirs.id)]
        domain_rel = [('res_model', '=', 'room.booking'), ('res_id', '=', theirs.id)]
        self.assertTrue(self.env['mail.message'].search(domain_msg))      # pembanding: datanya memang ada
        self.assertTrue(self.env['mail.activity'].search(domain_rel))
        self.assertHidden(lambda: self.env['mail.message'].with_user(self.student).search(domain_msg))
        self.assertHidden(lambda: self.env['mail.followers'].with_user(self.student).search(domain_rel))
        self.assertHidden(lambda: self.env['mail.activity'].with_user(self.student).search(domain_rel))

    def test_slot_view_has_no_requester_information(self):
        fields_ = set(self.env['room.booking.slot']._fields)
        self.assertFalse({'user_id', 'purpose', 'attendees', 'notes', 'organization_id'} & fields_)


@tagged('post_install', '-at_install')
class TestPortalRpc(ApiHttpCase):
    """Panggilan RPC Odoo (/web/dataset/call_kw) memakai sesi yang sama dengan web RuangIn."""
    api_user_group = PORTAL_GROUP

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.student = cls.create_api_user('Mhs RPC Satu', 'mhs_rpc_satu@kampus.test')
        cls.student.write({'room_campus_number': '2024301'})
        cls.other = cls.create_api_user('Mhs RPC Dua', 'mhs_rpc_dua@kampus.test')
        cls.other.write({'room_campus_number': '2024302'})
        cls.approver = cls.create_api_user('Approver RPC', 'appr_rpc@kampus.test', group=APPROVER_GROUP)
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang RPC', 'code': 'RPC-1', 'capacity': 10,
            'opening_hour': 0.0, 'closing_hour': 24.0, 'manager_ids': [(6, 0, [cls.approver.id])]})
        start = datetime(2026, 12, 8, 2)
        Booking = cls.env['room.booking'].with_context(mail_notrack=True)
        cls.mine = Booking.create({
            'room_id': cls.room.id, 'user_id': cls.student.id, 'purpose': 'Milik sendiri',
            'attendees': 2, 'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        cls.theirs = Booking.create({
            'room_id': cls.room.id, 'user_id': cls.other.id, 'purpose': 'Milik orang lain',
            'attendees': 2, 'start_datetime': start + timedelta(days=1),
            'end_datetime': start + timedelta(days=1, hours=2)})

    def _rpc(self, model, method, args=None, kwargs=None):
        res = self.url_open('/web/dataset/call_kw/%s/%s' % (model, method), data=json.dumps({
            'jsonrpc': '2.0', 'method': 'call',
            'params': {'model': model, 'method': method, 'args': args or [], 'kwargs': kwargs or {}}}),
            headers={'Content-Type': 'application/json'})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def test_user_list_contains_only_self(self):
        self.api_login(self.student)
        reply = self._rpc('res.users', 'search_read', [[]], {'fields': ['name', 'login']})
        self.assertEqual([row['id'] for row in reply['result']], [self.student.id], reply)

    def test_partner_list_excludes_other_users(self):
        self.api_login(self.student)
        reply = self._rpc('res.partner', 'search_read', [[]], {'fields': ['name']})
        ids = {row['id'] for row in reply.get('result', [])}
        self.assertIn(self.student.partner_id.id, ids)
        self.assertFalse(ids & {self.other.partner_id.id, self.approver.partner_id.id}, reply)

    def test_booking_list_contains_only_own(self):
        self.api_login(self.student)
        reply = self._rpc('room.booking', 'search_read', [[]], {'fields': ['purpose']})
        self.assertEqual([row['id'] for row in reply['result']], [self.mine.id], reply)

    def test_campus_number_is_neither_readable_nor_searchable(self):
        self.api_login(self.student)
        read = self._rpc('res.users', 'read', [[self.other.id], ['room_campus_number']])
        self.assertIn('error', read)
        search = self._rpc('res.users', 'search_read', [[('room_campus_number', '!=', False)]], {'fields': ['name']})
        self.assertIn('error', search)
        count = self._rpc('res.users', 'search_count', [[('room_campus_number', '=', '2024302')]])
        self.assertIn('error', count)