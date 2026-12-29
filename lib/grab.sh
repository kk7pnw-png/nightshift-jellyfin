#!/usr/bin/env bash
# grab: save a YouTube link into Jellyfin. Part of Nightshift (MIT). Made by Hark for Todd, Dec 2026.
#   grab LINK      -> video (H.264, up to 1080p, plays on the Samsung TV) into Video/Media/YouTube
#   grab -m LINK   -> audio only into MusicBooks/Music/YouTube
set -e
YTDLP="$HOME/.local/bin/yt-dlp"
FF="${NS_FFMPEG_DIR:-/usr/lib/jellyfin-ffmpeg}"
if [ "$1" = "-m" ]; then
  shift; OUT="${NS_YOUTUBE_MUSIC:-/media/disco/MusicBooks/Music/YouTube}"
  mkdir -p "$OUT"
  "$YTDLP" --ffmpeg-location "$FF" -f "ba[ext=m4a]/ba" -x --audio-format m4a --embed-metadata --embed-thumbnail \
    -o "$OUT/%(uploader)s/%(title)s.%(ext)s" "$@"
else
  OUT="${NS_YOUTUBE:-/media/disco/Video/Media/YouTube}"
  mkdir -p "$OUT"
  "$YTDLP" --ffmpeg-location "$FF" -S "vcodec:h264,res:1080,acodec:m4a" --merge-output-format mp4 \
    --embed-metadata --embed-thumbnail --write-thumbnail --convert-thumbnails jpg \
    -o "$OUT/%(uploader)s/%(title)s.%(ext)s" "$@"
fi
echo "Grabbed."
