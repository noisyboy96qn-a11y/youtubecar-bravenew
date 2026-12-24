# YoutubeCar + Brave adblock-rust

This repository contains the original prebuilt APK rather than an Android Studio source project. The integration is therefore performed by a GitHub Actions pipeline that decodes the APK, patches its verified Smali WebView callback, builds Brave's Rust engine for Android, and repackages/re-signs the APK.

## What the workflow does

Workflow: `.github/workflows/brave-adblock-android.yml`

1. Decode the APK and inspect its manifest, package ID, permissions, WebView classes, and original signature.
2. Download pinned Brave filter sources (Brave main, Brave unbreak, EasyList, EasyPrivacy).
3. Compile `native-adblock` as JNI shared libraries for `arm64-v8a`, `armeabi-v7a`, and `x86_64`.
4. Patch `com.otonoj1301.ytcar.ui.PlayerScreen$BrowserClient.shouldInterceptRequest(WebView, WebResourceRequest)`.
   - The callback runs on a WebView request/background thread. It must not call `WebView.getUrl()` or any other UI-thread-only WebView method; the patch obtains the source document from the request `Referer` header, falling back to an empty string.
5. Preserve YoutubeCar's existing `MediaButtonHelper.shouldInterceptAd` call, then consult Brave's network filtering engine for the request.
6. Rebuild with APKTool 3.x, 16 KB-align native libraries, sign the rebuilt APK, and verify the signature, app ID, and packaged ABIs.
7. Upload the APK and a bundle of the analysis/native outputs as GitHub Actions artifacts.

## Main files

- `native-adblock/Cargo.toml`: Rust JNI crate using Brave's `adblock` crate.
- `native-adblock/src/lib.rs`: JNI methods for engine initialization and request matching.
- `native-adblock/filterlists/default.txt`: build-time destination for pinned, concatenated filter lists (the workflow replaces the placeholder).
- `native-adblock/LICENSE`: upstream MPL-2.0 license.
- `scripts/analyze-apk.sh`: APK static-analysis/report script.
- `scripts/patch-apk.py`: guarded Smali/JNI patcher; refuses to patch if the package, class, or method differs from the inspected APK.
- `.github/workflows/brave-adblock-android.yml`: end-to-end CI build.

## Run it

Open the repository's Actions tab, choose **Brave adblock Android pipeline**, select **Run workflow**, and optionally set `apk_path` to another APK path committed to the repository.

The successful CI run publishes these artifacts:
- `youtubecar-brave-adblock-apk`: `YoutubeCar-BraveAdblock.apk`.
- `youtubecar-brave-adblock-bundle`: APK plus analysis and native libraries.
- `youtubecar-apk-analysis`: decoded project and report.
- `youtubecar-brave-adblock-native`: ABI-specific shared libraries.

## Signing and installation

The current workflow generates a new temporary CI signing key for each run. The resulting APK has a valid v3 signature, but it is not signed with the original publisher key and cannot update an installed copy of the original app. Uninstall the original first; Android may remove its local app data. For repeatable upgrade installs, replace ephemeral signing with a persistent keystore stored in GitHub Actions Secrets.

## Known limitations

- The build and signing are CI-verified, but no physical-device or emulator playback test is part of the workflow.
- This integration performs network request filtering in the WebView callback. It does not add cosmetic DOM filtering or a settings UI.
- Some YouTube ads use first-party/media delivery paths or mechanisms outside `shouldInterceptRequest`; blocking every YouTube ad is not guaranteed. Avoid broad blocking of media hosts because it can break playback.
- The filter lists are pinned to a Brave revision for reproducibility. Update the pinned revision deliberately and test playback after rule-list changes.
- Brave adblock-rust is MPL-2.0. Preserve applicable notices and comply with source-distribution obligations when distributing modifications.
