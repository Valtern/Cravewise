"""Build the conversational Recipe Lab APK with the mobile_search SDK toolchain."""

import argparse
import json
import os
import subprocess
from pathlib import Path

from research.mobile_search.build_apk import build as apk
from research.mobile_search.build_native import build as native
from research.phase3a.catalog import DEFAULT, Catalog

ROOT = Path(__file__).resolve().parent


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="llama.cpp fd6ae4ca source tree")
    parser.add_argument("libraries", type=Path, help="llama-b8860 Android arm64 libraries")
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--sdk", type=Path, default=Path(os.environ["LOCALAPPDATA"]) / "Android/sdk"
    )
    parser.add_argument(
        "--jdk", type=Path, default=Path("C:/Program Files/Android/Android Studio/jbr")
    )
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    cert = out / "catalog-cert.pem"
    key = out / "catalog-key.pem"
    if not cert.exists() and not key.exists():
        subprocess.run(
            [
                "openssl",
                "req",
                "-config",
                os.devnull,
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "365",
                "-subj",
                "/CN=127.0.0.1",
                "-addext",
                "subjectAltName=IP:127.0.0.1",
                "-keyout",
                str(key),
                "-out",
                str(cert),
            ],
            check=True,
        )
    if not cert.is_file() or not key.is_file():
        parser.error("The catalog TLS pair is incomplete. Use a fresh output directory.")
    ndk = args.sdk / "ndk/28.2.13676358"
    program = out / "libcwanswer.so"
    native(args.source, args.libraries, ndk, program, entry=ROOT / "generate.cpp")
    bundle = out / "recipes.json"
    bundle.write_text(json.dumps(Catalog().search(DEFAULT), ensure_ascii=False), encoding="utf-8")
    apk(
        args.sdk,
        args.jdk,
        ndk,
        args.libraries,
        program,
        out / "apk",
        project=ROOT,
        resource_dirs=[ROOT.parents[2] / "android/app/src/main/res"],
        assets=[
            bundle,
            cert,
            args.libraries / "LICENSE",
            ROOT.parents[2] / "android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png",
            ROOT / "tony_triceps.jpg",
        ],
        filename="CraveWise-Phase3C-debug.apk",
    )
