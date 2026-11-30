from odoo.tests import tagged
from odoo.tests.common import TransactionCase

# xmlid menu -> grup yang boleh melihatnya
APP_MENUS = {
    'menu_room_booking_search_available': 'group_room_booking_user',
    'menu_room_booking_booking': 'group_room_booking_user',
    'menu_room_booking_availability': 'group_room_booking_user',
    'menu_room_booking_pending': 'group_room_booking_approver',
    'menu_room_booking_rooms': 'group_room_booking_user',
    'menu_room_booking_reports': 'group_room_booking_approver',
    'menu_room_booking_config': 'group_room_booking_manager',
}


@tagged('post_install', '-at_install')
class TestRoomBookingMenus(TransactionCase):

    def test_each_menu_is_an_app_with_icon(self):
        for xmlid in APP_MENUS:
            menu = self.env.ref('room_booking.%s' % xmlid)
            self.assertFalse(menu.parent_id, xmlid)
            self.assertTrue(menu.web_icon_data, xmlid)

    def test_each_menu_has_its_group(self):
        for xmlid, group in APP_MENUS.items():
            menu = self.env.ref('room_booking.%s' % xmlid)
            self.assertIn(self.env.ref('room_booking.%s' % group), menu.groups_id, xmlid)