# Grab: downloads the YouTube links you saved with "nightshift later LINK" (or grablater).
DESC="grab saved YouTube links as TV-safe videos"
LIST="$NS_CONF_DIR/grab-list.txt"

preview() {
  if [ -s "$LIST" ]; then
    echo "  Would grab $(grep -cv '^\s*\(#\|$\)' "$LIST") saved link(s):"
    grep -v '^\s*\(#\|$\)' "$LIST" | sed 's/^/    /'
  else
    echo "  No saved links."
  fi
}

run() {
  # "nightshift run grab LINK" grabs one link right now
  if [ -n "$1" ]; then bash "$NS_LIB/grab.sh" "$@"; return; fi
  [ -s "$LIST" ] || { echo "  No saved links."; return 0; }
  mv "$LIST" "$LIST.working"
  local link
  while IFS= read -r link; do
    link="$(echo "$link" | xargs)"
    [ -z "$link" ] && continue
    case "$link" in \#*) continue;; esac
    if bash "$NS_LIB/grab.sh" "$link" >/dev/null 2>&1; then
      echo "  grabbed  $link"; echo "$link" >> "$NS_CONF_DIR/grab-list-done.txt"
    else
      echo "  FAILED   $link  (kept for next time)"; echo "$link" >> "$LIST"
    fi
  done < "$LIST.working"
  rm -f "$LIST.working"
}
