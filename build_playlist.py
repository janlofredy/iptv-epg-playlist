#!/usr/bin/env python3
"""Fetch a source M3U playlist, map live channels to verified XMLTV EPG IDs, and emit clean M3U playlists."""

from __future__ import annotations

import argparse
import gzip
import os
import re
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

# Ordered by priority: PH/Asia feeds first, then JP/US/UK, then Roku & Rakuten.
EPG_FEEDS: list[tuple[str, str]] = [
    ("PH2", "https://epgshare01.online/epgshare01/epg_ripper_PH2.xml.gz"),
    ("SG1", "https://epgshare01.online/epgshare01/epg_ripper_SG1.xml.gz"),
    ("MY1", "https://epgshare01.online/epgshare01/epg_ripper_MY1.xml.gz"),
    ("HK1", "https://epgshare01.online/epgshare01/epg_ripper_HK1.xml.gz"),
    ("ID1", "https://epgshare01.online/epgshare01/epg_ripper_ID1.xml.gz"),
    ("JP1", "https://epgshare01.online/epgshare01/epg_ripper_JP1.xml.gz"),
    ("US2", "https://epgshare01.online/epgshare01/epg_ripper_US2.xml.gz"),
    ("UK1", "https://epgshare01.online/epgshare01/epg_ripper_UK1.xml.gz"),
    ("Roku", "https://github.com/matthuisman/i.mjh.nz/raw/master/Roku/all.xml.gz"),
    ("Rakuten", "https://raw.githubusercontent.com/BuddyChewChew/RakutenTV/main/epg.xml"),
]

LIVE_GROUPS = {
    "Converge",
    "NEWS CHANNELS",
    "SPORTS CHANNELS",
    "Roku Channels",
    "Rage Media Network Radio Stations",
}

SKIP_CHANNEL_NAMES = {
    "CHANNELS NOTICE",
    "CHANNELS NOTICE!!!",
}

# Normalized channel name -> list of candidate XMLTV IDs or normalized display-names (checked in order).
ALIAS_MAP: dict[str, list[str]] = {
    "kapamilyachannelhd": ["Kapamilya.Channel.ph"],
    "kapamilyachannel": ["Kapamilya.Channel.ph"],
    "gma7": ["GMA.ph"],
    "tv5": ["TV5.ph", "TV5.HD.ph"],
    "cnninternational": ["CNN.HD.ph"],
    "pbo": ["PBO.ph"],
    "vivacinema": ["VIVA.Cinema.ph"],
    "tmc": ["Tagalized.Movie.Channel.ph"],
    "onesports": ["One.Sports.HD.ph"],
    "ptv4": ["PTV.4.ph", "PTV.ph"],
    "a2z": ["A2Z.ph", "a2z.Channel.11.ph"],
    "ibc13": ["IBC.13.ph", "IBC.TV.13.ph"],
    "net25": ["Net.25.ph"],
    "rptv": ["RPTV.HD.ph"],
    "fashiontv": ["Fashion.TV.HD.ph"],
    "channelnewsasia": ["CNA.ph"],
    "arirang": ["Arirang.ph"],
    "cinemax": ["Cinemax.ph"],
    "abcaustralia": ["ABC.Australia.ph"],
    "bilyonaryochannel": ["Bilyonaryo.News.Channel.ph", "BILYONARYO.ph"],
    "bilyonaryonewschannel": ["Bilyonaryo.News.Channel.ph", "BILYONARYO.ph"],
    "premiersports": ["Premier.Sports.HD.ph", "PREMIERSPORTS1.ph"],
    "premiersports2": ["Premier.Sports.2.ph", "PREMIERSPORTS2.ph"],
    "gtv": ["GTV.ph"],
    "nhkworldjapan": ["NHK.World.Japan.ph"],
    "cgtn": ["CGTN.ph"],
    "taptv": ["TAPTV.ph"],
    "tapedge": ["TAPEDGE.ph"],
    "tapsports": ["Tap.Sports.ph", "TAPSPORTS.ph"],
    "tv5monde": ["TV5.Monde.ph"],
    "france24": ["France.24.ph"],
    "tvmaria": ["TV.Maria.ph"],
    "lotusmacao": ["Lotus.Macau.ph"],
    "cctv4": ["CCTV.4.ph"],
    "solarflix": ["Solar.Flix.ph"],
    "jeepneytv": ["Jeepney.TV.ph"],
    "myxphilippines": ["MYX.ph"],
    "metrochannel": ["Metro.Channel.ph"],
    "cinemaone": ["Cinema.One.ph"],
    "tapmovies": ["TAP.Movies.HD.ph", "TAPMOVIES.ph"],
    "tapactionflix": ["TAPACTIONFLIX.ph"],
    "knowledgechannel": ["Knowledge.Channel.ph"],
    "aljazeera": ["Al.Jazeera.ph", "Al.Jazeera.English.id"],
    "ancph": ["ANC.ph"],
    "abanteradyo": ["Abante.News.TV.ph", "ABANTE.ph"],
    "bloomberg": ["Bloomberg.ph"],
    "bloombergtv": ["Bloomberg.ph"],
    # International / Asia / US / UK lookups (verified against downloaded XMLTV IDs)
    "hbo": ["HBO.(HD).sg", "HBO.HD.my", "HBO.id", "HBO.hk"],
    "warnertv": ["Warner.TV.(HD).sg", "Warner.TV.HD.my", "Warner.TV.id", "Warner.TV.hk"],
    "cartoonnetwork": ["Cartoon.Network.(HD).sg", "Cartoon.Network.HD.my", "Cartoon.Network.id", "Cartoon.Network.hk"],
    "cartoonito": ["Cartoonito.sg", "Cartoonito.my", "Cartoonito.id", "Cartoonito.hk"],
    "nickjr": ["Nick.Jr..sg", "Nick.Jr..my", "Nick.Jr..id", "Nick.Jr..hk"],
    "celestialclassicmovies": ["Celestial.Classic.Movies.sg", "Celestial.Classic.Movies.my", "Celestial.Classic.Movies.id", "Celestial.Classic.Movies.hk"],
    "thrill": ["Thrill.sg", "Thrill.my", "Thrill.id", "Thrill.hk"],
    "kix": ["KIX.(HD).sg", "KIX.HD.my", "KIX.id", "KIX.hk"],
    "kbsworld": ["KBS.World.(HD).sg", "KBS.World.HD.my", "KBS.World.id", "KBS.World.hk"],
    "dwnews": ["DW.English.sg", "DW.English.id", "DW.hk"],
    "ewtn": ["EWTN.-.Eternal.Word.Television.Network.HD.us2", "EWTN.Catholic.uk"],
    "tveinternacional": ["TVE.us2"],
    "phoenixinfonews": ["Phoenix.InfoNews.Channel.hk", "Phoenix.InfoNews.id"],
    "tbnasia": ["TBN.Asia.id"],
    "cbsnews": ["CBS.News.National.Stream.us2", "70881c73b6275623ace6c5c3603a339c"],
    "foxnewsnow": ["Fox.News.Channel.HD.us2", "FOX.News.Channel.sg"],
    "euronewsworld": ["Euronews.uk", "Euronews.id"],
    "wion": ["WION.sg", "WION.id"],
    "theaccuweatherchannel": ["AccuWeather.HD.us2", "f95c40a17cfe5b9fb1970192e378fb0c"],
    "dzmmteleradyo": ["DZMM.Radyo.Patrol.us2"],
    "fifaplus": ["b8c4d1dc632d5402afce99ee70859b5e"],
    "racerselect": ["RACER.Network.HD.us2"],
    "bsfuji": ["BSフジ.jp"],
    "bs10": ["BS10.jp", "BS10スターチャンネル.jp"],
    "bsnittele": ["BS日テレ.jp"],
    "nhkbs": ["NHK.BS.jp"],
}


def normalize_name(name: str) -> str:
    """Normalize a channel display name for fuzzy-free matching."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower()
    # Strip trailing/bracketed quality or geo markers
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"\[[^\]]*\]", " ", text)
    text = re.sub(r"\b(hd|sd|fhd|uhd|4k|1080p|720p)\b", " ", text)
    text = re.sub(r"[^a-z0-9]+", "", text)
    return text


def fetch_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def load_epg_catalog() -> tuple[dict[str, str], dict[str, tuple[str, str]]]:
    """Return (id_to_feed, norm_name_to_id_feed) across all EPG_FEEDS in priority order."""
    id_to_feed: dict[str, str] = {}
    norm_index: dict[str, tuple[str, str]] = {}

    for feed_name, url in EPG_FEEDS:
        print(f"Fetching EPG catalog: {feed_name} ({url})")
        raw = fetch_bytes(url)
        if url.endswith(".gz"):
            raw = gzip.decompress(raw)
        root = ET.fromstring(raw)
        count = 0
        for chan in root.findall("channel"):
            cid = (chan.attrib.get("id") or "").strip()
            if not cid:
                continue
            count += 1
            if cid not in id_to_feed:
                id_to_feed[cid] = feed_name
            for disp in chan.findall("display-name"):
                if not disp.text:
                    continue
                norm = normalize_name(disp.text)
                if norm and norm not in norm_index:
                    norm_index[norm] = (cid, feed_name)
        print(f"  -> {count} channels indexed")
    return id_to_feed, norm_index


def is_live_group(group: str) -> bool:
    return group in LIVE_GROUPS or group.startswith("RakutenTV")


def extract_attr(extinf: str, attr: str) -> str | None:
    m = re.search(rf'{re.escape(attr)}="([^"]*)"', extinf)
    return m.group(1) if m else None


def set_tvg_id(extinf: str, new_id: str) -> str:
    """Insert or replace tvg-id="..." on an #EXTINF line without touching other attributes or channel title."""
    if re.search(r'tvg-id="[^"]*"', extinf):
        return re.sub(r'tvg-id="[^"]*"', f'tvg-id="{new_id}"', extinf, count=1)
    m = re.match(r'^(\s*#EXTINF:[^\s,]+)(.*)$', extinf)
    if not m:
        return extinf
    prefix, rest = m.group(1), m.group(2)
    return f'{prefix} tvg-id="{new_id}"{rest}'


def resolve_channel_id(
    channel_name: str,
    existing_id: str,
    id_to_feed: dict[str, str],
    norm_index: dict[str, tuple[str, str]],
) -> tuple[str | None, str | None]:
    """Return (resolved_tvg_id, feed_name) or (None, None)."""
    if existing_id and existing_id in id_to_feed:
        return existing_id, id_to_feed[existing_id]

    norm = normalize_name(channel_name)
    if not norm:
        return None, None

    if norm in ALIAS_MAP:
        for candidate in ALIAS_MAP[norm]:
            if candidate in id_to_feed:
                return candidate, id_to_feed[candidate]
            cand_norm = normalize_name(candidate)
            if cand_norm in norm_index:
                return norm_index[cand_norm]

    if norm in norm_index:
        return norm_index[norm]

    return None, None


def build_playlists(out_dir: Path, source_url: str) -> None:
    id_to_feed, norm_index = load_epg_catalog()

    print(f"\nFetching source M3U: {source_url}")
    raw_m3u = fetch_bytes(source_url).decode("utf-8", errors="replace")
    lines = raw_m3u.splitlines()

    used_feeds: set[str] = set()
    full_body: list[str] = []
    live_body: list[str] = []

    stats: dict[str, list[int]] = {}  # group -> [total, matched]
    unmatched: dict[str, list[str]] = {}

    i = 0
    while i < len(lines):
        line = lines[i].rstrip("\r\n")
        stripped = line.strip()

        # Drop all #EXTM3U headers (we emit a single clean header on line 1)
        if stripped.startswith("#EXTM3U"):
            i += 1
            continue

        # Handle #EXTINF entries
        if stripped.startswith("#EXTINF"):
            # Check for malformed orphan #EXTINF (e.g. `#EXTINF:-1 group-logo="..."` without comma or URL)
            next_line = lines[i + 1].rstrip("\r\n") if i + 1 < len(lines) else ""
            if "," not in stripped and not next_line.strip().startswith(("http://", "https://")):
                full_body.append(line)
                i += 1
                continue

            group = extract_attr(line, "group-title") or "(none)"
            chan_name = line.rsplit(",", 1)[-1].strip() if "," in line else ""
            existing_id = (extract_attr(line, "tvg-id") or "").strip()

            out_line = line
            if is_live_group(group) and chan_name not in SKIP_CHANNEL_NAMES:
                key = "RakutenTV*" if group.startswith("RakutenTV") else group
                s = stats.setdefault(key, [0, 0])
                s[0] += 1

                resolved_id, feed_name = resolve_channel_id(
                    chan_name, existing_id, id_to_feed, norm_index
                )
                if resolved_id and feed_name:
                    s[1] += 1
                    used_feeds.add(feed_name)
                    if resolved_id != existing_id:
                        out_line = set_tvg_id(out_line, resolved_id)
                else:
                    unmatched.setdefault(key, []).append(
                        f"{chan_name} (existing={existing_id!r})"
                    )

            full_body.append(out_line)
            if is_live_group(group):
                live_body.append(out_line)

            # Copy paired stream URL (and any intervening blank/VLCOPT lines if present)
            if i + 1 < len(lines):
                url_line = lines[i + 1].rstrip("\r\n")
                full_body.append(url_line)
                if is_live_group(group):
                    live_body.append(url_line)
                i += 2
                continue

            i += 1
            continue

        # Preserve non-EXTINF lines in full playlist
        full_body.append(line)
        i += 1

    active_epg_urls = [url for name, url in EPG_FEEDS if name in used_feeds]
    header = f'#EXTM3U url-tvg="{", ".join(active_epg_urls)}"'

    full_path = out_dir / "playlist.m3u"
    live_path = out_dir / "live.m3u"

    full_path.write_text(header + "\n" + "\n".join(full_body) + "\n", encoding="utf-8")
    live_path.write_text(header + "\n" + "\n".join(live_body) + "\n", encoding="utf-8")

    print("\n=== EPG Coverage Summary ===")
    total_live = 0
    total_matched = 0
    for grp, (tot, matched) in sorted(stats.items()):
        total_live += tot
        total_matched += matched
        pct = (matched / tot * 100) if tot else 0.0
        print(f"  {grp}: {matched}/{tot} ({pct:.1f}%)")
    overall_pct = (total_matched / total_live * 100) if total_live else 0.0
    print(f"  TOTAL LIVE: {total_matched}/{total_live} ({overall_pct:.1f}%)")

    print("\n=== Included EPG Feeds ===")
    for u in active_epg_urls:
        print(f"  - {u}")

    print("\n=== Unmatched Live Channels ===")
    for grp, items in sorted(unmatched.items()):
        print(f"  [{grp}] ({len(items)}):")
        for item in items:
            print(f"    - {item}")

    print(f"\nWrote {full_path} ({full_path.stat().st_size:,} bytes)")
    print(f"Wrote {live_path} ({live_path.stat().st_size:,} bytes)")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Map live M3U channels to verified XMLTV EPG IDs and emit playlist.m3u and live.m3u."
    )
    parser.add_argument(
        "--source",
        default=os.environ.get("SOURCE_M3U_URL", ""),
        help="Source M3U URL (or set SOURCE_M3U_URL environment variable).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if not args.source:
        print(
            "Error: provide --source <source-m3u-url> or set SOURCE_M3U_URL.",
            file=sys.stderr,
        )
        sys.exit(2)
    build_playlists(Path(__file__).resolve().parent, args.source)
