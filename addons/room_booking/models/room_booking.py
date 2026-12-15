import logging
import secrets
import calendar
import hashlib
import hmac as hmac_lib
import re
from datetime import date, timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import plaintext2html
from ..tools import campus_time
from ..tools import geo
from .res_users import CAMPUS_ROLES
from .room_class_schedule import WEEKDAYS, hhmm
_logger = logging.getLogger(__name__)

# Status yang diperiksa bentroknya saat disimpan (pengajuan dan persetujuan).
ACTIVE_STATES = ('submitted', 'approved')
# Hanya status ini yang benar-benar mengunci slot. Pengajuan yang menunggu tidak menahan ruangan.
LOCKING_STATES = ('approved',)
# Status yang menghabiskan jatah pengajuan bulanan pemohon (Draft, Ditolak, Dibatalkan tidak dihitung).
MONTHLY_LIMIT_STATES = ('submitted', 'approved', 'done', 'no_show')
# Bawaan bila parameter room_booking.checkin_early_minutes belum diisi.
DEFAULT_CHECKIN_EARLY_MINUTES = 15
DT_FORMAT = '%d/%m/%Y %H:%M'
CHECKIN_CODE_RE = re.compile(r'^(\d{1,10})-([0-9a-f]{20})$')
# Field yang hanya boleh diubah oleh method alur kerja (ajukan, setujui, tolak, check-in, dst.).
WORKFLOW_FIELDS = {
    'state', 'approver_id', 'reject_reason', 'check_in_datetime',
    'submitted_datetime', 'reminder_sent', 'checkin_token', 'requester_role',
}
# Field inti yang terkunci setelah booking keluar dari Draft.
LOCKED_AFTER_DRAFT = {'room_id', 'user_id', 'start_datetime', 'end_datetime', 'attendees'}
PURPOSE_TYPES = [
    ('lecture', 'Perkuliahan / Kuliah Pengganti'),
    ('exam', 'Ujian / Sidang'),
    ('seminar', 'Seminar / Workshop'),
    ('meeting', 'Rapat'),
    ('student_activity', 'Kegiatan Organisasi Mahasiswa'),
    ('other', 'Lainnya'),
]


class RoomBooking(models.Model):
    _name = 'room.booking'
    _description = 'Booking Ruangan / Fasilitas'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'start_datetime desc, id desc'

    name = fields.Char(string='Nomor', default='New', readonly=True, copy=False)
    room_id = fields.Many2one(
        'room.room', string='Ruangan / Fasilitas', required=True,
        ondelete='restrict', index=True, tracking=True)
    user_id = fields.Many2one(
        'res.users', string='Pemohon', required=True, default=lambda self: self.env.user,
        index=True, tracking=True)
    start_datetime = fields.Datetime(string='Mulai', required=True, tracking=True, index=True)
    end_datetime = fields.Datetime(string='Selesai', required=True, tracking=True, index=True)
    duration = fields.Float(string='Durasi (jam)', compute='_compute_duration')
    purpose = fields.Char(string='Nama Kegiatan', required=True)
    attendees = fields.Integer(string='Jumlah Peserta', default=1, required=True)
    notes = fields.Text(string='Catatan')
    room_capacity = fields.Integer(string='Kapasitas Ruangan', related='room_id.capacity')
    purpose_type = fields.Selection(
        PURPOSE_TYPES, string='Kategori Keperluan', required=True, default='other', tracking=True)
    organization_id = fields.Many2one(
        'room.organization', string='Organisasi / Unit', tracking=True, ondelete='restrict')
    # Dicatat saat dibuat dan diambil ulang saat diajukan; sesudah itu tidak ikut berubah bila akun
    # pemohon berganti jenis (mis. mahasiswa lulus jadi staf), supaya laporan lama tidak bergeser.
    requester_role = fields.Selection(
        CAMPUS_ROLES, string='Jenis Pemohon', readonly=True, copy=False)
    requester_number = fields.Char(
        related='user_id.room_campus_number', string='NIM / NIP',
        groups='room_booking.group_room_booking_approver')
    can_approve = fields.Boolean(compute='_compute_can_approve')
    can_manage = fields.Boolean(compute='_compute_can_manage')
    attendee_ids = fields.One2many('room.booking.attendee', 'booking_id', string='Peserta Hadir')
    attendee_count = fields.Integer(string='Jumlah Peserta Hadir', compute='_compute_attendee_count')
    over_registered = fields.Boolean(string='Melebihi Jumlah Terdaftar', compute='_compute_attendee_count')
    competing_count = fields.Integer(string='Pengajuan Bersaing', compute='_compute_competing_count')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Diajukan'),
        ('approved', 'Disetujui'),
        ('rejected', 'Ditolak'),
        ('done', 'Selesai'),
        ('no_show', 'Tidak Hadir'),
        ('cancelled', 'Dibatalkan'),
    ], string='Status', default='draft', required=True, copy=False, tracking=True, index=True)
    approver_id = fields.Many2one('res.users', string='Diproses oleh', readonly=True, copy=False)
    reject_reason = fields.Text(string='Alasan Penolakan', readonly=True, copy=False)
    check_in_datetime = fields.Datetime(string='Waktu Check-in', readonly=True, copy=False, tracking=True)
    submitted_datetime = fields.Datetime(string='Waktu Diajukan', readonly=True, copy=False)
    reminder_sent = fields.Boolean(string='Pengingat Terkirim', default=False, copy=False)
    in_my_queue = fields.Boolean(
        string='Dalam antrean saya', compute='_compute_in_my_queue',
        search='_search_in_my_queue',
        help="Pengajuan yang menunggu keputusan dan berada di bawah wewenang pengguna saat ini.")
    checkin_token = fields.Char(string='Token Check-in QR', copy=False, index=True, readonly=True)

    _sql_constraints = [
        ('attendees_positive', 'CHECK(attendees > 0)',
         'Jumlah peserta harus lebih dari 0.'),
        # Jaring pengaman untuk persetujuan serentak: hanya booking Disetujui yang mengunci slot.
        # Ditunda sampai commit supaya cek Python (_check_overlap) tetap lebih dulu dan memberi
        # pesan yang ramah. Jeda persiapan (S.2) hanya diperiksa di Python.
        ('no_active_overlap',
         "EXCLUDE USING gist (room_id WITH =, tsrange(start_datetime, end_datetime) WITH &&) "
         "WHERE (state = 'approved') DEFERRABLE INITIALLY DEFERRED",
         'Ruangan sudah dipesan pada waktu tersebut. Silakan pilih waktu lain.'),
    ]

    def _auto_init(self):
        # Constraint di atas butuh ekstensi btree_gist (operator '=' pada integer di indeks GiST).
        cr = self.env.cr
        try:
            with cr.savepoint(flush=False):
                cr.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
        except Exception:
            _logger.warning(
                "Ekstensi btree_gist tidak bisa dipasang; constraint anti-bentrok di database "
                "tidak aktif. Pasang manual dengan superuser: CREATE EXTENSION btree_gist;")
            # Aturan lama mengunci slot sejak Diajukan. Odoo tidak mengganti constraint yang definisinya
            # berubah, jadi yang lama dibuang di sini dan dibuat ulang oleh super() dengan definisi baru.
            cr.execute("""
                SELECT pg_get_constraintdef(oid) FROM pg_constraint
                WHERE conname = 'room_booking_no_active_overlap' AND conrelid = to_regclass('room_booking')
            """)
            row = cr.fetchone()
            if row and 'submitted' in row[0]:
                cr.execute("ALTER TABLE room_booking DROP CONSTRAINT room_booking_no_active_overlap")
        return super()._auto_init()

    # ------------------------------------------------------------------
    # Helper
    # ------------------------------------------------------------------
    @api.model
    def _get_param_int(self, key, default):
        """Baca parameter sistem 'room_booking.<key>' (Settings > Technical > System Parameters)."""
        value = self.env['ir.config_parameter'].sudo().get_param('room_booking.%s' % key)
        try:
            return int(value) if value else default
        except ValueError:
            return default

    def _fmt_dt(self, dt):
        return campus_time.to_local(self.env, dt).strftime(DT_FORMAT)

    def campus_timezone(self):
        """Nama zona waktu kampus; dipakai template email."""
        return campus_time.tz_name(self.env)

    @api.model
    def _get_buffer_minutes(self):
        """Jeda persiapan antar booking di ruangan yang sama (parameter room_booking.buffer_minutes)."""
        return max(self._get_param_int('buffer_minutes', 0), 0)


    @api.model
    def _get_checkin_early_minutes(self):
        """Berapa menit sebelum acara dimulai check-in dibuka (parameter room_booking.checkin_early_minutes)."""
        return max(self._get_param_int('checkin_early_minutes', DEFAULT_CHECKIN_EARLY_MINUTES), 0)

    @api.model
    def _find_locking_conflicts(self, room_ids, start, end, exclude=None):
        """Booking Disetujui yang bentrok dengan rentang start-end, termasuk yang jaraknya kurang dari
        jeda persiapan. sudo() agar booking milik user lain tetap terdeteksi."""
        gap = timedelta(minutes=self._get_buffer_minutes())
        domain = [
            ('room_id', 'in', room_ids),
            ('state', 'in', LOCKING_STATES),
            ('start_datetime', '<', end + gap),
            ('end_datetime', '>', start - gap),
        ]
        if exclude:
            domain.append(('id', 'not in', exclude.ids))
        return self.sudo().search(domain)

    # ------------------------------------------------------------------
    # Compute
    # ------------------------------------------------------------------
    @api.depends('start_datetime', 'end_datetime')
    def _compute_duration(self):
        for rec in self:
            if rec.start_datetime and rec.end_datetime:
                rec.duration = (rec.end_datetime - rec.start_datetime).total_seconds() / 3600.0
            else:
                rec.duration = 0.0

    @api.depends('name', 'room_id.name')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s - %s' % (rec.name, rec.room_id.name) if rec.room_id else rec.name

    @api.depends('room_id.manager_ids', 'user_id')
    @api.depends_context('uid')
    def _compute_can_approve(self):
        for rec in self:
            rec.can_approve = rec._can_approve()

    @api.depends('room_id.manager_ids', 'user_id')
    @api.depends_context('uid')
    def _compute_can_manage(self):
        for rec in self:
            rec.can_manage = rec._can_manage()

    @api.depends('attendee_ids', 'attendees')
    def _compute_attendee_count(self):
        for rec in self:
            rec.attendee_count = len(rec.attendee_ids)
            rec.over_registered = rec.attendee_count > rec.attendees

    @api.depends('state', 'room_id', 'start_datetime', 'end_datetime')
    def _compute_competing_count(self):
        for rec in self:
            if rec.state == 'submitted' and isinstance(rec.id, int):
                rec.competing_count = len(rec._competing_requests())
            else:
                rec.competing_count = 0

    # ------------------------------------------------------------------
    # Constraints (aturan bisnis)
    # ------------------------------------------------------------------
    @api.constrains('start_datetime', 'end_datetime')
    def _check_dates(self):
        for rec in self:
            if rec.start_datetime and rec.end_datetime and rec.end_datetime <= rec.start_datetime:
                raise ValidationError(_("Waktu selesai harus setelah waktu mulai."))

    @api.constrains('attendees', 'room_id')
    def _check_capacity(self):
        for rec in self:
            if rec.room_id and rec.attendees > rec.room_id.capacity:
                raise ValidationError(
                    _("Jumlah peserta (%(n)s) melebihi kapasitas %(room)s (%(cap)s).") % {
                        'n': rec.attendees, 'room': rec.room_id.name, 'cap': rec.room_id.capacity})

    @api.constrains('room_id', 'start_datetime', 'end_datetime')
    def _check_operating_hours(self):
        for rec in self:
            if not (rec.room_id and rec.start_datetime and rec.end_datetime):
                continue
            start = campus_time.to_local(self.env, rec.start_datetime)
            end = campus_time.to_local(self.env, rec.end_datetime)
            if start.date() != end.date():
                raise ValidationError(_("Booking harus dimulai dan selesai pada hari yang sama."))
            start_h = start.hour + start.minute / 60.0
            end_h = end.hour + end.minute / 60.0
            if start_h < rec.room_id.opening_hour or end_h > rec.room_id.closing_hour:
                raise ValidationError(
                    _("Booking %(s)s - %(e)s di luar jam operasional %(room)s (%(o)s - %(c)s).") % {
                        's': start.strftime('%H:%M'),
                        'e': end.strftime('%H:%M'),
                        'room': rec.room_id.name,
                        'o': '%02d:%02d' % divmod(round(rec.room_id.opening_hour * 60), 60),
                        'c': '%02d:%02d' % divmod(round(rec.room_id.closing_hour * 60), 60)})

    @api.constrains('room_id', 'start_datetime', 'end_datetime', 'state')
    def _check_overlap(self):
        """Booking yang diajukan atau disetujui tidak boleh bentrok dengan booking yang sudah
        Disetujui di ruangan yang sama, dan harus menyisakan jeda persiapan (bila diatur). Sesama
        pengajuan yang menunggu boleh bentrok: slot baru terkunci saat approver menyetujui."""
        for rec in self:
            if rec.state not in ACTIVE_STATES or not (rec.room_id and rec.start_datetime and rec.end_datetime):
                continue
            conflicts = self._find_locking_conflicts(
                rec.room_id.ids, rec.start_datetime, rec.end_datetime, exclude=rec)
            if not conflicts:
                continue
            overlapping = conflicts.filtered(
                lambda c: c.start_datetime < rec.end_datetime and c.end_datetime > rec.start_datetime)
            if overlapping:
                raise ValidationError(
                    _("%(room)s sudah dipesan pada waktu tersebut (%(ref)s). Silakan pilih waktu lain.") % {
                        'room': rec.room_id.name, 'ref': overlapping[0].name})
            near = conflicts[0]
            raise ValidationError(
                _("%(room)s memerlukan jeda persiapan %(m)s menit antar booking, sedangkan waktu ini "
                  "terlalu dekat dengan %(ref)s (%(start)s - %(end)s). Silakan geser waktunya.") % {
                    'room': rec.room_id.name, 'm': self._get_buffer_minutes(), 'ref': near.name,
                    'start': rec._fmt_dt(near.start_datetime), 'end': rec._fmt_dt(near.end_datetime)})

    @api.constrains('room_id', 'start_datetime', 'end_datetime', 'state')
    def _check_class_schedule(self):
        """Ruangan yang dipakai kuliah tidak bisa diajukan atau disetujui untuk kegiatan lain."""
        for rec in self:
            if rec.state not in ACTIVE_STATES or not (rec.room_id and rec.start_datetime and rec.end_datetime):
                continue
            clash = self.env['room.class.schedule']._find_conflicts(
                rec.room_id.ids, rec.start_datetime, rec.end_datetime)[:1]
            if clash:
                raise ValidationError(
                    _("%(room)s dipakai untuk kuliah '%(class)s' pada hari %(day)s pukul %(s)s - %(e)s. "
                      "Silakan pilih waktu lain.") % {
                        'room': rec.room_id.name, 'class': clash.name,
                        'day': dict(WEEKDAYS)[clash.weekday],
                        's': hhmm(clash.start_time), 'e': hhmm(clash.end_time)})

    def _check_no_show_limit(self):
        """Pemohon yang terlalu sering tidak hadir tidak boleh mengajukan booking baru."""
        self.ensure_one()
        limit = self._get_param_int('max_no_show', 3)
        if limit <= 0:
            return
        since = fields.Datetime.now() - timedelta(days=30)
        count = self.sudo().search_count([
            ('user_id', '=', self.user_id.id),
            ('state', '=', 'no_show'),
            ('start_datetime', '>=', since),
        ])
        if count >= limit:
            raise ValidationError(
                _("%(user)s tercatat tidak hadir %(n)s kali dalam 30 hari terakhir (batas %(limit)s). "
                  "Pengajuan booking baru ditahan, silakan hubungi Admin Fasilitas.") % {
                    'user': self.user_id.name, 'n': count, 'limit': limit})

    def _check_monthly_limit(self):
        """Pemohon dibatasi sekian pengajuan per bulan kegiatan (0 = tanpa batas). Bulan dihitung dari
        tanggal mulai kegiatan di zona waktu kampus."""
        self.ensure_one()
        limit = self._get_param_int('max_monthly_requests', 3)
        if limit <= 0:
            return
        local = campus_time.to_local(self.env, self.start_datetime)
        first = date(local.year, local.month, 1)
        following = date(local.year + 1, 1, 1) if local.month == 12 else date(local.year, local.month + 1, 1)
        count = self.sudo().search_count([
            ('id', '!=', self.id),
            ('user_id', '=', self.user_id.id),
            ('state', 'in', MONTHLY_LIMIT_STATES),
            ('start_datetime', '>=', campus_time.local_midnight_utc(self.env, first)),
            ('start_datetime', '<', campus_time.local_midnight_utc(self.env, following)),
        ])
        if count >= limit:
            raise ValidationError(
                _("%(user)s sudah mengajukan %(n)s kegiatan pada bulan %(month)s (batas %(limit)s per bulan). "
                  "Pengajuan baru untuk bulan itu ditahan. Batalkan pengajuan yang tidak jadi, atau hubungi "
                  "Admin Fasilitas.") % {
                    'user': self.user_id.name, 'n': count, 'month': local.strftime('%m/%Y'), 'limit': limit})

    def _check_requester_assignment(self, user_id):
        """Hanya Approver / Admin Fasilitas yang boleh mengatur pemohon ke akun lain."""
        if (user_id and user_id != self.env.uid
                and not self.env.user.has_group('room_booking.group_room_booking_approver')):
            raise AccessError(_("Pemohon booking hanya dapat berupa akun Anda sendiri."))

    # ------------------------------------------------------------------
    # ORM overrides
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            for vals in vals_list:
                self._check_requester_assignment(vals.get('user_id'))
                forbidden = {key for key in WORKFLOW_FIELDS if vals.get(key)}
                if vals.get('state') == 'draft':
                    forbidden.discard('state')
                if forbidden:
                    raise AccessError(_("Status booking hanya bisa diubah lewat tombol proses."))
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].sudo().next_by_code('room.booking') or 'New'

            if not (self.env.su and 'requester_role' in vals):  # selain superuser, nilai dari klien tidak dipercaya
                owner = self.env['res.users'].sudo().browse(vals.get('user_id') or self.env.uid)
                vals['requester_role'] = owner.room_campus_role or False
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            if 'user_id' in vals:
                self._check_requester_assignment(vals['user_id'])
            if WORKFLOW_FIELDS & set(vals):
                raise AccessError(_("Status booking hanya bisa diubah lewat tombol proses."))
            if LOCKED_AFTER_DRAFT & set(vals) and any(rec.state != 'draft' for rec in self):
                raise UserError(_(
                    "Booking yang sudah diajukan tidak dapat diubah. "
                    "Batalkan lalu kembalikan ke Draft bila perlu."))
        return super().write(vals)

    def _workflow_write(self, vals):
        """Satu-satunya jalur menulis field alur kerja. Izin sudah diperiksa method pemanggilnya
        (action_approve dst.); sudo() hanya melewati penjaga write(), bukan pemeriksaan peran."""
        return self.sudo().write(vals)

    def unlink(self):
        if any(rec.state not in ('draft', 'cancelled') for rec in self):
            raise UserError(_("Hanya booking berstatus Draft atau Dibatalkan yang dapat dihapus."))
        return super().unlink()

    # ------------------------------------------------------------------
    # Notifikasi
    # ------------------------------------------------------------------
    def _get_approver_users(self):
        """Penerima notifikasi: pengelola ruangan; jika belum ada, semua Approver."""
        self.ensure_one()
        managers = self.room_id.sudo().manager_ids.filtered(lambda u: u.active)
        if managers:
            return managers
        group = self.env.ref('room_booking.group_room_booking_approver')
        return group.sudo().users.filtered(lambda u: u.active)

    def _notify_approvers(self):
        """Buat aktivitas 'To Do' untuk setiap approver (muncul di ikon jam di bar atas).
        Jika satu-satunya pengelola adalah pemohon sendiri, kirim ke Admin Fasilitas."""
        for rec in self:
            approvers = rec._get_approver_users() - rec.user_id
            if not approvers:
                admins = self.env.ref('room_booking.group_room_booking_manager').sudo().users
                approvers = admins.filtered(lambda u: u.active) - rec.user_id
            for approver in approvers:
                rec.sudo().activity_schedule(
                    'mail.mail_activity_data_todo',
                    date_deadline=fields.Date.context_today(rec),
                    summary=_("Setujui booking %s") % rec.name,
                    note=plaintext2html(_("%(user)s mengajukan %(room)s pada %(start)s - %(end)s.") % {
                        'user': rec.user_id.name, 'room': rec.room_id.name,
                        'start': rec._fmt_dt(rec.start_datetime), 'end': rec._fmt_dt(rec.end_datetime)}),
                    user_id=approver.id)

    def _close_approval_activities(self):
        self.sudo().activity_feedback(['mail.mail_activity_data_todo'])

    def _notify_requester(self):
        """Kirim hasil keputusan (disetujui/ditolak) ke pemohon memakai template email."""
        for rec in self:
            rec.message_post_with_source(
                'room_booking.mail_template_booking_decision',
                subtype_xmlid='mail.mt_comment',
                partner_ids=rec.user_id.partner_id.ids)

    def _send_approval_reminder(self, hours):
        for rec in self:
            partners = rec._get_approver_users().partner_id
            if not partners:
                continue
            rec.message_post(
                body=plaintext2html(
                    _("Pengingat: booking %(ref)s sudah menunggu persetujuan lebih dari %(h)s jam.") % {
                        'ref': rec.name, 'h': hours}),
                partner_ids=partners.ids,
                subtype_xmlid='mail.mt_comment')

    @api.model
    def _pending_queue_domain(self):
        """Domain antrean Perlu Persetujuan menurut wewenang pengguna saat ini.
        Admin Fasilitas melihat semua pengajuan; Approver hanya pengajuan pada ruangan yang
        dikelolanya (atau ruangan lama tanpa pengelola) dan bukan miliknya sendiri."""
        user = self.env.user
        domain = [('state', '=', 'submitted')]
        if not user.has_group('room_booking.group_room_booking_manager'):
            domain += [
                ('user_id', '!=', user.id),
                '|', ('room_id.manager_ids', 'in', [user.id]),
                ('room_id.manager_ids', '=', False),
            ]
        return domain

    def _compute_in_my_queue(self):
        queue = self.search([('id', 'in', self.ids)] + self._pending_queue_domain())
        for rec in self:
            rec.in_my_queue = rec in queue

    @api.model
    def _search_in_my_queue(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            raise UserError(_("Operator pencarian tidak didukung untuk antrean persetujuan."))
        ids = self.search(self._pending_queue_domain()).ids
        positive = (operator == '=') == value
        return [('id', 'in' if positive else 'not in', ids)]

    @api.model
    def action_open_pending(self):
        """Buka antrean Perlu Persetujuan. Penyaringan menurut wewenang ada di domain tindakan
        (kolom `in_my_queue`), sehingga tetap berlaku ketika halaman dimuat ulang (alamat URL
        hanya menyimpan id tindakan, bukan hasil server action)."""
        action = self.env['ir.actions.act_window'].sudo()._for_xml_id(
            'room_booking.room_booking_pending_action')
        action['domain'] = self._pending_queue_domain()
        return action

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def _can_approve(self):
        """True jika user saat ini berwenang memproses booking ini:
        Admin Fasilitas (semua ruangan, termasuk booking miliknya sendiri), atau Approver yang
        menjadi pengelola ruangan tersebut dan bukan pemohonnya. Booking lama pada ruangan tanpa
        pengelola masih dapat diproses Approver mana pun."""
        self.ensure_one()
        user = self.env.user
        if user.has_group('room_booking.group_room_booking_manager'):
            return True
        if not user.has_group('room_booking.group_room_booking_approver'):
            return False
        if self.user_id == user:
            return False
        managers = self.room_id.manager_ids
        return not managers or user in managers

    def _check_can_approve(self):
        for rec in self:
            if rec._can_approve():
                continue
            user = self.env.user
            if not user.has_group('room_booking.group_room_booking_approver'):
                raise AccessError(_("Hanya Approver yang dapat melakukan aksi ini."))
            if rec.user_id == user:
                raise AccessError(
                    _("Anda tidak dapat memproses booking milik sendiri. "
                      "Booking ini diproses penanggung jawab lain atau Admin Fasilitas."))
            raise AccessError(
                _("Anda bukan pengelola %s, sehingga tidak dapat memproses booking ini.") % rec.room_id.name)

    def _can_manage(self):
        """True jika user saat ini boleh membatalkan / mengembalikan booking ini ke Draft:
        pemohonnya, pengelola ruangan itu, atau Admin Fasilitas."""
        self.ensure_one()
        user = self.env.user
        return (self.user_id == user
                or user in self.room_id.manager_ids
                or user.has_group('room_booking.group_room_booking_manager'))

    def _check_can_manage(self):
        if self.env.su:   # kode internal (sudo): izin sudah diperiksa pemanggilnya
            return
        for rec in self:
            if not rec._can_manage():
                raise AccessError(_(
                    "Hanya pemohon, pengelola %s, atau Admin Fasilitas yang dapat membatalkan "
                    "atau mengembalikan booking ini.") % rec.room_id.name)

    def _check_state(self, allowed, message):
        for rec in self:
            if rec.state not in allowed:
                raise UserError(message)

    def _check_not_too_late(self):
        """Booking yang sudah melewati toleransi mulai langsung dijadikan Tidak Hadir oleh cron dan ikut
        dihitung sebagai pelanggaran pemohon, jadi jangan disetujui lagi (cukup ditolak)."""
        grace = self._get_param_int('noshow_grace_minutes', 15)
        now = fields.Datetime.now()
        for rec in self:
            if now > rec.start_datetime + timedelta(minutes=grace):
                raise ValidationError(
                    _("Booking %(ref)s sudah melewati waktu mulainya (%(start)s) lebih dari %(m)s menit, "
                      "sehingga tidak bisa disetujui lagi. Silakan tolak, atau minta pemohon mengajukan ulang.") % {
                        'ref': rec.name, 'start': rec._fmt_dt(rec.start_datetime), 'm': grace})

    def _competing_requests(self):
        """Pengajuan lain (masih Diajukan) yang bersaing untuk slot ini: ruangan sama, bentrok atau lebih
        dekat dari jeda persiapan. sudo() agar milik pemohon lain tetap terhitung."""
        self.ensure_one()
        if not (self.room_id and self.start_datetime and self.end_datetime):
            return self.browse()
        gap = timedelta(minutes=self._get_buffer_minutes())
        return self.sudo().search([
            ('id', '!=', self.id),
            ('room_id', '=', self.room_id.id),
            ('state', '=', 'submitted'),
            ('start_datetime', '<', self.end_datetime + gap),
            ('end_datetime', '>', self.start_datetime - gap),
        ])

    def _auto_reject_competing(self, winner):
        """Tolak otomatis pengajuan yang kalah bersaing karena `winner` baru saja disetujui. Wewenang
        sudah diperiksa saat menyetujui, jadi tidak diperiksa lagi di sini."""
        self._workflow_write({
            'state': 'rejected', 'approver_id': self.env.user.id,
            'reject_reason': _("Slot sudah disetujui untuk kegiatan lain. "
                               "Silakan ajukan waktu atau ruangan lain.")})
        for rec in self:
            rec.message_post(body=plaintext2html(
                _("Ditolak otomatis karena %s disetujui untuk slot yang bersaing.") % winner.name))
        self._close_approval_activities()
        self._notify_requester()

    def action_submit(self):
        self._check_state(('draft',), _("Hanya booking berstatus Draft yang dapat diajukan."))
        now = fields.Datetime.now()
        for rec in self:
            if rec.start_datetime < now:
                raise ValidationError(
                    _("Waktu mulai booking (%(start)s) sudah lewat. Waktu sekarang: %(now)s. "
                      "Pilih waktu di masa depan.") % {
                        'start': rec._fmt_dt(rec.start_datetime), 'now': rec._fmt_dt(now)})
            if not rec.room_id.sudo().manager_ids.filtered('active'):
                raise ValidationError(
                    _("%s belum memiliki penanggung jawab, sehingga booking belum dapat diajukan. "
                      "Hubungi Admin Fasilitas.") % rec.room_id.name)
            rec._check_no_show_limit()
            rec._check_monthly_limit()
        for rec in self:
            rec._workflow_write({
                'state': 'submitted', 'submitted_datetime': now, 'reminder_sent': False,
                'requester_role': rec.user_id.sudo().room_campus_role or False})
        self._notify_approvers()

    def action_approve(self):
        self._check_can_approve()
        self._check_state(('submitted',), _("Hanya booking berstatus Diajukan yang dapat disetujui."))
        self._check_not_too_late()
        approved = self.browse()
        for rec in self:
            if rec.state != 'submitted':  # sudah ikut ditolak otomatis oleh booking lain dalam satu proses
                continue
            competitors = rec._competing_requests()
            rec._workflow_write({'state': 'approved', 'approver_id': self.env.user.id, 'reject_reason': False})
            competitors._auto_reject_competing(rec)
            approved |= rec
        approved._close_approval_activities()
        approved._notify_requester()

    def action_reject(self):
        """Buka wizard untuk mengisi alasan penolakan."""
        self.ensure_one()
        self._check_can_approve()
        self._check_state(('submitted',), _("Hanya booking berstatus Diajukan yang dapat ditolak."))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Tolak Booking'),
            'res_model': 'room.booking.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_booking_id': self.id},
        }

    def _do_reject(self, reason):
        self._check_can_approve()
        self._check_state(('submitted',), _("Hanya booking berstatus Diajukan yang dapat ditolak."))
        self._workflow_write({'state': 'rejected', 'reject_reason': reason, 'approver_id': self.env.user.id})
        self._close_approval_activities()
        self._notify_requester()

    def action_check_in(self):
        """Pemohon/petugas konfirmasi bahwa acara benar-benar dimulai."""
        self._check_state(('approved',), _("Hanya booking yang sudah Disetujui yang dapat check-in."))
        now = fields.Datetime.now()
        early = self._get_checkin_early_minutes()
        for rec in self:
            if rec.check_in_datetime:
                raise UserError(_("Booking %s sudah check-in.") % rec.name)
            if now < rec.start_datetime - timedelta(minutes=early):
                raise ValidationError(
                    _("Check-in baru dibuka %(m)s menit sebelum acara dimulai (%(t)s).") % {
                        'm': early, 't': rec._fmt_dt(rec.start_datetime)})
            if now > rec.end_datetime:
                raise ValidationError(_("Waktu booking sudah berakhir, check-in tidak dapat dilakukan."))
        self._workflow_write({'check_in_datetime': now})

    # ------------------------------------------------------------------
    # Check-in peserta lewat QR
    # ------------------------------------------------------------------
    def _ensure_checkin_token(self):
        """Buat token check-in bila belum ada (tetap sama sampai pemohon membuat ulang)."""
        for rec in self:
            if not rec.checkin_token:
                rec.sudo().checkin_token = secrets.token_urlsafe(16)
        return self

    def _reset_checkin_token(self):
        for rec in self:
            rec.sudo().checkin_token = secrets.token_urlsafe(16)
        return self

    def _checkin_window(self, now=None):
        """(nomor jendela, lama jendela dalam detik) untuk waktu `now` (UTC)."""
        seconds = max(self._get_param_int('qr_rotation_seconds', 60), 10)
        now = now or fields.Datetime.now()
        return calendar.timegm(now.timetuple()) // seconds, seconds

    def _checkin_seconds_left(self, now=None):
        """Sisa detik sebelum kode yang sedang berlaku berganti."""
        now = now or fields.Datetime.now()
        seconds = self._checkin_window(now)[1]
        return seconds - calendar.timegm(now.timetuple()) % seconds

    def _checkin_signature(self, window):
        self.ensure_one()
        secret = self.env['ir.config_parameter'].sudo().get_param('database.secret') or ''
        message = '%s:%s:%s' % (self.id, self.checkin_token, window)
        return hmac_lib.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()[:20]

    def _checkin_code(self, now=None):
        """Kode yang ditampilkan di QR: '<id>-<tanda tangan>'. Berganti tiap qr_rotation_seconds."""
        self.ensure_one()
        self._ensure_checkin_token()
        return '%s-%s' % (self.id, self._checkin_signature(self._checkin_window(now)[0]))

    @api.model
    def _find_by_checkin_code(self, code, now=None):
        """Booking untuk kode yang masih berlaku (jendela sekarang atau satu jendela sebelumnya).
        Hasilnya sudo karena pemindai bukan pemilik booking."""
        match = CHECKIN_CODE_RE.match(code or '')
        if not match:
            return self.browse()
        booking = self.sudo().browse(int(match.group(1))).exists()
        if not booking or not booking.checkin_token:
            return self.browse()
        window = booking._checkin_window(now)[0]
        for candidate in (window, window - 1):
            if hmac_lib.compare_digest(match.group(2), booking._checkin_signature(candidate)):
                return booking
        return self.browse()

    def _qr_window(self):
        """(buka, tutup): sama dengan jendela check-in pemohon."""
        self.ensure_one()
        return self.start_datetime - timedelta(minutes=self._get_checkin_early_minutes()), self.end_datetime

    def _qr_window_status(self, now=None):
        """'open', 'not_yet', 'closed', atau 'unavailable' (booking belum/tidak berlaku)."""
        self.ensure_one()
        if self.state not in ('approved', 'done'):
            return 'unavailable'
        now = now or fields.Datetime.now()
        opens, closes = self._qr_window()
        if now < opens:
            return 'not_yet'
        if now > closes:
            return 'closed'
        return 'open'

    def _check_checkin_location(self, location):
        """Bila ruangan mewajibkan lokasi, pastikan peserta ada dalam radius ruangan.
        `location` = {'latitude', 'longitude', 'accuracy'} atau None. Koordinat tidak disimpan."""
        self.ensure_one()
        room = self.room_id
        if not room.checkin_geo_required:
            return
        if not location:
            raise ValidationError(_(
                "Ruangan ini memeriksa lokasi saat check-in. Izinkan akses lokasi di browser Anda, lalu coba lagi."))
        radius = room.geo_radius
        accuracy = location.get('accuracy')
        if accuracy is not None and accuracy > radius * 2:
            raise ValidationError(_(
                "Lokasi Anda kurang akurat (sekitar %s m). Nyalakan GPS atau pindah ke tempat terbuka, "
                "lalu coba lagi.") % round(accuracy))
        distance = geo.distance_m(
            room.latitude, room.longitude, location['latitude'], location['longitude'])
        if distance > radius:
            raise ValidationError(_(
                "Anda berada sekitar %(distance)s m dari ruangan. "
                "Check-in hanya bisa dilakukan dalam radius %(radius)s m.") % {
                                      'distance': round(distance), 'radius': radius})

    def _register_qr_attendee(self, user, now=None, location=None):
        """Catat kehadiran `user` dari pindai QR. Nama dan NIM / NIP diambil dari akunnya, bukan dari kiriman
        peserta. Mengembalikan (peserta, sudah_tercatat)."""
        self.ensure_one()
        status = self._qr_window_status(now)
        if status != 'open':
            messages = {
                'unavailable': _("Booking ini tidak menerima check-in."),
                'not_yet': _("Check-in peserta baru dibuka %s menit sebelum acara dimulai.")
                           % self._get_checkin_early_minutes(),
                'closed': _("Waktu check-in sudah berakhir. "
                            "Minta pemohon mencatat kehadiran Anda secara manual."),
            }
            raise ValidationError(messages[status])
        identifier = (user.sudo().room_campus_number or '').strip()
        if not identifier:
            raise ValidationError(_(
                "Akun Anda belum memiliki NIM / NIP, jadi kehadiran tidak dapat dicatat lewat QR. "
                "Hubungi Admin Fasilitas, atau minta pemohon mencatat kehadiran Anda secara manual."))
        existing = self.attendee_ids.filtered(lambda a: a.user_id == user or a.identifier == identifier)
        if existing:
            return existing[0], True
        self._check_checkin_location(location)
        attendee = self.env['room.booking.attendee'].sudo().create({
            'booking_id': self.id, 'name': user.name, 'identifier': identifier,
            'user_id': user.id, 'source': 'qr'})
        return attendee, False

    def action_done(self):
        self._check_can_approve()
        self._check_state(('approved',), _("Hanya booking berstatus Disetujui yang dapat diselesaikan."))
        self._workflow_write({'state': 'done'})

    def action_cancel(self):
        self._check_can_manage()
        self._check_state(
            ('draft', 'submitted', 'approved'),
            _("Booking dengan status ini tidak dapat dibatalkan."))
        was_submitted = self.filtered(lambda r: r.state == 'submitted')
        self._workflow_write({'state': 'cancelled'})
        was_submitted._close_approval_activities()

    def action_set_draft(self):
        self._check_can_manage()
        self._check_state(('cancelled', 'rejected'),
                          _("Hanya booking Dibatalkan/Ditolak yang dapat dikembalikan ke Draft."))
        self._workflow_write({'state': 'draft'})

    # ------------------------------------------------------------------
    # Cron: dijalankan otomatis setiap 5 menit
    # ------------------------------------------------------------------
    @api.model
    def _cron_update_booking_states(self):
        now = fields.Datetime.now()
        grace = self._get_param_int('noshow_grace_minutes', 15)
        reminder_hours = self._get_param_int('reminder_hours', 24)

        # 1) Pengingat untuk approver: booking menunggu terlalu lama
        pending = self.search([
            ('state', '=', 'submitted'),
            ('reminder_sent', '=', False),
            ('submitted_datetime', '!=', False),
            ('submitted_datetime', '<=', now - timedelta(hours=reminder_hours)),
            ('end_datetime', '>', now),
        ])
        pending._send_approval_reminder(reminder_hours)
        pending._workflow_write({'reminder_sent': True})

        # 2) Kedaluwarsa: tidak pernah diproses sampai acara lewat
        expired = self.search([('state', '=', 'submitted'), ('end_datetime', '<', now)])
        expired._workflow_write({'state': 'cancelled'})
        for rec in expired:
            rec.message_post(body=_("Booking dibatalkan otomatis karena tidak diproses sampai waktu acara berakhir."))
        expired._close_approval_activities()

        # 3) Tidak hadir: disetujui tapi tidak check-in melewati batas toleransi -> slot dilepas
        no_shows = self.search([
            ('state', '=', 'approved'),
            ('check_in_datetime', '=', False),
            ('start_datetime', '<', now - timedelta(minutes=grace)),
        ])
        no_shows._workflow_write({'state': 'no_show'})
        for rec in no_shows:
            rec.message_post(body=_(
                "Pemohon tidak check-in dalam %s menit setelah acara dimulai. Slot dilepas otomatis.") % grace)

        # 4) Selesai: sudah check-in dan waktu acara berakhir
        finished = self.search([
            ('state', '=', 'approved'),
            ('check_in_datetime', '!=', False),
            ('end_datetime', '<', now),
        ])
        finished._workflow_write({'state': 'done'})
        return True