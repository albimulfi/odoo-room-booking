from odoo import _, fields, models
from odoo.exceptions import AccessError

CAMPUS_ROLES = [
    ('student', 'Mahasiswa'),
    ('lecturer', 'Dosen'),
    ('staff', 'Staf / Tenaga Kependidikan'),
]
NUMBER_FIELD = 'room_campus_number'


def domain_uses_field(domain, name):
    """True bila `domain` menyaring pada field `name` (termasuk jalur seperti 'name.sub')."""
    for term in domain or []:
        if (isinstance(term, (list, tuple)) and len(term) == 3 and isinstance(term[0], str)
                and term[0].split('.')[0] == name):
            return True
    return False


class ResUsers(models.Model):
    _inherit = 'res.users'

    room_campus_role = fields.Selection(CAMPUS_ROLES, string='Jenis Pengguna Kampus')
    room_campus_number = fields.Char(
        string='NIM / NIP', copy=False, groups='room_booking.group_room_booking_approver')

    _sql_constraints = [
        ('room_campus_number_unique', 'unique(room_campus_number)', 'NIM/NIP sudah dipakai pengguna lain.'),
    ]

    def _where_calc(self, domain, active_test=True):
        """Field NIM / NIP tidak boleh dibaca dan juga tidak boleh dipakai menyaring oleh pengguna biasa,
        karena filter (mis. NIM = '2024202') tetap membocorkan isinya."""
        if (domain_uses_field(domain, NUMBER_FIELD) and not self.env.su
                and not self.env.user.has_group('room_booking.group_room_booking_approver')):
            raise AccessError(_("Anda tidak memiliki akses ke NIM / NIP pengguna lain."))
        return super()._where_calc(domain, active_test=active_test)