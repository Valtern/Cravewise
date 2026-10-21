"""Per-Windows-user encrypted credentials; never committed or embedded in HTML."""

import ctypes
import json
import os
import tempfile
from ctypes import wintypes
from pathlib import Path


class ConfigError(RuntimeError):
    """A setup failure that can be displayed without exposing credentials."""


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def config_path():
    # Anchor to this checkout, not the launching process's profile or directory.
    return Path(__file__).resolve().parents[1] / ".sites-runtime/admin-config.bin"


def protect(raw, decrypt=False):
    if os.name != "nt":
        raise RuntimeError("This launcher uses Windows user-bound DPAPI")
    buffer = ctypes.create_string_buffer(raw)
    source = Blob(len(raw), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    output = Blob()
    api = (
        ctypes.windll.crypt32.CryptUnprotectData
        if decrypt
        else ctypes.windll.crypt32.CryptProtectData
    )
    # CRYPTPROTECT_UI_FORBIDDEN; no machine-wide flag, hence bound to this user.
    if not api(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(output.data, output.size)
    finally:
        ctypes.windll.kernel32.LocalFree(output.data)


def write_encrypted_config(encrypted):
    """Persist only DPAPI ciphertext; replace atomically so interrupted setup is safe."""
    target = config_path()
    temporary = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=target.parent, prefix=".admin-", delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(encrypted)
        temporary.replace(target)
    except OSError:
        raise ConfigError(
            f"Cannot save encrypted study credentials at {target}. Check file access."
        ) from None
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def load_config():
    target = config_path()
    sources = [target]
    if os.environ.get("LOCALAPPDATA"):
        sources.append(Path(os.environ["LOCALAPPDATA"]) / "CraveWiseStudy/config.bin")
    for source in sources:
        try:
            encrypted = source.read_bytes()
        except FileNotFoundError:
            continue
        except OSError:
            raise ConfigError(
                f"Cannot read saved study credentials at {source}. Check file access."
            ) from None
        try:
            value = json.loads(protect(encrypted, decrypt=True))
        except (OSError, ValueError):
            raise ConfigError(
                "Saved study credentials could not be decrypted or decoded. "
                "Use the Windows account that completed setup, or securely reprovision; "
                "see study/OPERATIONS.md (Reprovision and verify)."
            ) from None
        if source != target:
            write_encrypted_config(encrypted)
        return value
    raise ConfigError(
        f"No saved study credentials found at {target}. "
        "Run the secure study setup for this Windows account; "
        "see study/OPERATIONS.md (Reprovision and verify). "
        "Participant access keys cannot configure the researcher dashboard."
    )


if __name__ == "__main__":
    import getpass
    from urllib.parse import urlsplit

    value = json.loads(getpass.getpass("Private study setup JSON (hidden): "))
    url = urlsplit(value["url"])
    if url.scheme != "https" or url.username or url.password or url.query or url.fragment:
        raise ValueError("Use the published HTTPS study URL")
    if any(len(value[k]) < 40 for k in ("admin", "worker")):
        raise ValueError("Invalid credentials")
    write_encrypted_config(protect(json.dumps(value).encode()))
    print("Saved study credentials using Windows user-bound encryption.")
