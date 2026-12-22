#!/usr/bin/env python3
"""One-time migration: unpack the root Nexvibe source ZIP into tracked files.

Downloads the recovery archive from the pinned backup branch, verifies it,
strips its single top-level directory and extracts everything (including
binary assets) into the repository root, then removes the root ZIPs.
Idempotent: refuses to run once a tracked project exists.
"""
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
import tempfile
import urllib.request
import zipfile

OWNER_REPO = "OmniPy1/Nexvibe"
BACKUP_REF = "backup/main-623e775"
ARCHIVE = "Nexvibe-Android.zip"
ROOT_URL = f"https://raw.githubusercontent.com/{OWNER_REPO}/{BACKUP_REF}/{ARCHIVE}"

root = Path.cwd()

def fail(text):
    raise SystemExit("::error::" + text)

def main():
    if (root / "settings.gradle.kts").is_file():
        print("Tracked source already present; nothing to migrate.")
        return
    archives = [p for p in root.glob("*.zip")]
    for archive in archives:
        if archive.is_symlink() or not zipfile.is_zipfile(archive):
            fail(f"Invalid ZIP or LFS pointer: {archive.name}")
    if not archives:
        print(f"No root ZIP found; downloading recovery archive from {BACKUP_ref}.")
        target = root / ARCHIVE
        with urllib.request.urlopen(ROOT_URL, timeout=300) as r, open(target, "wb") as f:
            shutil.copyfileobj(r, f)
        archives = [target]
    archive = max(archives, key=lambda p: p.stat().st_mtime)
    print("Selected source ZIP:", archive.name)
    tmp = Path(tempfile.mkdtemp(prefix="nexvibe-migrate-", dir=str(root)))
    try:
        with zipfile.ZipFile(archive) as z:
            items = z.infolist()
            if len(items) > 60000 or sum(i.file_size for i in items) > 2 * 1024**3:
                fail("Unexpected archive size.")
            seen = set()
            for i in items:
                p = PurePosixPath(i.filename)
                if (p.is_absolute() or ".." in p.parts or "\\" in i.filename or ".git" in p.parts
                        or any(ord(c) < 32 for c in i.filename)
                        or stat.S_ISLNK(i.external_attr >> 16)
                        or i.flag_bits & 1 or str(p) in seen):
                    fail(f"Unsafe, encrypted or duplicate ZIP entry: {i.filename}")
                seen.add(str(p))
            roots = {str(PurePosixPath(i.filename).parts[0]) for i in items if i.filename.strip("/")}
            top = roots.pop() if len(roots) == 1 else None
            if top is None:
                fail("Expected a single top-level project directory in the ZIP.")
            z.extractall(tmp)
        src = tmp / top
        if not (src / "settings.gradle.kts").is_file():
            fail("Archive does not contain an Android project root.")
        for item in src.iterdir():
            dest = root / item.name
            if dest.exists():
                if dest.is_dir() and item.is_dir():
                    shutil.rmtree(dest)
                else:
                    dest.unlink()
            shutil.move(str(item), str(dest))
        for leftover in archives:
            leftover.unlink()
        print(f"Extracted project '{top}' and removed root ZIP(s).")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
