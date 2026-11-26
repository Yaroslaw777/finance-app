"""CategoryModule: категорії доходів і витрат (FR-007, FR-008)."""
from ...common.errors import ConflictError, NotFoundError, ValidationError

CATEGORY_TYPES = ("income", "expense")
DEFAULT_CATEGORIES = (("Зарплата", "income"), ("Продукти", "expense"),
                      ("Транспорт", "expense"))


class CategoryService:
    def __init__(self, db, repo, tx_repo, budget_repo):
        self.db, self.repo = db, repo
        self.tx_repo, self.budget_repo = tx_repo, budget_repo

    def get_owned(self, user_id, category_id):
        cat = self.repo.get(user_id, category_id)
        if not cat:
            raise NotFoundError("Категорію не знайдено")
        return cat

    def seed_defaults(self, user_id):
        """Стартовий набір категорій при реєстрації (FR-001)."""
        for name, cat_type in DEFAULT_CATEGORIES:
            self.repo.insert(user_id, name, cat_type)

    def list(self, user_id):
        return self.repo.list(user_id)

    # --- FR-007 ---
    def create(self, user_id, name, cat_type):
        name = (name or "").strip()
        if not name or len(name) > 100:
            raise ValidationError("Назва категорії: від 1 до 100 символів")
        if cat_type not in CATEGORY_TYPES:
            raise ValidationError("Тип категорії: income або expense")
        # унікальність у межах пари «користувач + тип»
        if self.repo.by_name_type(user_id, name, cat_type):
            raise ConflictError("Категорія з такою назвою вже існує")
        cat_id = self.repo.insert(user_id, name, cat_type)
        return self.repo.get(user_id, cat_id)

    def rename(self, user_id, category_id, name):
        cat = self.get_owned(user_id, category_id)
        name = (name or "").strip()
        if not name:
            raise ValidationError("Назва категорії не може бути порожньою")
        other = self.repo.by_name_type(user_id, name, cat["type"])
        if other and other["id"] != category_id:
            raise ConflictError("Категорія з такою назвою вже існує")
        self.repo.rename(category_id, name)
        return self.repo.get(user_id, category_id)

    # --- FR-008 ---
    def delete_with_reassign(self, user_id, category_id, replacement_id=None):
        cat = self.get_owned(user_id, category_id)
        if self.tx_repo.count_by_category(category_id) > 0:
            if replacement_id is None:
                raise ConflictError("До категорії прив'язані транзакції: "
                                    "вкажіть категорію-замінник",
                                    code="replacement_required")
            repl = self.get_owned(user_id, replacement_id)
            if repl["type"] != cat["type"] or repl["id"] == cat["id"]:
                raise ValidationError("Замінник має бути іншою категорією того ж типу")
            # перенесення записів і видалення — в одній транзакції БД
            with self.db.transaction():
                self.tx_repo.reassign_category(category_id, replacement_id)
                self.budget_repo.delete_by_category(category_id)
                self.repo.delete(category_id)
        else:
            with self.db.transaction():
                self.budget_repo.delete_by_category(category_id)
                self.repo.delete(category_id)
