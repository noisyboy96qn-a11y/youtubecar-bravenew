#!/usr/bin/env python3
"""Patch the verified YoutubeCar WebViewClient with the Brave JNI bridge."""

from __future__ import annotations

import argparse
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

EXPECTED_PACKAGE = "com.ltdat.ytcar"
TARGET_SMALI = Path("smali/com/otonoj1301/ytcar/ui/PlayerScreen$BrowserClient.smali")
BRIDGE_SMALI = Path("smali/com/otonoj1301/ytcar/mod/BraveAdblock.smali")
WEBVIEW_SMALI = Path("smali/com/otonoj1301/ytcar/ui/PlaybackWebView.smali")


def bridge_source() -> str:
    return """.class public final Lcom/otonoj1301/ytcar/mod/BraveAdblock;
.super Ljava/lang/Object;

.field private static initialized:Z

.method static constructor <clinit>()V
    .locals 1

    const-string v0, "youtubecar_adblock"
    invoke-static {v0}, Ljava/lang/System;->loadLibrary(Ljava/lang/String;)V
    return-void
.end method

.method public static declared-synchronized ensureInitialized()V
    .locals 1

    sget-boolean v0, Lcom/otonoj1301/ytcar/mod/BraveAdblock;->initialized:Z
    if-nez v0, :init_done

    invoke-static {}, Lcom/otonoj1301/ytcar/mod/BraveAdblock;->nativeInitialize()I
    move-result v0
    if-nez v0, :init_done

    const/4 v0, 0x1
    sput-boolean v0, Lcom/otonoj1301/ytcar/mod/BraveAdblock;->initialized:Z

    :init_done
    return-void
.end method

.method public static native nativeInitialize()I
.end method

.method public static native nativeIsBlocked(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Z
.end method

.method public static requestType(Landroid/webkit/WebResourceRequest;)Ljava/lang/String;
    .locals 3

    invoke-interface {p0}, Landroid/webkit/WebResourceRequest;->isForMainFrame()Z
    move-result v0
    if-eqz v0, :type_headers

    const-string v0, "document"
    return-object v0

    :type_headers
    invoke-interface {p0}, Landroid/webkit/WebResourceRequest;->getRequestHeaders()Ljava/util/Map;
    move-result-object v0

    const-string v1, "Accept"
    invoke-interface {v0, v1}, Ljava/util/Map;->get(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Ljava/lang/String;

    if-eqz v0, :type_xhr
    invoke-virtual {v0}, Ljava/lang/String;->toLowerCase()Ljava/lang/String;
    move-result-object v0

    const-string v1, "image/"
    invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
    move-result v2
    if-nez v2, :type_image

    const-string v1, "text/css"
    invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
    move-result v2
    if-nez v2, :type_stylesheet

    const-string v1, "javascript"
    invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
    move-result v2
    if-nez v2, :type_script

    const-string v1, "font/"
    invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
    move-result v2
    if-nez v2, :type_font

    const-string v1, "application/font"
    invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
    move-result v2
    if-nez v2, :type_font

    const-string v1, "video/"
    invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
    move-result v2
    if-nez v2, :type_media

    const-string v1, "audio/"
    invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
    move-result v2
    if-nez v2, :type_media

    const-string v1, "mpegurl"
    invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
    move-result v2
    if-nez v2, :type_media

    const-string v1, "text/html"
    invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
    move-result v2
    if-nez v2, :type_subdocument

    :type_xhr
    const-string v0, "xmlhttprequest"
    return-object v0

    :type_image
    const-string v0, "image"
    return-object v0

    :type_stylesheet
    const-string v0, "stylesheet"
    return-object v0

    :type_script
    const-string v0, "script"
    return-object v0

    :type_font
    const-string v0, "font"
    return-object v0

    :type_media
    const-string v0, "media"
    return-object v0

    :type_subdocument
    const-string v0, "subdocument"
    return-object v0
.end method
"""


def intercepted_method() -> str:
    return """.method public shouldInterceptRequest(Landroid/webkit/WebView;Landroid/webkit/WebResourceRequest;)Landroid/webkit/WebResourceResponse;
    .locals 8

    # Keep YoutubeCar's existing ad interception first.
    invoke-static {p2}, Lcom/otonoj1301/ytcar/mod/MediaButtonHelper;->shouldInterceptAd(Landroid/webkit/WebResourceRequest;)Landroid/webkit/WebResourceResponse;
    move-result-object v0
    if-eqz v0, :brave_check
    return-object v0

    :brave_check
    invoke-static {}, Lcom/otonoj1301/ytcar/mod/BraveAdblock;->ensureInitialized()V

    invoke-interface {p2}, Landroid/webkit/WebResourceRequest;->getUrl()Landroid/net/Uri;
    move-result-object v0
    invoke-virtual {v0}, Landroid/net/Uri;->toString()Ljava/lang/String;
    move-result-object v0

    # shouldInterceptRequest runs on WebView's background request thread.
    # Never call WebView methods here; obtain the document URL from request
    # metadata instead. The Referer header may be absent, in which case use "".
    invoke-interface {p2}, Landroid/webkit/WebResourceRequest;->getRequestHeaders()Ljava/util/Map;
    move-result-object v1
    const-string v2, "Referer"
    invoke-interface {v1, v2}, Ljava/util/Map;->get(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v1
    check-cast v1, Ljava/lang/String;
    if-nez v1, :brave_source_ready
    const-string v1, ""

    :brave_source_ready
    invoke-static {p2}, Lcom/otonoj1301/ytcar/mod/BraveAdblock;->requestType(Landroid/webkit/WebResourceRequest;)Ljava/lang/String;
    move-result-object v2

    invoke-interface {p2}, Landroid/webkit/WebResourceRequest;->getMethod()Ljava/lang/String;
    move-result-object v3

    invoke-static {v0, v1, v2, v3}, Lcom/otonoj1301/ytcar/mod/BraveAdblock;->nativeIsBlocked(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Z
    move-result v4

    if-eqz v4, :brave_allow

    const/4 v5, 0x0
    new-array v5, v5, [B
    new-instance v6, Ljava/io/ByteArrayInputStream;
    invoke-direct {v6, v5}, Ljava/io/ByteArrayInputStream;-><init>([B)V

    new-instance v7, Landroid/webkit/WebResourceResponse;
    const-string v0, "text/plain"
    const-string v1, "UTF-8"
    invoke-direct {v7, v0, v1, v6}, Landroid/webkit/WebResourceResponse;-><init>(Ljava/lang/String;Ljava/lang/String;Ljava/io/InputStream;)V
    return-object v7

    :brave_allow
    invoke-super {p0, p1, p2}, Landroid/webkit/WebViewClient;->shouldInterceptRequest(Landroid/webkit/WebView;Landroid/webkit/WebResourceRequest;)Landroid/webkit/WebResourceResponse;
    move-result-object v0
    return-object v0
.end method
"""


def patch_no_fullscreen_ime(decoded: Path) -> None:
    """Keep WebView text fields on the normal keyboard UI, without Android's
    landscape fullscreen IME mode.
    """
    target = decoded / WEBVIEW_SMALI
    if not target.exists():
        raise RuntimeError(f"expected PlaybackWebView class not found: {target}")

    source = target.read_text(encoding="utf-8")
    signature = (
        ".method public onCreateInputConnection("
        "Landroid/view/inputmethod/EditorInfo;)"
        "Landroid/view/inputmethod/InputConnection;"
    )
    if signature in source:
        start = source.find(signature)
        end_marker = source.find(".end method", start)
        method = source[start:end_marker]
        if "0x12000000" in method:
            return
        raise RuntimeError(
            "PlaybackWebView already overrides onCreateInputConnection; "
            "refusing to replace an unknown implementation"
        )

    if ".super Landroid/webkit/WebView;" not in source:
        raise RuntimeError("PlaybackWebView no longer directly extends android.webkit.WebView")

    method = """\
.method public onCreateInputConnection(Landroid/view/inputmethod/EditorInfo;)Landroid/view/inputmethod/InputConnection;
    .locals 3

    # Let WebView create its normal input connection first.
    invoke-super {p0, p1}, Landroid/webkit/WebView;->onCreateInputConnection(Landroid/view/inputmethod/EditorInfo;)Landroid/view/inputmethod/InputConnection;
    move-result-object v0

    # Keep the IME non-fullscreen and explicitly disable its extracted-text
    # editor. Together these flags target the extra "Nhập nội dung cho trang web"
    # bar seen above the keyboard in landscape.
    # IME_FLAG_NO_FULLSCREEN = 0x02000000
    # IME_FLAG_NO_EXTRACT_UI = 0x10000000
    if-eqz v0, :ime_done
    iget v1, p1, Landroid/view/inputmethod/EditorInfo;->imeOptions:I
    const v2, 0x12000000
    or-int/2addr v1, v2
    iput v1, p1, Landroid/view/inputmethod/EditorInfo;->imeOptions:I

    :ime_done
    return-object v0
.end method
"""
    target.write_text(source.rstrip() + "\n\n" + method, encoding="utf-8")


def patch_car_input_proxy(decoded: Path) -> None:
    """Keep Android Auto's required CarTextInput attached/focusable, but hide
    its duplicate top-row UI; page input is mirrored into the WebView via JS.
    Defer the car input controller until the row has completed layout.
    """
    layout = decoded / "res/layout/player.xml"
    if not layout.exists():
        raise RuntimeError(f"player layout not found: {layout}")
    xml = layout.read_text(encoding="utf-8")
    marker = 'android:id="@id/web_input_row"'
    marker_at = xml.find(marker)
    if marker_at < 0:
        raise RuntimeError("web_input_row not found in player layout")
    tag_start = xml.rfind("<LinearLayout", 0, marker_at)
    tag_end = xml.find(">", marker_at)
    if tag_start < 0 or tag_end < 0:
        raise RuntimeError("could not isolate web_input_row layout tag")
    tag_end += 1
    tag = xml[tag_start:tag_end]
    if 'android:alpha="0.0"' not in tag:
        if 'android:layout_height="52.0dp"' not in tag:
            raise RuntimeError("web_input_row height differs from inspected APK")
        tag = tag.replace('android:layout_height="52.0dp"', 'android:layout_height="1.0dp"')
        tag = tag.replace(marker, marker + ' android:alpha="0.0"')
        xml = xml[:tag_start] + tag + xml[tag_end:]
        layout.write_text(xml, encoding="utf-8")
    elif 'android:layout_height="1.0dp"' not in tag:
        raise RuntimeError("web_input_row has a partial/unknown proxy layout patch")

    screen = decoded / "smali/com/otonoj1301/ytcar/ui/PlayerScreen.smali"
    if not screen.exists():
        raise RuntimeError(f"PlayerScreen class not found: {screen}")
    source = screen.read_text(encoding="utf-8")
    field = ".field private pageInputPending:Z"
    method_name = ".method public startPendingCarInput()V"
    old_start = """    iget-object v1, v0, Lcom/otonoj1301/ytcar/ui/PlayerScreen;->host:Lcom/otonoj1301/ytcar/ui/UiHost;

    iget-object v0, v0, Lcom/otonoj1301/ytcar/ui/PlayerScreen;->webInput:Landroid/widget/EditText;

    invoke-interface {v1, v0}, Lcom/otonoj1301/ytcar/ui/UiHost;->startInput(Landroid/widget/EditText;)V"""
    new_start = """    const/4 v1, 0x1
    iput-boolean v1, v0, Lcom/otonoj1301/ytcar/ui/PlayerScreen;->pageInputPending:Z

    # Wait until the just-shown 1dp CarTextInput proxy has completed layout.
    iget-object v16, v0, Lcom/otonoj1301/ytcar/ui/PlayerScreen;->main:Landroid/os/Handler;
    new-instance v17, Lcom/otonoj1301/ytcar/ui/PlayerScreen$CarInputStart;
    invoke-direct {v17, v0}, Lcom/otonoj1301/ytcar/ui/PlayerScreen$CarInputStart;-><init>(Lcom/otonoj1301/ytcar/ui/PlayerScreen;)V
    const-wide/16 v18, 0x50
    invoke-virtual {v16, v17, v18, v19}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z"""
    if method_name not in source:
        if source.count(old_start) != 1:
            raise RuntimeError("could not uniquely locate Android Auto input start call")
        if field not in source:
            anchor = ".field private changingInput:Z"
            if anchor not in source:
                raise RuntimeError("PlayerScreen changingInput field not found")
            source = source.replace(anchor, anchor + "\n" + field, 1)
        source = source.replace(old_start, new_start, 1)

        close_sig = ".method private closePageInput()V\n    .locals 2"
        if source.count(close_sig) != 1:
            raise RuntimeError("could not uniquely locate closePageInput()")
        source = source.replace(
            close_sig,
            close_sig + "\n\n    const/4 v0, 0x0\n    iput-boolean v0, p0, Lcom/otonoj1301/ytcar/ui/PlayerScreen;->pageInputPending:Z",
            1
        )

        helper_method = """
.method public startPendingCarInput()V
    .locals 2

    iget-boolean v0, p0, Lcom/otonoj1301/ytcar/ui/PlayerScreen;->pageInputPending:Z
    if-eqz v0, :input_done

    const/4 v0, 0x0
    iput-boolean v0, p0, Lcom/otonoj1301/ytcar/ui/PlayerScreen;->pageInputPending:Z

    iget-boolean v0, p0, Lcom/otonoj1301/ytcar/ui/PlayerScreen;->destroyed:Z
    if-nez v0, :input_done

    iget-object v0, p0, Lcom/otonoj1301/ytcar/ui/PlayerScreen;->host:Lcom/otonoj1301/ytcar/ui/UiHost;
    iget-object v1, p0, Lcom/otonoj1301/ytcar/ui/PlayerScreen;->webInput:Landroid/widget/EditText;
    invoke-interface {v0, v1}, Lcom/otonoj1301/ytcar/ui/UiHost;->startInput(Landroid/widget/EditText;)V

    :input_done
    return-void
.end method
"""
        source = source.rstrip() + "\n\n" + helper_method
        screen.write_text(source, encoding="utf-8")
    elif field not in source:
        raise RuntimeError("PlayerScreen input-start method exists without pending flag field")

    runnable = decoded / "smali/com/otonoj1301/ytcar/ui/PlayerScreen$CarInputStart.smali"
    runnable_source = """.class public final Lcom/otonoj1301/ytcar/ui/PlayerScreen$CarInputStart;
.super Ljava/lang/Object;
.implements Ljava/lang/Runnable;

.field private final screen:Lcom/otonoj1301/ytcar/ui/PlayerScreen;

.method public constructor <init>(Lcom/otonoj1301/ytcar/ui/PlayerScreen;)V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/otonoj1301/ytcar/ui/PlayerScreen$CarInputStart;->screen:Lcom/otonoj1301/ytcar/ui/PlayerScreen;
    return-void
.end method

.method public run()V
    .locals 1

    iget-object v0, p0, Lcom/otonoj1301/ytcar/ui/PlayerScreen$CarInputStart;->screen:Lcom/otonoj1301/ytcar/ui/PlayerScreen;
    invoke-virtual {v0}, Lcom/otonoj1301/ytcar/ui/PlayerScreen;->startPendingCarInput()V
    return-void
.end method
"""
    if runnable.exists():
        if runnable.read_text(encoding="utf-8") != runnable_source:
            raise RuntimeError(f"refusing to overwrite unexpected input runnable: {runnable}")
    else:
        runnable.parent.mkdir(parents=True, exist_ok=True)
        runnable.write_text(runnable_source, encoding="utf-8")


def patch(decoded: Path, native_libs: Path) -> list[str]:
    manifest = decoded / "AndroidManifest.xml"
    if not manifest.exists():
        raise RuntimeError(f"decoded APK manifest not found: {manifest}")

    package = ET.parse(manifest).getroot().attrib.get("package")
    if package != EXPECTED_PACKAGE:
        raise RuntimeError(
            f"unexpected package {package!r}; expected {EXPECTED_PACKAGE!r}; refusing to patch"
        )

    target = decoded / TARGET_SMALI
    if not target.exists():
        raise RuntimeError(f"expected WebViewClient class not found: {target}")

    source = target.read_text(encoding="utf-8")
    signature = (
        ".method public shouldInterceptRequest("
        "Landroid/webkit/WebView;Landroid/webkit/WebResourceRequest;)"
        "Landroid/webkit/WebResourceResponse;"
    )
    start = source.find(signature)
    if start < 0:
        raise RuntimeError("expected shouldInterceptRequest(WebView, WebResourceRequest) method not found")

    end_marker = source.find(".end method", start)
    if end_marker < 0:
        raise RuntimeError("could not find end of shouldInterceptRequest method")
    if "BraveAdblock->nativeIsBlocked" in source[start:end_marker]:
        raise RuntimeError("Brave adblock hook already appears to be installed")

    # Guard against reintroducing UI-thread-only WebView calls into this
    # background callback. Source URL must come from request metadata.
    patched_method = intercepted_method()
    if "Landroid/webkit/WebView;->getUrl()" in patched_method:
        raise RuntimeError("unsafe WebView.getUrl() call in shouldInterceptRequest patch")

    end = end_marker + len(".end method")
    source = source[:start] + patched_method.rstrip() + source[end:]
    target.write_text(source, encoding="utf-8")

    # Android Auto uses CarTextInput for web page text fields. Keep its input
    # proxy active but visually collapsed, and defer startInput until layout.
    patch_car_input_proxy(decoded)

    bridge = decoded / BRIDGE_SMALI
    bridge.parent.mkdir(parents=True, exist_ok=True)
    if bridge.exists():
        raise RuntimeError(f"refusing to overwrite existing bridge class: {bridge}")
    bridge.write_text(bridge_source(), encoding="utf-8")

    copied = []
    required_abis = {"arm64-v8a", "armeabi-v7a", "x86_64"}
    for abi in sorted(required_abis):
        library = native_libs / abi / "libyoutubecar_adblock.so"
        if not library.exists():
            raise RuntimeError(f"required native library missing: {library}")
        destination = decoded / "lib" / abi / library.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(library, destination)
        copied.append(f"{abi}/{library.name}")

    apktool_yml = decoded / "apktool.yml"
    if apktool_yml.exists():
        yml = apktool_yml.read_text(encoding="utf-8")
        if "doNotCompress:" in yml and not any(
            line.strip() in {"- so", "- .so"} for line in yml.splitlines()
        ):
            yml = yml.replace("doNotCompress:\n", "doNotCompress:\n- so\n", 1)
            apktool_yml.write_text(yml, encoding="utf-8")

    return copied


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--decoded", type=Path, required=True)
    parser.add_argument("--native-libs", type=Path, required=True)
    args = parser.parse_args()

    copied = patch(args.decoded, args.native_libs)
    print(f"Patched package: {EXPECTED_PACKAGE}")
    print(f"WebView hook: {TARGET_SMALI}")
    print(f"Bridge class: {BRIDGE_SMALI}")
    print("Android Auto input fix: hidden CarTextInput proxy + deferred focus")
    print("Native libraries:")
    for item in copied:
        print(f"  - {item}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"patch-apk: ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
