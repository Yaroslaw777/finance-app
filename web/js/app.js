/* Точка входу веб-клієнта: маршрутизація за #hash, сесія, вихід. */
import { api, session } from './api.js';
import { renderAuth } from './auth.js';
import { el, errorBox } from './ui.js';
import * as dashboard from './dashboard.js';
import * as accounts from './accounts.js';
import * as transactions from './transactions.js';
import * as budgets from './budgets.js';
import * as stats from './stats.js';
import * as categories from './categories.js';

const ROUTES = {
  '/': ['Огляд', dashboard], '/accounts': ['Рахунки', accounts], '/transactions': ['Операції', transactions],
  '/budgets': ['Бюджети', budgets], '/stats': ['Статистика', stats], '/categories': ['Категорії', categories],
};
const $auth = document.getElementById('auth');
const $app = document.getElementById('app');
const $view = document.getElementById('view');
let navId = 0;

function showAuth(notice) {
  $app.hidden = true;
  $auth.hidden = false;
  renderAuth($auth, { notice, onLogin: () => { location.hash = '#/'; showApp(); } });
}

function showApp() {
  $auth.hidden = true;
  $app.hidden = false;
  navigate();
}

async function navigate() {
  if (!session.token) return showAuth();
  const path = location.hash.replace(/^#/, '') || '/';
  const [title, page] = ROUTES[path] || ROUTES['/'];
  document.querySelectorAll('#nav a').forEach(a => {
    if (a.dataset.route === (ROUTES[path] ? path : '/')) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
  document.title = `${title} — Особисті фінанси`;
  const id = ++navId;
  // Контейнер сторінки залишається в документі: сторінка сама перемальовує його після змін.
  // Якщо користувач уже перейшов деінде, старий контейнер від'єднано від DOM — пізні оновлення нешкідливі.
  const box = el('div');
  box.append(el('div', { class: 'loading', text: 'Завантаження…' }));
  $view.replaceChildren(box);
  try {
    await page.render(box);
  } catch (e) {
    if (id === navId && e.status !== 401) box.replaceChildren(errorBox(e, navigate));
    return;
  }
  if (id === navId) $view.focus({ preventScroll: true });
}

window.addEventListener('hashchange', navigate);
window.addEventListener('session-expired', () => showAuth('Сесію завершено через неактивність. Увійдіть знову.'));
document.getElementById('logout').addEventListener('click', async () => {
  try { await api.post('/api/auth/logout'); } catch { /* токен уже недійсний */ }
  session.clear();
  location.hash = '#/';
  showAuth();
});

if (session.token) showApp(); else showAuth();
