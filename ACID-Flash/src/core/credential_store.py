"""OS credential-store wrapper. Refuses plaintext fallback for persistent secrets."""
from __future__ import annotations


class CredentialStoreError(RuntimeError):
    pass


class CredentialStore:
    SERVICE = "ACID-FLASH"

    def __init__(self, backend=None):
        self._keyring = None
        self._backend = backend
        if backend is not None:
            self._keyring = backend
            return
        try:
            import keyring
            self._keyring = keyring
        except ImportError:
            self._keyring = None

    @staticmethod
    def _safe_backend_name(backend) -> str:
        return f"{type(backend).__module__}.{type(backend).__name__}".casefold()

    def available(self) -> bool:
        if self._keyring is None:
            return False
        try:
            backend = self._keyring.get_keyring()
            name = self._safe_backend_name(backend)
            # Fail closed: only standard OS-backed keyring implementations are trusted.
            trusted = ("keyring.backends.windows.", "keyring.backends.secretservice.",
                       "keyring.backends.kwallet.", "keyring.backends.macos.")
            return name.startswith(trusted)
        except Exception:
            return False

    def set(self, account: str, secret: str) -> None:
        if not account or not secret:
            raise CredentialStoreError("Účet i tajný údaj musí být vyplněny.")
        if not self.available():
            raise CredentialStoreError("Bezpečné systémové úložiště přihlašovacích údajů není dostupné; tajný údaj nebyl uložen.")
        try:
            self._keyring.set_password(self.SERVICE, account, secret)
        except Exception as exc:
            raise CredentialStoreError("Systémové úložiště odmítlo uložit tajný údaj.") from exc

    def get(self, account: str) -> str | None:
        if not self.available():
            raise CredentialStoreError("Bezpečné systémové úložiště není dostupné.")
        try:
            return self._keyring.get_password(self.SERVICE, account)
        except Exception as exc:
            raise CredentialStoreError("Tajný údaj nelze načíst ze systémového úložiště.") from exc

    def delete(self, account: str) -> None:
        if not self.available():
            raise CredentialStoreError("Bezpečné systémové úložiště není dostupné.")
        try:
            self._keyring.delete_password(self.SERVICE, account)
        except Exception as exc:
            # Deleting an absent item is idempotent for this wrapper.
            if "not found" not in str(exc).casefold() and "passworddeleteerror" not in type(exc).__name__.casefold():
                raise CredentialStoreError("Tajný údaj nelze odstranit.") from exc

    def backend_name(self) -> str:
        if not self._keyring:
            return "Nedostupné"
        try:
            return type(self._keyring.get_keyring()).__name__
        except Exception:
            return "Nedostupné"
