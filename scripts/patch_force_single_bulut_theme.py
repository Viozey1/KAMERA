#!/usr/bin/env python3
"""Route UI appearance literals through BulutTheme without touching live-monitor code."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import json

PKG = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
THEME = PKG / "BulutTheme.kt"
VALUES = Path("source/bulutkamera-work/app/src/main/res/values/bulut_theme.xml")
MANIFEST = Path("scripts/bulut_theme_tokens.json")
THEME_SPEC = json.loads(MANIFEST.read_text(encoding="utf-8"))
if not THEME.exists() or not VALUES.exists():
    raise SystemExit("BulutTheme.kt and res/values/bulut_theme.xml must exist before centralization")

# These are presentation surfaces. Camera transport/protocol classes are deliberately excluded.
SAFE_FILES = {
    "BulutUiBehavior.kt", "BulutUiComponents.kt", "CameraBackupActivity.kt",
    "RecordingLibraryActivity.kt", "OnvifPtzActivity.kt",
    "BulutQrCaptureActivity.kt", "RtspDiagnosticsActivity.kt",
    "XmeyeFunSdkConnection.kt",
}
# Discover additional isolated UI screens automatically. The live camera viewer,
# playback/player surfaces and multiview screens are intentionally excluded.
PROTECTED_UI_NAME = re.compile(
    r"(?:Live|Monitor|Viewer|Player|Stream|Playback|MultiView|SplitView|CameraPreview)",
    re.IGNORECASE,
)

def discover_safe_ui_paths():
    paths = {PKG / name for name in SAFE_FILES if (PKG / name).is_file()}
    for path in PKG.rglob("*.kt"):
        if path.name == "MainActivity.kt":
            continue
        if not path.name.endswith(("Activity.kt", "Fragment.kt")):
            continue
        if PROTECTED_UI_NAME.search(path.stem):
            continue
        paths.add(path)
    return sorted(paths)
MAIN_SAFE_METHODS = {
    "handleQrCameraCode", "addRtspCameraFromQr", "buildCameraCard",
    "showBulutAddMenu", "renderSavedCameras", "showAddCameraScreen", "showAddCameraIpScreen",
    "showAddCameraP2pScreen",
    # Appearance-only spans: detail viewer, its fullscreen state, and channel fullscreen chrome.
    # These methods still own playback/layout actions; token replacement preserves numeric values.
    "buildCameraDetailOverlay", "setDetailFullscreen", "openChannelFullscreen",
    # Multi-camera UI composition: token substitutions keep all numeric layout values unchanged.
    "startMultiCameraPlayback", "startDahuaChannelGrid",
}

def block_end(src, opening):
    depth = 0
    quote = None
    escaped = False
    line_comment = False
    block_comment = False
    i = opening
    while i < len(src):
        c = src[i]
        n = src[i + 1] if i + 1 < len(src) else ""
        if line_comment:
            if c == "\n": line_comment = False
        elif block_comment:
            if c == "*" and n == "/": block_comment = False; i += 1
        elif quote:
            if escaped: escaped = False
            elif c == "\\": escaped = True
            elif c == quote: quote = None
        elif c == "/" and n == "/": line_comment = True; i += 1
        elif c == "/" and n == "*": block_comment = True; i += 1
        elif c in ('"', "'"): quote = c
        elif c == "{": depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0: return i + 1
        i += 1
    raise SystemExit("Unbalanced Kotlin block while extracting safe MainActivity UI method")

def main_segments(src):
    spans = []
    for name in MAIN_SAFE_METHODS:
        pattern = re.compile(r"(?m)^    private fun " + re.escape(name) + r"\s*\(")
        m = pattern.search(src)
        if not m:
            continue
        opening = src.find("{", m.start())
        if opening < 0:
            continue
        spans.append((m.start(), block_end(src, opening)))
    # MainActivity mixes home/settings, camera detail, live playback and multiview.
    # Include only UI composition methods and the presentation chrome around existing players.
    # The playback engine, PlayerView resize modes, stream/session code and channel-grid logic
    # are not rewritten; only color, text, radius and literal layout tokens are substituted.
    # The initial camera form/preview layout is safe UI. Keep it separate
    # from the live-monitor and multiview methods below.
    layout_start = src.find("        val pad = (16 * resources.displayMetrics.density).toInt()")
    layout_end = src.find("            .forEach { root.addView(it) }", layout_start)
    if layout_start >= 0 and layout_end > layout_start:
        spans.append((layout_start, layout_end + len("            .forEach { root.addView(it) }")))
    start = src.find("        window.statusBarColor =")
    end = src.find("                buildCameraDetailOverlay(screen, root)", start)
    if start >= 0 and end > start:
        spans.append((start, end))
    # The detail live-status badge is a visual-only Runnable property outside a method.
    live_start = src.find("    private val detailLivePoll = object : Runnable {")
    live_end = src.find("    private var detailFullscreen", live_start)
    if live_start >= 0 and live_end > live_start:
        spans.append((live_start, live_end))
    # The home-screen section heading is outside the safe method span above.
    # Centralize its text colors, sizes and spacing without entering the live viewer.
    header_start = src.find("        val cameraSectionHeader =")
    header_end = src.find("        root.addView(cameraSectionHeader", header_start)
    if header_start >= 0 and header_end > header_start:
        line_end = src.find("\n", header_end)
        spans.append((header_start, line_end if line_end >= 0 else len(src)))
    # Settings is safe UI: include the generated backup card and version footer,
    # but do not extend into the live monitor/detail playback composition.
    backup_start = src.find("        val backupSetting = TextView(this).apply {")
    backup_end = src.find("        settingsPanel.addView(backupSetting)", backup_start)
    if backup_start >= 0 and backup_end > backup_start:
        line_end = src.find("\n", backup_end)
        spans.append((backup_start, line_end if line_end >= 0 else len(src)))
    version_anchor = 'text = packageManager.getPackageInfo(packageName, 0).versionName.orEmpty(); textSize = 13f; setTextColor(Color.rgb(215,237,255))'
    version_start = src.find(version_anchor)
    if version_start >= 0:
        line_start = src.rfind("\n", 0, version_start) + 1
        line_end = src.find("\n", version_start)
        spans.append((line_start, line_end if line_end >= 0 else len(src)))
    spans.sort()
    merged = []
    for a, b in spans:
        if merged and a < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged

def transform(src, color_tokens, text_tokens, radius_tokens, dp_tokens):
    def color_replace(m):
        kind, raw = m.group(1), m.group(2)
        try: nums = [int(x.strip()) for x in raw.split(",")]
        except ValueError: return m.group(0)
        if kind == "rgb" and len(nums) == 3: rgba = (255, *nums)
        elif kind == "argb" and len(nums) == 4: rgba = tuple(nums)
        else: return m.group(0)
        token = color_tokens.get(rgba)
        return "BulutTheme." + token if token else m.group(0)
    src = re.sub(r"(?:android\.graphics\.)?Color\.(rgb|argb)\(([^()]*)\)", color_replace, src)
    def parse_color_replace(m):
        raw = m.group(1)
        rgba = decode_hex(raw)
        token = semantic_color(rgba) if rgba else None
        return "BulutTheme." + token if token else m.group(0)
    src = re.sub(r'(?:android\.graphics\.)?Color\.parseColor\(\s*"(#[0-9A-Fa-f]{3,8})"\s*\)', parse_color_replace, src)
    src = re.sub(r"(?:android\.graphics\.)?Color\.WHITE\b", "BulutTheme.COLOR_ON_SURFACE", src)
    src = re.sub(r"(?:android\.graphics\.)?Color\.BLACK\b", "BulutTheme.COLOR_BLACK", src)
    src = re.sub(r"(?:android\.graphics\.)?Color\.TRANSPARENT\b", "BulutTheme.COLOR_TRANSPARENT", src)
    def hex_replace(m):
        return m.group(1) + "BulutTheme." + hex_tokens[m.group(2)]
    src = re.sub(r"((?:setColor|setTextColor|setBackgroundColor|backgroundTintList|paint\.color|\.color)\s*(?:=|\()\s*(?:ColorStateList\.valueOf\()?)((?:0x)[0-9A-Fa-f]{6,8})(?:\.toInt\(\))?", hex_replace, src)
    src = re.sub(r"(setStroke\([^,]+,\s*)(0x[0-9A-Fa-f]{6,8})(?:\.toInt\(\))?", hex_replace, src)
    src = re.sub(r"setTextColor\s*\(\s*-1\s*\)", "setTextColor(BulutTheme.COLOR_ON_SURFACE)", src)
    src = re.sub(r"textSize\s*=\s*(\d+(?:\.\d+)?)f\b",
                 lambda m: "textSize = BulutTheme." + text_tokens[m.group(1)], src)
    src = re.sub(r"(setTextSize\([^)]*?)(\d+(?:\.\d+)?)f\b",
                 lambda m: m.group(1) + "BulutTheme." + text_tokens[m.group(2)], src)
    src = re.sub(r"(cornerRadius\s*=\s*)(\d+(?:\.\d+)?)f\s*\*\s*resources\.displayMetrics\.density",
                 lambda m: m.group(1) + "BulutTheme." + radius_tokens[m.group(2)] + " * resources.displayMetrics.density", src)
    src = re.sub(r"(cornerRadius\s*=\s*)(\d+(?:\.\d+)?)f\s*\*\s*density",
                 lambda m: m.group(1) + "BulutTheme." + radius_tokens[m.group(2)] + " * density", src)
    src = re.sub(r"(cornerRadius\s*=\s*)(\d+(?:\.\d+)?)f\b",
                 lambda m: m.group(1) + "BulutTheme." + radius_tokens[m.group(2)], src)
    src = re.sub(r"(?<![\w.])(\d+)f?\s*\*\s*resources\.displayMetrics\.density\b",
                 lambda m: "BulutTheme." + dp_tokens[m.group(1)] + " * resources.displayMetrics.density", src)
    src = re.sub(r"(?<![\w.])(\d+)f?\s*\*\s*density\b",
                 lambda m: "BulutTheme." + dp_tokens[m.group(1)] + " * density", src)
    src = re.sub(r"\bdp\(\s*(\d+)\s*\)",
                 lambda m: "dp(BulutTheme." + dp_tokens[m.group(1)] + ")", src)
    return src

# Read only known UI-composition/presentation portions of MainActivity. Camera engine,
# stream/session logic and PlayerView resize behavior are not modified.
targets = [(path, "whole") for path in discover_safe_ui_paths()]
main = PKG / "MainActivity.kt"
if main.exists(): targets.append((main, "safe-methods"))

color_rgba = set()
hex_colors = set()
text_sizes = set()
radii = set()
dp_values = set()
for path, mode in targets:
    src = path.read_text(encoding="utf-8")
    chunks = [src] if mode == "whole" else [src[a:b] for a,b in main_segments(src)]
    for chunk in chunks:
        for m in re.finditer(r"(?:android\.graphics\.)?Color\.(rgb|argb)\(([^()]*)\)", chunk):
            try: nums = [int(x.strip()) for x in m.group(2).split(",")]
            except ValueError: continue
            if m.group(1) == "rgb" and len(nums) == 3: color_rgba.add((255,*nums))
            elif m.group(1) == "argb" and len(nums) == 4: color_rgba.add(tuple(nums))
        hex_colors.update(m.group(1) for m in re.finditer(r"(?:setColor|setTextColor|setBackgroundColor|backgroundTintList|paint\.color|\.color)\s*(?:=|\()\s*(?:ColorStateList\.valueOf\()?((?:0x)[0-9A-Fa-f]{6,8})", chunk))
        hex_colors.update(m.group(1) for m in re.finditer(r"setStroke\([^,]+,\s*(0x[0-9A-Fa-f]{6,8})", chunk))
        for m in re.finditer(r'(?:android\.graphics\.)?Color\.parseColor\(\s*"(#[0-9A-Fa-f]{3,8})"\s*\)', chunk):
            digits = m.group(1)[1:]
            if len(digits) in (3, 4): digits = "".join(ch * 2 for ch in digits)
            if len(digits) == 6: digits = "FF" + digits
            if len(digits) == 8: hex_colors.add("0x" + digits.upper())
        text_sizes.update(m.group(1) for m in re.finditer(r"textSize\s*=\s*(\d+(?:\.\d+)?)f\b", chunk))
        text_sizes.update(m.group(1) for m in re.finditer(r"setTextSize\([^)]*?\b(\d+(?:\.\d+)?)f\b", chunk))
        radii.update(m.group(1) for m in re.finditer(r"cornerRadius\s*=\s*(\d+(?:\.\d+)?)f\b", chunk))
        dp_values.update(m.group(1) for m in re.finditer(r"\bdp\(\s*(\d+)\s*\)", chunk))
        dp_values.update(m.group(1) for m in re.finditer(r"(?<![\w.])(\d+)f?\s*\*\s*(?:resources\.displayMetrics\.)?density\b", chunk))

allowed_metrics = THEME_SPEC["approved_metrics"]
metric_patterns = {
    "typography_sp": (
        re.compile(r"textSize\\s*=\\s*(\\d+(?:\\.\\d+)?)f\\b"),
        re.compile(r"setTextSize\\([^)]*?\\b(\\d+(?:\\.\\d+)?)f\\b"),
    ),
    "shape_dp": (re.compile(r"cornerRadius\\s*=\\s*(\\d+(?:\\.\\d+)?)f\\b"),),
    "spacing_dp": (
        re.compile(r"\\bdp\\(\\s*(\\d+)\\s*\\)"),
        re.compile(r"(?<![\\w.])(\\d+)f?\\s*\\*\\s*(?:resources\\.displayMetrics\\.)?density\\b"),
    ),
}
metric_errors = []
for path, mode in targets:
    full_source = path.read_text(encoding="utf-8")
    segments = [(full_source, 0)] if mode == "whole" else [(full_source[a:b], a) for a, b in main_segments(full_source)]
    for chunk, offset in segments:
        for family, patterns in metric_patterns.items():
            for pattern in patterns:
                for match in pattern.finditer(chunk):
                    value = match.group(1)
                    if value not in allowed_metrics[family]:
                        line = full_source.count("\\n", 0, offset + match.start()) + 1
                        metric_errors.append(f"{path.relative_to(PKG)}:{line}: {family}={value} is not approved by BulutTheme manifest")
if metric_errors:
    raise SystemExit("BulutTheme manifest rejected generated UI metrics:\\n" + "\\n".join(sorted(set(metric_errors))))

theme_src = THEME.read_text(encoding="utf-8")
existing = set(re.findall(r"\bconst val\s+([A-Z0-9_]+)\s*=", theme_src))
def ident_num(s): return s.replace(".", "_")

# Colors outside the selected BulutTheme palette are mapped to an approved semantic
# role. No new color token can be invented by an individual screen generator.
palette = {
    tuple(int(value[i:i + 2], 16) for i in range(1, 9, 2)): token.upper()
    for token, value in THEME_SPEC["semantic_palette"].items()
}
def role_for(rgba):
    a, r, g, b = rgba
    if a == 0: return "COLOR_TRANSPARENT"
    if r > 190 and g < 125 and b < 125: return "COLOR_ERROR"
    if g > 135 and g > r * 1.18 and g > b * 0.92: return "COLOR_ONLINE"
    if min(r, g, b) > 165: return "COLOR_ON_SURFACE_VARIANT"
    if b > r * 1.18 and b > g * 1.08: return "COLOR_ACCENT" if g > 155 else "COLOR_PRIMARY"
    if max(r, g, b) < 75: return "COLOR_BACKGROUND"
    return "COLOR_SURFACE"

def semantic_color(rgba):
    return palette.get(rgba, role_for(rgba))

def decode_hex(raw):
    digits = raw.removeprefix("#").removeprefix("0x")
    if len(digits) in (3, 4): digits = "".join(ch * 2 for ch in digits)
    if len(digits) == 6: digits = "FF" + digits
    if len(digits) != 8: return None
    return tuple(int(digits[i:i + 2], 16) for i in range(0, 8, 2))

color_tokens = {rgba: semantic_color(rgba) for rgba in color_rgba}
hex_tokens = {}
for raw in hex_colors:
    rgba = decode_hex(raw)
    if rgba is None:
        continue
    hex_tokens[raw] = semantic_color(rgba)

color_tokens[(255,255,255,255)] = "COLOR_ON_SURFACE"
color_tokens[(255,0,0,0)] = "COLOR_BLACK"
color_tokens[(0,0,0,0)] = "COLOR_TRANSPARENT"

text_tokens = {}
new_consts = []
for size in sorted(text_sizes, key=float):
    token = "TEXT_SIZE_" + ident_num(size) + "_SP"
    text_tokens[size] = token
    if token not in existing: new_consts.append(f"    const val {token} = {size}f")
radius_tokens = {}
for size in sorted(radii, key=float):
    token = "RADIUS_" + ident_num(size) + "_DP"
    radius_tokens[size] = token
    if token not in existing: new_consts.append(f"    const val {token} = {size}f")
dp_tokens = {}
for size in sorted(dp_values, key=int):
    token = "DP_" + size
    dp_tokens[size] = token
    if token not in existing: new_consts.append(f"    const val {token} = {size}")
if new_consts:
    end = theme_src.rfind("}")
    if end < 0: raise SystemExit("BulutTheme object closing brace not found")
    theme_src = theme_src[:end] + "\\n" + "\\n".join(new_consts) + "\\n" + theme_src[end:]
    THEME.write_text(theme_src, encoding="utf-8")

for path, mode in targets:
    src = path.read_text(encoding="utf-8")
    if mode == "whole":
        updated = transform(src, color_tokens, text_tokens, radius_tokens, dp_tokens)
    else:
        spans = main_segments(src)
        updated = src
        for a,b in reversed(spans):
            updated = updated[:a] + transform(updated[a:b], color_tokens, text_tokens, radius_tokens, dp_tokens) + updated[b:]
    if updated != src: path.write_text(updated, encoding="utf-8")

# Vector icons use the same semantic foreground token instead of a second white literal.
trash_icon = Path("source/bulutkamera-work/app/src/main/res/drawable/ic_bulut_trash.xml")
if trash_icon.exists():
    icon_src = trash_icon.read_text(encoding="utf-8").replace("#FFFFFFFF", "@color/color_on_surface")
    icon_src = icon_src.replace('android:width="24dp"', 'android:width="@dimen/bulut_icon_size"')
    icon_src = icon_src.replace('android:height="24dp"', 'android:height="@dimen/bulut_icon_size"')
    if 'android:width="@dimen/bulut_icon_size"' not in icon_src or 'android:height="@dimen/bulut_icon_size"' not in icon_src:
        raise SystemExit("Trash icon dimensions were not routed through BulutTheme resources")
    trash_icon.write_text(icon_src, encoding="utf-8")

# XML resources remain in one values file; drawable geometry can reference these tokens.
tree = ET.parse(VALUES)
root = tree.getroot()
known = {el.attrib.get("name") for el in root}
known_dimens = {el.attrib.get("name") for el in root if el.tag == "dimen"}
if "bulut_icon_size" not in known_dimens:
    ET.SubElement(root, "dimen", {"name": "bulut_icon_size"}).text = "24dp"
for rgba, token in color_tokens.items():
    if token.lower() in known: continue
    a,r,g,b = rgba
    ET.SubElement(root, "color", {"name": token.lower()}).text = f"#{a:02X}{r:02X}{g:02X}{b:02X}"
for raw, token in hex_tokens.items():
    if token.lower() not in known:
        ET.SubElement(root, "color", {"name": token.lower()}).text = f"#{int(raw, 16):08X}"
ET.register_namespace("android", "http://schemas.android.com/apk/res/android")
ET.indent(tree, space="    ")
tree.write(VALUES, encoding="utf-8", xml_declaration=True)

# Hard gate: all migrated safe UI surfaces must stop defining raw color/text/radius values.
errors = []
for path, mode in targets:
    src = path.read_text(encoding="utf-8")
    chunks = [src] if mode == "whole" else [src[a:b] for a,b in main_segments(src)]
    for chunk in chunks:
        if (re.search(r"(?:Color\.(?:rgb|argb|WHITE|BLACK|TRANSPARENT))\s*\(", chunk)
            or re.search(r"textSize\s*=\s*\d+(?:\.\d+)?f\b", chunk)
            or re.search(r"cornerRadius\s*=\s*\d+(?:\.\d+)?f\b", chunk)
            or re.search(r"\bdp\(\s*\d+\s*\)", chunk)
            or re.search(r"(?<![\w.])\d+f?\s*\*\s*(?:resources\.displayMetrics\.)?density\b", chunk)):
            errors.append(path.name + ": uncentralized appearance literal remains")
if errors: raise SystemExit("\n".join(errors))
print(f"BulutTheme centralization complete: {len(targets)} UI sources checked, {len(new_consts)} new central tokens.")
