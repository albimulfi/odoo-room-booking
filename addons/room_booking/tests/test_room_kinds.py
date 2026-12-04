from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from ..models.room_room import ITEM_ROOM_TYPES, ROOM_TYPES


@tagged('post_install', '-at_install')
class TestRoomKinds(TransactionCase):

    def test_equipment_and_vehicles_are_items_everything_else_is_a_space(self):
        Room = self.env['room.room']
        created = Room
        for room_type, _label in ROOM_TYPES:
            created |= Room.create({
                'name': 'Jenis %s' % room_type, 'code': 'KND-%s' % room_type, 'room_type': room_type,
                'capacity': 5, 'opening_hour': 8.0, 'closing_hour': 17.0})
        spaces = created & Room.search(Room._space_domain())
        items = created & Room.search(Room._item_domain())
        self.assertEqual(set(items.mapped('room_type')), set(ITEM_ROOM_TYPES))
        self.assertEqual(set(spaces.mapped('room_type')), {t for t, _l in ROOM_TYPES} - set(ITEM_ROOM_TYPES))
        self.assertFalse(spaces & items)
        self.assertEqual(spaces | items, created)