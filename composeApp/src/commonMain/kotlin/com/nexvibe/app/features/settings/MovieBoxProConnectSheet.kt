package com.nexvibe.app.features.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.font.FontWeight
import com.nexvibe.app.core.ui.NuvioModalBottomSheet
import com.nexvibe.app.core.ui.NuvioTokens
import com.nexvibe.app.core.ui.nuvio

/**
 * MovieBoxPro has no verified public media-server API contract in this integration.
 * Authentication remains on the official HTTPS site; never collect credentials or scrape sessions.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun MovieBoxProConnectSheet(onDismiss: () -> Unit) {
    val tokens = MaterialTheme.nuvio
    val uriHandler = LocalUriHandler.current
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var launchError by remember { mutableStateOf(false) }

    fun openOfficialPage(url: String) {
        launchError = runCatching { uriHandler.openUri(url) }.isFailure
    }

    NuvioModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .padding(
                    start = tokens.spacing.sheetPadding,
                    end = tokens.spacing.sheetPadding,
                    bottom = tokens.spacing.sheetPadding,
                ),
            verticalArrangement = Arrangement.spacedBy(NuvioTokens.Space.s12),
        ) {
            SheetHeader(
                title = "MovieBoxPro",
                subtitle = "Connect through the official MovieBoxPro website",
            )
            Text(
                text = "Sign in with your existing MovieBoxPro account. Your password, Google sign-in, and account session stay with MovieBoxPro. Nexvibe does not collect or store them.",
                style = MaterialTheme.typography.bodyMedium,
                color = tokens.colors.textSecondary,
            )
            Spacer(modifier = Modifier.height(NuvioTokens.Space.s4))
            Button(
                onClick = { openOfficialPage(SITE_URL) },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(NuvioTokens.Space.s56),
                shape = tokens.shapes.button,
                colors = ButtonDefaults.buttonColors(
                    containerColor = tokens.colors.accent,
                    contentColor = tokens.colors.onAccent,
                ),
            ) {
                Text("Open MovieBoxPro", fontWeight = FontWeight.SemiBold)
            }
            OutlinedButton(
                onClick = { openOfficialPage(THIRD_PARTY_GUIDE_URL) },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(NuvioTokens.Space.s48),
                shape = tokens.shapes.button,
            ) {
                Text("Third-party integration guide")
            }
            if (launchError) {
                Text(
                    text = "Unable to open the page. Check that a browser is installed and try again.",
                    style = MaterialTheme.typography.bodySmall,
                    color = tokens.colors.danger,
                )
            }
            Text(
                text = "This opens MovieBoxPro in your browser. Native catalog sync, VIP verification, and playback inside Nexvibe are not enabled because a supported public API or SDK has not been verified.",
                style = MaterialTheme.typography.bodySmall,
                color = tokens.colors.textMuted,
            )
        }
    }
}

private const val SITE_URL = "https://www.movieboxpro.app/"
private const val THIRD_PARTY_GUIDE_URL = "https://www.movieboxpro.app/index/article?id=31"
