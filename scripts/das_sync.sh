#!/usr/bin/env bash
# das_sync.sh: move open DAS datasets between their public source, Google Drive and a local NVMe cache.
#
#   public source (GCS bucket / HTTP)  --push-->  Drive  <remote>:<root>/raw/das/<dataset>/   (immutable)
#   Drive raw/das/<dataset>/            --pull-->  local  $DAS_CACHE/<dataset>/                (working cache)
#
# Usage:
#   scripts/das_sync.sh presets                 # list presets and their sizes at the source
#   scripts/das_sync.sh push  <preset> [--dry-run]
#   scripts/das_sync.sh check <preset>          # compare MD5 of source vs Drive (GCS presets)
#   scripts/das_sync.sh pull  <preset> [--dry-run]
#   scripts/das_sync.sh status                  # what is on Drive and in the cache
#
# Settings (environment variables, defaults in brackets):
#   PAM_DRIVE_REMOTE [gdrive]     rclone remote name for Google Drive
#   PAM_DRIVE_ROOT   [pam-data]   top folder on Drive holding raw/ derived/ annotations/ results/
#   DAS_CACHE        [~/das_cache] local working cache; keep it on the WSL ext4 disk, not /mnt/c
#   RCLONE_TRANSFERS [4]          parallel file transfers
#
# Rules this script enforces:
#   - raw/ is only ever written with `rclone copy --immutable`: new files are added, an existing file
#     whose content differs makes rclone fail instead of overwriting it. Nothing is deleted (no `sync`).
#   - Each push writes a provenance note (_SOURCE.txt) and an MD5 manifest (_MANIFEST.md5) next to the data.
set -euo pipefail

REMOTE="${PAM_DRIVE_REMOTE:-gdrive}"
ROOT="${PAM_DRIVE_ROOT:-pam-data}"
CACHE="${DAS_CACHE:-$HOME/das_cache}"
TRANSFERS="${RCLONE_TRANSFERS:-4}"
DRIVE_RAW="${REMOTE}:${ROOT}/raw/das"

GCS_DCLDE=":gcs,anonymous=true:noaa-passive-bioacoustic/dclde/2027/dclde_2027_das-finwhale-localization"
OOI_URL="http://piweb.ooirsn.uw.edu/das/data/Optasense/NorthCable/TransmitFiber/North-C1-LR-P1kHz-GL50m-Sp2m-FS200Hz_2021-11-03T15_06_51-0700/North-C1-LR-P1kHz-GL50m-Sp2m-FS200Hz_2021-11-04T020002Z.h5"

COMMON=(--transfers "$TRANSFERS" --checkers 8 --progress --stats-one-line --stats 30s
        --retries 5 --low-level-retries 20 --drive-chunk-size 64M)

# ---- presets ---------------------------------------------------------------------------------
# Each preset sets: DATASET (folder name under raw/das and in the cache), KIND (gcs|url),
# SRC (rclone path or URL), FILTERS (rclone --include rules, relative to SRC), NOTE.
load_preset() {
  FILTERS=()
  case "$1" in
    dclde2027-meta)
      DATASET=dclde2027_finwhale; KIND=gcs; SRC="$GCS_DCLDE"
      FILTERS=(--include "/annotations/**" --include "/geometry/**")
      NOTE="DCLDE 2027 DAS fin whale: call annotations + cable geometry only (~11 MB). Good first test." ;;
    dclde2027-batch1-north)
      DATASET=dclde2027_finwhale; KIND=gcs; SRC="$GCS_DCLDE"
      FILTERS=(--include "/detections/batch_1/*North*" --include "/annotations/batch1/*north*"
               --include "/geometry/north*")
      NOTE="DCLDE 2027 batch 1, North cable: 12 x 50 s denoised NetCDF (~6.9 GiB) + labels + geometry." ;;
    dclde2027-batch1)
      DATASET=dclde2027_finwhale; KIND=gcs; SRC="$GCS_DCLDE"
      FILTERS=(--include "/detections/batch_1/**" --include "/annotations/batch1/**"
               --include "/geometry/**")
      NOTE="DCLDE 2027 batch 1, North + South cables (~18.8 GiB) + labels + geometry." ;;
    dclde2027-all)
      DATASET=dclde2027_finwhale; KIND=gcs; SRC="$GCS_DCLDE"
      FILTERS=(--include "/**")
      NOTE="DCLDE 2027 DAS fin whale, everything: batches 1-5 (~96 GiB)." ;;
    ooi2021-starter)
      DATASET=ooi2021; KIND=url; SRC="$OOI_URL"
      FILTERS=(--include "/$(basename "$OOI_URL")")
      NOTE="OOI RCA 2021 North cable, one 60 s raw OptaSense file (~0.85 GB), used in T1 notebook." ;;
    *) echo "Unknown preset: $1 (run: $0 presets)" >&2; exit 2 ;;
  esac
}
PRESETS=(dclde2027-meta dclde2027-batch1-north dclde2027-batch1 dclde2027-all ooi2021-starter)

license_text() {
  case "$DATASET" in
    dclde2027_finwhale) echo "CC0 1.0. NOAA Passive Bioacoustic Data (DCLDE 2027 DAS fin whale localization), source bucket gs://noaa-passive-bioacoustic/dclde/2027/dclde_2027_das-finwhale-localization" ;;
    ooi2021) echo "OOI RCA DAS 2021, Wilcock & OOI (2023) doi:10.58046/5J60-FJ89. Cite as requested by the data provider." ;;
  esac
}

gib() { python3 -c "print(f\"{$1/2**30:.2f}\")"; }

need_rclone() { command -v rclone >/dev/null || { echo "rclone not found. Install it first (see guide)." >&2; exit 1; }; }
need_remote() {
  rclone listremotes | grep -qx "${REMOTE}:" || {
    echo "rclone remote '${REMOTE}:' is not configured. Run: rclone config  (see guide, step 2)" >&2; exit 1; }
}

cmd_presets() {
  need_rclone
  for p in "${PRESETS[@]}"; do
    load_preset "$p"
    printf '%-24s -> raw/das/%-20s %s\n' "$p" "$DATASET/" "$NOTE"
  done
}

write_provenance() {
  local dst="$DRIVE_RAW/$DATASET"
  { echo "dataset:  $DATASET"
    echo "preset:   $PRESET"
    echo "source:   $SRC"
    echo "license:  $(license_text)"
    echo "copied:   $(date -u +%Y-%m-%dT%H:%M:%SZ) by $(whoami)@$(hostname) with $(rclone version | head -1)"
    echo "note:     $NOTE"
  } | rclone rcat "$dst/_SOURCE_${PRESET}.txt"
  echo "Writing MD5 manifest of Drive copy ..."
  rclone md5sum "$dst" --exclude "/_*" | sort -k2 | rclone rcat "$dst/_MANIFEST.md5"
  echo "Provenance: $dst/_SOURCE_${PRESET}.txt, manifest: $dst/_MANIFEST.md5"
}

cmd_push() {
  need_rclone; need_remote
  local dst="$DRIVE_RAW/$DATASET"
  echo "PUSH $PRESET: $SRC  ->  $dst"
  if [[ $KIND == gcs ]]; then
    # Streams bucket -> this machine's RAM -> Drive. No local disk needed.
    rclone copy "$SRC" "$dst" "${FILTERS[@]}" --immutable "${COMMON[@]}" "${EXTRA[@]}"
  else
    local name; name="$(basename "$SRC")"
    if rclone lsf "$dst/$name" >/dev/null 2>&1 && [[ -n "$(rclone lsf "$dst/$name" 2>/dev/null)" ]]; then
      echo "Already on Drive: $dst/$name (raw/ is immutable, skipping)"
    elif [[ " ${EXTRA[*]-} " == *" --dry-run "* ]]; then
      echo "(dry run) would stream $SRC -> $dst/$name"
    else
      rclone copyurl "$SRC" "$dst/$name" "${COMMON[@]}"
    fi
  fi
  [[ " ${EXTRA[*]-} " == *" --dry-run "* ]] || write_provenance
}

cmd_check() {
  need_rclone; need_remote
  [[ $KIND == gcs ]] || { echo "check works for GCS presets; for $PRESET compare sizes with: rclone lsl $DRIVE_RAW/$DATASET"; exit 0; }
  # --one-way: every source file must exist on Drive with the same MD5. Extra Drive files are ignored.
  rclone check "$SRC" "$DRIVE_RAW/$DATASET" "${FILTERS[@]}" --one-way --checkers 8
}

cmd_pull() {
  need_rclone; need_remote
  local src="$DRIVE_RAW/$DATASET" dst="$CACHE/$DATASET"
  case "$dst" in /mnt/[a-z]/*) echo "Warning: cache on $dst is on the Windows disk via /mnt, which is slow. Prefer ~/das_cache." >&2;; esac
  mkdir -p "$dst"
  local need free
  need=$(rclone size "$src" "${FILTERS[@]}" --json | python3 -c 'import json,sys;print(json.load(sys.stdin)["bytes"])')
  free=$(df -B1 --output=avail "$dst" | tail -1)
  echo "PULL $PRESET: $src -> $dst  ($(gib "$need") GiB needed, $(gib "$free") GiB free)"
  (( need < free )) || { echo "Not enough free space in $dst" >&2; exit 1; }
  # copy (not sync): never deletes anything already in the cache.
  rclone copy "$src" "$dst" "${FILTERS[@]}" --include "/_*" "${COMMON[@]}" "${EXTRA[@]}"
  echo "Done. Cache: $dst"
}

cmd_status() {
  need_rclone; need_remote
  echo "== Drive: $DRIVE_RAW"
  for d in $(rclone lsf --dirs-only "$DRIVE_RAW" 2>/dev/null); do
    printf '  %-24s ' "$d"; rclone size "$DRIVE_RAW/$d" | tr '\n' ' '; echo
  done
  echo "== Cache: $CACHE"
  [[ -d $CACHE ]] && du -sh "$CACHE"/* 2>/dev/null | sed 's/^/  /' || echo "  (empty)"
}

main() {
  local cmd="${1:-}"; shift || true
  case "$cmd" in
    presets) cmd_presets ;;
    status)  cmd_status ;;
    push|pull|check)
      PRESET="${1:?preset name required (run: $0 presets)}"; shift
      EXTRA=("$@"); load_preset "$PRESET"; "cmd_$cmd" ;;
    *) sed -n '2,25p' "$0"; exit 1 ;;
  esac
}
main "$@"
