from __future__ import annotations

import base64
import ctypes
import sys
from ctypes import wintypes


class SecretStoreError(RuntimeError):
    pass


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]


def _input_blob(data: bytes):
    buffer = ctypes.create_string_buffer(data)
    blob = _DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    return blob, buffer


def protect_secret(value: str) -> str:
    if not value:
        return ""
    if sys.platform != "win32":
        raise SecretStoreError("Secure credential storage is currently available on Windows only.")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    source, source_buffer = _input_blob(value.encode("utf-8"))
    entropy, entropy_buffer = _input_blob(b"EVE-Dataset-Manager-v1")
    output = _DataBlob()
    success = crypt32.CryptProtectData(
        ctypes.byref(source),
        "EVE Dataset Manager credential",
        ctypes.byref(entropy),
        None,
        None,
        0x1,
        ctypes.byref(output),
    )
    _ = source_buffer, entropy_buffer
    if not success:
        raise SecretStoreError("Windows could not encrypt the credential.")
    try:
        encrypted = ctypes.string_at(output.pbData, output.cbData)
        return base64.b64encode(encrypted).decode("ascii")
    finally:
        kernel32.LocalFree(output.pbData)


def unprotect_secret(value: str) -> str:
    if not value:
        return ""
    if sys.platform != "win32":
        raise SecretStoreError("Secure credential storage is currently available on Windows only.")
    try:
        encrypted = base64.b64decode(value.encode("ascii"), validate=True)
    except (ValueError, UnicodeError) as exc:
        raise SecretStoreError("The stored credential is damaged.") from exc
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    source, source_buffer = _input_blob(encrypted)
    entropy, entropy_buffer = _input_blob(b"EVE-Dataset-Manager-v1")
    output = _DataBlob()
    success = crypt32.CryptUnprotectData(
        ctypes.byref(source),
        None,
        ctypes.byref(entropy),
        None,
        None,
        0x1,
        ctypes.byref(output),
    )
    _ = source_buffer, entropy_buffer
    if not success:
        raise SecretStoreError("Windows could not decrypt the credential for this user account.")
    try:
        return ctypes.string_at(output.pbData, output.cbData).decode("utf-8")
    finally:
        kernel32.LocalFree(output.pbData)
