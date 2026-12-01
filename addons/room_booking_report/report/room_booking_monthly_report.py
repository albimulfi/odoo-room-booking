from odoo import api, fields, models

from odoo.addons.room_booking.tools import campus_time


class ReportRoomBookingMonthly(models.AbstractModel):
    """Penyedia data untuk template PDF 'room_booking_report.report_monthly'.
    Nama model harus 'report.' + nama laporan agar Odoo menemukannya otomatis."""
    _name = 'report.room_booking_report.report_monthly'
    _description = 'Laporan Penggunaan Ruangan (PDF)'

    @api.model
    def _get_report_values(self, docids, data=None):
        wizards = self.env['room.booking.monthly.wizard'].browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'room.booking.monthly.wizard',
            'docs': wizards,
            'data': {wiz.id: wiz._get_report_data() for wiz in wizards},
            'printed_by': self.env.user.name,
            'printed_at': campus_time.to_local(self.env, fields.Datetime.now()).strftime('%d/%m/%Y %H:%M'),
        }