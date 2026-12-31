#!/usr/bin/env python3
# sortit: sort Incoming -> Movies / Music, then clean up. Part of Nightshift (MIT). Made by Hark for Todd, Dec 2026.
#   sortit.py [--preview | --yes]
# Music: FLAC wins. An MP3 is only deleted when a FLAC of the same song replaces it.
# Shows a preview first. Nothing moves or gets deleted until you type y.
import json, os, re, shutil, subprocess, sys, time

ARGS = [a.lower() for a in sys.argv[1:]]
PREVIEW_ONLY = "--preview" in ARGS
AUTO_YES = "--yes" in ARGS
INCOMING = os.environ.get("NS_INCOMING", os.environ.get("SI_INCOMING", "/media/disco/Downloads/Incoming"))
MOVIES   = os.environ.get("NS_MOVIES",   os.environ.get("SI_MOVIES",   "/media/disco/Video/Media/Movies"))
MUSIC    = os.environ.get("NS_MUSIC",    os.environ.get("SI_MUSIC",    "/media/disco/MusicBooks/Music"))

VIDEO = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".wmv", ".ts", ".webm"}
AUDIO = {".mp3", ".flac", ".m4a", ".aac", ".ogg", ".opus", ".wav", ".wma", ".alac", ".ape"}
SUBS  = {".srt", ".sub", ".idx", ".ass", ".ssa"}
MUSIC_KEEP = AUDIO | {".jpg", ".jpeg", ".png", ".cue", ".log", ".m3u", ".pdf"}
LOSSLESS = {".flac", ".alac", ".ape", ".wav"}
LOSSY = AUDIO - LOSSLESS
PARTIAL = (".!qb", ".part", ".crdownload", ".tmp")
# Leftovers a download leaves behind once its movie or music is gone: ads, readme files, checksums, stray subs.
JUNK = {".txt", ".nfo", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".url", ".website", ".html", ".htm",
        ".sfv", ".md5", ".sha1", ".db", ".ini", ".ds_store"} | SUBS
JUNK_MAX = 50 * 1000 * 1000  # a leftovers-only folder bigger than 50 MB is left alone, just in case
# Folders/files sortit must never touch: NEVER_TOUCH in Nightshift's settings (comma-separated names).
NEVER = {"gocryptfs.conf", "gocryptfs.diriv"} | {n.strip().lower() for n in
         (os.environ.get("NS_NEVER_TOUCH", "") + "," + os.environ.get("SI_NEVER", "")).split(",") if n.strip()}
TV = re.compile(r"[Ss]\d{1,2}[Ee]\d{1,2}|\b\d{1,2}x\d{2}\b|[Ss]eason[ ._-]?\d", re.I)
BAD_CODEC = re.compile(r"(x265|h\.?265|hevc|10.?bit|av1|\bhdr|dovi|dolby.?vision)", re.I)
BIG_RES = re.compile(r"(2160p|4k|uhd)", re.I)
FFPROBE = next((x for x in ("/usr/lib/jellyfin-ffmpeg/ffprobe", shutil.which("ffprobe") or "") if x and os.path.exists(x)), None)
SAMPLE = re.compile(r"(^|[ ._-])(sample|trailer)([ ._-]|$)", re.I)

def all_files(p):
    if os.path.isfile(p):
        return [p]
    out = []
    for root, _, files in os.walk(p):
        for f in files:
            out.append(os.path.join(root, f))
    return out

def ext(f):
    return os.path.splitext(f)[1].lower()

def newest_change(files):
    t = 0
    for f in files:
        try:
            t = max(t, os.path.getmtime(f))
        except OSError:
            pass
    return t

def probe(f):
    """Real codec, bit depth and height from ffprobe, or None if it can't tell."""
    if not FFPROBE:
        return None
    try:
        out = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0",
                              "-show_entries", "stream=codec_name,pix_fmt,height",
                              "-of", "json", f], capture_output=True, text=True, timeout=60).stdout
        st = json.loads(out)["streams"][0]
        return st.get("codec_name", ""), st.get("pix_fmt", ""), int(st.get("height") or 0)
    except Exception:
        return None

def tv_problem(f):
    """Why the Samsung TV can't play this video, or '' if it looks fine."""
    info = probe(f)
    if info:
        codec, pix, h = info
        if codec in ("hevc", "av1", "vp9"):
            return f"{codec.upper()} format, crashes the Samsung TV"
        if "10" in pix or "12" in pix:
            return "10-bit video, crashes the Samsung TV"
        if h > 1080:
            return f"{h}p is bigger than 1080p, too big for the TV and Gooner"
        return ""
    n = os.path.relpath(f, INCOMING)
    if BAD_CODEC.search(n):
        return "x265 / HEVC / 10-bit in the name, crashes the Samsung TV"
    if BIG_RES.search(n):
        return "4K in the name, too big for the TV and Gooner"
    return ""

def low_res(f):
    info = probe(f)
    if info and 0 < info[2] < 720:
        return f"only {info[2]}p, looks blurry on the TV"
    if re.search(r"(480p|360p|dvdrip|xvid)", os.path.relpath(f, INCOMING), re.I):
        return "low resolution in the name, looks blurry on the TV"
    return ""

def gb(n):
    return f"{n/1e9:.1f} GB" if n >= 1e9 else f"{n/1e6:.0f} MB"

def plan_item(name):
    path = os.path.join(INCOMING, name)
    if name.lower() in NEVER or name.startswith("."):
        return None
    files = all_files(path)
    if not files:
        return ("delete", path, "empty folder", [])
    if any(f.lower().endswith(PARTIAL) for f in files):
        return ("skip", path, "still downloading", [])
    if time.time() - newest_change(files) < 120:
        return ("skip", path, "changed in the last 2 minutes", [])
    vids = [f for f in files if ext(f) in VIDEO and not SAMPLE.search(os.path.basename(f))]
    auds = [f for f in files if ext(f) in AUDIO]
    if vids:
        if TV.search(name) or any(TV.search(os.path.basename(v)) for v in vids):
            return ("skip", path, "looks like TV, left alone", [])
        bad = next((r for r in (tv_problem(v) for v in vids) if r), "")
        if bad:
            return ("skip", path, f"WRONG FORMAT: {bad}. Get an x264 1080p copy instead", [])
        stem = name if os.path.isdir(path) else os.path.splitext(name)[0]
        dest = os.path.join(MOVIES, stem)
        keep = vids + [f for f in files if ext(f) in SUBS]
        moves = [(f, os.path.join(dest, os.path.basename(f))) for f in keep]
        note = next((r for r in (low_res(v) for v in vids) if r), "")
        return ("movie", path, dest + (f"  [heads up: {note}]" if note else ""), moves)
    if auds:
        if os.path.isdir(path):
            dest = os.path.join(MUSIC, name)
            keep = [f for f in files if ext(f) in MUSIC_KEEP]
            moves = [(f, os.path.join(dest, os.path.relpath(f, path))) for f in keep]
        else:
            dest = os.path.join(MUSIC, "Unsorted")
            moves = [(path, os.path.join(dest, name))]
        return ("music", path, dest, moves)
    if os.path.isdir(path) and all(ext(f) in JUNK or os.path.basename(f).lower() in JUNK for f in files):
        size = sum(os.path.getsize(f) for f in files if os.path.exists(f))
        if size <= JUNK_MAX:
            return ("delete", path, f"leftovers only, no movie or music inside ({len(files)} junk files, {gb(size)})", [])
    return ("skip", path, "not a movie or music, left alone", [])

def norm(t):
    """Name with junk like [FLAC], (320kbps), (2005), punctuation and case removed."""
    t = re.sub(r"[\[(\{].*?[\])\}]", "", t.lower())
    t = re.sub(r"\b(flac|mp3|320|v0|web|cd|16bit|24bit|lossless|kbps)\b", "", t)
    return re.sub(r"[^a-z0-9]", "", t)

def track_key(f, album):
    return norm(album) + "/" + norm(os.path.splitext(os.path.basename(f))[0])

def music_index():
    """Every song already in the Music library, by album + song name."""
    idx = {}
    for root, _, files in os.walk(MUSIC):
        for f in files:
            if ext(f) in AUDIO:
                album = os.path.basename(root) if root != MUSIC else ""
                idx.setdefault(track_key(f, album), []).append(os.path.join(root, f))
    return idx

def same_file(a, b):
    try:
        return os.path.getsize(a) == os.path.getsize(b)
    except OSError:
        return False

def main():
    for d in (INCOMING, MOVIES, MUSIC):
        if not os.path.isdir(d) or not os.listdir(d) and d != INCOMING:
            print(f"STOP: {d} is missing or empty. Is that drive mounted?")
            sys.exit(1)
    plans = [p for p in (plan_item(n) for n in sorted(os.listdir(INCOMING))) if p]
    if not plans:
        print("Incoming is already empty. Nothing to do.")
        return
    work, idx = [], music_index()
    print("\n=== PREVIEW (nothing has changed yet) ===\n")
    for kind, path, info, moves in plans:
        name = os.path.basename(path)
        if kind == "skip":
            print(f"  SKIP    {name}  ({info})")
            continue
        if kind == "delete":
            print(f"  DELETE  {name}  ({info})")
            work.append((kind, path, info, [], []))
            continue
        todo, dupes = [], 0
        for src, dst in moves:
            if os.path.exists(dst):
                if same_file(src, dst):
                    dupes += 1
                    continue
                print(f"  SKIP    {name}  (a different file with the same name is already in the library)")
                todo = None
                break
            todo.append((src, dst))
        if todo is None:
            continue
        upgrade, have_flac = [], 0
        if kind == "music":
            keep = []
            for src, dst in todo:
                if ext(src) not in AUDIO:
                    keep.append((src, dst)); continue
                album = os.path.basename(os.path.dirname(dst)) if os.path.dirname(dst) != MUSIC else ""
                twins = [t for t in idx.get(track_key(src, album), []) if t != dst]
                if ext(src) in LOSSY and any(ext(t) in LOSSLESS for t in twins):
                    have_flac += 1
                    continue
                if ext(src) in LOSSLESS:
                    upgrade += [t for t in twins if ext(t) in LOSSY]
                keep.append((src, dst))
            if not any(ext(s_) in AUDIO for s_, _ in keep):
                keep = []
            todo = keep
        size = sum(os.path.getsize(s) for s, _ in todo)
        label = "MOVIE " if kind == "movie" else "MUSIC "
        if todo:
            print(f"  {label}  {name}  ->  {info}  ({len(todo)} files, {gb(size)})")
        if dupes:
            print(f"  ALREADY {name}  ({dupes} files already in the library; Incoming copy will be deleted)")
        if have_flac:
            print(f"  HAVE FLAC {name}  ({have_flac} MP3s skipped, the FLAC is already in the library)")
        for old in upgrade:
            print(f"  UPGRADE  replaces {os.path.relpath(old, MUSIC)}  (FLAC is coming in, this lower-quality copy gets deleted)")
        print(f"          then delete what's left of it in Incoming")
        work.append((kind, path, info, todo, upgrade))
    if not work:
        print("\nNothing to move or delete.")
        return
    print()
    if PREVIEW_ONLY:
        return
    ans = "y" if AUTO_YES else input("Go ahead? Type y and press Enter (anything else cancels): ").strip().lower()
    if ans != "y":
        print("Cancelled. Nothing changed.")
        return
    print()
    for kind, path, info, todo, upgrade in work:
        name = os.path.basename(path)
        try:
            for src, dst in todo:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                print(f"  moving  {os.path.basename(src)} ...", flush=True)
                shutil.move(src, dst)
            for old in upgrade:
                if os.path.exists(old):
                    os.remove(old)
                    print(f"  removed lower-quality {os.path.basename(old)}")
                    d = os.path.dirname(old)
                    if d != MUSIC and not any(ext(x) in AUDIO for x in all_files(d)):
                        shutil.rmtree(d)
                        print(f"  removed old album folder {os.path.basename(d)} (no songs left in it)")
            if os.path.isdir(path):
                shutil.rmtree(path)
            elif os.path.exists(path):
                os.remove(path)
            print(f"  DONE    {name}")
        except Exception as e:
            print(f"  ERROR   {name}: {e}  (left the rest of it in Incoming)")
    print("\nAll done. Jellyfin picks them up on its next library scan.")

if __name__ == "__main__":
    main()
