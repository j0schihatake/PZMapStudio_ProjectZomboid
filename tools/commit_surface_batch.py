#!/usr/bin/env python3
"""Apply a completed staged cell range and commit it to local cell storage."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--mod", choices=("omsk-expansion", "sod2-expansion"), required=True)
    parser.add_argument("--start", type=int, required=True)
    parser.add_argument("--stop", type=int, required=True)
    parser.add_argument("--message", required=True)
    args = parser.parse_args()
    repository = args.repository.resolve()
    if args.start < 0 or args.stop <= args.start:
        parser.error("Invalid completed range")
    git_dir = repository / "cells-local.git"
    if not git_dir.is_dir():
        parser.error("Local cell repository was not found")
    root = repository / "dist" / args.mod / "common/media/maps"
    headers = [h for folder in sorted(root.iterdir()) if folder.is_dir()
               for h in sorted(folder.glob("*.lotheader"))]
    if args.stop > len(headers):
        parser.error("Range exceeds available cells")
    files = []
    for header in headers[args.start:args.stop]:
        folder = args.staging / args.mod / header.parent.name
        if not (folder / header.name).is_file():
            continue
        for name in (header.name, "world_" + header.stem + ".lotpack"):
            source = folder / name
            target = header.parent / name
            if not source.is_file() or source.stat().st_size == 0:
                raise RuntimeError(f"Incomplete staged cell {source}")
            files.append((source, target, str(target.relative_to(repository / "dist"))))
    if not files:
        parser.error("No staged files in this range")
    paths = [relative for source, target, relative in files]
    git = ["git", "-c", "gc.auto=0", f"--git-dir={git_dir}",
           f"--work-tree={repository / 'dist'}"]
    dirty = subprocess.check_output(git + ["diff", "--name-only", "-z", "HEAD", "--", *paths])
    by_relative = {relative: (source, target) for source, target, relative in files}
    for path in dirty.split(b"\0"):
        if not path:
            continue
        source, target = by_relative[path.decode()]
        if source.read_bytes() != target.read_bytes():
            raise RuntimeError(f"Existing unrelated cell change at {target}")
    changed = 0
    for source, target, relative in files:
        if source.read_bytes() != target.read_bytes():
            temporary = target.with_name(target.name + ".surface-repair.tmp")
            shutil.copy2(source, temporary)
            temporary.replace(target)
            changed += 1
    print(f"Applied range [{args.start},{args.stop}), changed {changed} files", flush=True)
    if changed or dirty:
        subprocess.run(git + ["commit", "--only", "--pathspec-from-file=-", "--pathspec-file-nul",
                              "-m", args.message],
                       input=b"\0".join(path.encode() for path in paths) + b"\0", check=True)


if __name__ == "__main__":
    main()
