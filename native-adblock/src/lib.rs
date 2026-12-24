//! JNI bridge for Brave's adblock-rust engine.
//!
//! The Android app should call nativeInitialize once after loading the filter
//! list and nativeIsBlocked from a WebView request interception callback.
//! WebView response construction stays in Kotlin/Java.

use std::sync::{Mutex, OnceLock};

use adblock::{
    engine::Engine,
    lists::{FilterSet, ParseOptions},
    request::Request,
};
use jni::{
    objects::{JClass, JString},
    sys::{jboolean, jint},
    JNIEnv,
};

static ENGINE: OnceLock<Mutex<Option<Engine>>> = OnceLock::new();

fn engine_slot() -> &'static Mutex<Option<Engine>> {
    ENGINE.get_or_init(|| Mutex::new(None))
}

fn java_string(env: &mut JNIEnv<'_>, value: &JString<'_>) -> Result<String, ()> {
    env.get_string(value)
        .map(|value| value.into())
        .map_err(|_| ())
}

/// Initialize (or replace) the filter engine with ABP/uBlock-compatible rules.
///
/// Pass the text of one or more newline-separated filter lists. Fetch and
/// validate lists in Android code; do not download data from inside JNI.
#[no_mangle]
pub extern "system" fn Java_com_youtubecar_adblock_BraveAdblock_nativeInitialize(
    mut env: JNIEnv,
    _class: JClass,
    rules: JString,
) -> jint {
    let rules = match java_string(&mut env, &rules) {
        Ok(value) if !value.trim().is_empty() => value,
        _ => return -1,
    };

    let mut filter_set = FilterSet::new(false);
    filter_set.add_filter_list(rules, ParseOptions::default());
    let engine = Engine::new_with_filter_set(filter_set);

    match engine_slot().lock() {
        Ok(mut slot) => {
            *slot = Some(engine);
            0
        }
        Err(_) => -2,
    }
}

/// Return JNI_TRUE when Brave's engine says the request should be blocked.
///
/// Resource names are normalized to the request-type strings understood by
/// adblock-rust. Unknown names are passed through as "other".
#[no_mangle]
pub extern "system" fn Java_com_youtubecar_adblock_BraveAdblock_nativeIsBlocked(
    mut env: JNIEnv,
    _class: JClass,
    url: JString,
    source_url: JString,
    request_type: JString,
) -> jboolean {
    let url = match java_string(&mut env, &url) {
        Ok(value) => value,
        Err(_) => return 0,
    };
    let source_url = match java_string(&mut env, &source_url) {
        Ok(value) => value,
        Err(_) => return 0,
    };
    let request_type = match java_string(&mut env, &request_type) {
        Ok(value) => value,
        Err(_) => return 0,
    };

    let normalized_type = match request_type.to_ascii_lowercase().as_str() {
        "document" | "main_frame" => "document",
        "subdocument" | "sub_frame" => "subdocument",
        "stylesheet" => "stylesheet",
        "script" => "script",
        "image" | "imageset" => "image",
        "font" => "font",
        "media" => "media",
        "xmlhttprequest" | "xhr" | "fetch" => "xmlhttprequest",
        "websocket" => "websocket",
        "ping" | "beacon" => "ping",
        "popup" => "popup",
        "object" => "object",
        _ => "other",
    };

    let request = match Request::new(&url, &source_url, normalized_type, "GET") {
        Ok(value) => value,
        Err(_) => return 0,
    };

    let slot = match engine_slot().lock() {
        Ok(value) => value,
        Err(_) => return 0,
    };
    let Some(engine) = slot.as_ref() else {
        return 0;
    };

    if engine.check_network_request(&request).should_block() {
        1
    } else {
        0
    }
}
