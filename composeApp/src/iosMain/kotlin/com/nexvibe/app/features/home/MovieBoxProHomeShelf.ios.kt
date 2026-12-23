package com.nexvibe.app.features.home

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.interop.UIKitView
import kotlinx.cinterop.ExperimentalForeignApi
import platform.CoreGraphics.CGRectZero
import platform.Foundation.NSURL
import platform.Foundation.NSURLRequest
import platform.WebKit.WKWebView
import platform.WebKit.WKWebViewConfiguration

@OptIn(ExperimentalForeignApi::class)
@Composable
internal actual fun MovieBoxProHomeShelf(modifier: Modifier) {
    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Column(
            modifier = Modifier.padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(3.dp),
        ) {
            Text("MovieBoxPro", style = MaterialTheme.typography.titleLarge)
            Text(
                "Browse movies and TV inside Nexvibe",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        UIKitView(
            modifier = Modifier.fillMaxWidth().height(620.dp),
            factory = {
                WKWebView(
                    frame = CGRectZero,
                    configuration = WKWebViewConfiguration(),
                ).apply {
                    NSURL(string = "https://www.movieboxpro.app/")?.let { url ->
                        loadRequest(NSURLRequest(uRL = url))
                    }
                }
            },
        )
    }
}
