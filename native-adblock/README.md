# YoutubeCar native adblock bridge

This is a native bridge scaffold for Brave's `adblock-rust` engine.

## Java/Kotlin API expected by JNI

The exported JNI names currently assume this class:

```kotlin
package com.youtubecar.adblock

object BraveAdblock {
    init {
        System.loadLibrary("youtubecar_adblock")
    }

    external fun nativeInitialize(filterRules: String): Int
    external fun nativeIsBlocked(
        url: String,
        sourceUrl: String,
        requestType: String
    ): Boolean
}
```

Change the JNI symbol names if the real app package differs. The repository does not currently contain Android source, so this package is a placeholder rather than a verified app namespace.

## WebView integration sketch

```kotlin
override fun shouldInterceptRequest(
    view: WebView,
    request: WebResourceRequest
): WebResourceResponse? {
    val type = mapWebViewResourceType(request)
    val blocked = BraveAdblock.nativeIsBlocked(
        request.url.toString(),
        request.requestHeaders["Referer"] ?: view.url.orEmpty(),
        type
    )

    if (blocked) {
        return WebResourceResponse(
            "text/plain",
            "utf-8",
            204,
            "Blocked by YoutubeCar",
            emptyMap(),
            ByteArrayInputStream(ByteArray(0))
        )
    }
    return super.shouldInterceptRequest(view, request)
}
```

This is a wiring example, not a drop-in class: implement `mapWebViewResourceType` using the app's AndroidX/WebView version and compile against the actual project.

## Filter list initialization

Fetch filter lists with HTTPS, enforce size/time limits, validate the response, and pass their contents to `nativeInitialize`. Include a user-visible enabled/disabled setting and a way to recover if a list breaks playback.

Do not fetch a list on every request. Initialize once and refresh on a background worker.
