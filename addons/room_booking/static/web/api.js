(function () {
  'use strict';

  class ApiError extends Error {
    constructor(status, code, message) {
      super(message);
      this.status = status;
      this.code = code;
    }
  }

  async function request(method, path, options) {
    options = options || {};
    let url = '/api/v1' + path;
    if (options.params) {
      const query = new URLSearchParams();
      Object.entries(options.params).forEach(function (entry) {
        if (entry[1] !== undefined && entry[1] !== null && entry[1] !== '') {
          query.append(entry[0], entry[1]);
        }
      });
      const text = query.toString();
      if (text) { url += '?' + text; }
    }
    const init = { method: method, credentials: 'same-origin', headers: {} };
    if (method !== 'GET') {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(options.body || {});
    }

    let response;
    try {
      response = await fetch(url, init);
    } catch (error) {
      throw new ApiError(0, 'network_error', 'Tidak dapat terhubung ke server. Periksa koneksi Anda.');
    }
    let payload = null;
    try { payload = await response.json(); } catch (error) { /* bukan JSON */ }

    if (!response.ok || !payload || payload.ok === false) {
      const info = (payload && payload.error) || {};
      throw new ApiError(response.status, info.code || 'server_error',
        info.message || 'Terjadi kesalahan pada server.');
    }
    return payload.data;
  }

  const RB = window.RB = window.RB || {};
  RB.ApiError = ApiError;
  RB.api = {
    get: function (path, params) { return request('GET', path, { params: params }); },
    post: function (path, body) { return request('POST', path, { body: body }); },
    del: function (path) { return request('DELETE', path); },
  };
})();