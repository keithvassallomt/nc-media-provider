# Changelog

All notable changes to NC Media Provider are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

List each change under [Unreleased] as it's made, under one of Added, Changed, Deprecated, Removed, Fixed or Security. `just release` turns that section into the new version (see [docs/releasing.md](docs/releasing.md)).

## [Unreleased]

## [0.1.4] - 2026-12-25

### Fixed

- Photos in folders other people shared with you now show when you've chosen more than one library folder. Nextcloud left them out of any search that named several folders, so they were missing from the picker and the photo keyboard. The app now searches each folder on its own, and lists the whole library again once after the update.

## [0.1.3] - 2026-12-20

### Fixed

- Setup works again on Android 14 to 16 with a server on your local network. Tapping Continue in "Allow local network access" went straight back to the setup screen, because that permission only exists from Android 17. Older versions now skip the step, and Details no longer shows a local network card there.

## [0.1.2] - 2026-12-09

### Changed

- New Memories versions are used as soon as your server has them, without waiting for an app update. If one answers in a form the app can't read, it goes back to Nextcloud's own dates, as before.

### Fixed

- Memories 11 is supported. Until now the app said "Memories 11.1.4 isn't supported yet" and fell back to Nextcloud's own dates, without Memories' live photos or people.

## [0.1.1] - 2026-10-22

### Changed

- Apps with their own photo grid opens a screen of its own instead of a short popup. It shows, step by step, how to add the Quick Settings tile, how to use the app icon's shortcut and how to use the photo keyboard, with buttons to add the tile, pin the shortcut to the home screen and turn on the keyboard.

### Fixed

- Memories 10 is supported. Until now the app said "Memories 10.1.0 isn't supported yet" and fell back to Nextcloud's own dates, without Memories' live photos or people.

## [0.1.0] - 2026-10-04

### Added

- Your Nextcloud photos and videos in Android's photo picker, mixed in with the phone's own, newest first.
- Albums from Nextcloud Photos and Memories, including albums shared with you.
- The people Memories has recognised: a People category in the newer picker, albums of named people in the older one.
- A photo that's already on the phone shows once, and the phone's copy is used.
- Thumbnails download as you scroll, and the full photo or video only when you pick it. An optional pre-cache fetches thumbnails over Wi-Fi.
- Send from Nextcloud, which shares a photo into apps that don't use the picker, and an optional photo keyboard.
- A setup checklist that activates the app with Shizuku on the phone or adb from a computer. No root needed.
- Share for a bug report, which collects diagnostics with the server's address and the user name masked.

[unreleased]: https://github.com/keithvassallomt/nc-media-provider/compare/v0.1.4...HEAD
[0.1.4]: https://github.com/keithvassallomt/nc-media-provider/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/keithvassallomt/nc-media-provider/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/keithvassallomt/nc-media-provider/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/keithvassallomt/nc-media-provider/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/keithvassallomt/nc-media-provider/releases/tag/v0.1.0
