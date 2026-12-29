#!/usr/bin/env python3
"""fixit: convert TV-unfriendly movies to plain H.264 so any TV plays them.
Part of Nightshift (MIT). Made by Hark for Todd, Dec 2026.

  fixit.py [library] [--preview | --yes]
    --preview   show what would change, then stop
    --yes       skip the "type y" question (used by nightshift run)

What it does:
  - Looks at video files in Incoming (skips small files, samples, and anything still downloading).
  - Finds the ones sortit calls WRONG FORMAT: HEVC/x265, AV1, VP9, 10-bit, HDR, or bigger than 1080p.
  - Shows a preview. Nothing happens until you type y.
  - Converts each to H.264 8-bit, up to 1080p, AAC audio, subtitles kept, as a .mkv in Incoming.
  - Checks the new copy (video present, same length) and only then deletes the original.
  - Then run sortit to move the new copies into Movies.

  fixit library   does the same for movies already in the Movies library: the new copy
                  lands in the same movie folder and the original is deleted once the copy checks out.
"""
import json, os, re, shutil, subprocess, sys, time

ARGS = [a.lower() for a in sys.argv[1:]]
PREVIEW_ONLY = "--preview" in ARGS
AUTO_YES = "--yes" in ARGS
INCOMING = os.environ.get("NS_INCOMING", os.environ.get("FIX_INCOMING", "/media/disco/Downloads/Incoming"))
MOVIES = os.environ.get("NS_MOVIES", os.environ.get("FIX_MOVIES", "/media/disco/Video/Media/Movies"))
LIBRARY_MODE = any(a in ("library", "lib", "movies") for a in ARGS)
if LIBRARY_MODE:
    INCOMING = MOVIES
FFDIR = os.environ.get("NS_FFMPEG_DIR", "/usr/lib/jellyfin-ffmpeg")
FFMPEG = os.path.join(FFDIR, "ffmpeg") if os.path.exists(os.path.join(FFDIR, "ffmpeg")) else "ffmpeg"
FFPROBE = os.path.join(FFDIR, "ffprobe") if os.path.exists(os.path.join(FFDIR, "ffprobe")) else "ffprobe"
VIDEO_EXT = {".mkv", ".mp4", ".m4v", ".webm", ".avi", ".mov", ".ts", ".m2ts", ".wmv"}
MIN_SIZE = int(os.environ.get("NS_MIN_MOVIE_MB", "300")) * 1024 * 1024   # skip anything under 300 MB (samples, extras)
SETTLE_SECS = 15 * 60          # skip files changed in the last 15 minutes (still downloading)
# Night mode: FIX_STOP_HOUR=7 means don't START a new movie after 7 AM (the one running finishes).
STOP_HOUR = int(os.environ.get("NS_STOP_HOUR", os.environ.get("FIX_STOP_HOUR", "-1")) or -1)


def past_stop_time():
    h = time.localtime().tm_hour
    return STOP_HOUR >= 0 and STOP_HOUR <= h < 18


def probe(path):
    try:
        out = subprocess.run([FFPROBE, "-v", "error", "-print_format", "json", "-show_streams", path],
                             capture_output=True, text=True, timeout=120).stdout
        return json.loads(out).get("streams", [])
    except Exception:
        return None


def problems(streams):
    v = next((s for s in streams if s.get("codec_type") == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    if not v:
        return None, []
    why = []
    codec = (v.get("codec_name") or "").lower()
    if codec in ("hevc", "h265", "av1", "vp9"):
        why.append(codec.upper())
    pix = v.get("pix_fmt") or ""
    if "10" in pix or "12" in pix:
        why.append("10-bit")
    if (v.get("color_transfer") or "") in ("smpte2084", "arib-std-b67"):
        why.append("HDR")
    if int(v.get("height") or 0) > 1088 or int(v.get("width") or 0) > 1920:
        why.append(f"{v.get('width')}x{v.get('height')}")
    return v, why


def clean_name(stem):
    s = re.sub(r"(?i)[ ._-]*(x265|h\.?265|hevc|av1|vp9|10[ -]?bit|hdr10\+?|hdr|dolby[ .]?vision|2160p|4k|uhd)\b", "", stem)
    s = re.sub(r"[ ._-]+$", "", s)
    return s + " [x264 1080p]"


def find():
    jobs = []
    now = time.time()
    print("Checking movies (this can take a while on a big library) ...", flush=True)
    checked = 0
    for root, dirs, files in os.walk(INCOMING):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            p = os.path.join(root, f)
            checked += 1
            if checked % 25 == 0:
                print(f"  checked {checked} files ...", flush=True)
            ext = os.path.splitext(f)[1].lower()
            if ext not in VIDEO_EXT or "sample" in f.lower() or "[x264 1080p]" in f:
                continue
            try:
                st = os.stat(p)
            except OSError:
                continue
            if st.st_size < MIN_SIZE or now - st.st_mtime < SETTLE_SECS:
                continue
            streams = probe(p)
            if not streams:
                continue
            v, why = problems(streams)
            if v and why:
                jobs.append((p, streams, v, why, st.st_size))
    return jobs


def build_cmd(src, dst, streams, v, hdr, tonemap=True):
    vf = []
    if hdr and tonemap:
        vf.append("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
                  "tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv")
    vf.append("scale='min(1920,iw)':-2")
    vf.append("format=yuv420p")
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-stats", "-y", "-i", src,
           "-map", "0:v:0", "-map", "0:a?", "-map", "0:s?",
           "-vf", ",".join(vf),
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-profile:v", "high", "-level", "4.1"]
    ai = 0
    for s in streams:
        if s.get("codec_type") == "audio":
            ch = int(s.get("channels") or 2)
            if ch >= 6:
                cmd += [f"-c:a:{ai}", "aac", f"-ac:a:{ai}", "6", f"-b:a:{ai}", "448k"]
            else:
                cmd += [f"-c:a:{ai}", "aac", f"-ac:a:{ai}", "2", f"-b:a:{ai}", "192k"]
            ai += 1
    cmd += ["-c:s", "copy", dst]
    return cmd


def duration(path):
    try:
        out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                              "-of", "default=nw=1:nk=1", path], capture_output=True, text=True, timeout=120).stdout
        return float(out.strip())
    except Exception:
        return 0.0


def copy_ok(src, dst):
    streams = probe(dst) or []
    if not any(s.get("codec_type") == "video" and s.get("codec_name") == "h264" for s in streams):
        return False
    a, b = duration(src), duration(dst)
    return a > 0 and b > 0 and abs(a - b) <= max(5.0, a * 0.01)


def gb(n):
    return f"{n / 1024**3:.1f} GB"


def main():
    jobs = find()
    if not jobs:
        print(f"Nothing to fix. Every movie in {'the library' if LIBRARY_MODE else 'Incoming'} already plays on the TV.")
        return
    print("\n=== PREVIEW (nothing has changed yet) ===\n")
    for p, _, _, why, size in jobs:
        print(f"  FIX   {os.path.relpath(p, INCOMING)}  ({gb(size)})")
        print(f"        because: {', '.join(why)}  ->  H.264 1080p .mkv in {'its movie folder' if LIBRARY_MODE else 'Incoming'}")
        print("        original deleted after the new copy checks out")
    print(f"\n{len(jobs)} movie(s). Roughly an hour or more each. Leave this window open.")
    if PREVIEW_ONLY:
        return
    if not AUTO_YES and input("Go ahead? Type y and press Enter (anything else cancels): ").strip().lower() != "y":
        print("Cancelled. Nothing changed.")
        return
    done = failed = 0
    for i, (p, streams, v, why, _) in enumerate(jobs, 1):
        if past_stop_time():
            print(f"\nIt's past {STOP_HOUR}:00, so I stopped before starting the rest. They'll go tomorrow night.")
            break
        folder = os.path.dirname(p)
        stem = os.path.splitext(os.path.basename(p))[0]
        dst = os.path.join(folder, clean_name(stem) + ".mkv")
        tmp = dst + ".part.mkv"
        hdr = "HDR" in why
        print(f"\n[{i}/{len(jobs)}] converting {stem} ...")
        r = subprocess.run(["nice", "-n", "15"] + build_cmd(p, tmp, streams, v, hdr))
        if r.returncode != 0 and hdr:
            print("  HDR tone-map failed, trying plain convert ...")
            r = subprocess.run(["nice", "-n", "15"] + build_cmd(p, tmp, streams, v, hdr, tonemap=False))
        if r.returncode != 0 or not os.path.exists(tmp) or os.path.getsize(tmp) < 1024 * 1024:
            print(f"  FAILED  {stem}  (original left where it was)")
            if os.path.exists(tmp):
                os.remove(tmp)
            failed += 1
            continue
        if not copy_ok(p, tmp):
            print(f"  CHECK FAILED  {stem}: new copy looks wrong, kept the original and removed the copy")
            os.remove(tmp)
            failed += 1
            continue
        os.rename(tmp, dst)
        os.remove(p)
        print(f"  DONE    {os.path.basename(dst)}  (original deleted)")
        done += 1
    print(f"\nAll done. {done} converted, {failed} failed.")
    if LIBRARY_MODE:
        print("Next: Jellyfin picks them up on its next library scan.")
    else:
        print("Next: sortit moves them into Movies.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped. Any half-finished .part.mkv file can be deleted.")
        sys.exit(1)
