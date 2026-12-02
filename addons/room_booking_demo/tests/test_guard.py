from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.room_booking_demo.models.demo_loader import ALLOW_PARAM, PASSWORD, PASSWORD_PARAM


@tagged('post_install', '-at_install')
class TestDemoGuard(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Demo = self.env['room.booking.demo']
        self.Params = self.env['ir.config_parameter'].sudo()
        self.Params.search([('key', 'in', [ALLOW_PARAM, PASSWORD_PARAM])]).unlink()

    def _has_demo_data(self, value):
        return patch.object(type(self.Demo), '_db_has_demo_data', return_value=value)

    def test_refused_when_database_has_no_demo_data_and_no_opt_in(self):
        with self._has_demo_data(False), self.assertRaises(UserError):
            self.Demo._check_allowed()

    def test_allowed_when_database_was_created_with_demo_data(self):
        with self._has_demo_data(True):
            self.Demo._check_allowed()

    def test_allowed_with_explicit_opt_in(self):
        self.Params.set_param(ALLOW_PARAM, '1')
        with self._has_demo_data(False):
            self.Demo._check_allowed()

    def test_other_opt_in_values_do_not_count(self):
        self.Params.set_param(ALLOW_PARAM, '0')
        with self._has_demo_data(False), self.assertRaises(UserError):
            self.Demo._check_allowed()

    def test_password_can_be_overridden(self):
        self.assertEqual(self.Demo._password(), PASSWORD)
        self.Params.set_param(PASSWORD_PARAM, 'Lain#98765')
        self.assertEqual(self.Demo._password(), 'Lain#98765')