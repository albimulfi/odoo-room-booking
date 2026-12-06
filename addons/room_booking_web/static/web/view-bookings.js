(function () {
  'use strict';

  const RB = window.RB;
  const esc = RB.esc;
  const PAGE_SIZE = 10;

  function when(booking) {
    const day = RB.isoDate(booking.start);
    const endText = RB.isoDate(booking.end) === day
      ? RB.isoTime(booking.end)
      : RB.isoDate(booking.end) + ' ' + RB.isoTime(booking.end);
    return RB.dateLabel(day) + ', ' + RB.isoTime(booking.start) + '–' + endText;
  }

  function badge(booking) {
    return '<span class="badge ' + esc(booking.state) + '">' + esc(booking.state_label) + '</span>';
  }

  function bookingItem(booking) {
    const link = '#/bookings/' + booking.id;
    return '<article class="card booking ' + esc(booking.state) + '">' +
      '<div class="room-head"><div><h2><a href="' + link + '">' + esc(booking.purpose) + '</a></h2>' +
      '<p class="muted">' + esc(booking.reference) + ' · ' + esc(booking.room.name) + '</p></div>' +
      badge(booking) + '</div>' +
      '<p><strong>' + esc(when(booking)) + '</strong></p>' +
      '<p class="muted">' + booking.attendees + ' peserta terdaftar' +
      (booking.organization ? ' · ' + esc(booking.organization.name) : '') + '</p>' +
      '<div class="actions"><a class="btn" href="' + link + '">Lihat detail</a></div></article>';
  }

  function pager(query, page, total) {
    const pages = Math.ceil(total / PAGE_SIZE);
    if (pages <= 1) { return ''; }
    function link(target, label) {
      const hash = RB.buildHash('#/bookings', { state: query.state, page: target > 1 ? target : '' });
      return '<a class="btn" href="' + esc(hash) + '">' + label + '</a>';
    }
    return '<div class="pager">' +
      (page > 1 ? link(page - 1, '‹ Sebelumnya') : '<span></span>') +
      '<span class="muted">Halaman ' + page + ' dari ' + pages + '</span>' +
      (page < pages ? link(page + 1, 'Berikutnya ›') : '<span></span>') + '</div>';
  }

  async function renderList(match) {
    const query = RB.parseQuery(match[1]);
    const page = Math.max(1, parseInt(query.page, 10) || 1);
    const meta = await RB.getMeta();
    const stateOptions = ['<option value="">Semua status</option>'].concat(meta.booking_states.map(function (item) {
      return '<option value="' + esc(item.value) + '"' + (query.state === item.value ? ' selected' : '') + '>' +
        esc(item.label) + '</option>';
    })).join('');

    RB.setView('<section class="card"><div class="room-head"><h1>Booking Saya</h1>' +
      '<a class="btn primary" href="#/rooms">Booking baru</a></div>' +
      '<label>Status<select id="state-filter">' + stateOptions + '</select></label></section>' +
      '<div id="list">' + RB.loading('Memuat booking', 2) + '</div>');
    document.getElementById('state-filter').addEventListener('change', function (event) {
      RB.go(RB.buildHash('#/bookings', { state: event.target.value }));
    });

    const box = document.getElementById('list');
    let data;
    try {
      data = await RB.api.get('/bookings', {
        state: query.state, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE,
      });
    } catch (error) {
      RB.showError(box, error, function () { return renderList(match); });
      return;
    }
    if (!data.items.length) {
      box.innerHTML = query.state
        ? RB.emptyState('Tidak ada booking dengan status ini', 'Pilih status lain untuk melihat booking Anda.',
          '<a class="btn" href="#/bookings">Tampilkan semua status</a>')
        : RB.emptyState('Belum ada booking', 'Cari ruangan yang kosong, lalu ajukan booking pertama Anda.',
          '<a class="btn primary" href="#/rooms">Cari ruangan</a>');
      return;
    }
    box.innerHTML = '<p class="muted results-head">' + data.total + ' booking</p>' +
      data.items.map(bookingItem).join('') + pager(query, page, data.total);
  }

const ACTIONS = {
    submit: { path: 'submit', confirm: '', ok: 'Booking diajukan, menunggu persetujuan.' },
    cancel: { path: 'cancel', confirm: 'Batalkan booking ini?', ok: 'Booking dibatalkan.' },
    checkin: { path: 'check-in', confirm: 'Konfirmasi bahwa kegiatan sudah dimulai?', ok: 'Check-in berhasil.' },
  };

  function formatHours(hours) {
    return String(Math.round(hours * 10) / 10).replace('.', ',') + ' jam';
  }

  function stamp(iso) {
    return iso ? RB.dateLabel(RB.isoDate(iso)) + ', ' + RB.isoTime(iso) : '';
  }

    // Kotak status: menjelaskan kondisi booking sekarang dan apa artinya bagi pemohon.
  function statusNote(booking) {
    const approvers = booking.approvers || [];
    let text = '';
    switch (booking.state) {
      case 'draft':
        text = 'Booking ini belum diajukan. Tekan Ajukan agar diproses oleh penyetuju.';
        break;
      case 'submitted':
        text = 'Menunggu persetujuan' + (approvers.length ? ' dari ' + approvers.join(', ') : '') +
          '. Jam ini belum terkunci sampai disetujui.';
        break;
      case 'approved':
        text = 'Disetujui. Jam ini sudah terkunci untuk kegiatan Anda.';
        break;
      case 'rejected':
        text = 'Ditolak' + (booking.reject_reason
          ? ': ' + String(booking.reject_reason).replace(/[.\s]+$/, '') : '') + '.';
        break;
      case 'cancelled':
        text = 'Booking ini dibatalkan.';
        break;
      default:
        return '';
    }
    return '<p class="status-note ' + esc(booking.state) + '">' + esc(text) + '</p>';
  }

  function detailHtml(booking) {
    const rows = [
      ['Ruangan', booking.room.name + ' (' + booking.room.code + ')',
        '#/rooms/' + booking.room.id + '/schedule?week=' + RB.isoDate(booking.start)],
      ['Waktu', when(booking)],
      ['Durasi', formatHours(booking.duration_hours)],
      ['Kategori', booking.purpose_type_label],
      ['Organisasi', booking.organization ? booking.organization.name : ''],
      ['Peserta terdaftar', booking.attendees],
      ['Catatan', booking.notes],
      ['Diajukan', stamp(booking.submitted_at)],
      ['Diproses oleh', booking.processed_by],
      ['Check-in', stamp(booking.checked_in_at)],
    ];

    const list = rows.filter(function (row) {
      return row[1] !== null && row[1] !== undefined && row[1] !== '';
    }).map(function (row) {
      const value = row[2] ? '<a href="' + esc(row[2]) + '">' + esc(row[1]) + '</a>' : esc(row[1]);
      return '<dt>' + esc(row[0]) + '</dt><dd>' + value + '</dd>';
    }).join('');

        const buttons = [];
    if (booking.can_check_in) {
      buttons.push('<button class="btn primary" type="button" data-act="checkin">Check-in</button>');
    }
    if (booking.can_submit) {
      buttons.push('<button class="btn primary" type="button" data-act="submit">Ajukan</button>');
    }
    if (booking.state !== 'draft') {
      buttons.push('<a class="btn" href="' + esc(RB.buildHash('#/new', { again: booking.id })) + '">Booking ulang</a>');
    }
    if (booking.can_add_to_calendar) {
      buttons.push('<a class="btn" href="/api/v1/bookings/' + booking.id + '/ics" download>Tambah ke kalender</a>');
    }
    if (booking.can_record_attendance) {
      buttons.push('<a class="btn" href="#/bookings/' + booking.id + '/display">Tampilkan di layar</a>');
    }
    if (booking.can_cancel) {
      buttons.push('<button class="btn danger" type="button" data-act="cancel">Batalkan</button>');
    }

    return '<p><a href="#/bookings">‹ Booking Saya</a></p>' +
      '<section class="card"><div class="room-head"><div><h1>' + esc(booking.purpose) + '</h1>' +
      '<p class="muted">' + esc(booking.reference) + '</p></div>' + badge(booking) + '</div>' +
      statusNote(booking) +
      '<dl class="details">' + list + '</dl>' +
      '<p class="error" id="detail-error" role="alert" hidden></p>' +
      (buttons.length ? '<div class="actions">' + buttons.join('') + '</div>' : '') +
      '</section>' +
      (booking.can_record_attendance
        ? '<section class="card" id="qr-panel"><p class="muted">Memuat QR…</p></section>' : '') +
      (booking.can_record_attendance
        ? '<section class="card" id="attendance"><p class="muted">Memuat kehadiran…</p></section>' : '');
  }

  async function runAction(booking, key, buttons, errorEl) {
    const action = ACTIONS[key];
    if (action.confirm && !window.confirm(action.confirm)) { return; }
    errorEl.hidden = true;
    buttons.forEach(function (button) { button.disabled = true; });
    let updated;
    try {
      updated = await RB.api.post('/bookings/' + booking.id + '/' + action.path, {});
    } catch (error) {
      buttons.forEach(function (button) { button.disabled = false; });
      if (error.status === 401) { throw error; }
      errorEl.textContent = error.message;
      errorEl.hidden = false;
      return;
    }
    RB.toast(action.ok, 'ok');
    showDetail(updated);
  }

  function showDetail(booking) {
    RB.setView(detailHtml(booking));
    const errorEl = document.getElementById('detail-error');
    const buttons = Array.prototype.slice.call(document.querySelectorAll('[data-act]'));
    buttons.forEach(function (button) {
      button.addEventListener('click', function () {
        runAction(booking, button.dataset.act, buttons, errorEl).catch(RB.handleError);
      });
    });
    if (booking.can_record_attendance) {
      loadQr(booking).catch(RB.handleError);
      loadAttendance(booking, false).catch(RB.handleError);
    }
  }

    const SOURCE_LABELS = { manual: 'dicatat manual', qr: 'pindai QR', card: 'kartu' };

    function qrHtml(data) {
    return '<h2>QR check-in peserta</h2>' +
      '<p class="muted">Tampilkan QR ini di layar atau proyektor. Kode berganti otomatis tiap menit, jadi tautan ' +
      'yang disalin hanya berlaku sebentar. Berlaku pukul ' +
      esc(RB.isoTime(data.opens_at)) + '–' + esc(RB.isoTime(data.closes_at)) +
      '. Peserta yang tidak bisa memindai dapat Anda catat manual di bawah.</p>' +
      '<div class="qr"><img src="' + esc(data.image_url) + '" width="240" height="240" ' +
      'alt="QR check-in peserta"></div>' +
      '<label>Tautan check-in<input id="qr-url" class="url-field" readonly value="' + esc(data.url) + '"></label>' +
      '<p class="muted small">' + data.scanned + ' peserta tercatat lewat QR</p>' +
      '<div class="actions">' +
      '<button class="btn" type="button" id="qr-copy">Salin tautan</button>' +
      '<button class="btn" type="button" id="qr-refresh">Segarkan</button>' +
      '<button class="btn" type="button" id="qr-reset">Buat ulang QR</button></div>';
  }

  async function loadQr(booking) {
    const box = document.getElementById('qr-panel');
    if (!box) { return; }
    let data;
    try {
      data = await RB.api.get('/bookings/' + booking.id + '/qr');
    } catch (error) {
      if (error.status === 401) { throw error; }
      box.innerHTML = '<h2>QR check-in peserta</h2><p class="error">' + esc(error.message) + '</p>';
      return;
    }
    box.innerHTML = qrHtml(data);
    // Kode QR berganti tiap menit: muat ulang otomatis sebelum kedaluwarsa, selama panel ini masih tampil.
    window.clearTimeout(box._qrTimer);
    box._qrTimer = window.setTimeout(function () {
      if (document.getElementById('qr-panel') === box) { loadQr(booking).catch(RB.handleError); }
    }, Math.max(data.expires_in, 5) * 1000);
    document.getElementById('qr-copy').addEventListener('click', async function () {
      try {
        await navigator.clipboard.writeText(data.url);
        RB.toast('Tautan disalin.', 'ok');
      } catch (error) {
        document.getElementById('qr-url').select();
        RB.toast('Tekan Ctrl+C untuk menyalin tautan.', 'ok');
      }
    });
    document.getElementById('qr-refresh').addEventListener('click', function () {
      Promise.all([loadQr(booking), loadAttendance(booking, false)]).catch(RB.handleError);
    });
    document.getElementById('qr-reset').addEventListener('click', function () {
      if (!window.confirm('QR dan tautan lama tidak akan berlaku lagi. Lanjutkan?')) { return; }
      RB.api.post('/bookings/' + booking.id + '/qr/reset', {}).then(function () {
        RB.toast('QR dibuat ulang.', 'ok');
        return loadQr(booking);
      }).catch(RB.handleError);
    });
  }

  function attendeeItem(attendee) {
    const who = esc(attendee.name) +
      (attendee.identifier ? ' <span class="muted">· ' + esc(attendee.identifier) + '</span>' : '');
    return '<li class="attendee"><div><div>' + who + '</div>' +
      '<div class="muted small">Hadir ' + esc(RB.isoTime(attendee.checked_in_at)) + ' · ' +
      esc(SOURCE_LABELS[attendee.source] || attendee.source) + '</div></div>' +
      '<button class="btn" type="button" data-del="' + attendee.id + '" data-name="' + esc(attendee.name) +
      '">Hapus</button></li>';
  }

  function attendanceHtml(data) {
    return '<h2>Kehadiran peserta</h2>' +
      '<p><strong>' + data.present + '</strong> hadir dari ' + data.registered + ' terdaftar</p>' +
      (data.over_registered ? '<p class="warn">Jumlah yang hadir melebihi jumlah yang didaftarkan.</p>' : '') +
      '<form id="attendee-form" class="attendee-form" novalidate>' +
      '<label>Nama<input name="person" maxlength="120" autocomplete="off"></label>' +
      '<label>NIM / NIP (opsional)<input name="identifier" maxlength="40" autocomplete="off"></label>' +
      '<button class="btn primary" type="submit">Catat hadir</button></form>' +
      '<p class="error" id="attendee-error" role="alert" hidden></p>' +
      (data.items.length
        ? '<ul class="attendees">' + data.items.map(attendeeItem).join('') + '</ul>'
        : '<p class="muted">Belum ada peserta yang dicatat.</p>');
  }

  function showAttendeeError(errorEl, message) {
    errorEl.textContent = message;
    errorEl.hidden = false;
  }

  async function addAttendee(booking, form, errorEl) {
    const person = form.elements.person.value.trim();
    const identifier = form.elements.identifier.value.trim();
    errorEl.hidden = true;
    if (!person) {
      showAttendeeError(errorEl, 'Isi nama peserta.');
      return;
    }
    const button = form.querySelector('button');
    button.disabled = true;
    try {
      const body = { name: person };
      if (identifier) { body.identifier = identifier; }
      await RB.api.post('/bookings/' + booking.id + '/attendees', body);
    } catch (error) {
      button.disabled = false;
      if (error.status === 401) { throw error; }
      showAttendeeError(errorEl, error.message);
      return;
    }
    RB.toast('Kehadiran ' + person + ' dicatat.', 'ok');
    await loadAttendance(booking, true);
  }

  async function removeAttendee(booking, button, errorEl) {
    if (!window.confirm('Hapus catatan kehadiran ' + button.dataset.name + '?')) { return; }
    errorEl.hidden = true;
    button.disabled = true;
    try {
      await RB.api.del('/bookings/' + booking.id + '/attendees/' + button.dataset.del);
    } catch (error) {
      button.disabled = false;
      if (error.status === 401) { throw error; }
      showAttendeeError(errorEl, error.message);
      return;
    }
    RB.toast('Catatan kehadiran dihapus.', 'ok');
    await loadAttendance(booking, false);
  }

  async function loadAttendance(booking, focusName) {
    const box = document.getElementById('attendance');
    if (!box) { return; }
    let data;
    try {
      data = await RB.api.get('/bookings/' + booking.id + '/attendees');
    } catch (error) {
      if (error.status === 401) { throw error; }
      box.innerHTML = '<h2>Kehadiran peserta</h2><p class="error">' + esc(error.message) + '</p>';
      return;
    }
    box.innerHTML = attendanceHtml(data);
    const form = document.getElementById('attendee-form');
    const errorEl = document.getElementById('attendee-error');
    if (focusName) { form.elements.person.focus(); }
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      addAttendee(booking, form, errorEl).catch(RB.handleError);
    });
    box.querySelectorAll('[data-del]').forEach(function (button) {
      button.addEventListener('click', function () {
        removeAttendee(booking, button, errorEl).catch(RB.handleError);
      });
    });
  }

  async function renderDetail(match) {
    RB.setView(RB.loading('Memuat booking', 2));
    showDetail(await RB.api.get('/bookings/' + match[1]));
  }

  RB.addRoute(/^#\/bookings(?:\?(.*))?$/, renderList);
  RB.addRoute(/^#\/bookings\/(\d+)$/, renderDetail);
})();