
# py-extra-terminal [![py-extra-terminal](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=fff)](https://github.com/tolgakurtuluss/py-extra-terminal#readme) [![PyPI Downloads](https://static.pepy.tech/personalized-badge/py-extra-terminal?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads)](https://pepy.tech/projects/py-extra-terminal) 


> <img src="https://img.informer.com/icons/png/128/1640/1640832.png" align="right"/>

`py-extra-terminal` is a comprehensive Python library for automating **Attachmate EXTRA! X-treme** terminal emulators. 

It provides a high-level, Pythonic wrapper around the `EXTRA.System` COM/OLE Automation interface.

> Disclaimer : This framework is not associated with Attachmate Corporation or Micro Focus.
> 
> Formerly developed under [py-troya-connect](https://github.com/tolgakurtuluss/py-troya-connect) [![PyPI Downloads](https://static.pepy.tech/personalized-badge/py-troya-connect?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads)](https://pepy.tech/projects/py-troya-connect) repository that has archived.




## Features

For a detailed list of all library features, see [FEATURES.md](FEATURES.md).

- **Easy Connection**: Simple context manager for handling COM lifecycle.
- **Session Management**: Open, close, and switch between multiple terminal sessions.
- **Screen Interaction**: Read and write text to specific coordinates, send special keys, and move the cursor.
- **Synchronization**: Built-in methods to wait for host status (quiet), specific strings, or cursor positions.
- **Modern Python**: Type hints, context managers, and exception handling.

## Installation

```bash
pip install py-extra-terminal
```

Upgrade to the latest version:

```bash
pip install --upgrade py-extra-terminal
```

For development (pytest, ruff, mypy):

```bash
pip install -e ".[dev]"
pytest
```

*Note: Requires Attachmate EXTRA! X-treme to be installed on Windows. `pywin32` is installed automatically on Windows.*

> **Troubleshooting:** If you get `ImportError: DLL load failed` for `pywintypes`/`pythoncom` after installing, run once:
> ```bash
> python -m pywin32_postinstall -install
> ```
> Also make sure your Python bitness (32/64-bit) matches your EXTRA! X-treme installation.

## Basic Functions Explained

The `py-extra-terminal` library provides intuitive methods for terminal interaction. Here are the core building blocks:

### 1. Connecting and Sessions
The `Extra` class is your entry point. It manages the connection to the Attachmate EXTRA! System.

```python
from py_extra_terminal import Extra

with Extra() as ex:
    # Use the currently active window
    sess = ex.active_session
    
    # Or open a specific profile
    # sess = ex.open_session(r"C:\Path\To\Session.edp")
    
    print(f"Connected to: {sess.name}")
```

### 2. Reading Screen Content
You can read the entire screen, specific lines, or rectangular areas.

```python
sc = sess.screen

# Get full screen as a single string
full_text = sc.text()

# Read a specific field (Row 10, Col 20, Length 5)
username = sc.get(10, 20, 5)

# Find coordinates of text on screen
row, col = sc.find("LOGIN ERROR")
```

### 3. Writing and Sending Keys
Interaction is fluent and supports coordinate-based or cursor-relative writing.

```python
# Move to a field and write
sc.put("MY_DATA", 12, 40)

# Send special keys from the keys module
from py_extra_terminal import keys
sc.send(keys.PF3).wait_quiet()

# Convenience: Write + Enter + Wait in one call
sc.enter("COMMAND_NAME", 24, 2)
```

### 4. Synchronization and Status
Terminal automation requires precise timing. `py-extra-terminal` handles this with built-in waiters.

```python
# Wait for host traffic to stop (Critical for reliability)
sc.wait_quiet()

# Wait for a specific message to appear (anywhere / in a row / at an exact position)
sc.wait_for("READY")
sc.wait_for("READY", row=24)
sc.wait_for("READY", row=24, col=2)

# Wait until the keyboard is unlocked (X SYSTEM cleared)
sc.wait_unlocked()

# Branching logic: Wait for one of several outcomes
result = sc.wait_for_any(["SUCCESS", "ACCESS DENIED", "SYSTEM BUSY"])

# Check if the keyboard is locked by the mainframe
if sc.is_locked:
    print("Mainframe is processing...")
```

## Quick Start Example

```python
from py_extra_terminal import Extra, keys

with Extra() as ex:
    sess = ex.active_session
    sc = sess.screen
    
    # Login scenario
    sc.wait_for("USERID")
    sc.put("MYUSER", 10, 20)
    sc.put("MYPASS", 11, 20)
    sc.enter() # Automatically sends <Enter> and waits
    
    # Check result
    if "WELCOME" in sc.text():
        print("Logged in successfully!")
```

### Scraping a List

```python
from py_extra_terminal import Extra, keys

with Extra() as ex:
    sc = ex.active_session.screen
    rows = []
    
    while True:
        # Extract data from a table
        for r in range(6, 20):
            line = sc.get(r, 2, 78)
            if line.strip():
                rows.append(line)
        
        # Check if there is more data
        if "MORE" not in sc.get(24, 60, 10):
            break
            
        # Page Down (PF8 on 3270) and wait for the host
        sc.press(keys.PAGE_DOWN)
```

## Special Keys

All special terminal keys are in the `py_extra_terminal.keys` module. Use `sc.press()` to press a key
and wait for the host, or `sc.send()` to send it without waiting (keys can be combined with text).

```python
from py_extra_terminal import keys

sc.press(keys.PAGE_DOWN)            # PF8 + wait_quiet()
sc.press(keys.TAB, times=3)         # press Tab three times
sc.press("PageUp")                  # key names work too (case/space-insensitive)
sc.send(keys.ERASE_EOF + "NEW")     # clear the rest of the field, then type
sc.send(keys.pf(12))                # same as keys.PF12
```

| Group | Constants |
|---|---|
| Action | `ENTER`, `CLEAR`, `RESET`, `ATTN`, `SYSREQ` |
| Program attention | `PA1`–`PA3`, `pa(n)` |
| Function | `PF1`–`PF24`, `pf(n)` |
| Paging | `PAGE_DOWN` (= PF8), `PAGE_UP` (= PF7), `PAGE_DOWN_5250` (= `ROLL_UP`), `PAGE_UP_5250` (= `ROLL_DOWN`) |
| Cursor | `UP`, `DOWN`, `LEFT`, `RIGHT`, `HOME`, `TAB`, `BACKTAB`, `NEWLINE` |
| Editing | `BACKSPACE`, `DELETE`, `INSERT`, `ERASE_EOF`, `ERASE_INPUT`, `DUP`, `FIELD_MARK`, `CURSOR_SELECT` |
| 5250 (AS/400) | `ROLL_UP`, `ROLL_DOWN`, `FIELD_EXIT`, `FIELD_PLUS`, `FIELD_MINUS`, `HELP`, `PRINT` |
| Helpers | `repeat(key, n)`, `by_name("page down")`, `ALL` (dict of every key) |

> **Paging on 3270:** mainframe terminals have no real PageUp/PageDown key. Applications such as
> ISPF and CICS use PF7 (backward) and PF8 (forward), which is what `PAGE_UP`/`PAGE_DOWN` send.
> If your application uses different keys, send them directly, e.g. `sc.press(keys.PF11)`.

## Requirements

- **Windows OS**
- **Attachmate EXTRA! X-treme**
- **Python 3.9+**
- **pywin32**

*Important: The bitness of your Python installation (32-bit vs 64-bit) must match the bitness of your EXTRA! X-treme installation for the COM automation to work correctly.*

## License

MIT
