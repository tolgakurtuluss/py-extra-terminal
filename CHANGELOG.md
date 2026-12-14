# Changelog

## 1.1.0

### Fixed
- `wait_for(needle, row=...)` without `col` no longer crashes; it searches the whole row.
- `wait_for_any` now honours `row`/`col` (`col` = search from that column to end of row).
- `timeout=0` is respected instead of falling back to the default timeout.
- `enter(text)` without coordinates escapes `<`, so literal text is not read as a key command.
- `open_session()` returns the session it opened (not just the active window) and checks that the `.edp` file exists.
- `Extra` releases COM correctly when the COM server is missing; `close()` can be called more than once.
- `Session.connected` returns `False` (not `True`) when the state cannot be read.

### Changed
- `Screen.get()` raises `ExtraError` when the screen cannot be read, instead of silently returning `""`.
- `text()`, `dump()` and `find()` read the whole screen in a single COM call (much faster polling).
- `pywin32` is imported lazily and only required on Windows, so the package can be imported anywhere.
- Python 3.9+ is required.

### Added
- `Screen.type(text)`: type literal text at the cursor.
- `Screen.wait_unlocked()` and `wait_quiet(unlock=True)`: also wait for the keyboard lock to clear.
- `retry(..., exceptions=...)`: choose which exceptions are retried.
- `escape_text()` helper, `__version__`, `py.typed` marker, `[dev]` extra, unit tests and CI.
