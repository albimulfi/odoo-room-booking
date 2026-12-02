from datetime import timedelta

from odoo import fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestCompetingRequests(TransactionCase):
    """Pengajuan bersaing: peringatan untuk approver dan penolakan otomatis saat satu disetujui."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make_user(name, login, group):
            return Users.create({
                'name': name, 'login': login, 'email': login,
                'groups_id': [(6, 0, [cls.env.ref(group).id])]})

        user_group = 'room_booking.group_room_booking_user'
        cls.pic = make_user('PIC Saing', 'pic_saing@kampus.test', 'room_booking.group_room_booking_approver')
        cls.alice = make_user('Alice Saing', 'alice_saing@kampus.test', user_group)
        cls.bob = make_user('Bob Saing', 'bob_saing@kampus.test', user_group)
        cls.carol = make_user('Carol Saing', 'carol_saing@kampus.test', user_group)
        Room = cls.env['room.room']
        values = {'capacity': 20, 'opening_hour': 0.0, 'closing_hour': 24.0, 'manager_ids': [(6, 0, [cls.pic.id])]}
        cls.room = Room.create(dict(values, name='Ruang Saing', code='SAING-1'))
        cls.other_room = Room.create(dict(values, name='Ruang Saing Lain', code='SAING-2'))
        cls.start = (fields.Datetime.now() + timedelta(days=3)).replace(
            hour=3, minute=0, second=0, microsecond=0)

    def setUp(self):
        super().setUp()
        params = self.env['ir.config_parameter'].sudo()
        params.set_param('room_booking.max_monthly_requests', '0')
        params.set_param('room_booking.buffer_minutes', '0')

    def _submit(self, owner, offset_minutes=0, room=None, days=0):
        start = self.start + timedelta(days=days, minutes=offset_minutes)
        booking = self.env['room.booking'].create({
            'room_id': (room or self.room).id, 'user_id': owner.id, 'purpose': 'Tes bersaing', 'attendees': 5,
            'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        booking.with_user(owner).action_submit()
        return booking

    def _decision_message(self, booking, user):
        message = self.env['mail.message'].search([
            ('model', '=', 'room.booking'), ('res_id', '=', booking.id),
            ('partner_ids', 'in', user.partner_id.id)], order='id desc', limit=1)
        notification = message.notification_ids.filtered(lambda n: n.res_partner_id == user.partner_id)
        return message, notification

    def test_approving_rejects_overlapping_competitors_only(self):
        first = self._submit(self.alice)
        same = self._submit(self.bob)
        partial = self._submit(self.carol, 60)
        other_day = self._submit(self.bob, days=1)
        first.with_user(self.pic).action_approve()
        self.assertEqual(first.state, 'approved')
        for rival in (same, partial):
            self.assertEqual(rival.state, 'rejected')
            self.assertIn('kegiatan lain', rival.reject_reason)
            self.assertEqual(rival.approver_id, self.pic)
        self.assertEqual(other_day.state, 'submitted')

    def test_competitors_closer_than_the_buffer_are_rejected_too(self):
        self.env['ir.config_parameter'].sudo().set_param('room_booking.buffer_minutes', '30')
        first = self._submit(self.alice)
        too_close = self._submit(self.bob, 135)    # mulai 05:15, jarak 15 menit dari akhir 05:00
        far_enough = self._submit(self.carol, 165)  # mulai 05:45, jarak 45 menit
        first.with_user(self.pic).action_approve()
        self.assertEqual(too_close.state, 'rejected')
        self.assertEqual(far_enough.state, 'submitted')

    def test_other_room_is_not_affected(self):
        first = self._submit(self.alice)
        elsewhere = self._submit(self.bob, room=self.other_room)
        first.with_user(self.pic).action_approve()
        self.assertEqual(elsewhere.state, 'submitted')

    def test_competing_count_warns_the_approver(self):
        first = self._submit(self.alice)
        self._submit(self.bob)
        self._submit(self.carol, 60)
        other_day = self._submit(self.bob, days=1)
        self.assertEqual(first.competing_count, 2)
        self.assertEqual(other_day.competing_count, 0)
        first.with_user(self.pic).action_approve()
        self.assertEqual(first.competing_count, 0)   # sudah disetujui, tidak ada lagi yang bersaing

    def test_approved_and_auto_rejected_requesters_both_get_an_email(self):
        winner = self._submit(self.alice)
        loser = self._submit(self.bob)
        winner.with_user(self.pic).action_approve()
        message, notification = self._decision_message(winner, self.alice)
        self.assertIn('disetujui', message.body)
        self.assertEqual(notification.notification_type, 'email')
        message, notification = self._decision_message(loser, self.bob)
        self.assertIn('ditolak', message.body)
        self.assertIn('kegiatan lain', message.body)
        self.assertEqual(notification.notification_type, 'email')

    def test_manual_rejection_emails_the_reason(self):
        booking = self._submit(self.alice)
        booking.with_user(self.pic)._do_reject('Ruangan dipakai ujian')
        message, notification = self._decision_message(booking, self.alice)
        self.assertIn('Ruangan dipakai ujian', message.body)
        self.assertEqual(notification.notification_type, 'email')