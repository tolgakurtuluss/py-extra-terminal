"""Unit tests that run without EXTRA! by using fake COM objects."""
import sys
import types

import pytest

from py_extra_terminal import Extra, ExtraError, Screen, ScreenTimeout, Session, escape_text, retry
from py_extra_terminal import client as client_mod


class FakeOIA:
    def __init__(self):
        self.Updating = False
        self.XStatus = 0


class FakeArea:
    def __init__(self, value):
        self.Value = value


class FakeScreen:
    """Minimal emulation of the EXTRA! Screen COM object (1-based coordinates)."""

    def __init__(self, rows=24, cols=80):
        self.Rows, self.Cols = rows, cols
        self.Row, self.Col = 1, 1
        self.buf = [[" "] * cols for _ in range(rows)]
        self.OIA = FakeOIA()
        self.sent = []
        self.get_calls = 0

    def GetString(self, r, c, n):
        self.get_calls += 1
        flat = "".join("".join(row) for row in self.buf)
        start = (r - 1) * self.Cols + (c - 1)
        return flat[start:start + n]

    def Area(self, r1, c1, r2, c2):
        lines = ["".join(self.buf[r - 1][c1 - 1:c2]) for r in range(r1, r2 + 1)]
        return FakeArea("".join(lines))

    def PutString(self, text, r, c):
        for i, ch in enumerate(text):
            self.buf[r - 1][c - 1 + i] = ch

    def SendKeys(self, keys):
        self.sent.append(keys)

    def MoveTo(self, r, c):
        self.Row, self.Col = r, c

    def WaitHostQuiet(self, ms=None):
        return None


@pytest.fixture
def fs():
    return FakeScreen()


@pytest.fixture
def sc(fs):
    return Screen(fs, default_timeout=0.3)


# ---- reading ----
def test_get_and_put(sc):
    sc.put("HELLO", 3, 5)
    assert sc.get(3, 5, 5) == "HELLO"


def test_get_falls_back_to_area(fs, sc):
    def broken(*a):
        raise RuntimeError("boom")
    fs.GetString = broken
    fs.PutString("ABC", 1, 1)
    assert sc.get(1, 1, 3) == "ABC"


def test_get_raises_when_unreadable(fs, sc):
    def broken(*a):
        raise RuntimeError("boom")
    fs.GetString = broken
    fs.Area = broken
    with pytest.raises(ExtraError):
        sc.get(1, 1, 3)


def test_dump_uses_single_com_call(fs, sc):
    sc.put("LAST", 24, 77)
    lines = sc.dump()
    assert len(lines) == 24 and all(len(line) == 80 for line in lines)
    assert lines[23].endswith("LAST")
    assert fs.get_calls == 1


def test_text_and_find(sc):
    sc.put("TARGET", 15, 20)
    assert sc.find("TARGET") == (15, 20)
    assert sc.find("MISSING") is None
    assert sc.text().count("\n") == 23


def test_cursor_and_get_at_cursor(sc):
    sc.put("XYZ", 4, 4).move(4, 4)
    assert sc.cursor == (4, 4)
    assert sc.get_at_cursor(3) == "XYZ"


def test_clear_line_and_area(sc):
    sc.put("XXXXX", 2, 1).clear_area(2, 1, 2, 3)
    assert sc.get(2, 1, 5) == "   XX"
    sc.clear_line(2)
    assert sc.get(2, 1, 80).strip() == ""


# ---- writing / keys ----
def test_escape_text():
    assert escape_text("a<b") == "a<<b"


def test_enter_escapes_literal_text(fs, sc):
    sc.enter("A<B")
    assert fs.sent == ["A<<B", "<Enter>"]


def test_enter_with_position_uses_put(fs, sc):
    sc.enter("CMD", 24, 2)
    assert sc.get(24, 2, 3) == "CMD"
    assert fs.sent == ["<Enter>"]


# ---- waiting ----
def test_wait_for_anywhere_row_and_exact(sc):
    sc.put("READY", 5, 10)
    sc.wait_for("READY")
    sc.wait_for("READY", row=5)            # row only: used to crash
    sc.wait_for("READY", row=5, col=10)
    with pytest.raises(ScreenTimeout):
        sc.wait_for("READY", row=5, col=11, timeout=0)
    with pytest.raises(ScreenTimeout):
        sc.wait_for("READY", row=6, timeout=0)


def test_timeout_zero_is_respected(sc):
    import time
    t0 = time.monotonic()
    with pytest.raises(ScreenTimeout):
        sc.wait_for("NOPE", timeout=0)
    assert time.monotonic() - t0 < 0.15


def test_wait_for_any_respects_row_and_col(sc):
    sc.put("OK", 3, 2)
    sc.put("ERROR", 3, 40)
    assert sc.wait_for_any(["OK", "ERROR"]) == "OK"
    assert sc.wait_for_any(["OK", "ERROR"], row=3) == "OK"
    assert sc.wait_for_any(["OK", "ERROR"], row=3, col=10) == "ERROR"
    with pytest.raises(ScreenTimeout):
        sc.wait_for_any(["OK", "ERROR"], row=4, timeout=0)
    with pytest.raises(ValueError):
        sc.wait_for_any([])


def test_wait_quiet_times_out_when_updating(fs, sc):
    fs.OIA.Updating = True
    with pytest.raises(ScreenTimeout):
        sc.wait_quiet(timeout=0.1)


def test_wait_quiet_unlock(fs, sc):
    fs.OIA.XStatus = 5
    sc.wait_quiet(timeout=0.1)  # default: keyboard lock ignored (backwards compatible)
    with pytest.raises(ScreenTimeout):
        sc.wait_quiet(timeout=0.1, unlock=True)
    with pytest.raises(ScreenTimeout):
        sc.wait_unlocked(timeout=0.1)
    assert sc.is_locked


def test_wait_for_change(fs, sc):
    with pytest.raises(ScreenTimeout):
        sc.wait_for_change(timeout=0.2)


def test_wait_for_cursor(sc):
    sc.move(2, 2)
    sc.wait_for_cursor(2, 2)
    with pytest.raises(ScreenTimeout):
        sc.wait_for_cursor(3, 3, timeout=0.1)


# ---- retry ----
def test_retry_recovers():
    calls = []

    def fn():
        calls.append(1)
        if len(calls) < 2:
            raise ScreenTimeout("busy")
        return "DONE"

    assert retry(fn, attempts=3, delay=0) == "DONE"
    assert len(calls) == 2


def test_retry_custom_exceptions():
    calls = []

    def fn():
        calls.append(1)
        raise KeyError("x")

    with pytest.raises(KeyError):
        retry(fn, attempts=3, delay=0, exceptions=KeyError)
    assert len(calls) == 3


def test_retry_does_not_catch_other_errors():
    def fn():
        raise KeyError("x")
    with pytest.raises(KeyError):
        retry(fn, attempts=3, delay=0)


# ---- session ----
class FakeSession:
    def __init__(self, name="S1"):
        self.Name = name
        self.Screen = FakeScreen()
        self.Visible = True


def test_session_connected_false_when_unreadable():
    s = Session(FakeSession())
    assert s.connected is False
    assert "S1" in repr(s)


# ---- Extra (with faked pywin32) ----
class FakeSessions:
    def __init__(self, items):
        self.items = items
        self.opened = []

    @property
    def Count(self):
        return len(self.items)

    def Item(self, i):
        return self.items[i - 1]

    def Open(self, path):
        self.opened.append(path)
        s = FakeSession("NEW")
        self.items.append(s)
        return s


class FakeSystem:
    def __init__(self):
        self.Version = "9.0"
        self.Sessions = FakeSessions([FakeSession("A"), FakeSession("B")])
        self.ActiveSession = self.Sessions.items[0]


@pytest.fixture
def fake_com(monkeypatch):
    state = {"init": 0, "uninit": 0, "fail": False}

    pythoncom = types.SimpleNamespace(
        CoInitialize=lambda: state.__setitem__("init", state["init"] + 1),
        CoUninitialize=lambda: state.__setitem__("uninit", state["uninit"] + 1),
    )

    def dispatch(progid):
        if state["fail"]:
            raise RuntimeError("no server")
        return FakeSystem()

    client = types.SimpleNamespace(Dispatch=dispatch)
    monkeypatch.setattr(client_mod, "_import_com", lambda: (pythoncom, client))
    return state


def test_extra_basic(fake_com, tmp_path):
    with Extra() as ex:
        assert ex.version == "9.0"
        assert [s.name for s in ex.sessions] == ["A", "B"]
        assert ex.active_session.name == "A"
        assert ex.session_by_name("b").name == "B"
        with pytest.raises(ExtraError):
            ex.session_by_name("nope")

        edp = tmp_path / "x.edp"
        edp.write_text("")
        assert ex.open_session(str(edp)).name == "NEW"   # returns the opened session
        with pytest.raises(ExtraError):
            ex.open_session(str(tmp_path / "missing.edp"))
    assert fake_com == {"init": 1, "uninit": 1, "fail": False}
    ex.close()  # idempotent
    assert fake_com["uninit"] == 1
    with pytest.raises(ExtraError):
        _ = ex.version


def test_extra_dispatch_failure_uninitializes(fake_com):
    fake_com["fail"] = True
    with pytest.raises(ExtraError):
        Extra()
    assert fake_com["init"] == 1 and fake_com["uninit"] == 1


def test_package_imports_without_pywin32():
    # The package must be importable on any platform (pywin32 is imported lazily).
    assert "win32com" not in sys.modules or sys.platform == "win32"


# ---- keys ----
def test_existing_key_constants_unchanged():
    from py_extra_terminal import keys
    assert keys.ENTER == "<Enter>"
    assert keys.BACKTAB == "<Backtab>"
    assert keys.ERASE_EOF == "<EraseEOF>"
    assert [getattr(keys, f"PF{i}") for i in range(1, 25)] == [f"<PF{i}>" for i in range(1, 25)]


def test_key_aliases_and_helpers():
    from py_extra_terminal import keys
    assert keys.PAGE_DOWN == keys.PF8 and keys.PAGE_UP == keys.PF7
    assert keys.PAGE_DOWN_5250 == keys.ROLL_UP
    assert keys.pf(12) == keys.PF12 and keys.pa(2) == keys.PA2
    assert keys.repeat(keys.TAB, 3) == "<Tab><Tab><Tab>"
    with pytest.raises(ValueError):
        keys.pf(25)
    with pytest.raises(ValueError):
        keys.pa(0)


def test_key_by_name():
    from py_extra_terminal import keys
    assert keys.by_name("page down") == keys.by_name("PageDown") == keys.PAGE_DOWN
    assert keys.by_name("pf3") == keys.PF3
    assert keys.by_name("erase-input") == keys.ERASE_INPUT
    with pytest.raises(KeyError):
        keys.by_name("nope")
    assert keys.ALL["ATTN"] == "<Attn>"
    assert all(v.startswith("<") and v.endswith(">") for v in keys.ALL.values())


def test_press(fs, sc):
    from py_extra_terminal import keys
    sc.press(keys.PAGE_DOWN, times=2)
    sc.press("PageUp")
    assert fs.sent == ["<PF8>", "<PF8>", "<PF7>"]
    with pytest.raises(KeyError):
        sc.press("NoSuchKey")
