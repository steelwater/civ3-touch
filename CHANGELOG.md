# Changelog

User-impacting changes are recorded here using [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) conventions. This file begins with the unreleased Milestone 7 work; earlier milestone records are linked from the README.

## [Unreleased]

### Added

- Confirmed Quick Save/Load, configurable rotating autosaves, and native-save document import/export.
- Persistent UI/font scaling, high-contrast themes, gesture preferences and input help.
- Keyboard camera/focus navigation and mouse-wheel zoom; controller support remains unimplemented.

### Changed

- Private save writes verify staged bytes before atomic replacement.
- Large-text layouts retain map space; animation callbacks stop behind menus and in the background.

### Fixed

- Autosave timestamp ties no longer repeatedly overwrite one slot. A persisted, payload-checked ring preserves rotation across process restarts for 3, 5 and 10 slots.
