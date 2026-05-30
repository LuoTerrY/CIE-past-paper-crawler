"""
CIE Past Papers Crawler - Frank的CIE工坊 (https://cie.fraft.cn/)
Downloads IGCSE and A-Level past papers and mark schemes.
"""
import os
import sys
import time
import json
import io
import random
from pathlib import Path
from urllib.parse import urljoin

# Force UTF-8 for stdout/stderr on Windows (handles emoji in subject names)
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://cie.fraft.cn/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}

# Rate limiting state
_consecutive_429s = 0
_base_delay = 0


def create_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(HEADERS)
    retries = Retry(total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
    adapter = HTTPAdapter(max_retries=retries)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def rate_limit():
    """Dynamic rate limiter that backs off on 429 responses."""
    global _consecutive_429s, _base_delay
    # Exponential backoff based on consecutive 429s
    extra = (2 ** _consecutive_429s - 1) * _base_delay
    jitter = random.uniform(0, _base_delay * 0.5)
    sleep_time = _base_delay + extra + jitter
    if _consecutive_429s > 0:
        print(f"    rate limit backoff: sleeping {sleep_time:.1f}s (consecutive 429s: {_consecutive_429s})")
    time.sleep(sleep_time)


def handle_response(resp: requests.Response, stats: dict):
    """Check response for 429 and handle accordingly."""
    global _consecutive_429s, _base_delay
    if resp.status_code == 429:
        _consecutive_429s += 1
        stats["rate_limited"] += 1
        rate_limit()
        return False
    _consecutive_429s = max(0, _consecutive_429s - 1)
    resp.raise_for_status()
    return True


def get_subjects(session: requests.Session) -> list[dict]:
    url = urljoin(BASE_URL, "obj/Common/Subject/combo")
    resp = session.post(url, timeout=30)
    resp.raise_for_status()
    return resp.json()


def search_files(session: requests.Session, subject: str, year: int, season: str) -> list[dict] | None:
    url = urljoin(BASE_URL, "obj/Common/Fetch/renum")
    for _ in range(3):
        try:
            resp = session.post(url, data={"subject": subject, "year": year, "season": season}, timeout=30)
            if handle_response(resp, {}):
                return resp.json().get("rows", [])
        except requests.exceptions.RequestException as e:
            print(f"[search error: {e}]")
            time.sleep(2)
    return None


def download_file(session: requests.Session, filename: str, output_dir: Path, stats: dict) -> bool:
    url = urljoin(BASE_URL, f"obj/Common/Fetch/redir/{filename}")

    subject_code = filename.split("_")[0]
    subject_dir = output_dir / subject_code
    subject_dir.mkdir(parents=True, exist_ok=True)

    output_path = subject_dir / filename

    if output_path.exists() and output_path.stat().st_size > 0:
        stats["skipped"] += 1
        return True

    for attempt in range(5):
        try:
            resp = session.get(url, timeout=120, stream=True)
            if not handle_response(resp, stats):
                continue
            resp.raise_for_status()
            with open(output_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            stats["downloaded"] += 1
            print(f"  ✓ {filename}")
            return True
        except requests.exceptions.RequestException as e:
            is_rate_limit = "429" in str(e)
            if is_rate_limit:
                stats["rate_limited"] += 1
                rate_limit()
                continue
            if attempt < 4:
                time.sleep(2 ** attempt)
                continue
            stats["failed"] += 1
            print(f"  ✗ {filename}: {e}")
            return False
    stats["failed"] += 1
    print(f"  ✗ {filename}: max retries exceeded")
    return False


def main():
    global _base_delay
    import argparse

    parser = argparse.ArgumentParser(description="CIE Past Papers Crawler")
    parser.add_argument("--output", "-o", default="./cie_papers", help="Output directory")
    parser.add_argument("--year-start", type=int, default=2001, help="Start year")
    parser.add_argument("--year-end", type=int, default=None, help="End year (default: current year)")
    parser.add_argument("--seasons", nargs="+", choices=["Mar", "Jun", "Nov"],
                        default=["Mar", "Jun", "Nov"], help="Seasons to download")
    parser.add_argument("--subjects", nargs="+", default=None,
                        help="Subject codes to download (e.g., 0580 9709). Default: all")
    parser.add_argument("--delay", type=float, default=1.5, help="Base delay between requests in seconds")
    parser.add_argument("--subject-delay", type=float, default=3.0,
                        help="Extra delay between different subjects")
    args = parser.parse_args()

    import datetime
    if args.year_end is None:
        args.year_end = datetime.date.today().year

    _base_delay = args.delay

    output_dir = Path(args.output).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    session = create_session()

    # Get subjects
    print("Fetching subject list...")
    all_subjects = get_subjects(session)
    print(f"Found {len(all_subjects)} subjects")

    if args.subjects:
        subjects = [s for s in all_subjects if s["value"] in args.subjects]
        if not subjects:
            print(f"No matching subjects found for: {args.subjects}")
            print("Available subjects:")
            for s in all_subjects:
                name_clean = s["text"].encode("utf-8", errors="replace").decode("utf-8")
                print(f"  {s['value']}: {name_clean}")
            sys.exit(1)
    else:
        subjects = all_subjects

    stats = {"downloaded": 0, "failed": 0, "skipped": 0, "rate_limited": 0}

    for si, subject in enumerate(subjects):
        code = subject["value"]
        name = subject["text"]
        print(f"\n{'='*60}")
        print(f"Subject ({si+1}/{len(subjects)}): {code} - {name}")

        if si > 0:
            time.sleep(args.subject_delay)

        for year in range(args.year_end, args.year_start - 1, -1):
            for season in args.seasons:
                print(f"  {code} {year} {season}...", end=" ", flush=True)
                time.sleep(args.delay)

                files = search_files(session, code, year, season)
                if not files:
                    print("no files")
                    continue

                file_entries = [f for f in files if f.get("file") and not f["file"].startswith("cie:")]
                print(f"{len(file_entries)} files")

                for entry in file_entries:
                    download_file(session, entry["file"], output_dir, stats)
                    time.sleep(args.delay * random.uniform(0.5, 1.5))

    print(f"\n{'='*60}")
    print(f"Summary: {stats['downloaded']} downloaded, {stats['failed']} failed, "
          f"{stats['skipped']} skipped, {stats['rate_limited']} rate limited")
    print(f"Output directory: {output_dir}")


if __name__ == "__main__":
    main()
