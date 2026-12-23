# MovieBoxPro connection in Nexvibe

## Current behavior

The Media Servers screen exposes a MovieBoxPro entry. It opens the official HTTPS site or the official third-party-app guide in the user's system browser. Login, Google authorization, cookies, account security, and any VIP state remain entirely under MovieBoxPro's control. Nexvibe does not ask for MovieBoxPro credentials, read browser cookies, persist site tokens, or claim an account is connected.

## Why this is not registered as a ServerProvider

Nexvibe's ServerProvider contract requires a verified server protocol for libraries, item details, stream candidates, playback preparation, and optional watch-state synchronization. MovieBoxPro's public help points to its third-party-app article, but the technical contract could not be independently retrieved or verified. A provider that returned fabricated libraries or guessed endpoints would be misleading and unsafe.

## Requirements for a native provider

A native provider can be added when MovieBoxPro supplies or confirms a supported integration contract covering:

- Authorized account or device-code sign-in for third-party clients.
- Session and token storage/renewal requirements.
- Catalog, search, title, season, and episode APIs.
- Playback/source resolution and permitted player requirements.
- Audio/subtitle selection, quality and VIP entitlement semantics.
- Watch progress and favorites APIs, if supported.
- Rate limits, client identification, and supported app/platform requirements.

Once those details are available, implement a real ServerProvider, add contract tests with sanitized fixtures, and verify playback on-device. Do not reverse-engineer private endpoints or extract tokens from the browser session.
