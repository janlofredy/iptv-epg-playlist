# iptv-epg-playlist

EPG-mapped M3U playlists for live TV and VOD.

## Playlist URLs (for IPTV Players)

Paste either raw URL into TiviMate, Televizo, OTT Navigator, IPTV Smarters, or Kodi:

- **Full Playlist (Live TV + VOD):**
  `https://raw.githubusercontent.com/janlofredy/iptv-epg-playlist/main/playlist.m3u`
- **Live TV Only:**
  `https://raw.githubusercontent.com/janlofredy/iptv-epg-playlist/main/live.m3u`

## Features

1. **Single Line-1 `url-tvg` Header:** Consolidates all active XMLTV EPG sources into a single `#EXTM3U url-tvg="..."` header on line 1 with no duplicate `#EXTM3U` lines or dead EPG URLs.
2. **Mapped `tvg-id`s:** Resolves `tvg-id` tags for Converge, News, Sports, Roku, and RakutenTV channels against live XMLTV channel catalogs.

## Live Channel EPG Coverage

| Group | Matched | Total | Coverage |
| --- | ---: | ---: | ---: |
| Converge | 57 | 86 | 66.3% |
| NEWS CHANNELS | 17 | 19 | 89.5% |
| SPORTS CHANNELS | 48 | 57 | 84.2% |
| RakutenTV (UK) | 149 | 164 | 90.9% |
| Roku Channels | 299 | 348 | 85.9% |
| Rage Media Network Radio Stations | 0 | 7 | 0.0% |
| **Total Live** | **570** | **681** | **83.7%** |

## Embedded EPG Sources (`url-tvg`)

- `https://epgshare01.online/epgshare01/epg_ripper_PH2.xml.gz`
- `https://epgshare01.online/epgshare01/epg_ripper_SG1.xml.gz`
- `https://epgshare01.online/epgshare01/epg_ripper_MY1.xml.gz`
- `https://epgshare01.online/epgshare01/epg_ripper_HK1.xml.gz`
- `https://epgshare01.online/epgshare01/epg_ripper_ID1.xml.gz`
- `https://epgshare01.online/epgshare01/epg_ripper_JP1.xml.gz`
- `https://epgshare01.online/epgshare01/epg_ripper_US2.xml.gz`
- `https://epgshare01.online/epgshare01/epg_ripper_UK1.xml.gz`
- `https://github.com/matthuisman/i.mjh.nz/raw/master/Roku/all.xml.gz`
- `https://raw.githubusercontent.com/BuddyChewChew/RakutenTV/main/epg.xml`

## Regenerating Locally

```bash
python3 build_playlist.py --source "<source-m3u-url>"
```

Or via environment variable:

```bash
SOURCE_M3U_URL="<source-m3u-url>" python3 build_playlist.py
```
