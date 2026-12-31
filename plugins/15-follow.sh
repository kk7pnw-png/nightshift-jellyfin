# Follow: keeps up with YouTube series and channels you follow. Each night it grabs only the new videos.
#   nightshift follow add LINK [WORDS]   follow a channel or playlist (WORDS = only titles with these words, like "Episode")
#   nightshift follow list               see what you follow
#   nightshift follow remove NUMBER      stop following one
# Adding a link marks what's already out as seen, so only new uploads come down.
DESC="grab new videos from YouTube series and channels you follow"
FOLLOW="$NS_CONF_DIR/follow-list.txt"
ARCHIVE="$NS_CONF_DIR/follow-seen.txt"

follow_lines() { [ -f "$FOLLOW" ] && grep -v '^\s*\(#\|$\)' "$FOLLOW"; }

preview() {
  if [ -s "$FOLLOW" ] && follow_lines >/dev/null; then
    echo "  Would check $(follow_lines | wc -l) followed link(s) for new videos:"
    follow_lines | sed 's/^/    /'
  else
    echo "  Not following anything yet. Try: nightshift follow add LINK"
  fi
}

run() {
  follow_lines >/dev/null || { echo "  Not following anything yet."; return 0; }
  local YTDLP="$HOME/.local/bin/yt-dlp"
  local FF="${NS_FFMPEG_DIR:-/usr/lib/jellyfin-ffmpeg}"
  local OUT="${NS_YOUTUBE:-/media/disco/Video/Media/YouTube}"
  mkdir -p "$OUT"
  touch "$ARCHIVE"
  local line link words before after
  while IFS= read -r line; do
    link="$(echo "${line%%|*}" | xargs)"
    words=""; case "$line" in *"|"*) words="$(echo "${line#*|}" | xargs)";; esac
    [ -z "$link" ] && continue
    before=$(wc -l < "$ARCHIVE")
    set -- --download-archive "$ARCHIVE" --playlist-end 15 --ignore-errors --no-warnings \
      --ffmpeg-location "$FF" -S "vcodec:h264,res:1080,acodec:m4a" --merge-output-format mp4 \
      --embed-metadata --embed-thumbnail --write-thumbnail --convert-thumbnails jpg \
      -o "$OUT/%(uploader)s/%(title)s.%(ext)s"
    [ -n "$words" ] && set -- "$@" --match-filter "title~='(?i)$words'"
    "$YTDLP" "$@" "$link" >/dev/null 2>&1
    after=$(wc -l < "$ARCHIVE")
    if [ "$after" -gt "$before" ]; then
      echo "  NEW: $((after - before)) video(s) from $link"
    else
      echo "  nothing new  $link"
    fi
  done < <(follow_lines)
}
