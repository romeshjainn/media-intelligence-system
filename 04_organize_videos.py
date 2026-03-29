"""
Script 4: Video Organization by Date
---------------------------------------
Scans the target folder recursively for video files.
Extracts the creation/recording date in this priority order:
  1. ffprobe metadata  (com.apple.quicktime.creationdate, creation_time, etc.)
  2. hachoir metadata  (date_time_original, creation_date, etc.)
  3. File last-modified timestamp (mtime)

Moves videos into:  _ORGANIZED_VIDEOS / YYYY / MM_MonthName / filename

Usage:
    python 04_organize_videos.py                    # uses current directory
    python 04_organize_videos.py --folder D:/Videos
    python 04_organize_videos.py --folder D:/Videos --dry-run

Install:
    pip install hachoir
    # ffmpeg must be installed and 'ffprobe' available on PATH
    # Download: https://ffmpeg.org/download.html
"""

import os
import sys
import json
import shutil
import argparse
import logging
import subprocess
from pathlib import Path
from datetime import datetime, timezone

try:
    from hachoir.parser import createParser
    from hachoir.metadata import extractMetadata
    HACHOIR_AVAILABLE = True
except ImportError:
    HACHOIR_AVAILABLE = False


VIDEO_EXTENSIONS = {
    ".mp4", ".m4v", ".mov", ".avi", ".mkv",
    ".flv", ".wmv", ".webm", ".mpeg", ".mpg",
    ".3gp", ".3g2", ".mts", ".m2ts", ".ts",
}
OUTPUT_DIR_NAME = "_ORGANIZED_VIDEOS"

# ISO 8601 and common ffprobe date formats to attempt parsing
FFPROBE_DATE_FORMATS = (
    "%Y-%m-%dT%H:%M:%S.%f%z",
    "%Y-%m-%dT%H:%M:%S%z",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d",
)


def setup_logging(base_folder: Path) -> logging.Logger:
    log_path = base_folder / f"organize_videos_{datetime.now():%Y%m%d_%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return logging.getLogger("videos")


# ── Date extraction helpers ───────────────────────────────────────────────────

def _parse_date_str(raw: str) -> datetime | None:
    raw = raw.strip()
    for fmt in FFPROBE_DATE_FORMATS:
        try:
            dt = datetime.strptime(raw[:len(fmt)], fmt)
            # Convert to naive local time if timezone-aware
            if dt.tzinfo is not None:
                dt = dt.astimezone(tz=None).replace(tzinfo=None)
            return dt
        except ValueError:
            continue
    return None


def ffprobe_date(path: Path) -> datetime | None:
    """Run ffprobe and extract the best available date tag."""
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        data = json.loads(result.stdout)
        tags = data.get("format", {}).get("tags", {})

        # Priority order of tag names (case-insensitive lookup)
        priority = [
            "com.apple.quicktime.creationdate",
            "date_time_original",
            "creation_time",
            "date",
            "recorded_date",
        ]
        tags_lower = {k.lower(): v for k, v in tags.items()}

        for key in priority:
            val = tags_lower.get(key)
            if val:
                dt = _parse_date_str(val)
                if dt:
                    return dt
    except (FileNotFoundError, subprocess.TimeoutExpired, json.JSONDecodeError, KeyError):
        pass
    return None


def hachoir_date(path: Path) -> datetime | None:
    """Use hachoir to extract metadata date fields."""
    if not HACHOIR_AVAILABLE:
        return None
    try:
        parser = createParser(str(path))
        if parser is None:
            return None
        with parser:
            metadata = extractMetadata(parser)
        if metadata is None:
            return None
        for attr in ("date_time_original", "creation_date", "last_modification"):
            val = metadata.getValues(attr)
            if val:
                raw = val[0]
                if isinstance(raw, datetime):
                    return raw
                dt = _parse_date_str(str(raw))
                if dt:
                    return dt
    except Exception:
        pass
    return None


def file_mtime(path: Path) -> datetime:
    return datetime.fromtimestamp(path.stat().st_mtime)


def get_date(path: Path) -> tuple[datetime, str]:
    dt = ffprobe_date(path)
    if dt:
        return dt, "ffprobe"

    dt = hachoir_date(path)
    if dt:
        return dt, "hachoir"

    return file_mtime(path), "mtime"


# ── Core logic ────────────────────────────────────────────────────────────────

def safe_dest(dest: Path) -> Path:
    if not dest.exists():
        return dest
    stem, suffix = dest.stem, dest.suffix
    counter = 1
    while True:
        candidate = dest.with_name(f"{stem}_{counter}{suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def organize_videos(folder: Path, dry_run: bool, log: logging.Logger) -> dict:
    output_root = folder / OUTPUT_DIR_NAME
    stats = {"moved": 0, "errors": 0, "mtime_fallback": 0}

    for path in sorted(folder.rglob("*")):
        if path.is_dir():
            continue
        if output_root in path.parents:
            continue
        if path.suffix.lower() not in VIDEO_EXTENSIONS:
            continue

        try:
            dt, source = get_date(path)
        except Exception as exc:
            log.warning(f"Cannot read date for {path.name}: {exc}")
            stats["errors"] += 1
            continue

        if source == "mtime":
            stats["mtime_fallback"] += 1

        year = dt.strftime("%Y")
        month = dt.strftime("%m_%B")
        dest_dir = output_root / year / month
        dest = safe_dest(dest_dir / path.name)

        log.info(
            f"[{'DRY' if dry_run else 'MOVE'}] ({source}) "
            f"{path.relative_to(folder)}  →  {dest.relative_to(folder)}"
        )

        if not dry_run:
            dest_dir.mkdir(parents=True, exist_ok=True)
            try:
                shutil.move(str(path), str(dest))
                stats["moved"] += 1
            except Exception as exc:
                log.error(f"Failed to move {path}: {exc}")
                stats["errors"] += 1
        else:
            stats["moved"] += 1

    return stats


def main():
    parser = argparse.ArgumentParser(description="Organize videos into Year/Month folders using metadata date.")
    parser.add_argument("--folder", default=".", help="Root folder to scan (default: current directory)")
    parser.add_argument("--dry-run", action="store_true", help="Preview actions without moving files")
    args = parser.parse_args()

    folder = Path(args.folder).resolve()
    if not folder.is_dir():
        print(f"Error: '{folder}' is not a valid directory.")
        sys.exit(1)

    log = setup_logging(folder)

    # Warn if optional tools are missing
    try:
        subprocess.run(["ffprobe", "-version"], capture_output=True, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        log.warning("ffprobe not found — ffprobe date extraction will be skipped.")
        log.warning("Install ffmpeg from https://ffmpeg.org/download.html and add to PATH.")

    if not HACHOIR_AVAILABLE:
        log.warning("hachoir not installed — hachoir date extraction will be skipped.")
        log.warning("Install with:  pip install hachoir")

    log.info(f"{'='*60}")
    log.info(f"  Video Organization by Date")
    log.info(f"  Folder  : {folder}")
    log.info(f"  Output  : {folder / OUTPUT_DIR_NAME}")
    log.info(f"  Dry run : {args.dry_run}")
    log.info(f"{'='*60}")

    stats = organize_videos(folder, args.dry_run, log)

    log.info(f"\n{'='*60}")
    log.info(f"  Videos {'would be ' if args.dry_run else ''}moved  : {stats['moved']}")
    log.info(f"  Used mtime fallback      : {stats['mtime_fallback']}")
    log.info(f"  Errors                   : {stats['errors']}")
    if args.dry_run:
        log.info("  Re-run without --dry-run to apply changes.")
    log.info(f"{'='*60}")


if __name__ == "__main__":
    main()
