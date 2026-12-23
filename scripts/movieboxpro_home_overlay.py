#!/usr/bin/env python3
"""Insert the website-backed MovieBoxPro shelf into the pinned Nexvibe 4.0.6 home feed."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: movieboxpro_home_overlay.py PROJECT_ROOT")

root = Path(sys.argv[1]).resolve()
home = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/HomeScreen.kt"
if not home.is_file():
    raise SystemExit("MovieBoxPro home overlay: HomeScreen.kt was not found")

source = home.read_text()
if "MovieBoxProHomeShelf(" in source:
    print("MovieBoxPro home shelf already present.")
    raise SystemExit(0)

anchor = "                    keyedEnabledHomeItems.forEach { keyedSettingsItem ->\n"
if anchor not in source:
    raise SystemExit("MovieBoxPro home overlay: HomeScreen catalog insertion point changed; refusing unsafe patch.")

addition = """                    item(key = "home_movieboxpro", contentType = "movieboxpro") {
                        MovieBoxProHomeShelf(
                            modifier = Modifier.padding(bottom = 12.dp),
                        )
                    }

"""
source = source.replace(anchor, addition + anchor, 1)
home.write_text(source)
print("MovieBoxPro website shelf inserted into the native home feed.")
