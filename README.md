# iptv-epg-playlist

EPG-mapped M3U playlists and merged XMLTV guide for live TV and VOD.

## Playlist & EPG URLs

- **Full Playlist (Live TV + VOD):**
  `https://raw.githubusercontent.com/janlofredy/iptv-epg-playlist/main/playlist.m3u`
- **Live TV Only (recommended for Jellyfin):**
  `https://raw.githubusercontent.com/janlofredy/iptv-epg-playlist/main/live.m3u`
- **Merged EPG Guide (XMLTV, 2.1 MB / 47,382 programmes):**
  `https://raw.githubusercontent.com/janlofredy/iptv-epg-playlist/main/epg.xml.gz`

## Jellyfin Setup

1. **Dashboard → Live TV → Tuner Devices → `+` → M3U Tuner**
   - File or URL: `https://raw.githubusercontent.com/janlofredy/iptv-epg-playlist/main/live.m3u`
2. **Dashboard → Live TV → TV Guide Data Providers → `+` → XMLTV**
   - Easiest (single URL snapshot): `https://raw.githubusercontent.com/janlofredy/iptv-epg-playlist/main/epg.xml.gz`
   - Or, for daily auto-updating schedules without re-running the script, add the individual upstream XMLTV URLs listed below.
3. Click **Refresh Guide Data**.

## Features

1. **Single Line-1 `url-tvg` Header:** Consolidates all active XMLTV EPG sources into a single `#EXTM3U url-tvg="..."` header on line 1 with no duplicate `#EXTM3U` lines or dead EPG URLs.
2. **Active-Schedule EPG Matching:** Prefers XMLTV channel IDs that have active `<programme>` schedules (falling back from empty-schedule feeds to `SG1`/`MY1`/`HK1`/`ID1`/`US2`/`UK1`).
3. **Merged `epg.xml.gz`:** Pre-filtered XMLTV containing only the matched live channels and their programmes.

## Live Channel EPG Coverage & Numbering

| Group | Channel Numbers | Matched | With Active Schedules | Total |
| --- | :---: | ---: | ---: | ---: |
| Converge | `100–185` | 57 (66.3%) | 49 (57.0%) | 86 |
| NEWS CHANNELS | `186–204` | 17 (89.5%) | 17 (89.5%) | 19 |
| SPORTS CHANNELS | `205–261` | 48 (84.2%) | 48 (84.2%) | 57 |
| Roku Channels | `262–609` | 299 (85.9%) | 299 (85.9%) | 348 |
| RakutenTV (UK) | `610–773` | 149 (90.9%) | 148 (90.2%) | 164 |
| Rage Media Network Radio Stations | `774–780` | 0 (0.0%) | 0 (0.0%) | 7 |
| **Total Live** | **`100–780`** | **570 (83.7%)** | **561 (82.4%)** | **681** |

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
