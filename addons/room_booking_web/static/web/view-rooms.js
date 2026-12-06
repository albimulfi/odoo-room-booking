(function () {
  'use strict';

  const RB = window.RB;
  const esc = RB.esc;
  const ITEM_TYPES = ['equipment', 'vehicle'];   // barang: kapasitas "orang" tidak bermakna
  const MAX_CHIPS = 6;

  function formHtml(meta, query) {
    const types = ['<option value="">Semua tipe</option>'].concat(meta.room_types.map(function (type) {
      return '<option value="' + esc(type.value) + '"' + (query.type === type.value ? ' selected' : '') + '>' +
        esc(type.label) + '</option>';
    })).join('');
    const chosen = (query.fac || '').split(',').filter(Boolean);
    const facilities = meta.facilities.map(function (facility) {
      return '<label class="check"><input type="checkbox" name="fac" value="' + facility.id + '"' +
        (chosen.indexOf(String(facility.id)) >= 0 ? ' checked' : '') + '> ' + esc(facility.name) + '</label>';
    }).join('');

    return '<section class="card"><h1>Cari Ruangan</h1>' +
      '<p class="muted">Isi tanggal dan jam untuk melihat ruangan yang kosong. ' +
      'Biarkan kosong untuk melihat semua ruangan.</p>' +
      '<form id="room-form" class="filters" novalidate>' +
      '<label>Tanggal<input type="date" name="date" min="' + RB.today() + '" value="' + esc(query.date || '') + '"></label>' +
      '<label>Mulai<input type="time" name="from" value="' + esc(query.from || '') + '"></label>' +
      '<label>Selesai<input type="time" name="to" value="' + esc(query.to || '') + '"></label>' +
      '<label>Jumlah peserta<input type="number" name="n" min="1" step="1" value="' + esc(query.n || '') + '"></label>' +
      '<label>Tipe<select name="type">' + types + '</select></label>' +
      (facilities ? '<fieldset class="facilities"><legend>Fasilitas</legend>' + facilities + '</fieldset>' : '') +
      '<p class="error" id="room-error" role="alert" hidden></p>' +
      '<div class="form-actions">' +
      '<button class="btn primary" type="submit">Cari</button>' +
      '<button class="btn" type="button" id="room-reset">Atur ulang</button>' +
      '</div></form></section>';
  }

  function bindForm(form) {
    const errorEl = document.getElementById('room-error');

    function fail(message) {
      errorEl.textContent = message;
      errorEl.hidden = false;
    }

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      errorEl.hidden = true;
      const fields = form.elements;
      const date = fields.date.value;
      const from = fields.from.value;
      const to = fields.to.value;
      if ((date || from || to) && !(date && from && to)) {
        return fail('Isi tanggal, jam mulai, dan jam selesai sekaligus.');
      }
      if (date && to <= from) {
        return fail('Jam selesai harus setelah jam mulai.');
      }
      const people = fields.n.value.trim();
      if (people && (!/^\d+$/.test(people) || Number(people) < 1)) {
        return fail('Jumlah peserta harus berupa angka minimal 1.');
      }
      const facilityIds = Array.prototype.map.call(
        form.querySelectorAll('input[name="fac"]:checked'), function (input) { return input.value; }).join(',');
      RB.go(RB.buildHash('#/rooms', {
        date: date, from: from, to: to, n: people, type: fields.type.value, fac: facilityIds,
      }));
    });

    document.getElementById('room-reset').addEventListener('click', function () { RB.go('#/rooms'); });
  }

    function roomCard(room, query) {
    const isItem = ITEM_TYPES.indexOf(room.room_type) >= 0;
    const facilities = room.facilities || [];
    const chips = facilities.slice(0, MAX_CHIPS).map(function (facility) {
      return '<span class="chip">' + esc(facility.name) + '</span>';
    }).join('') + (facilities.length > MAX_CHIPS
      ? '<span class="chip chip-more" title="' + esc(facilities.slice(MAX_CHIPS).map(function (facility) {
        return facility.name;
      }).join(', ')) + '">+' + (facilities.length - MAX_CHIPS) + ' lainnya</span>' : '');
    const meta = [
      ['Lokasi', room.location],
      ['Jam operasional', room.opening_time + '–' + room.closing_time],
      ['Penanggung jawab', (room.managers || []).join(', ')],
    ].filter(function (row) { return row[1]; }).map(function (row) {
      return '<dt>' + esc(row[0]) + '</dt><dd>' + esc(row[1]) + '</dd>';
    }).join('');
    const bookHash = RB.buildHash('#/new', {
      room: room.id, date: query.date, from: query.from, to: query.to, n: query.n,
    });
    return '<article class="card room">' +
      '<div class="room-head"><div><h2>' + esc(room.name) + '</h2>' +
      '<p class="muted">' + [room.code, room.room_type_label].filter(Boolean).map(esc).join(' · ') + '</p></div>' +
      (isItem ? '' : '<span class="badge">' + room.capacity + ' orang</span>') + '</div>' +
      '<dl class="room-meta">' + meta + '</dl>' +
      (chips ? '<div class="chips">' + chips + '</div>' : '') +
      '<div class="actions">' +
      '<a class="btn" href="' + esc(RB.buildHash('#/rooms/' + room.id + '/schedule', { week: query.date })) + '">Lihat jadwal</a>' +
      '<a class="btn primary" href="' + esc(bookHash) + '">Booking</a></div>' +
      '<div class="slots" hidden></div></article>';
  }

  async function loadResults(query, box) {
    const hasWindow = query.date && query.from && query.to;
    if ((query.date || query.from || query.to) && !hasWindow) {
      box.innerHTML = '<p class="muted">Lengkapi tanggal, jam mulai, dan jam selesai untuk mencari ruangan kosong.</p>';
      return;
    }
    if (hasWindow && query.to <= query.from) {
      box.innerHTML = '<p class="error">Jam selesai harus setelah jam mulai.</p>';
      return;
    }
    box.innerHTML = RB.loading('Memuat ruangan', 2);
    let data;
    try {
      if (hasWindow) {
        data = await RB.api.get('/rooms/available', {
          start: query.date + 'T' + query.from,
          end: query.date + 'T' + query.to,
          attendees: query.n || 1,
          room_type: query.type,
          facility_ids: query.fac,
        });
      } else {
        data = await RB.api.get('/rooms', {
          room_type: query.type, min_capacity: query.n, facility_ids: query.fac,
        });
      }
    } catch (error) {
      RB.showError(box, error, function () { return loadResults(query, box); });
      return;
    }

    const heading = hasWindow
      ? 'Ruangan kosong · ' + esc(RB.dateLabel(query.date)) + ', ' + esc(query.from) + '–' + esc(query.to)
      : 'Semua ruangan';
    if (!data.items.length) {
      box.innerHTML = RB.emptyState('Tidak ada ruangan yang cocok',
        'Coba ubah jam, kurangi jumlah peserta, atau kurangi fasilitas yang dipilih.',
        '<a class="btn" href="#/rooms">Lihat semua ruangan</a>');
      return;
    }
    box.innerHTML = '<h2 class="results-head">' + heading + ' (' + data.total + ')</h2>' +
      data.items.map(function (room) { return roomCard(room, query); }).join('') +
      (data.total > data.items.length
        ? '<p class="muted">Menampilkan ' + data.items.length + ' dari ' + data.total +
          ' ruangan. Persempit pencarian untuk melihat sisanya.</p>' : '');
  }

  async function renderRooms(match) {
    const query = RB.parseQuery(match[1]);
    const meta = await RB.getMeta();
    RB.setView(formHtml(meta, query) + '<div id="results"></div>');
    bindForm(document.getElementById('room-form'));
    await loadResults(query, document.getElementById('results'));
  }

  RB.addRoute(/^#\/rooms(?:\?(.*))?$/, renderRooms);

})();