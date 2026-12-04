from datetime import timedelta

from odoo import _, api, fields, models

from ..tools import campus_time
from .room_room import ITEM_ROOM_TYPES

COUNTED_STATES = ('submitted', 'approved', 'done', 'no_show')


class RoomBookingDashboard(models.TransientModel):
    """Ringkasan kondisi hari ini untuk petugas. Dibuat sementara setiap kali dibuka,
    dan angkanya dihitung ulang saat dibaca."""
    _name = 'room.booking.dashboard'
    _description = 'Kondisi Booking Hari Ini'

    today_count = fields.Integer(string='Booking Hari Ini', compute='_compute_stats')
    ongoing_count = fields.Integer(string='Sedang Berlangsung', compute='_compute_stats')
    pending_count = fields.Integer(string='Perlu Diproses', compute='_compute_stats')
    no_show_month = fields.Integer(string='Tidak Hadir Bulan Ini', compute='_compute_stats')
    attendance_rate_month = fields.Float(string='Tingkat Kehadiran Bulan Ini', compute='_compute_stats')
    occupancy_today = fields.Float(
        string='Okupansi Hari Ini', compute='_compute_stats',
        help="Jam ruangan terpakai dibagi jam buka semua ruangan. Peralatan dan kendaraan tidak ikut dihitung.")
    item_loans_today = fields.Integer(string='Peminjaman Barang Hari Ini', compute='_compute_stats')
    class_hours_today = fields.Float(string='Jam Kuliah Hari Ini', compute='_compute_stats')
    class_occupancy_today = fields.Float(string='Okupansi Kuliah Hari Ini', compute='_compute_stats')

    @api.depends()
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = _('Kondisi Hari Ini')

    # ------------------------------------------------------------------
    # Batas waktu dan domain
    # ------------------------------------------------------------------
    def _bounds(self):
        """Sekarang, awal hari ini, awal besok, dan awal bulan ini (semua UTC),
        dihitung menurut zona waktu kampus."""
        now = fields.Datetime.now()
        today = campus_time.to_local(self.env, now).date()

        def to_utc(day):
            return campus_time.local_midnight_utc(self.env, day)

        return now, to_utc(today), to_utc(today + timedelta(days=1)), to_utc(today.replace(day=1))

    def _domain_today(self):
        _now, day_start, day_end, _month = self._bounds()
        return [('state', 'in', COUNTED_STATES),
                ('start_datetime', '>=', day_start), ('start_datetime', '<', day_end)]

    def _domain_ongoing(self):
        now = self._bounds()[0]
        return [('state', '=', 'approved'), ('start_datetime', '<=', now), ('end_datetime', '>', now)]

    def _domain_pending(self):
        return [('state', '=', 'submitted'),
                '|', ('room_id.manager_ids', 'in', [self.env.uid]), ('room_id.manager_ids', '=', False)]

    def _domain_state_this_month(self, state):
        _now, _day_start, day_end, month_start = self._bounds()
        return [('state', '=', state),
                ('start_datetime', '>=', month_start), ('start_datetime', '<', day_end)]

    # ------------------------------------------------------------------
    # Angka
    # ------------------------------------------------------------------
    @api.depends_context('uid')
    def _compute_stats(self):
        Booking = self.env['room.booking']
        Room = self.env['room.room']
        rooms = Room.search(Room._space_domain())  # okupansi hanya untuk ruangan, bukan peralatan / kendaraan
        open_hours = sum(r.closing_hour - r.opening_hour for r in rooms)
        _now, day_start, day_end, _month = self._bounds()
        # Jam kuliah rutin dihitung terpisah dari booking kegiatan.
        class_hours = self.env['room.class.schedule']._hours_between(rooms.ids, day_start, day_end)
        for rec in self:
            done = Booking.search_count(rec._domain_state_this_month('done'))
            no_show = Booking.search_count(rec._domain_state_this_month('no_show'))
            used_today = Booking.search(rec._domain_today()).filtered(lambda b: b.state in ('approved', 'done'))
            used_hours = sum(used_today.filtered(lambda b: b.room_id in rooms).mapped('duration'))
            rec.item_loans_today = len(used_today.filtered(lambda b: b.room_id.room_type in ITEM_ROOM_TYPES))
            rec.today_count = Booking.search_count(rec._domain_today())
            rec.ongoing_count = Booking.search_count(rec._domain_ongoing())
            rec.pending_count = Booking.search_count(rec._domain_pending())
            rec.no_show_month = no_show
            rec.attendance_rate_month = done / (done + no_show) if (done + no_show) else 0.0
            rec.occupancy_today = used_hours / open_hours if open_hours else 0.0
            rec.class_hours_today = class_hours
            rec.class_occupancy_today = class_hours / open_hours if open_hours else 0.0

    # ------------------------------------------------------------------
    # Aksi: tombol angka membuka daftar booking yang sesuai
    # ------------------------------------------------------------------
    def _open_bookings(self, name, domain):
        return {
            'type': 'ir.actions.act_window',
            'name': name,
            'res_model': 'room.booking',
            'view_mode': 'tree,form,calendar',
            'domain': domain,
        }

    def action_view_today(self):
        self.ensure_one()
        return self._open_bookings(_('Booking Hari Ini'), self._domain_today())

    def action_view_ongoing(self):
        self.ensure_one()
        return self._open_bookings(_('Sedang Berlangsung'), self._domain_ongoing())

    def action_view_pending(self):
        self.ensure_one()
        return self._open_bookings(_('Perlu Diproses'), self._domain_pending())

    def action_view_no_show(self):
        self.ensure_one()
        return self._open_bookings(_('Tidak Hadir Bulan Ini'), self._domain_state_this_month('no_show'))

    @api.model
    def action_open_dashboard(self):
        # Angkanya dihitung ulang setiap dibaca, jadi record sementara milik pengguna ini boleh dipakai ulang.
        dashboard = self.search([('create_uid', '=', self.env.uid)], order='id desc', limit=1) or self.create({})
        return {
            'type': 'ir.actions.act_window',
            'name': _('Kondisi Hari Ini'),
            'res_model': self._name,
            'res_id': dashboard.id,
            'view_mode': 'form',
            'target': 'current',
        }