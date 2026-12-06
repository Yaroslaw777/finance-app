/* Статистика, графіки та експорт звітів (FR-017 – FR-021).
   Графіки малюються власним SVG-кодом без зовнішніх бібліотек (працює офлайн). */
import { api, download } from './api.js';
import { el, errorBox, field, fmtDate, input, money, monthRange, qs, select, svg, toast } from './ui.js';

const PALETTE = ['#0b5cad', '#c2410c', '#047857', '#7e22ce', '#b45309', '#0e7490', '#be123c', '#4d7c0f'];
const state = { start: null, end: null, step: 'day' };

/* Підписи періодів: день РРРР-ММ-ДД, тиждень РРРР-Wнн, місяць РРРР-ММ. */
function bucketLabel(b, short = false) {
  if (/^\d{4}-\d{2}-\d{2}$/.test(b)) return short ? fmtDate(b).slice(0, 5) : fmtDate(b);
  const w = /^(\d{4})-W(\d+)$/.exec(b);
  if (w) return short ? `т.${Number(w[2])}` : `тиждень ${Number(w[2])}, ${w[1]}`;
  const m = /^(\d{4})-(\d{2})$/.exec(b);
  return m ? `${m[2]}.${m[1]}` : b;
}

/* Кругова діаграма витрат за категоріями (FR-018). */
function pieChart(items) {
  const total = items.reduce((s, i) => s + Number(i.total), 0);
  const R = 90, C = 100;
  const root = svg('svg', { viewBox: '0 0 200 200', role: 'img', 'aria-label': 'Кругова діаграма витрат за категоріями' });
  if (items.length === 1) root.append(svg('circle', { cx: C, cy: C, r: R, fill: PALETTE[0] }, svg('title', {}, `${items[0].name}: 100%`)));
  else {
    let angle = -Math.PI / 2;
    items.forEach((it, i) => {
      const frac = Number(it.total) / total, next = angle + frac * 2 * Math.PI;
      const [x1, y1, x2, y2] = [C + R * Math.cos(angle), C + R * Math.sin(angle), C + R * Math.cos(next), C + R * Math.sin(next)];
      root.append(svg('path', { d: `M${C},${C} L${x1},${y1} A${R},${R} 0 ${frac > 0.5 ? 1 : 0} 1 ${x2},${y2} Z`, fill: PALETTE[i % PALETTE.length], stroke: '#fff', 'stroke-width': 1 },
        svg('title', {}, `${it.name}: ${money(it.total)} (${it.share}%)`)));
      angle = next;
    });
  }
  const legend = el('ul', { class: 'legend' }, items.map((it, i) => el('li', {},
    (() => { const d = el('span', { class: 'dot' }); d.style.background = PALETTE[i % PALETTE.length]; return d; })(),
    el('span', { class: 'grow', text: it.name }), el('strong', { text: money(it.total) }), el('span', { class: 'muted', text: ` ${it.share}%` }))));
  return el('div', {}, el('div', { class: 'chart-box pie' }, root), legend);
}

/* Стовпчикова діаграма динаміки доходів і витрат (FR-019). */
function barChart(items) {
  const W = 640, H = 280, L = 62, R = 10, T = 12, B = 44;
  const max = Math.max(1, ...items.flatMap(i => [Number(i.income), Number(i.expense)]));
  const nice = Math.pow(10, Math.floor(Math.log10(max))), top = Math.ceil(max / nice) * nice;
  const root = svg('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Динаміка доходів і витрат' });
  for (let g = 0; g <= 4; g++) {
    const y = T + (H - T - B) * (1 - g / 4);
    root.append(svg('line', { x1: L, x2: W - R, y1: y, y2: y, stroke: '#d5dbe3' }),
      svg('text', { x: L - 6, y: y + 4, 'text-anchor': 'end', 'font-size': 11, fill: '#4b5563' }, Math.round(top * g / 4).toLocaleString('uk-UA')));
  }
  const slot = (W - L - R) / items.length, bw = Math.min(22, slot / 2.6);
  const every = Math.ceil(items.length / 12);
  items.forEach((it, i) => {
    const cx = L + slot * (i + 0.5);
    [['income', '#067647', -bw], ['expense', '#b42318', 0]].forEach(([k, color, dx]) => {
      const h = (H - T - B) * Number(it[k]) / top;
      root.append(svg('rect', { x: cx + dx, y: H - B - h, width: bw, height: Math.max(h, 0), fill: color },
        svg('title', {}, `${bucketLabel(it.bucket)}: ${k === 'income' ? 'доходи' : 'витрати'} ${money(it[k])}`)));
    });
    if (i % every === 0) root.append(svg('text', { x: cx, y: H - B + 16, 'text-anchor': 'middle', 'font-size': 11, fill: '#4b5563' }, bucketLabel(it.bucket, true)));
  });
  const key = (color, label) => el('span', {}, (() => { const d = el('span', { class: 'dot' }); d.style.background = color; d.style.marginRight = '6px'; return d; })(), label);
  return el('div', {}, el('div', { class: 'chart-box' }, root),
    el('p', { class: 'muted' }, key('#067647', 'Доходи'), '   ', key('#b42318', 'Витрати')),
    el('details', {}, el('summary', { text: 'Дані таблицею' }), el('table', { class: 'data' },
      el('thead', {}, el('tr', {}, el('th', { text: 'Період' }), el('th', { class: 'num', text: 'Доходи' }), el('th', { class: 'num', text: 'Витрати' }))),
      el('tbody', {}, items.map(i => el('tr', {}, el('td', { text: bucketLabel(i.bucket) }), el('td', { class: 'num', text: money(i.income) }), el('td', { class: 'num', text: money(i.expense) })))))));
}

export async function render(container) {
  if (!state.start) [state.start, state.end] = monthRange();
  const result = el('div', { 'aria-live': 'polite' });
  const form = el('form', { class: 'card', novalidate: true });
  form.append(el('div', { class: 'row' },
    field('Початок періоду', input('start', { type: 'date', value: state.start })),
    field('Кінець періоду', input('end', { type: 'date', value: state.end })),
    field('Крок динаміки', select('step', [{ value: 'day', label: 'За днями' }, { value: 'week', label: 'За тижнями' }, { value: 'month', label: 'За місяцями' }], state.step))),
    el('div', { class: 'actions' },
      el('button', { type: 'button', class: 'btn', text: 'Завантажити CSV', onclick: () => exportReport('csv') }),
      el('button', { type: 'button', class: 'btn', text: 'Завантажити PDF', onclick: () => exportReport('pdf') }),
      el('button', { type: 'submit', class: 'btn btn-primary', text: 'Показати' })));

  const read = () => { const f = form.elements; Object.assign(state, { start: f.start.value, end: f.end.value, step: f.step.value }); };
  async function exportReport(format) {
    read();
    try { await download(`/api/reports/export?${qs({ start: state.start, end: state.end, format })}`, `report.${format}`); toast('Звіт сформовано', 'success'); }
    catch (e) { toast(e.message, 'error'); }
  }
  form.addEventListener('submit', (e) => { e.preventDefault(); read(); load(); });

  async function load() {
    result.replaceChildren(el('div', { class: 'loading', text: 'Завантаження…' }));
    try {
      const q = qs({ start: state.start, end: state.end });
      const [sum, pie, dyn] = await Promise.all([api.get('/api/stats/summary?' + q), api.get('/api/stats/expenses-by-category?' + q), api.get(`/api/stats/dynamics?${q}&step=${state.step}`)]);
      const stat = (label, value, cls = '') => el('div', { class: 'card' }, el('div', { class: 'stat-label', text: label }), el('div', { class: 'stat-value ' + cls, text: money(value) }));
      result.replaceChildren(
        el('div', { class: 'grid' }, stat('Доходи', sum.income, 'income'), stat('Витрати', sum.expense, 'expense'),
          stat('Різниця', sum.net, Number(sum.net) < 0 ? 'expense' : 'income'), stat('Середні витрати на день', sum.avg_daily_expense)),
        el('div', { class: 'grid-2' },
          el('div', { class: 'card' }, el('h2', { text: 'Витрати за категоріями' }),
            pie.items.length ? pieChart(pie.items) : el('p', { class: 'muted', text: 'Немає витрат за цей період.' })),
          el('div', { class: 'card' }, el('h2', { text: 'Топ-5 категорій витрат' }),
            sum.top_expense_categories.length ? el('ol', {}, sum.top_expense_categories.map(c => el('li', {}, `${c.name} — `, el('strong', { text: money(c.total) }))))
              : el('p', { class: 'muted', text: 'Немає даних.' }))),
        el('div', { class: 'card' }, el('h2', { text: 'Динаміка доходів і витрат' }),
          dyn.items.length ? barChart(dyn.items) : el('p', { class: 'muted', text: 'Немає даних за цей період.' })));
    } catch (e) { result.replaceChildren(errorBox(e)); }
  }

  container.replaceChildren(el('h1', { text: 'Статистика та звіти' }), form, result);
  await load();
}
