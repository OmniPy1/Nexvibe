#!/usr/bin/env python3
"""Apply the MovieBoxPro official-site handoff to the unpacked Nexvibe source."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: movieboxpro_overlay.py PROJECT_ROOT")

root = Path(sys.argv[1]).resolve()
page = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/MediaServersSettingsPage.kt"
if not page.is_file():
    raise SystemExit("MovieBoxPro overlay: MediaServersSettingsPage.kt was not found")

source = page.read_text()
if "showMovieBoxPro" in source and "MovieBoxProConnectSheet" in source:
    print("MovieBoxPro settings entry already present.")
    raise SystemExit(0)

source = source.replace(
    "import androidx.compose.material.icons.rounded.Dns\n",
    "import androidx.compose.material.icons.rounded.Dns\nimport androidx.compose.material.icons.rounded.PlayArrow\n",
    1,
)
state_anchor = "        var signIn by remember { mutableStateOf<ServerSignInRequest?>(null) }\n"
if state_anchor not in source:
    raise SystemExit("MovieBoxPro overlay: sign-in state anchor changed; refusing unsafe patch.")
source = source.replace(state_anchor, state_anchor + "        var showMovieBoxPro by remember { mutableStateOf(false) }\n", 1)

list_anchor = """                ServerProviders.registered.forEachIndexed { index, provider ->
                    if (index > 0) SettingsGroupDivider(isTablet = isTablet)
                    SettingsNavigationRow(
                        title = provider.displayName,
                        description = provider.addDescription(),
                        icon = Icons.Rounded.Add,
                        iconPainter = provider.logo(),
                        isTablet = isTablet,
                        onClick = { signIn = ServerSignInRequest(provider) },
                    )
                }
"""
if list_anchor not in source:
    raise SystemExit("MovieBoxPro overlay: provider list anchor changed; refusing unsafe patch.")
source = source.replace(
    list_anchor,
    list_anchor + """                if (ServerProviders.registered.isNotEmpty()) SettingsGroupDivider(isTablet = isTablet)
                SettingsNavigationRow(
                    title = "MovieBoxPro",
                    description = "Open the official service and sign in with your account.",
                    icon = Icons.Rounded.PlayArrow,
                    isTablet = isTablet,
                    onClick = { showMovieBoxPro = true },
                )
""",
    1,
)

sheet_anchor = """        signIn?.let { request ->
            ServerSignInSheet(
                request = request,
                onConnected = { connection ->
                    signIn = null
                    open(connection)
                },
                onDismiss = { signIn = null },
            )
        }
"""
if sheet_anchor not in source:
    raise SystemExit("MovieBoxPro overlay: sign-in sheet anchor changed; refusing unsafe patch.")
source = source.replace(
    sheet_anchor,
    sheet_anchor + """        if (showMovieBoxPro) {
            MovieBoxProConnectSheet(onDismiss = { showMovieBoxPro = false })
        }
""",
    1,
)
page.write_text(source)
print("MovieBoxPro Media Servers entry applied.")
