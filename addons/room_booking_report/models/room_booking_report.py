import pytz

from odoo import fields, models, tools

from odoo.addons.room_booking.models.room_booking import PURPOSE_TYPES
from odoo.addons.room_booking.models.room_room import ROOM_TYPES

CAMPUS_ROLES = [
    ('student', 'Mahasiswa'),
    ('lecturer', 'Dosen'),
    ('staff', 'Staf / Tenaga Kependidikan'),
]
REPORT_STATES = [
    ('submitted', 'Diajukan'),
    ('approved', 'Disetujui'),
    ('rejected', 'Ditolak'),
    ('done', 'Selesai'),
    ('no_show', 'Tidak Hadir'),
    ('cancelled', 'Dibatalkan'),
]

WEEKDAYS = [
    ('1', 'Senin'),
    ('2', 'Selasa'),
    ('3', 'Rabu'),
    ('4', 'Kamis'),
    ('5', 'Jumat'),
    ('6', 'Sabtu'),
    ('7', 'Minggu'),
]
DEFAULT_REPORT_TZ = 'Asia/Jakarta'

class RoomBookingReport(models.Model):
    """Bahan laporan: satu baris per booking yang sudah diajukan (selain Draft).

    Dibangun dari SQL view, sehingga angka-angkanya dihitung langsung oleh database
    dan bisa dipakai di grafik maupun pivot."""
    _name = 'room.booking.report'
    _description = 'Laporan Booking Ruangan'
    _auto = False
    _order = 'start_datetime desc'

    booking_id = fields.Many2one('room.booking', string='Booking', readonly=True)
    room_id = fields.Many2one('room.room', string='Ruangan / Fasilitas', readonly=True)
    room_type = fields.Selection(ROOM_TYPES, string='Tipe Ruangan', readonly=True)
    user_id = fields.Many2one('res.users', string='Pemohon', readonly=True)
    requester_role = fields.Selection(CAMPUS_ROLES, string='Jenis Pemohon', readonly=True)
    organization_id = fields.Many2one('room.organization', string='Organisasi / Unit', readonly=True)
    purpose_type = fields.Selection(PURPOSE_TYPES, string='Kategori Keperluan', readonly=True)
    state = fields.Selection(REPORT_STATES, string='Status', readonly=True)
    start_datetime = fields.Datetime(string='Waktu Mulai', readonly=True)
    weekday = fields.Selection(WEEKDAYS, string='Hari', readonly=True)
    hour_slot = fields.Char(string='Jam Mulai', readonly=True)

    # Ukuran (angka yang dijumlahkan atau dirata-ratakan)
    nbr = fields.Integer(string='Jumlah Booking', readonly=True)
    hours = fields.Float(string='Jam Terpakai', readonly=True)
    attendees = fields.Integer(string='Jumlah Peserta', readonly=True)
    present_count = fields.Integer(string='Peserta Hadir', readonly=True)
    room_capacity = fields.Integer(string='Kapasitas Ruangan', readonly=True, group_operator='avg')
    attended = fields.Integer(string='Hadir', readonly=True)
    no_show = fields.Integer(string='Tidak Hadir (jumlah)', readonly=True)
    attendance_rate = fields.Float(string='Tingkat Kehadiran', readonly=True, group_operator='avg')
    capacity_usage = fields.Float(string='Keterisian Kapasitas', readonly=True, group_operator='avg')

    def init(self):
        # Hari dan jam dihitung dalam zona waktu kampus. Bisa diubah lewat parameter sistem
        # 'room_booking.report_timezone' (lalu upgrade modul). Nilai yang tidak dikenal diabaikan.
        tz = self.env['ir.config_parameter'].sudo().get_param('room_booking.report_timezone') or DEFAULT_REPORT_TZ
        if tz not in pytz.all_timezones_set:
            tz = DEFAULT_REPORT_TZ
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %(table)s AS (
                SELECT
                    b.id AS id,
                    b.id AS booking_id,
                    b.room_id AS room_id,
                    r.room_type AS room_type,
                    b.user_id AS user_id,
                    b.requester_role AS requester_role,
                    b.organization_id AS organization_id,
                    b.purpose_type AS purpose_type,
                    b.state AS state,
                    b.start_datetime AS start_datetime,
                    EXTRACT(ISODOW FROM (b.start_datetime AT TIME ZONE 'UTC' AT TIME ZONE '%(tz)s'))::int::text AS weekday,
                    to_char(b.start_datetime AT TIME ZONE 'UTC' AT TIME ZONE '%(tz)s', 'HH24') || ':00' AS hour_slot,
                    1 AS nbr,
                    (EXTRACT(EPOCH FROM (b.end_datetime - b.start_datetime)) / 3600.0)::float AS hours,
                    b.attendees AS attendees,
                    COALESCE(a.cnt, 0) AS present_count,
                    r.capacity AS room_capacity,
                    CASE WHEN b.state = 'done' THEN 1 ELSE 0 END AS attended,
                    CASE WHEN b.state = 'no_show' THEN 1 ELSE 0 END AS no_show,
                    CASE WHEN b.state = 'done' THEN 1.0::float
                         WHEN b.state = 'no_show' THEN 0.0::float END AS attendance_rate,
                    CASE WHEN b.state IN ('approved', 'done') AND r.capacity > 0
                         THEN (CASE WHEN b.state = 'done' AND COALESCE(a.cnt, 0) > 0
                                    THEN a.cnt ELSE b.attendees END)::float / r.capacity
                    END AS capacity_usage
                FROM room_booking b
                JOIN room_room r ON r.id = b.room_id
                LEFT JOIN (
                    SELECT booking_id, COUNT(*) AS cnt
                    FROM room_booking_attendee
                    GROUP BY booking_id
                ) a ON a.booking_id = b.id
                WHERE b.state != 'draft'
            )
        """ % {'table': self._table, 'tz': tz})