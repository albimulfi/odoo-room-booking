(function () {
  'use strict';

  const RB = window.RB;
  const esc = RB.esc;
  const HOUR_PX = 48;   // harus sama dengan 48px di .wk-col (app.css)

  function pad(number) { return String(number).padStart(2, '0'); }

  // '07:30' -> 7.5
  function hourOf(text, fallback) {
    const parts = String(text || '').split(':').map(Number);
    return parts.length >= 2 && !isNaN(parts[0]) ? parts[0] + (parts[1] || 0) / 60 : fallback;
  }

  // '2026-11-26T09:30' -> 570 (menit sejak 00:00)
  function minutesOf(iso16) {
    return Number(iso16.slice(11, 13)) * 60 + Number(iso16.slice(14, 16));
  }

    // Pengajuan yang menunggu tidak mengunci slot, jadi beberapa boleh saling tumpang tindih.
  // Gabungkan yang tumpang tindih jadi satu blok berisi jumlahnya supaya tidak saling menutupi.
  function mergePending(blocks) {
    const booked = blocks.filter(function (block) { return block.status !== 'submitted'; });
    const pending = blocks.filter(function (block) { return block.status === 'submitted'; })
      .sort(function (a, b) { return a.top - b.top; });
    const merged = [];
    pending.forEach(function (block) {
      const last = merged[merged.length - 1];
      if (last && block.top < last.bottom) {
        last.bottom = Math.max(last.bottom, block.bottom);
        last.to = Math.max(last.to, block.to);
        last.count += 1;
      } else {
        merged.push(Object.assign({}, block, { count: 1 }));
      }
    });
    merged.forEach(function (block) {
      if (block.count > 1) { block.label = block.count + ' pengajuan menunggu'; }
    });
    return booked.concat(merged);
  }

  // Potong booking yang melewati tengah malam menjadi bagian per hari.
  function blocksForDay(slots, day, gridStart, gridEnd) {
    const dayStart = day + 'T00:00';
    const dayEnd = RB.addDays(day, 1) + 'T00:00';
    const blocks = [];
    slots.forEach(function (slot) {
      const start = slot.start.slice(0, 16);
      const end = slot.end.slice(0, 16);
      if (end <= dayStart || start >= dayEnd) { return; }
      const from = start < dayStart ? 0 : minutesOf(start);
      const to = end >= dayEnd ? 1440 : minutesOf(end);
      const top = Math.max(from, gridStart);
      const bottom = Math.min(to, gridEnd);
      if (bottom > top) {
        blocks.push({
          top: top, bottom: bottom, from: from, to: to, status: slot.status,
          label: slot.title ? slot.status_label + ': ' + slot.title : slot.status_label,
        });      }
    });
    return mergePending(blocks);
  }

  function clock(minutes) { return pad(Math.floor(minutes / 60) % 24) + ':' + pad(minutes % 60); }

  function blockHtml(block, gridStart) {
    const top = (block.top - gridStart) / 60 * HOUR_PX;
    const height = Math.max((block.bottom - block.top) / 60 * HOUR_PX - 2, 20);
    const time = clock(block.from) + '–' + clock(block.to);
    return '<div class="wk-block wk-block--' + esc(block.status) + '" style="top:' + top + 'px;height:' + height + 'px"' +
      ' title="' + esc(time + ' · ' + block.label) + '">' + esc(time) + '<br>' + esc(block.label) + '</div>';
  }

  function nowParts() {
    const now = new Date();
    return { day: RB.today(), minutes: now.getHours() * 60 + now.getMinutes() };
  }

  function gridHtml(room, slots, weekStart) {
    const days = [0, 1, 2, 3, 4, 5, 6].map(function (index) { return RB.addDays(weekStart, index); });
    const openHour = Math.floor(hourOf(room.opening_time, 7));
    let closeHour = Math.ceil(hourOf(room.closing_time, 17));
    if (closeHour <= openHour) { closeHour = 24; }       // buka sampai lewat tengah malam
    const gridStart = openHour * 60;
    const gridEnd = closeHour * 60;
    const height = (closeHour - openHour) * HOUR_PX;
    const now = nowParts();

    let html = '<div class="wk"><div class="wk-dayhead"></div>';
    days.forEach(function (day) {
      const name = RB.dateLabel(day).split(',')[0].slice(0, 3);
      html += '<div class="wk-dayhead' + (day === now.day ? ' wk-dayhead--today' : '') + '">' +
        esc(name) + '<strong>' + Number(day.slice(8, 10)) + '</strong></div>';
    });

    html += '<div class="wk-times" style="height:' + height + 'px">';
    for (let hour = openHour; hour < closeHour; hour += 1) {
      html += '<span class="wk-time" style="top:' + (hour - openHour) * HOUR_PX + 'px">' + pad(hour % 24) + ':00</span>';
    }
    html += '</div>';

    days.forEach(function (day) {
      const past = day < now.day;
      let inner = blocksForDay(slots, day, gridStart, gridEnd).map(function (block) {
        return blockHtml(block, gridStart);
      }).join('');
      if (day === now.day && now.minutes > gridStart && now.minutes < gridEnd) {
        inner += '<div class="wk-now" style="top:' + (now.minutes - gridStart) / 60 * HOUR_PX + 'px"></div>';
      }
      html += '<div class="wk-col' + (past ? ' wk-col--past' : '') + '" data-day="' + esc(day) + '"' +
        ' style="height:' + height + 'px">' + inner + '</div>';
    });
    return html + '</div>';
  }

  function bindGrid(root, room, openHour, closeHour) {
    root.addEventListener('click', function (event) {
      const col = event.target.closest('.wk-col');
      // Hanya blok Terisi yang tidak bisa diklik; pengajuan menunggu tidak mengunci slot.
      if (!col || event.target.closest('.wk-block--approved, .wk-block--class') || col.classList.contains('wk-col--past')) { return; }
      const hour = openHour + Math.floor((event.clientY - col.getBoundingClientRect().top) / HOUR_PX);
      if (hour < openHour || hour >= closeHour) { return; }
      const day = col.dataset.day;
      const now = nowParts();
      if (day === now.day && (hour + 1) * 60 <= now.minutes) { return; }   // jam yang sudah lewat
      RB.go(RB.buildHash('#/new', {
        room: room.id, date: day, from: pad(hour) + ':00', to: pad(Math.min(hour + 1, closeHour) % 24) + ':00',
      }));
    });
  }

  async function renderSchedule(match) {
    const roomId = match[1];
    const query = RB.parseQuery(match[2]);
    const week = RB.weekStart(/^\d{4}-\d{2}-\d{2}$/.test(query.week || '') ? query.week : RB.today());
    const weekEnd = RB.addDays(week, 6);

    RB.setView(RB.loading('Memuat jadwal', 3));
    const results = await Promise.all([
      RB.api.get('/rooms/' + roomId),
      RB.api.get('/rooms/' + roomId + '/slots', { date_from: week, date_to: RB.addDays(week, 7) }),
    ]);
    const room = results[0];
    const slots = results[1].items;
    const base = '#/rooms/' + roomId + '/schedule';
    const openHour = Math.floor(hourOf(room.opening_time, 7));
    let closeHour = Math.ceil(hourOf(room.closing_time, 17));
    if (closeHour <= openHour) { closeHour = 24; }

    RB.setView(
      '<section class="card"><div class="wk-head"><div>' +
      '<h1>Jadwal ' + esc(room.name) + '</h1>' +
      '<p class="muted">' + room.capacity + ' orang · jam operasional ' +
      esc(room.opening_time) + '–' + esc(room.closing_time) + '</p></div>' +
      '<a class="btn primary" href="' + esc(RB.buildHash('#/new', { room: room.id })) + '">Booking ruangan ini</a></div>' +
      '<div class="wk-nav">' +
      '<a class="btn" href="' + esc(RB.buildHash(base, { week: RB.addDays(week, -7) })) + '" aria-label="Minggu sebelumnya">‹</a>' +
      '<a class="btn" href="' + esc(base) + '">Minggu ini</a>' +
      '<a class="btn" href="' + esc(RB.buildHash(base, { week: RB.addDays(week, 7) })) + '" aria-label="Minggu berikutnya">›</a>' +
      '<span class="wk-range">' + esc(RB.dateLabel(week)) + ' – ' + esc(RB.dateLabel(weekEnd)) + '</span></div></section>' +
      '<p class="wk-hint muted small">Geser ke samping untuk melihat hari lainnya.</p>' +
      '<div class="wk-scroll" id="wk-root" role="region" aria-label="Jadwal mingguan ' + esc(room.name) +
      '" tabindex="0">' + gridHtml(room, slots, week) + '</div>' +
      '<p class="wk-legend">' +
      '<span><i class="wk-swatch wk-swatch--approved"></i>Terisi (sudah disetujui)</span>' +
      '<span><i class="wk-swatch wk-swatch--class"></i>Jadwal kuliah</span>' +
      '<span><i class="wk-swatch wk-swatch--submitted"></i>Menunggu persetujuan (belum mengunci, jam ini masih bisa diajukan)</span>' +
      '<span>Klik atau ketuk kotak kosong atau blok menunggu untuk membuat booking pada jam itu. ' +
      'Pengguna keyboard dapat memakai tombol "Booking ruangan ini".</span></p>');
    bindGrid(document.getElementById('wk-root'), room, openHour, closeHour);
  }

  RB.addRoute(/^#\/rooms\/(\d+)\/schedule(?:\?(.*))?$/, renderSchedule);
})();