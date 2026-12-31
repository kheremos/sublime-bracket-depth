import json
import os
import sublime
import sublime_plugin

PAIRS = {"(": ")", "[": "]", "{": "}"}
CLOSERS = set(PAIRS.values())
MAX_DEPTH = 6
DEFAULT_WINDOW_PAD = 4096
DEFAULT_MAX_REGIONS = 200
DEFAULT_DEBOUNCE_MS = 50
SCOPE_PREFIX = "bracket_depth.l"
LEGACY_SCOPE_PREFIXES = ("bracket_depth.purple.l",)
REGION_KEY_PREFIX = "bracket_depth_family_"
SETTINGS_FILE = "BracketDepth.sublime-settings"

# Default single-hue purple ramps (subtle-to-stronger)
DARK_BG_HEX_RAMP = [
    "#d8b4fe",
    "#c084fc",
    "#a855f7",
    "#9333ea",
    "#7e22ce",
    "#6b21a8",
]

ALTERNATING_PURPLE_BLUE_DARK = [
    (192, 132, 252, 0.16),  # l1: light purple
    (125, 211, 252, 0.16),  # l2: light blue
    (107, 33, 168, 0.22),   # l3: dark purple
    (30, 64, 175, 0.22),    # l4: dark blue
    (192, 132, 252, 0.16),  # l5: light purple
    (125, 211, 252, 0.16),  # l6: light blue
]

ALTERNATING_PURPLE_BLUE_LIGHT = [
    (147, 51, 234, 0.14),   # l1: medium-dark purple
    (37, 99, 235, 0.14),    # l2: medium-dark blue
    (88, 28, 135, 0.20),    # l3: deep purple
    (30, 58, 138, 0.20),    # l4: deep blue
    (147, 51, 234, 0.14),   # l5: medium-dark purple
    (37, 99, 235, 0.14),    # l6: medium-dark blue
]

LIGHT_BG_HEX_RAMP = [
    "#a855f7",
    "#9333ea",
    "#7e22ce",
    "#6b21a8",
    "#581c87",
    "#3b0764",
]

FALLBACK_SCOPES = [
    "region.purplish",
    "support.type",
    "entity.name.type",
    "keyword.other",
    "variable.parameter",
    "comment",
]

_VIEW_SEQ = {}


def _hex_to_rgb(hex_str):
    h = (hex_str or "#7e22ce").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) < 6:
        return (126, 34, 206)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _rgb_to_rgba_str(rgb, alpha):
    r, g, b = rgb
    a = max(0.02, min(1.0, float(alpha)))
    return "rgba({}, {}, {}, {:.3f})".format(r, g, b, a)


def _is_dark_bg(view):
    try:
        bg = view.style().get("background", "#1e1e1e")
        r, g, b = _hex_to_rgb(bg)
        luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
        return luma < 128.0
    except Exception:
        return True


def _active_scheme_filename(view):
    scheme = None
    if view and view.is_valid():
        scheme = view.settings().get("color_scheme")
    if not scheme:
        prefs = sublime.load_settings("Preferences.sublime-settings")
        scheme = prefs.get("color_scheme")
    if not scheme:
        return None
    return os.path.basename(scheme)


def _build_purple_rules(is_dark, base_hex=None):
    if base_hex == "alternating_purple_blue":
        palette = ALTERNATING_PURPLE_BLUE_DARK if is_dark else ALTERNATING_PURPLE_BLUE_LIGHT
        return [
            {
                "name": "BracketDepth L{}".format(d),
                "scope": "{}{}".format(SCOPE_PREFIX, d),
                "background": _rgb_to_rgba_str(palette[d - 1][:3], palette[d - 1][3]),
            }
            for d in range(1, MAX_DEPTH + 1)
        ]

    ramp = DARK_BG_HEX_RAMP if is_dark else LIGHT_BG_HEX_RAMP
    base_rgb = _hex_to_rgb(base_hex) if base_hex else None
    rules = []

    for d in range(1, MAX_DEPTH + 1):
        scope = "{}{}".format(SCOPE_PREFIX, d)
        t = (d - 1) / max(1, MAX_DEPTH - 1)
        if base_rgb is not None:
            if is_dark:
                # Richer/brighter tint as depth increases on dark bg
                r = int(base_rgb[0] + (220 - base_rgb[0]) * (0.20 * t))
                g = int(base_rgb[1] + (180 - base_rgb[1]) * (0.15 * t))
                b = int(base_rgb[2] + (255 - base_rgb[2]) * (0.20 * t))
                alpha = 0.08 + 0.22 * t
            else:
                # Deeper/darker shade as depth increases on light bg
                factor = max(0.35, 1.0 - 0.55 * t)
                r = int(base_rgb[0] * factor)
                g = int(base_rgb[1] * factor)
                b = int(base_rgb[2] * factor)
                alpha = 0.10 + 0.24 * t
            color_str = _rgb_to_rgba_str((r, g, b), alpha)
        else:
            hex_color = ramp[min(d - 1, len(ramp) - 1)]
            alpha = 0.08 + 0.22 * t
            color_str = _rgb_to_rgba_str(_hex_to_rgb(hex_color), alpha)

        rules.append({
            "name": "BracketDepth L{}".format(d),
            "scope": scope,
            "background": color_str,
        })

    return rules


def _rule_is_managed(rule):
    if not isinstance(rule, dict):
        return False
    prefixes = (SCOPE_PREFIX,) + LEGACY_SCOPE_PREFIXES
    scope = rule.get("scope")
    if isinstance(scope, str):
        return scope.startswith(prefixes)
    if isinstance(scope, list):
        return any(isinstance(s, str) and s.startswith(prefixes) for s in scope)
    return False


def _load_json_loose(path):
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()
    if hasattr(sublime, "decode_value"):
        decoded = sublime.decode_value(raw)
        return decoded if isinstance(decoded, dict) else {}
    return json.loads(raw)


def patch_scheme_override(view, remove_only=False):
    scheme_name = _active_scheme_filename(view)
    if not scheme_name:
        return None

    user_dir = os.path.join(sublime.packages_path(), "User")
    os.makedirs(user_dir, exist_ok=True)
    target_path = os.path.join(user_dir, scheme_name)

    data = {}
    if os.path.exists(target_path):
        try:
            data = _load_json_loose(target_path)
        except Exception as exc:
            sublime.status_message(
                "BracketDepth: skipped patching {} ({})".format(scheme_name, exc)
            )
            return None

    existing_rules = data.get("rules", [])
    if not isinstance(existing_rules, list):
        existing_rules = []

    kept = [r for r in existing_rules if not _rule_is_managed(r)]

    if remove_only:
        if len(kept) == len(existing_rules):
            return target_path
        data["rules"] = kept
    else:
        settings = sublime.load_settings(SETTINGS_FILE)
        base_hex = settings.get("base_color")
        is_dark = _is_dark_bg(view)
        new_rules = _build_purple_rules(is_dark=is_dark, base_hex=base_hex)
        updated_rules = kept + new_rules
        if existing_rules == updated_rules:
            return target_path
        data["rules"] = updated_rules

    tmp_path = target_path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    os.replace(tmp_path, target_path)
    return target_path


def _parse_spans(text, base_offset):
    stack = []
    spans = []
    i = 0
    n = len(text)

    while i < n:
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if ch in PAIRS:
            parent_idx = stack[-1][2] if stack else None
            idx = len(spans)
            spans.append({
                "open_pos": base_offset + i,
                "close_pos": None,
                "depth": len(stack) + 1,
                "parent": parent_idx,
                "children": [],
            })
            if parent_idx is not None:
                spans[parent_idx]["children"].append(idx)
            stack.append((ch, base_offset + i, idx))
        elif ch in CLOSERS and stack:
            for s_i in range(len(stack) - 1, -1, -1):
                if PAIRS.get(stack[s_i][0]) == ch:
                    _, _, idx = stack.pop(s_i)
                    spans[idx]["close_pos"] = base_offset + i
                    break
        i += 1

    return spans


def _collect_family(spans, start_idx):
    root = start_idx
    while spans[root]["parent"] is not None:
        root = spans[root]["parent"]

    selected = set()
    stack = [root]
    while stack:
        idx = stack.pop()
        if idx in selected:
            continue
        selected.add(idx)
        stack.extend(spans[idx]["children"])
    return selected


def _clear_regions(view):
    for d in range(1, MAX_DEPTH + 1):
        view.erase_regions("{}{}".format(REGION_KEY_PREFIX, d))


def _update_view(view):
    if not view or not view.is_valid():
        return

    settings = sublime.load_settings(SETTINGS_FILE)

    if not settings.get("enabled", True):
        _clear_regions(view)
        return

    sels = list(view.sel())
    if not sels:
        _clear_regions(view)
        return

    try:
        window_pad = max(256, int(settings.get("window_pad", DEFAULT_WINDOW_PAD)))
    except (TypeError, ValueError):
        window_pad = DEFAULT_WINDOW_PAD

    try:
        max_regions = max(1, int(settings.get("max_regions", DEFAULT_MAX_REGIONS)))
    except (TypeError, ValueError):
        max_regions = DEFAULT_MAX_REGIONS

    lo = max(0, min(r.begin() for r in sels) - window_pad)
    hi = min(view.size(), max(r.end() for r in sels) + window_pad)
    text = view.substr(sublime.Region(lo, hi))
    spans = _parse_spans(text, lo)

    active = set()
    for sel in sels:
        pt = sel.begin()
        best_idx = None
        best_width = None
        for idx, node in enumerate(spans):
            close_pos = node["close_pos"]
            if close_pos is None:
                continue
            if node["open_pos"] < pt <= close_pos:
                width = close_pos - node["open_pos"]
                if best_width is None or width < best_width:
                    best_width = width
                    best_idx = idx
        if best_idx is not None:
            active.update(_collect_family(spans, best_idx))

    if not active:
        _clear_regions(view)
        return

    buckets = {d: [] for d in range(1, MAX_DEPTH + 1)}
    region_count = 0
    ordered_active = sorted(
        active,
        key=lambda i: (spans[i]["close_pos"] - spans[i]["open_pos"])
        if spans[i]["close_pos"] is not None
        else 0,
    )
    for idx in ordered_active:
        if region_count >= max_regions:
            break
        node = spans[idx]
        close_pos = node["close_pos"]
        if close_pos is not None and close_pos > node["open_pos"] + 1:
            d = min(node["depth"], MAX_DEPTH)
            buckets[d].append(sublime.Region(node["open_pos"] + 1, close_pos))
            region_count += 1

    style_mode = settings.get("style_mode", "subtle_fill")
    if style_mode == "underline":
        flags = sublime.DRAW_NO_FILL | sublime.DRAW_SOLID_UNDERLINE
    elif style_mode == "box":
        flags = sublime.DRAW_NO_FILL
    else:
        flags = sublime.DRAW_NO_OUTLINE

    use_custom_scopes = bool(settings.get("use_custom_scopes", True))

    for d in range(1, MAX_DEPTH + 1):
        key = "{}{}".format(REGION_KEY_PREFIX, d)
        regs = buckets[d]
        if regs:
            scope = (
                "{}{}".format(SCOPE_PREFIX, d)
                if use_custom_scopes
                else FALLBACK_SCOPES[(d - 1) % len(FALLBACK_SCOPES)]
            )
            view.add_regions(key, regs, scope=scope, flags=flags)
        else:
            view.erase_regions(key)


def _schedule_update(view):
    if not view or not view.is_valid():
        return

    vid = view.id()
    seq = _VIEW_SEQ.get(vid, 0) + 1
    _VIEW_SEQ[vid] = seq

    settings = sublime.load_settings(SETTINGS_FILE)
    try:
        delay_ms = max(0, int(settings.get("debounce_ms", DEFAULT_DEBOUNCE_MS)))
    except (TypeError, ValueError):
        delay_ms = DEFAULT_DEBOUNCE_MS

    if delay_ms == 0:
        _update_view(view)
        return

    def _run_if_latest():
        if _VIEW_SEQ.get(vid) == seq:
            _update_view(view)

    sublime.set_timeout_async(_run_if_latest, delay_ms)


class BracketDepthToggleCommand(sublime_plugin.ApplicationCommand):
    def run(self):
        settings = sublime.load_settings(SETTINGS_FILE)
        enabled = not bool(settings.get("enabled", True))
        settings.set("enabled", enabled)
        sublime.save_settings(SETTINGS_FILE)
        win = sublime.active_window()
        if win and win.active_view():
            _update_view(win.active_view())


class BracketDepthSetStyleCommand(sublime_plugin.ApplicationCommand):
    def run(self, style_mode="subtle_fill"):
        settings = sublime.load_settings(SETTINGS_FILE)
        settings.set("style_mode", style_mode)
        sublime.save_settings(SETTINGS_FILE)
        win = sublime.active_window()
        if win and win.active_view():
            _update_view(win.active_view())


class BracketDepthSetBaseColorCommand(sublime_plugin.ApplicationCommand):
    def run(self, base_color=None):
        settings = sublime.load_settings(SETTINGS_FILE)
        settings.set("base_color", base_color)
        sublime.save_settings(SETTINGS_FILE)
        win = sublime.active_window()
        view = win.active_view() if win else None
        if view and view.is_valid():
            if settings.get("auto_patch_scheme", True):
                patch_scheme_override(view, remove_only=False)
            _update_view(view)


class BracketDepthApplySchemeRulesCommand(sublime_plugin.ApplicationCommand):
    def run(self):
        win = sublime.active_window()
        view = win.active_view() if win else None
        if not view or not view.is_valid():
            return
        patched = patch_scheme_override(view, remove_only=False)
        if patched:
            sublime.status_message("BracketDepth: updated {}".format(os.path.basename(patched)))
        _update_view(view)


class BracketDepthRemoveSchemeRulesCommand(sublime_plugin.ApplicationCommand):
    def run(self):
        win = sublime.active_window()
        view = win.active_view() if win else None
        if not view or not view.is_valid():
            return
        removed = patch_scheme_override(view, remove_only=True)
        if removed:
            sublime.status_message("BracketDepth: removed rules from {}".format(os.path.basename(removed)))
        _update_view(view)


class BracketDepthListener(sublime_plugin.EventListener):
    def on_selection_modified_async(self, view):
        _schedule_update(view)

    def on_activated_async(self, view):
        settings = sublime.load_settings(SETTINGS_FILE)
        if settings.get("auto_patch_scheme", True):
            patch_scheme_override(view, remove_only=False)
        _update_view(view)

    def on_load_async(self, view):
        _update_view(view)

    def on_close(self, view):
        if view:
            _VIEW_SEQ.pop(view.id(), None)


_PREFS_WATCHED = False


def _on_scheme_change():
    settings = sublime.load_settings(SETTINGS_FILE)
    if not settings.get("auto_patch_scheme", True):
        return
    win = sublime.active_window()
    view = win.active_view() if win else None
    if view and view.is_valid():
        patch_scheme_override(view, remove_only=False)
        _update_view(view)


def plugin_loaded():
    global _PREFS_WATCHED
    prefs = sublime.load_settings("Preferences.sublime-settings")
    if not _PREFS_WATCHED:
        prefs.add_on_change("BracketDepth_color_scheme", _on_scheme_change)
        _PREFS_WATCHED = True
    _on_scheme_change()


def plugin_unloaded():
    global _PREFS_WATCHED
    prefs = sublime.load_settings("Preferences.sublime-settings")
    prefs.clear_on_change("BracketDepth_color_scheme")
    _PREFS_WATCHED = False
    _VIEW_SEQ.clear()
    for win in sublime.windows():
        for view in win.views():
            _clear_regions(view)
