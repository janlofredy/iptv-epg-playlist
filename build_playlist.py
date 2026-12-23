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
from collections import Counter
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
    "cnninternational": ["CNN.HD.ph", "CNN.International.(HD).sg", "CNN.International.id", "CNN.International.hk"],
    "pbo": ["PBO.ph"],
    "vivacinema": ["VIVA.Cinema.ph"],
    "tmc": ["Tagalized.Movie.Channel.ph"],
    "onesports": ["One.Sports.HD.ph"],
    "ptv4": ["PTV.4.ph", "PTV.ph"],
    "a2z": ["A2Z.ph", "a2z.Channel.11.ph"],
    "ibc13": ["IBC.13.ph", "IBC.TV.13.ph"],
    "net25": ["Net.25.ph"],
    "rptv": ["RPTV.HD.ph"],
    "fashiontv": ["Fashion.TV.HD.ph", "Fashion.TV.id", "Fashion.TV.hk"],
    "channelnewsasia": ["CNA.ph", "CNA.(HD).sg", "CNA.id", "CNA.hk"],
    "arirang": ["Arirang.ph", "Arirang.TV.sg", "Arirang.id", "Arirang.hk"],
    "cinemax": ["Cinemax.ph", "Cinemax.(HD).sg", "Cinemax.HD.my", "Cinemax.id", "Cinemax.hk"],
    "abcaustralia": ["ABC.Australia.ph"],
    "bilyonaryochannel": ["Bilyonaryo.News.Channel.ph", "BILYONARYO.ph"],
    "bilyonaryonewschannel": ["Bilyonaryo.News.Channel.ph", "BILYONARYO.ph"],
    "premiersports": ["Premier.Sports.HD.ph", "PREMIERSPORTS1.ph"],
    "premiersports2": ["Premier.Sports.2.ph", "PREMIERSPORTS2.ph"],
    "gtv": ["GTV.ph"],
    "nhkworldjapan": ["NHK.World.Japan.ph", "NHK.World.–.Japan.(HD).sg", "NHK.WORLD-JAPAN.hk", "NHK.World.Japan.id"],
    "cgtn": ["CGTN.ph", "CGTN.sg", "CGTN.hk", "CGTN.id", "CGTN.uk"],
    "taptv": ["TAPTV.ph"],
    "tapedge": ["TAPEDGE.ph"],
    "tapsports": ["Tap.Sports.ph", "TAPSPORTS.ph"],
    "tv5monde": ["TV5.Monde.ph", "TV5MONDE.Asie.sg", "TV5MONDE.Asie.id", "TV5MONDE.hk"],
    "france24": ["France.24.ph", "France.24.English.id", "France.24.English.sg", "France.24.uk"],
    "tvmaria": ["TV.Maria.ph"],
    "lotusmacao": ["Lotus.Macau.ph"],
    "cctv4": ["CCTV.4.ph", "CCTV.4.sg", "CCTV.4.hk", "CCTV.4.id"],
    "solarflix": ["Solar.Flix.ph"],
    "jeepneytv": ["Jeepney.TV.ph"],
    "myxphilippines": ["MYX.ph"],
    "metrochannel": ["Metro.Channel.ph"],
    "cinemaone": ["Cinema.One.ph"],
    "tapmovies": ["TAP.Movies.HD.ph", "TAPMOVIES.ph"],
    "tapactionflix": ["TAPACTIONFLIX.ph"],
    "knowledgechannel": ["Knowledge.Channel.ph"],
    "aljazeera": ["Al.Jazeera.ph", "Al.Jazeera.English.id", "Al.Jazeera.English.sg", "Al.Jazeera.English.uk"],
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


def fetch_bytes(source: str) -> bytes:
    if not source.startswith(("http://", "https://")):
        return Path(source).read_bytes()
    req = urllib.request.Request(source, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def load_epg_catalog() -> tuple[
    dict[str, str],
    set[str],
    dict[str, tuple[str, str]],
    dict[str, tuple[str, str]],
    list[tuple[str, ET.Element]],
]:
    """Load XMLTV feeds and return (id_to_feed, ids_with_programmes, norm_scheduled, norm_any, feed_roots)."""
    id_to_feed: dict[str, str] = {}
    prog_counts: Counter[str] = Counter()
    norm_scheduled: dict[str, tuple[str, str]] = {}
    norm_any: dict[str, tuple[str, str]] = {}
    feed_roots: list[tuple[str, ET.Element]] = []

    for feed_name, url in EPG_FEEDS:
        print(f"Fetching EPG catalog: {feed_name} ({url})")
        raw = fetch_bytes(url)
        if url.endswith(".gz"):
            raw = gzip.decompress(raw)
        root = ET.fromstring(raw)
        feed_roots.append((feed_name, root))

        feed_prog_counts: Counter[str] = Counter()
        for prog in root.findall("programme"):
            pcid = (prog.attrib.get("channel") or "").strip()
            if pcid:
                feed_prog_counts[pcid] += 1
                prog_counts[pcid] += 1

        count = 0
        for chan in root.findall("channel"):
            cid = (chan.attrib.get("id") or "").strip()
            if not cid:
                continue
            count += 1
            if cid not in id_to_feed:
                id_to_feed[cid] = feed_name
            has_progs = feed_prog_counts[cid] > 0
            for disp in chan.findall("display-name"):
                if not disp.text:
                    continue
                norm = normalize_name(disp.text)
                if not norm:
                    continue
                if has_progs and norm not in norm_scheduled:
                    norm_scheduled[norm] = (cid, feed_name)
                if norm not in norm_any:
                    norm_any[norm] = (cid, feed_name)
        print(f"  -> {count} channels indexed ({sum(1 for v in feed_prog_counts.values() if v > 0)} with schedules)")

    ids_with_programmes = {cid for cid, cnt in prog_counts.items() if cnt > 0}
    return id_to_feed, ids_with_programmes, norm_scheduled, norm_any, feed_roots


def is_live_group(group: str) -> bool:
    return group in LIVE_GROUPS or group.startswith("RakutenTV")


def extract_attr(extinf: str, attr: str) -> str | None:
    m = re.search(rf'{re.escape(attr)}="([^"]*)"', extinf)
    return m.group(1) if m else None


def set_attr(extinf: str, attr: str, value: str) -> str:
    """Insert or replace attr="value" on an #EXTINF line without touching the channel title."""
    head, sep, tail = extinf.partition(",")
    pattern = rf'{re.escape(attr)}="[^"]*"'
    if re.search(pattern, head):
        head = re.sub(pattern, f'{attr}="{value}"', head, count=1)
    else:
        m = re.match(r'^(\s*#EXTINF:\s*[^\s,]+)(.*)$', head)
        if m:
            head = f'{m.group(1)} {attr}="{value}"{m.group(2)}'
    return f"{head}{sep}{tail}"


def live_group_sort_key(group: str) -> tuple[int, str]:
    order = {
        "Converge": 0,
        "NEWS CHANNELS": 1,
        "SPORTS CHANNELS": 2,
        "Roku Channels": 3,
        "Rage Media Network Radio Stations": 5,
    }
    if group in order:
        return (order[group], group)
    if group.startswith("RakutenTV"):
        return (4, group)
    return (6, group)


def resolve_channel_id(
    channel_name: str,
    existing_id: str,
    id_to_feed: dict[str, str],
    ids_with_programmes: set[str],
    norm_scheduled: dict[str, tuple[str, str]],
    norm_any: dict[str, tuple[str, str]],
) -> tuple[str | None, str | None]:
    """Return (resolved_tvg_id, feed_name) preferring IDs with active schedules."""
    norm = normalize_name(channel_name)

    # Pass 1: prefer IDs that actually have <programme> schedule entries
    if existing_id and existing_id in ids_with_programmes and existing_id in id_to_feed:
        return existing_id, id_to_feed[existing_id]

    if norm and norm in ALIAS_MAP:
        for candidate in ALIAS_MAP[norm]:
            if candidate in ids_with_programmes and candidate in id_to_feed:
                return candidate, id_to_feed[candidate]
            cand_norm = normalize_name(candidate)
            if cand_norm in norm_scheduled:
                return norm_scheduled[cand_norm]

    if norm and norm in norm_scheduled:
        return norm_scheduled[norm]

    # Pass 2: fallback to any valid <channel> ID even if 0 programmes currently
    if existing_id and existing_id in id_to_feed:
        return existing_id, id_to_feed[existing_id]

    if norm and norm in ALIAS_MAP:
        for candidate in ALIAS_MAP[norm]:
            if candidate in id_to_feed:
                return candidate, id_to_feed[candidate]
            cand_norm = normalize_name(candidate)
            if cand_norm in norm_any:
                return norm_any[cand_norm]

    if norm and norm in norm_any:
        return norm_any[norm]

    return None, None


def write_merged_epg(
    out_path: Path,
    matched_ids: set[str],
    id_to_feed: dict[str, str],
    feed_roots: list[tuple[str, ET.Element]],
) -> int:
    """Write a single gzipped XMLTV file containing only matched channels and their programmes."""
    tv = ET.Element("tv", {"generator-info-name": "iptv-epg-playlist"})
    seen_channels: set[str] = set()
    prog_total = 0

    for feed_name, root in feed_roots:
        for chan in root.findall("channel"):
            cid = (chan.attrib.get("id") or "").strip()
            if cid in matched_ids and cid not in seen_channels and id_to_feed.get(cid) == feed_name:
                seen_channels.add(cid)
                tv.append(chan)

    for feed_name, root in feed_roots:
        for prog in root.findall("programme"):
            pcid = (prog.attrib.get("channel") or "").strip()
            if pcid in matched_ids and id_to_feed.get(pcid) == feed_name:
                tv.append(prog)
                prog_total += 1

    xml_bytes = ET.tostring(tv, encoding="utf-8", xml_declaration=True)
    out_path.write_bytes(gzip.compress(xml_bytes, compresslevel=9))
    return prog_total


def build_playlists(out_dir: Path, source_url: str, start_chno: int = 100) -> None:
    id_to_feed, ids_with_programmes, norm_scheduled, norm_any, feed_roots = load_epg_catalog()

    print(f"\nFetching source M3U: {source_url}")
    raw_m3u = fetch_bytes(source_url).decode("utf-8", errors="replace")
    lines = raw_m3u.splitlines()

    used_feeds: set[str] = set()
    matched_ids: set[str] = set()
    full_body: list[str] = []
    # (sort_key, orig_idx, full_body_idx, top_group, extinf_line, url_line)
    live_entries: list[tuple[tuple[int, str], int, int, str, str, str | None]] = []

    stats: dict[str, list[int]] = {}  # group -> [total, matched, scheduled]
    unmatched: dict[str, list[str]] = {}
    orig_idx = 0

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
                s = stats.setdefault(key, [0, 0, 0])
                s[0] += 1

                resolved_id, feed_name = resolve_channel_id(
                    chan_name,
                    existing_id,
                    id_to_feed,
                    ids_with_programmes,
                    norm_scheduled,
                    norm_any,
                )
                if resolved_id and feed_name:
                    s[1] += 1
                    if resolved_id in ids_with_programmes:
                        s[2] += 1
                    used_feeds.add(feed_name)
                    matched_ids.add(resolved_id)
                    if resolved_id != existing_id:
                        out_line = set_attr(out_line, "tvg-id", resolved_id)
                else:
                    unmatched.setdefault(key, []).append(
                        f"{chan_name} (existing={existing_id!r})"
                    )

            full_idx = len(full_body)
            full_body.append(out_line)

            url_line: str | None = None
            if i + 1 < len(lines):
                url_line = lines[i + 1].rstrip("\r\n")
                full_body.append(url_line)

            if is_live_group(group) and chan_name not in SKIP_CHANNEL_NAMES:
                top_group = "RakutenTV*" if group.startswith("RakutenTV") else group
                live_entries.append(
                    (live_group_sort_key(group), orig_idx, full_idx, top_group, out_line, url_line)
                )
                orig_idx += 1

            i += 2 if url_line is not None else 1
            continue

        # Preserve non-EXTINF lines in full playlist
        full_body.append(line)
        i += 1

    # Sort live channels by group order and assign sequential tvg-chno starting at start_chno
    live_entries.sort(key=lambda item: (item[0], item[1]))
    live_body: list[str] = []
    chno_ranges: dict[str, list[int]] = {}
    chno = start_chno
    for _sort_key, _orig_idx, full_idx, top_group, out_line, url_line in live_entries:
        numbered_line = set_attr(out_line, "tvg-chno", str(chno))
        full_body[full_idx] = numbered_line
        live_body.append(numbered_line)
        if url_line is not None:
            live_body.append(url_line)
        if top_group not in chno_ranges:
            chno_ranges[top_group] = [chno, chno]
        else:
            chno_ranges[top_group][1] = chno
        chno += 1

    active_epg_urls = [url for name, url in EPG_FEEDS if name in used_feeds]
    header = f'#EXTM3U url-tvg="{", ".join(active_epg_urls)}"'

    full_path = out_dir / "playlist.m3u"
    live_path = out_dir / "live.m3u"
    epg_path = out_dir / "epg.xml.gz"

    full_path.write_text(header + "\n" + "\n".join(full_body) + "\n", encoding="utf-8")
    live_path.write_text(header + "\n" + "\n".join(live_body) + "\n", encoding="utf-8")
    prog_total = write_merged_epg(epg_path, matched_ids, id_to_feed, feed_roots)

    print("\n=== EPG Coverage Summary ===")
    total_live = 0
    total_matched = 0
    total_sched = 0
    for grp, (tot, matched, sched) in sorted(stats.items()):
        total_live += tot
        total_matched += matched
        total_sched += sched
        pct = (matched / tot * 100) if tot else 0.0
        spct = (sched / tot * 100) if tot else 0.0
        print(f"  {grp}: {matched}/{tot} matched ({pct:.1f}%), {sched}/{tot} with schedules ({spct:.1f}%)")
    overall_pct = (total_matched / total_live * 100) if total_live else 0.0
    overall_spct = (total_sched / total_live * 100) if total_live else 0.0
    print(f"  TOTAL LIVE: {total_matched}/{total_live} matched ({overall_pct:.1f}%), {total_sched}/{total_live} with schedules ({overall_spct:.1f}%)")

    print("\n=== Channel Numbering ===")
    for grp, (lo, hi) in chno_ranges.items():
        print(f"  {grp}: {lo}–{hi} ({hi - lo + 1} channels)")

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
    print(f"Wrote {epg_path} ({epg_path.stat().st_size:,} bytes, {prog_total:,} programmes)")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Map live M3U channels to verified XMLTV EPG IDs and emit playlist.m3u and live.m3u."
    )
    parser.add_argument(
        "--source",
        default=os.environ.get("SOURCE_M3U_URL", ""),
        help="Source M3U URL (or set SOURCE_M3U_URL environment variable).",
    )
    parser.add_argument(
        "--start-chno",
        type=int,
        default=100,
        help="Starting channel number for sequential tvg-chno assignment (default: 100).",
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
    build_playlists(Path(__file__).resolve().parent, args.source, start_chno=args.start_chno)
