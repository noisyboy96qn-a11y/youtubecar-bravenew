# YoutubeCar native adblock bridge

This is a native JNI bridge scaffold for Brave's `adblock-rust` engine.

## Java API expected by JNI

The exported JNI names assume this Java class with static native methods:

```java
package com.youtubecar.adblock;

public final class BraveAdblock {
    static {
        System.loadLibrary("youtubecar_adblock");
    }

    private BraveAdblock() {}

    public static native int nativeInitialize(String filterRules);
    public static native boolean nativeIsBlocked(
        String url,
        String sourceUrl,
        String requestType
    );
}
```

The package is a placeholder because this repository contains an APK only and its actual application package/source has not yet been inspected. Change the JNI symbol names and bridge package if needed.

## WebView integration sketch

```kotlin
override fun shouldInterceptRequest(
    view: WebView,
    request: WebResourceRequest
): WebResourceResponse? {
    val resourceType = mapWebViewResourceType(request)
    val blocked = BraveAdblock.nativeIsBlocked(
        request.url.toString(),
        request.requestHeaders["Referer"] ?: view.url.orEmpty(),
        resourceType
    )

    if (blocked) {
        return WebResourceResponse(
            "text/plain",
            "utf-8",
            ByteArrayInputStream(ByteArray(0))
        )
    }
    return super.shouldInterceptRequest(view, request)
}
```

This is illustrative wiring, not a drop-in patch. The app's actual callback, API level, package, and request-type mapping must be discovered from the APK before patching.

## Filter list initialization

Fetch filter lists over HTTPS with size/time limits, validate their content, and pass the concatenated rules to `nativeInitialize`. Initialize once at startup or before loading YouTube; refresh lists off the UI thread and replace the engine by calling `nativeInitialize` again.

Do not fetch a list for every network request.

## Build

The GitHub Actions workflow builds the native library for Android ABIs and attaches it as a workflow artifact. The artifact is not itself an installable APK: APK integration still needs a verified WebView callback hook and APK repackaging/signing.
