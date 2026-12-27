#!/usr/bin/env python3
"""Checks the modules directory without building anything.

1. Every modules/*/module.json is valid against schemas/module.schema.json
   (needs the `jsonschema` package; skipped with a notice when it is missing,
   unless --require-schema is given, as in CI).
2. A module's shipped code only includes what it declares: engine headers (`ge/...`), its own
   headers and the headers of modules listed in its `depends`. Its tests (modules/<name>/tests)
   may include any module: `depends` is what a game must list to use the module, so it must not
   grow for the sake of a test.
3. A module contains no platform code: no OS, windowing or graphics headers.
4. SDL is used only inside platform/sdl: no other directory includes an SDL
   header, so the engine never depends on the window library.
5. A module does not use what some of the targets lack: `std::to_chars` and
   `std::from_chars` (missing for floating-point numbers on iOS and WebAssembly,
   a failure that only those CI jobs show).
6. The engine and the modules call ge::math::sin, pow, hypot... (ge/core/math.hpp), never their
   std:: namesakes: the last digits of those depend on the system's library, and a recorded game
   would go astray from one system to another. (Not checked in the tests nor in platform/.)

Usage: scripts/check_modules.py [--require-schema]
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODULES = ROOT / "modules"

INCLUDE = re.compile(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]', re.MULTILINE)
MODULE_HEADER = re.compile(r"^ge/mod/([a-z][a-z0-9_]*)/")
PLATFORM_HEADERS = re.compile(
    r"^(windows\.h|winsock2\.h|unistd\.h|pthread\.h|dlfcn\.h|sys/.*|"
    r"SDL.*|GLFW/.*|GL/.*|OpenGL/.*|vulkan/.*|d3d.*|android/.*|jni\.h|emscripten.*|"
    r"TargetConditionals\.h|mach/.*|Cocoa/.*|UIKit/.*)$"
)
SOURCE_SUFFIXES = {".cpp", ".hpp", ".h", ".cc", ".cxx", ".inl"}


def load_modules():
    modules = {}
    for manifest in sorted(MODULES.glob("*/module.json")):
        modules[manifest.parent.name] = (manifest, json.loads(manifest.read_text()))
    return modules


def check_schema(modules, required):
    try:
        import jsonschema
    except ImportError:
        if required:
            return ["the jsonschema package is required (pip install jsonschema)"]
        print("note: jsonschema is not installed, skipping the schema check")
        return []
    schema = json.loads((ROOT / "schemas" / "module.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)
    problems = []
    for name, (manifest, data) in modules.items():
        for error in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
            where = ".".join(str(part) for part in error.path) or "<root>"
            problems.append(f"{manifest.relative_to(ROOT)}: {where}: {error.message}")
    return problems


def check_includes(modules):
    problems = []
    for name, (manifest, data) in modules.items():
        allowed = {name, *data.get("depends", [])}
        for path in sorted((MODULES / name).rglob("*")):
            if path.suffix not in SOURCE_SUFFIXES or not path.is_file():
                continue
            text = path.read_text()
            for header in INCLUDE.findall(text):
                relative = path.relative_to(ROOT)
                owner = MODULE_HEADER.match(header)
                in_tests = (MODULES / name / "tests") in path.parents
                if owner and owner.group(1) not in allowed and not in_tests:
                    problems.append(
                        f"{relative}: includes {header}, but module '{owner.group(1)}' is not "
                        f"in the depends of '{name}'"
                    )
                if PLATFORM_HEADERS.match(header):
                    problems.append(
                        f"{relative}: includes {header}, which is platform code; modules must "
                        "go through engine interfaces"
                    )
    return problems


CHARCONV = re.compile(r"\b(to_chars|from_chars)\b")


def check_portability(modules):
    problems = []
    for name in modules:
        for path in sorted((MODULES / name).rglob("*")):
            if path.suffix not in SOURCE_SUFFIXES or not path.is_file():
                continue
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if CHARCONV.search(line.split("//")[0]):
                    problems.append(
                        f"{path.relative_to(ROOT)}:{number}: uses std::to_chars or "
                        "std::from_chars, which iOS and WebAssembly lack for floating-point "
                        "numbers; write the number with std::to_string or ge::json"
                    )
    return problems


LIBRARY_MATH = re.compile(
    r"\bstd::(a?(?:sin|cos|tan)h?|atan2|exp2?|expm1|log(?:2|10|1p)?|pow|hypot|cbrt|lerp|"
    r"[te]gamma|lgamma|erfc?)[fl]?\b"
)
LIBRARY_MATH_SCANNED = ["include", "src", "modules"]


def check_same_math():
    problems = []
    for name in LIBRARY_MATH_SCANNED:
        for path in sorted((ROOT / name).rglob("*")):
            relative = path.relative_to(ROOT)
            if path.suffix not in SOURCE_SUFFIXES or not path.is_file():
                continue
            if name == "modules" and "tests" in relative.parts:
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                found = LIBRARY_MATH.search(line.split("//")[0])
                if found:
                    problems.append(
                        f"{relative}:{number}: {found.group(0)} does not give the same last digits "
                        "on every system; use ge::math (ge/core/math.hpp), and add the function "
                        "there if it is missing"
                    )
    return problems


SDL_INCLUDE = re.compile(r'^\s*#\s*include\s*[<"]SDL', re.MULTILINE)
SDL_ALLOWED = ROOT / "platform" / "sdl"
SDL_SCANNED = ["include", "src", "modules", "runner", "tools", "tests", "examples", "games"]


def check_sdl_confined():
    problems = []
    for name in SDL_SCANNED:
        base = ROOT / name
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if path.suffix not in SOURCE_SUFFIXES or not path.is_file():
                continue
            if SDL_INCLUDE.search(path.read_text()):
                problems.append(
                    f"{path.relative_to(ROOT)}: includes an SDL header; SDL may only be used "
                    "inside platform/sdl"
                )
    return problems


def main():
    required = "--require-schema" in sys.argv[1:]
    modules = load_modules()
    problems = (
        check_schema(modules, required)
        + check_includes(modules)
        + check_portability(modules)
        + check_same_math()
        + check_sdl_confined()
    )
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        print(f"{len(problems)} problem(s) found", file=sys.stderr)
        return 1
    print(f"ok: {len(modules)} module(s) checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
