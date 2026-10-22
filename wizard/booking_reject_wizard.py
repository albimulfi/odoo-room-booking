from odoo import fields, models


class RoomBookingRejectWizard(models.TransientModel):
    _name = 'room.booking.reject.wizard'
    _description = 'Wizard Penolakan Booking'

    booking_id = fields.Many2one('room.booking', string='Booking', required=True, readonly=True)
    reason = fields.Text(string='Alasan Penolakan', required=True)

    def action_confirm(self):
        self.ensure_one()
        self.booking_id._do_reject(self.reason)
        return {'type': 'ir.actions.act_window_close'}