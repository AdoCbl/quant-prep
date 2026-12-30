"""Run every Python and C++ code block in the notes and compare with the output shown on the page.

A block's expected output is the ```text block that directly follows it (with at most a short
line such as "Output:" in between). Rules:
- Python blocks run on their own, each in a fresh interpreter. A block that needs a library this
  project does not install (anthropic, langchain, trl, pypdf, mlx...) is reported as skipped; those
  pages have runnable scripts in notes/6-ml-ai/scripts/.
- C++ blocks with a main() are compiled with -std=c++23 -Wall -Wextra -Wpedantic -Werror and run
  under AddressSanitizer and UndefinedBehaviorSanitizer (blocks whose first line says "benchmark"
  are built with -O2 instead). Blocks without main() are only syntax-checked.
- Blocks can use the tested code: C++ can #include headers from code/cpp and examples/*/cpp, and
  Python can import modules from examples/*/python (both are on the search path).
- A block whose first line is "// excerpt from <file>" (C++) or "# excerpt from <file>" (Python) is
  not run: the rest of the block must appear word for word in that file, so the page cannot drift
  from the tested code.
- Blocks that time things or race threads print different numbers on every run. For those, a
  difference only in the numbers is a note, not a failure.

Run from the repo root:  uv run python tools/check_code_blocks.py [path-filter]
"""

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FENCE_OPEN = re.compile(r"^(\s*)```([\w+]*)\s*$")
FENCE_CLOSE = re.compile(r"^\s*```\s*$")
VARYING = re.compile(r"perf_counter|timeit|time\.time|threading|Thread\(|cProfile|benchmark|chrono", re.IGNORECASE)
NUMBER = re.compile(r"[-+]?\d[\d,]*\.?\d*(e[-+]?\d+)?")
FILE_REF = re.compile(r"\b\w+\.py:(\d+)")
EXCERPT = re.compile(r"^\s*(?://|#) excerpt from ((?:code|examples)/\S+)\s*$")
CPP_INCLUDE = [ROOT / "code" / "cpp", *sorted(ROOT.glob("examples/*/cpp"))]
PY_PATH = ":".join(str(d) for d in sorted(ROOT.glob("examples/*/python")))
CPP_HEADERS = "#include <algorithm>\n#include <concepts>\n#include <vector>\n"


def blocks(md: Path) -> list[dict]:
    lines = md.read_text().split("\n")
    out, i = [], 0
    while i < len(lines):
        m = FENCE_OPEN.match(lines[i])
        if not m:
            i += 1
            continue
        indent, lang, start, body = len(m.group(1)), m.group(2), i, []
        i += 1
        while i < len(lines) and not FENCE_CLOSE.match(lines[i]):
            body.append(lines[i][indent:] if not lines[i][:indent].strip() else lines[i])
            i += 1
        out.append({"lang": lang, "line": start + 1, "end": i + 1, "code": "\n".join(body)})
        i += 1
    for k, b in enumerate(out):
        nxt = out[k + 1] if k + 1 < len(out) else None
        gap = "\n".join(lines[b["end"] : nxt["line"] - 1]) if nxt else ""
        ok = nxt and nxt["lang"] in ("text", "") and len(gap.strip()) < 40
        b["expected"] = nxt["code"] if ok else None
    return out


def compare(actual: str, expected: str | None, varying: bool) -> str:
    if expected is None:
        return "ok"
    a = [FILE_REF.sub(r"<file>.py:\1", s.rstrip()) for s in actual.strip().split("\n")]
    e = [FILE_REF.sub(r"<file>.py:\1", s.rstrip()) for s in expected.strip().split("\n")]
    if a == e:
        return "ok"
    def mask(s: str) -> str:
        return " ".join(NUMBER.sub("#", s).split())  # numbers and column padding may vary

    masked = [mask(s) for s in a] == [mask(s) for s in e]
    if varying and masked:
        return "numbers vary (timing or threads)"
    diff = next(f"page: {x!r}\n      got:  {y!r}" for x, y in zip(e + [""] * len(a), a + [""] * len(e)) if x != y)
    return "FAIL output differs\n      " + diff


def run_python(code: str, tmp: Path) -> tuple[str, str]:
    src = tmp / "block.py"
    src.write_text(code)
    env = {**os.environ, "PYTHONPATH": PY_PATH}
    p = subprocess.run([sys.executable, str(src)], capture_output=True, text=True, timeout=300, cwd=tmp,
                       check=False, env=env)
    if p.returncode:
        last = p.stderr.strip().split("\n")[-1]
        if last.startswith("ModuleNotFoundError"):
            return "", "skip " + last.split(": ", 1)[1]
        return "", "FAIL " + last
    return p.stdout, ""


def run_cpp(code: str, tmp: Path) -> tuple[str, str]:
    has_main = "int main" in code
    src, exe = tmp / "block.cpp", tmp / "block"
    src.write_text(code if has_main else CPP_HEADERS + code)
    bench = "benchmark" in code.split("\n")[0].lower()
    flags = ["-O2"] if bench else ["-O1", "-g", "-fsanitize=address,undefined"]
    if not has_main:
        flags = ["-fsyntax-only"]
    cmd = ["clang++", "-std=c++23", "-Wall", "-Wextra", "-Wpedantic", "-Werror", "-pthread",
           *(f"-I{d}" for d in CPP_INCLUDE), *flags, str(src)]
    if has_main:
        cmd += ["-o", str(exe)]
    c = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if c.returncode and not has_main:  # a statement fragment: check it inside a function body
        src.write_text(CPP_HEADERS + "int main() {\n    std::vector<int> v;\n" + code + "\n}\n")
        c = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if c.returncode:
        return "", "FAIL compile: " + c.stderr.strip().split("\n")[0]
    if not has_main:
        return "", ""
    r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=300, check=False)
    if r.returncode or r.stderr.strip():
        return "", f"FAIL exit {r.returncode}: {r.stderr.strip()[:200]}"
    return r.stdout, ""


def check_excerpt(code: str) -> str:
    first, _, rest = code.partition("\n")
    target = ROOT / EXCERPT.match(first).group(1)
    if not target.exists():
        return f"FAIL excerpt source {target.relative_to(ROOT)} not found"
    return "ok" if rest.strip("\n") in target.read_text() else f"FAIL excerpt differs from {target.relative_to(ROOT)}"


def main() -> int:
    pattern = sys.argv[1] if len(sys.argv) > 1 else ""
    counts = {"ok": 0, "skip": 0, "note": 0, "fail": 0}
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        for md in sorted((ROOT / "notes").rglob("*.md")):
            rel = md.relative_to(ROOT)
            if pattern not in str(rel):
                continue
            earlier_py: list[str] = []
            for b in blocks(md):
                runner = {"python": run_python, "cpp": run_cpp}.get(b["lang"])
                if runner is None:
                    continue
                if EXCERPT.match(b["code"].partition("\n")[0]):
                    result = check_excerpt(b["code"])
                    kind = "ok" if result == "ok" else "fail"
                    counts[kind] += 1
                    if kind != "ok":
                        print(f"{rel}:{b['line']} [cpp] {result}")
                    continue
                out, err = runner(b["code"], tmp)
                if b["lang"] == "python" and err.startswith("FAIL NameError") and earlier_py:
                    # a block that continues the previous ones on the page: run them together
                    before, err_before = run_python("\n\n".join(earlier_py), tmp)
                    out, err = run_python("\n\n".join([*earlier_py, b["code"]]), tmp)
                    err = err or err_before
                    out = out.removeprefix(before)
                if b["lang"] == "python":
                    earlier_py.append(b["code"])
                result = err or compare(out, b["expected"], bool(VARYING.search(b["code"])))
                kind = ("fail" if result.startswith("FAIL") else "skip" if result.startswith("skip")
                        else "ok" if result == "ok" else "note")
                counts[kind] += 1
                if kind != "ok":
                    print(f"{rel}:{b['line']} [{b['lang']}] {result}")
    print(", ".join(f"{v} {k}" for k, v in counts.items()))
    return 1 if counts["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
