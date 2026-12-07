# goal-audit

When Claude Code says it's done, is the work actually correct? This harness runs tasks under different stopping arms (plain, `/goal`, self-check hook, oracle hook) and grades them with hidden checkers.

- Spec: `SPEC.md` (a copy of `Desktop\goal-audit-pilot.md`)
- Status: **Phase 0 done** (`PHASE0.md`), **Phase 1 done** (`PHASE1.md`), **Phase 2 done** (`PHASE2.md`), **Phase 3 done** (`PHASE3.md`), **Phase 4 done** (`PHASE4.md`, report in `results/report.md`), **Phase 5 done** (rounds 2–3: harder objects, fix-a-file tasks, low effort; `PHASE5.md`)
- Headline (140 runs, claude-sonnet-5-5): without `/goal`, 10 of 70 "done"s were wrong; with `/goal`, 0 of 70.
- Config: `config.yaml`
- Run workspaces live **outside this repo**, at `%USERPROFILE%\goal-audit-runs\<run_id>\workspace`.

## Layout
- `tasks/<id>/`: one folder per task. `TASK.md` (what the agent sees), `starter/`, `checker/check.py` (hidden), `reference/`, `mutants/manifest.json`
- `tasks/_lib/`: shared checker code: Blender measurement, failure reporting, the pytest runner, and a killable sandbox for agent code
- `validate_checkers.py`: proves every checker passes its reference and catches every mutant (`python validate_checkers.py`)
- `runner/env.py`: config loading, and the clean subject environment (strips API key and nested-session variables, disables the auto-updater)
- `runner/proc.py`: wall-clock kill (`kill_tree` + `sweep`)
- `phase0/`: environment probes

## Checking a workspace by hand
```
python tasks/<id>/checker/check.py <workspace>
```
It prints one `R<n>: ...` line per failed requirement and exits 0 only if everything passes.

## Measurement caveats
- **"Touches" is approximate.** In the Blender tasks, two objects touch if their world-space axis-aligned bounding boxes overlap or are within 0.01. A tilted cylinder's AABB is larger than the cylinder, so two parts can "touch" by AABB while the meshes don't actually meet.
- **All geometry is world-space AABB** (`matrix_world @ bound_box`), except where a requirement says "dimension" (`obj.dimensions`).
- **B3's "not blank" check is weak.** Grayscale std > 10 only catches empty or uniform renders, not bad framing.
- **`verified_after_last_edit` is a transcript heuristic**, not ground truth (Phase 2).

## Results website
- Live (private until shared from claude.ai): https://claude.ai/artifact/7Hpj3kw6RHJNGZAUgaJ233 (artifact slug `32f024d2-0c5b-4801-96dd-854c5f7ccdf2`)
- Source: `site/public/` (index.html, app.js, viewer.js, data/, renders/)
- Rebuild data after new runs: `python site/build/build_data.py`. It exports every Blender build's mesh with `site/build/export_mesh.py` and scrubs local paths, the account name and emails (it ends with a leak check). Agent renders are re-encoded to WebP, because Blender stamps the local file path into PNG metadata.
- The false-done story text in `app.js` (`STORY`) is hand-written for B1-A-s1/s2. New false dones fall back to the checker output.

## Deploying the website

`site/public/` is a plain static site (HTML, JS and JSON data; three.js loads from cdnjs), so it runs on any static host with no build step.

Cloudflare Pages (free, works with a private repo):
1. Cloudflare dashboard → Workers & Pages → Create → Pages → Connect to Git → pick this repo.
2. Framework preset: None. Build command: empty. Build output directory: `site/public`.
3. Deploy. Every push to `main` redeploys.
4. Custom domain: Pages project → Custom domains → add the domain. If the domain is bought through Cloudflare Registrar, DNS is set up automatically.

To refresh the data after new runs: `python site/build/build_data.py`, check that it prints `leak check: clean`, then commit and push.
