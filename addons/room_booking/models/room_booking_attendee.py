import logging

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError

_logger = logging.getLogger(__name__)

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
    seq = fields.Integer(
        string='No. Urut', readonly=True, copy=False,
        help="Nomor urut peserta pada booking (1, 2, 3, ...). Nomornya unik dan tidak boleh melebihi kapasitas "
             "ruangan, sehingga database sendiri menjaga kapasitas saat banyak peserta mencatat hadir bersamaan.")

    _sql_constraints = [
        ('identifier_unique', 'unique(booking_id, identifier)',
         'Peserta dengan NIM / ID ini sudah tercatat hadir pada booking tersebut.'),
        ('user_unique', 'unique(booking_id, user_id)',
         'Akun ini sudah tercatat hadir pada booking tersebut.'),
        ('seq_unique', 'unique(booking_id, seq)',
         'Banyak peserta mencatat kehadiran bersamaan. Silakan coba lagi.'),
    ]

    @api.model
    def _first_free_seq(self, taken):
        """Nomor urut terkecil (mulai dari 1) yang belum dipakai."""
        number = 1
        while number in taken:
            number += 1
        return number

    @api.model
    def _guest_names(self, booking_id):
        """Nama (huruf kecil, tanpa spasi tepi) peserta tanpa NIM yang sudah tercatat pada booking ini."""
        guests = self.sudo().search([('booking_id', '=', booking_id), ('identifier', '=', False)])
        return {(guest.name or '').strip().lower() for guest in guests}

    @api.model
    def _duplicate_guest_message(self, name):
        return _(
            "Peserta bernama %s sudah tercatat tanpa NIM / NIP. Isi NIM / NIP-nya, atau bedakan namanya "
            "bila ini orang yang berbeda.") % name

    @api.model
    def _forbid_server_fields(self, vals, creating):
        """`user_id`, `seq`, dan `source` diisi server (check-in QR memakai sudo). Klien tidak boleh mengaturnya
        lewat RPC, kalau tidak peserta manual bisa dibuat tampak seperti hasil pindai QR."""
        if self.env.su:
            return
        if creating:
            blocked = bool(vals.get('user_id') or vals.get('seq') or vals.get('source', 'manual') != 'manual')
        else:
            blocked = bool({'user_id', 'seq', 'source', 'booking_id'} & set(vals))
        if blocked:
            raise AccessError(_("Data sumber, akun, dan nomor urut peserta diatur oleh sistem."))

    def write(self, vals):
        self._forbid_server_fields(vals, creating=False)
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        taken_by_booking = {}
        guests_by_booking = {}
        prepared = []
        for original in vals_list:
            self._forbid_server_fields(original, creating=True)
            vals = dict(original)
            if isinstance(vals.get('name'), str):
                vals['name'] = vals['name'].strip()
            if 'identifier' in vals:
                vals['identifier'] = (vals['identifier'] or '').strip() or False
            booking_id = vals.get('booking_id')
            if booking_id and not vals.get('seq'):
                if booking_id not in taken_by_booking:
                    existing = self.sudo().search([('booking_id', '=', booking_id)])
                    taken_by_booking[booking_id] = set(filter(None, existing.mapped('seq')))
                taken = taken_by_booking[booking_id]
                vals['seq'] = self._first_free_seq(taken)
                taken.add(vals['seq'])
            if booking_id and vals.get('name') and not vals.get('identifier'):
                # Periksa sebelum INSERT supaya pesannya ramah; indeks database menjaga kasus serentak.
                if booking_id not in guests_by_booking:
                    guests_by_booking[booking_id] = self._guest_names(booking_id)
                key = vals['name'].lower()
                if key in guests_by_booking[booking_id]:
                    raise ValidationError(self._duplicate_guest_message(vals['name']))
                guests_by_booking[booking_id].add(key)
            prepared.append(vals)
        return super().create(prepared)

    @api.constrains('booking_id', 'seq')
    def _check_attendance_allowed(self):
        for rec in self:
            booking = rec.booking_id
            if booking.state not in ATTENDANCE_STATES:
                raise ValidationError(
                    _("Kehadiran hanya dapat dicatat pada booking yang berstatus Disetujui atau Selesai (%s).")
                    % booking.name)
            capacity = booking.room_id.capacity
            # sudo: hitung semua peserta booking ini, apa pun hak akses pencatatnya
            count = self.sudo().search_count([('booking_id', '=', booking.id)])
            if count > capacity or (rec.seq and rec.seq > capacity):
                raise ValidationError(
                    _("Kapasitas %(room)s (%(cap)s orang) sudah penuh, peserta tidak dapat ditambahkan.") % {
                        'room': booking.room_id.name, 'cap': capacity})

    @api.constrains('booking_id', 'name', 'identifier')
    def _check_no_duplicate_guest(self):
        """Tanpa NIM, satu-satunya penanda adalah nama: nama yang sama tidak dicatat dua kali."""
        for rec in self:
            if rec.identifier:
                continue
            key = (rec.name or '').strip().lower()
            siblings = self.sudo().search([
                ('booking_id', '=', rec.booking_id.id), ('identifier', '=', False), ('id', '!=', rec.id)])
            if any((sibling.name or '').strip().lower() == key for sibling in siblings):
                raise ValidationError(self._duplicate_guest_message(rec.name))

    def init(self):
        """Beri nomor urut pada peserta lama, dan pasang indeks anti-nama-kembar untuk peserta tanpa NIM."""
        cr = self.env.cr
        cr.execute("""
            UPDATE room_booking_attendee a SET seq = r.number
              FROM (
                SELECT n.id,
                       COALESCE((SELECT MAX(x.seq) FROM room_booking_attendee x WHERE x.booking_id = n.booking_id), 0)
                       + row_number() OVER (PARTITION BY n.booking_id ORDER BY n.checkin_datetime, n.id) AS number
                  FROM room_booking_attendee n
                 WHERE n.seq IS NULL) r
             WHERE a.id = r.id""")
        try:
            with cr.savepoint(flush=False):
                cr.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS room_booking_attendee_name_unique
                        ON room_booking_attendee (booking_id, lower(btrim(name)))
                     WHERE COALESCE(identifier, '') = ''""")
        except Exception:
            _logger.warning(
                "Indeks room_booking_attendee_name_unique belum dipasang: ada peserta kembar tanpa NIM pada "
                "satu booking. Hapus salah satunya lalu jalankan upgrade lagi.")