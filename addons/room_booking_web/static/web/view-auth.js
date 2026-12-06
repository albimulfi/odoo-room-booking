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

  RB.addRoute(/^#\/login$/, renderLogin, { public: true });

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