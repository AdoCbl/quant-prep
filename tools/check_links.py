"""Check every relative link in the wiki: the target file exists and any #anchor matches a heading.

Run from the repo root:  uv run python tools/check_links.py
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r'(?:\]\(|(?:src|srcset|href)=")([^)"\s]+)')
INLINE_CODE = re.compile(r"`[^`\n]+`")
FENCE = re.compile(r"^(```|~~~).*?^\1", re.DOTALL | re.MULTILINE)


def slug(heading: str) -> str:
    """GitHub's anchor rule: lowercase, drop punctuation, spaces to hyphens."""
    h = re.sub(r"`|\*\*|\[|\]\([^)]*\)", "", heading.strip().lower())
    h = re.sub(r"[^\w\- ]", "", h)
    return h.replace(" ", "-")


def anchors(md: Path) -> set[str]:
    text = FENCE.sub("", md.read_text())
    seen: dict[str, int] = {}
    out = set()
    for h in re.findall(r"^#{1,6} (.+)$", text, re.MULTILINE):
        s = slug(h)
        n = seen.get(s, 0)
        seen[s] = n + 1
        out.add(s if n == 0 else f"{s}-{n}")
    return out | set(re.findall(r'<a id="([^"]+)"', text))


def main() -> int:
    bad = []
    files = [p for p in ROOT.rglob("*.md") if not any(x.startswith(".") for x in p.parts)]
    for md in files:
        text = INLINE_CODE.sub("", FENCE.sub("", md.read_text()))
        for target in LINK.findall(text):
            if re.match(r"^[a-z]+:", target):
                continue
            path, _, frag = target.partition("#")
            dest = (md.parent / path).resolve() if path else md
            if not dest.exists():
                bad.append(f"{md.relative_to(ROOT)}: missing {target}")
            elif frag and dest.suffix == ".md" and frag not in anchors(dest):
                bad.append(f"{md.relative_to(ROOT)}: no anchor {target}")
    print("\n".join(bad) or f"all links ok in {len(files)} files")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
