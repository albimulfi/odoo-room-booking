from odoo import fields, models, tools


class RoomBookingSlot(models.Model):
    """Slot yang sedang terisi, TANPA detail pemesan.

    Model ini dibangun dari SQL view di atas tabel room_booking, sehingga record rule
    milik room.booking tidak berlaku. Semua pengguna dapat melihat kapan sebuah ruangan
    terisi, tetapi tidak dapat melihat siapa pemesannya atau untuk keperluan apa."""
    _name = 'room.booking.slot'
    _description = 'Slot Terisi (tanpa detail pemesan)'
    _auto = False
    _order = 'start_datetime'

    name = fields.Char(string='Keterangan', readonly=True)
    room_id = fields.Many2one('room.room', string='Ruangan / Fasilitas', readonly=True)
    start_datetime = fields.Datetime(string='Mulai', readonly=True)
    end_datetime = fields.Datetime(string='Selesai', readonly=True)
    state = fields.Selection([
        ('submitted', 'Menunggu persetujuan'),
        ('approved', 'Terisi'),
    ], string='Status', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                SELECT
                    b.id AS id,
                    b.room_id AS room_id,
                    b.start_datetime AS start_datetime,
                    b.end_datetime AS end_datetime,
                    b.state AS state,
                    r.name || ' - ' || CASE WHEN b.state = 'approved'
                                            THEN 'Terisi'
                                            ELSE 'Menunggu persetujuan' END AS name
                FROM room_booking b
                JOIN room_room r ON r.id = b.room_id
                WHERE b.state IN ('submitted', 'approved')
            )
        """ % self._table)