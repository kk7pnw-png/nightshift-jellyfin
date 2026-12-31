#!/usr/bin/env bash
# Nightshift installer and updater. Safe to run again: it keeps your settings and your own plugins.
#   curl -fsSL https://raw.githubusercontent.com/kk7pnw-png/nightshift-jellyfin/main/install.sh | bash
set -e
REPO="${NS_REPO:-kk7pnw-png/nightshift-jellyfin}"
RAW="https://raw.githubusercontent.com/$REPO/main"
NS_HOME="$HOME/.local/share/nightshift"
NS_CONF_DIR="$HOME/.config/nightshift"
SETTINGS="$NS_CONF_DIR/settings.conf"
BIN="$HOME/.local/bin"

say() { echo "  $*"; }
ask() {  # ask "Question" default -> answer (Enter keeps default)
  local a=""
  if [ -r /dev/tty ]; then read -r -p "  $1 [$2]: " a < /dev/tty || true; fi
  echo "${a:-$2}"
}

echo
echo "Nightshift: your server's graveyard shift."
echo

for c in python3 curl flock crontab; do
  command -v "$c" >/dev/null || { echo "  Missing $c. Install it first (sudo apt install $c), then run this again."; exit 1; }
done

mkdir -p "$NS_HOME/lib" "$NS_HOME/plugins" "$NS_HOME/logs" "$NS_CONF_DIR/plugins" "$BIN"

say "Downloading ..."
for f in nightshift settings.example.conf lib/fixit.py lib/sortit.py lib/grab.sh \
         plugins/05-housekeeping.sh plugins/10-grab.sh plugins/15-follow.sh plugins/20-fixit.sh plugins/30-sortit.sh plugins/90-jellyfin.sh; do
  curl -fsSL "$RAW/$f" -o "$NS_HOME/$f.new" && mv "$NS_HOME/$f.new" "$NS_HOME/$f"
done
chmod +x "$NS_HOME/nightshift" "$NS_HOME/lib/grab.sh"
ln -sf "$NS_HOME/nightshift" "$BIN/nightshift"

# ---------- first-time settings ----------
if [ ! -f "$SETTINGS" ]; then
  say "First time setup. Press Enter to keep each suggestion."
  cp "$NS_HOME/settings.example.conf" "$SETTINGS"
  get() { grep -E "^$1=" "$SETTINGS" | head -n1 | cut -d'"' -f2; }
  set_val() { python3 - "$SETTINGS" "$1" "$2" <<'PY'
import sys, re
p, k, v = sys.argv[1:]
s = open(p).read()
s = re.sub(rf'^{k}="[^"]*"', f'{k}="{v}"', s, count=1, flags=re.M)
open(p, "w").write(s)
PY
  }
  for k in INCOMING MOVIES MUSIC YOUTUBE YOUTUBE_MUSIC; do
    set_val "$k" "$(ask "$k folder" "$(get "$k")")"
  done

  # Carry over private never-touch names from an older sortit, without showing them
  NEVER="$(python3 - <<'PY' 2>/dev/null
import os, sys, re
names = set()
old = os.path.expanduser("~/scripts")
if os.path.exists(os.path.join(old, "sort_incoming.py")):
    sys.path.insert(0, old)
    try:
        import sort_incoming as s
        names |= set(s.NEVER)
    except Exception:
        pass
try:
    for line in open(os.path.expanduser("~/.bashrc")):
        m = re.match(r'\s*export\s+SI_NEVER="?([^"\n]*)"?', line)
        if m:
            names |= {n.strip().lower() for n in m.group(1).split(",") if n.strip()}
except Exception:
    pass
names -= {"gocryptfs.conf", "gocryptfs.diriv"}
print(",".join(sorted(names)))
PY
)"
  if [ -n "$NEVER" ]; then
    set_val NEVER_TOUCH "$NEVER"
    say "Carried over $(echo "$NEVER" | tr ',' '\n' | wc -l) private name(s) from your old sortit. They stay protected."
  else
    say "No private folders set. Add any to NEVER_TOUCH in $SETTINGS before tonight."
  fi
else
  say "Kept your settings."
fi

# Carry over links saved with the old grablater
if [ -s "$HOME/grab-list.txt" ]; then
  cat "$HOME/grab-list.txt" >> "$NS_CONF_DIR/grab-list.txt" && rm -f "$HOME/grab-list.txt"
  say "Moved your saved YouTube links over."
fi

# ---------- midnight shift ----------
( crontab -l 2>/dev/null | grep -v -i nightshift; echo "0 0 * * * $BIN/nightshift run --auto" ) | crontab -
say "Clocked in for midnight every night."

# ---------- shortcuts ----------
python3 - "$HOME/.bashrc" <<'PY'
import sys, re
p = sys.argv[1]
s = open(p).read() if __import__("os").path.exists(p) else ""
s = re.sub(r"\n?# >>> nightshift >>>.*?# <<< nightshift <<<\n?", "\n", s, flags=re.S)
block = '''
# >>> nightshift >>>
alias nightshift="$HOME/.local/bin/nightshift"
alias fixit="$HOME/.local/bin/nightshift run fixit"
alias sortit="$HOME/.local/bin/nightshift run sortit"
alias grab="$HOME/.local/bin/nightshift run grab"
alias nightlog="$HOME/.local/bin/nightshift log"
alias follow="$HOME/.local/bin/nightshift follow"
grablater(){ "$HOME/.local/bin/nightshift" later "$@"; }
# <<< nightshift <<<
'''
open(p, "w").write(s.rstrip("\n") + "\n" + block)
PY
say "Shortcuts ready: fixit, fixit library, sortit, grab, grablater, follow, nightlog."

echo
"$BIN/nightshift" plugins
echo
echo "NIGHTSHIFT READY. Open a new terminal window so the shortcuts work."
