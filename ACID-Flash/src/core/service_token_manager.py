"""Provider-scoped token lifecycle metadata with secrets held only in OS keyring."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path

from .credential_store import CredentialStore, CredentialStoreError


@dataclass(frozen=True)
class TokenStatus:
    provider: str
    account: str
    expires_at: str | None
    scopes: tuple[str, ...]
    connected: bool
    secret_present: bool


class ServiceTokenManager:
    def __init__(self, store: CredentialStore | None = None, metadata_path=None):
        self.store = store or CredentialStore()
        if metadata_path is None:
            base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
            root = Path(base) if base else Path.home() / ".config"
            metadata_path = root / "ACIDFlash" / "token-metadata.json"
        self.metadata_path = Path(metadata_path).expanduser()
        self._metadata: dict[str, dict] = {}
        try:
            raw = json.loads(self.metadata_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self._metadata = {str(k): v for k, v in raw.items() if isinstance(v, dict)}
        except (OSError, json.JSONDecodeError):
            pass

    def _save_metadata(self):
        self.metadata_path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.metadata_path.with_suffix(".tmp")
        temp.write_text(json.dumps(self._metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.metadata_path)

    @staticmethod
    def _key(provider: str, account: str, kind: str = "access") -> str:
        provider, account, kind = provider.strip(), account.strip(), kind.strip().casefold()
        if not re.fullmatch(r"[a-z0-9_.-]{2,64}", provider, re.I) or not account or len(account) > 256:
            raise ValueError("Neplatný identifikátor poskytovatele nebo účtu.")
        if kind not in {"access", "refresh", "api"}:
            raise ValueError("Neplatný typ credentialu.")
        digest = hashlib.sha256(f"{provider.casefold()}\0{account}".encode()).hexdigest()[:24]
        return f"token:{provider.casefold()}:{kind}:{digest}"

    def save(self, provider: str, account: str, secret: str, *, expires_at: str | None = None,
             scopes=(), issuer: str = "", audience: str = "", kind: str = "access") -> TokenStatus:
        if expires_at:
            parsed = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                raise ValueError("Expirace musí obsahovat časovou zónu.")
        key = self._key(provider, account, kind)
        self.store.set(key, secret)
        self._metadata[key] = {"provider": provider, "account": account,
                               "expires_at": expires_at, "scopes": list(scopes),
                               "issuer": issuer, "audience": audience}
        self._save_metadata()
        return self.status(provider, account)

    def status(self, provider: str, account: str) -> TokenStatus:
        key = self._key(provider, account, "access")
        meta = self._metadata.get(key, {})
        try:
            present = bool(self.store.get(key))
        except CredentialStoreError:
            present = False
        expiry = meta.get("expires_at")
        connected = present
        if expiry:
            parsed = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
            connected = connected and parsed > datetime.now(timezone.utc)
        return TokenStatus(provider, account, expiry, tuple(meta.get("scopes", ())), connected, present)

    def load_secret(self, provider: str, account: str, kind: str = "access") -> str | None:
        return self.store.get(self._key(provider, account, kind))

    def refresh(self, provider: str, account: str, refresh_callback) -> TokenStatus:
        """Refresh via an explicitly supplied provider SDK callback; never logs raw secrets."""
        current = self.load_secret(provider, account, "refresh")
        if not current:
            raise CredentialStoreError("Pro tento účet není uložen autorizovaný refresh credential.")
        result = refresh_callback(current)
        if not isinstance(result, dict) or not result.get("access_token"):
            raise CredentialStoreError("Provider refresh nevrátil platný access token.")
        meta = self._metadata.get(self._key(provider, account), {})
        status = self.save(provider, account, str(result["access_token"]),
                           expires_at=result.get("expires_at", meta.get("expires_at")),
                           scopes=result.get("scopes", meta.get("scopes", ())),
                           issuer=result.get("issuer", meta.get("issuer", "")),
                           audience=result.get("audience", meta.get("audience", "")), kind="access")
        if result.get("refresh_token"):
            self.save(provider, account, str(result["refresh_token"]), kind="refresh")
        return status

    def revoke_local(self, provider: str, account: str) -> None:
        key = self._key(provider, account)
        self.store.delete(self._key(provider, account, "access"))
        self.store.delete(self._key(provider, account, "refresh"))
        self._metadata.pop(self._key(provider, account, "access"), None)
        self._metadata.pop(self._key(provider, account, "refresh"), None)
        self._save_metadata()

    @staticmethod
    def redact(value: str) -> str:
        if not value:
            return ""
        if len(value) <= 8:
            return "[REDACTED]"
        return value[:3] + "…" + value[-3:]
