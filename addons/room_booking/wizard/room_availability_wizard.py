from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..models.room_room import ROOM_TYPES


class RoomAvailabilityWizard(models.TransientModel):
    _name = 'room.availability.wizard'
    _description = 'Cari Ruangan Kosong'

    start_datetime = fields.Datetime(string='Mulai')
    end_datetime = fields.Datetime(string='Selesai')
    attendees = fields.Integer(string='Jumlah Peserta', default=1)
    room_type = fields.Selection(ROOM_TYPES, string='Tipe')
    facility_tag_ids = fields.Many2many('room.facility.tag', string='Fasilitas yang Dibutuhkan')
    available_room_ids = fields.Many2many(
        'room.room', string='Ruangan Tersedia', compute='_compute_available_room_ids')
    selected_room_id = fields.Many2one('room.room', string='Pilih Ruangan')

    @api.depends('start_datetime', 'end_datetime', 'attendees', 'room_type', 'facility_tag_ids')
    def _compute_available_room_ids(self):
        Room = self.env['room.room']
        for wiz in self:
            if not (wiz.start_datetime and wiz.end_datetime) or wiz.end_datetime <= wiz.start_datetime:
                wiz.available_room_ids = Room
                continue
            # 1) Saring berdasarkan kebutuhan: kapasitas, tipe, fasilitas
            domain = [('capacity', '>=', wiz.attendees)]
            if wiz.room_type:
                domain.append(('room_type', '=', wiz.room_type))
            for tag_id in wiz.facility_tag_ids._origin.ids:  # id asli; pada record sementara id-nya NewId
                domain.append(('facility_tag_ids', 'in', [tag_id]))
            rooms = Room.search(domain)
            # 2) Buang ruangan yang bentrok dengan booking Disetujui (termasuk jeda persiapan) atau yang
            #    sedang dipakai kuliah (sudo: booking milik user lain tetap terhitung)
            busy = self.env['room.booking']._find_locking_conflicts(
                rooms.ids, wiz.start_datetime, wiz.end_datetime).room_id
            in_class = self.env['room.class.schedule']._find_conflicts(
                rooms.ids, wiz.start_datetime, wiz.end_datetime).room_id
            rooms -= busy | in_class
            # 3) Buang ruangan yang tutup pada jam tersebut
            wiz.available_room_ids = rooms.filtered(
                lambda r: r._is_open_between(wiz.start_datetime, wiz.end_datetime))

    @api.onchange('start_datetime', 'end_datetime', 'attendees', 'room_type', 'facility_tag_ids')
    def _onchange_reset_selected_room(self):
        if self.selected_room_id not in self.available_room_ids:
            self.selected_room_id = False

    def action_create_booking(self):
        self.ensure_one()
        if not self.selected_room_id:
            raise UserError(_("Pilih salah satu ruangan yang tersedia terlebih dahulu."))
        if self.selected_room_id not in self.available_room_ids:
            raise UserError(_("Ruangan yang dipilih sudah tidak tersedia pada waktu tersebut."))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Booking Baru'),
            'res_model': 'room.booking',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_room_id': self.selected_room_id.id,
                'default_start_datetime': fields.Datetime.to_string(self.start_datetime),
                'default_end_datetime': fields.Datetime.to_string(self.end_datetime),
                'default_attendees': self.attendees,
            },
        }