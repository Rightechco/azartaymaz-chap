from __future__ import annotations

import hashlib
import re
import uuid
from pathlib import Path


class LocalTenantStorage:
    """Tenant-isolated object storage abstraction (dev/test local disk; S3/MinIO ready)."""

    def __init__(self, base_dir: str | Path = "storage_data") -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _safe_filename(filename: str) -> str:
        cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", Path(filename).name)
        return cleaned or "file.bin"

    def save_bytes(
        self, *, tenant_id: uuid.UUID, folder: str, filename: str, data: bytes
    ) -> tuple[str, str]:
        sha256 = hashlib.sha256(data).hexdigest()
        safe_name = self._safe_filename(filename)
        key = f"{tenant_id}/{folder}/{uuid.uuid4().hex}_{safe_name}"
        dest = self.base_dir / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return key, sha256

    def read_bytes(self, *, tenant_id: uuid.UUID, storage_key: str) -> bytes:
        if not storage_key.startswith(f"{tenant_id}/"):
            raise PermissionError("Cross-tenant storage access blocked.")
        target = (self.base_dir / storage_key).resolve()
        if not str(target).startswith(str(self.base_dir.resolve())):
            raise PermissionError("Invalid storage path.")
        if not target.exists():
            raise FileNotFoundError(storage_key)
        return target.read_bytes()


_default_storage = LocalTenantStorage()


def get_storage() -> LocalTenantStorage:
    return _default_storage
