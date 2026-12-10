"""Build a claude.ai upload zip for one skill in ./skills/.

    python scripts/build_skill_zip.py [skill-folder]   # default: rugby-session-coach

Writes dist/<skill-folder>.zip (git-ignored). The zip holds one folder,
<skill-folder>/, with SKILL.md and references/, so the same files serve the
MCP tool, a Claude Code skill and a claude.ai upload.

claude.ai refuses frontmatter keys outside its own set, so the zipped SKILL.md
keeps only those keys. MCP-only keys (persona) and Claude Code-only keys
(argument-hint) stay in the source file and are dropped from the zip copy.
evals/ is left out: it is for testing, not for the skill at run time.
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
DIST_DIR = ROOT / "dist"

# Frontmatter keys claude.ai accepts on upload.
CLAUDE_AI_KEYS = {"name", "description", "license", "allowed-tools", "metadata"}
EXCLUDE_DIRS = {"evals", "__pycache__"}
MAX_DESCRIPTION = 1024
FIXED_DATE = (2026, 1, 1, 0, 0, 0)  # same bytes for the same files


def claude_ai_skill_md(text: str) -> str:
    """Return SKILL.md with frontmatter cut down to the claude.ai keys."""
    lines = text.lstrip("﻿").splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise SystemExit("SKILL.md has no frontmatter")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise SystemExit("SKILL.md frontmatter is not closed") from None

    kept, keep_block = [], False
    for line in lines[1:end]:
        if line[:1] in (" ", "\t") and line.strip():
            if keep_block:  # continuation of a nested key such as metadata
                kept.append(line)
            continue
        key = line.partition(":")[0].strip()
        keep_block = key in CLAUDE_AI_KEYS
        if keep_block:
            kept.append(line)

    keys = {line.partition(":")[0].strip() for line in kept if line[:1] not in (" ", "\t")}
    for required in ("name", "description"):
        if required not in keys:
            raise SystemExit(f"SKILL.md frontmatter has no '{required}'")
    description = next(
        line.partition(":")[2].strip() for line in kept if line.startswith("description:")
    )
    if len(description) > MAX_DESCRIPTION:
        raise SystemExit(f"description is {len(description)} chars; claude.ai allows {MAX_DESCRIPTION}")
    if "<" in description or ">" in description:
        raise SystemExit("description must not contain angle brackets")

    return "".join([lines[0], *kept, lines[end], *lines[end + 1:]])


def build(folder: str) -> Path:
    skill_dir = SKILLS_DIR / folder
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        raise SystemExit(f"no SKILL.md at {skill_md.relative_to(ROOT)}")

    DIST_DIR.mkdir(exist_ok=True)
    out = DIST_DIR / f"{folder}.zip"
    files = sorted(
        p for p in skill_dir.rglob("*")
        if p.is_file() and not EXCLUDE_DIRS.intersection(p.relative_to(skill_dir).parts)
    )
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            arcname = f"{folder}/{path.relative_to(skill_dir).as_posix()}"
            if path == skill_md:
                data = claude_ai_skill_md(path.read_text(encoding="utf-8")).encode("utf-8")
            else:
                data = path.read_bytes()
            info = zipfile.ZipInfo(arcname, date_time=FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, data)
    return out


def main() -> None:
    folder = sys.argv[1] if len(sys.argv) > 1 else "rugby-session-coach"
    out = build(folder)
    with zipfile.ZipFile(out) as zf:
        names = zf.namelist()
    print(f"Wrote {out.relative_to(ROOT).as_posix()} ({len(names)} files)")
    for name in names:
        print(f"  {name}")


if __name__ == "__main__":
    main()
