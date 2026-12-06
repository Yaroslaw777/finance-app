/* Головна сторінка «Огляд»: баланс, підсумки місяця, останні операції, бюджети. */
import { api } from './api.js';
import { el, emptyState, fmtDateTime, money, monthRange, toast } from './ui.js';
import { openAccountForm, openTransferForm } from './accounts.js';
import { openTransactionForm, txRow } from './transactions.js';
import { budgetCard } from './budgets.js';

export async function render(container) {
  const [start, end] = monthRange();
  const [accData, budgets, notes, recent, cats, sum] = await Promise.all([
    api.get('/api/accounts'), api.get('/api/budgets'), api.get('/api/notifications'),
    api.get('/api/transactions?page_size=5'), api.get('/api/categories'), api.get(`/api/stats/summary?start=${start}&end=${end}`)]);
  const reload = () => render(container).catch(e => toast(e.message, 'error'));
  const maps = { accs: Object.fromEntries(accData.accounts.map(a => [a.id, a.name])),
    cats: Object.fromEntries(cats.categories.map(c => [c.id, c.name])) };

  if (!accData.accounts.length) {
    container.replaceChildren(el('h1', { text: 'Огляд' }), el('div', { class: 'card' },
      emptyState('Ласкаво просимо! Щоб почати облік, створіть свій перший рахунок (картку або готівку).', 'Створити рахунок',
        () => openAccountForm({ onDone: reload }))));
    return;
  }

  const bmap = Object.fromEntries(budgets.budgets.map(b => [b.id, b]));
  const stat = (label, value, cls = '') => el('div', { class: 'card' }, el('div', { class: 'stat-label', text: label }),
    el('div', { class: 'stat-value ' + cls, text: money(value) }));
  const month = new Date().toLocaleDateString('uk-UA', { month: 'long', year: 'numeric' });

  container.replaceChildren(
    el('h1', { text: 'Огляд' }),
    el('div', { class: 'toolbar' },
      el('button', { class: 'btn btn-primary', type: 'button', text: '+ Додати операцію', onclick: () => openTransactionForm({ onDone: reload }) }),
      el('button', { class: 'btn', type: 'button', text: '⇄ Переказ', onclick: () => openTransferForm({ accounts: accData.accounts, onDone: reload }) })),
    el('div', { class: 'grid' },
      stat('Загальний баланс', accData.total_active),
      stat(`Доходи за ${month}`, sum.income, 'income'),
      stat(`Витрати за ${month}`, sum.expense, 'expense'),
      stat('Різниця за місяць', sum.net, Number(sum.net) < 0 ? 'expense' : 'income')),
    el('div', { class: 'grid-2' },
      el('div', { class: 'card' }, el('h2', { text: 'Останні операції' }),
        recent.items.length ? el('ul', { class: 'list' }, recent.items.map(t => txRow(t, maps)))
          : emptyState('Операцій ще немає', 'Додати першу операцію', () => openTransactionForm({ onDone: reload })),
        recent.items.length ? el('a', { href: '#/transactions', text: 'Уся історія →' }) : null),
      el('div', { class: 'stack' },
        el('div', { class: 'card' }, el('h2', { text: 'Бюджети' }),
          budgets.budgets.length ? budgets.budgets.map(b => budgetCard(b, maps.cats, { compact: true }))
            : el('p', { class: 'muted', text: 'Бюджетів ще немає. Їх можна створити в розділі «Бюджети».' })),
        notes.notifications.length ? el('div', { class: 'card' }, el('h2', { text: 'Сповіщення' }),
          notes.notifications.slice(0, 3).map(n => el('div', { class: 'note ' + n.kind },
            `${maps.cats[bmap[n.budget_id]?.category_id] ? maps.cats[bmap[n.budget_id].category_id] + ': ' : ''}${n.message}`, el('time', { text: fmtDateTime(n.created_at) })))) : null)));
}
