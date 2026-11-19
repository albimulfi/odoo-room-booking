from ..models.room_room import ROOM_TYPES
from .api_base import format_hour

TYPE_LABELS = dict(ROOM_TYPES)


def room_to_dict(room, detail=False):
    data = {
        'id': room.id,
        'code': room.code,
        'name': room.name,
        'room_type': room.room_type,
        'room_type_label': TYPE_LABELS.get(room.room_type),
        'capacity': room.capacity,
        'location': room.location or None,
        'facilities': [{'id': tag.id, 'name': tag.name} for tag in room.facility_tag_ids],
        'opening_time': format_hour(room.opening_hour),
        'closing_time': format_hour(room.closing_hour),
        'image_url': '/web/image/room.room/%d/image_128' % room.id,
    }
    if detail:
        data['description'] = room.description or None
    return data