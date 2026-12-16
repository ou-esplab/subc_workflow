# SubX Workflow — Output Files Reference

This document describes every file produced by the subc_workflow pipeline, organized by stage. All paths reference defaults from `config.yaml`; override keys are noted where applicable.

---

## Output Directory Structure

```
/data/esplab/subc-backup/                          ← ingest (raw downloads)
    {GROUP}-{MODEL}/forecast/{VAR}/
        {VAR}_{GROUP}-{MODEL}_{YYYYMMDD}.daily.nc

/data/esplab/shared/model/initialized/subx/forecast/weekly/   ← out_weekly
    {FCSTDATE}/
        data/
            validation_manifest.json               ← preprocess
            subx_mme_anoms_wk_1-4_{FCSTDATE}.nc    ← products (main file)
            {PREFIX}{DOMAIN}Week{1-4}.nc            ← products (regional)
            {PREFIX}{DOMAIN}Weeks34.nc              ← products (regional agg)
            fcst_{FCSTDATE}.anom.pr_sfc.{stat}.nc  ← products (legacy)
            exceed_SUBC-MME_{VAR}_{TAG}_{REGION}_{FCSTDATE}_wk{W}.nc  ← products (pooled multi-model exceedance)
            manifest.json                          ← products
        images/
            {PREFIX}{DOMAIN}Week{1-4}.png          ← products (panel plots)
            {PREFIX}{DOMAIN}Weeks34.png
            {REGION}/
                exceed_mme_{VAR}_{TAG}_{REGION}_{FCSTDATE}_wk{W}.png
    pycpt/                                         ← pycpt_case_root
        {FCSTDATE}/pycpt/{REGION}/
            data/   ← case NetCDFs
            plots/  ← RPSS and bias-correction PNGs

somclass22:/home/kpegion/http/subc/forecasts/      ← publish (web server; somclass23 is the fallback host — same NFS home)
    images/{FCSTDATE}/  ← all PNGs
    images/Latest/      ← copy of most recent PNGs
    data/{FCSTDATE}/    ← all NetCDFs
    index.html          ← updated date dropdown (source of truth: publish/web/index.html, tracked in this repo)
```

---

## Stage 1: Ingest

Downloads raw SubX forecast files from the IRI Data Library (IRIDL).

**Output directory:** `{rt_root}/{GROUP}-{MODEL}/{datatype}/{VAR}/`  
Default `rt_root`: `/data/esplab/subc-backup/`

| File pattern | Format | Content |
|---|---|---|
| `{VAR}_{GROUP}-{MODEL}_{YYYYMMDD}.daily.nc` | NetCDF4 | Raw daily forecast for one model, variable, and initialization date. Dimensions: S (start time), M (ensemble members), L (lead days), Y (lat), X (lon), optionally P (pressure level). |

**Notes:**
- One file per initialization date per variable per model.
- Downloads limited to files within a configurable lookback window (default: last 7 days for realtime runs).
- CFSv2 files contain all four daily start times (00z, 06z, 12z, 18z) merged into one file per calendar date.
- **Lead labels (`L`):** float32 days, labelled by the *middle* of each daily mean, so the first lead is 0.5 (`0.5, 1.5, 2.5, ...`) for every model's forecast **and** hindcast. The one exception is the EMC-GEFSv12_CPC forecast, which starts at 1.5 (34 leads) on purpose because the real-time GEFS data has no first day; its hindcast starts at 0.5 (35 leads). Only the `L` coordinate is ever relabelled; data values are untouched. Audit with `utils/audit_archive_leads.py --kind {forecast,hindcast}`; fix with `utils/relabel_archive_leads.py` (float32 files, in place) and `utils/rewrite_geos_v3_hindcast_leads.py` (GEOS_V3 hindcast, which was stored as int64 offsets 0..N-1).

---

## Stage 2: Preprocess

Validates that expected realtime input files are present before product generation.

**Output directory:** `{out_weekly}/{FCSTDATE}/data/`

| File | Format | Content |
|---|---|---|
| `validation_manifest.json` | JSON | Per model/variable validation records: group, model, variable, file pattern searched, matched file paths, and pass/fail status. |

**Notes:**
- Missing files produce warnings, not errors (policy: `warn_on_missing` in `config.yaml`).
- This file is informational; downstream stages use ingest files directly.

---

## Stage 3: Products

The main product generation stage. Produces all scientific data files and visualizations.

**Output directory:** `{out_weekly}/{FCSTDATE}/`

### Data files (`data/`)

| File pattern | Format | Content |
|---|---|---|
| `subx_mme_anoms_wk_1-4_{FCSTDATE}.nc` | NetCDF4 | **Main output file.** Weekly anomalies for weeks 1–4, all configured models plus SUBC-MME (multi-model ensemble mean). Contains ensemble member arrays and ensemble means per variable. |
| `{PREFIX}{DOMAIN}Week{1–4}.nc` | NetCDF4 | Regional weekly anomaly data, one file per variable prefix, domain, and week. |
| `{PREFIX}{DOMAIN}Weeks34.nc` | NetCDF4 | Weeks 3–4 aggregated (sum for precipitation, mean for other variables). |
| `fcst_{FCSTDATE}.anom.pr_sfc.emin.nc` | NetCDF4 | Legacy: precipitation anomaly ensemble minimum across models. |
| `fcst_{FCSTDATE}.anom.pr_sfc.emean.nc` | NetCDF4 | Legacy: precipitation anomaly ensemble mean across models. |
| `fcst_{FCSTDATE}.anom.pr_sfc.emax.nc` | NetCDF4 | Legacy: precipitation anomaly ensemble maximum across models. |
| `exceed_SUBC-MME_{VAR}_{TAG}_{REGION}_{FCSTDATE}_wk{W}.nc` | NetCDF4 | Pooled multi-model-ensemble exceedance probability grid: every configured model's ensemble members are pooled together, then the fraction crossing the configured percentile threshold in the configured direction during forecast week W is computed for the given region. `{TAG}` is `p{percentile}_{direction}` (e.g. `p95_above`, `p5_below`) and disambiguates the 3 configured products (`exceedance:` is now a list in `config.yaml`, one entry per product: precip above-95th, tas above-95th, precip below-5th with an all-days-in-window aggregation for the drought signal). One file per product/region/week; no per-model exceedance files are produced. |
| `manifest.json` | JSON | Run metadata: forecast date, models used, variables, weeks, regions processed, file counts, creation timestamp. |

**Variable prefixes used in regional filenames:**

| Prefix | Variable | Units |
|---|---|---|
| `2mTemp` | 2m temperature anomaly | K |
| `Precip` | Precipitation anomaly | mm/week |
| `500hPaGeopotentialHeight` | 500 hPa geopotential height anomaly | m |
| `SfcTemp` | Surface temperature anomaly | K |
| `LongwaveAtToa` | OLR anomaly (rlut) | W/m² |
| `MSLP` | Mean sea level pressure anomaly | Pa |

**Domains used in regional filenames:** `Global`, `NorthAmerica`, `Venezuela`, `Iran`, `Mexico`, `EastAfrica`, `NorthernHemisphere` (zg only)

### Image files (`images/`)

All images are PNG at 150 dpi.

| File pattern | Content |
|---|---|
| `{PREFIX}{DOMAIN}Week{1–4}.png` | Multi-model panel plot of weekly anomalies for the given variable and domain. Each panel shows one model; final panel shows the SUBC-MME. |
| `{PREFIX}{DOMAIN}Weeks34.png` | Same layout, weeks 3–4 aggregated. |
| `{REGION}/exceed_mme_{VAR}_{TAG}_{REGION}_{FCSTDATE}_wk{W}.png` | Single pooled multi-model-ensemble exceedance probability map for the given variable/product/region/week. Stored in a per-region subdirectory. |

---

## Stage 4: ArrayLake

Syncs forecast data to a private ArrayLake cloud repository, shared through the Earthmover marketplace, for remote access without requiring local files.

**Destination:** ArrayLake repository `ou-subc/subc-forecasts`, branch `main`

**Data organization:**

| ArrayLake group | Content |
|---|---|
| `{group}-{model}-forecast` | All forecast variables for one model. Zarr format. Dimensions: S (init date), M (member), L (lead day), Y (lat), X (lon), optionally P (pressure). |

**Variables synced:** `pr`, `tas`, `rlut`, `ts`, `ua`, `va`, `zg` (configurable via `arraylake.variables`)  
**Skipped models:** configurable via `arraylake.skip_models` (default: `[NCEP-CFSv2, GMAO-GEOS_V3]`)

**Notes:**
- New initialization dates are appended for every configured variable together — if a source file is missing for one variable on a new date, that variable's slot is written as NaN so the group's per-variable `S`-dimension always grows in lockstep (this replaced an older "hold back the whole date" behavior that could silently desync arrays).
- A separate backfill-check pass scans the most recent existing dates on every run and overwrites any NaN slot with real data (via a raw zarr region write) once a source file becomes available locally — NaN placeholders are not permanent; they self-heal as soon as the missing file shows up.
- A one-time repair script, [arraylake/repair_partial_variable_gaps.py](../arraylake/repair_partial_variable_gaps.py), was used to fix 3 groups whose arrays had already desynced under the old behavior (historical use only; already run, kept for reference).
- The repository is private. Outside users subscribe to it through the Earthmover marketplace and read their subscribed copy with their own login, using Icechunk 2 (Python 3.12+); see `arraylake/read_subc_arraylake_public.ipynb`.
- The stage runs in the `subc_arraylake_env` conda env (`environment.arraylake.yml`).

---

## Stage 5: PyCPT

Runs CPT-based probabilistic post-processing for configured regions.

**Output root:** `{pycpt_case_root}/{FCSTDATE}/pycpt/{REGION}/`  
Default `pycpt_case_root`: `{out_weekly}/pycpt/`

| Location | File pattern | Format | Content |
|---|---|---|---|
| `data/` | `{PREDICTOR}-{LEAD_LOW}-{LEAD_HIGH}.nc` | NetCDF4 | Hindcast predictor/predictand weekly files used for CPT training. |
| `data/` | `{PREDICTOR}-{YYYY}-{M}-{D}-L{LOW}-{HIGH}.nc` | NetCDF4 | Forecast predictor file for this initialization date. |
| `plots/` | `pycpt_rpss_w{W}_{REGION}_{SEASON}_{FCSTDATE}.png` | PNG | RPSS (Ranked Probability Skill Score) diagnostic map per week. |
| `plots/` | `bc_week{W}_{MODEL}_{REGION}_{FCSTDATE}.png` | PNG | Bias-corrected forecast plot showing before/after CPT calibration. |

**Configured regions:** `Venezuela`, `Iran`, `Mexico`, `EastAfrica` (from `pycpt_regions` in `config.yaml`)

---

## Stage 6: Publish

Transfers products to the web server for public access.

**Destination host:** `somclass22`, with automatic fallback to `somclass23` if unreachable (same NFS home; override: `SUBX_WEB_HOST`)  
**Destination base:** `/home/kpegion/http/subc/forecasts/` (override: `SUBX_WEB_BASE`)

| Remote path | Content |
|---|---|
| `images/{FCSTDATE}/` | All PNG files from `{out_weekly}/{FCSTDATE}/images/` |
| `data/{FCSTDATE}/` | All NetCDF and JSON files from `{out_weekly}/{FCSTDATE}/data/` |
| `images/Latest/` | Copy of the most recent forecast's images (updated each run) |
| `index.html` | Web page date dropdown updated. **Local file is authoritative:** the publish stage edits the repo-tracked [publish/web/index.html](../publish/web/index.html), then deploys (scp) it to the web host on every run — the remote copy is never edited in place, so a manual edit made directly on the host is overwritten on the next publish. |

**Notes:**
- An optional subdirectory can be used for test publishes via `SUBX_PUBLISH_SUBDIR` (e.g., `test`).
- Remote file counts are verified after transfer by default (`SUBX_PUBLISH_VERIFY_REMOTE=1`).
- `index.html` is version-controlled at [publish/web/index.html](../publish/web/index.html); edit it in the repo, not on the web host.

---

## Stage 7: GDEX

Syncs raw model files to a public mirror hosted by NCAR GDEX, over Globus.

**Destination:** NCAR GDEX Globus collection (`gdex.dest_endpoint_id`), path `gdex.dest_root` (default `/lustre/desc1/espat/s2s/SubX/`)

**Data organization:** mirrors the local `rt_root` layout exactly, same filenames as locally.

| GDEX path | Content |
|---|---|
| `{group}-{model}/forecast/{var}/{var}_{group}-{model}_{YYYYMMDD}.daily.nc` | Raw forecast files, synced incrementally as new init dates appear locally. |
| `{group}-{model}/hindcast/{var}/{var}_{group}-{model}_{YYYYMMDD}.daily.nc` | Raw hindcast files, populated by a one-time backfill ([gdex/backfill_hindcast_to_gdex.py](../gdex/backfill_hindcast_to_gdex.py)), not kept in sync afterward. |

**Variables synced:** `pr`, `tas`, `rlut`, `ts`, `ua`, `va`, `zg` (configurable via `gdex.variables`)
**Skipped models:** configurable via `gdex.skip_models` (default: none)

**Notes:**
- Raw model files only (`rt_root` / `gdex.input_root`) — no derived hindcast climatology/percentiles (`hc_root`) or weekly forecast products (`out_weekly`) are synced.
- Enabled (`gdex.enabled: true`) since 2026-10-22, after the one-time hindcast and forecast backfills were verified; set it to `false` to skip the stage. The stage wrapper (`gdex/run_gdex_sync.sh`) exits cleanly when disabled.
- State is inferred purely from what's already present at the destination (`globus ls`) — there's no local manifest/state file, the same "trust the destination" approach ArrayLake's sync uses.
- `globus-cli` runs from its own dedicated conda env (`subc_globus_env` by default, override via `SUBC_GDEX_ENV`), not `subc_workflow_env` — its OAuth token cache needs Python's `sqlite3` module, which is broken in `subc_workflow_env` due to a pre-existing, unrelated `sqlite`/`libsqlite` conda package conflict (same isolation pattern as PyCPT's `SUBC_PYCPT_ENV`, but only the `globus` binary calls are routed through it, not the whole `gdex/` scripts). Requires a one-time `globus login` OAuth flow completed for the user running the pipeline in that env; credentials are cached by `globus-cli` itself (`~/.globus/cli`), not stored in this repo.
- All live-transfer testing should run inside a `screen` session — Globus transfers of any real size take time and must not be run in the foreground.

---

## Naming Conventions

| Component | Pattern | Example |
|---|---|---|
| Forecast date | `YYYYMMDD` (Thursday) | `20260528` |
| Week number | `Week1` – `Week4`, `Weeks34` | `Week2`, `Weeks34` |
| Region name | Full name, no spaces | `NorthAmerica`, `Venezuela` |
| Variable code | Short lowercase | `pr`, `tas`, `zg`, `rlut` |
| Model ID | `{GROUP}-{MODEL}` | `EMC-GEFSv12_CPC`, `ECCC-GEPS8` |
| MME label | `SUBC-MME` | `SUBC-MME` |
| Ensemble stats | `emin`, `emean`, `emax` | `fcst_20260528.anom.pr_sfc.emean.nc` |
| Ingest file | `{VAR}_{GROUP}-{MODEL}_{YYYYMMDD}.daily.nc` | `pr_EMC-GEFSv12_CPC_20260528.daily.nc` |

---

## File Format Reference

| Format | Extension | Used for |
|---|---|---|
| NetCDF4 | `.nc` | All scientific data grids (anomalies, exceedance probabilities, raw forecasts) |
| PNG | `.png` | All visualizations (150 dpi) |
| JSON | `.json` | Manifests and validation reports |
| Zarr | (cloud) | ArrayLake cloud storage |

---

## Configuration Keys

The following `config.yaml` keys control output paths:

| Key | Default value | Controls |
|---|---|---|
| `paths.rt_root` | `/data/esplab/subc-backup` | Ingest output root |
| `paths.out_weekly` | `/data/esplab/shared/model/initialized/subx/forecast/weekly` | Products, preprocess, and publish source root |
| `paths.pycpt_case_root` | `{out_weekly}/pycpt` | PyCPT output root |
| `arraylake.repo` | `ou-subc/subc-forecasts` | ArrayLake repository |
| `arraylake.variables` | `[pr, tas, rlut, ts, ua, va, zg]` | Variables synced to ArrayLake |
| `arraylake.skip_models` | `[NCEP-CFSv2, GMAO-GEOS_V3]` | Models excluded from ArrayLake |
| `gdex.enabled` | `true` | Whether the GDEX sync stage runs |
| `gdex.dest_endpoint_id` | `d33b3614-6d04-11e5-ba46-22000b92c6ec` | Destination Globus collection for the NCAR GDEX mirror |
| `gdex.dest_root` | `/lustre/desc1/espat/s2s/SubX/` | Destination path root on the GDEX collection |
| `gdex.variables` | `[pr, tas, rlut, ts, ua, va, zg]` | Variables synced to GDEX |
| `gdex.skip_models` | `[]` | Models excluded from GDEX |
| `gdex.batch_chunk_size` | `5000` | Files per Globus batch task; a failed chunk is retried on its own |
| `gdex.max_active_tasks` | `3` | Concurrent Globus tasks (Globus allows 3 active per user; extras only queue) |
| `exceedance` | list of 3 product configs | Each entry: `var`, `lev`, `percentile`, `direction` (`above`/`below`), `aggregate` (`any`/`all`), `window_days`, `max_fallback_days` |
| `pycpt_regions` | `[Venezuela, Iran, Mexico, EastAfrica]` | Regions processed by PyCPT stage |
