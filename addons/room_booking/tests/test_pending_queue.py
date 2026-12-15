from datetime import timedelta

from odoo import fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools.safe_eval import safe_eval


@tagged('post_install', '-at_install')
class TestPendingQueue(TransactionCase):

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

        cls.student = make('Mhs Antrean', 'room_booking.group_room_booking_user')
        cls.pic_a = make('PIC Antrean A', 'room_booking.group_room_booking_approver')
        cls.pic_b = make('PIC Antrean B', 'room_booking.group_room_booking_approver')
        cls.admin = make('Admin Antrean', 'room_booking.group_room_booking_manager')

        def room(code, managers):
            return cls.env['room.room'].create({
                'name': 'Ruang %s' % code, 'code': code, 'capacity': 20,
                'opening_hour': 0.0, 'closing_hour': 24.0,
                'manager_ids': [(6, 0, managers.ids)]})

        cls.room_a = room('ANT-A', cls.pic_a)
        cls.room_b = room('ANT-B', cls.pic_b)
        cls.room_free = room('ANT-F', cls.env['res.users'])
        cls.start = (fields.Datetime.now() + timedelta(days=3)).replace(
            hour=3, minute=0, second=0, microsecond=0)

        def booking(room_, owner, state='submitted'):
            rec = cls.env['room.booking'].create({
                'room_id': room_.id, 'user_id': owner.id,
                'purpose': 'Tes antrean', 'attendees': 5,
                'start_datetime': cls.start,
                'end_datetime': cls.start + timedelta(hours=2)})
            rec.write({'state': state})
            return rec

        cls.b_a = booking(cls.room_a, cls.student)
        cls.b_b = booking(cls.room_b, cls.student)
        cls.b_free = booking(cls.room_free, cls.student)
        cls.b_own = booking(cls.room_a, cls.pic_a)
        cls.b_draft = booking(cls.room_a, cls.student, state='draft')
        cls.mine = cls.b_a | cls.b_b | cls.b_free | cls.b_own | cls.b_draft

    def _queue(self, user):
        action = self.env['room.booking'].with_user(user).action_open_pending()
        found = self.env['room.booking'].with_user(user).search(action['domain'])
        return found & self.mine

    def test_approver_sees_only_own_rooms(self):
        queue = self._queue(self.pic_a)
        self.assertIn(self.b_a, queue)
        self.assertNotIn(self.b_b, queue)

    def test_approver_also_sees_legacy_rooms_without_manager(self):
        self.assertIn(self.b_free, self._queue(self.pic_a))
        self.assertIn(self.b_free, self._queue(self.pic_b))

    def test_approver_does_not_see_own_booking_or_drafts(self):
        queue = self._queue(self.pic_a)
        self.assertNotIn(self.b_own, queue)
        self.assertNotIn(self.b_draft, queue)

    def test_other_approver_sees_his_own_room(self):
        queue = self._queue(self.pic_b)
        self.assertIn(self.b_b, queue)
        self.assertNotIn(self.b_a, queue)

    def test_facility_admin_sees_all_submitted(self):
        queue = self._queue(self.admin)
        self.assertEqual(queue, self.b_a | self.b_b | self.b_free | self.b_own)

    def test_static_action_domain_is_filtered_per_user(self):
        """Setelah halaman dimuat ulang, URL hanya menyimpan id tindakan: domain tindakan
        statis harus sudah menyaring menurut wewenang (bukan semua pengajuan)."""
        action = self.env.ref('room_booking.room_booking_pending_action')
        domain = safe_eval(action.domain)
        found_a = self.env['room.booking'].with_user(self.pic_a).search(domain) & self.mine
        self.assertIn(self.b_a, found_a)
        self.assertNotIn(self.b_b, found_a)
        self.assertNotIn(self.b_own, found_a)
        found_admin = self.env['room.booking'].with_user(self.admin).search(domain) & self.mine
        self.assertEqual(found_admin, self.b_a | self.b_b | self.b_free | self.b_own)

    def test_in_my_queue_negation(self):
        Booking = self.env['room.booking'].with_user(self.pic_a)
        rest = Booking.search([('in_my_queue', '=', False)]) & self.mine
        self.assertIn(self.b_b, rest)
        self.assertNotIn(self.b_a, rest)

    def test_server_action_returns_window_action(self):
        server = self.env.ref('room_booking.room_booking_pending_server_action')
        result = server.with_user(self.pic_a).run()
        self.assertEqual(result['res_model'], 'room.booking')
        self.assertIn(('state', '=', 'submitted'), result['domain'])