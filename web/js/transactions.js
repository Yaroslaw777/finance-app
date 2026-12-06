/* Операції: форма додавання/редагування (FR-009, FR-010), видалення (FR-011), пошук і фільтри (FR-012). */
import { api } from './api.js';
import { confirmDialog, el, emptyState, field, fillSelect, fmtDate, input, money, newUuid, normAmount,
  openForm, qs, select, setChildren, todayISO, toast } from './ui.js';

/* Форма операції. Для нової операції: відкрити -> сума -> категорія -> «Зберегти» (не більше 4 дій, QA-USE-002). */
export async function openTransactionForm({ tx, onDone, defaults = {} }) {
  const [{ accounts }, { categories }] = await Promise.all([api.get('/api/accounts'), api.get('/api/categories')]);
  const usable = accounts.filter(a => a.status === 'active' || (tx && a.id === tx.account_id));
  if (!usable.length) { toast('Спершу створіть рахунок (розділ «Рахунки»)', 'error'); return; }
  const uuid = newUuid();     // один UUID на форму: повторне натискання не створить дубліката (ідемпотентність)
  const accOpts = usable.map(a => ({ value: a.id, label: `${a.name} (${money(a.current_balance)})${a.status !== 'active' ? ' — архів' : ''}` }));
  let type = tx?.type || defaults.type || 'expense';

  const done = await openForm({
    title: tx ? 'Редагування операції' : 'Нова операція',
    build: (form) => {
      const catSel = select('category', []);
      const refillCategories = () => {
        const opts = categories.filter(c => c.type === type).map(c => ({ value: c.id, label: c.name }));
        fillSelect(catSel, opts.length ? opts : [{ value: '', label: 'Немає категорій цього типу' }], tx && tx.type === type ? tx.category_id : undefined);
      };
      const radio = (value, label) => el('label', {}, el('input', { type: 'radio', name: 'type', value, checked: type === value,
        onchange: () => { type = value; refillCategories(); } }), el('span', { text: label }));
      form.append(
        el('fieldset', { class: 'field' }, el('legend', { text: 'Тип операції' }),
          el('div', { class: 'seg' }, radio('expense', 'Витрата'), radio('income', 'Дохід'))),
        field('Сума, ₴', input('amount', { value: tx?.amount, inputmode: 'decimal', placeholder: '0.00', autofocus: true })),
        field('Категорія', catSel),
        field('Рахунок', select('account', accOpts, tx?.account_id ?? accOpts[0].value)),
        el('div', { class: 'row' }, field('Дата', input('date', { type: 'date', value: tx?.date || todayISO() })),
          field('Коментар', input('comment', { value: tx?.comment, maxlength: 255 }))));
      refillCategories();
    },
    submit: async (form) => {
      const f = form.elements;
      const body = { type, amount: normAmount(f.amount.value), date: f.date.value,
        account_id: Number(f.account.value), category_id: Number(f.category.value), comment: f.comment.value };
      if (!body.amount) throw new Error('Введіть суму');
      if (!body.category_id) throw new Error('Оберіть категорію (за потреби створіть її в розділі «Категорії»)');
      if (!body.date) throw new Error('Вкажіть дату');
      const send = (extra = {}) => tx ? api.put(`/api/transactions/${tx.id}`, { ...body, ...extra })
        : api.post('/api/transactions', { uuid, ...body, ...extra });
      try { await send(); }
      catch (e) {
        // альтернативний потік FR-009: витрата більша за залишок — просимо підтвердження
        if (e.code !== 'negative_balance') throw e;
        const yes = await confirmDialog('Сума витрати перевищує залишок на рахунку, баланс стане від’ємним. Продовжити?', { okLabel: 'Продовжити' });
        if (!yes) throw new Error('Операцію не збережено');
        await send({ confirm_negative: true });
      }
    },
  });
  if (done) { toast(tx ? 'Операцію оновлено' : 'Операцію додано', 'success'); onDone?.(); }
}

/* Один рядок історії операцій (використовується на «Огляді» та в «Операціях»). */
export function txRow(tx, maps, { onEdit, onDelete } = {}) {
  return el('li', { class: 'op' },
    el('div', { class: 'op-main' },
      el('strong', { text: maps.cats[tx.category_id] || 'Без категорії' }),
      el('span', { class: 'muted', text: `${fmtDate(tx.date)} · ${maps.accs[tx.account_id] || '—'}` }),
      tx.comment ? el('span', { class: 'op-comment', text: tx.comment }) : null),
    el('div', { class: 'op-amount ' + tx.type, text: (tx.type === 'income' ? '+' : '−') + money(tx.amount) }),
    onEdit || onDelete ? el('div', { class: 'op-actions' },
      onEdit ? el('button', { class: 'btn btn-sm', type: 'button', text: 'Редагувати', onclick: onEdit }) : null,
      onDelete ? el('button', { class: 'btn btn-sm btn-danger-outline', type: 'button', text: 'Видалити', onclick: onDelete }) : null) : null);
}

export async function deleteTransaction(tx, onDone) {
  if (!await confirmDialog('Видалити операцію? Баланс рахунку буде перераховано.', { okLabel: 'Видалити', danger: true })) return;
  try { await api.del(`/api/transactions/${tx.id}`); toast('Операцію видалено', 'success'); onDone(); }
  catch (e) { toast(e.message, 'error'); }
}

/* Фільтри зберігаються між відвідуваннями сторінки в межах сесії. */
const state = { page: 1, filters: {} };
const PAGE_SIZE = 20;

export async function render(container) {
  const [{ accounts }, { categories }] = await Promise.all([api.get('/api/accounts'), api.get('/api/categories')]);
  const maps = { accs: Object.fromEntries(accounts.map(a => [a.id, a.name])), cats: Object.fromEntries(categories.map(c => [c.id, c.name])) };
  const list = el('div', { 'aria-live': 'polite' });
  const F = state.filters;

  const filterForm = el('form', { class: 'card', novalidate: true });
  const typeSel = select('type', [{ value: '', label: 'Усі' }, { value: 'expense', label: 'Витрати' }, { value: 'income', label: 'Доходи' }], F.type || '');
  const accSel = select('account_id', [{ value: '', label: 'Усі рахунки' }, ...accounts.map(a => ({ value: a.id, label: a.name }))], F.account_id || '');
  const catSel = select('category_id', [{ value: '', label: 'Усі категорії' }, ...categories.map(c => ({ value: c.id, label: `${c.name} (${c.type === 'income' ? 'дохід' : 'витрата'})` }))], F.category_id || '');
  filterForm.append(el('div', { class: 'row' },
    field('Від дати', input('date_from', { type: 'date', value: F.date_from })), field('До дати', input('date_to', { type: 'date', value: F.date_to })),
    field('Тип', typeSel), field('Рахунок', accSel), field('Категорія', catSel),
    field('Сума від', input('min_amount', { value: F.min_amount, inputmode: 'decimal' })), field('Сума до', input('max_amount', { value: F.max_amount, inputmode: 'decimal' })),
    field('Пошук у коментарі', input('q', { value: F.q }))),
    el('div', { class: 'actions' },
      el('button', { type: 'button', class: 'btn', text: 'Скинути', onclick: () => { state.filters = {}; state.page = 1; render(container); } }),
      el('button', { type: 'submit', class: 'btn btn-primary', text: 'Застосувати' })));
  filterForm.addEventListener('submit', (e) => {
    e.preventDefault();
    const f = filterForm.elements;
    state.filters = { date_from: f.date_from.value, date_to: f.date_to.value, type: f.type.value, account_id: f.account_id.value,
      category_id: f.category_id.value, min_amount: normAmount(f.min_amount.value), max_amount: normAmount(f.max_amount.value), q: f.q.value.trim() };
    state.page = 1;
    load();
  });

  async function load() {
    list.replaceChildren(el('div', { class: 'loading', text: 'Завантаження…' }));
    try {
      const r = await api.get('/api/transactions?' + qs({ ...state.filters, page: state.page, page_size: PAGE_SIZE }));
      const pages = Math.max(1, Math.ceil(r.total / r.page_size));
      const refresh = () => load();
      setChildren(list,
        el('p', { class: 'muted' }, `Знайдено: ${r.total} · Доходи: `, el('strong', { class: 'income', text: money(r.sum_income) }),
          ' · Витрати: ', el('strong', { class: 'expense', text: money(r.sum_expense) })),
        r.items.length
          ? el('div', { class: 'card' }, el('ul', { class: 'list' }, r.items.map(t => txRow(t, maps, {
            onEdit: () => openTransactionForm({ tx: t, onDone: refresh }), onDelete: () => deleteTransaction(t, refresh) }))))
          : el('div', { class: 'card' }, emptyState('Операцій за цими умовами не знайдено')),
        pages > 1 ? el('div', { class: 'pager' },
          el('button', { class: 'btn', type: 'button', text: '← Назад', disabled: state.page <= 1, onclick: () => { state.page--; load(); } }),
          el('span', { text: `Сторінка ${r.page} з ${pages}` }),
          el('button', { class: 'btn', type: 'button', text: 'Вперед →', disabled: state.page >= pages, onclick: () => { state.page++; load(); } })) : null);
    } catch (e) {
      list.replaceChildren(el('div', { class: 'error-box', role: 'alert', text: e.message }));
    }
  }

  container.replaceChildren(
    el('h1', { text: 'Операції' }),
    el('div', { class: 'toolbar' }, el('button', { class: 'btn btn-primary', type: 'button', text: '+ Додати операцію', onclick: () => openTransactionForm({ onDone: load }) })),
    el('details', { class: 'filters', open: window.innerWidth > 760 }, el('summary', { text: 'Фільтри та пошук' }), filterForm),
    list);
  await load();
}
