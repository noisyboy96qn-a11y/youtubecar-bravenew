#!/usr/bin/env bash
set -euo pipefail

APK_PATH="${1:-YoutubeCar-v17-Personal.apk}"
OUT_DIR="${2:-build/apk-analysis}"
APKTOOL="${APKTOOL:-apktool}"
JADX="${JADX:-jadx}"
AAPT="${AAPT:-aapt}"

if [[ ! -f "$APK_PATH" ]]; then
  echo "APK not found: $APK_PATH" >&2
  exit 2
fi

mkdir -p "$OUT_DIR"
APK_ABS="$(realpath "$APK_PATH")"
echo "Analyzing: $APK_ABS"

sha256sum "$APK_ABS" | tee "$OUT_DIR/apk.sha256"
"$APKTOOL" d -f "$APK_ABS" -o "$OUT_DIR/decoded" >/dev/null

if command -v "$JADX" >/dev/null 2>&1; then
  "$JADX" --show-bad-code -d "$OUT_DIR/jadx" "$APK_ABS" >"$OUT_DIR/jadx.log" 2>&1 || true
fi

if command -v "$AAPT" >/dev/null 2>&1; then
  "$AAPT" dump badging "$APK_ABS" >"$OUT_DIR/badging.txt" 2>&1 || true
  "$AAPT" dump permissions "$APK_ABS" >"$OUT_DIR/permissions.txt" 2>&1 || true
fi

python3 - "$OUT_DIR" <<'PY'
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

out = pathlib.Path(sys.argv[1])
root = out / "decoded"
manifest = root / "AndroidManifest.xml"
report = {
    "package": None,
    "version_code": None,
    "version_name": None,
    "min_sdk": None,
    "target_sdk": None,
    "application": None,
    "permissions": [],
    "webview_client_smali": [],
    "webview_callback_hits": [],
    "webview_set_client_hits": [],
    "native_libraries": [],
    "dex_files": [],
    "notes": [
        "Static analysis only. No bytecode has been modified.",
        "A native adblock library cannot affect WebView traffic until a real request callback is connected to it."
    ],
}

android = "{http://schemas.android.com/apk/res/android}"
if manifest.exists():
    try:
        tree = ET.parse(manifest)
        m = tree.getroot()
        report["package"] = m.attrib.get("package")
        report["version_code"] = m.attrib.get(android + "versionCode")
        report["version_name"] = m.attrib.get(android + "versionName")
        for node in m.findall("uses-sdk"):
            report["min_sdk"] = node.attrib.get(android + "minSdkVersion")
            report["target_sdk"] = node.attrib.get(android + "targetSdkVersion")
        app = m.find("application")
        if app is not None:
            report["application"] = app.attrib.get(android + "name")
        report["permissions"] = sorted({
            n.attrib.get(android + "name", "")
            for n in m.findall("uses-permission")
            if n.attrib.get(android + "name")
        })
    except ET.ParseError as exc:
        report["manifest_parse_error"] = str(exc)

smali_files = list(root.rglob("*.smali"))
for f in smali_files:
    try:
        text = f.read_text(errors="ignore")
    except OSError:
        continue
    rel = str(f.relative_to(root))
    if re.search(r"^\.super\s+Landroid/webkit/WebViewClient;", text, re.M):
        report["webview_client_smali"].append(rel)
    if "shouldInterceptRequest" in text:
        report["webview_callback_hits"].append(rel)
    if "setWebViewClient" in text:
        report["webview_set_client_hits"].append(rel)

lib_root = root / "lib"
if lib_root.exists():
    report["native_libraries"] = sorted(
        str(p.relative_to(root)) for p in lib_root.rglob("*.so")
    )
report["dex_files"] = sorted(p.name for p in root.glob("*.dex"))

for key in ("webview_client_smali", "webview_callback_hits", "webview_set_client_hits"):
    report[key] = sorted(set(report[key]))

(out / "analysis.json").write_text(json.dumps(report, indent=2) + "\n")
lines = [
    "# YoutubeCar APK static-analysis report",
    "",
    f"- Package: `{report['package'] or 'not detected'}`",
    f"- Version: `{report['version_name'] or 'unknown'}` (code: `{report['version_code'] or 'unknown'}`)",
    f"- minSdk: `{report['min_sdk'] or 'unknown'}`",
    f"- targetSdk: `{report['target_sdk'] or 'unknown'}`",
    f"- Application class: `{report['application'] or 'default/unknown'}`",
    f"- DEX files: {', '.join(report['dex_files']) or 'none detected'}",
    "",
    "## WebView discovery",
    "",
    "### Classes directly extending WebViewClient",
    *([f"- `{x}`" for x in report["webview_client_smali"]] or ["- None found"]),
    "",
    "### Files containing shouldInterceptRequest",
    *([f"- `{x}`" for x in report["webview_callback_hits"]] or ["- None found"]),
    "",
    "### Files invoking setWebViewClient",
    *([f"- `{x}`" for x in report["webview_set_client_hits"]] or ["- None found"]),
    "",
    "## Packaged native libraries",
    *([f"- `{x}`" for x in report["native_libraries"]] or ["- None found"]),
    "",
    "## Permissions",
    *([f"- `{x}`" for x in report["permissions"]] or ["- None detected"]),
    "",
    "## Interpretation",
    "",
    "- This report is a discovery artifact; it does not prove all traffic is interceptable.",
    "- If no WebView callback is found, inspect the JADX output for custom/native networking or a non-WebView player.",
    "- Do not inject a hook automatically based only on class-name matches. Verify the exact method descriptor and app behavior first.",
]
(out / "report.md").write_text("\n".join(lines) + "\n")
print((out / "report.md").read_text())
PY
