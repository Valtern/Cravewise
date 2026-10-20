"""Per-Windows-user encrypted credentials; never committed or embedded in HTML."""

import ctypes
import json
import os
from ctypes import wintypes
from pathlib import Path


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def config_path():
    return Path(os.environ["LOCALAPPDATA"]) / "CraveWiseStudy" / "config.bin"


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


def load_config():
    return json.loads(protect(config_path().read_bytes(), decrypt=True))


if __name__ == "__main__":
    import getpass
    from urllib.parse import urlsplit

    value = json.loads(getpass.getpass("Private study setup JSON (hidden): "))
    url = urlsplit(value["url"])
    if url.scheme != "https" or url.username or url.password or url.query or url.fragment:
        raise ValueError("Use the published HTTPS study URL")
    if any(len(value[k]) < 40 for k in ("admin", "worker")):
        raise ValueError("Invalid credentials")
    target = config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(protect(json.dumps(value).encode()))
    print("Saved study credentials using Windows user-bound encryption.")
