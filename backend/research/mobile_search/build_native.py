"""Build the standalone Android native benchmark against the pinned llama.cpp headers/libraries."""

import argparse
import subprocess
from pathlib import Path


def build(source, libraries, ndk, output, *, contextual=False, entry=None):
    compiler = (
        ndk / "toolchains/llvm/prebuilt/windows-x86_64/bin/aarch64-linux-android28-clang++.cmd"
    )
    subprocess.run(
        [
            str(compiler),
            "-std=c++17",
            "-O3",
            "-fPIE",
            "-pie",
            "-static-libstdc++",
            "-Wl,-z,max-page-size=16384",
            "-Wl,-rpath,$ORIGIN",
            "-I" + str(source / "include"),
            "-I" + str(source / "ggml/include"),
            str(
                entry
                or (
                    Path(__file__).parent.parent / "mobile_context/context.cpp"
                    if contextual
                    else Path(__file__).with_name("search.cpp")
                )
            ),
            "-L" + str(libraries),
            "-lllama",
            "-lggml",
            "-lggml-base",
            "-o",
            str(output),
        ],
        check=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "libraries", "ndk", "output"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--contextual", action="store_true")
    build(**vars(parser.parse_args()))
