from odoo import fields, models

CAMPUS_ROLES = [
    ('student', 'Mahasiswa'),
    ('lecturer', 'Dosen'),
    ('staff', 'Staf / Tenaga Kependidikan'),
]


class ResUsers(models.Model):
    _inherit = 'res.users'

    room_campus_role = fields.Selection(CAMPUS_ROLES, string='Jenis Pengguna Kampus')
    room_campus_number = fields.Char(
        string='NIM / NIP', copy=False, groups='room_booking.group_room_booking_approver')

    _sql_constraints = [
        ('room_campus_number_unique', 'unique(room_campus_number)', 'NIM/NIP sudah dipakai pengguna lain.'),
    ]