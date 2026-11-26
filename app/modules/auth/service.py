"""AuthModule: реєстрація, вхід, вихід, сесії (FR-001 – FR-003)."""
import re
import uuid
from datetime import timedelta

import jwt
from werkzeug.security import check_password_hash, generate_password_hash

from ...common.errors import (AuthError, ConflictError, ForbiddenError,
                              ValidationError)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class TokenManager:
    """Видає та перевіряє JWT-токени; підтримує відкликання при виході."""

    def __init__(self, secret, minutes, clock):
        self.secret, self.minutes, self.clock = secret, minutes, clock
        self._revoked = set()

    def issue(self, user_id):
        now = self.clock()
        payload = {"sub": str(user_id), "jti": uuid.uuid4().hex,
                   "iat": int(now.timestamp()),
                   "exp": int((now + timedelta(minutes=self.minutes)).timestamp())}
        return jwt.encode(payload, self.secret, algorithm="HS256")

    def decode(self, token):
        try:
            # Часові перевірки PyJWT вимкнено: чинність токена визначаємо нижче
            # за годинником застосунку (clock), щоб тайм-аут можна було тестувати
            data = jwt.decode(token, self.secret, algorithms=["HS256"],
                              options={"verify_exp": False, "verify_iat": False,
                                       "verify_nbf": False})
        except jwt.PyJWTError:
            raise AuthError("Недійсний токен")
        if data["exp"] < int(self.clock().timestamp()):
            raise AuthError("Сесію завершено через неактивність")
        if data["jti"] in self._revoked:
            raise AuthError("Сесію завершено")
        return data

    def revoke(self, token):
        self._revoked.add(self.decode(token)["jti"])


class AuthService:
    def __init__(self, repo, tokens, audit, config, seed_defaults):
        self.repo, self.tokens, self.audit = repo, tokens, audit
        self.cfg, self.seed_defaults = config, seed_defaults
        self.clock = config.CLOCK

    # --- FR-001 ---
    def register(self, name, email, password):
        name = (name or "").strip()
        email = (email or "").strip().lower()
        if not name:
            raise ValidationError("Ім'я є обов'язковим")
        if not EMAIL_RE.match(email):
            raise ValidationError("Некоректний e-mail")
        if (len(password or "") < 8 or not re.search(r"[A-Za-zА-Яа-яІіЇїЄє]", password)
                or not re.search(r"\d", password)):
            raise ValidationError("Пароль: мінімум 8 символів, літери та цифри")
        if self.repo.by_email(email):
            raise ConflictError("Користувач з таким e-mail вже існує")
        # generate_password_hash додає унікальну «сіль» до кожного хешу
        user_id = self.repo.create(name, email, generate_password_hash(password),
                                   self.clock().isoformat(timespec="seconds"))
        self.seed_defaults(user_id)          # стартові категорії
        self.audit.record_auth_event(user_id, "register", "Створено обліковий запис")
        return {"id": user_id, "name": name, "email": email}

    # --- FR-002 ---
    def login(self, email, password):
        user = self.repo.by_email((email or "").strip().lower())
        if not user:
            raise AuthError("Невірний e-mail або пароль")
        now = self.clock()
        if user["locked_until"] and now.isoformat() < user["locked_until"]:
            self.audit.record_auth_event(user["id"], "login_blocked", "Вхід заблоковано")
            raise ForbiddenError("Обліковий запис тимчасово заблоковано")
        if not check_password_hash(user["password_hash"], password or ""):
            attempts = user["failed_attempts"] + 1
            locked = None
            if attempts >= self.cfg.MAX_FAILED_ATTEMPTS:
                locked = (now + timedelta(minutes=self.cfg.LOCK_MINUTES)).isoformat()
                attempts = 0
                self.audit.record_auth_event(user["id"], "account_locked",
                                             "Блокування після 5 невдалих спроб")
            self.repo.set_attempts(user["id"], attempts, locked)
            self.audit.record_auth_event(user["id"], "login_failed", "Невдала спроба входу")
            raise AuthError("Невірний e-mail або пароль")
        self.repo.set_attempts(user["id"], 0, None)
        self.audit.record_auth_event(user["id"], "login_ok", "Успішний вхід")
        return {"token": self.tokens.issue(user["id"]), "user_id": user["id"]}

    # --- FR-003 ---
    def logout(self, token):
        self.tokens.revoke(token)

    def validate_token(self, token):
        """Повертає user_id; використовується middleware на кожному запиті."""
        return int(self.tokens.decode(token)["sub"])
