"""Verify or rebuild the Phase 3D Android ARM64 CPU package using pinned inputs."""

import argparse
import hashlib
import io
import os
import struct
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "backend/research/phase3a/generate.cpp"
PACKAGE = ROOT / "android/app/recipe-runtime"
ASSETS = ROOT / "android/app/src/main/assets/recipe-assistant"
REVISION = "fd6ae4ca1cd5446442f6c2e5e73a2a4c9bc44993"
SOURCE_SHA = "8d8e74c7752af771167d756cbbf501f6c9ba016f050c497d0f3d012fb67389dd"
UPSTREAM_SHA = "4d6b86525ed2c8ae88815793297599105a68b5cbcebef18e8dea1717e8921896"
PHASE3C_SHA = "8607d0012a8b108273fdbbf57a42e884e3821c06c8608594dfd35a66877e238b"
PHASE3C_GENERATOR_SHA = "c65fd777dae1e2b214f273e6067ae229d0d68f38ad2c954e57329b339b400ba4"
EXECUTABLE = "libcwanswer.so"
LIBRARIES = (
    "libllama.so",
    "libggml.so",
    "libggml-base.so",
    *(
        f"libggml-cpu-android_arm{cpu}.so"
        for cpu in ("v8.0_1", "v8.2_1", "v8.2_2", "v8.6_1", "v9.0_1", "v9.2_1", "v9.2_2")
    ),
)
NAMES = (EXECUTABLE, *LIBRARIES)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_elf(name, data):
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    if not header[0].startswith(b"\x7fELF\x02\x01") or header[1:3] != (3, 183):
        raise ValueError(f"{name} must be a little-endian ARM64 ELF (ET_DYN)")
    segments = [
        struct.unpack_from("<IIQQQQQQ", data, i)
        for i in range(header[5], header[5] + header[9] * header[10], header[9])
    ]
    loads = [p for p in segments if p[0] == 1]
    if not loads or any(p[7] < 16384 or (p[2] - p[3]) % 16384 for p in loads):
        raise ValueError(f"{name} lacks 16 KiB aligned ELF segments")
    interpreter = [data[p[2] : p[2] + p[5]] for p in segments if p[0] == 3]
    expected = [b"/system/bin/linker64\x00"] if name == EXECUTABLE else []
    if interpreter != expected:
        raise ValueError(f"{name} has an unexpected program interpreter")


def generator_sha():
    return sha(GENERATOR.read_bytes().replace(b"\r\n", b"\n"))


def pin_text(archive):
    return f"archive.sha256={sha(archive)}\ngenerate.sha256={generator_sha()}\n"


def verify_package(archive):
    with ZipFile(io.BytesIO(archive)) as package:
        expected = [f"arm64-v8a/{name}" for name in sorted(NAMES)]
        if package.namelist() != expected:
            raise ValueError("Unexpected runtime package entries")
        for entry in expected:
            validate_elf(entry.rsplit("/", 1)[1], package.read(entry))


def write_package(libraries, license_bytes):
    archive = io.BytesIO()
    with ZipFile(archive, "w") as package:
        for name, data in sorted(libraries.items()):
            entry = ZipInfo(f"arm64-v8a/{name}")
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            package.writestr(entry, data, ZIP_DEFLATED, compresslevel=9)
    data = archive.getvalue()
    verify_package(data)
    PACKAGE.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    (PACKAGE / "arm64.zip").write_bytes(data)
    (PACKAGE / "pins.properties").write_text(pin_text(data), encoding="ascii", newline="\n")
    (ASSETS / "llama.cpp-LICENSE.txt").write_bytes(license_bytes)


def from_lab(apk):
    if sha(apk.read_bytes()) != PHASE3C_SHA:
        raise ValueError("APK does not match the verified Phase 3C input")
    if generator_sha() != PHASE3C_GENERATOR_SHA:
        raise ValueError("generate.cpp changed; rebuild the executable from the pinned source inputs")
    with ZipFile(apk) as source:
        write_package({name: source.read(f"lib/arm64-v8a/{name}") for name in NAMES}, source.read("assets/LICENSE"))


def source_headers(source, directory):
    if source.is_file():
        with source.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != SOURCE_SHA:
                raise ValueError("The llama.cpp source archive failed SHA-256 verification")
        root = f"llama.cpp-{REVISION}/"
        with tarfile.open(source, "r:gz") as archive:
            for entry in archive:
                name = entry.name.removeprefix(root)
                if entry.isfile() and name.startswith(("include/", "ggml/include/")):
                    target = directory / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.extractfile(entry) as stream:
                        target.write_bytes(stream.read())
        return directory
    revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(source), "status", "--porcelain"], text=True).strip()
    if revision != REVISION or dirty:
        raise ValueError("Use a clean llama.cpp checkout at the pinned revision")
    return source


def rebuild(source, upstream, ndk):
    with upstream.open("rb") as stream:
        archive_sha = hashlib.file_digest(stream, "sha256").hexdigest()
    if archive_sha != UPSTREAM_SHA:
        raise ValueError("The upstream Android ARM64 archive failed SHA-256 verification")
    if ndk.name != "28.2.13676358":
        raise ValueError("Use NDK 28.2.13676358")
    sys.path.insert(0, str(ROOT / "backend"))
    from research.mobile_search.build_native import build

    with tempfile.TemporaryDirectory(prefix="cravewise-recipe-runtime-") as scratch, tarfile.open(upstream, "r:gz") as archive:
        directory = Path(scratch)
        headers = source_headers(source, directory / "headers")
        files = {Path(entry.name).name: entry for entry in archive if entry.isfile()}
        for name in (*LIBRARIES, "LICENSE"):
            with archive.extractfile(files[name]) as stream:
                (directory / name).write_bytes(stream.read())
        program = directory / EXECUTABLE
        build(headers, directory, ndk, program, entry=GENERATOR)
        strip = ndk / "toolchains/llvm/prebuilt/windows-x86_64/bin/llvm-strip.exe"
        for name in NAMES:
            subprocess.run([strip, "--strip-unneeded", directory / name], check=True)
        write_package({name: (directory / name).read_bytes() for name in NAMES}, (directory / "LICENSE").read_bytes())
    (ASSETS / "android-ndk-NOTICE.txt").write_bytes(
        (ndk / "toolchains/llvm/prebuilt/windows-x86_64/NOTICE").read_bytes()
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="verify the repository archive and source pin")
    parser.add_argument("--from-phase3c-apk", type=Path, help="repackage the original verified research APK")
    parser.add_argument("--llama-source", type=Path, help="pinned clean checkout or source.tar.gz")
    parser.add_argument("--llama-archive", type=Path)
    parser.add_argument("--ndk", type=Path, default=Path(os.getenv("LOCALAPPDATA", ".")) / "Android/sdk/ndk/28.2.13676358")
    args = parser.parse_args()
    if args.verify:
        package = (PACKAGE / "arm64.zip").read_bytes()
        verify_package(package)
        if (PACKAGE / "pins.properties").read_text(encoding="ascii") != pin_text(package):
            raise ValueError("The packaged archive or generate.cpp differs from its reviewed pin")
        print(f"Verified {len(NAMES)} ARM64 ELF files and generator source pin ({len(package):,} bytes).")
    elif args.from_phase3c_apk:
        from_lab(args.from_phase3c_apk)
    elif args.llama_source and args.llama_archive:
        rebuild(args.llama_source.resolve(), args.llama_archive.resolve(), args.ndk.resolve())
    else:
        parser.error("Use --verify, --from-phase3c-apk, or both --llama-source and --llama-archive.")
