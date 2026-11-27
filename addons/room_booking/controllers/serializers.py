from ..models.room_booking import PURPOSE_TYPES
from ..models.room_room import ROOM_TYPES
from .api_base import format_datetime, format_hour
from ..models.room_booking_attendee import ATTENDANCE_STATES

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
        'managers': [user.name for user in room.manager_ids if user.active],
    }
    if detail:
        data['description'] = room.description or None
    return data


PURPOSE_LABELS = dict(PURPOSE_TYPES)


def booking_to_dict(booking):
    state_labels = dict(booking._fields['state'].selection)
    org = booking.organization_id
    return {
        'id': booking.id,
        'reference': booking.name,
        'room': {
            'id': booking.room_id.id,
            'code': booking.room_id.code,
            'name': booking.room_id.name,
        },
        'start': format_datetime(booking.start_datetime),
        'end': format_datetime(booking.end_datetime),
        'duration_hours': booking.duration,
        'purpose': booking.purpose,
        'purpose_type': booking.purpose_type,
        'purpose_type_label': PURPOSE_LABELS.get(booking.purpose_type),
        'organization': {'id': org.id, 'name': org.name} if org else None,
        'attendees': booking.attendees,
        'notes': booking.notes or None,
        'state': booking.state,
        'state_label': state_labels.get(booking.state),
        'reject_reason': booking.reject_reason or None,
        'approvers': ([user.name for user in booking.room_id.manager_ids if user.active]
                      if booking.state == 'submitted' else []),
        'processed_by': booking.approver_id.name or None,
        'submitted_at': format_datetime(booking.submitted_datetime),
        'checked_in_at': format_datetime(booking.check_in_datetime),
        'attendees_present': booking.attendee_count,
        'over_registered': booking.over_registered,
        'can_check_in': booking.state == 'approved' and not booking.check_in_datetime,
        'can_record_attendance': booking.state in ATTENDANCE_STATES,
        'can_submit': booking.state == 'draft',
        'can_cancel': booking.state in ('draft', 'submitted', 'approved'),
    }


def attendee_to_dict(attendee):
    return {
        'id': attendee.id,
        'name': attendee.name,
        'identifier': attendee.identifier or None,
        'checked_in_at': format_datetime(attendee.checkin_datetime),
        'source': attendee.source,
    }