#!/usr/bin/env python3
"""Install this repo's skills into the skill folder of your AI coding tool. Standard library only.

    python kur.py --hedef claude            # user scope, e.g. ~/.claude/skills
    python kur.py --hedef codex,gemini      # several tools at once
    python kur.py --hedef agents --proje .  # project scope, ./.agents/skills (shared by many tools)
    python kur.py --hedef all --kuru        # only print what would happen

Folders were checked against each tool's official skill documentation (Dec 2026). Existing skills are
never replaced unless --overwrite is given; then the old copy is moved to a sibling "skills-yedek" folder first.
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

# target -> (user-scope folder relative to the home directory, project-scope folder relative to the project)
TARGETS = {
    "claude": (".claude/skills", ".claude/skills"),
    "codex": (".agents/skills", ".agents/skills"),
    "gemini": (".gemini/skills", ".gemini/skills"),
    "opencode": (".config/opencode/skills", ".opencode/skills"),
    "cursor": (".cursor/skills", ".cursor/skills"),
    "copilot": (".copilot/skills", ".github/skills"),
    "antigravity": (".gemini/config/skills", ".agents/skills"),
    "agents": (".agents/skills", ".agents/skills"),  # shared folder read by Codex, Gemini, OpenCode, Cursor, Copilot
}


def target_dir(target, home, project=None):
    """Pure: the skills folder for `target`. `project` (a path) selects project scope, else user scope."""
    if target not in TARGETS:
        raise ValueError(f"unknown target {target!r}; choose from {', '.join(TARGETS)} or all")
    user, local = TARGETS[target]
    return (Path(project) / local) if project else (Path(home) / user)


def find_skills(root):
    return sorted(p.parent for p in (Path(root) / "skills").glob("*/SKILL.md"))


def install(skill, destination, overwrite=False, dry=False):
    """Copy one skill folder into `destination`. Returns a one-line status."""
    final = destination / skill.name
    if final.exists() and not overwrite:
        return f"skip   {final} (exists; use --overwrite)"
    if dry:
        return f"would  {final}"
    destination.mkdir(parents=True, exist_ok=True)
    staging = destination / f".{skill.name}.new"
    shutil.rmtree(staging, ignore_errors=True)
    shutil.copytree(skill, staging, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    if final.exists():
        backup = destination.with_name(destination.name + "-yedek") / skill.name  # outside the scanned folder
        shutil.rmtree(backup, ignore_errors=True)
        backup.parent.mkdir(parents=True, exist_ok=True)
        final.rename(backup)
    staging.rename(final)
    return f"copied {final}"


def main(argv=None, home=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--hedef", required=True, help=f"comma list of: {', '.join(TARGETS)}, all")
    parser.add_argument("--proje", help="install into this project folder instead of your home folder")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--kuru", action="store_true", help="print the plan, copy nothing")
    args = parser.parse_args(argv)
    names = list(TARGETS) if args.hedef.strip() == "all" else [n.strip() for n in args.hedef.split(",") if n.strip()]
    home = home or os.path.expanduser("~")
    skills = find_skills(Path(__file__).resolve().parent)
    if not skills:
        print("error: no skills/*/SKILL.md next to kur.py", file=sys.stderr)
        return 1
    try:
        folders = list(dict.fromkeys(target_dir(n, home, args.proje) for n in names))  # codex+agents share one
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for folder in folders:
        for skill in skills:
            print(install(skill, folder, args.overwrite, args.kuru))
    return 0


if __name__ == "__main__":
    sys.exit(main())
