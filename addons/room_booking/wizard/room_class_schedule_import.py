import base64
import csv
import io
import re
from datetime import datetime

from odoo import _, fields, models
from odoo.exceptions import UserError, ValidationError

REQUIRED_COLUMNS = ['ruangan', 'hari', 'mulai', 'selesai', 'keterangan', 'tanggal_mulai', 'tanggal_selesai']
MAX_BYTES = 1024 * 1024
MAX_ROWS = 2000
MAX_ERRORS_SHOWN = 30
TIME_RE = re.compile(r'^(\d{1,2})[:.](\d{2})(?::\d{2})?$')
DATE_FORMATS = ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y')
DAYS = {
    'senin': '0', 'selasa': '1', 'rabu': '2', 'kamis': '3', 'jumat': '4',
    'sabtu': '5', 'minggu': '6', 'ahad': '6',
}


def parse_weekday(text):
    key = (text or '').strip().lower().replace("'", '').replace('’', '')
    if key not in DAYS:
        raise ValueError(_("hari '%s' tidak dikenali, tulis Senin sampai Minggu") % text)
    return DAYS[key]


def parse_time(text):
    match = TIME_RE.match((text or '').strip())
    if not match or int(match.group(2)) > 59:
        raise ValueError(_("jam '%s' tidak dikenali, tulis seperti 07:30") % text)
    value = int(match.group(1)) + int(match.group(2)) / 60.0
    if value > 24.0:
        raise ValueError(_("jam '%s' melebihi 24:00") % text)
    return value


def parse_date(text):
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime((text or '').strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(_("tanggal '%s' tidak dikenali, tulis seperti 2026-09-01") % text)


class RoomClassScheduleImport(models.TransientModel):
    _name = 'room.class.schedule.import'
    _description = 'Impor Jadwal Kuliah dari CSV'

    file = fields.Binary(string='File CSV', required=True)
    filename = fields.Char(string='Nama File')

    def _read_rows(self):
        """Kembalikan [(nomor_baris_di_file, {kolom: nilai})]; baris header adalah baris 1."""
        raw = base64.b64decode(self.file)
        if len(raw) > MAX_BYTES:
            raise UserError(_("File terlalu besar (maksimal 1 MB)."))
        if raw[:2] == b'PK':   # xlsx adalah berkas zip
            raise UserError(_(
                "File ini berformat Excel (.xlsx). Simpan ulang sebagai CSV (di Excel: Save As > CSV UTF-8), "
                "lalu unggah lagi."))
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = raw.decode('cp1252')
        lines = text.splitlines()
        if not lines:
            raise UserError(_("File kosong."))
        delimiter = ';' if lines[0].count(';') > lines[0].count(',') else ','
        reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
        reader.fieldnames = [(name or '').strip().lower() for name in (reader.fieldnames or [])]
        missing = [column for column in REQUIRED_COLUMNS if column not in reader.fieldnames]
        if missing:
            raise UserError(_("Kolom wajib tidak ditemukan: %s. Unduh contoh file untuk melihat formatnya.")
                            % ', '.join(missing))
        rows = []
        for line, row in enumerate(reader, start=2):
            if any((value or '').strip() for value in row.values() if isinstance(value, str)):
                rows.append((line, row))
        return rows

    def _room_index(self):
        by_code, by_name = {}, {}
        for room in self.env['room.room'].search([]):
            by_code[room.code.strip().lower()] = room
            by_name.setdefault(room.name.strip().lower(), []).append(room)
        return by_code, by_name

    @staticmethod
    def _find_room(by_code, by_name, text):
        key = (text or '').strip().lower()
        if key in by_code:
            return by_code[key]
        matches = by_name.get(key, [])
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise ValueError(_("nama ruangan '%s' dipakai lebih dari satu ruangan, tulis kodenya") % text)
        raise ValueError(_("ruangan '%s' tidak ditemukan (isi dengan kode atau nama persis)") % text)

    def action_import(self):
        self.ensure_one()
        rows = self._read_rows()
        if not rows:
            raise UserError(_("File tidak berisi baris data."))
        if len(rows) > MAX_ROWS:
            raise UserError(_("Terlalu banyak baris (maksimal %s).") % MAX_ROWS)
        by_code, by_name = self._room_index()
        Schedule = self.env['room.class.schedule']
        created = Schedule
        errors = []
        # Seluruh impor ada dalam satu savepoint: bila ada kesalahan, semua baris dibatalkan, juga
        # ketika pemanggil menangkap pengecualiannya.
        with self.env.cr.savepoint():
            for line, row in rows:
                def cell(name):
                    return (row.get(name) or '').strip()

                try:
                    if not cell('keterangan'):
                        raise ValueError(_("keterangan wajib diisi"))
                    values = {
                        'room_id': self._find_room(by_code, by_name, cell('ruangan')).id,
                        'weekday': parse_weekday(cell('hari')),
                        'start_time': parse_time(cell('mulai')),
                        'end_time': parse_time(cell('selesai')),
                        'name': cell('keterangan'),
                        'date_from': parse_date(cell('tanggal_mulai')),
                        'date_to': parse_date(cell('tanggal_selesai')),
                        'semester': cell('semester') or False,
                    }
                    with self.env.cr.savepoint():
                        created |= Schedule.create(values)
                except (ValueError, ValidationError) as exc:
                    errors.append(_("Baris %(line)s: %(message)s") % {'line': line, 'message': exc.args[0]})
            if errors:
                shown = errors[:MAX_ERRORS_SHOWN]
                if len(errors) > len(shown):
                    shown.append(_("... dan %s kesalahan lain.") % (len(errors) - len(shown)))
                raise UserError(_("Impor dibatalkan, tidak ada jadwal yang tersimpan.") + "\n" + "\n".join(shown))
        action = self.env['ir.actions.act_window']._for_xml_id('room_booking.room_class_schedule_action')
        action['name'] = _("%s jadwal kuliah diimpor") % len(created)
        action['domain'] = [('id', 'in', created.ids)]
        return action