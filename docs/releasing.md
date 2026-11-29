# Releasing

GitHub Actions builds and publishes releases ([#56](https://github.com/keithvassallomt/nc-media-provider/issues/56)), and sends them to the stores ([#63](https://github.com/keithvassallomt/nc-media-provider/issues/63)). The workflows are in `.github/workflows/`:

- `ci.yml` runs on every push and pull request to `main`: unit tests, lint and a debug APK. When a step fails, the test and lint reports are attached to the run as the `reports` artifact.
- `release.yml` runs when a tag starting with `v` is pushed. It runs the unit tests, builds the signed APK and AAB, checks them, and publishes a GitHub release with both files and a `SHA256SUMS` file. Then it uploads the AAB to Google Play and runs the F-Droid check, side by side.
- `fdroid-check.yml` builds a release the way F-Droid does and checks it matches the signed APK (see [F-Droid](#f-droid)). The Release workflow runs it, and it can be run by hand on any tag.
- `play-check.yml` checks the Google Play key works, without changing anything (see [Google Play](#google-play)). It only runs by hand.

## Repository secrets

The release workflow signs with the release key (alias `release`). It needs four repository secrets, under Settings, Secrets and variables, Actions:

| Secret | Value |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | The keystore file, base64 encoded on one line |
| `ANDROID_KEYSTORE_PASSWORD` | The keystore's password |
| `ANDROID_KEY_ALIAS` | `release` |
| `ANDROID_KEY_PASSWORD` | The key's password |

Make the base64 value with `base64 -w0 release.jks` and paste the output as the secret. With the GitHub CLI the value never reaches the clipboard:

```sh
base64 -w0 release.jks | gh secret set ANDROID_KEYSTORE_BASE64
gh secret set ANDROID_KEYSTORE_PASSWORD    # prompts for the value
gh secret set ANDROID_KEY_ALIAS --body release
gh secret set ANDROID_KEY_PASSWORD
```

If a secret is missing, the workflow stops before building and names it. The keystore is decoded into the runner's temporary folder and deleted at the end of the job, pass or fail.

The Google Play upload needs a fifth secret, `PLAY_SERVICE_ACCOUNT_JSON`: see [Google Play](#google-play).

## The changelog

[CHANGELOG.md](../CHANGELOG.md) follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/): MAJOR.MINOR.PATCH. List each change under `## [Unreleased]` as it's made, under `### Added`, `Changed`, `Deprecated`, `Removed`, `Fixed` or `Security`. Each release's section becomes its GitHub release notes.

The stores' "what's new" is separate: `fastlane/metadata/android/en-US/changelogs/<versionCode>.txt`, at most 500 characters. F-Droid shows it with the version, and the Release workflow sends it to Google Play as the release notes. `just release` makes it from the version's changes, one bullet each, with the headings and Markdown taken out. To write it yourself, save the file under the new `versionCode` before releasing, and `just release` keeps it. If the made text is over 500 characters, the release stops and asks you to write a shorter one.

## Cutting a release

Run `just release` on `main` (needs [just](https://just.systems)), or `just release 0.2.0` to skip the question. It:

1. Checks that the working tree is clean and `main` isn't behind `origin/main`.
2. Asks which version to release, showing the current one. The version must be newer than the current one, or the current one if it hasn't been tagged yet, as for the first release.
3. Checks CHANGELOG.md has at least one change for it: in its own `## [0.2.0]` section, or under `## [Unreleased]`, which becomes the version's section. The section is dated today.
4. Sets `versionName` to the version and adds one to `versionCode` in `app/build.gradle.kts`.
5. Writes the stores' "what's new" for the new `versionCode`, unless you already have (see [The changelog](#the-changelog)).
6. Shows the changes and asks before going on. Saying no undoes them, and removes the "what's new" if step 5 wrote it.
7. Commits them as "Release 0.2.0", pushes `main`, then tags the commit `v0.2.0` and pushes the tag.

`tools/release.py` does steps 2 to 5 and changes nothing until every check passes. The tag starts the Release workflow, which publishes `nc-media-provider-v0.2.0.apk`, `nc-media-provider-v0.2.0.aab` and `SHA256SUMS` under the tag, with the version's changelog section as the notes. Obtainium picks up the APK from there. The workflow then sends the AAB to Google Play and runs the F-Droid check.

The workflow stops without publishing if CHANGELOG.md has no section for the tag, if the stores' "what's new" for the `versionCode` is missing or too long, if the tag doesn't match `versionName` (tag `v0.2.0` needs `versionName = "0.2.0"`), or if the APK isn't signed with the release key. To try again after a fix, delete the tag on GitHub and locally, then run `just release` again with the same version:

```sh
git push --delete origin v0.2.0
git tag -d v0.2.0
```

## Google Play

The Release workflow's `play` job uploads the release's AAB to the production track with [fastlane supply](https://docs.fastlane.tools/actions/supply/), using the stores' "what's new" as the release notes. The notes go up in English (United Kingdom), `en-GB`, the Play listing's default language, although the file lives in fastlane's `en-US` folder (F-Droid's default). If the listing's default language ever changes, change `PLAY_LANGUAGE` in `release.yml` to match. The job sends nothing else: the listing's text and images are edited in Play Console. Google still reviews each release before it reaches anyone. fastlane and every gem it uses are pinned in `tools/play/Gemfile.lock`.

The upload signs in with a Google Cloud service account that may release this app and nothing else. Setting one up:

1. In [Google Cloud](https://console.cloud.google.com), with the Google account that owns the Play developer account, pick or create a project. Under **APIs & Services > Library**, enable the **Google Play Android Developer API**.
2. Under **IAM & Admin > Service Accounts**, create a service account. It needs no Cloud roles. On its **Keys** tab, add a key of type JSON, which downloads a `.json` file.
3. In [Play Console](https://play.google.com/console), under **Users and permissions**, invite the service account's email address. Give it no account permissions. Under **App permissions**, add NC Media Provider with **View app information (read only)** and **Release to production, exclude devices and use Play app signing**. **View app quality information (read-only)** comes with the first.
4. Save the key as the repository secret, then delete the `.json` file from the computer, after keeping a copy with the keystore backup:

   ```sh
   gh secret set PLAY_SERVICE_ACCOUNT_JSON < play-key.json
   ```

5. Run **Play key check** from the Actions tab. It signs in with the key and prints the version codes on the production track. Google can take up to a day to honour a new service account, and until then answers that the caller doesn't have permission.

If **Managed publishing** is on in Play Console, an approved release waits for you to publish it.

If the `play` job fails after the GitHub release is out (an expired key, or Google refusing the upload), fix the cause and re-run the failed job from the workflow run. Don't tag again: the release is already published, and Play only takes each `versionCode` once.

## F-Droid

F-Droid needs no upload. Its bot finds each new `v*` tag (the recipe says `AutoUpdateMode: Version` and `UpdateCheckMode: Tags`), builds the app from source, and publishes our signed APK if its own build matches it apart from the signature. The recipe is [metadata/com.keithvassallo.ncmediaprovider.yml](https://gitlab.com/fdroid/fdroiddata/-/blob/master/metadata/com.keithvassallo.ncmediaprovider.yml) in fdroiddata. A version whose build doesn't match is skipped, without telling us.

The Release workflow's `fdroid` job (`fdroid-check.yml`) finds that out on the day. It follows the build job of fdroiddata's own merge request pipeline: in F-Droid's buildserver image, it runs F-Droid's update check on the recipe, which has to find the new version, then builds it with `fdroid build` and compares the result with the APK on the GitHub release. When it fails, the run's `fdroid-logs` artifact has the build log. Typical causes are something in the build that changes between builds (a timestamp, a file path), or a new file that F-Droid's scanner rejects.

To check a release again, run **F-Droid check** from the Actions tab with its tag. F-Droid's own build log for each version is at `https://monitor.f-droid.org/builds/log/com.keithvassallo.ncmediaprovider/<versionCode>`.

## One key for every channel

The same key signs the GitHub releases and the Play builds. When setting up Play App Signing, choose "Provide a copy of your app signing key" and upload this key (see [play-notes.md](play-notes.md)). The AAB on each GitHub release is signed with it too, ready to upload to Play. GitHub and Play installs then carry the same signature, so people can move between them without uninstalling.

`RELEASE_CERT_SHA256` in `release.yml` holds the key's certificate fingerprint, the one in [play-notes.md](play-notes.md). The workflow refuses an APK signed with any other key, so a wrong keystore secret can't publish a release that existing installs would reject.

Keep the keystore and its passwords backed up outside the repository: without them, GitHub and Obtainium installs can never be updated again. `*.jks`, `*.keystore` and `local.properties` are git-ignored.

## Building a release locally

Set `ANDROID_KEYSTORE_PATH` to the keystore file, and the other three variables as above, then run `./gradlew :app:assembleRelease`. The build stops if only some of the four are set. With none set, it builds an unsigned release.
