"""Publish the skills in ./skills/: zips for claude.ai, copies for Claude Code.

    python scripts/build_skill_zip.py [skill-folder]   # one zip; default: rugby-session-coach
    python scripts/build_skill_zip.py --all            # a zip for every skill
    python scripts/build_skill_zip.py --install DIR [--check | --force]

Zips go to dist/<skill-folder>.zip (git-ignored). Each holds one folder,
<skill-folder>/, with SKILL.md and the files beside it, so the same files serve
the MCP tool, a Claude Code skill and a claude.ai upload.

claude.ai refuses frontmatter keys outside its own set, so the zipped SKILL.md
keeps only those keys. MCP-only keys (persona) and Claude Code-only keys
(argument-hint) stay in the source file and are dropped from the zip copy.
evals/ is left out: it is for testing, not for the skill at run time.

--install copies each skill, SKILL.md unchanged, to DIR/<skill-folder> and
reports it as new, same or differs. A copy that differs is left alone unless
--force is given; then the old copy is moved to DIR/.replaced-<timestamp>/.
Nothing is written through a symlink. --check reports and changes nothing.

Exit code: 0 when every skill was built, installed or already the same;
1 when one was refused or still differs (or, with --check, is not the same).
"""
import argparse
import os
import shutil
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
DIST_DIR = ROOT / "dist"

# Frontmatter keys claude.ai accepts on upload.
CLAUDE_AI_KEYS = {"name", "description", "license", "allowed-tools", "metadata"}
EXCLUDE_DIRS = {"evals", "__pycache__"}
MAX_DESCRIPTION = 1024
FIXED_DATE = (2026, 1, 1, 0, 0, 0)  # same bytes for the same files


class Refused(Exception):
    """A skill or folder this script will not publish, with the reason."""


def claude_ai_skill_md(text: str, folder: str) -> str:
    """Check SKILL.md and return it with frontmatter cut down to the claude.ai keys."""
    lines = text.lstrip("\ufeff").splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise Refused("SKILL.md has no frontmatter")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise Refused("SKILL.md frontmatter is not closed") from None

    kept, values, keep_block = [], {}, False
    for line in lines[1:end]:
        if line[:1] in (" ", "\t") and line.strip():
            if keep_block:  # continuation of a nested key such as metadata
                kept.append(line)
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        keep_block = key in CLAUDE_AI_KEYS
        if keep_block:
            kept.append(line)
            values[key] = value.strip().strip("\"'")

    for required in ("name", "description"):
        if not values.get(required):
            raise Refused(f"SKILL.md frontmatter has no '{required}'")
    if values["name"] != folder:
        raise Refused(f"SKILL.md name '{values['name']}' differs from its folder '{folder}'")
    description = values["description"]
    if len(description) > MAX_DESCRIPTION:
        raise Refused(f"description is {len(description)} chars; claude.ai allows {MAX_DESCRIPTION}")
    if "<" in description or ">" in description:
        raise Refused("description must not contain angle brackets")

    return "".join([lines[0], *kept, lines[end], *lines[end + 1:]])


def all_skills() -> list[str]:
    return sorted(p.parent.name for p in SKILLS_DIR.glob("*/SKILL.md"))


def load_skill(folder: str) -> tuple[dict[str, Path], str]:
    """Return the skill's files by relative path, and its SKILL.md for claude.ai.

    Raises Refused if the skill is not fit to publish.
    """
    skill_dir = SKILLS_DIR / folder
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        raise Refused(f"no SKILL.md in skills/{folder}")
    text = claude_ai_skill_md(skill_md.read_text(encoding="utf-8"), folder)
    files = {}
    for path in skill_dir.rglob("*"):
        rel = path.relative_to(skill_dir)
        if path.is_file() and not EXCLUDE_DIRS.intersection(rel.parts):
            files[rel.as_posix()] = path
    return dict(sorted(files.items())), text


def build(folder: str) -> Path:
    files, skill_md_text = load_skill(folder)
    DIST_DIR.mkdir(exist_ok=True)
    out = DIST_DIR / f"{folder}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel, path in files.items():
            data = skill_md_text.encode("utf-8") if rel == "SKILL.md" else path.read_bytes()
            info = zipfile.ZipInfo(f"{folder}/{rel}", date_time=FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3  # else Windows and Linux builds differ
            info.external_attr = 0o644 << 16
            zf.writestr(info, data)
    return out


def is_linked(path: Path) -> bool:
    """True if path, or any folder above it, is a symlink or a Windows junction."""
    return os.path.normcase(os.path.realpath(path)) != os.path.normcase(os.path.abspath(path))


def is_same(files: dict[str, Path], dest: Path) -> bool:
    """True if dest holds exactly these files, byte for byte, and no symlinks."""
    if not dest.is_dir():
        return False
    found = {}
    for path in dest.rglob("*"):
        rel = path.relative_to(dest)
        if "__pycache__" in rel.parts:  # left by running the skill's scripts
            continue
        if path.is_symlink():
            return False
        if not path.is_dir():
            found[rel.as_posix()] = path
    return found.keys() == files.keys() and all(
        found[rel].read_bytes() == path.read_bytes() for rel, path in files.items()
    )


def make_replaced_dir(target: Path) -> Path:
    """Create a fresh DIR/.replaced-<timestamp>/, never reusing an existing one."""
    base = f".replaced-{datetime.now():%Y%m%d-%H%M%S}"
    for n in range(1, 100):
        path = target / (base if n == 1 else f"{base}-{n}")
        try:
            path.mkdir()
            return path
        except FileExistsError:
            continue
    raise Refused(f"cannot create {base} in {target}")


def copy_skill(files: dict[str, Path], dest: Path, replaced: Path | None) -> None:
    """Copy to a staging folder, move any old copy to replaced, then rename into place."""
    staging = Path(tempfile.mkdtemp(prefix=".installing-", dir=dest.parent))
    try:
        new = staging / dest.name
        for rel, source in files.items():
            path = new / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, path)
        if replaced:
            dest.rename(replaced / dest.name)
        new.rename(dest)
    finally:
        shutil.rmtree(staging)


def install(folders: list[str], target: Path, check: bool = False, force: bool = False) -> bool:
    """Install skills into target, printing one line each. Return True if all is well."""
    target = Path(os.path.abspath(target.expanduser()))
    if is_linked(target):
        raise Refused(
            f"{target} is, or is under, a symlink; to install there, name the real folder: "
            f"{os.path.realpath(target)}"
        )
    if target == SKILLS_DIR or SKILLS_DIR in target.parents:
        raise Refused(f"{target} is this repo's own skills folder")
    if target.exists() and not target.is_dir():
        raise Refused(f"{target} is not a folder")

    ok, replaced = True, None
    for folder in folders:
        dest = target / folder
        try:
            files, _ = load_skill(folder)
            if is_linked(dest):
                raise Refused(f"{dest} is a symlink; left alone")
        except Refused as reason:
            print(f"refused  {folder}: {reason}")
            ok = False
            continue

        if not os.path.lexists(dest):
            status = "new"
        elif is_same(files, dest):
            print(f"same     {folder}")
            continue
        else:
            status = "differs"

        if check:
            print(f"{status:<8} {folder}")
            ok = False
        elif status == "new":
            target.mkdir(parents=True, exist_ok=True)
            copy_skill(files, dest, None)
            print(f"new      {folder}: installed")
        elif force:
            replaced = replaced or make_replaced_dir(target)
            copy_skill(files, dest, replaced)
            print(f"differs  {folder}: replaced; old copy in {replaced / folder}")
        else:
            print(f"differs  {folder}: left alone; --force replaces it")
            ok = False
    return ok


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Publish skills: zips for claude.ai, copies for Claude Code.")
    what = parser.add_mutually_exclusive_group()
    what.add_argument("skill", nargs="?", default="rugby-session-coach", help="build one zip (default: %(default)s)")
    what.add_argument("--all", action="store_true", help="build a zip for every skill")
    what.add_argument("--install", metavar="DIR", type=Path, help="copy every skill to DIR/<skill>")
    how = parser.add_mutually_exclusive_group()
    how.add_argument("--check", action="store_true", help="with --install: report only, change nothing")
    how.add_argument("--force", action="store_true", help="with --install: replace copies that differ")
    args = parser.parse_args(argv)
    if (args.check or args.force) and args.install is None:
        parser.error("--check and --force need --install DIR")

    if args.install is not None:
        try:
            return 0 if install(all_skills(), args.install, args.check, args.force) else 1
        except Refused as reason:
            print(f"refused  {reason}")
            return 1

    ok = True
    for folder in all_skills() if args.all else [args.skill]:
        try:
            out = build(folder)
        except Refused as reason:
            print(f"Refused {folder}: {reason}")
            ok = False
            continue
        with zipfile.ZipFile(out) as zf:
            names = zf.namelist()
        print(f"Wrote {out.relative_to(ROOT).as_posix()} ({len(names)} files)")
        for name in names:
            print(f"  {name}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
