# Server notes

Findings from probing Nextcloud servers with [tools/probe_server.py](../tools/probe_server.py) (Phase 0.2, #3). Raw responses from real servers stay in the git-ignored `local/` folder, because they contain private file names, paths and photo metadata.

## Keith's server (real-world target)

Probed 2026-10-02 with an app password.

| Item | Result |
|---|---|
| Version | Nextcloud 35.0.0 |
| Memcache | APCu (local), Redis (distributed and locking) |
| DAV capabilities | `search_supports_creation_time`, `search_supports_upload_time` and `search_supports_last_activity` all true; chunking and bulk upload 1.0 |
| Login vs user ID | identical for this account (the app must still look up the ID, see 4.1) |
| Memories | 9.0.1, timeline path set. Memories adds no entry to the OCS capabilities, so detect it with `/apps/memories/api/describe`. |
| Photos albums | 1 own album, 0 shared, from `/remote.php/dav/photos/<user>/albums` and `/sharedalbums` |
| Memories albums | The old `/apps/memories/api/albums?t=3` returns 404 in Memories 9. `/apps/memories/api/clusters/albums` returns the same single album as Photos, which fits Memories using Photos' albums (7.2). |
| Previews by fileId | HTTP 200, `image/jpeg`, about 0.1 s each at 256 px for JPEG, HEIC, MP4 and MOV. The HEIC and Movie preview providers are enabled here. |
| SEARCH speed | A 500-item page took 0.13 s and returned 595 KiB |
| Hidden files | `nc:hidden` was false on every sampled item |

### Metadata coverage

The 500 most recently modified files of each type (all 142 MP4s). "Real date" means `nc:metadata-photos-original_date_time` differs from the modification time; "fallback" means it equals it to within 2 seconds.

| Type | Items | Has date taken | Real date | Fallback date | Has size | Has EXIF |
|---|---|---|---|---|---|---|
| JPEG | 500 | 110 | 110 | 0 | 110 | 110 |
| HEIC | 500 | 500 | 0 | 500 | 0 | 0 |
| MP4 | 142 | 129 | 83 | 46 | 0 | 0 |

What this means for the app:

- **Expect partial metadata on real servers.** 390 of the 500 newest JPEGs had no metadata at all, so the server's metadata job is behind or never ran on them. Falling back to the modification time (2.8) is the normal case, not an edge case. An admin can fill the gaps with `occ files:scan --all --generate-metadata`.
- **Core never reads a HEIC's EXIF date.** Its "date taken" comes from a date in the file name if there is one, otherwise the modification time (see the container tests below). iPhone-style names (`IMG_1234.HEIC`) carry no date, which is why every HEIC here matches its modification time. Older HEICs here also have no dimensions. Without Memories (Phase 6), HEIC ordering depends on the uploading client preserving the modification time.
- **Dimensions are often missing.** Width and height come only from `metadata-photos-size`, which was present on 110 of 1,142 sampled items.
- **No live photos.** This library comes from a Pixel, which embeds motion in the JPEG instead of pairing it with a MOV. Live-photo handling (5.5) has to be checked against the test library on the container servers.

### Memories timeline (Phase 6)

Read 2026-10-03 through `/apps/memories/api/days` (the day list, 60 KB) and `/apps/memories/api/days/<id,id,...>` (the files of several days), and compared with the app's library on the phone (18,348 items in `/Photos` and `/Shared`, the same folders as Memories' timeline path).

- **Cost:** the whole timeline, 18,487 files on 1,666 days, took 20 requests of up to 1,000 files: 2.8 s and 4.1 MB.
- **Fields per file:** `fileid`, `etag`, `dayid`, `epoch`, `w`, `h`, `size`, `mimetype`, `basename`; `liveid` on 9,500 (502 of them `self__` motion photos), `isvideo` and `video_duration` (whole seconds) on videos, `shared_by` on files shared with the user.
- **`epoch` is the capture time in UTC with the camera's time zone applied:** a Pixel JPEG named in UTC (`PXL_20260926_193720059`) has an `epoch` of 19:37:20 UTC.
- **Etags** were identical to the WebDAV listing's for all 18,070 files in both.
- **Dimensions** match core's `metadata-photos-size` where core has one (6,885 of 6,886, display orientation), and Memories also has them for the 11,000 HEICs and videos that core lacks.

How core's dates compare with `epoch`, by type:

| Type | Items | Same | Core differs |
|---|---|---|---|
| JPEG | 6,923 | 1,488 | 5,240 one or two hours late: EXIF local time read as UTC, the server's time zone |
| HEIC | 9,867 | 573 | 9,813 dated by modification time (upload); off by hours to years |
| MOV | 1,037 | 120 | all dated by modification time |
| MP4 | 139 | 10 | 92 by under half an hour, 37 by more; core dates Pixel videos by their `PXL_` name, which is UTC, and reads it as server time, here also UTC |

For videos the file's own `mvhd` creation time matched `epoch` in 33 of 35 samples; the other two were iPhone videos edited months later, whose header holds the edit date.

**Live photos core missed.** 277 visible MOVs (0.6 to 3.0 s long) in the library are missing from Memories' timeline. 276 sit next to a photo of the same name that Memories gives a live-photo ID: they are live-photo halves that core's `metadata-files-live-photo` never linked, so the picker showed them as videos.

## Container servers (test matrix)

Built and probed 2026-10-02 with [tools/testserver/](../tools/testserver/). Each server runs rootless in Podman on 127.0.0.1, gets the synthetic library from `tools/testserver/library` uploaded over WebDAV with fixed modification times (as a phone client would), plus a folder shared by a second user, a Photos album and a favourite. Probe output is committed under [testdata/nextcloud/](../testdata/nextcloud/) as fixtures.

| | 33 default | 33 full | 35 default | 35 full |
|---|---|---|---|---|
| Version | 33.0.9 | 33.0.9 | 35.0.1 | 35.0.1 |
| SEARCH by creation, upload and last-activity time | yes | yes | yes | yes |
| Previews: JPEG / HEIC / MP4 / MOV | 200 / 404 / 404 / 404 | all 200 | 200 / 404 / 404 / 404 | all 200 |
| HEIC dimensions (`metadata-photos-size`) | no | no | yes | yes |
| Memories | absent (404) | 8.1.0 | absent (404) | 9.0.1 |
| Memories albums (`/api/clusters/albums`) | n/a | 1, same as Photos | n/a | 1, same as Photos |
| Photos albums | 1 own | 1 own | 1 own | 1 own |

"Full" means the HEIC and Movie preview providers enabled, ffmpeg installed and Memories installed and indexed. "Default" is the stock image.

**Memories 10** (probed 2026-10-22): rebuilding the 35 full server installed Memories 10.1.0, which needs Nextcloud 34 or 35. Its `describe`, `config`, `days` and `days/<ids>` responses are under [testdata/nextcloud/35-full-memories10/](../testdata/nextcloud/35-full-memories10/). The day list and the day files have the same fields and values as 9.0.1, apart from etags (the library was uploaded again); a day file may now also carry `pano`. `config` only gains keys, and `timeline_path` is unchanged. The test servers have no Recognize, so `clusters/recognize` was checked in Memories' source (v9.0.1 to v10.1.0), where it was refactored but returns the same fields, and then on Keith's server, also on 10.1.0: the read-only live tests pass there, people included, and it lists 152 face groups, 133 named. Without the `OCS-APIRequest: true` header that the app sends, `clusters/recognize` answers 412 (Nextcloud's CSRF check), so a bare curl looks like a server without Recognize.

**Memories 11** (probed 2026-12-09): rebuilding the 35 full server installed Memories 11.1.4, which still needs Nextcloud 34 or 35. Its `describe`, `config`, `days` and `days/<ids>` responses are under [testdata/nextcloud/35-full-memories11/](../testdata/nextcloud/35-full-memories11/). The day list and the day files have the same values as 10.1.0, apart from etags (the library was uploaded again); a day file now also carries `indexed_at`. `describe` gains `appsPath` and `config` gains four keys, with `timeline_path` unchanged. In Memories' source (v10.1.0 to v11.1.4), `days` and `days/<ids>` add an `X-Memories-Manifest-Version` header (the app ignores it), the day count drops `DISTINCT` when no filter joins other tables, and a timeline with no valid root folder now answers 404 instead of 500 (both are a failed read to the app). `clusters/recognize` only changed how it calls the cover query, with the same fields out. On Keith's server, also on 11.1.4, the two read-only Memories live tests pass, people included, and it still lists 152 face groups, 133 named.

Findings that hold on every server:

- **Dates.** JPEG EXIF dates are read. HEIC and video dates come from the file name when it contains one, otherwise the modification time. Tested with copies named `PXL_20190102_030405123.mp4`, `VID_20190102_030405.mp4` and `IMG_20190102_030405.heic` uploaded with a 2024 modification time: all three got 2019-01-02 03:04:05, interpreted in the server's timezone. A video's own creation-time metadata is ignored, even with ffmpeg installed.
- **Orientation ([#33](https://github.com/keithvassallomt/nc-media-provider/issues/33)).** For a JPEG stored as 1200×800 with EXIF orientation 6, `metadata-photos-size` reports 800×1200 (display orientation) and `/core/preview` returns a portrait image (683×1024 at 1024 px) with no EXIF. Server previews are already rotated, so the provider should report orientation 0 and use those dimensions. Still to check on a device: the picker's full-size preview path, which gets the original file with its EXIF tag.
- **Search scope.** SEARCH over the user's home includes files in folders shared by other users, files in folders containing `.nomedia`, and files outside the photo folders. The app has to filter by its selected folders and handle `.nomedia` itself (2.2).
- **One folder per SEARCH.** A SEARCH with several `d:scope` elements leaves out everything mounted inside them, such as a folder someone shared: with several scopes, Nextcloud's `FileSearchBackend` matches each one by the numeric ID of its own storage plus a path, and a share lives in another storage. With one scope it searches the folder and its mounts. Found 2026-12-25 on 35.0.4: `/Photos` and `/Shared` in one request returned none of the 490 files in a share inside `/Shared`, and `/Shared` alone returned all of them. The app sends one request per folder (#66).
- **Live photos.** The synthetic HEIC + MOV pair (same base name, `ContentIdentifier` on the MOV only) was not detected: no `metadata-files-live-photo`, and the MOV is not hidden. Apple links the pair through maker notes that can't be synthesised, so checking 5.5 needs a real iPhone live photo with a licence that allows committing it.
- **Default servers can't make HEIC or video previews,** confirming the fallbacks in "Supporting any Nextcloud server".
