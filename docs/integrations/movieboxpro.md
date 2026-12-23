# MovieBoxPro integration

## What is implemented

Nexvibe has a MovieBoxPro section in the home feed. On Android it renders `https://www.movieboxpro.app/` in an embedded Android WebView; on iOS it uses WKWebView. The section remains within Nexvibe and the website supplies its own movie and TV catalog, search, account interface, and web player. Users can navigate back, forward, and refresh within the Android section.

The Media Servers settings page also exposes the MovieBoxPro entry and the official third-party-app guide.

The supplied MovieBoxPro article (article 31) demonstrates adding the website URL to a third-party app, then opening the site, signing in with Google if required, finding a title, and playing it. It does not specify a native server API or SDK.

## Important boundaries

This is a website-backed in-app integration, not a native `ServerProvider`. MovieBoxPro titles are shown within the MovieBoxPro home section, not merged into Nexvibe's native TMDB metadata rails, native search index, native detail/episode models, Media3 stream pipeline, or Nexvibe watch-progress system.

The MovieBoxPro website retains responsibility for authentication, VIP/subscription state, catalog access, and playback. Nexvibe does not read browser cookies, extract tokens, collect Google passwords, spoof browser identity, call guessed private endpoints, or bypass subscription or DRM controls.

Google may restrict OAuth sign-in inside embedded WebViews. The site may therefore require a supported browser or official MovieBoxPro sign-in flow on some devices. A native Google Credential Manager button would only authenticate a Google identity; it cannot create a MovieBoxPro session without a MovieBoxPro-authorized OAuth client and account-linking exchange.

## Requirements for a full native provider

A true native provider can be implemented only when MovieBoxPro supplies or confirms a supported contract covering:

- Authorized third-party account/device-code sign-in, including the Google account-linking exchange.
- Session token format, secure storage, renewal, and revocation.
- Catalog, search, details, seasons, episodes, and metadata endpoints.
- Playback/source resolution, allowed player requirements, quality tiers, and VIP entitlement semantics.
- Subtitle/audio track discovery, watch progress, and favorites APIs if supported.
- Client identification, rate limits, device limits, and third-party app requirements.

With that contract, Nexvibe can implement a real `ServerProvider`, map titles into native home catalogs, route authorized streams through Media3, and synchronize supported user state. Do not reverse-engineer private endpoints or copy tokens from a browser session.
