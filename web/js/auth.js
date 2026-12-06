/* Екран входу та реєстрації (FR-001, FR-002). */
import { api, session } from './api.js';
import { el, field, input } from './ui.js';

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function renderAuth(root, { onLogin, notice }) {
  let mode = 'login';
  const card = el('div', { class: 'auth-card' });
  root.replaceChildren(card);

  function draw() {
    const err = el('div', { class: 'form-error', role: 'alert' });
    const submit = el('button', { type: 'submit', class: 'btn btn-primary', text: mode === 'login' ? 'Увійти' : 'Створити обліковий запис' });
    const form = el('form', { novalidate: true });
    if (mode === 'register') form.append(field('Ім’я', input('name', { autocomplete: 'name', maxlength: 100 })));
    form.append(
      field('E-mail', input('email', { type: 'email', autocomplete: 'email' })),
      field('Пароль', input('password', { type: 'password', autocomplete: mode === 'login' ? 'current-password' : 'new-password' }),
        mode === 'register' ? 'Мінімум 8 символів, літери та цифри' : undefined),
      err, submit);

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      err.textContent = '';
      const f = form.elements;
      const email = f.email.value.trim();
      const password = f.password.value;
      if (!EMAIL_RE.test(email)) { err.textContent = 'Введіть коректну e-mail адресу'; return; }
      if (!password) { err.textContent = 'Введіть пароль'; return; }
      if (mode === 'register') {
        if (!f.name.value.trim()) { err.textContent = 'Введіть ім’я'; return; }
        if (password.length < 8 || !/\d/.test(password) || !/\p{L}/u.test(password)) {
          err.textContent = 'Пароль: мінімум 8 символів, літери та цифри'; return;
        }
      }
      submit.disabled = true;
      try {
        if (mode === 'register') await api.post('/api/auth/register', { name: f.name.value, email, password });
        const { token } = await api.post('/api/auth/login', { email, password });
        session.set(token);
        onLogin();
      } catch (ex) {
        err.textContent = ex.message;
      } finally {
        submit.disabled = false;
      }
    });

    const tab = (m, label) => el('button', { type: 'button', class: 'btn', role: 'tab', 'aria-selected': String(mode === m),
      text: label, onclick: () => { mode = m; draw(); } });
    card.replaceChildren(
      el('h1', { text: 'Особисті фінанси' }),
      notice ? el('div', { class: 'auth-notice', role: 'status', text: notice }) : null,
      el('div', { class: 'tabs', role: 'tablist' }, tab('login', 'Вхід'), tab('register', 'Реєстрація')),
      form);
    form.querySelector('input')?.focus();
    notice = null;
  }
  draw();
}
