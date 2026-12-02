from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from ..tools import campus_time

WEEKDAYS = [
    ('0', 'Senin'), ('1', 'Selasa'), ('2', 'Rabu'), ('3', 'Kamis'),
    ('4', 'Jumat'), ('5', 'Sabtu'), ('6', 'Minggu'),
]


def hhmm(hours):
    """Jam desimal -> 'HH:MM' (7.5 -> '07:30')."""
    return '%02d:%02d' % divmod(round(hours * 60), 60)


class RoomClassSchedule(models.Model):
    """Jadwal kuliah: blokir mingguan berulang pada satu ruangan selama satu semester.

    Bukan booking: tidak melalui persetujuan, dan menutup ruangan pada hari dan jam tersebut
    untuk booking kegiatan. Hari dan jam mengikuti zona waktu kampus."""
    _name = 'room.class.schedule'
    _description = 'Jadwal Kuliah'
    _order = 'room_id, weekday, start_time'

    name = fields.Char(string='Keterangan', required=True, help="Mata kuliah atau kelas, mis. 'Algoritma - A'.")
    room_id = fields.Many2one('room.room', string='Ruangan', required=True, ondelete='cascade', index=True)
    weekday = fields.Selection(WEEKDAYS, string='Hari', required=True)
    start_time = fields.Float(string='Mulai', required=True)
    end_time = fields.Float(string='Selesai', required=True)
    date_from = fields.Date(string='Berlaku Mulai', required=True)
    date_to = fields.Date(string='Berlaku Sampai', required=True)
    semester = fields.Char(string='Semester', help="Label bebas, mis. 'Ganjil 2026/2027'. Hanya untuk pengelompokan.")
    active = fields.Boolean(default=True)

    @api.constrains('start_time', 'end_time')
    def _check_times(self):
        for rec in self:
            if not (0.0 <= rec.start_time < rec.end_time <= 24.0):
                raise ValidationError(_("Jam selesai harus setelah jam mulai (rentang 00:00 - 24:00)."))

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for rec in self:
            if rec.date_to < rec.date_from:
                raise ValidationError(_("Tanggal 'Berlaku Sampai' tidak boleh sebelum 'Berlaku Mulai'."))

    @api.constrains('room_id', 'weekday', 'start_time', 'end_time', 'date_from', 'date_to', 'active')
    def _check_no_overlap(self):
        """Dua jadwal kuliah aktif tidak boleh bertumpuk pada ruangan, hari, dan rentang tanggal yang sama."""
        for rec in self:
            if not rec.active:
                continue
            clash = self.search([
                ('id', '!=', rec.id),
                ('room_id', '=', rec.room_id.id),
                ('weekday', '=', rec.weekday),
                ('active', '=', True),
                ('date_from', '<=', rec.date_to),
                ('date_to', '>=', rec.date_from),
                ('start_time', '<', rec.end_time),
                ('end_time', '>', rec.start_time),
            ], limit=1)
            if clash:
                raise ValidationError(
                    _("Jadwal bertumpuk dengan '%(other)s' di %(room)s pada hari yang sama (%(s)s - %(e)s).") % {
                        'other': clash.name, 'room': rec.room_id.name,
                        's': hhmm(clash.start_time), 'e': hhmm(clash.end_time)})

    @api.model
    def _find_conflicts(self, room_ids, start_dt, end_dt):
        """Jadwal kuliah aktif yang bersinggungan dengan rentang start_dt-end_dt (UTC) pada ruangan-ruangan
        tersebut. Hari dan jam dibaca di zona waktu kampus. Jeda persiapan tidak berlaku di sini."""
        local_start = campus_time.to_local(self.env, start_dt)
        local_end = campus_time.to_local(self.env, end_dt)
        found = self.browse()
        day = local_start.date()
        for _step in range(8):   # booking selalu satu hari; batas ini menjaga pencarian tetap murah
            if day > local_end.date():
                break
            from_hour = local_start.hour + local_start.minute / 60.0 if day == local_start.date() else 0.0
            to_hour = local_end.hour + local_end.minute / 60.0 if day == local_end.date() else 24.0
            found |= self.sudo().search([
                ('room_id', 'in', room_ids),
                ('weekday', '=', str(day.weekday())),
                ('date_from', '<=', day),
                ('date_to', '>=', day),
                ('start_time', '<', to_hour),
                ('end_time', '>', from_hour),
            ])
            day += timedelta(days=1)
        return found

    @api.model
    def _occurrences(self, room_ids, start_dt, end_dt):
        """Kejadian jadwal kuliah per tanggal yang bersinggungan dengan rentang start_dt-end_dt (UTC).
        Hasil: list of {'schedule', 'start', 'end'} (UTC), terurut menurut waktu mulai."""
        first = campus_time.to_local(self.env, start_dt).date()
        last = campus_time.to_local(self.env, end_dt).date()
        schedules = self.sudo().search([
            ('room_id', 'in', room_ids), ('date_from', '<=', last), ('date_to', '>=', first)])
        result = []
        day = first
        while day <= last:
            midnight = campus_time.local_midnight_utc(self.env, day)
            for schedule in schedules:
                if schedule.weekday == str(day.weekday()) and schedule.date_from <= day <= schedule.date_to:
                    start = midnight + timedelta(hours=schedule.start_time)
                    end = midnight + timedelta(hours=schedule.end_time)
                    if start < end_dt and end > start_dt:
                        result.append({'schedule': schedule, 'start': start, 'end': end})
            day += timedelta(days=1)
        return sorted(result, key=lambda occurrence: occurrence['start'])

    @api.model
    def _hours_between(self, room_ids, start_dt, end_dt):
        """Total jam kuliah pada ruangan-ruangan tersebut dalam rentang start_dt-end_dt (UTC). Bagian
        kejadian yang di luar rentang tidak dihitung."""
        total = 0.0
        for occurrence in self._occurrences(room_ids, start_dt, end_dt):
            begin = max(occurrence['start'], start_dt)
            finish = min(occurrence['end'], end_dt)
            total += (finish - begin).total_seconds() / 3600.0
        return total