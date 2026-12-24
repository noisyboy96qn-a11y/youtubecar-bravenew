# Brave adblock-rust integration plan for YoutubeCar

## Repository status

The repository currently contains only `YoutubeCar-v17-Personal.apk`; it does not contain Android source, Gradle files, manifest, WebView setup, or application package identifiers. This branch therefore adds an integration scaffold and implementation notes, not a claim that the distributed APK has been modified.

## Recommended architecture

Use Brave's maintained Rust engine as a native library and connect it to the app's Android WebView request pipeline:

1. Build a small Rust `cdylib` for Android ABIs (at minimum `arm64-v8a`; add `armeabi-v7a` only if the app supports 32-bit devices).
2. Depend on the published `adblock` crate from crates.io. Keep the dependency version pinned and update it deliberately.
3. Expose a narrow JNI API: initialize the engine, load filter lists, test a request URL/type/document URL, and return a block decision or redirect resource.
4. In Android, implement WebView `WebViewClient.shouldInterceptRequest` and consult the engine before allowing the network request. Return an empty response for blocked subresources. Preserve normal WebView behavior for allowed requests.
5. Apply cosmetic filtering separately by injecting CSS into pages after navigation. Network request blocking alone does not remove cosmetic ad placeholders.
6. Persist enabled state and filter-list metadata with app preferences; update lists on a controlled schedule and validate downloaded list contents.

## Important YouTube/WebView limitations

- `shouldInterceptRequest` can filter many HTTP(S) subresource requests, but it is not a complete browser network stack. It does not guarantee blocking of every ad path, especially content delivered through first-party APIs, media pipelines, service workers, or requests not surfaced to the callback.
- YouTube can change its delivery mechanisms. Do not claim guaranteed YouTube ad removal based only on URL rules.
- For video playback reliability, avoid blocking broad YouTube, Google, or media hostnames. Start with maintained filter lists and test playback, sign-in, navigation, and recommendations.
- WebView cosmetic filtering needs a separate DOM/CSS integration and may be affected by cross-origin frames and site changes.
- A downloaded APK is not enough to safely insert native code. Rebuild and sign the app from source.

## Native module in this branch

See `native-adblock/Cargo.toml` and `native-adblock/src/lib.rs`. The module wraps Brave's engine in a small JNI-facing interface. The Android layer must pass request metadata from `shouldInterceptRequest` and convert a blocked result into a WebView response.

## Android source required to finish integration

Please add the original Android project (including Gradle wrapper, app module, manifest, Kotlin/Java source, and WebView setup). Once available, wire the JNI library into the actual application module, add ABI packaging, initialize the engine at app startup, connect request interception, and run Android builds/device tests.

## Build prerequisites

- Rust toolchain compatible with the pinned Brave adblock crate.
- Android NDK and Rust targets for each packaged ABI.
- `cargo-ndk` (or equivalent NDK linker configuration).
- Android Gradle Plugin configuration to package `jniLibs/<abi>/libyoutubecar_adblock.so`.

Example native build (from `native-adblock/`):

```sh
cargo install cargo-ndk
rustup target add aarch64-linux-android
cargo ndk -t arm64-v8a -o ../app/src/main/jniLibs build --release
```

Adjust the output path to the real Android application module.

## Licensing

Brave `adblock-rust` is MPL-2.0. Review the license and applicable source-distribution/notice obligations before distributing a combined application. The native wrapper in this repository is also provided under MPL-2.0 unless the project owner chooses another compatible license.
