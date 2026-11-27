(function () {
  'use strict';

  const RB = window.RB;
  const esc = RB.esc;

  const MESSAGES = {
    not_yet: 'Check-in belum dibuka. Buka kembali tautan ini mendekati waktu acara.',
    closed: 'Waktu check-in sudah berakhir. Minta pemohon mencatat kehadiran Anda secara manual.',
    unavailable: 'Booking ini tidak menerima check-in.',
  };

  function summaryHtml(info) {
    return '<p><strong>' + esc(info.purpose) + '</strong></p>' +
      '<p class="muted">' + esc(info.room) + ' · ' + esc(RB.dateLabel(RB.isoDate(info.start))) + ', ' +
      esc(RB.isoTime(info.start)) + '–' + esc(RB.isoTime(info.end)) + '</p>';
  }

  function formHtml() {
    return '<form id="checkin-form" class="attendee-form" novalidate>' +
      '<label>Nama<input name="person" maxlength="120" autocomplete="name"></label>' +
      '<label>NIM / NIP<input name="identifier" maxlength="40" autocomplete="off"></label>' +
      '<button class="btn primary" type="submit">Saya hadir</button></form>' +
      '<p class="error" id="checkin-error" role="alert" hidden></p>';
  }

  function showDone(info, result) {
    RB.setView('<section class="card"><h1>Kehadiran tercatat</h1>' + summaryHtml(info) +
      '<p>' + esc(result.name) + ' (' + esc(result.identifier) + ') ' +
      (result.already_recorded
        ? 'sudah tercatat hadir sebelumnya.'
        : 'tercatat hadir pukul ' + esc(RB.isoTime(result.checked_in_at)) + '.') +
      '</p></section>');
    const heading = document.querySelector('h1');
    heading.setAttribute('tabindex', '-1');
    heading.focus({ preventScroll: true });
  }

  async function renderCheckin(match) {
    const token = match[1];
    let info;
    try {
      info = await RB.api.get('/checkin/' + encodeURIComponent(token));
    } catch (error) {
      if (error.status === 404) {
        RB.setView('<section class="card"><h1>Tautan tidak dikenali</h1>' +
          '<p>Tautan check-in ini tidak berlaku. Minta QR atau tautan terbaru dari pemohon.</p></section>');
        return;
      }
      throw error;
    }
    const open = info.status === 'open';
    RB.setView('<section class="card"><h1>Check-in peserta</h1>' + summaryHtml(info) +
      (open ? formHtml() : '<p class="warn">' + esc(MESSAGES[info.status] || MESSAGES.unavailable) + '</p>') +
      '</section>');
    if (!open) { return; }

    const form = document.getElementById('checkin-form');
    const errorEl = document.getElementById('checkin-error');
    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      const person = form.elements.person.value.trim();
      const identifier = form.elements.identifier.value.trim();
      errorEl.hidden = true;
      if (!person || !identifier) {
        errorEl.textContent = 'Isi nama dan NIM / NIP.';
        errorEl.hidden = false;
        return;
      }
      const button = form.querySelector('button');
      button.disabled = true;
      try {
        const result = await RB.api.post('/checkin/' + encodeURIComponent(token),
          { name: person, identifier: identifier });
        showDone(info, result);
      } catch (error) {
        button.disabled = false;
        errorEl.textContent = error.message;
        errorEl.hidden = false;
      }
    });
  }

  RB.addRoute(/^#\/checkin\/([\w-]+)$/, renderCheckin, { open: true });
})();