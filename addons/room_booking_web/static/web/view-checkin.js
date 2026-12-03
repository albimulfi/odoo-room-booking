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

  // Ingat halaman check-in ini, lalu ke halaman masuk; setelah masuk peserta kembali ke sini.
  function goToLogin() {
    try { sessionStorage.setItem('rb_next', location.hash); } catch (error) { /* tanpa penyimpanan: ke beranda */ }
    RB.go('#/login');
  }

    const wait = function (ms) { return new Promise(function (resolve) { setTimeout(resolve, ms); }); };

  // Dua peserta yang mencatat hadir bersamaan bisa saling mendahului; satu kali coba ulang biasanya cukup.
  async function submitCheckin(code, location) {
    const path = '/checkin/' + encodeURIComponent(code);
    try {
      return await RB.api.post(path, location);
    } catch (error) {
      if (error.code !== 'busy') { throw error; }
      await wait(700);
      return RB.api.post(path, location);
    }
  }

    // Ambil lokasi perangkat. Hanya dipanggil bila ruangan memeriksa lokasi.
  function locate() {
    return new Promise(function (resolve, reject) {
      if (!navigator.geolocation) {
        reject(new Error('Browser ini tidak mendukung lokasi. Gunakan browser lain, ' +
          'atau minta pemohon mencatat kehadiran Anda secara manual.'));
        return;
      }
      navigator.geolocation.getCurrentPosition(function (position) {
        resolve({
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
          accuracy: position.coords.accuracy,
        });
      }, function (error) {
        reject(new Error(error.code === 1
          ? 'Izin lokasi ditolak. Izinkan lokasi untuk situs ini di pengaturan browser, lalu coba lagi.'
          : 'Lokasi Anda belum bisa ditentukan. Nyalakan GPS atau pindah ke tempat terbuka, lalu coba lagi.'));
      }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 });
    });
  }

  function loginHtml() {
    return '<section class="card"><h1>Masuk untuk check-in</h1>' +
      '<p>Check-in memakai akun kampus Anda, supaya nama dan NIM / NIP tercatat otomatis.</p>' +
      '<div class="actions"><button class="btn primary" type="button" id="checkin-login">Masuk</button></div>' +
      '</section>';
  }

    function confirmHtml(you, geoRequired) {
    if (!you.identifier) {
      return '<p class="warn">Akun Anda belum memiliki NIM / NIP, jadi kehadiran belum bisa dicatat. ' +
        'Hubungi Admin Fasilitas, atau minta pemohon mencatat kehadiran Anda secara manual.</p>';
    }
    if (geoRequired && !window.isSecureContext) {
      return '<p class="warn">Check-in di ruangan ini memeriksa lokasi, yang hanya bisa dipakai lewat ' +
        'sambungan aman (HTTPS). Hubungi Admin Fasilitas, atau minta pemohon mencatat kehadiran Anda secara manual.</p>';
    }
    return '<p>Anda akan tercatat sebagai <strong>' + esc(you.name) + '</strong> (' + esc(you.identifier) + ').</p>' +
      (geoRequired
        ? '<p class="muted small">Ruangan ini memeriksa lokasi Anda saat check-in. ' +
          'Lokasi hanya dipakai untuk mengukur jarak ke ruangan dan tidak disimpan.</p>'
        : '') +
      '<div class="actions"><button class="btn primary" type="button" id="checkin-button">Saya hadir</button></div>' +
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
    const code = match[1];
    if (!RB.state.user) {
      RB.setView(loginHtml());
      document.getElementById('checkin-login').addEventListener('click', goToLogin);
      return;
    }
    let info;
    try {
      info = await RB.api.get('/checkin/' + encodeURIComponent(code));
    } catch (error) {
      if (error.status === 401) {
        RB.state.user = null;
        goToLogin();
        return;
      }
      if (error.status === 404) {
        RB.setView('<section class="card"><h1>Kode tidak berlaku</h1>' +
          '<p>Kode check-in ini tidak berlaku atau sudah kedaluwarsa. ' +
          'Pindai QR yang sedang tampil di layar pemohon.</p></section>');
        return;
      }
      throw error;
    }
    const open = info.status === 'open';
    RB.setView('<section class="card"><h1>Check-in peserta</h1>' + summaryHtml(info) +
      (open ? confirmHtml(info.you, info.geo_required) : '<p class="warn">' + esc(MESSAGES[info.status] || MESSAGES.unavailable) + '</p>') +
      '</section>');
    const button = document.getElementById('checkin-button');
    if (!open || !button) { return; }

    const errorEl = document.getElementById('checkin-error');
    button.addEventListener('click', async function () {
      errorEl.hidden = true;
      button.disabled = true;
      try {
        let location = {};
        if (info.geo_required) {
          button.textContent = 'Mencari lokasi…';
          location = await locate();
        }
        const result = await submitCheckin(code, location);
        showDone(info, result);
      } catch (error) {
        if (error.status === 401) {
          RB.state.user = null;
          goToLogin();
          return;
        }
        button.textContent = 'Saya hadir';
        button.disabled = false;
        errorEl.textContent = error.message;
        errorEl.hidden = false;
      }
    });
  }

  RB.addRoute(/^#\/checkin\/([\w-]+)$/, renderCheckin, { open: true });
})();