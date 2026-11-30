from odoo.modules.module import get_manifest
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import file_open


@tagged('post_install', '-at_install')
class TestRoomBookingDashboardMenu(TransactionCase):

    def test_menu_points_to_client_action(self):
        menu = self.env.ref('room_booking_dashboard.menu_room_booking_board')
        self.assertEqual(menu.action.tag, 'room_booking_dashboard.main')

    def test_menu_is_limited_to_approvers(self):
        menu = self.env.ref('room_booking_dashboard.menu_room_booking_board')
        approver = self.env.ref('room_booking.group_room_booking_approver')
        self.assertIn(approver, menu.groups_id)

    def test_asset_files_exist(self):
        paths = get_manifest('room_booking_dashboard')['assets']['web.assets_backend']
        self.assertEqual(len(paths), 3)
        for path in paths:
            with file_open(path, 'rb') as handle:
                self.assertTrue(handle.read(), path)

    def test_menu_is_an_app_with_icon(self):
        menu = self.env.ref('room_booking_dashboard.menu_room_booking_board')
        self.assertFalse(menu.parent_id)
        self.assertTrue(menu.web_icon_data)