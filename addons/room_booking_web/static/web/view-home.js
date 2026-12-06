(function () {
  'use strict';

  const RB = window.RB;
  const esc = RB.esc;
  const DEFAULT_EARLY_MINUTES = 15;   // dipakai bila server tidak menyebutkan jendela check-in
  const NEAR_MINUTES = 60;    // QR di layar ditawarkan mulai satu jam sebelum acara
  const REJECTED_DAYS = 14;   // pengajuan ditolak yang masih ditampilkan

  function pad(number) { return String(number).padStart(2, '0'); }
  function clock(minutes) { return pad(Math.floor(minutes / 60)) + ':' + pad(minutes % 60); }

  // Tautan "Ruangan kosong sekarang": satu jam, mulai kelipatan 30 menit berikutnya. Null bila sudah larut.
  function freeNowLink() {
    const now = new Date();
    const start = Math.ceil((now.getHours() * 60 + now.getMinutes() + 1) / 30) * 30;
    if (start + 60 >= 24 * 60) { return null; }
    return RB.buildHash('#/rooms', { date: RB.today(), from: clock(start), to: clock(start + 60) });
  }

  function dayWord(day) {
    const today = RB.today();
    if (day === today) { return 'Hari ini'; }
    if (day === RB.addDays(today, 1)) { return 'Besok'; }
    return RB.dateLabel(day);
  }

  function startsAt(booking) { return new Date(booking.start); }
  function endsAt(booking) { return new Date(booking.end); }
  function span(booking) { return RB.isoTime(booking.start) + '–' + RB.isoTime(booking.end); }

  // Satu bagian yang gagal dimuat tidak boleh mengosongkan seluruh beranda; sesi berakhir tetap diteruskan.
  function safe(promise) {
    return promise.catch(function (error) {
      if (error.status === 401) { throw error; }
      return null;
    });
  }

  function nextHtml(booking, now, earlyMinutes) {
    const link = '#/bookings/' + booking.id;
    const ongoing = startsAt(booking) <= now;
    const untilStart = startsAt(booking) - now;
    const buttons = [];
    if (booking.can_check_in && untilStart <= earlyMinutes * 60000) {
      buttons.push('<button class="btn primary" type="button" data-checkin="' + booking.id + '">Check-in</button>');
    }
    if (booking.can_record_attendance && untilStart <= NEAR_MINUTES * 60000) {
      buttons.push('<a class="btn" href="' + link + '/display">Tampilkan QR di layar</a>');
    }
    buttons.push('<a class="btn" href="' + link + '">Detail</a>');
    return '<p class="next-label">' + (ongoing ? 'Sedang berlangsung' : 'Kegiatan berikutnya') + '</p>' +
      '<h2><a href="' + link + '">' + esc(booking.purpose) + '</a></h2>' +
      '<p class="next-when">' + esc(dayWord(RB.isoDate(booking.start))) + ', ' + esc(span(booking)) + '</p>' +
      '<p class="muted">' + esc(booking.room.name) + ' · ' + booking.attendees + ' peserta terdaftar</p>' +
      (booking.checked_in_at
        ? '<p class="muted">Check-in tercatat pukul ' + esc(RB.isoTime(booking.checked_in_at)) + '.</p>' : '') +
      '<div class="actions">' + buttons.join('') + '</div>';
  }

   // Alasan dari penyetuju kadang sudah berakhir titik; titik penutup kalimat ditambahkan sendiri.
  function reasonText(text) { return String(text || '').replace(/[.\s]+$/, ''); }

  function attentionItem(booking) {
    const link = '#/bookings/' + booking.id;
    const where = esc(booking.room.name) + ', ' + esc(RB.dateLabel(RB.isoDate(booking.start)));
    if (booking.state === 'draft') {
      return '<li><strong>' + esc(booking.purpose) + '</strong> belum diajukan (' + where + '). ' +
        '<a href="' + link + '">Buka dan ajukan</a></li>';
    }
    return '<li><strong>' + esc(booking.purpose) + '</strong> ditolak (' + where + ')' +
      (booking.reject_reason ? ': ' + esc(reasonText(booking.reject_reason)) : '') + '. ' +
      '<a href="' + esc(RB.buildHash('#/new', { again: booking.id })) + '">Ajukan ulang</a> · ' +
      '<a href="' + link + '">Detail</a></li>';
  }

  function laterItem(booking) {
    return '<li><a href="#/bookings/' + booking.id + '">' + esc(booking.purpose) + '</a>' +
      '<span class="muted"> · ' + esc(booking.room.name) + ' · ' + esc(dayWord(RB.isoDate(booking.start))) +
      ', ' + esc(span(booking)) + '</span></li>';
  }

  function stat(count, label, state) {
    return '<a class="card tile stat" href="#/bookings?state=' + state + '"><strong>' +
      (count === null ? '–' : count) + '</strong><span class="muted">' + esc(label) + '</span></a>';
  }

  async function checkIn(button) {
    if (!window.confirm('Konfirmasi bahwa kegiatan sudah dimulai?')) { return; }
    button.disabled = true;
    try {
      await RB.api.post('/bookings/' + button.dataset.checkin + '/check-in', {});
    } catch (error) {
      button.disabled = false;
      if (error.status === 401) { throw error; }
      RB.toast(error.message, 'error');
      return;
    }
    RB.toast('Check-in berhasil.', 'ok');
    await renderHome();
  }

  async function loadData() {
    const today = RB.today();
    const results = await Promise.all([
      safe(RB.api.get('/bookings', {
        state: 'approved', date_from: today + 'T00:00', date_to: RB.addDays(today, 8) + 'T00:00', limit: 20 })),
      safe(RB.api.get('/bookings', { state: 'submitted', limit: 1 })),
      safe(RB.api.get('/bookings', { state: 'draft', date_from: today + 'T00:00', limit: 3 })),
      safe(RB.api.get('/bookings', {
        state: 'rejected', date_from: RB.addDays(today, -REJECTED_DAYS) + 'T00:00', limit: 3 })),
      safe(RB.getMeta()),
    ]);
    const approved = results[0];
    const waiting = results[1];
    const drafts = results[2];
    const rejected = results[3];
    const meta = results[4];
    const earlyMinutes = meta && Number.isFinite(meta.checkin_early_minutes)
      ? meta.checkin_early_minutes : DEFAULT_EARLY_MINUTES;

    const nextBox = document.getElementById('home-next');
    if (!nextBox) { return; }   // pengguna sudah pindah halaman
    const now = new Date();
    const coming = (approved ? approved.items : []).filter(function (booking) {
      return endsAt(booking) > now;
    }).sort(function (a, b) { return a.start < b.start ? -1 : 1; });

    if (approved === null) {
      nextBox.innerHTML = '<p class="error">Jadwal belum dapat dimuat. Muat ulang halaman.</p>';
    } else if (coming.length) {
      nextBox.innerHTML = nextHtml(coming[0], now, earlyMinutes);
      nextBox.querySelectorAll('[data-checkin]').forEach(function (button) {
        button.addEventListener('click', function () { checkIn(button).catch(RB.handleError); });
      });
    } else {
      nextBox.innerHTML = '<p class="next-label">Kegiatan berikutnya</p>' +
        '<p class="muted">Belum ada kegiatan disetujui dalam 7 hari ke depan. ' +
        '<a href="#/rooms">Cari ruangan</a> untuk membuat booking.</p>';
    }

    const attention = (drafts ? drafts.items.filter(function (booking) { return endsAt(booking) > now; }) : [])
      .concat(rejected ? rejected.items : []);
    const attentionBox = document.getElementById('home-attention');
    if (attention.length) {
      attentionBox.innerHTML = '<h2>Perlu perhatian</h2><ul class="home-list">' +
        attention.map(attentionItem).join('') + '</ul>';
      attentionBox.hidden = false;
    }

    document.getElementById('home-stats').innerHTML =
      stat(waiting ? waiting.total : null, 'Menunggu persetujuan', 'submitted') +
      stat(approved ? coming.length : null, 'Disetujui, 7 hari ke depan', 'approved') +
      stat(drafts ? drafts.total : null, 'Belum diajukan', 'draft');

    const later = coming.slice(1, 6);
    if (later.length) {
      const laterBox = document.getElementById('home-later');
      laterBox.innerHTML = '<h2>Jadwal sesudahnya</h2><ul class="upcoming">' + later.map(laterItem).join('') + '</ul>';
      laterBox.hidden = false;
    }
  }

  async function renderHome() {
    const user = RB.state.user;
    const detail = [user.campus_role_label, user.campus_number].filter(Boolean).map(esc).join(' · ');
    const free = freeNowLink();
    RB.setView(
      '<section class="card hero"><h1>Halo, ' + esc(user.name) + '</h1>' +
      '<p class="muted">' + (detail || 'Pengguna') + '</p>' +
      '<div class="actions hero-actions"><a class="btn primary" href="#/rooms">Cari ruangan</a>' +
      (free ? '<a class="btn" href="' + esc(free) + '">Ruangan kosong sekarang</a>' : '') +
      '<a class="btn" href="#/bookings">Booking saya</a></div></section>' +
      '<section class="card" id="home-next"><p class="muted">Memuat jadwal…</p></section>' +
      '<section class="card attention" id="home-attention" hidden></section>' +
      '<section class="grid stats" id="home-stats"></section>' +
      '<section class="card" id="home-later" hidden></section>');
    await loadData();
  }

  RB.addRoute(/^#\/?$/, renderHome);
})();