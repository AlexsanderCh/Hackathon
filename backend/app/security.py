"""Безопасное хранение API-ключей: Windows DPAPI или переменная окружения.

Windows (локальная версия):
    Ключ шифруется средствами Windows Data Protection API (`CryptProtectData`)
    в контексте текущего пользователя и сохраняется в файл
    `<data>/secrets/<provider>.bin`. Расшифровать его может только тот же
    пользователь на той же машине.

Linux / Railway:
    Файловое DPAPI-хранилище недоступно, поэтому ключ берётся из переменной
    окружения `DEEPSEEK_API_KEY` (Railway secret). Через интерфейс ключ на
    Linux не сохраняется — это делается переменной окружения.

В обоих случаях секрет никогда не попадает в SQLite, логи, историю чатов или
исходный код и не возвращается клиенту.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from . import config

ENV_KEYS = {"deepseek": "DEEPSEEK_API_KEY"}

try:  # ctypes.wintypes доступен только на Windows
    import ctypes
    import ctypes.wintypes as wt

    _HAS_DPAPI = True
except ImportError:  # pragma: no cover - Linux
    ctypes = None  # type: ignore[assignment]
    wt = None  # type: ignore[assignment]
    _HAS_DPAPI = False


def is_windows() -> bool:
    return sys.platform == "win32"


def _env_key(provider: str) -> str | None:
    name = ENV_KEYS.get(provider)
    if not name:
        return None
    return (os.environ.get(name) or "").strip() or None


def _key_path(provider: str) -> Path:
    return config.data_dir() / "secrets" / f"{provider}.bin"


def supports_local_storage() -> bool:
    """Можно ли сохранять ключ через интерфейс (доступно только на Windows)."""
    return is_windows() and _HAS_DPAPI


# --------------------------------------------------------------------------- #
# Windows DPAPI                                                               #
# --------------------------------------------------------------------------- #


if _HAS_DPAPI:

    class _DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ("cbData", wt.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
        ]


def _to_blob(data: bytes):
    buf = ctypes.create_string_buffer(data, len(data))
    return _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))


def _from_blob(blob) -> bytes:
    if not blob.pbData:
        return b""
    return ctypes.string_at(blob.pbData, blob.cbData)


def _protect(data: bytes) -> bytes:
    if not _HAS_DPAPI:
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
    if not _HAS_DPAPI:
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


# --------------------------------------------------------------------------- #
# Публичные функции                                                           #
# --------------------------------------------------------------------------- #


def save_key(provider: str, api_key: str) -> None:
    """Сохранить ключ. На Linux — недоступно (ключ задаётся переменной окружения)."""
    if not supports_local_storage():
        raise OSError(
            "На этой системе ключ задаётся переменной окружения DEEPSEEK_API_KEY "
            "(Railway secret), а не через интерфейс."
        )
    config.data_dir().joinpath("secrets").mkdir(parents=True, exist_ok=True)
    _key_path(provider).write_bytes(_protect(api_key.encode("utf-8")))


def load_key(provider: str) -> str | None:
    """Вернуть ключ: сначала из переменной окружения, затем из DPAPI-файла."""
    env = _env_key(provider)
    if env:
        return env
    if not supports_local_storage():
        return None
    path = _key_path(provider)
    if not path.exists():
        return None
    try:
        return _unprotect(path.read_bytes()).decode("utf-8")
    except Exception:  # noqa: BLE001 — нечитаемый ключ = нет ключа
        return None


def delete_key(provider: str) -> bool:
    """Удалить сохранённый (DPAPI) ключ. На Linux переменную окружения не удалить."""
    if not supports_local_storage():
        return False
    path = _key_path(provider)
    if path.exists():
        path.unlink()
        return True
    return False


def has_key(provider: str) -> bool:
    if _env_key(provider):
        return True
    if not supports_local_storage():
        return False
    return _key_path(provider).exists()
