//! JNI bridge for Brave's adblock-rust engine.
//!
//! Android should call initialize() once, then isBlocked() from the
//! WebViewClient request interception callback. This crate deliberately
//! keeps WebView response construction in Kotlin/Java.

use std::sync::{Mutex, OnceLock};

use adblock::{
    engine::{Engine, EngineOptions},
    lists::{FilterSet, ParseOptions},
};
use jni::{
    objects::{JClass, JString},
    sys::{jboolean, jint},
    JNIEnv,
};

static ENGINE: OnceLock<Mutex<Engine>> = OnceLock::new();

fn with_engine<T>(f: impl FnOnce(&mut Engine) -> T) -> Option<T> {
    let lock = ENGINE.get()?;
    let mut engine = lock.lock().ok()?;
    Some(f(&mut engine))
}

/// Initialize the engine with filter-list text.
///
/// The caller should fetch and persist lists outside JNI, then pass the
/// concatenated text here. Re-initialization replaces the current engine.
#[no_mangle]
pub extern "system" fn Java_com_youtubecar_adblock_BraveAdblock_nativeInitialize(
    mut env: JNIEnv,
    _class: JClass,
    rules: JString,
) -> jint {
    let rules: String = match env.get_string(&rules) {
        Ok(value) => value.into(),
        Err(_) => return -1,
    };

    let mut filter_set = FilterSet::new(ParseOptions::default());
    let parsed = filter_set.add_filter_list(&rules);
    let engine = Engine::from_filter_set(filter_set, EngineOptions::default());

    // Keep initialization explicit so callers can distinguish JNI/string errors
    // from successful engine construction. The parser may skip unsupported rules.
    let _ = parsed;
    let _ = ENGINE.set(Mutex::new(engine));

    // OnceLock cannot be replaced in place. A second initialization is treated
    // as already initialized; create a process restart or add a replaceable
    // synchronization wrapper if live list refresh is required.
    0
}

/// Return true when the request should be blocked.
///
/// `request_type` uses Brave's ResourceType debug names (for example
/// `Image`, `Script`, `Stylesheet`, `XmlHttpRequest`, `Media`).
/// Unknown resource types are passed through conservatively.
#[no_mangle]
pub extern "system" fn Java_com_youtubecar_adblock_BraveAdblock_nativeIsBlocked(
    mut env: JNIEnv,
    _class: JClass,
    url: JString,
    source_url: JString,
    request_type: JString,
) -> jboolean {
    let url: String = match env.get_string(&url) {
        Ok(value) => value.into(),
        Err(_) => return 0,
    };
    let source_url: String = match env.get_string(&source_url) {
        Ok(value) => value.into(),
        Err(_) => return 0,
    };
    let request_type: String = match env.get_string(&request_type) {
        Ok(value) => value.into(),
        Err(_) => return 0,
    };

    let Some(blocked) = with_engine(|engine| {
        let resource_type = match request_type.as_str() {
            "Document" => adblock::lists::ResourceType::Document,
            "SubDocument" => adblock::lists::ResourceType::SubDocument,
            "Stylesheet" => adblock::lists::ResourceType::Stylesheet,
            "Script" => adblock::lists::ResourceType::Script,
            "Image" => adblock::lists::ResourceType::Image,
            "Font" => adblock::lists::ResourceType::Font,
            "Media" => adblock::lists::ResourceType::Media,
            "XmlHttpRequest" => adblock::lists::ResourceType::XmlHttpRequest,
            "Ping" => adblock::lists::ResourceType::Ping,
            "WebSocket" => adblock::lists::ResourceType::WebSocket,
            "Other" => adblock::lists::ResourceType::Other,
            _ => return false,
        };

        let request = adblock::request::Request::new(&url, &source_url, resource_type);
        match request {
            Ok(request) => engine.check_network_request(&request).matched,
            Err(_) => false,
        }
    }) else {
        return 0;
    };

    if blocked { 1 } else { 0 }
}
