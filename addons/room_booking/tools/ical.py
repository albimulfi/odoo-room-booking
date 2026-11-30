"""Pembuat berkas kalender iCalendar (RFC 5545). Murni Python, tanpa ketergantungan pada Odoo,
sehingga mudah diuji dan bisa dipakai ulang."""

CRLF = '\r\n'
DEFAULT_PRODID = '-//RuangIn//Reservasi Ruangan//ID'


def escape_text(value):
    """Escape teks sesuai RFC 5545: \\ ; , dan baris baru."""
    text = '' if value is None else str(value)
    text = text.replace('\\', r'\\').replace(';', r'\;').replace(',', r'\,')
    return text.replace('\r\n', r'\n').replace('\n', r'\n').replace('\r', r'\n')


def format_utc(value):
    """datetime UTC (tanpa zona) -> '20261201T080000Z'."""
    return value.strftime('%Y%m%dT%H%M%SZ')


def fold_line(line, limit=75):
    """Lipat baris yang lebih dari `limit` byte (UTF-8). Baris lanjutan diawali satu spasi.
    Karakter tidak pernah terpotong di tengah."""
    chunks = []
    current = ''
    size = 0
    for char in line:
        width = len(char.encode('utf-8'))
        if size + width > limit:
            chunks.append(current)
            current = ' '
            size = 1
        current += char
        size += width
    chunks.append(current)
    return CRLF.join(chunks)


def _event_lines(event):
    lines = [
        'BEGIN:VEVENT',
        'UID:' + escape_text(event['uid']),
        'DTSTAMP:' + format_utc(event['stamp']),
        'LAST-MODIFIED:' + format_utc(event['stamp']),
        'DTSTART:' + format_utc(event['start']),
        'DTEND:' + format_utc(event['end']),
        'SUMMARY:' + escape_text(event['summary']),
    ]
    if event.get('location'):
        lines.append('LOCATION:' + escape_text(event['location']))
    if event.get('description'):
        lines.append('DESCRIPTION:' + escape_text(event['description']))
    lines.append('STATUS:' + event.get('status', 'CONFIRMED'))
    minutes = event.get('alarm_minutes')
    if minutes:
        lines += [
            'BEGIN:VALARM',
            'TRIGGER:-PT%dM' % minutes,
            'ACTION:DISPLAY',
            'DESCRIPTION:' + escape_text(event['summary']),
            'END:VALARM',
        ]
    lines.append('END:VEVENT')
    return lines


def build_calendar(events, prodid=DEFAULT_PRODID):
    """Susun satu berkas .ics dari daftar acara (dict: uid, stamp, start, end, summary,
    location, description, status, alarm_minutes). Semua waktu berupa datetime UTC."""
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:' + prodid, 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH']
    for event in events:
        lines += _event_lines(event)
    lines.append('END:VCALENDAR')
    return CRLF.join(fold_line(line) for line in lines) + CRLF