/* Бюджети та сповіщення (FR-014 – FR-016). */
import { api } from './api.js';
import { confirmDialog, el, emptyState, field, fmtDate, fmtDateTime, input, monthRange, money, normAmount, openForm, select, toast } from './ui.js';

const STATE_TEXT = { normal: 'У межах норми', warning: 'Наближення до ліміту', exceeded: 'Бюджет перевищено' };

/* Картка бюджету: прогрес-бар + текстовий статус (колір не єдиний носій інформації). */
export function budgetCard(b, catNames, { compact = false, onEdit, onDelete } = {}) {
  const pct = Math.min(Number(b.percent), 100);
  const fill = el('div', {});
  fill.style.width = pct + '%';
  return el('div', { class: compact ? 'budget-mini' : 'card' },
    el('div', { class: 'acc-head' },
      el('h3', { text: catNames[b.category_id] || 'Категорія' }),
      el('span', { class: 'muted', text: `${fmtDate(b.period_start)} – ${fmtDate(b.period_end)}` })),
    el('div', { class: 'bar ' + b.state, role: 'progressbar', 'aria-valuemin': '0', 'aria-valuemax': '100',
      'aria-valuenow': String(Math.round(pct)), 'aria-label': 'Використано бюджету' }, fill),
    el('div', { class: 'acc-head' },
      el('span', { text: `${money(b.used)} з ${money(b.limit)} (${b.percent}%)` }),
      el('span', { class: 'state ' + b.state, text: STATE_TEXT[b.state] })),
    el('div', { class: 'muted', text: (Number(b.remaining) >= 0 ? 'Залишок: ' : 'Перевищення на ') + money(Math.abs(Number(b.remaining))) }),
    !compact ? el('div', { class: 'acc-actions' },
      el('button', { class: 'btn btn-sm', type: 'button', text: 'Редагувати', onclick: onEdit }),
      el('button', { class: 'btn btn-sm btn-danger-outline', type: 'button', text: 'Видалити', onclick: onDelete })) : null);
}

async function openBudgetForm({ budget, categories, onDone }) {
  const expense = categories.filter(c => c.type === 'expense');
  if (!budget && !expense.length) { toast('Спершу створіть категорію витрат', 'error'); return; }
  const [ms, me] = monthRange();
  const done = await openForm({
    title: budget ? 'Редагування бюджету' : 'Новий бюджет',
    build: (form) => {
      if (!budget) form.append(field('Категорія витрат', select('category', expense.map(c => ({ value: c.id, label: c.name })))));
      form.append(
        el('div', { class: 'row' }, field('Початок періоду', input('start', { type: 'date', value: budget?.period_start || ms })),
          field('Кінець періоду', input('end', { type: 'date', value: budget?.period_end || me }))),
        field('Ліміт, ₴', input('limit', { value: budget?.limit, inputmode: 'decimal', autofocus: true })),
        field('Поріг сповіщення, %', input('threshold', { type: 'number', min: '1', max: '100', value: String(budget?.threshold ?? 80) }),
          'Коли використано цей відсоток ліміту, ви отримаєте сповіщення'));
    },
    submit: async (form) => {
      const f = form.elements;
      const body = { period_start: f.start.value, period_end: f.end.value, limit: normAmount(f.limit.value), threshold: Number(f.threshold.value) };
      if (!body.limit) throw new Error('Введіть ліміт бюджету');
      if (budget) await api.put(`/api/budgets/${budget.id}`, body);
      else await api.post('/api/budgets', { ...body, category_id: Number(f.category.value) });
    },
  });
  if (done) { toast(budget ? 'Бюджет оновлено' : 'Бюджет створено', 'success'); onDone(); }
}

export async function render(container) {
  const [{ budgets }, { notifications }, { categories }] = await Promise.all([
    api.get('/api/budgets'), api.get('/api/notifications'), api.get('/api/categories')]);
  const reload = () => render(container).catch(e => toast(e.message, 'error'));
  const names = Object.fromEntries(categories.map(c => [c.id, c.name]));
  const byBudget = Object.fromEntries(budgets.map(b => [b.id, b]));

  container.replaceChildren(
    el('h1', { text: 'Бюджети' }),
    el('div', { class: 'toolbar' }, el('button', { class: 'btn btn-primary', type: 'button', text: '+ Новий бюджет', onclick: () => openBudgetForm({ categories, onDone: reload }) })),
    budgets.length ? el('div', { class: 'grid-2' }, budgets.map(b => budgetCard(b, names, {
      onEdit: () => openBudgetForm({ budget: b, categories, onDone: reload }),
      onDelete: async () => {
        if (!await confirmDialog('Видалити бюджет? Операції залишаться без змін.', { okLabel: 'Видалити', danger: true })) return;
        try { await api.del(`/api/budgets/${b.id}`); toast('Бюджет видалено', 'success'); reload(); } catch (e) { toast(e.message, 'error'); }
      } })))
      : el('div', { class: 'card' }, emptyState('Бюджетів ще немає. Встановіть ліміт витрат на категорію за період.')),
    el('div', { class: 'card' }, el('h2', { text: 'Сповіщення' }),
      notifications.length ? notifications.slice(0, 20).map(n => el('div', { class: 'note ' + n.kind },
        `${names[byBudget[n.budget_id]?.category_id] ? names[byBudget[n.budget_id].category_id] + ': ' : ''}${n.message}`, el('time', { text: fmtDateTime(n.created_at) })))
        : el('p', { class: 'muted', text: 'Сповіщень немає.' })));
}
