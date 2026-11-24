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
    return '<article class="card booking">' +
      '<div class="room-head"><div><h2><a href="' + link + '">' + esc(booking.purpose) + '</a></h2>' +
      '<p class="muted">' + esc(booking.reference) + ' · ' + esc(booking.room.name) + '</p></div>' +
      badge(booking) + '</div>' +
      '<p>' + esc(when(booking)) + '</p>' +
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
      '<div id="list"><p class="muted">Memuat booking…</p></div>');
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
      if (error.status === 401) { throw error; }
      box.innerHTML = '<p class="error">' + esc(error.message) + '</p>';
      return;
    }
    if (!data.items.length) {
      box.innerHTML = '<section class="card"><p class="muted">' +
        (query.state ? 'Tidak ada booking dengan status ini.' : 'Belum ada booking. Mulai dengan mencari ruangan.') +
        '</p></section>';
      return;
    }
    box.innerHTML = '<p class="muted results-head">' + data.total + ' booking</p>' +
      data.items.map(bookingItem).join('') + pager(query, page, data.total);
  }

  RB.addRoute(/^#\/bookings(?:\?(.*))?$/, renderList);
})();