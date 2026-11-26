"""AuditLogModule: журнал подій безпеки та критичних змін (SyRS-016).

Є підписником EventPublisher (реалізує IEventListener) і внутрішнім
сервісом без публічного API.
"""
SENSITIVE_KEYS = ("password", "token", "hash")


class AuditLogService:
    def __init__(self, repo, clock):
        self.repo = repo
        self.clock = clock

    @staticmethod
    def _sanitize(text):
        """Не допускає потрапляння паролів і токенів у журнал."""
        lowered = text.lower()
        if any(key in lowered for key in SENSITIVE_KEYS):
            return "[приховано: чутливі дані]"
        return text

    def _write(self, user_id, event_type, description):
        self.repo.insert(user_id, event_type, self._sanitize(description),
                         self.clock().isoformat(timespec="seconds"))

    def record_auth_event(self, user_id, event_type, description):
        self._write(user_id, event_type, description)

    def record_error(self, user_id, description):
        self._write(user_id, "error", description)

    # --- IEventListener (патерн Observer) ---
    def on_transaction_changed(self, event):
        self._write(event.user_id, f"transaction_{event.action}",
                    f"tx={event.tx_id} type={event.tx_type} amount={event.amount}")

    def recent(self, user_id=None, limit=100):
        return self.repo.list(user_id, limit)
