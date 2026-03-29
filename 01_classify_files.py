"""
Script 1: File Type Classification
-----------------------------------
Scans the target folder recursively and moves files into subfolders
based on their MIME type: Images, Videos, Documents, Audio, Archives, Others.

Usage:
    python 01_classify_files.py                    # uses current directory
    python 01_classify_files.py --folder D:/Photos
    python 01_classify_files.py --folder D:/Photos --dry-run

Install:
    pip install python-magic-bin  (Windows)
    pip install python-magic      (Linux/Mac)
"""

import argparse
import logging
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

try:
    import magic
except ImportError:
    print("Missing dependency. Install with:")
    print("  pip install python-magic-bin   (Windows)")
    print("  pip install python-magic       (Linux/Mac)")
    sys.exit(1)


# ── MIME type → output subfolder mapping ─────────────────────────────────────
CATEGORY_MAP = {
    "image":       "01_Images",
    "video":       "02_Videos",
    "audio":       "03_Audio",
    "application/pdf": "04_Documents/PDF",
    "application/msword": "04_Documents/Word",
    "application/vnd.openxmlformats-officedocument.wordprocessingml": "04_Documents/Word",
    "application/vnd.ms-excel": "04_Documents/Excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml": "04_Documents/Excel",
    "application/vnd.ms-powerpoint": "04_Documents/PowerPoint",
    "application/vnd.openxmlformats-officedocument.presentationml": "04_Documents/PowerPoint",
    "text/plain":  "04_Documents/Text",
    "text/csv":    "04_Documents/Text",
    "application/zip":  "05_Archives",
    "application/x-rar": "05_Archives",
    "application/x-7z": "05_Archives",
    "application/gzip": "05_Archives",
    "application/x-tar": "05_Archives",
}

OUTPUT_DIR_NAME = "_CLASSIFIED"


def setup_logging(base_folder: Path) -> logging.Logger:
    log_path = base_folder / f"classify_{datetime.now():%Y%m%d_%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return logging.getLogger("classify")


def get_category(mime: str) -> str:
    """Map a MIME type string to a category folder name."""
    # Exact match first
    if mime in CATEGORY_MAP:
        return CATEGORY_MAP[mime]
    # Prefix match (e.g. "image/jpeg" → "image")
    top = mime.split("/")[0]
    if top in CATEGORY_MAP:
        return CATEGORY_MAP[top]
    # Partial substring match for long MIME strings
    for key, folder in CATEGORY_MAP.items():
        if key in mime:
            return folder
    return "06_Others"


def safe_dest(dest: Path) -> Path:
    """If dest already exists, append a counter to avoid overwriting."""
    if not dest.exists():
        return dest
    stem, suffix = dest.stem, dest.suffix
    counter = 1
    while True:
        candidate = dest.with_name(f"{stem}_{counter}{suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def classify_folder(folder: Path, dry_run: bool, log: logging.Logger) -> dict:
    output_root = folder / OUTPUT_DIR_NAME
    stats = {"moved": 0, "skipped": 0, "errors": 0}
    mime_detector = magic.Magic(mime=True)

    for path in sorted(folder.rglob("*")):
        # Skip directories, the output folder itself, and log files this run created
        if path.is_dir():
            continue
        if output_root in path.parents or path.parent == output_root:
            continue
        # Skip the script files themselves
        if path.suffix == ".py" or path.suffix == ".log":
            continue

        try:
            mime = mime_detector.from_file(str(path))
        except Exception as exc:
            log.warning(f"Cannot detect MIME for {path}: {exc}")
            stats["errors"] += 1
            continue

        category = get_category(mime)
        dest_dir = output_root / category
        dest = safe_dest(dest_dir / path.name)

        log.info(f"[{'DRY' if dry_run else 'MOVE'}] {path.relative_to(folder)}  →  {dest.relative_to(folder)}  ({mime})")

        if not dry_run:
            dest_dir.mkdir(parents=True, exist_ok=True)
            try:
                shutil.move(str(path), str(dest))
                stats["moved"] += 1
            except Exception as exc:
                log.error(f"Failed to move {path}: {exc}")
                stats["errors"] += 1
        else:
            stats["moved"] += 1  # count as "would move" in dry-run

    return stats


def main():
    parser = argparse.ArgumentParser(description="Classify files by MIME type into subfolders.")
    parser.add_argument("--folder", default=".", help="Root folder to scan (default: current directory)")
    parser.add_argument("--dry-run", action="store_true", help="Preview actions without moving files")
    args = parser.parse_args()

    folder = Path(args.folder).resolve()
    if not folder.is_dir():
        print(f"Error: '{folder}' is not a valid directory.")
        sys.exit(1)

    log = setup_logging(folder)
    log.info(f"{'='*60}")
    log.info(f"  File Type Classification")
    log.info(f"  Folder  : {folder}")
    log.info(f"  Output  : {folder / OUTPUT_DIR_NAME}")
    log.info(f"  Dry run : {args.dry_run}")
    log.info(f"{'='*60}")

    stats = classify_folder(folder, args.dry_run, log)

    log.info(f"{'='*60}")
    log.info(f"  Files {'would be ' if args.dry_run else ''}moved : {stats['moved']}")
    log.info(f"  Errors                   : {stats['errors']}")
    if args.dry_run:
        log.info("  Re-run without --dry-run to apply changes.")
    log.info(f"{'='*60}")


if __name__ == "__main__":
    main()
