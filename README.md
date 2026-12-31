# Bracket Depth

A Sublime Text plugin that highlights the enclosing bracket/brace family around your cursor with depth-based shading. Built for inspecting deeply nested `()`, `[]`, and `{}` structures (such as complex wildcard expressions) without losing track of the container hierarchy.

<img width="812" height="291" alt="image" src="https://github.com/user-attachments/assets/2064b483-c21a-4d75-82c1-ed86c6c63afd" />

## Features
- **Cursor-scoped family highlighting:** Only activates when your cursor is inside a pair, highlighting that pair, its ancestor containers, and nested children.
- **Depth-based ramps (`l1`–`l6`):** Supports alternating purple/blue depth shading by default, auto-detected light/dark ramps, or single-color base ramps.
- **Multiple styles:** Defaults to subtle background fill (`subtle_fill`), with optional `underline` and `box` modes.
- **Non-destructive scheme patching:** Reads and preserves existing rules in `Packages/User/<ActiveScheme>.sublime-color-scheme`, managing only `bracket_depth.l*` entries.

## Usage
Open **Preferences → BracketDepth** to:
- Open **Settings** to customize defaults
- Toggle highlighting on/off
- Pick a base color (Alternating Purple / Blue, Auto Ramp, Neutral Gray, Slate Blue, Royal Purple, Teal)
- Switch between Subtle Fill, Underline, and Box Outline
- Apply or remove color-scheme rules for the active scheme

## Installation
1. Open the Command Palette in Sublime Text.
2. Run **Package Control: Install Package** and search for `BracketDepth` (or `sublime-bracket-depth`).

For local/pre-release testing before indexing, add [https://github.com/kheremos/sublime-bracket-depth/](https://github.com/kheremos/sublime-bracket-depth/) via **Package Control: Add Repository**, or clone it into `Packages/BracketDepth`.

## Settings
Open **Preferences → BracketDepth → Settings** (or see [`BracketDepth.sublime-settings`](BracketDepth.sublime-settings)) to view all available options and defaults. Overrides are saved to `Packages/User/BracketDepth.sublime-settings`.
