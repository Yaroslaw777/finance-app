/* Спільні елементи інтерфейсу: побудова DOM, діалоги, форматування.
   Усі тексти вставляються через textContent — захист від XSS. */

export function el(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'text') node.textContent = v;
    else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2).toLowerCase(), v);
    else if (v === true) node.setAttribute(k, '');
    else node.setAttribute(k, v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    node.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return node;
}

/* Безпечна заміна вмісту: порожні значення (null/false) пропускаються.
   Нативний replaceChildren(null) вставив би текст «null». */
export function setChildren(parent, ...kids) {
  parent.replaceChildren(...kids.flat().filter(k => k !== null && k !== undefined && k !== false));
}

const SVG_NS = 'http://www.w3.org/2000/svg';
export function svg(tag, attrs = {}, ...kids) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  for (const kid of kids.flat()) if (kid) node.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  return node;
}

/* ---------- форматування ---------- */
export function money(value) {
  const n = Number(value);
  return n.toLocaleString('uk-UA', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' ₴';
}
export function fmtDate(iso) {            // РРРР-ММ-ДД -> ДД.ММ.РРРР (SRS 8.3)
  const [y, m, d] = String(iso).slice(0, 10).split('-');
  return `${d}.${m}.${y}`;
}
export function fmtDateTime(iso) {
  return `${fmtDate(iso)} ${String(iso).slice(11, 16)}`;
}
export const pad = (n) => String(n).padStart(2, '0');
export function isoDate(d) { return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; }
export const todayISO = () => isoDate(new Date());
export function monthRange(date = new Date()) {
  const first = new Date(date.getFullYear(), date.getMonth(), 1);
  const last = new Date(date.getFullYear(), date.getMonth() + 1, 0);
  return [isoDate(first), isoDate(last)];
}
export function normAmount(text) {          // "1 250,5" -> "1250.5"
  return String(text || '').replace(/\s/g, '').replace(',', '.');
}
export function qs(params) {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== '') p.set(k, v);
  return p.toString();
}
export function newUuid() {
  if (globalThis.crypto?.randomUUID) return crypto.randomUUID();
  return 'id-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
}
export const ACCOUNT_TYPES = { cash: 'Готівка', card: 'Банківська картка', savings: 'Заощадження', other: 'Інше' };

/* ---------- поля форм ---------- */
let uid = 0;
export function field(label, control, hint) {
  const id = 'f' + (++uid);
  control.id = id;
  return el('div', { class: 'field' }, el('label', { for: id, text: label }), control,
    hint ? el('small', { class: 'hint', text: hint }) : null);
}
export function input(name, opts = {}) {
  return el('input', { name, type: opts.type || 'text', value: opts.value ?? undefined, placeholder: opts.placeholder,
    inputmode: opts.inputmode, maxlength: opts.maxlength, autocomplete: opts.autocomplete || 'off',
    required: opts.required, min: opts.min, max: opts.max, autofocus: opts.autofocus });
}
export function select(name, options, value) {
  const s = el('select', { name });
  fillSelect(s, options, value);
  return s;
}
export function fillSelect(s, options, value) {
  s.replaceChildren(...options.map(o => el('option', { value: o.value, text: o.label })));
  if (value !== undefined && value !== null) s.value = String(value);
}

/* ---------- діалоги ---------- */
export function openForm({ title, build, submit, submitLabel = 'Зберегти', danger = false }) {
  return new Promise((resolve) => {
    let result = false;
    const dlg = el('dialog', { class: 'modal' });
    const form = el('form', { novalidate: true });
    const err = el('div', { class: 'form-error', role: 'alert' });
    const cancel = el('button', { type: 'button', class: 'btn', text: 'Скасувати', onclick: () => dlg.close() });
    const ok = el('button', { type: 'submit', class: 'btn ' + (danger ? 'btn-danger' : 'btn-primary'), text: submitLabel });
    form.append(el('h2', { text: title }));
    build(form);
    form.append(err, el('div', { class: 'actions' }, cancel, ok));
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      err.textContent = '';
      ok.disabled = true;
      try {
        const r = await submit(form);
        result = r === undefined ? true : r;
        dlg.close();
      } catch (ex) {
        err.textContent = ex.message || 'Сталася помилка';
      } finally {
        ok.disabled = false;
      }
    });
    dlg.append(form);
    dlg.addEventListener('close', () => { dlg.remove(); resolve(result); });
    document.body.append(dlg);
    dlg.showModal();
    (form.querySelector('[autofocus]') || form.querySelector('input:not([type=radio]), select'))?.focus();
  });
}

export function confirmDialog(message, { okLabel = 'Так', danger = false, title = 'Підтвердження' } = {}) {
  return openForm({ title, submitLabel: okLabel, danger,
    build: (form) => form.append(el('p', { text: message })), submit: async () => true });
}

/* ---------- повідомлення ---------- */
export function toast(message, kind = 'info') {
  const box = document.getElementById('toasts');
  const t = el('div', { class: 'toast ' + kind, text: message });
  box.append(t);
  while (box.children.length > 3) box.firstElementChild.remove();   // не засмічуємо екран
  setTimeout(() => t.remove(), kind === 'error' ? 6000 : 3500);
}
export function emptyState(text, buttonLabel, onClick) {
  return el('div', { class: 'empty' }, el('p', { text }),
    buttonLabel ? el('button', { class: 'btn btn-primary', type: 'button', text: buttonLabel, onclick: onClick }) : null);
}
export function errorBox(e, retry) {
  return el('div', { class: 'error-box', role: 'alert' }, el('p', { text: e.message || 'Не вдалося завантажити дані' }),
    retry ? el('button', { class: 'btn', type: 'button', text: 'Спробувати ще раз', onclick: retry }) : null);
}
