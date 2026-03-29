"""
Script 3: Image Organization by Date
---------------------------------------
Scans the target folder recursively for image files.
Reads the capture date from EXIF metadata; falls back to the file's
last-modified timestamp when EXIF is absent.
Moves images into:  _ORGANIZED_IMAGES / YYYY / MM_MonthName / filename

Usage:
    python 03_organize_images.py                    # uses current directory
    python 03_organize_images.py --folder D:/Photos
    python 03_organize_images.py --folder D:/Photos --dry-run

Install:
    pip install Pillow exifread
"""

import os
import sys
import shutil
import argparse
import logging
from pathlib import Path
from datetime import datetime

try:
    from PIL import Image
    import exifread
except ImportError as exc:
    print(f"Missing dependency: {exc}")
    print("Install with:  pip install Pillow exifread")
    sys.exit(1)


IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".bmp",
    ".webp", ".tiff", ".tif", ".heic", ".heif",
    ".raw", ".cr2", ".nef", ".arw", ".dng",
}
OUTPUT_DIR_NAME = "_ORGANIZED_IMAGES"


def setup_logging(base_folder: Path) -> logging.Logger:
    log_path = base_folder / f"organize_images_{datetime.now():%Y%m%d_%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return logging.getLogger("images")


def exif_date(path: Path) -> datetime | None:
    """Try to read DateTimeOriginal (or DateTimeDigitized) from EXIF."""
    exif_tags = (
        "EXIF DateTimeOriginal",
        "EXIF DateTimeDigitized",
        "Image DateTime",
    )
    try:
        with open(path, "rb") as fh:
            tags = exifread.process_file(fh, details=False, stop_tag="DateTimeOriginal")
        for tag in exif_tags:
            if tag in tags:
                raw = str(tags[tag])
                # EXIF format: "YYYY:MM:DD HH:MM:SS"
                return datetime.strptime(raw[:19], "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass

    # Pillow fallback (handles more formats like PNG tEXt chunks)
    try:
        with Image.open(path) as img:
            exif_data = img._getexif() if hasattr(img, "_getexif") else None
            if exif_data:
                # Tag 36867 = DateTimeOriginal, 36868 = DateTimeDigitized
                for tag_id in (36867, 36868, 306):
                    val = exif_data.get(tag_id)
                    if val:
                        return datetime.strptime(val[:19], "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass

    return None


def file_mtime(path: Path) -> datetime:
    """Return file last-modified time as datetime."""
    return datetime.fromtimestamp(path.stat().st_mtime)


def get_date(path: Path) -> tuple[datetime, str]:
    """
    Return (date, source) where source is 'exif' or 'mtime'.
    Never returns None — mtime is always available.
    """
    dt = exif_date(path)
    if dt:
        return dt, "exif"
    return file_mtime(path), "mtime"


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


def organize_images(folder: Path, dry_run: bool, log: logging.Logger) -> dict:
    output_root = folder / OUTPUT_DIR_NAME
    stats = {"moved": 0, "skipped": 0, "errors": 0, "no_date_fallback": 0}

    for path in sorted(folder.rglob("*")):
        if path.is_dir():
            continue
        if output_root in path.parents:
            continue
        if path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue

        try:
            dt, source = get_date(path)
        except Exception as exc:
            log.warning(f"Cannot read date for {path.name}: {exc}")
            stats["errors"] += 1
            continue

        if source == "mtime":
            stats["no_date_fallback"] += 1

        year = dt.strftime("%Y")
        month = dt.strftime("%m_%B")          # e.g. "03_March"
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
    parser = argparse.ArgumentParser(description="Organize images into Year/Month folders using EXIF date.")
    parser.add_argument("--folder", default=".", help="Root folder to scan (default: current directory)")
    parser.add_argument("--dry-run", action="store_true", help="Preview actions without moving files")
    args = parser.parse_args()

    folder = Path(args.folder).resolve()
    if not folder.is_dir():
        print(f"Error: '{folder}' is not a valid directory.")
        sys.exit(1)

    log = setup_logging(folder)
    log.info(f"{'='*60}")
    log.info(f"  Image Organization by Date")
    log.info(f"  Folder  : {folder}")
    log.info(f"  Output  : {folder / OUTPUT_DIR_NAME}")
    log.info(f"  Dry run : {args.dry_run}")
    log.info(f"{'='*60}")

    stats = organize_images(folder, args.dry_run, log)

    log.info(f"\n{'='*60}")
    log.info(f"  Images {'would be ' if args.dry_run else ''}moved  : {stats['moved']}")
    log.info(f"  Used mtime fallback      : {stats['no_date_fallback']}")
    log.info(f"  Errors                   : {stats['errors']}")
    if args.dry_run:
        log.info("  Re-run without --dry-run to apply changes.")
    log.info(f"{'='*60}")


if __name__ == "__main__":
    main()
