"""
Constants for Attachmate EXTRA! X-treme special keys (SendKeys mnemonics).

Use them with ``Screen.send()`` or ``Screen.press()``::

    from py_extra_terminal import keys
    sc.press(keys.PAGE_DOWN)          # send + wait for the host
    sc.send(keys.ERASE_EOF + "NEW")   # keys can be combined with text
    sc.send(keys.repeat(keys.TAB, 3)) # three tabs
    sc.send(keys.pf(12))              # same as keys.PF12

Note on paging: 3270 terminals have no real PageUp/PageDown key. Mainframe
applications (ISPF, CICS, most menu systems) use PF7 for "backward" and PF8
for "forward", so ``PAGE_UP``/``PAGE_DOWN`` map to those. On AS/400 (5250)
sessions use ``ROLL_DOWN``/``ROLL_UP`` (or ``PAGE_UP_5250``/``PAGE_DOWN_5250``).
"""
from __future__ import annotations

from typing import Dict

# ---- Action keys ----
ENTER = "<Enter>"            # Submits the screen to the host.
CLEAR = "<Clear>"            # Clears the screen and sends the Clear AID to the host.
RESET = "<Reset>"            # Resets the keyboard (clears input-inhibited / X SYSTEM errors).
ATTN = "<Attn>"              # Attention: interrupts the current host program.
SYSREQ = "<SysReq>"          # System Request.

# ---- Program Attention (PA) keys ----
PA1 = "<PA1>"
PA2 = "<PA2>"
PA3 = "<PA3>"

# ---- Function keys (PF1-PF24) ----
PF1 = "<PF1>"                # Often 'Help'.
PF2 = "<PF2>"
PF3 = "<PF3>"                # Often 'Exit' / 'Return'.
PF4 = "<PF4>"
PF5 = "<PF5>"
PF6 = "<PF6>"
PF7 = "<PF7>"                # Often 'Page Up' / 'Backward'.
PF8 = "<PF8>"                # Often 'Page Down' / 'Forward'.
PF9 = "<PF9>"
PF10 = "<PF10>"
PF11 = "<PF11>"
PF12 = "<PF12>"              # Often 'Cancel'.
PF13 = "<PF13>"              # Shift+F1
PF14 = "<PF14>"
PF15 = "<PF15>"
PF16 = "<PF16>"
PF17 = "<PF17>"
PF18 = "<PF18>"
PF19 = "<PF19>"
PF20 = "<PF20>"
PF21 = "<PF21>"
PF22 = "<PF22>"
PF23 = "<PF23>"
PF24 = "<PF24>"              # Shift+F12

# ---- Cursor movement ----
UP = "<Up>"
DOWN = "<Down>"
LEFT = "<Left>"
RIGHT = "<Right>"
HOME = "<Home>"              # First input field on the screen.
TAB = "<Tab>"                # Next input field.
BACKTAB = "<Backtab>"        # Previous input field.
NEWLINE = "<NewLine>"        # First input field on the next line.

# ---- Editing ----
BACKSPACE = "<Backspace>"
DELETE = "<Delete>"          # Deletes the character at the cursor.
INSERT = "<Insert>"          # Toggles insert mode.
ERASE_EOF = "<EraseEOF>"     # Erases from the cursor to the end of the field.
ERASE_INPUT = "<EraseInput>" # Erases all unprotected (input) fields on the screen.
DUP = "<Dup>"                # Duplicate field marker.
FIELD_MARK = "<FieldMark>"   # Field mark character.
CURSOR_SELECT = "<CursorSelect>"  # Selects a light-pen / selectable field.

# ---- 5250 (AS/400) keys ----
ROLL_UP = "<RollUp>"         # Shows the next page (= Page Down).
ROLL_DOWN = "<RollDown>"     # Shows the previous page (= Page Up).
FIELD_EXIT = "<FieldExit>"   # Clears the rest of the field and moves to the next field.
FIELD_PLUS = "<FieldPlus>"
FIELD_MINUS = "<FieldMinus>"
HELP = "<Help>"
PRINT = "<Print>"

# ---- Friendly aliases ----
PAGE_DOWN = PF8              # 3270 convention (ISPF / CICS 'Forward').
PAGE_UP = PF7                # 3270 convention (ISPF / CICS 'Backward').
PAGE_DOWN_5250 = ROLL_UP
PAGE_UP_5250 = ROLL_DOWN
ERASE_EOL = ERASE_EOF
SYS_REQ = SYSREQ
ATTENTION = ATTN


def pf(n: int) -> str:
    """Returns the mnemonic for function key PF``n`` (1-24)."""
    if not 1 <= int(n) <= 24:
        raise ValueError(f"PF key must be between 1 and 24, got {n}")
    return f"<PF{int(n)}>"


def pa(n: int) -> str:
    """Returns the mnemonic for program attention key PA``n`` (1-3)."""
    if not 1 <= int(n) <= 3:
        raise ValueError(f"PA key must be between 1 and 3, got {n}")
    return f"<PA{int(n)}>"


def repeat(key: str, times: int) -> str:
    """Returns ``key`` repeated ``times`` times, e.g. ``repeat(TAB, 3)``."""
    if times < 0:
        raise ValueError("times must be >= 0")
    return key * times


def _collect() -> Dict[str, str]:
    return {
        name: value
        for name, value in globals().items()
        if name.isupper() and isinstance(value, str) and value.startswith("<")
    }


ALL: Dict[str, str] = _collect()
"""Every key constant by name, e.g. ``ALL["PAGE_DOWN"] == "<PF8>"`` (aliases included)."""


def by_name(name: str) -> str:
    """
    Looks up a key by name, case-insensitively; spaces, dashes and underscores are ignored.
    ``by_name("page down") == by_name("PageDown") == PAGE_DOWN``, ``by_name("pf3") == PF3``.
    """
    def norm(s: str) -> str:
        return "".join(ch for ch in s.upper() if ch not in " -_")

    wanted = norm(name)
    for key_name, value in ALL.items():
        if norm(key_name) == wanted:
            return value
    raise KeyError(f"Unknown key name {name!r}. Known: {', '.join(sorted(ALL))}")
