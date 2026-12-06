# pam-research

Marine mammal sound classification for passive acoustic monitoring (PAM).

- Code: this repository (GitHub, private)
- Data: Google Drive (`raw/`, `derived/`, `annotations/`, `results/`); never committed here
- Environment: `uv sync` then `uv run python scripts/check_device.py`

Layout: `src/pamkit/` reusable code, `notebooks/` exploration, `configs/` experiment configs,
`scripts/` entry points, `reports/` HTML outputs.

## DAS learning track

Follows Xenaki et al. (2025), *Overview of distributed acoustic sensing: Theory and ocean applications*, JASA 158:801.

| Step | Theory note | Notebook |
|---|---|---|
| T1 open one OOI 2021 file, metadata, count to strain, t-x image | `notes/das/T1_das_basics.md` | `notebooks/das/01_open_ooi_file.ipynb` |

Data cache: `$DAS_CACHE` (default `~/das_cache`). Without the real file the notebook runs on a synthetic file
with the same HDF5 layout (`pamkit.das.synthetic`). Tests: `uv run pytest`.

## Data sync (rclone)

`scripts/data/das_sync.sh` moves open DAS data: public bucket → Drive `pam-data/raw/das/<dataset>/` (immutable,
with `_SOURCE_*.txt` and `_MANIFEST.md5`) → local cache `$DAS_CACHE/<dataset>/`.

```bash
scripts/data/das_sync.sh presets                       # list presets
scripts/data/das_sync.sh push dclde2027-meta           # ~11 MB test: labels + geometry to Drive
scripts/data/das_sync.sh check dclde2027-meta          # MD5 compare bucket vs Drive
scripts/data/das_sync.sh pull dclde2027-batch1-north   # ~6.9 GiB subset to ~/das_cache
scripts/data/das_sync.sh status
```

Needs an rclone remote named `gdrive` (override with `PAM_DRIVE_REMOTE`, Drive folder with `PAM_DRIVE_ROOT`).
