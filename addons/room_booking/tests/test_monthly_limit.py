from datetime import timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestMonthlyLimit(TransactionCase):
    """Batas pengajuan per pemohon per bulan kegiatan."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make_user(name, login, group):
            return Users.create({
                'name': name, 'login': login, 'email': login,
                'groups_id': [(6, 0, [cls.env.ref(group).id])]})

        cls.pic = make_user('PIC Bulanan', 'pic_bulanan@kampus.test', 'room_booking.group_room_booking_approver')
        cls.alice = make_user('Alice Bulanan', 'alice_bulanan@kampus.test', 'room_booking.group_room_booking_user')
        cls.bob = make_user('Bob Bulanan', 'bob_bulanan@kampus.test', 'room_booking.group_room_booking_user')
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Bulanan', 'code': 'BLN-1', 'capacity': 20,
            'opening_hour': 0.0, 'closing_hour': 24.0, 'manager_ids': [(6, 0, [cls.pic.id])]})
        # Hari pertama sebuah bulan sekitar tiga bulan lagi (00:00 UTC), jauh dari hari ini.
        cls.first = (fields.Datetime.now() + timedelta(days=90)).replace(
            day=1, hour=0, minute=0, second=0, microsecond=0)

    def setUp(self):
        super().setUp()
        params = self.env['ir.config_parameter'].sudo()
        params.set_param('room_booking.max_monthly_requests', '3')
        params.set_param('room_booking.timezone', 'Asia/Jakarta')

    def _start(self, day, hour=3):
        """Tanggal ke-`day` bulan uji pukul `hour` UTC (10:00 WIB bila hour=3)."""
        return self.first + timedelta(days=day - 1, hours=hour)

    def _booking(self, owner, start, hours=2):
        return self.env['room.booking'].create({
            'room_id': self.room.id, 'user_id': owner.id, 'purpose': 'Tes batas bulanan', 'attendees': 5,
            'start_datetime': start, 'end_datetime': start + timedelta(hours=hours)})

    def _submit(self, owner, start):
        booking = self._booking(owner, start)
        booking.with_user(owner).action_submit()
        return booking

    def _fill_quota(self, owner, count=3):
        return [self._submit(owner, self._start(4 + i)) for i in range(count)]

    def test_request_over_the_limit_is_blocked(self):
        self._fill_quota(self.alice)
        with self.assertRaisesRegex(ValidationError, 'per bulan'):
            self._submit(self.alice, self._start(20))

    def test_other_month_and_other_user_are_not_counted(self):
        self._fill_quota(self.alice)
        self._submit(self.alice, self._start(35))   # bulan berikutnya
        self._submit(self.bob, self._start(20))     # pemohon lain, bulan yang sama

    def test_cancelled_and_rejected_requests_free_the_quota(self):
        first, second, third = self._fill_quota(self.alice)
        first.with_user(self.alice).action_cancel()
        second.with_user(self.pic)._do_reject('Tes')
        self.assertEqual(third.state, 'submitted')
        self._submit(self.alice, self._start(20))
        self._submit(self.alice, self._start(21))
        with self.assertRaisesRegex(ValidationError, 'per bulan'):
            self._submit(self.alice, self._start(22))

    def test_drafts_do_not_count(self):
        for day in range(10, 16):
            self._booking(self.alice, self._start(day))
        self._submit(self.alice, self._start(20))

    def test_zero_means_no_limit(self):
        self.env['ir.config_parameter'].sudo().set_param('room_booking.max_monthly_requests', '0')
        self._fill_quota(self.alice, count=6)

    def test_month_follows_the_campus_timezone(self):
        # 20:00 UTC pada hari terakhir bulan sebelumnya = 03:00 WIB tanggal 1 bulan uji
        late_start = self._start(1, hour=0) - timedelta(hours=4)
        for i in range(3):
            self._submit(self.alice, late_start + timedelta(hours=i))
        self._submit(self.alice, self._start(1, hour=0) - timedelta(days=10))   # bulan sebelumnya: tidak terhitung
        with self.assertRaisesRegex(ValidationError, 'per bulan'):
            self._submit(self.alice, self._start(10))