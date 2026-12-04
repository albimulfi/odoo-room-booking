from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from ..tools import campus_time

ROOM_TYPES = [
    ('classroom', 'Ruang Kelas'),
    ('laboratory', 'Laboratorium'),
    ('seminar_room', 'Ruang Sidang / Seminar'),
    ('hall', 'Aula / Auditorium'),
    ('meeting_room', 'Ruang Rapat'),
    ('sports', 'Fasilitas Olahraga'),
    ('equipment', 'Peralatan'),
    ('vehicle', 'Kendaraan'),
    ('other', 'Lainnya'),
]
# Barang dipinjam, bukan ditempati: dihitung sebagai jumlah peminjaman, tidak ikut okupansi (keputusan BA).
ITEM_ROOM_TYPES = ('equipment', 'vehicle')


class RoomRoom(models.Model):
    _name = 'room.room'
    _description = 'Ruangan / Fasilitas'
    _order = 'name'

    name = fields.Char(string='Nama', required=True)
    code = fields.Char(string='Kode', required=True, copy=False)
    room_type = fields.Selection(ROOM_TYPES, string='Tipe', required=True, default='classroom')
    capacity = fields.Integer(string='Kapasitas', default=1, required=True)
    location = fields.Char(string='Lokasi')
    manager_ids = fields.Many2many(
        'res.users', 'room_room_manager_rel', 'room_id', 'user_id', string='Pengelola / Approver',
        domain=lambda self: [('groups_id', 'in', self.env.ref('room_booking.group_room_booking_approver').ids)],
        help="Pengguna yang berwenang memproses booking ruangan ini. "
             "Ruangan tanpa pengelola belum dapat dibooking (tidak bisa diajukan).")
    facility_tag_ids = fields.Many2many('room.facility.tag', string='Fasilitas')
    description = fields.Text(string='Keterangan')
    opening_hour = fields.Float(string='Jam Buka', default=8.0, required=True)
    closing_hour = fields.Float(string='Jam Tutup', default=17.0, required=True)
    image_1920 = fields.Image(string='Foto')
    image_128 = fields.Image(
        string='Foto 128', related='image_1920', max_width=128, max_height=128, store=True)
    active = fields.Boolean(default=True)
    booking_count = fields.Integer(string='Jumlah Booking', compute='_compute_booking_count')
    checkin_geo_required = fields.Boolean(
        string='Wajib di lokasi saat check-in', default=False,
        help="Bila dinyalakan, peserta hanya bisa check-in lewat QR saat perangkatnya berada dalam radius "
             "ruangan. Butuh HTTPS di server produksi. Koordinat peserta tidak disimpan.")
    latitude = fields.Float(string='Lintang', digits=(9, 6))
    longitude = fields.Float(string='Bujur', digits=(9, 6))
    geo_radius = fields.Integer(string='Radius (meter)', default=100)

    _sql_constraints = [
        ('code_unique', 'unique(code)', 'Kode ruangan harus unik.'),
        ('capacity_positive', 'CHECK(capacity > 0)', 'Kapasitas harus lebih dari 0.'),
    ]

    @api.constrains('manager_ids')
    def _check_managers_are_approvers(self):
        group = self.env.ref('room_booking.group_room_booking_approver')
        for rec in self:
            invalid = rec.manager_ids.filtered(lambda u: group not in u.groups_id)
            if invalid:
                raise ValidationError(
                    _("Pengelola harus pengguna dengan role Approver atau Admin Fasilitas: %s") % ', '.join(invalid.mapped('name')))

    @api.constrains('opening_hour', 'closing_hour')
    def _check_operating_hours(self):
        for rec in self:
            if not (0.0 <= rec.opening_hour < rec.closing_hour <= 24.0):
                raise ValidationError(_("Jam buka harus lebih awal dari jam tutup (rentang 00:00 - 24:00)."))

    @api.constrains('checkin_geo_required', 'latitude', 'longitude', 'geo_radius')
    def _check_geo_settings(self):
        for rec in self:
            if not rec.checkin_geo_required:
                continue
            valid_point = (-90.0 <= rec.latitude <= 90.0 and -180.0 <= rec.longitude <= 180.0
                           and (rec.latitude or rec.longitude))
            if not valid_point:
                raise ValidationError(_(
                    "Isi lintang dan bujur ruangan %s dengan koordinat yang benar "
                    "(lintang -90 sampai 90, bujur -180 sampai 180).") % rec.name)
            if not 10 <= rec.geo_radius <= 2000:
                raise ValidationError(_("Radius check-in harus antara 10 dan 2000 meter."))

    @api.model
    def _space_domain(self):
        """Ruangan (kelas, lab, ruang sidang, aula, rapat, olahraga, lainnya): okupansinya dihitung per jam buka."""
        return [('room_type', 'not in', ITEM_ROOM_TYPES)]

    @api.model
    def _item_domain(self):
        """Barang (peralatan, kendaraan): dihitung sebagai jumlah peminjaman."""
        return [('room_type', 'in', ITEM_ROOM_TYPES)]

    def _is_open_between(self, start_dt, end_dt):
        """True jika rentang waktu (UTC) berada pada hari yang sama dan di dalam
        jam operasional ruangan, dihitung dalam zona waktu kampus."""
        self.ensure_one()
        start = campus_time.to_local(self.env, start_dt)
        end = campus_time.to_local(self.env, end_dt)
        if start.date() != end.date():
            return False
        start_h = start.hour + start.minute / 60.0
        end_h = end.hour + end.minute / 60.0
        return self.opening_hour <= start_h and end_h <= self.closing_hour

    def _compute_booking_count(self):
        data = self.env['room.booking']._read_group(
            [('room_id', 'in', self.ids)], groupby=['room_id'], aggregates=['__count'])
        counts = {room.id: count for room, count in data}
        for rec in self:
            rec.booking_count = counts.get(rec.id, 0)

    def action_view_bookings(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Booking: %s') % self.name,
            'res_model': 'room.booking',
            'view_mode': 'calendar,tree,form',
            'domain': [('room_id', '=', self.id)],
            'context': {'default_room_id': self.id},
        }