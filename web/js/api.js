/* Клієнт REST API: токен, помилки, завантаження файлів. */

const KEY = 'fin_token';

export class ApiError extends Error {
  constructor(message, code, status) { super(message); this.code = code; this.status = status; }
}

export const session = {
  get token() { return sessionStorage.getItem(KEY); },   // токен живе, поки відкрита вкладка
  set(token) { sessionStorage.setItem(KEY, token); },
  clear() { sessionStorage.removeItem(KEY); },
};

async function request(method, url, body, { raw = false } = {}) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (session.token) headers['Authorization'] = 'Bearer ' + session.token;
  let resp;
  try {
    resp = await fetch(url, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  } catch {
    throw new ApiError('Немає зв’язку із сервером. Перевірте, чи запущено сервер.', 'network', 0);
  }
  if (raw && resp.ok) return resp;
  let data = null;
  try { data = await resp.json(); } catch { /* тіло не JSON */ }
  if (!resp.ok) {
    const err = (data && data.error) || {};
    // 401 на захищених маршрутах = завершена сесія (тайм-аут 30 хв, вихід)
    if (resp.status === 401 && session.token && !url.startsWith('/api/auth/login')) {
      session.clear();
      window.dispatchEvent(new CustomEvent('session-expired'));
    }
    throw new ApiError(err.message || `Помилка запиту (${resp.status})`, err.code || 'error', resp.status);
  }
  return data;
}

export const api = {
  get: (url) => request('GET', url),
  post: (url, body = {}) => request('POST', url, body),
  put: (url, body = {}) => request('PUT', url, body),
  patch: (url, body = {}) => request('PATCH', url, body),
  del: (url) => request('DELETE', url),
};

/* Завантаження файлу (звіт CSV/PDF) з передачею токена. */
export async function download(url, fallbackName) {
  const resp = await request('GET', url, undefined, { raw: true });
  const blob = await resp.blob();
  const match = /filename=([^;]+)/.exec(resp.headers.get('Content-Disposition') || '');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = match ? match[1].trim() : fallbackName;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
