"""Run the Phase 3D.2 fixture through RecipeChat and the b8860 CPU generator."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PHASE3A = HERE.parent / "phase3a"
BUILD = ROOT / "build/phase3d2"
CPU = BUILD / "assets/cpu"


def native_launcher(work, source, native_headers):
    """Build the shipped generator with Windows process and I/O primitives."""
    # Fail on source drift rather than silently build a partially adapted launcher.
    replacements = [
        (
            "#include <arpa/inet.h>\n#include <signal.h>\n#include <sys/prctl.h>\n"
            "#include <sys/resource.h>\n#include <unistd.h>",
            """#define NOMINMAX
#include <windows.h>
#include <psapi.h>
#include <fcntl.h>
#include <io.h>
#include <cstdlib>""",
        ),
        ("value = ntohl(value);", "value = _byteswap_ulong(value);"),
        (
            "bool allowed(llama_sampler* syntax, llama_token token, float logit) {",
            "bool allowed(llama_sampler* syntax, llama_token token, float logit) {\n"
            "    if (!syntax) return true;",
        ),
        (
            "if (argc != 3 || prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() == 1) return 2;",
            "if (argc != 3 || _setmode(_fileno(stdin), _O_BINARY) == -1 ||\n"
            "        _setmode(_fileno(stdout), _O_BINARY) == -1) return 2;",
        ),
        (
            "const std::string path(argv[0]);\n"
            "    ggml_backend_load_all_from_path(path.substr(0, path.rfind('/')).c_str());",
            'const char* path = std::getenv("CW_COMPARE_CPU_DIR");\n'
            "    if (!path) return 2;\n"
            '    const bool probe = std::getenv("CW_COMPARE_RAW_PROBE") != nullptr;\n'
            "    ggml_backend_load_all_from_path(path);",
        ),
        ("std::clamp(sysconf(_SC_NPROCESSORS_ONLN), 1L, 4L)", "4"),
        (
            "rusage usage{};\n        getrusage(RUSAGE_SELF, &usage);",
            "PROCESS_MEMORY_COUNTERS usage{};\n"
            "        if (!K32GetProcessMemoryInfo(GetCurrentProcess(), &usage, sizeof(usage)))\n"
            '            throw std::runtime_error("cannot measure peak working set");',
        ),
        ("turn, getpid(),", "turn, static_cast<int>(GetCurrentProcessId()),"),
        ("usage.ru_maxrss,", "static_cast<long>(usage.PeakWorkingSetSize / 1024),"),
        (
            "auto* syntax = llama_sampler_init_grammar",
            "auto* syntax = probe ? nullptr : llama_sampler_init_grammar",
        ),
        (
            'if (!syntax) throw std::runtime_error("grammar unavailable");\n'
            "        llama_sampler_chain_add(sampler.get(), syntax);",
            'if (!syntax && !probe) throw std::runtime_error("grammar unavailable");\n'
            "        if (syntax) llama_sampler_chain_add(sampler.get(), syntax);",
        ),
        (
            "int count = 0, complete_tokens = 0;",
            "int count = 0, complete_tokens = 0;\n        bool rejected = false;",
        ),
        (
            'if (grounded || complete_tokens == 0) throw std::runtime_error("incomplete answer");',
            "if (probe) break;\n"
            "                if (grounded || complete_tokens == 0) { rejected = true; break; }",
        ),
        (
            '\\"context_tokens\\":%u,\\"context_ms\\":%.2f}\\n",',
            '\\"context_tokens\\":%u,\\"context_ms\\":%.2f,\\"rejected\\":%s}\\n",',
        ),
        (
            "llama_n_ctx(ctx.get()), context_ms);",
            'llama_n_ctx(ctx.get()), context_ms, rejected ? "true" : "false");',
        ),
        (
            "std::fwrite(answer.data(), 1, answer.size(), stdout);",
            "std::fwrite(answer.data(), 1, answer.size(), stdout);\n"
            '        if (rejected) throw std::runtime_error("incomplete answer");',
        ),
    ]
    original = source
    for before, after in replacements:
        if source.count(before) != 1:
            raise ValueError(f"Shipped generator changed around {before!r}")
        source = source.replace(before, after)
    (work / "generate-host.cpp").write_text(source, encoding="utf-8")

    program_files = Path(os.environ["ProgramFiles"])
    program_files_x86 = Path(os.environ["ProgramFiles(x86)"])
    compilers = sorted((program_files / "Microsoft Visual Studio").glob("*/*/VC/Tools/MSVC/*"))
    compilers += sorted((program_files_x86 / "Microsoft Visual Studio").glob("*/*/VC/Tools/MSVC/*"))
    msvc = next((path for path in compilers if (path / "bin/Hostx64/x64/cl.exe").is_file()), None)
    if msvc is None:
        raise FileNotFoundError("No local MSVC x64 compiler found")
    kits = program_files_x86 / "Windows Kits/10"
    sdk = max(
        path.name
        for path in (kits / "Include").iterdir()
        if (kits / "Lib" / path.name / "um/x64/kernel32.lib").is_file()
    )
    compiler = msvc / "bin/Hostx64/x64"
    env = os.environ | {
        "PATH": os.pathsep.join((str(compiler), os.environ["PATH"])),
        "INCLUDE": os.pathsep.join(
            str(p)
            for p in (
                msvc / "include",
                *(kits / "Include" / sdk / d for d in ("ucrt", "shared", "um")),
            )
        ),
        "LIB": os.pathsep.join(
            str(p)
            for p in (msvc / "lib/x64", *(kits / "Lib" / sdk / d / "x64" for d in ("ucrt", "um")))
        ),
    }
    symbols = set(re.findall(r"(?:&|\b)((?:llama|ggml)_\w+)\s*(?=\()", original))
    symbols.update(re.findall(r"&((?:llama|ggml)_\w+)\b", original))
    libraries = []
    # Windows resolves the release's imports from the executable directory in this workspace.
    for name in ("llama", "ggml", "ggml-base"):
        shutil.copyfile(CPU / f"{name}.dll", work / f"{name}.dll")
    for name in ("llama", "ggml"):
        exports = "\n".join(sorted(symbol for symbol in symbols if symbol.startswith(name + "_")))
        (work / f"{name}.def").write_text(
            f"LIBRARY {name}.dll\nEXPORTS\n{exports}\n", encoding="ascii"
        )
        library = f"{name}.lib"
        subprocess.run(
            [
                compiler / "lib.exe",
                "/nologo",
                "/machine:x64",
                f"/def:{name}.def",
                f"/out:{library}",
            ],
            cwd=work,
            env=env,
            check=True,
        )
        libraries.append(library)
    launcher = work / "generate-host.exe"
    subprocess.run(
        [
            compiler / "cl.exe",
            "/nologo",
            "/EHsc",
            "/W3",
            "/O2",
            "/MT",
            "/std:c++17",
            "/utf-8",
            f"/I{native_headers / 'include'}",
            f"/I{native_headers / 'ggml/include'}",
            "generate-host.cpp",
            f"/Fe:{launcher}",
            *libraries,
        ],
        cwd=work,
        env=env,
        check=True,
    )
    return launcher


def java_bridge(work, jar):
    if (
        hashlib.sha256(jar.read_bytes()).hexdigest()
        != "dfb7bae2f404cfe0b72b4d23944698cb716b7665171812a0a4d0f5926c0fac79"
    ):
        raise ValueError("Expected the pinned Android-compatible org.json jar")
    # Only platform shims. The actual application router and validators compile below.
    platform = {
        "SystemClock": """package android.os;
            public class SystemClock {
                public static long elapsedRealtime() { return System.nanoTime() / 1000000L; }
            }""",
        "TextUtils": """package android.text;
            public class TextUtils {
                public static String join(CharSequence sep, Iterable<?> items) {
                    java.util.StringJoiner result = new java.util.StringJoiner(sep);
                    for (Object item : items) result.add(String.valueOf(item));
                    return result.toString();
                }
            }""",
        "LocalModel": """package dev.cravewise.recipeqa;
            abstract class LocalModel {
                interface Progress { void show(String stage); }
                abstract org.json.JSONObject generate(String recipe, org.json.JSONArray turns,
                    String input, java.util.concurrent.ScheduledExecutorService timer,
                    Progress progress) throws Exception;
            }""",
    }
    stubs = []
    for name, text in platform.items():
        path = work / (name + ".java")
        path.write_text(text, encoding="utf8")
        stubs.append(path)
    app = [PHASE3A / f"{name}.java" for name in ("RecipeChat", "RecipeAnswer", "RecipePassages")]
    subprocess.run(
        [
            "javac",
            "-encoding",
            "UTF-8",
            "-classpath",
            str(jar),
            "-d",
            work,
            *stubs,
            *app,
            HERE / "HostCompare.java",
        ],
        check=True,
    )
    return os.pathsep.join(map(str, (work, jar)))


def fixtures():
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    for case in questions:
        evidence = dict(case.get("relevant_passages", {}))
        for index, original in enumerate(case.get("relevant_ingredients", []), 1):
            evidence[f"I{index}"] = original
        case["evidence"] = evidence
    return questions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument(
        "--llama-source",
        type=Path,
        required=True,
        help="b8860 source tree with include/ and ggml/include/",
    )
    parser.add_argument("--android-json", type=Path, default=BUILD / "assets/android-json.jar")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", args.label):
        parser.error(
            "--label must be a filename stem containing letters, digits, underscores or hyphens"
        )
    model = args.model.resolve(strict=True)
    work = BUILD / f"host-{args.label}"
    work.mkdir(parents=True, exist_ok=True)
    version = subprocess.check_output(
        [CPU / "llama-server.exe", "--version"], stderr=subprocess.STDOUT, text=True
    )
    if "version: 8860 (fd6ae4ca1)" not in version:
        raise ValueError("Expected the staged b8860 x64 CPU binaries")
    generate = (PHASE3A / "generate.cpp").read_text(encoding="utf-8")
    launcher = native_launcher(work, generate, args.llama_source.resolve())
    classpath = java_bridge(work, args.android_json.resolve())
    cases = fixtures()
    fixture = work / "fixtures.json"
    fixture.write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    output = BUILD / f"{args.label}.json"
    temporary = output.with_suffix(".json.tmp")
    result = {
        "label": args.label,
        "model": str(model),
        "model_bytes": model.stat().st_size,
        "llama_cpp": version.strip().splitlines()[-2:],
        "threads": 4,
        "memory_mode": "compact",
        "generator_sha256": hashlib.sha256(generate.encode()).hexdigest(),
        "semantics": {
            "cold": "Fresh process per conversation. Windows file cache is uncontrolled.",
            "warm": "Same generator process and eligible KV prefix for the T01 to T02 follow-up.",
            "timing": "TTFT includes model load on cold turns. Decode time follows the first "
            "token. Display timing includes transport, routing and verification.",
            "rss": "Peak Windows generator working set in KiB, including mapped pages.",
            "context": "Dynamic KV capacity up to 2304 tokens. Open-answer budget is 1024.",
            "rejected": "A truncated draft is recorded before the app's UNKNOWN fallback.",
            "raw_mandarin_probe": "When T05 yields no completed Chinese draft, repeat without "
            "the grammar and request Mandarin explicitly. This diagnostic has no displayed reply.",
        },
        "cases": [],
    }
    env = os.environ | {
        "PATH": str(CPU) + os.pathsep + os.environ["PATH"],
        "CW_COMPARE_CPU_DIR": str(CPU),
    }
    command = [
        "java",
        "-ea",
        "-cp",
        classpath,
        "dev.cravewise.recipeqa.HostCompare",
        launcher,
        model,
        fixture,
    ]
    with subprocess.Popen(command, env=env, stdout=subprocess.PIPE, encoding="utf-8") as java:
        for fixture_case in cases:
            row = json.loads(next(java.stdout))
            if row["id"] != fixture_case["id"]:
                raise ValueError("Result case does not match fixture order")
            result["cases"].append(fixture_case | row)
            print(f"{row['id']}: {len(row['generation'])} generator calls", flush=True)
        probe = java.stdout.read().strip()
        if probe:
            result["mandarin_probe"] = json.loads(probe)
        if java.wait() != 0:
            raise subprocess.CalledProcessError(java.returncode, command)
    with model.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    result["model_sha256"] = digest.hexdigest()
    temporary.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(output)
    print(output, flush=True)


if __name__ == "__main__":
    main()
