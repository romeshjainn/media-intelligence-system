"""
Script 2: Strict Duplicate Removal
-------------------------------------
Scans the target folder recursively, computes SHA-256 hashes for every file,
and moves exact duplicates into a '_DUPLICATES' folder (safe — nothing is deleted).
The first encountered copy (largest or earliest-modified, configurable) is kept in place.

Usage:
    python 02_remove_duplicates.py                    # uses current directory
    python 02_remove_duplicates.py --folder D:/Photos
    python 02_remove_duplicates.py --folder D:/Photos --dry-run
    python 02_remove_duplicates.py --folder D:/Photos --keep newest

Install:
    No extra dependencies — uses stdlib only.
"""

import os
import sys
import shutil
import hashlib
import argparse
import logging
from pathlib import Path
from datetime import datetime
from collections import defaultdict


OUTPUT_DIR_NAME = "_DUPLICATES"
CHUNK_SIZE = 1024 * 1024  # 1 MB read chunks for hashing


def setup_logging(base_folder: Path) -> logging.Logger:
    log_path = base_folder / f"duplicates_{datetime.now():%Y%m%d_%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return logging.getLogger("duplicates")


def sha256(path: Path) -> str | None:
    """Return the SHA-256 hex digest of a file, or None on error."""
    h = hashlib.sha256()
    try:
        with open(path, "rb") as fh:
            while chunk := fh.read(CHUNK_SIZE):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def pick_keeper(paths: list[Path], strategy: str) -> Path:
    """
    Given a list of paths that share the same hash, return the one to keep.
    strategy: 'oldest' | 'newest' | 'largest'
    """
    if strategy == "oldest":
        return min(paths, key=lambda p: p.stat().st_mtime)
    elif strategy == "newest":
        return max(paths, key=lambda p: p.stat().st_mtime)
    else:  # largest
        return max(paths, key=lambda p: p.stat().st_size)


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


def find_duplicates(folder: Path, log: logging.Logger) -> dict[str, list[Path]]:
    """Hash every file and group by hash. Returns only groups with 2+ files."""
    output_root = folder / OUTPUT_DIR_NAME
    hash_map: dict[str, list[Path]] = defaultdict(list)
    total = 0

    log.info("Hashing files…")
    for path in sorted(folder.rglob("*")):
        if path.is_dir():
            continue
        if output_root in path.parents or path.parent == output_root:
            continue
        if path.suffix in (".py", ".log"):
            continue

        digest = sha256(path)
        if digest is None:
            log.warning(f"Skipped (unreadable): {path}")
            continue

        hash_map[digest].append(path)
        total += 1
        if total % 200 == 0:
            log.info(f"  Hashed {total} files…")

    log.info(f"Hashing complete — {total} files scanned.")
    return {h: paths for h, paths in hash_map.items() if len(paths) > 1}


def remove_duplicates(folder: Path, dry_run: bool, keep: str, log: logging.Logger) -> dict:
    output_root = folder / OUTPUT_DIR_NAME
    duplicate_groups = find_duplicates(folder, log)
    stats = {"groups": len(duplicate_groups), "duplicates": 0, "errors": 0}

    if not duplicate_groups:
        log.info("No duplicates found.")
        return stats

    log.info(f"Found {stats['groups']} duplicate group(s).")

    for digest, paths in duplicate_groups.items():
        keeper = pick_keeper(paths, keep)
        dupes = [p for p in paths if p != keeper]

        log.info(f"\n  Hash: {digest[:16]}…  ({len(paths)} copies)")
        log.info(f"    KEEP : {keeper.relative_to(folder)}")

        for dupe in dupes:
            rel = dupe.relative_to(folder)
            dest = safe_dest(output_root / rel)
            log.info(f"    {'[DRY] ' if dry_run else ''}MOVE → {dest.relative_to(folder)}")

            if not dry_run:
                dest.parent.mkdir(parents=True, exist_ok=True)
                try:
                    shutil.move(str(dupe), str(dest))
                    stats["duplicates"] += 1
                except Exception as exc:
                    log.error(f"Failed to move {dupe}: {exc}")
                    stats["errors"] += 1
            else:
                stats["duplicates"] += 1

    return stats


def main():
    parser = argparse.ArgumentParser(description="Move exact duplicate files to a '_DUPLICATES' folder.")
    parser.add_argument("--folder", default=".", help="Root folder to scan (default: current directory)")
    parser.add_argument("--dry-run", action="store_true", help="Preview actions without moving files")
    parser.add_argument(
        "--keep",
        choices=["oldest", "newest", "largest"],
        default="oldest",
        help="Which copy to keep when duplicates are found (default: oldest)",
    )
    args = parser.parse_args()

    folder = Path(args.folder).resolve()
    if not folder.is_dir():
        print(f"Error: '{folder}' is not a valid directory.")
        sys.exit(1)

    log = setup_logging(folder)
    log.info(f"{'='*60}")
    log.info(f"  Duplicate Removal")
    log.info(f"  Folder      : {folder}")
    log.info(f"  Duplicates  : {folder / OUTPUT_DIR_NAME}")
    log.info(f"  Keep policy : {args.keep}")
    log.info(f"  Dry run     : {args.dry_run}")
    log.info(f"{'='*60}")

    stats = remove_duplicates(folder, args.dry_run, args.keep, log)

    log.info(f"\n{'='*60}")
    log.info(f"  Duplicate groups  : {stats['groups']}")
    log.info(f"  Files {'would be ' if args.dry_run else ''}moved  : {stats['duplicates']}")
    log.info(f"  Errors            : {stats['errors']}")
    if args.dry_run:
        log.info("  Re-run without --dry-run to apply changes.")
    log.info(f"{'='*60}")


if __name__ == "__main__":
    main()
