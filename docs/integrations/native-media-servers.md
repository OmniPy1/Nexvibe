# Native media servers

Nexvibe 4.0.6 includes native media-server providers. No website is embedded and no browser is opened when connecting or playing media.

## Supported providers

- **Jellyfin**: recommended starting point for a self-hosted library.
- **Emby**
- **Plex**
- **Silo**

Provider capabilities vary. Library browsing, native search and details, playback, resume state, watched state, audio tracks, subtitles, and transcoding options are used where the server and media item support them.

## Connect Jellyfin

1. Install and configure Jellyfin Server on a computer, NAS, or other device you control.
2. Create at least one movie or TV library and make sure your Jellyfin user can access it.
3. On the device running Nexvibe, open **Settings → Content & Discovery → Media servers**.
4. Choose **Jellyfin**.
5. Enter the server address, username, and password. On a home network, an address often looks like `http://192.168.1.10:8096`; use the actual address and port shown by your server.
6. Connect, open the server, and select the libraries you want Nexvibe to show.

The same settings area supports Emby and Plex as well. For a remote server, prefer a trusted HTTPS endpoint or a private VPN. Do not expose an unsecured server port directly to the public internet.

## What Nexvibe does and does not provide

Nexvibe is the native client. It does not host or supply a movie catalogue, and connecting a server does not grant access to media that you do not own or have permission to stream. Supported server titles appear in Nexvibe's own interface and supported playback runs through the app's player, rather than a website viewer.

## MovieBoxPro and other hosted streaming catalogues

MovieBoxPro does not have a verified, supported public native API or SDK contract available for this project. The third-party code repositories reviewed for it rely on reverse-engineered/private behavior and are not a dependable basis for a seamless client. Nexvibe therefore does not include their WebView, browser handoff, token extraction, or access-control bypass code.

Free licensed streaming services such as Tubi or Pluto TV are useful standalone Android apps. They are not native Nexvibe providers, so their catalogues and players remain in those apps rather than being imported into Nexvibe.
