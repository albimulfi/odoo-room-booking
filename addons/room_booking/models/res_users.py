from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError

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

    def action_make_room_portal(self):
        """Jadikan akun mahasiswa pengguna portal (keputusan BA #1, tahap 2): hanya memakai web RuangIn,
        tanpa akses backend. Semua atau tidak sama sekali: bila ada akun yang tidak boleh diubah,
        tidak ada akun yang diubah."""
        if not (self.env.su or self.env.user.has_group('base.group_erp_manager')):
            raise AccessError(_("Hanya administrator pengguna (hak akses Administration) yang dapat mengubah "
                                "jenis akun."))
        candidates = self.filtered(lambda user: not user.share)   # yang sudah portal dilewati
        problems = []
        for user in candidates:
            if user.id == self.env.uid:
                problems.append(_("%s (akun Anda sendiri)") % user.name)
            elif user.room_campus_role != 'student':
                problems.append(_("%s (bukan mahasiswa)") % user.name)
            elif user.has_group('base.group_erp_manager') or user.has_group('room_booking.group_room_booking_approver'):
                problems.append(_("%s (Approver atau administrator)") % user.name)
        if problems:
            raise UserError(_(
                "Tidak ada akun yang diubah. Akun berikut tidak dapat dijadikan mahasiswa portal: %s.")
                % ', '.join(problems))
        if candidates:
            portal_group = self.env.ref('room_booking.group_room_booking_portal')
            # Semua grup lama dilepas; grup bawaan portal ikut ditambahkan lewat grup di atas.
            candidates.write({'groups_id': [(6, 0, [portal_group.id])]})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Mahasiswa portal"),
                'message': _("%(n)s akun dijadikan mahasiswa portal, %(s)s akun sudah portal.") % {
                    'n': len(candidates), 's': len(self) - len(candidates)},
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }