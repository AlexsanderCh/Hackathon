"""Безопасное хранение API-ключей вне SQLite (Windows DPAPI).

Ключ шифруется средствами Windows Data Protection API (`CryptProtectData`)
в контексте текущего пользователя и сохраняется в локальный файл под
`backend/data/secrets/`. Расшифровать его может только тот же пользователь
на той же машине. Секрет никогда не попадает в SQLite, логи, историю чатов
или исходный код и не возвращается клиенту.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
SECRETS_DIR = BASE_DIR / "data" / "secrets"


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wt.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
    ]


def _to_blob(data: bytes) -> _DATA_BLOB:
    buf = ctypes.create_string_buffer(data, len(data))
    return _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))


def _from_blob(blob: _DATA_BLOB) -> bytes:
    if not blob.pbData:
        return b""
    return ctypes.string_at(blob.pbData, blob.cbData)


def _protect(data: bytes) -> bytes:
    if not hasattr(ctypes, "windll"):
        raise OSError("DPAPI доступен только на Windows")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_blob = _to_blob(data)
    out_blob = _DATA_BLOB()
    ok = crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "AgentHub API key",
        None,
        None,
        None,
        0,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise OSError("CryptProtectData failed")
    try:
        return _from_blob(out_blob)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def _unprotect(data: bytes) -> bytes:
    if not hasattr(ctypes, "windll"):
        raise OSError("DPAPI доступен только на Windows")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_blob = _to_blob(data)
    out_blob = _DATA_BLOB()
    ok = crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise OSError("CryptUnprotectData failed")
    try:
        return _from_blob(out_blob)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def _key_path(provider: str) -> Path:
    return SECRETS_DIR / f"{provider}.bin"


def save_key(provider: str, api_key: str) -> None:
    """Сохранить ключ (DPAPI-шифрование, файл вне SQLite)."""
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)
    _key_path(provider).write_bytes(_protect(api_key.encode("utf-8")))


def load_key(provider: str) -> str | None:
    """Прочитать и расшифровать ключ. Возвращает None, если его нет/не прочитать."""
    path = _key_path(provider)
    if not path.exists():
        return None
    try:
        return _unprotect(path.read_bytes()).decode("utf-8")
    except Exception:
        return None


def delete_key(provider: str) -> bool:
    """Удалить сохранённый ключ. Возвращает True, если он был."""
    path = _key_path(provider)
    if path.exists():
        path.unlink()
        return True
    return False


def has_key(provider: str) -> bool:
    return _key_path(provider).exists()
