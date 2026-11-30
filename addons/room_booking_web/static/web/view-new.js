(function () {
  'use strict';

  const RB = window.RB;
  const esc = RB.esc;

  // Nama field di body POST /bookings. Sesuaikan dengan docs/api.md bila berbeda.
  const FIELD = {
    room: 'room_id',
    start: 'start',
    end: 'end',
    attendees: 'attendees',
    purposeType: 'purpose_type',
    purpose: 'purpose',
    organization: 'organization_id',
    submit: 'submit',
  };

  function options(items, valueKey, labelKey, selected, emptyLabel) {
    const first = emptyLabel === undefined ? '' : '<option value="">' + esc(emptyLabel) + '</option>';
    return first + items.map(function (item) {
      const value = String(item[valueKey]);
      return '<option value="' + esc(value) + '"' + (value === String(selected || '') ? ' selected' : '') + '>' +
        esc(item[labelKey]) + '</option>';
    }).join('');
  }

    // Tanggal usulan untuk booking ulang: hari yang sama di minggu berikutnya (dan tidak di masa lalu).
  function suggestedDate(start) {
    let date = RB.addDays(RB.isoDate(start), 7);
    while (date < RB.today()) { date = RB.addDays(date, 7); }
    return date;
  }

  function formHtml(room, meta, query, values, copy) {
    const back = copy ? '#/bookings/' + copy.id : RB.buildHash('#/rooms', {
      date: query.date, from: query.from, to: query.to, n: query.n });
    return '<section class="card"><h1>' + (copy ? 'Booking Ulang' : 'Booking Baru') + '</h1>' +
      (copy ? '<p class="notice">Disalin dari ' + esc(copy.reference) + '. Tanggal diisi hari yang sama di minggu berikutnya; ' +
        'ubah bila perlu.</p>' : '') +
      '<div class="room-head"><div><h2>' + esc(room.name) + '</h2>' +
      '<p class="muted">' + [room.code, room.room_type_label, room.location].filter(Boolean).map(esc).join(' · ') + '</p></div>' +
      '<span class="badge">' + room.capacity + ' orang</span></div>' +
      '<p class="muted">Jam operasional ' + esc(room.opening_time) + '–' + esc(room.closing_time) + '</p>' +
      '<form id="new-form" class="filters" novalidate>' +
      '<label>Tanggal<input type="date" name="date" min="' + RB.today() + '" value="' + esc(query.date || '') + '"></label>' +
      '<label>Mulai<input type="time" name="from" value="' + esc(query.from || '') + '"></label>' +
      '<label>Selesai<input type="time" name="to" value="' + esc(query.to || '') + '"></label>' +
      '<label>Jumlah peserta<input type="number" name="n" min="1" step="1" value="' + esc(query.n || '') + '"></label>' +
      '<label>Kategori keperluan<select name="ptype">' +
      options(meta.purpose_types, 'value', 'label', values.ptype, 'Pilih kategori…') + '</select></label>' +
      '<label>Organisasi / unit<select name="org">' +
      options(meta.organizations, 'id', 'name', values.org, '(tanpa organisasi)') + '</select></label>' +
      '<label class="wide">Nama kegiatan<input type="text" name="purpose" maxlength="200" value="' +
      esc(values.purpose || '') + '"></label>' +
      '<p class="error" id="new-error" role="alert" hidden></p>' +
      '<div class="form-actions">' +
      '<button class="btn primary" type="submit" data-submit="1">Ajukan</button>' +
      '<button class="btn" type="submit" data-submit="0">Simpan draft</button>' +
      '<a class="btn" href="' + esc(back) + '">Kembali</a>' +
      '</div></form></section>';
  }

  function bindForm(form, room) {
    const errorEl = document.getElementById('new-error');
    const buttons = form.querySelectorAll('button');

    function fail(message) {
      errorEl.textContent = message;
      errorEl.hidden = false;
      errorEl.scrollIntoView({ block: 'nearest' });
    }

    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      errorEl.hidden = true;
      const fields = form.elements;
      const submit = event.submitter && event.submitter.dataset.submit === '1';
      const date = fields.date.value;
      const from = fields.from.value;
      const to = fields.to.value;
      const people = fields.n.value.trim();
      const purpose = fields.purpose.value.trim();

      if (!date || !from || !to) { return fail('Isi tanggal, jam mulai, dan jam selesai.'); }
      if (to <= from) { return fail('Jam selesai harus setelah jam mulai.'); }
      if (!/^\d+$/.test(people) || Number(people) < 1) { return fail('Jumlah peserta harus berupa angka minimal 1.'); }
      if (Number(people) > room.capacity) {
        return fail('Jumlah peserta melebihi kapasitas ruangan (' + room.capacity + ' orang).');
      }
      if (!fields.ptype.value) { return fail('Pilih kategori keperluan.'); }
      if (!purpose) { return fail('Isi nama kegiatan.'); }

      const body = {};
      body[FIELD.room] = room.id;
      body[FIELD.start] = date + 'T' + from;
      body[FIELD.end] = date + 'T' + to;
      body[FIELD.attendees] = Number(people);
      body[FIELD.purposeType] = fields.ptype.value;
      body[FIELD.purpose] = purpose;
      if (fields.org.value) { body[FIELD.organization] = Number(fields.org.value); }
      body[FIELD.submit] = submit;

      buttons.forEach(function (button) { button.disabled = true; });
      try {
        await RB.api.post('/bookings', body);
      } catch (error) {
        buttons.forEach(function (button) { button.disabled = false; });
        if (error.status === 401) { throw error; }
        return fail(error.message);
      }
      RB.toast(submit ? 'Booking diajukan, menunggu persetujuan.' : 'Draft booking tersimpan.');
      RB.go('#/bookings');
    });
  }

    async function renderNew(match) {
    let query = RB.parseQuery(match[1]);
    let copy = null;
    if (query.again) {
      try {
        copy = await RB.api.get('/bookings/' + encodeURIComponent(query.again));
      } catch (error) {
        if (error.status === 401) { throw error; }
        RB.setView('<section class="card"><h1>Booking Ulang</h1><p class="error">' + esc(error.message) +
          '</p><p><a href="#/bookings">Kembali ke Booking Saya</a></p></section>');
        return;
      }
      query = Object.assign({}, query, {
        room: copy.room.id,
        date: suggestedDate(copy.start),
        from: RB.isoTime(copy.start),
        to: RB.isoTime(copy.end),
        n: copy.attendees,
      });
    }
    if (!query.room) {
      RB.setView('<section class="card"><h1>Booking Baru</h1>' +
        '<p class="muted">Pilih ruangan dulu lewat halaman pencarian.</p>' +
        '<p><a href="#/rooms">Cari ruangan</a></p></section>');
      return;
    }
    const meta = await RB.getMeta();
    let room;
    try {
      room = await RB.api.get('/rooms/' + encodeURIComponent(query.room));
    } catch (error) {
      if (error.status === 401) { throw error; }
      RB.setView('<section class="card"><h1>Booking Baru</h1><p class="error">' + esc(error.message) +
        '</p><p><a href="#/rooms">Kembali ke pencarian</a></p></section>');
      return;
    }
    const values = copy ? {
      ptype: copy.purpose_type,
      org: copy.organization ? copy.organization.id : '',
      purpose: copy.purpose,
    } : {};
    RB.setView(formHtml(room, meta, query, values, copy));
    bindForm(document.getElementById('new-form'), room);
  }

  RB.addRoute(/^#\/new(?:\?(.*))?$/, renderNew);
})();