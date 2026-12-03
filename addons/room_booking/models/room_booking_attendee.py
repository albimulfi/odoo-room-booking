from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

ATTENDANCE_STATES = ('approved', 'done')


class RoomBookingAttendee(models.Model):
    """Satu baris = satu peserta yang benar-benar hadir pada sebuah booking."""
    _name = 'room.booking.attendee'
    _description = 'Peserta yang Hadir'
    _order = 'checkin_datetime, id'

    booking_id = fields.Many2one('room.booking', string='Booking', required=True, ondelete='cascade', index=True)
    name = fields.Char(string='Nama', required=True)
    identifier = fields.Char(string='NIM / NIP / ID', copy=False)
    checkin_datetime = fields.Datetime(string='Waktu Hadir', default=fields.Datetime.now, readonly=True)
    source = fields.Selection([
        ('manual', 'Dicatat petugas / pemohon'),
        ('qr', 'Pindai QR'),
        ('card', 'Kartu'),
    ], string='Sumber', default='manual', required=True)
    user_id = fields.Many2one(
        'res.users', string='Akun', readonly=True, copy=False, ondelete='set null', index=True,
        help="Akun yang check-in lewat QR. Kosong untuk peserta yang dicatat manual.")

    _sql_constraints = [
        ('identifier_unique', 'unique(booking_id, identifier)',
         'Peserta dengan NIM / ID ini sudah tercatat hadir pada booking tersebut.'),
        ('user_unique', 'unique(booking_id, user_id)',
         'Akun ini sudah tercatat hadir pada booking tersebut.'),
    ]

    @api.constrains('booking_id')
    def _check_attendance_allowed(self):
        for rec in self:
            booking = rec.booking_id
            if booking.state not in ATTENDANCE_STATES:
                raise ValidationError(
                    _("Kehadiran hanya dapat dicatat pada booking yang berstatus Disetujui atau Selesai (%s).")
                    % booking.name)
            # sudo: hitung semua peserta booking ini, apa pun hak akses pencatatnya
            count = self.sudo().search_count([('booking_id', '=', booking.id)])
            if count > booking.room_id.capacity:
                raise ValidationError(
                    _("Kapasitas %(room)s (%(cap)s orang) sudah penuh, peserta tidak dapat ditambahkan.") % {
                        'room': booking.room_id.name, 'cap': booking.room_id.capacity})