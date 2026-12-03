(function () {
  'use strict';

  const RB = window.RB;

  function renderLogin() {
    RB.setView(
      '<section class="card auth">' +
      '<h1>RuangIn</h1>' +
      '<p class="muted">Masuk dengan akun kampus Anda.</p>' +
      '<form id="login-form" novalidate>' +
      '<label>Email / login<input name="login" autocomplete="username" required></label>' +
      '<label>Kata sandi<input name="password" type="password" autocomplete="current-password" required></label>' +
      '<p class="error" id="login-error" role="alert" hidden></p>' +
      '<button class="btn primary" type="submit">Masuk</button>' +
      '</form></section>');

    const form = document.getElementById('login-form');
    const errorEl = document.getElementById('login-error');
    form.elements.login.focus();
    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      const button = form.querySelector('button');
      errorEl.hidden = true;
      button.disabled = true;
      try {
        RB.state.user = await RB.api.post('/auth/login', {
          login: form.elements.login.value.trim(),
          password: form.elements.password.value,
        });
        // Peserta yang datang dari tautan check-in kembali ke halaman itu, bukan ke beranda.
        let next = null;
        try {
          next = sessionStorage.getItem('rb_next');
          sessionStorage.removeItem('rb_next');
        } catch (storageError) { next = null; }
        RB.go(next && /^#\/checkin\/[\w-]+$/.test(next) ? next : '#/');
      } catch (error) {
        errorEl.textContent = error.message;
        errorEl.hidden = false;
      } finally {
        button.disabled = false;
      }
    });
  }

  function upcomingItem(booking) {
    return '<li><a href="#/bookings/' + booking.id + '">' + RB.esc(booking.purpose) + '</a>' +
      '<span class="muted"> · ' + RB.esc(booking.room.name) + ' · ' +
      RB.esc(RB.dateLabel(RB.isoDate(booking.start))) + ', ' + RB.esc(RB.isoTime(booking.start)) +
      '</span></li>';
  }

  async function loadUpcoming() {
    const box = document.getElementById('upcoming');
    if (!box) { return; }
    const today = RB.today();
    let approved;
    let waiting;
    try {
      const results = await Promise.all([
        RB.api.get('/bookings', {
          state: 'approved',
          date_from: today + 'T00:00',
          date_to: RB.addDays(today, 8) + 'T00:00',
          limit: 20,
        }),
        RB.api.get('/bookings', { state: 'submitted', limit: 1 }),
      ]);
      approved = results[0];
      waiting = results[1];
    } catch (error) {
      if (error.status === 401) { throw error; }
      box.innerHTML = '<h2>Kegiatan 7 hari ke depan</h2><p class="error">' + RB.esc(error.message) + '</p>';
      return;
    }
    const items = approved.items.slice().sort(function (a, b) {
      return a.start < b.start ? -1 : 1;
    }).slice(0, 5);
    box.innerHTML = '<h2>Kegiatan 7 hari ke depan</h2>' +
      (items.length
        ? '<ul class="upcoming">' + items.map(upcomingItem).join('') + '</ul>'
        : '<p class="muted">Tidak ada booking disetujui dalam 7 hari ke depan.</p>') +
      (waiting.total
        ? '<p class="muted">' + waiting.total + ' booking menunggu persetujuan. ' +
          '<a href="#/bookings?state=submitted">Lihat</a></p>'
        : '');
  }

  async function renderHome() {
    const user = RB.state.user;
    const detail = [user.campus_role_label, user.campus_number].filter(Boolean).map(RB.esc).join(' · ');
    RB.setView(
      '<section class="card"><h1>Halo, ' + RB.esc(user.name) + '</h1>' +
      '<p class="muted">' + (detail || 'Pengguna') + '</p></section>' +
      '<section class="card" id="upcoming"><p class="muted">Memuat jadwal…</p></section>' +
      '<section class="grid">' +
      '<a class="card tile" href="#/rooms"><h2>Cari Ruangan</h2>' +
      '<p class="muted">Lihat ruangan kosong dan buat booking.</p></a>' +
      '<a class="card tile" href="#/bookings"><h2>Booking Saya</h2>' +
      '<p class="muted">Pantau status, check-in, dan kehadiran peserta.</p></a>' +
      '</section>');
    await loadUpcoming();
  }

  RB.addRoute(/^#\/login$/, renderLogin, { public: true });
  RB.addRoute(/^#\/?$/, renderHome);

  document.addEventListener('click', async function (event) {
    const button = event.target.closest('[data-action="logout"]');
    if (!button) { return; }
    try {
      await RB.api.post('/auth/logout', {});
    } catch (error) { /* tetap keluar di sisi tampilan */ }
    RB.state.user = null;
    RB.go('#/login');
  });
})();