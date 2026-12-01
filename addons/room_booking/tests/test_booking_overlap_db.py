from datetime import datetime, timedelta

from psycopg2 import IntegrityError

from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger

START = datetime(2026, 12, 10, 8, 0)   # 08:00 UTC


@tagged('post_install', '-at_install')
class TestBookingOverlapDatabase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        cls.user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pemohon DB', 'login': 'pemohon_db@kampus.test', 'email': 'pemohon_db@kampus.test',
            'groups_id': [(6, 0, [cls.env.ref('room_booking.group_room_booking_user').id])]})
        Room = cls.env['room.room']
        cls.room = Room.create({'name': 'Ruang DB', 'code': 'DB-1', 'capacity': 20,
                                'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.other_room = Room.create({'name': 'Ruang DB Lain', 'code': 'DB-2', 'capacity': 20,
                                      'opening_hour': 0.0, 'closing_hour': 24.0})

    def _booking(self, room=None, start=START, state='draft'):
        booking = self.env['room.booking'].create({
            'room_id': (room or self.room).id, 'user_id': self.user.id, 'purpose': 'Tes bentrok DB',
            'attendees': 5, 'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        if state != 'draft':
            booking.write({'state': state})
        return booking

    def _check_db(self):
        """Paksa database memeriksa constraint yang ditunda (biasanya baru diperiksa saat commit)."""
        self.env.flush_all()
        self.env.cr.execute('SET CONSTRAINTS ALL IMMEDIATE')
        self.env.cr.execute('SET CONSTRAINTS ALL DEFERRED')

    def test_constraint_is_installed_and_deferred(self):
        self.env.cr.execute(
            "SELECT condeferrable, condeferred FROM pg_constraint "
            "WHERE conname = 'room_booking_no_active_overlap'")
        self.assertEqual(
            self.env.cr.fetchall(), [(True, True)],
            "Constraint anti-bentrok belum terpasang. Cek ekstensi btree_gist dan log 'unable to add constraint'.")

    def test_database_blocks_overlap_when_python_check_is_bypassed(self):
        for state in ('submitted', 'approved'):
            with self.subTest(state=state):
                first = self._booking(start=START + timedelta(days=1 if state == 'approved' else 0), state=state)
                second = self._booking(start=first.start_datetime + timedelta(hours=1))   # draft, tumpang tindih
                # UPDATE langsung lewat SQL meniru dua transaksi yang saling tidak melihat.
                self.env.cr.execute("UPDATE room_booking SET state = %s WHERE id = %s", [state, second.id])
                with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError):
                    self._check_db()
                self.env.cr.execute("UPDATE room_booking SET state = 'draft' WHERE id = %s", [second.id])

    def test_back_to_back_bookings_are_allowed(self):
        self._booking(state='approved')
        self._booking(start=START + timedelta(hours=2), state='approved')   # mulai tepat saat yang lain selesai
        self._check_db()

    def test_other_room_and_inactive_states_are_allowed(self):
        self._booking(state='approved')
        self._booking(room=self.other_room, state='approved')   # ruangan lain, jam sama
        for state in ('draft', 'cancelled', 'rejected', 'no_show', 'done'):
            overlapping = self._booking(start=START + timedelta(minutes=30))
            self.env.cr.execute("UPDATE room_booking SET state = %s WHERE id = %s", [state, overlapping.id])
        self._check_db()