/* Сторінка «Рахунки»: керування рахунками та внутрішні перекази (FR-004 – FR-006, FR-013). */
import { api } from './api.js';
import { ACCOUNT_TYPES, confirmDialog, el, emptyState, field, fmtDate, input, money, newUuid, normAmount,
  openForm, select, setChildren, todayISO, toast } from './ui.js';

const typeOptions = Object.entries(ACCOUNT_TYPES).map(([value, label]) => ({ value, label }));

export async function openAccountForm({ acc, onDone }) {
  const done = await openForm({
    title: acc ? 'Редагування рахунку' : 'Новий рахунок',
    build: (form) => {
      form.append(field('Назва', input('name', { value: acc?.name, maxlength: 100, autofocus: true })),
        field('Тип рахунку', select('type', typeOptions, acc?.type || 'card')));
      if (!acc) form.append(field('Початковий залишок, ₴', input('initial', { value: '0', inputmode: 'decimal' }),
        'Може бути 0. Від’ємним залишок не буває.'));
    },
    submit: async (form) => {
      const f = form.elements;
      if (!f.name.value.trim()) throw new Error('Введіть назву рахунку');
      if (acc) await api.patch(`/api/accounts/${acc.id}`, { name: f.name.value, type: f.type.value });
      else await api.post('/api/accounts', { name: f.name.value, type: f.type.value, initial_balance: normAmount(f.initial.value) || '0' });
    },
  });
  if (done) { toast(acc ? 'Рахунок оновлено' : 'Рахунок створено', 'success'); onDone?.(); }
}

/* Форма переказу між рахунками (створення та редагування). */
export async function openTransferForm({ tr, accounts, onDone }) {
  const usable = accounts.filter(a => a.status === 'active' || (tr && (a.id === tr.from_account_id || a.id === tr.to_account_id)));
  if (usable.length < 2) { toast('Для переказу потрібно щонайменше два активні рахунки', 'error'); return; }
  const opts = usable.map(a => ({ value: a.id, label: `${a.name} (${money(a.current_balance)})${a.status !== 'active' ? ' — архів' : ''}` }));
  const done = await openForm({
    title: tr ? 'Редагування переказу' : 'Переказ між рахунками',
    build: (form) => form.append(
      field('З рахунку', select('from', opts, tr?.from_account_id ?? opts[0].value)),
      field('На рахунок', select('to', opts, tr?.to_account_id ?? opts[1].value)),
      field('Сума, ₴', input('amount', { value: tr?.amount, inputmode: 'decimal', autofocus: true })),
      field('Дата', input('date', { type: 'date', value: tr?.date || todayISO() })),
      field('Коментар', input('comment', { value: tr?.comment, maxlength: 255 }))),
    submit: async (form) => {
      const f = form.elements;
      if (f.from.value === f.to.value) throw new Error('Рахунок-джерело і отримувач мають бути різними');
      const body = { from_account_id: Number(f.from.value), to_account_id: Number(f.to.value),
        amount: normAmount(f.amount.value), date: f.date.value, comment: f.comment.value };
      if (!body.amount) throw new Error('Введіть суму переказу');
      if (tr) await api.put(`/api/transfers/${tr.id}`, body); else await api.post('/api/transfers', body);
    },
  });
  if (done) { toast(tr ? 'Переказ оновлено' : 'Переказ виконано', 'success'); onDone?.(); }
}

export async function render(container) {
  const [{ accounts, total_active }, { transfers }] = await Promise.all([api.get('/api/accounts'), api.get('/api/transfers')]);
  const reload = () => render(container).catch(e => toast(e.message, 'error'));
  const names = Object.fromEntries(accounts.map(a => [a.id, a.name]));
  const active = accounts.filter(a => a.status === 'active');
  const archived = accounts.filter(a => a.status !== 'active');

  const guard = async (fn, okMsg) => {
    try { await fn(); if (okMsg) toast(okMsg, 'success'); reload(); } catch (e) { toast(e.message, 'error'); }
  };

  function card(a) {
    const isArchived = a.status !== 'active';
    return el('div', { class: 'card' + (isArchived ? ' archived' : '') },
      el('div', { class: 'acc-head' },
        el('div', {}, el('h3', { text: a.name }), el('span', { class: 'badge', text: ACCOUNT_TYPES[a.type] || a.type }),
          isArchived ? el('span', { class: 'badge', text: ' архів' }) : null),
        el('div', { class: 'acc-balance ' + (Number(a.current_balance) < 0 ? 'expense' : ''), text: money(a.current_balance) })),
      el('div', { class: 'muted', text: 'Початковий залишок: ' + money(a.initial_balance) }),
      el('div', { class: 'acc-actions' },
        !isArchived ? el('button', { class: 'btn btn-sm', type: 'button', text: 'Редагувати', onclick: () => openAccountForm({ acc: a, onDone: reload }) }) : null,
        !isArchived
          ? el('button', { class: 'btn btn-sm', type: 'button', text: 'В архів', onclick: () => guard(() => api.post(`/api/accounts/${a.id}/archive`), 'Рахунок архівовано') })
          : el('button', { class: 'btn btn-sm', type: 'button', text: 'Відновити', onclick: () => guard(() => api.post(`/api/accounts/${a.id}/restore`), 'Рахунок відновлено') }),
        el('button', { class: 'btn btn-sm btn-danger-outline', type: 'button', text: 'Видалити', onclick: async () => {
          if (await confirmDialog(`Видалити рахунок «${a.name}»? Видалити можна лише рахунок без операцій.`, { okLabel: 'Видалити', danger: true }))
            guard(() => api.del(`/api/accounts/${a.id}`), 'Рахунок видалено');
        } })));
  }

  const transferList = transfers.length
    ? el('ul', { class: 'list' }, transfers.map(t => el('li', { class: 'op' },
      el('div', { class: 'op-main' }, el('strong', { text: `${names[t.from_account_id] || '?'} → ${names[t.to_account_id] || '?'}` }),
        el('span', { class: 'muted', text: fmtDate(t.date) }), t.comment ? el('span', { class: 'op-comment', text: t.comment }) : null),
      el('div', { class: 'op-amount', text: money(t.amount) }),
      el('div', { class: 'op-actions' },
        el('button', { class: 'btn btn-sm', type: 'button', text: 'Редагувати', onclick: () => openTransferForm({ tr: t, accounts, onDone: reload }) }),
        el('button', { class: 'btn btn-sm btn-danger-outline', type: 'button', text: 'Видалити', onclick: async () => {
          if (await confirmDialog('Видалити переказ? Баланси обох рахунків буде відновлено.', { okLabel: 'Видалити', danger: true }))
            guard(() => api.del(`/api/transfers/${t.id}`), 'Переказ видалено');
        } })))))
    : el('p', { class: 'muted', text: 'Переказів ще немає.' });

  setChildren(container,
    el('h1', { text: 'Рахунки' }),
    el('div', { class: 'toolbar' },
      el('button', { class: 'btn btn-primary', type: 'button', text: '+ Новий рахунок', onclick: () => openAccountForm({ onDone: reload }) }),
      el('button', { class: 'btn', type: 'button', text: '⇄ Переказ між рахунками', onclick: () => openTransferForm({ accounts, onDone: reload }) }),
      el('span', { class: 'spacer' }),
      el('div', {}, el('span', { class: 'muted', text: 'Загальний баланс: ' }), el('strong', { text: money(total_active) }))),
    active.length ? el('div', { class: 'grid-2' }, active.map(card))
      : emptyState('У вас ще немає рахунків. Створіть перший, щоб почати облік.', 'Створити рахунок', () => openAccountForm({ onDone: reload })),
    archived.length ? el('details', { class: 'card' }, el('summary', { text: `Архівні рахунки (${archived.length})` }),
      el('div', { class: 'grid-2' }, archived.map(card))) : null,
    el('div', { class: 'card' }, el('h2', { text: 'Перекази' }), transferList));
}
