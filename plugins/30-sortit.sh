# sortit: moves finished movies and music from Incoming into the Jellyfin libraries. FLAC wins.
DESC="sort Incoming into Movies and Music"

preview() { python3 "$NS_LIB/sortit.py" --preview; }

run() {
  if [ "$AUTO" = yes ]; then
    # sortit skips anything changed in the last 2 minutes, so let fixit's fresh files settle
    if [ -n "$(find "$NS_INCOMING" -newermt '-3 minutes' -print -quit 2>/dev/null)" ]; then sleep 180; fi
    python3 "$NS_LIB/sortit.py" --yes
  else
    python3 "$NS_LIB/sortit.py"
  fi
}
