from odoo import fields, models

class RoomFacilityTag(models.Model):
    _name = 'room.facility.tag'
    _description = 'Tag Fasilitas Ruangan'
    _order = 'name'

    name = fields.Char(string='Nama', required=True, translate=True)
    color = fields.Integer(string='Warna')

    _sql_constraints = [
        ('name_unique', 'unique(name)', 'Nama tag fasilitas harus unik.'),
    ]