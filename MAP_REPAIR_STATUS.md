# Surface repair checkpoint — 2026-11-28

## Final state (supersedes the historical checkpoint below)

All repair phases finished. Omsk edge cleanup is committed as `339bd09`; SoD2
edge validation completed without changes. SoD2 room overlap handling was fixed
and all 5,658 cells subsequently validated without additional missing links.
Four complete destination trees (two Workshop upload packages and two installed
Steam copies) were byte-compared against dist, with matching Workshop metadata
and preserved item IDs; see `MAP_DELIVERY_20261128.json`. No new backups or
publication. Fourteen targeted tests passed. No in-game validation was claimed.

The active follow-up is manual State of Decay base reconstruction, requested by
the user after this repair: see `BASE_ART_ROADMAP.md`. Do not rerun old staged
repair batches over later base art edits. Current Container Fort was visually
inspected in full (`container-fort-before-wide.png`); an original facility
diagram was downloaded as a local-only reference. Actual base reconstruction
remains to be implemented and tested.

## Historical checkpoint

Scope: Omsk Expansion (4,069 cells) and SoD2Maps (5,658 cells). No publication,
no save edits, no game-launch script changes. The user requests copying the
finished results into both Workshop update folders, without new backups.

## Completed and checked offline

- First surface pass across all 9,727 cells: props have ground, horizontal
  generic walls are oriented, deterministic grass thinning preserves gardens.
- All ten binary paper maps align with the actual 256-tile compiled cells.
- Structural passes committed in `../KnoxMap-dev/cells-local.git`:
  Omsk `[0,2400)`, SoD2 `[0,3000)`; most recent range commits `7659f99`, `6ea4bc7`.
- Mod metadata synchronized across root/common/42 (`9a58d32` in cell Git).
- Correct Workshop descriptions, counts, dependencies and existing item IDs
  are versioned in `../KnoxMap-dev/release` (project commit `418c650`).
- Ten targeted editor tests pass, including transparent terrain underlays,
  cross-cell wall clearance, header preservation and room references.
- Editor implementations: `270dc60`; sequential completion: `65c33ba`.
- Missing room-link restoration: `78003ac`; a real Omsk `100_0` pilot restored
  9,716 links in staging, and the stripped two-storey fixture exactly matches
  its original export after repair. The coordinator now restores links after
  underlays and before edge foliage, automatically committing each result.
- Omsk underlay range `[0,2400)` is applied and committed as `5b50692`:
  86,341 solid bases restored, 369 changed files. Its later coordinator commit
  will correctly be a no-op. Do not reapply older surface stages to that range.

## Running

Coordinator regression found before applying the final Omsk batch: JSON logging
did not stringify Path arguments. Fix includes a subprocess mock regression and
fail-fast propagation across the two waiting mod threads. Structural data and
earlier commits were unaffected.

All jobs were detached; do not start duplicates. Logs are beneath
`examples/surface-structure-20261127/`:

- `omsk-expansion/pass-2400-4069.log`
- `sod2-expansion/pass-3000-5658.log`
- `omsk-expansion/underlays-0-2400.log`
- `finish-passes.log` — waits for verified final reports, then commits each
  structural range, validates/fixes solid ground bases and legacy room IDs,
  commits, restores missing header-based room links, commits, clears facade
  plants at cell borders, commits. It never installs or uploads.

The sequential worker uses existing repair tools and serializes cell Git
commits. Stage directories: `surface-structure-20261127`,
`room-underlays-20261128`, `edge-foliage-20261128` under `examples/`.

## Required before delivery

- Real SoD2 pilot `Cascade Hills/142_55` has overlapping yard/interior room
  rectangles. Preserve existing room links there and leave ambiguous missing
  links unchanged, recording the count. Restore only uniquely owned squares;
  overlap itself is not grounds to delete rooms or rebuild geometry. The first
  strict restorer stopped safely on this case; its failed partial SoD2 staging
  must be rerun before application, never treated as a finished report.

- New defect discovered during native comparison: Omsk sample `100_0` has 476
  declared rooms, but every populated square has room ID -1; the installed
  backup has the same pre-existing defect. Native `31_45` has real room links.
  Restore only missing (-1) links to unique existing header room rectangles;
  preserve all tile stacks, headers and nonnegative room IDs. Test with an
  exported house whose room links were deliberately stripped before applying.
- Confirm all detached jobs completed without tracebacks and both `finished`
  entries are in `finish-passes.log`.
- Upper audit of the first 800 SoD2 cells found exactly two remaining upper
  records, at Cascade Hills `152_55` and `152_65`. Each is a carpet/wall landing
  directly above a stair tile at ground level. Preserve these, not ghost planes.
  Review aggregate remaining counts in later ranges for similar landings.
- Inspect representative final native renders: wall continuity, ground under
  objects, no tall facade grass, countryside density comparable with vanilla.
  Existing `examples/surface-repair-20261127/omsk-final-clearance.png` is a
  checked residential sample; `vanilla-residential-reference.png` actually
  depicts a commercial block, so do not treat it as a residential comparison.
- Review 21 cross-map road/pavement edge mismatches before claiming every road
  joins; the combined own+vanilla land-cell graph is connected, with no enclosed
  missing own cells and no overlapping cells. Actual empty ground records are
  being filled by terrain continuation, not invented filler cells.
- Copy verified final dist contents with replacement into:
  `~/Zomboid/Workshop/OmskExpansion/Contents/mods/OmskExpansion` and
  `~/Zomboid/Workshop/SoD2Maps/Contents/mods/SoD2Maps`.
  Copy matching `release/<name>/workshop.txt` to each Workshop folder.
  Keep existing previews and item IDs. Do not publish; the user will update.
- Also update installed Steam copies if delivering the playable version:
  Workshop item IDs `3842859537` and `3842926172`, under
  `steamapps/workshop/content/108600/`, with matching mod folder names.
- Do not create new backup copies. Older backups already exist; no request to
  delete them has been made. Local cell Git holds the completed passes.

No in-game test has been performed for these map repairs. Existing saves retain
their already-generated cells. One unrelated pre-existing full-suite failure,
`SceneTests.test_road_and_fence`, expects the old sidewalk width (160 versus the
  current 480); the ten targeted repair tests are green.

Unrelated dirty files in the editor (`cli.py`, `overlay_late_roads.py`,
`repair_prop_ground.py`, `repair_object_ground.py`) and untracked project files
(`.gitattributes`, `later-omsk/`, `later-sod/`) belong to earlier work; preserve.
