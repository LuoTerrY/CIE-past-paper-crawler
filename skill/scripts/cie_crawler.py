#!/usr/bin/env python3
"""
CIE Past Papers Crawler — Bundled with cie-crawler skill.
Downloads IGCSE and A-Level past papers from https://cie.fraft.cn/
"""
import sys
import io
import re
import time
import random
from pathlib import Path
from urllib.parse import urljoin

if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import requests

BASE_URL = "https://cie.fraft.cn/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}

SEASON_MAP = {"m": "Mar", "s": "Jun", "w": "Nov"}
SEASON_FOLDER = {"Mar": "Spring", "Jun": "Summer", "Nov": "Winter"}


def find_skill_path():
    """Walk up from the script to find the skill root."""
    p = Path(__file__).resolve()
    for parent in [p] + list(p.parents):
        if (parent / "SKILL.md").exists():
            return parent
    return p.parent


def parse_filename(filename: str) -> dict | None:
    """Parse a CIE filename into components.

    Format: {subject}_{season}{year2}_{type}_{paper}.pdf
    e.g. 0580_s25_qp_11.pdf → subject=0580, season=Jun, year=2025, type=qp, paper=11
    """
    stem = filename.rsplit(".", 1)[0]
    parts = stem.rsplit("_", 3)
    if len(parts) < 4:
        return None
    code_part, type_part, paper_part = parts[1], parts[2], parts[3]
    subject = parts[0]

    season_code = code_part[0] if code_part else ""
    year2 = code_part[1:] if len(code_part) > 1 else ""
    season = SEASON_MAP.get(season_code, "")
    year = int("20" + year2) if year2.isdigit() else 0
    return {
        "subject": subject,
        "year": year,
        "season": season,
        "type": type_part,
        "paper": paper_part,
        "filename": filename,
    }


def subject_search(session: requests.Session, subject: str, year: int, season: str) -> list[dict] | None:
    """Query the CIE search API."""
    url = urljoin(BASE_URL, "obj/Common/Fetch/renum")
    try:
        resp = session.post(url, data={"subject": subject, "year": year, "season": season}, timeout=30)
        if resp.status_code == 429:
            return None  # rate limited
        resp.raise_for_status()
        return resp.json().get("rows", [])
    except requests.exceptions.RequestException:
        return None


def download(session: requests.Session, url: str, dest: Path) -> str:
    """Download a file. Returns 'skipped', 'downloaded', or 'failed'."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return "skipped"
    try:
        resp = session.get(url, timeout=120, stream=True)
        if resp.status_code == 429:
            return "failed"
        resp.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in resp.iter_content(chunk_size=65536):
                f.write(chunk)
        return "downloaded"
    except requests.exceptions.RequestException:
        return "failed"


def run(args: list[str]) -> str:
    """Main entry point. Accepts a list of CLI-style arguments and returns a summary string."""
    import argparse
    parser = argparse.ArgumentParser(description="CIE Past Papers Crawler")
    parser.add_argument("--subject", required=True, help="Subject code (e.g., 0455)")
    parser.add_argument("--years", nargs="+", type=int, required=True,
                        help="Year(s) to download. Range e.g. 2024 2025 means 2024-2025.")
    parser.add_argument("--seasons", nargs="+", choices=["Mar", "Jun", "Nov"],
                        default=["Mar", "Jun", "Nov"], help="Exam seasons")
    parser.add_argument("--papers", nargs="+", type=int, default=None,
                        help="Component numbers to download (e.g., 1 for paper1, or 1 3 for papers 1 and 3)")
    parser.add_argument("--types", nargs="+", choices=["qp", "ms", "gt", "er"],
                        default=["qp", "ms", "gt"], help="File types")
    parser.add_argument("--organize", choices=["year", "paper"], default="year",
                        help="Folder organization mode")
    parser.add_argument("--output", default=None, help="Output root directory")
    parser.add_argument("--delay", type=float, default=2.0, help="Base delay between requests")
    parsed = parser.parse_args(args)

    # Resolve output directory
    if parsed.output:
        output_root = Path(parsed.output).resolve()
    else:
        skill_path = find_skill_path()
        output_root = skill_path.parent.parent / "cie_papers"

    output_root.mkdir(parents=True, exist_ok=True)

    # Resolve year range
    years = sorted(set(parsed.years))
    if len(years) >= 2:
        years = list(range(min(years), max(years) + 1))

    session = requests.Session()
    session.headers.update(HEADERS)
    consecutive_429 = 0

    stats = {"found": 0, "downloaded": 0, "skipped": 0, "failed": 0, "rate_limited": 0}

    subject = parsed.subject.upper()

    for year in years:
        for season in parsed.seasons:
            # Search for files
            delay = parsed.delay + consecutive_429 * 2 + random.uniform(0, 1.0)
            time.sleep(delay)

            rows = subject_search(session, subject, year, season)
            if rows is None:
                consecutive_429 += 1
                print(f"  [{subject} {year} {season}] rate limited, backing off...", flush=True)
                time.sleep(5 * consecutive_429)
                rows = subject_search(session, subject, year, season)
                if rows is None:
                    consecutive_429 += 1
                    print(f"  [{subject} {year} {season}] still rate limited, skipping", flush=True)
                    continue
            consecutive_429 = 0

            if not rows:
                continue

            # Parse and filter files
            matched = []
            for row in rows:
                fn = row.get("file", "")
                if not fn or fn.startswith("cie:"):
                    continue
                info = parse_filename(fn)
                if not info:
                    continue

                # Filter by type
                if info["type"] not in parsed.types:
                    continue

                # Filter by paper/component
                if parsed.papers is not None:
                    comp = int(info["paper"][0])  # first digit = component
                    if comp not in parsed.papers:
                        continue

                matched.append((fn, info))

            if not matched:
                continue

            print(f"  [{subject} {year} {season}] {len(matched)} files to download", flush=True)

            for fn, info in matched:
                # Determine destination
                if parsed.organize == "paper":
                    comp = info["paper"][0]
                    dest_dir = output_root / subject / f"paper{comp}"
                else:  # year
                    season_folder = SEASON_FOLDER.get(season, season)
                    dest_dir = output_root / subject / str(year) / season_folder

                dest = dest_dir / fn
                url = urljoin(BASE_URL, f"obj/Common/Fetch/redir/{fn}")

                # Download with retry
                result = "failed"
                retries = 0
                max_retries = 5
                while result == "failed" and retries < max_retries:
                    if retries > 0:
                        backoff = parsed.delay * (2 ** retries) + random.uniform(0, 2)
                        print(f"    retry {retries}/{max_retries} for {fn} (wait {backoff:.0f}s)", flush=True)
                        time.sleep(backoff)
                    result = download(session, url, dest)
                    if result == "failed":
                        retries += 1
                        if retries < max_retries:
                            consecutive_429 += 1
                            stats["rate_limited"] += 1
                            time.sleep(5 * consecutive_429)

                stats["found"] += 1
                if result == "downloaded":
                    stats["downloaded"] += 1
                    print(f"  ✓ {fn}", flush=True)
                elif result == "skipped":
                    stats["skipped"] += 1
                    print(f"  - {fn} (already exists)", flush=True)
                else:
                    stats["failed"] += 1
                    print(f"  ✗ {fn} (failed after {max_retries} retries)", flush=True)

                consecutive_429 = max(0, consecutive_429 - 1)
                time.sleep(parsed.delay * random.uniform(0.5, 1.5) + consecutive_429)

    # Build summary
    lines = [
        f"Subject: {subject}",
        f"Output: {output_root / subject}",
        f"Files found: {stats['found']}",
        f"Downloaded: {stats['downloaded']}",
        f"Skipped (already exist): {stats['skipped']}",
        f"Failed: {stats['failed']}",
        f"Rate limited (recovered): {stats['rate_limited']}",
    ]
    if stats["failed"] > 0:
        lines.append(f"\n⚠ {stats['failed']} file(s) failed. Run again to retry (already-downloaded files are skipped).")
    return "\n".join(lines)


if __name__ == "__main__":
    result = run(sys.argv[1:])
    print(f"\n{'=' * 50}", flush=True)
    print(result, flush=True)
