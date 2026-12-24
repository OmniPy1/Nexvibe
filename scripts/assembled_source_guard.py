#!/usr/bin/env python3
"""Fail fast, before Gradle, when the assembled Nexvibe tree cannot compile.

Usage:
    assembled_source_guard.py PROJECT_ROOT [STABILITY_OVERLAY]
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path


def fail(message: str) -> None:
    raise SystemExit("::error::Assembled source guard: " + message)


def balance(source: str, name: str) -> None:
    line = 1
    stack: list[tuple[str, int]] = []
    in_string: str | None = None
    escape = False
    in_line_comment = False
    in_block_comment = False
    pairs = {")": "(", "]": "[", "}": "{"}
    index = 0
    while index < len(source):
        char = source[index]
        nxt = source[index + 1] if index + 1 < len(source) else ""
        if char == "\n":
            line += 1
            in_line_comment = False
            escape = False
            index += 1
            continue
        if in_line_comment:
            index += 1
            continue
        if in_block_comment:
            if char == "*" and nxt == "/":
                in_block_comment = False
                index += 2
                continue
            index += 1
            continue
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == in_string:
                in_string = None
            index += 1
            continue
        if char == "/" and nxt == "/":
            in_line_comment = True
            index += 2
            continue
        if char == "/" and nxt == "*":
            in_block_comment = True
            index += 2
            continue
        if char == '"' and source.startswith('"""', index):
            end = source.find('"""', index + 3)
            if end < 0:
                fail(name + " has an unclosed triple-quoted string near line " + str(line))
            line += source[index:end].count("\n")
            index = end + 3
            continue
        if char in ('"', "'"):
            in_string = char
            index += 1
            continue
        if char in "([{":
            stack.append((char, line))
        elif char in ")]}":
            if not stack or stack[-1][0] != pairs[char]:
                fail(name + " has a mismatched " + char + " near line " + str(line))
            stack.pop()
        index += 1
    if in_string or in_block_comment or stack:
        fail(name + " has unclosed syntax near line " + str(stack[-1][1] if stack else line))
    print("balanced", name)


def kotlin_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*.kt")):
        relative = path.relative_to(root).as_posix()
        if "/build/" in relative or relative.startswith("build/"):
            continue
        digest.update(relative.encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
    return digest.hexdigest()


def main() -> None:
    if len(sys.argv) not in (2, 3):
        raise SystemExit("usage: assembled_source_guard.py PROJECT_ROOT [STABILITY_OVERLAY]")
    root = Path(sys.argv[1]).resolve()
    required = [
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt",
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationTransition.kt",
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationMotion.kt",
    ]
    texts: dict[str, str] = {}
    for relative in required:
        path = root / relative
        if not path.is_file():
            fail("missing " + relative)
        texts[relative] = path.read_text(encoding="utf-8")
        balance(texts[relative], relative)

    meta = texts[required[0]]
    for banned in (
        "trailerLoading",
        "trailerErrorMessage",
        "trailerRequestToken",
        "TrailerPlayerPopup(",
        "getString(Res.string.trailer_no_playable_stream)",
    ):
        if banned in meta:
            fail("MetaDetailsScreen still contains obsolete trailer marker " + banned)
    if "val onSelectedTrailerHeroError: () -> Unit" not in meta:
        fail("selected-trailer errors are not routed through the in-hero callback")
    if "val trailerNoPlayableStreamMessage = stringResource(Res.string.trailer_no_playable_stream)" not in meta:
        fail("the trailer failure string is not resolved during composition")
    motion = texts[required[3]]
    if "state.complete(request)" in motion:
        fail("poster motion still completes playback from the animation clock")
    transition = texts[required[2]]
    if "KeepUntilTransitionsFinished" in transition:
        fail("poster navigation still keeps the source entry alive indefinitely")
    if "state.active?.to -> entry.metadata + NavDisplay.transitionSpec" not in transition:
        fail("poster navigation is missing the finite incoming fade")
    if "import androidx.compose.animation.fadeOut\n" not in transition or "import androidx.compose.animation.core.tween\n" not in transition or "import androidx.compose.animation.core.LinearEasing\n" not in transition:
        fail("poster navigation uses fadeOut without its animation imports")

    if len(sys.argv) == 3:
        overlay = Path(sys.argv[2]).resolve()
        if not overlay.is_file():
            fail("stability overlay is missing: " + str(overlay))
        before = kotlin_digest(root)
        completed = subprocess.run([sys.executable, str(overlay), str(root)], check=False)
        if completed.returncode != 0:
            fail("stability overlay failed on the already assembled tree (exit " + str(completed.returncode) + ")")
        after = kotlin_digest(root)
        if before != after:
            fail("stability overlay changed source on a second run")
        print("stability overlay is idempotent")

    print("Assembled source guard passed.")


if __name__ == "__main__":
    main()
