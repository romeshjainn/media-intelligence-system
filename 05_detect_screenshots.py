"""
Script 5: Screenshot Detection
---------------------------------
Scans the target folder recursively for image files and classifies them
as screenshots using multiple signals:

  1. Filename patterns  (contains "screenshot", "screen", "capture", etc.)
  2. Common screen resolutions  (exact or near-match)
  3. Low colour variety  (screenshots tend to have fewer unique colours)
  4. High edge density  (UI elements produce many straight edges — OpenCV)
  5. Text presence score  (pytesseract — optional, disabled if not installed)

Moves detected screenshots into:  _SCREENSHOTS / filename

Usage:
    python 05_detect_screenshots.py                    # uses current directory
    python 05_detect_screenshots.py --folder D:/Photos
    python 05_detect_screenshots.py --folder D:/Photos --dry-run
    python 05_detect_screenshots.py --folder D:/Photos --threshold 3

Install:
    pip install Pillow opencv-python pytesseract   (pytesseract is optional)
    # For pytesseract to work, Tesseract OCR must also be installed:
    # https://github.com/UB-Mannheim/tesseract/wiki  (Windows installer)
"""

import os
import re
import sys
import shutil
import argparse
import logging
from pathlib import Path
from datetime import datetime

try:
    from PIL import Image
except ImportError:
    print("Missing dependency: Pillow")
    print("Install with:  pip install Pillow")
    sys.exit(1)

try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False


IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".bmp",
    ".webp", ".tiff", ".tif", ".gif",
}
OUTPUT_DIR_NAME = "_SCREENSHOTS"

# Common screen widths (pixels) — used for resolution matching
COMMON_SCREEN_WIDTHS = {
    1280, 1366, 1440, 1600, 1920, 2048, 2560, 2880, 3440, 3840,
    720, 750, 828, 1080, 1125, 1170, 1242, 1284, 1290,  # mobile
}

# Filename keywords that strongly suggest a screenshot
FILENAME_KEYWORDS = re.compile(
    r"(screenshot|screen.?shot|screen.?cap|capture|snip|snap|grab|"
    r"bildschirm|ekran|captura|capture.?d.?ecran)",
    re.IGNORECASE,
)


def setup_logging(base_folder: Path) -> logging.Logger:
    log_path = base_folder / f"screenshots_{datetime.now():%Y%m%d_%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return logging.getLogger("screenshots")


# ── Signal functions (each returns True/False) ────────────────────────────────

def signal_filename(path: Path) -> bool:
    """Filename contains a screenshot keyword."""
    return bool(FILENAME_KEYWORDS.search(path.stem))


def signal_resolution(img: Image.Image) -> bool:
    """Image width matches a known screen width."""
    return img.width in COMMON_SCREEN_WIDTHS


def signal_aspect_ratio(img: Image.Image) -> bool:
    """
    Aspect ratio typical for a desktop/mobile screen
    (wider-than-tall, or tall-and-narrow for mobile).
    """
    w, h = img.width, img.height
    if h == 0:
        return False
    ratio = w / h
    # Desktop: 16:9 ≈ 1.77, 16:10 ≈ 1.6, 4:3 ≈ 1.33
    # Mobile portrait: ~0.46–0.56
    return (1.25 <= ratio <= 2.1) or (0.40 <= ratio <= 0.60)


def signal_low_colour_variety(img: Image.Image) -> bool:
    """
    Screenshots tend to have many pixels at the same few colours
    (solid backgrounds, UI chrome).  A low unique-colour ratio suggests this.
    """
    try:
        small = img.convert("RGB").resize((100, 100), Image.LANCZOS)
        colours = small.getcolors(maxcolors=10000)
        if colours is None:
            return False  # too many unique colours → not a screenshot
        # Fewer than 600 unique colours in a 100×100 sample → likely screenshot
        return len(colours) < 600
    except Exception:
        return False


def signal_high_edge_density(path: Path, img: Image.Image) -> bool:
    """
    UI elements produce lots of straight edges (borders, buttons, text).
    Uses OpenCV Canny edge detection; high edge pixel ratio → screenshot.
    """
    if not CV2_AVAILABLE:
        return False
    try:
        arr = np.array(img.convert("L"))
        edges = cv2.Canny(arr, threshold1=50, threshold2=150)
        edge_ratio = edges.sum() / (255 * arr.size)
        return edge_ratio > 0.03   # >3 % of pixels are edges
    except Exception:
        return False


def signal_contains_text(img: Image.Image) -> bool:
    """
    Use pytesseract to check whether the image contains substantial text.
    Returns True if more than 20 words are detected.
    """
    if not TESSERACT_AVAILABLE:
        return False
    try:
        text = pytesseract.image_to_string(img.resize((800, 600), Image.LANCZOS))
        words = text.split()
        return len(words) > 20
    except Exception:
        return False


# ── Scoring ───────────────────────────────────────────────────────────────────

def score_image(path: Path, log: logging.Logger) -> tuple[int, list[str]]:
    """
    Return (score, triggered_signals).
    Each signal that fires adds 1 to the score.
    """
    signals_hit: list[str] = []

    # Filename check — no image load needed
    if signal_filename(path):
        signals_hit.append("filename")

    # Load image for the rest
    try:
        img = Image.open(path)
        img.load()
    except Exception as exc:
        log.debug(f"Cannot open image {path.name}: {exc}")
        return len(signals_hit), signals_hit

    if signal_resolution(img):
        signals_hit.append("resolution")
    if signal_aspect_ratio(img):
        signals_hit.append("aspect_ratio")
    if signal_low_colour_variety(img):
        signals_hit.append("low_colour_variety")
    if signal_high_edge_density(path, img):
        signals_hit.append("high_edge_density")
    if signal_contains_text(img):
        signals_hit.append("text_ocr")

    img.close()
    return len(signals_hit), signals_hit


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


def detect_screenshots(folder: Path, dry_run: bool, threshold: int, log: logging.Logger) -> dict:
    output_root = folder / OUTPUT_DIR_NAME
    stats = {"detected": 0, "skipped": 0, "errors": 0}

    for path in sorted(folder.rglob("*")):
        if path.is_dir():
            continue
        if output_root in path.parents:
            continue
        if path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue

        try:
            score, signals = score_image(path, log)
        except Exception as exc:
            log.warning(f"Error scoring {path.name}: {exc}")
            stats["errors"] += 1
            continue

        is_screenshot = score >= threshold

        if is_screenshot:
            dest = safe_dest(output_root / path.name)
            log.info(
                f"[{'DRY' if dry_run else 'MOVE'}] SCREENSHOT (score={score}, signals={signals})  "
                f"{path.relative_to(folder)}  →  {dest.relative_to(folder)}"
            )
            if not dry_run:
                output_root.mkdir(parents=True, exist_ok=True)
                try:
                    shutil.move(str(path), str(dest))
                    stats["detected"] += 1
                except Exception as exc:
                    log.error(f"Failed to move {path}: {exc}")
                    stats["errors"] += 1
            else:
                stats["detected"] += 1
        else:
            log.debug(f"  skip (score={score}, signals={signals})  {path.name}")
            stats["skipped"] += 1

    return stats


def main():
    parser = argparse.ArgumentParser(description="Detect and move screenshots into a '_SCREENSHOTS' folder.")
    parser.add_argument("--folder", default=".", help="Root folder to scan (default: current directory)")
    parser.add_argument("--dry-run", action="store_true", help="Preview actions without moving files")
    parser.add_argument(
        "--threshold",
        type=int,
        default=2,
        help="Minimum number of signals required to classify as screenshot (default: 2)",
    )
    args = parser.parse_args()

    folder = Path(args.folder).resolve()
    if not folder.is_dir():
        print(f"Error: '{folder}' is not a valid directory.")
        sys.exit(1)

    log = setup_logging(folder)

    if not CV2_AVAILABLE:
        log.warning("opencv-python not installed — edge-density signal disabled.")
        log.warning("Install with:  pip install opencv-python")
    if not TESSERACT_AVAILABLE:
        log.warning("pytesseract not installed — OCR text signal disabled.")
        log.warning("Install with:  pip install pytesseract  (+ Tesseract OCR binary)")

    log.info(f"{'='*60}")
    log.info(f"  Screenshot Detection")
    log.info(f"  Folder     : {folder}")
    log.info(f"  Output     : {folder / OUTPUT_DIR_NAME}")
    log.info(f"  Threshold  : {args.threshold} signal(s)")
    log.info(f"  Dry run    : {args.dry_run}")
    log.info(f"  Signals    : filename, resolution, aspect_ratio, low_colour_variety"
             f"{', high_edge_density' if CV2_AVAILABLE else ''}"
             f"{', text_ocr' if TESSERACT_AVAILABLE else ''}")
    log.info(f"{'='*60}")

    stats = detect_screenshots(folder, args.dry_run, args.threshold, log)

    log.info(f"\n{'='*60}")
    log.info(f"  Screenshots {'would be ' if args.dry_run else ''}moved  : {stats['detected']}")
    log.info(f"  Non-screenshots kept     : {stats['skipped']}")
    log.info(f"  Errors                   : {stats['errors']}")
    if args.dry_run:
        log.info("  Re-run without --dry-run to apply changes.")
    log.info(f"{'='*60}")


if __name__ == "__main__":
    main()
