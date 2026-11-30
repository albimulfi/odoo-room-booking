from odoo.modules.module import get_manifest
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import file_open


@tagged('post_install', '-at_install')
class TestThemeAssets(TransactionCase):

    def test_asset_files_exist(self):
        for paths in get_manifest('room_booking_theme')['assets'].values():
            for path in paths:
                if isinstance(path, tuple):
                    path = path[1]
                with file_open(path, 'rb') as handle:
                    self.assertTrue(handle.read(), path)