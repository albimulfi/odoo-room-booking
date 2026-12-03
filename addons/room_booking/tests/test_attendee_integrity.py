from datetime import datetime

from psycopg2 import IntegrityError

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger

START = datetime(2026, 12, 14, 8, 0)
END = datetime(2026, 12, 14, 10, 0)


@tagged('post_install', '-at_install')
class TestAttendeeIntegrity(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        group = cls.env.ref('room_booking.group_room_booking_user')
        cls.owner = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pemohon Integritas', 'login': 'integritas@kampus.test', 'email': 'integritas@kampus.test',
            'groups_id': [(6, 0, [group.id])]})
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Integritas', 'code': 'INT-1', 'capacity': 3,
            'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.booking = cls.env['room.booking'].create({
            'room_id': cls.room.id, 'user_id': cls.owner.id, 'purpose': 'Tes integritas',
            'attendees': 3, 'start_datetime': START, 'end_datetime': END})
        cls.booking.write({'state': 'approved'})

    def _add(self, name, identifier=None, **extra):
        values = {'booking_id': self.booking.id, 'name': name, 'identifier': identifier}
        values.update(extra)
        return self.env['room.booking.attendee'].create(values)

    def _raw_insert(self, name, seq, identifier=None):
        self.env.cr.execute(
            "INSERT INTO room_booking_attendee (booking_id, name, identifier, source, seq) "
            "VALUES (%s, %s, %s, 'manual', %s)", (self.booking.id, name, identifier, seq))

    def test_sequence_numbers_start_at_one(self):
        numbers = [self._add('P%d' % i, 'N%d' % i).seq for i in range(3)]
        self.assertEqual(numbers, [1, 2, 3])

    def test_a_freed_number_is_reused(self):
        first = self._add('A', 'N1')
        second = self._add('B', 'N2')
        self._add('C', 'N3')
        second.unlink()
        self.assertEqual(self._add('D', 'N4').seq, 2)
        self.assertEqual(first.seq, 1)

    def test_several_attendees_created_at_once_get_distinct_numbers(self):
        created = self.env['room.booking.attendee'].create([
            {'booking_id': self.booking.id, 'name': 'X%d' % i, 'identifier': 'M%d' % i} for i in range(3)])
        self.assertEqual(sorted(created.mapped('seq')), [1, 2, 3])

    def test_database_rejects_a_taken_sequence_number(self):
        """Yang kalah dalam permintaan serentak memilih nomor yang sama: database menolaknya."""
        self._add('Sudah hadir', 'N1')
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError):
            with self.env.cr.savepoint():
                self._raw_insert('Penyerobot', 1, 'N2')

    def test_sequence_number_cannot_exceed_capacity(self):
        with self.assertRaises(ValidationError):
            self._add('Kelebihan', 'N9', seq=4)

    def test_capacity_still_blocks_a_fourth_attendee(self):
        for i in range(3):
            self._add('P%d' % i, 'N%d' % i)
        with self.assertRaises(ValidationError):
            self._add('P4', 'N4')
        self.assertEqual(self.booking.attendee_count, 3)

    def test_same_name_without_number_is_rejected(self):
        self._add('Budi')
        with self.assertRaisesRegex(ValidationError, 'sudah tercatat'):
            self._add('  budi ')
        self.assertEqual(self.booking.attendee_count, 1)

    def test_same_name_is_fine_when_numbers_differ_or_exist(self):
        self._add('Budi', '2023001')
        self._add('Budi', '2023002')      # orang berbeda, NIM berbeda
        self._add('Budi')                 # satu tamu tanpa NIM
        self.assertEqual(self.booking.attendee_count, 3)

    def test_different_names_without_number_are_fine(self):
        self._add('Tamu A')
        self._add('Tamu B')
        self.assertEqual(self.booking.attendee_count, 2)

    def test_database_backs_up_the_same_name_rule(self):
        self._add('Budi')
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError):
            with self.env.cr.savepoint():
                self._raw_insert('BUDI ', 50)

    def test_blank_identifier_is_stored_as_empty_and_names_are_trimmed(self):
        attendee = self._add('  Siti  ', '   ')
        self.assertEqual(attendee.name, 'Siti')
        self.assertFalse(attendee.identifier)

    def test_old_attendees_get_numbers_on_upgrade(self):
        attendees = self._add('A', 'N1') | self._add('B', 'N2') | self._add('C', 'N3')
        self.env.cr.execute("UPDATE room_booking_attendee SET seq = NULL WHERE booking_id = %s", (self.booking.id,))
        attendees.invalidate_recordset()
        self.env['room.booking.attendee'].init()
        attendees.invalidate_recordset()
        self.assertEqual(attendees.sorted('id').mapped('seq'), [1, 2, 3])