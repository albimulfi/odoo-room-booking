(function () {
  'use strict';

  const RB = window.RB;

  function renderLogin() {
    RB.setView(
      '<section class="card auth">' +
      '<h1>Reservasi Ruangan Kampus</h1>' +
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
        RB.go('#/');
      } catch (error) {
        errorEl.textContent = error.message;
        errorEl.hidden = false;
      } finally {
        button.disabled = false;
      }
    });
  }

  function renderHome() {
    const user = RB.state.user;
    const detail = [user.campus_role_label, user.campus_number].filter(Boolean).map(RB.esc).join(' · ');
    RB.setView(
      '<section class="card"><h1>Halo, ' + RB.esc(user.name) + '</h1>' +
      '<p class="muted">' + (detail || 'Pengguna') + '</p></section>' +
      '<section class="grid">' +
      '<a class="card tile" href="#/rooms"><h2>Cari Ruangan</h2>' +
      '<p class="muted">Lihat ruangan kosong dan buat booking.</p></a>' +
      '<a class="card tile" href="#/bookings"><h2>Booking Saya</h2>' +
      '<p class="muted">Pantau status, check-in, dan kehadiran peserta.</p></a>' +
      '</section>');
  }

  function renderSoon(title) {
    return function () {
      RB.setView('<section class="card"><h1>' + RB.esc(title) + '</h1>' +
        '<p class="muted">Halaman ini sedang disiapkan.</p></section>');
    };
  }

  RB.addRoute(/^#\/login$/, renderLogin, { public: true });
  RB.addRoute(/^#\/?$/, renderHome);
  // Penampung sementara; akan digantikan oleh view-rooms.js dan view-bookings.js
  RB.addRoute(/^#\/rooms$/, renderSoon('Cari Ruangan'));
  RB.addRoute(/^#\/bookings$/, renderSoon('Booking Saya'));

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