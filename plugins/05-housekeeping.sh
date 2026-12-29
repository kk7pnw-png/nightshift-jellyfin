# Housekeeping: keeps yt-dlp current and sweeps up half-finished conversions.
DESC="update yt-dlp, clean up half-finished .part files"

preview() {
  echo "  Would update yt-dlp (YouTube breaks old versions)."
  local n
  n=$(find "$NS_INCOMING" "$NS_MOVIES" -name '*.part.mkv' -mtime +0 2>/dev/null | wc -l)
  echo "  $n leftover .part file(s) older than a day to clean up."
}

run() {
  local y="$HOME/.local/bin/yt-dlp"
  [ -x "$y" ] && "$y" -U 2>&1 | tail -n 1
  find "$NS_INCOMING" "$NS_MOVIES" -name '*.part.mkv' -mtime +0 -print -delete 2>/dev/null | sed 's/^/  removed leftover /'
  return 0
}
