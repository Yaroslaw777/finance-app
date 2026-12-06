/* Сторінка «Категорії» (FR-007, FR-008). */
import { api } from './api.js';
import { confirmDialog, el, emptyState, field, input, openForm, select, toast } from './ui.js';

const TYPE_LABEL = { income: 'Доходи', expense: 'Витрати' };

async function openCategoryForm({ type, onDone }) {
  const done = await openForm({
    title: 'Нова категорія',
    build: (form) => form.append(
      field('Назва', input('name', { maxlength: 100, autofocus: true })),
      field('Тип', select('type', [{ value: 'expense', label: 'Витрати' }, { value: 'income', label: 'Доходи' }], type))),
    submit: async (form) => {
      const f = form.elements;
      if (!f.name.value.trim()) throw new Error('Введіть назву категорії');
      await api.post('/api/categories', { name: f.name.value, type: f.type.value });
    },
  });
  if (done) { toast('Категорію створено', 'success'); onDone(); }
}

async function renameCategory(cat, onDone) {
  const done = await openForm({
    title: 'Перейменування категорії',
    build: (form) => form.append(field('Нова назва', input('name', { value: cat.name, maxlength: 100, autofocus: true }))),
    submit: async (form) => {
      if (!form.elements.name.value.trim()) throw new Error('Назва не може бути порожньою');
      await api.patch(`/api/categories/${cat.id}`, { name: form.elements.name.value });
    },
  });
  if (done) { toast('Категорію перейменовано', 'success'); onDone(); }
}

/* Видалення: якщо є прив'язані операції — вимагаємо категорію-замінник (FR-008). */
async function deleteCategory(cat, all, onDone) {
  const sure = await confirmDialog(`Видалити категорію «${cat.name}»? Бюджети цієї категорії також буде видалено.`, { okLabel: 'Видалити', danger: true });
  if (!sure) return;
  try {
    await api.del(`/api/categories/${cat.id}`);
    toast('Категорію видалено', 'success'); onDone();
  } catch (e) {
    if (e.code !== 'replacement_required') { toast(e.message, 'error'); return; }
    const others = all.filter(c => c.type === cat.type && c.id !== cat.id);
    if (!others.length) { toast('Немає іншої категорії цього типу для перенесення операцій. Спершу створіть її.', 'error'); return; }
    const done = await openForm({
      title: 'Перенесення операцій', submitLabel: 'Перенести й видалити', danger: true,
      build: (form) => form.append(el('p', { text: `До категорії «${cat.name}» прив’язані операції. Оберіть категорію, до якої їх перенести.` }),
        field('Категорія-замінник', select('repl', others.map(c => ({ value: c.id, label: c.name })), others[0].id))),
      submit: async (form) => { await api.del(`/api/categories/${cat.id}?replacement_id=${form.elements.repl.value}`); },
    });
    if (done) { toast('Операції перенесено, категорію видалено', 'success'); onDone(); }
  }
}

export async function render(container) {
  const { categories } = await api.get('/api/categories');
  const reload = () => render(container).catch(e => toast(e.message, 'error'));

  const column = (type) => {
    const items = categories.filter(c => c.type === type);
    return el('div', { class: 'card' },
      el('h2', { class: type, text: TYPE_LABEL[type] }),
      items.length ? el('ul', { class: 'list' }, items.map(c => el('li', { class: 'op' },
        el('div', { class: 'op-main' }, el('strong', { text: c.name })),
        el('div', { class: 'op-actions' },
          el('button', { class: 'btn btn-sm', type: 'button', text: 'Перейменувати', onclick: () => renameCategory(c, reload) }),
          el('button', { class: 'btn btn-sm btn-danger-outline', type: 'button', text: 'Видалити', onclick: () => deleteCategory(c, categories, reload) })))))
        : emptyState('Категорій цього типу ще немає'),
      el('button', { class: 'btn btn-sm', type: 'button', text: '+ Додати', onclick: () => openCategoryForm({ type, onDone: reload }) }));
  };
  container.replaceChildren(el('h1', { text: 'Категорії' }), el('div', { class: 'grid-2' }, column('expense'), column('income')));
}
