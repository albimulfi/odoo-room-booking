from odoo import fields, models


class RoomOrganization(models.Model):
    _name = 'room.organization'
    _description = 'Organisasi / Unit Penyelenggara'
    _order = 'name'

    name = fields.Char(string='Nama', required=True)
    org_type = fields.Selection([
        ('student_org', 'Organisasi Mahasiswa'),
        ('study_program', 'Program Studi / Jurusan'),
        ('faculty', 'Fakultas / Unit Kerja'),
        ('other', 'Lainnya'),
    ], string='Jenis', required=True, default='student_org')
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('name_unique', 'unique(name)', 'Nama organisasi/unit harus unik.'),
    ]