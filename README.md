# sublime-bracket-depth

A Sublime Text plugin that highlights the enclosing bracket/brace family around your cursor with depth-based shading. Built for inspecting deeply nested `()`, `[]`, and `{}` structures (such as complex wildcard expressions) without losing track of the container hierarchy.

## Features
- **Cursor-scoped family highlighting:** Only activates when your cursor is inside a pair, highlighting that pair, its ancestor containers, and nested children.
- **Depth-based ramps (`l1`–`l6`):** Auto-detects light vs. dark backgrounds and generates 6-level ramps from a base hex color (defaulting to a purple ramp).
- **Multiple styles:** Defaults to subtle background fill (`subtle_fill`), with optional `underline` and `box` modes.
- **Non-destructive scheme patching:** Reads and preserves existing rules in `Packages/User/<ActiveScheme>.sublime-color-scheme`, managing only `bracket_depth.purple.l*` entries.

## Usage
Open **Preferences → BracketDepth** to:
- Toggle highlighting on/off
- Pick a base color ramp (Auto Ramp, Neutral Gray, Slate Blue, Soft Lilac, Royal Purple, Deep Violet)
- Switch between Subtle Fill, Underline, and Box Outline
- Apply or remove color-scheme rules for the active scheme

## Testing via Package Control
1. Open the Command Palette in Sublime Text.
2. Run **Package Control: Add Repository** and paste `https://github.com/kheremos/sublime-bracket-depth`.
3. Run **Package Control: Install Package** and select `sublime-bracket-depth`.

## Settings
Default `BracketDepth.sublime-settings` (override in `Packages/User/BracketDepth.sublime-settings`):

```json
{
  "enabled": true,
  "style_mode": "subtle_fill",
  "use_custom_purple_scopes": true,
  "purple_base_hex": null,
  "auto_patch_scheme": false
}
