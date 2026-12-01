import glob
import os

from odoo.modules.module import get_manifest, get_module_path
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

MODULES = (
    'room_booking', 'room_booking_web', 'room_booking_report',
    'room_booking_dashboard', 'room_booking_demo', 'room_booking_theme',
)


@tagged('post_install', '-at_install')
class TestManifestFiles(TransactionCase):
    """Setiap berkas yang disebut manifest harus ada. Kalau tidak, modul gagal dipasang di database
    baru, padahal database yang sudah terpasang tidak menunjukkan masalah apa pun."""

    def _missing(self, module):
        base = get_module_path(module)
        self.assertTrue(base, 'Modul %s tidak ditemukan di addons_path' % module)
        manifest = get_manifest(module)
        missing = []
        for key in ('data', 'demo'):
            for rel in manifest.get(key) or []:
                if not os.path.isfile(os.path.join(base, rel)):
                    missing.append('%s: %s' % (key, rel))
        for paths in (manifest.get('assets') or {}).values():
            for item in paths:
                if isinstance(item, tuple):
                    if item[0] in ('include', 'remove'):
                        continue
                    path = item[-1]
                else:
                    path = item
                if not path.startswith(module + '/'):   # berkas milik modul lain: bukan urusan kita
                    continue
                if not glob.glob(os.path.join(os.path.dirname(base), path)):
                    missing.append('assets: %s' % path)
        return missing

    def test_every_manifest_file_exists(self):
        for module in MODULES:
            with self.subTest(module=module):
                self.assertEqual(self._missing(module), [], module)