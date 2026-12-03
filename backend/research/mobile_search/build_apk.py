"""Assemble an isolated, debug-only arm64 benchmark APK using the local Android SDK."""

import argparse
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent


def build(
    sdk,
    jdk,
    ndk,
    libraries,
    executable,
    out,
    contextual=None,
    *,
    project=ROOT,
    assets=(),
    resource_dirs=(),
    filename="mobile-study.apk",
):
    out.mkdir(parents=True, exist_ok=True)
    tools = sdk / "build-tools/36.0.0"
    platform = sdk / "platforms/android-36/android.jar"
    classes = out / "classes"
    classes.mkdir(exist_ok=True)
    subprocess.run(
        [
            jdk / "bin/javac.exe",
            "-encoding",
            "UTF-8",
            "--release",
            "8",
            "-classpath",
            platform,
            "-d",
            classes,
            *sorted(project.glob("*.java")),
        ],
        check=True,
        cwd=out,
    )
    env = dict(os.environ, JAVA_HOME=str(jdk))
    subprocess.run(
        [
            tools / "d8.bat",
            "--min-api",
            "28",
            "--lib",
            platform,
            "--output",
            out,
            *classes.rglob("*.class"),
        ],
        env=env,
        check=True,
    )
    apk = out / "unsigned.apk"
    compiled = []
    for index, directory in enumerate(resource_dirs):
        resources = out / f"resources-{index}.zip"
        subprocess.run(
            [tools / "aapt2.exe", "compile", "--dir", directory, "-o", resources], check=True
        )
        compiled.append(resources)
    subprocess.run(
        [
            tools / "aapt2.exe",
            "link",
            "-I",
            platform,
            "--manifest",
            project / "AndroidManifest.xml",
            *compiled,
            "-o",
            apk,
        ],
        check=True,
    )
    subset = [libraries / name for name in ("libllama.so", "libggml.so", "libggml-base.so")]
    subset.extend(sorted(libraries.glob("libggml-cpu-*.so")))
    strip = ndk / "toolchains/llvm/prebuilt/windows-x86_64/bin/llvm-strip.exe"
    with zipfile.ZipFile(apk, "a") as archive:
        archive.write(out / "classes.dex", "classes.dex")
        for asset in assets:
            archive.write(asset, "assets/" + asset.name, compress_type=zipfile.ZIP_DEFLATED)
        for origin in [executable, *([contextual] if contextual else []), *subset]:
            staged = out / origin.name
            shutil.copyfile(origin, staged)
            subprocess.run([strip, "--strip-unneeded", staged], check=True)
            archive.write(
                staged, f"lib/arm64-v8a/{origin.name}", compress_type=zipfile.ZIP_DEFLATED
            )
    aligned = out / "aligned.apk"
    subprocess.run([tools / "zipalign.exe", "-f", "4", apk, aligned], check=True)
    key = out / "research-only.jks"
    if not key.exists():
        subprocess.run(
            [
                jdk / "bin/keytool.exe",
                "-genkeypair",
                "-keyalg",
                "RSA",
                "-keysize",
                "2048",
                "-alias",
                "research",
                "-keystore",
                key,
                "-dname",
                "CN=Local Research",
                "-validity",
                "365",
                "-storepass",
                "android",
                "-keypass",
                "android",
            ],
            check=True,
        )
    signed = out / filename
    subprocess.run(
        [
            tools / "apksigner.bat",
            "sign",
            "--ks",
            key,
            "--ks-pass",
            "pass:android",
            "--out",
            signed,
            aligned,
        ],
        check=True,
        env=env,
    )
    subprocess.run([tools / "apksigner.bat", "verify", signed], check=True, env=env)
    print(f"Research APK: {signed.stat().st_size} bytes")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("sdk", "jdk", "ndk", "libraries", "executable", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--contextual", type=Path)
    build(**vars(p.parse_args()))
