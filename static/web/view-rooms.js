(function () {
  'use strict';

  const RB = window.RB;
  const esc = RB.esc;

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
    const chips = room.facilities.map(function (facility) {
      return '<span class="chip">' + esc(facility.name) + '</span>';
    }).join('');
    const detail = [room.code, room.room_type_label, room.location].filter(Boolean).map(esc).join(' · ');
    const bookHash = RB.buildHash('#/new', {
      room: room.id, date: query.date, from: query.from, to: query.to, n: query.n,
    });
    return '<article class="card room">' +
      '<div class="room-head"><div><h2>' + esc(room.name) + '</h2><p class="muted">' + detail + '</p></div>' +
      '<span class="badge">' + room.capacity + ' orang</span></div>' +
      '<p class="muted">Jam operasional ' + esc(room.opening_time) + '–' + esc(room.closing_time) + '</p>' +
      (chips ? '<div class="chips">' + chips + '</div>' : '') +
      '<div class="actions">' +
      '<button class="btn" type="button" data-action="slots" data-room="' + room.id + '">Lihat jadwal</button>' +
      '<a class="btn primary" href="' + esc(bookHash) + '">Booking</a></div>' +
      '<div class="slots" hidden></div></article>';
  }

  async function toggleSlots(button, query) {
    const box = button.closest('.room').querySelector('.slots');
    if (!box.hidden) {
      box.hidden = true;
      button.textContent = 'Lihat jadwal';
      return;
    }
    const first = query.date || RB.today();
    const span = query.date ? 1 : 7;
    const scope = query.date ? 'tanggal ini' : '7 hari ke depan';
    box.innerHTML = '<p class="muted">Memuat jadwal…</p>';
    box.hidden = false;
    button.textContent = 'Sembunyikan jadwal';
    try {
      const data = await RB.api.get('/rooms/' + button.dataset.room + '/slots', {
        date_from: first, date_to: RB.addDays(first, span),
      });
      const title = '<h3>Jadwal terisi · ' +
        (query.date ? esc(RB.dateLabel(first)) : esc(RB.dateLabel(first)) + ' s/d ' + esc(RB.dateLabel(RB.addDays(first, span - 1)))) +
        '</h3>';

      const byDay = {};
      data.items.forEach(function (slot) {
        const key = RB.isoDate(slot.start);
        (byDay[key] = byDay[key] || []).push(slot);
      });
      const days = Object.keys(byDay).sort();
      if (!days.length) {
        box.innerHTML = title + '<p class="muted">Belum ada booking pada ' + scope + '.</p>';
        return;
      }
      box.innerHTML = title + days.map(function (day) {
        return '<p class="slot-day">' + esc(RB.dateLabel(day)) + '</p><ul>' +
          byDay[day].map(function (slot) {
            const endLabel = RB.isoDate(slot.end) === RB.isoDate(slot.start)
              ? RB.isoTime(slot.end) : RB.isoDate(slot.end) + ' ' + RB.isoTime(slot.end);
            return '<li>' + esc(RB.isoTime(slot.start)) + '–' + esc(endLabel) + ' · ' + esc(slot.status_label) + '</li>';
          }).join('') + '</ul>';
      }).join('');
    } catch (error) {
      if (error.status === 401) { throw error; }
      box.innerHTML = '<p class="error">' + esc(error.message) + '</p>';
    }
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
    box.innerHTML = '<p class="muted">Memuat ruangan…</p>';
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
      if (error.status === 401) { throw error; }
      box.innerHTML = '<p class="error">' + esc(error.message) + '</p>';
      return;
    }

    const heading = hasWindow
      ? 'Ruangan kosong · ' + esc(RB.dateLabel(query.date)) + ', ' + esc(query.from) + '–' + esc(query.to)
      : 'Semua ruangan';
    if (!data.items.length) {
      box.innerHTML = '<section class="card"><h2>' + heading + '</h2>' +
        '<p class="muted">Tidak ada ruangan yang cocok. Coba ubah jam, kurangi jumlah peserta, ' +
        'atau kurangi fasilitas yang dipilih.</p></section>';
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
    const box = document.getElementById('results');
    box.addEventListener('click', function (event) {
      const button = event.target.closest('[data-action="slots"]');
      if (button) {
        toggleSlots(button, query).catch(RB.handleError);
      }
    });
    await loadResults(query, box);
  }

  RB.addRoute(/^#\/rooms(?:\?(.*))?$/, renderRooms);

  // Penampung sementara; digantikan oleh formulir booking di langkah 5.3.
  RB.addRoute(/^#\/new(?:\?.*)?$/, function () {
    RB.setView('<section class="card"><h1>Booking Baru</h1>' +
      '<p class="muted">Formulir booking disiapkan di langkah berikutnya.</p>' +
      '<p><a href="#/rooms">Kembali ke pencarian</a></p></section>');
  });
})();