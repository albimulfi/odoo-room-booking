(function () {
  'use strict';

  const RB = window.RB;
  const esc = RB.esc;

  const POLL_SECONDS = 5;   // seberapa sering daftar peserta diperbarui
  const NAMES_SHOWN = 14;   // jumlah nama terbaru yang ditampilkan

  function qrImage(url) {
    return '/report/barcode?barcode_type=QR&value=' + encodeURIComponent(url) + '&width=720&height=720';
  }

  // Muat gambar baru di latar, tukar setelah siap, supaya QR tidak berkedip.
  function swapImage(img, src) {
    const next = new Image();
    next.onload = function () { img.src = src; };
    next.src = src;
  }

  function shellHtml(booking) {
    return '<div class="display" id="display-root">' +
      '<div class="display-qr">' +
      '<img id="display-img" alt="QR check-in peserta" width="720" height="720">' +
      '<div class="display-timer"><div class="display-bar" id="display-bar"></div></div>' +
      '<p class="display-count" id="display-seconds"></p>' +
      '</div>' +
      '<div class="display-side">' +
      '<p class="display-room">' + esc(booking.room.name) + '</p>' +
      '<h1>' + esc(booking.purpose) + '</h1>' +
      '<p class="display-when">' + esc(RB.dateLabel(RB.isoDate(booking.start))) + ', ' +
      esc(RB.isoTime(booking.start)) + '–' + esc(RB.isoTime(booking.end)) + '</p>' +
      '<p class="display-steps">Pindai QR dengan kamera ponsel, masuk dengan akun kampus, ' +
      'lalu ketuk <strong>Saya hadir</strong>.</p>' +
      '<p class="display-present"><strong id="display-present">0</strong> hadir dari ' +
      esc(booking.attendees) + ' terdaftar</p>' +
      '<ul class="display-names" id="display-names"></ul>' +
      '<p class="error" id="display-error" role="alert" hidden></p>' +
      '<div class="actions">' +
      '<button class="btn" type="button" id="display-full">Layar penuh</button>' +
      '<a class="btn" href="#/bookings/' + booking.id + '">Tutup</a></div>' +
      '</div></div>';
  }

  async function renderDisplay(match) {
    const id = match[1];
    const booking = await RB.api.get('/bookings/' + id);
    if (!booking.can_record_attendance) {
      RB.setView('<p><a href="#/bookings/' + id + '">‹ Kembali</a></p>' +
        '<section class="card"><h1>QR belum tersedia</h1>' +
        '<p>QR check-in hanya tersedia untuk booking yang sudah disetujui.</p></section>');
      return;
    }
    RB.setView(shellHtml(booking));

    const root = document.getElementById('display-root');
    const img = document.getElementById('display-img');
    const bar = document.getElementById('display-bar');
    const secondsEl = document.getElementById('display-seconds');
    const presentEl = document.getElementById('display-present');
    const namesEl = document.getElementById('display-names');
    const errorEl = document.getElementById('display-error');
    const fullButton = document.getElementById('display-full');
    const state = { deadline: 0, rotates: 60, loadingQr: false };

    function showError(message) { errorEl.textContent = message; errorEl.hidden = false; }

    async function loadQr() {
      if (state.loadingQr) { return; }
      state.loadingQr = true;
      try {
        const data = await RB.api.get('/bookings/' + id + '/qr');
        state.rotates = data.rotates_every || 60;
        state.deadline = Date.now() + data.expires_in * 1000;
        swapImage(img, qrImage(data.url));
        errorEl.hidden = true;
      } catch (error) {
        if (error.status === 401) { throw error; }
        state.deadline = Date.now() + 5000;   // coba lagi sebentar lagi
        showError('QR belum bisa diperbarui: ' + error.message + ' Mencoba lagi…');
      } finally {
        state.loadingQr = false;
      }
    }

    async function loadAttendance() {
      let data;
      try {
        data = await RB.api.get('/bookings/' + id + '/attendees');
      } catch (error) {
        if (error.status === 401) { throw error; }
        return;   // gagal sesaat: coba lagi pada putaran berikutnya
      }
      presentEl.textContent = data.present;
      const items = data.items.slice().reverse();   // terbaru di depan
      namesEl.innerHTML = items.length
        ? items.slice(0, NAMES_SHOWN).map(function (item) {
          return '<li>' + esc(item.name) + '</li>';
        }).join('') + (items.length > NAMES_SHOWN
          ? '<li class="display-more">+ ' + (items.length - NAMES_SHOWN) + ' lainnya</li>' : '')
        : '<li class="display-more">Menunggu peserta…</li>';
    }

    // Layar penuh
    if (!root.requestFullscreen) { fullButton.hidden = true; }
    fullButton.addEventListener('click', function () {
      if (document.fullscreenElement) {
        document.exitFullscreen();
      } else {
        root.requestFullscreen().catch(function () { /* ditolak browser: tetap tampil biasa */ });
      }
    });
    function onFullscreenChange() {
      if (!document.body.contains(root)) {
        document.removeEventListener('fullscreenchange', onFullscreenChange);
        return;
      }
      fullButton.textContent = document.fullscreenElement ? 'Keluar layar penuh' : 'Layar penuh';
    }
    document.addEventListener('fullscreenchange', onFullscreenChange);

    // Jaga layar tetap menyala selama acara (hanya jalan di HTTPS atau localhost).
    if (navigator.wakeLock) { navigator.wakeLock.request('screen').catch(function () { /* diabaikan */ }); }

    await Promise.all([loadQr(), loadAttendance()]);

    let seconds = 0;
    const timer = setInterval(function () {
      if (document.getElementById('display-root') !== root) { clearInterval(timer); return; }
      seconds += 1;
      const left = Math.max(0, Math.ceil((state.deadline - Date.now()) / 1000));
      secondsEl.textContent = 'Kode berganti dalam ' + left + ' detik';
      bar.style.width = Math.min(100, left / state.rotates * 100) + '%';
      const jobs = [];
      if (left === 0) { jobs.push(loadQr()); }
      if (seconds % POLL_SECONDS === 0) { jobs.push(loadAttendance()); }
      Promise.all(jobs).catch(function (error) {
        clearInterval(timer);
        RB.handleError(error);
      });
    }, 1000);
  }

  RB.addRoute(/^#\/bookings\/(\d+)\/display$/, renderDisplay);
})();