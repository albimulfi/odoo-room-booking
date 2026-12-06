from odoo.modules.module import get_manifest
from odoo.tests.common import TransactionCase

MODULES = (
    'room_booking', 'room_booking_web', 'room_booking_report',
    'room_booking_dashboard', 'room_booking_demo', 'room_booking_theme',
)


class TestManifests(TransactionCase):

    def test_every_module_names_its_author_and_website(self):
        for name in MODULES:
            manifest = get_manifest(name)
            self.assertTrue(manifest.get('author'), name)
            self.assertNotIn('[', manifest['author'], name)
            self.assertTrue(manifest.get('website'), name)

    def test_core_summary_mentions_qr_and_api(self):
        summary = get_manifest('room_booking')['summary']
        self.assertIn('QR', summary)
        self.assertIn('API', summary)