from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestSingleCampus(TransactionCase):
    """Sistem dirancang untuk satu kampus. Field company_id sengaja tidak ada: tanpa record rule dan
    check_company ia hanya memberi kesan data antar-kampus terpisah. Bila kelak butuh multi-kampus,
    tambahkan kembali bersama aturan aksesnya."""

    def test_models_have_no_company_field(self):
        for model in ('room.room', 'room.booking'):
            with self.subTest(model=model):
                self.assertNotIn('company_id', self.env[model]._fields)

    def test_no_multi_company_rule_is_expected_on_our_models(self):
        rules = self.env['ir.rule'].sudo().search([
            ('model_id.model', 'in', ('room.room', 'room.booking')),
            ('domain_force', 'ilike', 'company')])
        self.assertFalse(rules)