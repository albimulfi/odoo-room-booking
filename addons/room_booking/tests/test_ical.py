from datetime import datetime

from odoo.tests import tagged
from odoo.tests.common import BaseCase

from ..tools import ical

EVENT = {
    'uid': 'BKG-2026-0001@ruangin',
    'stamp': datetime(2026, 11, 30, 3, 0, 0),
    'start': datetime(2026, 12, 1, 8, 0, 0),
    'end': datetime(2026, 12, 1, 10, 0, 0),
    'summary': 'Kuliah Pengganti',
    'location': 'Ruang Kelas A1',
    'description': 'Baris satu\nBaris dua',
    'status': 'CONFIRMED',
}


@tagged('post_install', '-at_install')
class TestIcal(BaseCase):

    def test_escape_text(self):
        self.assertEqual(ical.escape_text('a,b;c\\d\nx'), r'a\,b\;c\\d\nx')
        self.assertEqual(ical.escape_text(None), '')

    def test_format_utc(self):
        self.assertEqual(ical.format_utc(datetime(2026, 12, 1, 8, 0, 5)), '20261201T080005Z')

    def test_fold_keeps_lines_short_and_is_reversible(self):
        for text in ('x' * 200, 'é' * 100, 'Praktikum, kelas A; ' * 10):
            folded = ical.fold_line(text)
            for physical in folded.split('\r\n'):
                self.assertLessEqual(len(physical.encode('utf-8')), 75)
            self.assertEqual(folded.replace('\r\n ', ''), text)

    def test_short_line_is_not_folded(self):
        self.assertEqual(ical.fold_line('SUMMARY:Rapat'), 'SUMMARY:Rapat')

    def test_calendar_structure(self):
        content = ical.build_calendar([EVENT])
        lines = content.split('\r\n')
        self.assertEqual(lines[0], 'BEGIN:VCALENDAR')
        self.assertEqual(lines[-2], 'END:VCALENDAR')
        self.assertEqual(lines[-1], '')
        for expected in ('VERSION:2.0', 'DTSTART:20261201T080000Z', 'DTEND:20261201T100000Z',
                         'SUMMARY:Kuliah Pengganti', 'LOCATION:Ruang Kelas A1',
                         r'DESCRIPTION:Baris satu\nBaris dua', 'STATUS:CONFIRMED'):
            self.assertIn(expected, lines)
        # Semua pemisah baris harus CRLF.
        self.assertNotIn('\n', content.replace('\r\n', ''))

    def test_alarm_only_when_requested(self):
        self.assertNotIn('BEGIN:VALARM', ical.build_calendar([EVENT]))
        content = ical.build_calendar([dict(EVENT, alarm_minutes=30)])
        self.assertIn('TRIGGER:-PT30M', content.split('\r\n'))