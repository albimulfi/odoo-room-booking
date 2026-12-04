from datetime import datetime
from unittest.mock import patch

from odoo.exceptions import AccessError, MissingError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from ..controllers.api_base import (
    GENERIC_ACCESS_MESSAGE, ApiError, login_database, safe_access_message)
from .common_api import API_PASSWORD, ApiHttpCase

START = datetime(2026, 12, 22, 8, 0)
END = datetime(2026, 12, 22, 10, 0)

ORM_MESSAGES = (
    "You are not allowed to access 'Room Booking' (room.booking) records.\n\n"
    "This operation is allowed for the following groups:\n\t- Room Booking/Admin\n\n"
    "Contact your administrator to request access if necessary.",
    "Due to security restrictions, you are not allowed to access 'Room' (room.room) records.",
    "The requested operation can not be completed due to security restrictions.\n\n"
    "Document type: Room Booking (room.booking)\nOperation: write\nUser: 2\nFields:\n- state (allowed for groups 'X')",
)

OUR_MESSAGES = (
    "Hanya pemohon, pengelola Ruang A, atau Admin Fasilitas yang dapat membatalkan atau mengembalikan booking ini.",
    "Anda tidak dapat memproses booking milik sendiri. Booking ini diproses penanggung jawab lain.",
    "Hanya Approver yang dapat melakukan aksi ini.",
)


@tagged('post_install', '-at_install')
class TestSafeMessages(TransactionCase):

    def test_technical_odoo_messages_are_replaced(self):
        for message in ORM_MESSAGES:
            with self.subTest(message=message[:40]):
                self.assertEqual(safe_access_message(AccessError(message)), GENERIC_ACCESS_MESSAGE)

    def test_our_own_messages_pass_through(self):
        for message in OUR_MESSAGES:
            with self.subTest(message=message[:40]):
                self.assertEqual(safe_access_message(AccessError(message)), message)

    def test_login_database_comes_only_from_the_server(self):
        self.assertEqual(login_database('db_kampus'), 'db_kampus')
        for missing in (None, False, ''):
            with self.subTest(value=missing), self.assertRaises(ApiError) as caught:
                login_database(missing)
            self.assertEqual(caught.exception.code, 'no_database')


@tagged('post_install', '-at_install')
class TestApiErrorSafety(ApiHttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner = cls.create_api_user('Pemohon Aman', 'aman_owner@kampus.test')
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Aman', 'code': 'AMN-1', 'capacity': 5,
            'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.booking = cls.env['room.booking'].with_context(mail_notrack=True).create({
            'room_id': cls.room.id, 'user_id': cls.owner.id, 'purpose': 'Tes aman',
            'attendees': 2, 'start_datetime': START, 'end_datetime': END})
        cls.booking.write({'state': 'approved'})

    def _cancel_raising(self, error):
        self.api_login(self.owner)
        model = type(self.env['room.booking'])
        with patch.object(model, 'action_cancel', side_effect=error):
            return self.api_post('/api/v1/bookings/%d/cancel' % self.booking.id)

    def test_odoo_access_error_does_not_leak_model_names(self):
        res = self._cancel_raising(AccessError(ORM_MESSAGES[0]))
        self.assertEqual(res.status_code, 403, res.text)
        self.assertEqual(res.json()['error']['code'], 'forbidden')
        self.assertEqual(res.json()['error']['message'], GENERIC_ACCESS_MESSAGE)
        self.assertNotIn('room.booking', res.text)

    def test_missing_record_error_does_not_leak_model_names(self):
        res = self._cancel_raising(MissingError(
            "Record does not exist or has been deleted.\n(Record: room.booking(99,), User: 2)"))
        self.assertEqual(res.status_code, 404, res.text)
        self.assertEqual(res.json()['error']['code'], 'not_found')
        self.assertEqual(res.json()['error']['message'], 'Data tidak ditemukan.')
        self.assertNotIn('room.booking', res.text)

    def test_our_own_access_message_still_reaches_the_client(self):
        res = self._cancel_raising(AccessError(OUR_MESSAGES[0]))
        self.assertEqual(res.status_code, 403, res.text)
        self.assertEqual(res.json()['error']['message'], OUR_MESSAGES[0])

    def test_login_ignores_the_database_sent_by_the_client(self):
        res = self.api_post('/api/v1/auth/login', {
            'login': self.owner.login, 'password': API_PASSWORD, 'db': 'database_yang_tidak_ada'})
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(self.api_get('/api/v1/me').status_code, 200)