# fixit: converts movies the TV can't play (HEVC/x265, AV1, VP9, 10-bit, HDR, 4K) to H.264 1080p.
DESC="convert TV-unfriendly movies to H.264 1080p"

disk_ok() {
  local free
  free=$(df -BG --output=avail "$NS_INCOMING" 2>/dev/null | tail -n 1 | tr -dc '0-9')
  if [ "${free:-0}" -lt "${NS_MIN_FREE_GB:-50}" ]; then
    echo "  Skipped: only ${free} GB free on the drive (need ${NS_MIN_FREE_GB}). Clear some space."
    return 1
  fi
}

preview() { python3 "$NS_LIB/fixit.py" "$@" --preview; }

run() {
  disk_ok || return 0
  if [ "$AUTO" = yes ]; then
    python3 "$NS_LIB/fixit.py" "$@" --yes
  else
    NS_STOP_HOUR=-1 python3 "$NS_LIB/fixit.py" "$@"
  fi
}
