#!/usr/bin/env python3
"""Finish the staged 2026-11-28 repair; never install or publish maps.

Run from PZMapStudio. Existing surface workers must finish their reports first.
Each dependent stage reads the previous committed result, so staged full cells
cannot accidentally undo another repair. Git mutations are serialized.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parent.parent
STRUCTURE = ROOT / "examples/surface-structure-20261127"
UNDERLAYS = ROOT / "examples/room-underlays-20261128"
EDGES = ROOT / "examples/edge-foliage-20261128"
ROOMS = ROOT / "examples/missing-rooms-20261128"
GIT_LOCK = threading.Lock()
STOP = threading.Event()


def wait_report(path, expected, timeout=12 * 3600):
    if STOP.is_set():
        raise RuntimeError("Another dependent repair stage failed")
    deadline = time.monotonic() + timeout
    while not path.exists():
        if STOP.is_set():
            raise RuntimeError("Another dependent repair stage failed")
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Missing successful report: {path}")
        STOP.wait(30)
    report = json.loads(path.read_text())
    for key, value in expected.items():
        if report.get(key) != value:
            raise ValueError(f"Unexpected {key} in {path}: {report.get(key)!r}")
    return report


def run(*args):
    if STOP.is_set():
        raise RuntimeError("Another dependent repair stage failed")
    arguments = list(map(str, args))
    print(json.dumps({"command": arguments}), flush=True)
    subprocess.run([sys.executable, "-B", *arguments], cwd=ROOT, check=True)


def commit(staging, mod, start, stop, message, changed):
    if not changed:
        return
    with GIT_LOCK:
        # A resumed run must not overwrite later repairs with an older stage.
        # Successful phase commits in HEAD's ancestry are the durable journal.
        aliases = [message]
        if staging == UNDERLAYS and mod == "omsk-expansion" and start == 0 and stop == 2400:
            aliases.append("cells: restore 86341 solid ground underlays in Omsk cells 0-2399")
        repository = ROOT.parent / "KnoxMap-dev"
        history = subprocess.run(
            ["git", f"--git-dir={repository / 'cells-local.git'}",
             f"--work-tree={repository / 'dist'}", "log", "--format=%s", "--fixed-strings",
             *[f"--grep={alias}" for alias in aliases]],
            cwd=ROOT, check=True, capture_output=True, text=True)
        if any(line in aliases for line in history.stdout.splitlines()):
            print(json.dumps({"already_committed": message}), flush=True)
            return
        run("tools/commit_surface_batch.py", "--repository", "../KnoxMap-dev",
            "--staging", staging, "--mod", mod, "--start", start,
            "--stop", stop, "--message", message)


def finish(mod, start, stop):
    report = wait_report(STRUCTURE / mod / f"surface-repair-report-{start}-{stop}.json",
                         {"first_index": start, "cells_checked": stop - start})
    commit(STRUCTURE, mod, start, stop,
           f"cells: finish structural surface repair, {mod} [{start},{stop})",
           report.get("changed_cells", 0))
    ranges = [(0, 2400), (2400, stop)] if mod == "omsk-expansion" else [(0, stop)]
    for first, last in ranges:
        path = UNDERLAYS / f"room-report-{mod}-{first}-{last}.json"
        # Omsk [0,2400) already has an independent worker; never duplicate it.
        if not (mod == "omsk-expansion" and first == 0) and not path.exists():
            run("tools/repair_room_ids.py", "--mod", mod, "--output", UNDERLAYS,
                "--start", first, "--stop", last, "--repair-underlays", "--workers", 2)
        result = wait_report(path, {"mod": mod, "start": first, "stop": last,
                                    "cells_validated": last - first})
        commit(UNDERLAYS, mod, first, last,
               f"cells: validate rooms and restore solid ground bases, {mod} [{first},{last})",
               result.get("cells_repaired", 0))
    path = ROOMS / f"missing-rooms-{mod}-0-{stop}.json"
    if not path.exists():
        run("tools/restore_missing_rooms.py", "--mod", mod, "--output", ROOMS,
            "--workers", 2)
    result = wait_report(path, {"mod": mod, "start": 0, "stop": stop,
                               "cells_validated": stop})
    commit(ROOMS, mod, 0, stop, f"cells: restore missing links to declared rooms, {mod}",
           result.get("cells_repaired", 0))
    path = EDGES / f"edge-report-{mod}-0-{stop}.json"
    if not path.exists():
        run("tools/repair_edge_foliage.py", "--mod", mod, "--output", EDGES,
            "--workers", 2)
    result = wait_report(path, {"mod": mod, "start": 0, "stop": stop,
                               "cells_checked": stop})
    commit(EDGES, mod, 0, stop, f"cells: clear facade foliage across cell borders, {mod}",
           result.get("cells_repaired", 0))
    print(json.dumps({"finished": mod, "cells": stop, "installed": False}), flush=True)


def main():
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(finish, "omsk-expansion", 2400, 4069),
                   pool.submit(finish, "sod2-expansion", 3000, 5658)]
        try:
            for future in as_completed(futures):
                future.result()
        except BaseException as error:
            print(json.dumps({"failed": repr(error)}), flush=True)
            STOP.set()
            raise
    print("STAGED REPAIR COMPLETE — visual review and installation still required", flush=True)


if __name__ == "__main__":
    main()
