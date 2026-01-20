#!/usr/bin/env python3
"""
Weekend folder watcher & cleaner

Behavior:
- Checks a watched folder; if total size > threshold (default 500 MB) it:
  - Finds the newest 2 files (by modification time) among top-level files
  - Creates a folder named for the day (e.g., "Saturday") inside the watched folder
  - Moves the newest 2 files into that day folder
  - Deletes all other files and folders in the watched folder except the new day folder

Usage:
  python3 Watch/watch_clean.py /path/to/watch [--threshold-mb 500] [--include-subdirs] [--dry-run]

Examples:
  Dry run (shows actions):
    python3 Watch/watch_clean.py /var/data --dry-run

  Real run with default threshold:
    python3 Watch/watch_clean.py /var/data

Schedule with cron (run at 03:00 every Saturday):
  0 3 * * 6 /usr/bin/python3 /path/to/repo/Watch/watch_clean.py /path/to/watch >> /var/log/watch_clean.log 2>&1

"""
from __future__ import annotations
import shutil
import os
from pathlib import Path
from datetime import datetime
import argparse
import sys

DEFAULT_THRESHOLD_BYTES = 500 * 1024 * 1024  # 500 MB
DEFAULT_KEEP_COUNT = 2

def get_folder_size(path: Path, include_subdirs: bool = False) -> int:
    """Return total size in bytes of files in `path`.

    By default only top-level files are summed. Set include_subdirs=True to include all files recursively.
    """
    total = 0
    if include_subdirs:
        for p in path.rglob('*'):
            if p.is_file():
                try:
                    total += p.stat().st_size
                except OSError:
                    pass
    else:
        for p in path.iterdir():
            if p.is_file():
                try:
                    total += p.stat().st_size
                except OSError:
                    pass
    return total

def newest_files(path: Path, count: int = DEFAULT_KEEP_COUNT, include_subdirs: bool = False):
    """Return list of `count` newest files (Path objects) in `path`.

    By default only top-level files are considered.
    """
    if include_subdirs:
        candidates = [p for p in path.rglob('*') if p.is_file()]
    else:
        candidates = [p for p in path.iterdir() if p.is_file()]
    files = sorted(candidates, key=lambda p: p.stat().st_mtime, reverse=True)
    return files[:count]

def safe_remove(path: Path, dry_run: bool = False):
    """Remove a file or directory. If dry_run is True only print the action."""
    if dry_run:
        print(f"[DRY RUN] Would remove: {path}")
        return
    if path.is_file():
        try:
            path.unlink()
            print(f"Removed file: {path}")
        except Exception as e:
            print(f"Error removing file {path}: {e}")
    elif path.is_dir():
        try:
            shutil.rmtree(path)
            print(f"Removed directory and contents: {path}")
        except Exception as e:
            print(f"Error removing directory {path}: {e}")

def move_file(src: Path, dst_folder: Path, dry_run: bool = False):
    dst_folder.mkdir(parents=True, exist_ok=True)
    dst = dst_folder / src.name
    if dry_run:
        print(f"[DRY RUN] Would move: {src} -> {dst}")
        return
    try:
        shutil.move(str(src), str(dst))
        print(f"Moved: {src} -> {dst}")
    except Exception as e:
        print(f"ERROR moving {src} -> {dst}: {e}")

def process_folder(watch_folder: Path,
                   threshold_bytes: int = DEFAULT_THRESHOLD_BYTES,
                   keep_count: int = DEFAULT_KEEP_COUNT,
                   include_subdirs: bool = False,
                   dry_run: bool = False):
    if not watch_folder.exists() or not watch_folder.is_dir():
        raise ValueError(f"Watch folder does not exist or is not a directory: {watch_folder}")

    size = get_folder_size(watch_folder, include_subdirs=include_subdirs)
    print(f"Folder size: {size} bytes (threshold {threshold_bytes} bytes)")

    if size <= threshold_bytes:
        print("Folder size below threshold: nothing to do.")
        return

    # Determine day folder name (e.g., Saturday)
    day_name = datetime.now().strftime('%A')
    dest_folder = watch_folder / day_name

    # Find newest N files
    newest = newest_files(watch_folder, count=keep_count, include_subdirs=include_subdirs)
    if not newest:
        print("No files found to move.")
    else:
        print("Newest files to keep:")
        for f in newest:
            print(" ", f)
        # Move newest files into day folder
        for f in newest:
            move_file(f, dest_folder, dry_run=dry_run)

    # Delete everything else in the watch folder except dest_folder
    for entry in list(watch_folder.iterdir()):
        try:
            # Skip the destination folder itself
            if entry.resolve() == dest_folder.resolve():
                continue
            # If the entry is one of the moved files (shouldn't be), skip
            if entry.is_file() and entry in newest:
                continue
            # Remove files and directories (be careful!)
            safe_remove(entry, dry_run=dry_run)
        except Exception as e:
            print(f"Skipping {entry}: {e}")

    print("Done.")

def parse_args():
    p = argparse.ArgumentParser(description="Weekend folder watcher & cleaner")
    p.add_argument("watch_folder", help="Folder to watch", type=Path)
    p.add_argument("--threshold-mb", help="Size threshold in MB (default 500)", type=float, default=500.0)
    p.add_argument("--keep-count", help="Number of newest files to keep (default 2)", type=int, default=DEFAULT_KEEP_COUNT)
    p.add_argument("--include-subdirs", help="Include files in subdirectories when computing size and newest files", action="store_true")
    p.add_argument("--dry-run", help="Show actions without performing them", action="store_true")
    return p.parse_args()

if __name__ == "__main__":
    args = parse_args()
    try:
        process_folder(
            watch_folder=args.watch_folder,
            threshold_bytes=int(args.threshold_mb * 1024 * 1024),
            keep_count=args.keep_count,
            include_subdirs=args.include_subdirs,
            dry_run=args.dry_run
        )
    except Exception as exc:
        print("Error:", exc)
        sys.exit(1)
