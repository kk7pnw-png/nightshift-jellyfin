# Jellyfin: asks Jellyfin to rescan the library when it's done. Needs JELLYFIN_URL and JELLYFIN_API_KEY in settings.
DESC="tell Jellyfin to rescan (optional, needs an API key)"

preview() {
  if [ -n "$NS_JELLYFIN_URL" ] && [ -n "$NS_JELLYFIN_API_KEY" ]; then
    echo "  Would ask Jellyfin at $NS_JELLYFIN_URL to rescan."
  else
    echo "  Not set up. Jellyfin will pick things up on its own scheduled scan."
  fi
}

run() {
  [ -n "$NS_JELLYFIN_URL" ] && [ -n "$NS_JELLYFIN_API_KEY" ] || { echo "  Not set up, skipping."; return 0; }
  local code
  code=$(curl -s -o /dev/null -w "%{http_code}" -X POST \
    -H "Authorization: MediaBrowser Token=\"$NS_JELLYFIN_API_KEY\"" "$NS_JELLYFIN_URL/Library/Refresh")
  if [ "$code" = 204 ]; then echo "  Jellyfin is rescanning."; else echo "  Jellyfin didn't answer (code $code)."; fi
}
