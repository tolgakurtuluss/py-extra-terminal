"""py-extra: Attachmate EXTRA! X-treme terminal automation (COM-based)."""
from __future__ import annotations

import contextlib
import os
import time
from typing import Callable, List, Optional, Sequence, Tuple, Type, TypeVar, Union

T = TypeVar("T")


class ExtraError(RuntimeError):
    """General py-extra error."""


class ScreenTimeout(ExtraError):
    """Expected screen content did not appear within the timeout period."""


def _import_com():
    """Imports pywin32 lazily so the package can be imported on any platform."""
    try:
        import pythoncom
        import win32com.client
    except ImportError as exc:  # pragma: no cover - depends on platform
        raise ExtraError(
            "pywin32 is required (Windows only). Install it with 'pip install pywin32'. "
            "If it is installed but fails to load, run "
            "'python -m pywin32_postinstall -install'."
        ) from exc
    return pythoncom, win32com.client


def escape_text(text: str) -> str:
    """Escapes '<' so EXTRA! SendKeys treats it as a literal character, not a key command."""
    return text.replace("<", "<<")


def retry(fn: Callable[[], T], attempts: int = 3, delay: float = 1.0,
          on_retry: Optional[Callable[[int, Exception], None]] = None,
          exceptions: Union[Type[BaseException], Tuple[Type[BaseException], ...]] = ScreenTimeout) -> T:
    """
    Retries a function multiple times if it raises one of ``exceptions``
    (``ScreenTimeout`` by default). Useful for handling transient host delays.
    """
    if attempts < 1:
        raise ValueError("attempts must be >= 1")
    for i in range(attempts):
        try:
            return fn()
        except exceptions as exc:
            if i == attempts - 1:
                raise
            if on_retry:
                on_retry(i + 1, exc)  # type: ignore[arg-type]
            time.sleep(delay)
    raise ScreenTimeout("Retry failed")  # pragma: no cover - unreachable


class Screen:
    """Represents the terminal screen and provides methods to interact with it."""

    def __init__(self, com_screen, default_timeout: float = 15.0):
        self._s = com_screen
        self.default_timeout = default_timeout

    def _timeout(self, timeout: Optional[float]) -> float:
        return self.default_timeout if timeout is None else float(timeout)

    # ---- OIA / Keyboard Lock Status ----
    @property
    def x_status(self) -> int:
        """
        Returns OIA XStatus (keyboard status).
        Typically, 0 indicates ready/uninhibited. Returns 0 if OIA is not available.
        """
        try:
            return int(self._s.OIA.XStatus)
        except Exception:
            return 0

    @property
    def updating(self) -> bool:
        """Returns True if the screen is currently updating or receiving host traffic."""
        try:
            return bool(self._s.OIA.Updating)
        except Exception:
            return False

    @property
    def is_locked(self) -> bool:
        """
        Checks if the keyboard is locked or inhibited.
        Returns True if updating is active or keyboard state (XStatus) is locked/inhibited (not 0).
        """
        return self.updating or (self.x_status != 0)

    # ---- Reading ----
    @property
    def rows(self) -> int:
        """Returns the number of rows in the screen."""
        return int(self._s.Rows)

    @property
    def cols(self) -> int:
        """Returns the number of columns in the screen."""
        return int(self._s.Cols)

    @property
    def cursor(self) -> Tuple[int, int]:
        """Returns the current cursor position as (row, col)."""
        return int(self._s.Row), int(self._s.Col)

    def get(self, row: int, col: int, length: int) -> str:
        """
        Reads a string from the screen at the specified position (1-based).
        Raises ExtraError if the screen cannot be read.
        """
        r, c, n = int(row), int(col), int(length)
        try:
            return str(self._s.GetString(r, c, n))
        except Exception as first:
            try:
                return str(self._s.Area(r, c, r, c + n - 1).Value)
            except Exception:
                raise ExtraError(f"Could not read screen at ({r},{c}) length {n}: {first}") from first

    def get_at_cursor(self, length: int) -> str:
        """Reads a string starting from the current cursor position."""
        r, c = self.cursor
        return self.get(r, c, length)

    def area(self, r1: int, c1: int, r2: int, c2: int) -> str:
        """Returns the text within the specified rectangular area."""
        return str(self._s.Area(r1, c1, r2, c2).Value)

    def dump(self) -> List[str]:
        """Returns the entire screen as a list of strings (one per row)."""
        rows, cols = self.rows, self.cols
        # Fast path: read the whole screen in a single COM call.
        with contextlib.suppress(Exception):
            raw = str(self._s.GetString(1, 1, rows * cols))
            if len(raw) == rows * cols:
                return [raw[i * cols:(i + 1) * cols] for i in range(rows)]
        return [self.get(r, 1, cols) for r in range(1, rows + 1)]

    def text(self) -> str:
        """Returns the entire screen as a single string with newlines."""
        return "\n".join(self.dump())

    def find(self, needle: str) -> Optional[Tuple[int, int]]:
        """
        Searches the entire screen for the specified string (needle).
        Returns the (row, col) coordinate of the first occurrence, or None if not found.
        """
        for r, row_text in enumerate(self.dump(), start=1):
            idx = row_text.find(needle)
            if idx != -1:
                return r, idx + 1
        return None

    def _region(self, row: Optional[int], col: Optional[int], length: Optional[int] = None) -> str:
        """Text to search in: a field, the rest of a row, a whole row, or the whole screen."""
        if row is None:
            return self.text()
        start = 1 if col is None else int(col)
        if length is None:
            length = self.cols - start + 1
        return self.get(row, start, length)

    # ---- Writing ----
    def put(self, text: str, row: int, col: int) -> Screen:
        """Writes text to the screen at the specified position."""
        self._s.PutString(text, int(row), int(col))
        return self

    def put_at_cursor(self, text: str) -> Screen:
        """Writes text to the screen at the current cursor position."""
        r, c = self.cursor
        return self.put(text, r, c)

    def clear_area(self, r1: int, c1: int, r2: int, c2: int) -> Screen:
        """Clears the specified rectangular area of the screen with spaces."""
        width = c2 - c1 + 1
        if width > 0:
            for r in range(r1, r2 + 1):
                self.put(" " * width, r, c1)
        return self

    def clear_line(self, row: int) -> Screen:
        """Clears the entire row with spaces."""
        return self.put(" " * self.cols, row, 1)

    def send(self, keys: str) -> Screen:
        """Sends keys (including special control keys like '<Enter>') to the screen."""
        self._s.SendKeys(keys)
        return self

    def press(self, key: str, times: int = 1, wait: bool = True,
              timeout: Optional[float] = None) -> Screen:
        """
        Presses a special key ``times`` times, waiting for the host after each press.
        ``key`` is a constant from ``keys`` (e.g. ``keys.PAGE_DOWN``) or a key name
        such as ``"PageDown"`` / ``"pf3"``.
        """
        if not key.startswith("<"):
            from . import keys as _keys
            key = _keys.by_name(key)
        for _ in range(int(times)):
            self.send(key)
            if wait:
                self.wait_quiet(timeout=timeout)
        return self

    def type(self, text: str) -> Screen:
        """Types literal text at the cursor ('<' is escaped, so it is not read as a key)."""
        return self.send(escape_text(text))

    def move(self, row: int, col: int) -> Screen:
        """Moves the cursor to the specified position."""
        self._s.MoveTo(int(row), int(col))
        return self

    def enter(self, text: Optional[str] = None, row: Optional[int] = None,
              col: Optional[int] = None) -> Screen:
        """Writes text (optional), sends <Enter>, and waits for the host to be quiet."""
        if text is not None:
            if row is not None and col is not None:
                self.put(text, row, col)
            else:
                self.type(text)
        self.send("<Enter>")
        return self.wait_quiet()

    # ---- Waiting ----
    def wait_quiet(self, ms: int = 1000, timeout: Optional[float] = None,
                   unlock: bool = False) -> Screen:
        """
        Waits until the host traffic stops (OIA.Updating is False).
        If ``unlock`` is True, also waits until the keyboard is no longer locked (XStatus == 0).
        """
        if ms:
            try:
                self._s.WaitHostQuiet(int(ms))
            except Exception:
                with contextlib.suppress(Exception):
                    self._s.WaitHostQuiet()

        tmo = self._timeout(timeout)
        deadline = time.monotonic() + tmo
        while self.updating or (unlock and self.x_status != 0):
            if time.monotonic() > deadline:
                state = "OIA.Updating" if self.updating else f"keyboard locked (XStatus={self.x_status})"
                raise ScreenTimeout(f"Host remained busy ({state}) for {tmo}s")
            time.sleep(0.05)
        return self

    def wait_unlocked(self, timeout: Optional[float] = None) -> Screen:
        """Waits until the keyboard is unlocked and the host is not updating."""
        return self.wait_quiet(ms=0, timeout=timeout, unlock=True)

    def wait_for(self, needle: str, row: Optional[int] = None,
                 col: Optional[int] = None, timeout: Optional[float] = None) -> Screen:
        """
        Waits until the specified text appears on the screen.
        row+col: exactly at that position; row only: anywhere in that row; neither: anywhere.
        """
        tmo = self._timeout(timeout)
        length = len(needle) if (row is not None and col is not None) else None
        deadline = time.monotonic() + tmo
        while True:
            if needle in self._region(row, col, length):
                return self
            if time.monotonic() >= deadline:
                break
            time.sleep(0.2)
        raise ScreenTimeout(f"{needle!r} not found within {tmo}s")

    def wait_for_any(self, needles: Sequence[str], row: Optional[int] = None,
                     col: Optional[int] = None, timeout: Optional[float] = None) -> str:
        """
        Waits until any of the specified texts (needles) appears on the screen.
        Returns the first needle (in list order) that is found.
        row+col: from that position to end of row; row only: that row; neither: anywhere.
        """
        if not needles:
            raise ValueError("needles must not be empty")
        tmo = self._timeout(timeout)
        deadline = time.monotonic() + tmo
        while True:
            hay = self._region(row, col)
            for needle in needles:
                if needle in hay:
                    return needle
            if time.monotonic() >= deadline:
                break
            time.sleep(0.2)
        raise ScreenTimeout(f"None of {list(needles)!r} found within {tmo}s")

    def wait_for_change(self, timeout: Optional[float] = None) -> Screen:
        """Waits until the screen text contents change from their current state."""
        tmo = self._timeout(timeout)
        initial_text = self.text()
        deadline = time.monotonic() + tmo
        while time.monotonic() < deadline:
            time.sleep(0.1)
            if self.text() != initial_text:
                return self
        raise ScreenTimeout(f"Screen content did not change within {tmo}s")

    def wait_for_cursor(self, row: int, col: int, timeout: Optional[float] = None) -> Screen:
        """Waits until the cursor moves to the specified position."""
        tmo = self._timeout(timeout)
        deadline = time.monotonic() + tmo
        while self.cursor != (row, col):
            if time.monotonic() > deadline:
                raise ScreenTimeout(f"Cursor did not move to ({row},{col}): {self.cursor}")
            time.sleep(0.1)
        return self


class Session:
    """Represents an EXTRA! session."""

    def __init__(self, com_session, default_timeout: float = 15.0):
        self._sess = com_session
        self.screen = Screen(com_session.Screen, default_timeout)

    @property
    def name(self) -> str:
        """Returns the session name."""
        return str(self._sess.Name)

    @property
    def connected(self) -> bool:
        """Returns True if the session is connected (False if the state cannot be read)."""
        try:
            return bool(self._sess.Connected)
        except Exception:
            return False

    @property
    def visible(self) -> bool:
        """Returns True if the session window is visible."""
        return bool(self._sess.Visible)

    @visible.setter
    def visible(self, value: bool):
        self._sess.Visible = value

    def close(self):
        """Closes the session."""
        self._sess.Close()

    def __repr__(self):
        try:
            name = self.name
        except Exception:
            name = "?"
        return f"<Session {name!r} connected={self.connected}>"


class Extra:
    """
    Main interface for Attachmate EXTRA! X-treme.

    Usage:
    >>> with Extra() as ex:
    ...     sess = ex.active_session
    ...     sess.screen.wait_for("LOGON", row=1, col=2)
    """

    PROGID = "EXTRA.System"

    def __init__(self, progid: Optional[str] = None, default_timeout: float = 15.0,
                 visible: bool = True):
        self._pythoncom, client = _import_com()
        self._pythoncom.CoInitialize()
        self._closed = False
        try:
            self._sys = client.Dispatch(progid or self.PROGID)
        except Exception as exc:
            self._sys = None
            self._closed = True
            self._pythoncom.CoUninitialize()
            raise ExtraError(
                "EXTRA! X-treme COM server not found. Is it installed? "
                "Ensure Python and EXTRA! have the same architecture (32/64 bit)."
            ) from exc
        self.default_timeout = default_timeout
        with contextlib.suppress(Exception):
            self._sys.Visible = visible

    def _system(self):
        if self._closed or self._sys is None:
            raise ExtraError("Extra connection is closed.")
        return self._sys

    @property
    def version(self) -> str:
        """Returns the EXTRA! X-treme version."""
        return str(self._system().Version)

    @property
    def sessions(self) -> List[Session]:
        """Returns a list of all open sessions."""
        col = self._system().Sessions
        results = []
        for i in range(1, int(col.Count) + 1):
            try:
                s = col.Item(i)
            except Exception:
                try:
                    s = col(i)
                except Exception:
                    continue
            results.append(Session(s, self.default_timeout))
        return results

    @property
    def active_session(self) -> Session:
        """Returns the currently active session."""
        s = self._system().ActiveSession
        if s is None:
            raise ExtraError("No active session found. Use open_session(edp_path) first.")
        return Session(s, self.default_timeout)

    def open_session(self, edp_path: str) -> Session:
        """Opens an .edp session profile and returns a Session object."""
        path = os.path.abspath(os.fspath(edp_path))
        if not os.path.isfile(path):
            raise ExtraError(f"Session file not found: {path}")
        try:
            s = self._system().Sessions.Open(path)
        except ExtraError:
            raise
        except Exception as exc:
            raise ExtraError(f"Could not open session {path!r}: {exc}") from exc
        if s is None:
            return self.active_session
        return Session(s, self.default_timeout)

    def session_by_name(self, name: str) -> Session:
        """Finds an open session by its name (case-insensitive)."""
        for s in self.sessions:
            if s.name.lower() == name.lower():
                return s
        raise ExtraError(f"Session {name!r} not found.")

    def close(self):
        """Releases the COM object and uninitializes COM. Safe to call more than once."""
        if self._closed:
            return
        self._closed = True
        self._sys = None
        self._pythoncom.CoUninitialize()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False
