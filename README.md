# Nightshift

**Your server's graveyard shift.**

Project page: https://kk7pnw-png.github.io/nightshift-jellyfin/

[![Support Nightshift on Ko-fi](https://img.shields.io/badge/Ko--fi-Buy%20us%20a%20coffee-ff5e5b?logo=ko-fi&logoColor=white)](https://ko-fi.com/internetfamous)

Nightshift clocks in at midnight and gets your Jellyfin library ready by morning. Think of it as a Tdarr or Unmanic lite: no web of containers, no config maze. One install line, plain-English previews, and it never changes anything you didn't ask for.

**A vibe-coded project.**
- Idea guy: Todd Brennan (KK7PNW, "Disco")
- Engineer: Hark

## What it does every night

1. **Housekeeping:** updates yt-dlp and sweeps up half-finished files from a crash or power blip
2. **Grab:** downloads YouTube links you saved during the day, as TV-safe H.264 video
3. **Follow:** checks the YouTube series and channels you follow and grabs only the new videos
4. **fixit:** converts movies your TV can't play (HEVC/x265, AV1, VP9, 10-bit, HDR, 4K) to H.264 1080p, checks the copy, then removes the original
5. **sortit:** moves finished movies and music from your downloads folder into your Jellyfin libraries (FLAC beats MP3; duplicates and leftover junk folders cleaned up)
6. **Jellyfin:** asks Jellyfin to rescan (optional)

If there's nothing to do, it does nothing. It stops starting new conversions after 7 AM, skips converting when your drive is low on space, and logs everything.

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/kk7pnw-png/nightshift-jellyfin/main/install.sh | bash
```

It asks where your folders are (press Enter to keep each suggestion), sets up the midnight shift, and adds shortcuts. Run the same line again any time to update. Your settings and your own plugins are kept.

Needs: Linux, python3, curl, cron, and Jellyfin's ffmpeg (`/usr/lib/jellyfin-ffmpeg`, installed with Jellyfin on Debian/Ubuntu).

## Everyday commands

| Command | What it does |
| --- | --- |
| `nightshift preview` | Show what tonight would do. Changes nothing. |
| `nightshift run` | Do it now. fixit and sortit still show a preview and ask first. |
| `grablater "LINK"` | Save a YouTube link to grab tonight |
| `follow add "LINK" Episode` | Follow a YouTube series or channel; each night only new videos come down (optional words filter titles) |
| `follow list` / `follow remove 2` | See what you follow, or stop following one |
| `grab "LINK"` | Grab a YouTube link right now (`grab -m` for audio only) |
| `fixit` / `fixit library` | Convert movies in your downloads / your whole Movies library |
| `sortit` | Sort downloads into your libraries |
| `nightlog` | Read last night's log |
| `nightshift plugins` | See which plugins are on |
| `nightshift update` | Get the newest version |

## Settings

`~/.config/nightshift/settings.conf`: folder paths, folders to never touch, the stop hour, the free-space minimum, an optional Jellyfin API key, and an on/off switch for every plugin.

## Make your own plugin

Drop a file named like `50-myidea.sh` into `~/.config/nightshift/plugins/`. Plugins run in number order. A plugin is three things:

```bash
DESC="one line about what it does"

preview() {
  echo "  what I would do"        # change nothing here
}

run() {
  echo "  doing it"               # "$AUTO" is "yes" when running unattended at midnight
}
```

Your settings are available as `$NS_INCOMING`, `$NS_MOVIES`, `$NS_MUSIC`, `$NS_YOUTUBE` and friends. Turn it off with `PLUGIN_myidea=off` in settings. Updates never touch your plugins folder.

## Share your plugin

Made a plugin? [Open a Share a plugin issue](https://github.com/kk7pnw-png/nightshift-jellyfin/issues/new?template=plugin.md). We test each one and list the good ones in [COMMUNITY-PLUGINS.md](COMMUNITY-PLUGINS.md).

## License

MIT. See `LICENSE`.

## Support

Nightshift is free and always will be. If it saves you some late nights, you can leave a tip on Ko-fi: https://ko-fi.com/internetfamous
