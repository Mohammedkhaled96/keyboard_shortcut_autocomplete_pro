"""Offline tests for the add-on, using stand-in NVDA modules and a simulated edit field.

Run from the repository root: python tests/test_addon.py
"""
import importlib
import json
import os
import sys
import tempfile
import types

sys.dont_write_bytecode = True  # keep the add-on folder free of __pycache__
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, "nvda_stubs"))
sys.path.insert(0, os.path.join(ROOT, "addon"))

import addonHandler  # noqa: E402
import api  # noqa: E402
import config  # noqa: E402
import globalPluginHandler  # noqa: E402
import globalVars  # noqa: E402
import gui  # noqa: E402
import gui.message  # noqa: E402
import keyboardHandler  # noqa: E402
import speech  # noqa: E402
import ui  # noqa: E402
import wx  # noqa: E402
from logHandler import log  # noqa: E402

PACKAGE = "globalPlugins.keyboardShortcutAutocompletePro"
TMP = tempfile.mkdtemp(prefix="kbsc_")
USER_DIR = os.path.join(TMP, "user")
PORTABLE_DIR = os.path.join(TMP, "portable")
os.makedirs(USER_DIR)
os.makedirs(PORTABLE_DIR)
config.DEFAULT = USER_DIR
globalVars.appArgs.configPath = USER_DIR


def load_plugin():
    """Import the add-on afresh, as NVDA does when it starts."""
    for name in list(sys.modules):
        if name == "globalPlugins" or name.startswith("globalPlugins."):
            del sys.modules[name]
    return importlib.import_module(PACKAGE)


class FakeClock:
    """Records the add-on's waits instead of sleeping, so tests are fast and can check them."""

    def __init__(self):
        self.slept = []

    def sleep(self, seconds):
        self.slept.append(seconds)

    def total(self):
        return round(sum(self.slept), 6)


# ---------------------------------------------------------------- simulated edit field
class FakeTextInfo:
    def __init__(self, obj, start, end):
        self.obj, self.start, self.end = obj, start, end

    def copy(self):
        return FakeTextInfo(self.obj, self.start, self.end)

    @property
    def text(self):
        return self.obj.text[self.start:self.end]

    @property
    def isCollapsed(self):
        return self.start == self.end

    def _clamp(self, pos):
        return max(0, min(len(self.obj.text), pos))

    def move(self, unit, direction, endPoint=None):
        assert unit == "character"
        if endPoint is None:
            new = self._clamp(self.start + direction)
            moved = new - self.start
            self.start = self.end = new
        elif endPoint == "start":
            new = self._clamp(self.start + direction)
            moved = new - self.start
            self.start = new
            self.end = max(self.end, self.start)
        else:
            new = self._clamp(self.end + direction)
            moved = new - self.end
            self.end = new
            self.start = min(self.start, self.end)
        return moved

    def compareEndPoints(self, other, which):
        mine = self.start if which.startswith("start") else self.end
        theirs = other.start if which.endswith("Start") else other.end
        return (mine > theirs) - (mine < theirs)

    def updateSelection(self):
        self.obj.select(self.start, self.end)


class FakeEdit:
    """selection: "ok", "ignore" (silently ignored) or "raise" (NotImplementedError).
    selection_delay: seconds before the application shows a new selection, like a browser.
    crlf: store pasted line breaks as \\r\\n, like Notepad.
    paste_lag: timer ticks before the application processes Control+V."""

    def __init__(self, text, caret=None, caret_text=True, selection="ok", selection_delay=0, crlf=False,
                 paste_lag=0):
        self.text = text
        self.caret = len(text) if caret is None else caret
        self.sel = (self.caret, self.caret)
        self.caret_text = caret_text
        self.selection = selection
        self.selection_delay = selection_delay
        self.pending_selection = None
        self.crlf = crlf
        self.paste_lag = paste_lag
        self.pending = None

    @property
    def value(self):
        return self.text

    def select(self, start, end):
        if self.selection == "raise":
            raise NotImplementedError("no selection support")
        if self.selection == "ignore":
            return
        if self.selection_delay:
            self.pending_selection = (start, end, clock.total() + self.selection_delay)
        else:
            self.sel, self.caret = (start, end), end

    def _apply_pending_selection(self):
        if self.pending_selection and clock.total() >= self.pending_selection[2]:
            start, end, _due = self.pending_selection
            self.pending_selection = None
            self.sel, self.caret = (start, end), end

    def makeTextInfo(self, position):
        if not self.caret_text:
            raise NotImplementedError("no caret text")
        self._apply_pending_selection()
        if position == "caret":
            return FakeTextInfo(self, self.caret, self.caret)
        if position == "selection":
            return FakeTextInfo(self, *self.sel)
        raise ValueError(position)

    def _do_paste(self):
        start, end = self.sel
        clip = api.state["clip"]  # applications read the clipboard when they process the paste
        if self.crlf:
            clip = clip.replace("\n", "\r\n")
        self.text = self.text[:start] + clip + self.text[end:]
        self.caret = start + len(clip)
        self.sel = (self.caret, self.caret)

    def tick(self):
        if self.pending is not None:
            self.pending -= 1
            if self.pending <= 0:
                self.pending = None
                wx.tick_hooks.remove(self.tick)
                self._do_paste()

    def press(self, key):
        # Keys pressed before a delayed selection appears act on the old selection.
        start, end = self.sel
        if key == "control+v":
            if self.paste_lag:
                self.pending = self.paste_lag
                wx.tick_hooks.append(self.tick)
            else:
                self._do_paste()
        elif key == "backspace":
            if start != end:
                self.text = self.text[:start] + self.text[end:]
                self.caret = start
            elif self.caret > 0:
                # Like Windows editors, one Backspace removes a whole \r\n line break.
                width = 2 if self.text[max(0, self.caret - 2):self.caret] == "\r\n" else 1
                self.text = self.text[:self.caret - width] + self.text[self.caret:]
                self.caret -= width
            self.sel = (self.caret, self.caret)
        elif key == "shift+leftArrow":
            anchor = end if start == end or self.caret == start else start
            width = 2 if self.text[max(0, self.caret - 2):self.caret] == "\r\n" else 1
            self.caret = max(0, self.caret - width)
            self.sel = (min(self.caret, anchor), max(self.caret, anchor))
        else:
            raise ValueError(key)


class FakeEvent:
    def __init__(self, key=None, ctrl=False):
        self.key, self.ctrl, self.skipped = key, ctrl, False

    def Skip(self):
        self.skipped = True

    def GetKeyCode(self):
        return self.key

    def ControlDown(self):
        return self.ctrl


# ---------------------------------------------------------------- helpers
results = []


def check(name, condition, detail=""):
    results.append((name, bool(condition)))
    print(("PASS " if condition else "FAIL ") + name + ("" if condition else "   -> " + str(detail)))


def reset(focus, clip="previous clipboard"):
    api.state.update(focus=focus, clip=clip, get_error=None, copy_fails=False)
    ui.messages.clear()
    speech.spoken.clear()
    keyboardHandler.sent.clear()
    wx.later.clear()
    wx.tick_hooks.clear()
    clock.slept.clear()


mod = load_plugin()
data = sys.modules[PACKAGE + ".data"]
dialogs = sys.modules[PACKAGE + ".dialogs"]
expander = sys.modules[PACKAGE + ".expander"]
clock = FakeClock()
expander.time = clock

plugin = mod.GlobalPlugin()
plugin.shortcut_data.add("gml", "mohammed@example.com")
plugin.shortcut_data.add("supercalifragilistic", "a very long word")
plugin.shortcut_data.add("addr", "12 Main Street\nCairo")
plugin.shortcut_data.add("ab", "single")
plugin.shortcut_data.add("cd ab", "two words")
globalPluginHandler.runningPlugins.add(plugin)


def expand(field, clip="previous clipboard"):
    reset(field, clip)
    plugin.script_expandShortcut(None)
    return field.text


# ---------------------------------------------------------------- expansion
f = FakeEdit("hello gml")
check("expands shortcut typed at the end", expand(f) == "hello mohammed@example.com", f.text)
check("no blind backspaces in a normal field", "backspace" not in keyboardHandler.sent, keyboardHandler.sent)
check("no waiting in a field that selects at once", clock.slept == [], clock.slept)
wx.run_later()
check("clipboard restored after expansion", api.state["clip"] == "previous clipboard", api.state["clip"])

f = FakeEdit("hello gml", caret=8)  # email case: caret moved back before the final l
check("caret inside shortcut: whole word replaced, no leftover 'l'",
      expand(f) == "hello mohammed@example.com", f.text)

f = FakeEdit("gml rest", caret=0)
check("caret at start of shortcut", expand(f) == "mohammed@example.com rest", f.text)

f = FakeEdit("say gml now", caret=7)
check("shortcut in the middle of a line", expand(f) == "say mohammed@example.com now", f.text)

f = FakeEdit("x supercalifragilistic")
check("shortcut longer than the 12-character search step", expand(f) == "x a very long word", f.text)

f = FakeEdit("x supercalifragilistic", caret=5)
check("caret early in a long shortcut", expand(f) == "x a very long word", f.text)

f = FakeEdit("line one\r\nbrb")
check("shortcut after a line break", expand(f) == "line one\r\nbe right back", f.text)

f = FakeEdit("قال بارك")
check("Arabic shortcut", expand(f) == "قال بارك الله فيك", f.text)

f = FakeEdit("gml ")
check("caret after a space: nothing changes", expand(f) == "gml " and "No word at cursor" in ui.messages,
      repr(f.text) + str(ui.messages))

f = FakeEdit("")
check("empty field: nothing changes", expand(f) == "" and "No word at cursor" in ui.messages, ui.messages)

f = FakeEdit("hello world")
check("not a shortcut: nothing changes",
      expand(f) == "hello world" and "'world' is not a shortcut" in ui.messages, ui.messages)

# ---------------------------------------------------------------- shortcuts that contain spaces
f = FakeEdit("مرحبا السلام عليكم")
check("two-word Arabic shortcut 'السلام عليكم' expands",
      expand(f) == "مرحبا السلام عليكم ورحمة الله وبركاته", f.text)
f = FakeEdit("اللهم صل")
check("two-word shortcut 'اللهم صل' at the start of the field",
      expand(f) == "اللهم صل وسلم على نبينا محمد", f.text)
f = FakeEdit("السلام عليكم", caret=9)
check("two-word shortcut with the caret inside the last word",
      expand(f) == "السلام عليكم ورحمة الله وبركاته", f.text)
f = FakeEdit("xالسلام عليكم")
check("two-word shortcut glued to a previous word does not match",
      expand(f) == "xالسلام عليكم" and "'عليكم' is not a shortcut" in ui.messages, f.text + str(ui.messages))
f = FakeEdit("وعليكم")
check("single-word shortcut that looks similar still works", expand(f) == "وعليكم السلام ورحمة الله وبركاته", f.text)
f = FakeEdit("cd ab")
check("longest match wins ('cd ab' over 'ab')", expand(f) == "two words", f.text)
f = FakeEdit("zz ab")
check("shorter shortcut used when the longer one does not match", expand(f) == "zz single", f.text)
f = FakeEdit("السلام عليكم", caret=0)
check("two-word shortcut with the caret at its start (NVDA test in Notepad)",
      expand(f) == "السلام عليكم ورحمة الله وبركاته", f.text)
f = FakeEdit("السلام عليكم", caret=3)
check("two-word shortcut with the caret inside the first word",
      expand(f) == "السلام عليكم ورحمة الله وبركاته", f.text)
f = FakeEdit("مرحبا السلام عليكم شكرا", caret=8)
check("two-word shortcut in the middle of a line, caret in its first word",
      expand(f) == "مرحبا السلام عليكم ورحمة الله وبركاته شكرا", f.text)
f = FakeEdit("السلام عليكمx", caret=0)
check("two-word shortcut glued to a following word does not match",
      expand(f) == "السلام عليكمx" and "'السلام' is not a shortcut" in ui.messages, f.text + str(ui.messages))
f = FakeEdit("السلام", caret=0)
check("first word alone is not a shortcut",
      expand(f) == "السلام" and "'السلام' is not a shortcut" in ui.messages, f.text + str(ui.messages))
f = FakeEdit("cd ab", caret=1)
check("English two-word shortcut, caret in its first word", expand(f) == "two words", f.text)
f = FakeEdit("say السلام عليكم", caret_text=False)
check("two-word shortcut in a control without caret text",
      expand(f) == "say السلام عليكم ورحمة الله وبركاته", f.text)

# ---------------------------------------------------------------- clipboard (WinError 1168)
f = FakeEdit("hello gml")
reset(f)
empty_clipboard_error = OSError(0, "Element not found")
# Windows sets winerror itself; set it here too so the test also runs on Linux (CI).
empty_clipboard_error.winerror = 1168
api.state["get_error"] = empty_clipboard_error
plugin.script_expandShortcut(None)
check("empty clipboard (WinError 1168) no longer blocks expansion",
      f.text == "hello mohammed@example.com" and "Failed to expand shortcut" not in ui.messages,
      f.text + str(ui.messages))

f = FakeEdit("hello gml")
reset(f)
api.state["get_error"] = OSError(0, "Access is denied", None, 5)
plugin.script_expandShortcut(None)
check("other clipboard errors fail safely without changing text",
      f.text == "hello gml" and "Failed to expand shortcut" in ui.messages, f.text + str(ui.messages))

f = FakeEdit("hello gml")
reset(f)
api.state["copy_fails"] = True
plugin.script_expandShortcut(None)
check("copy to clipboard fails: text unchanged", f.text == "hello gml", f.text)

# ---------------------------------------------------------------- clipboard restore timing
f = FakeEdit("hello gml", paste_lag=3)
expand(f)
check("slow application: nothing pasted yet right after the command", f.text == "hello gml", f.text)
wx.run_later()
check("slow application: the expansion is pasted, not the old clipboard",
      f.text == "hello mohammed@example.com", f.text)
check("slow application: old clipboard restored after the paste", api.state["clip"] == "previous clipboard",
      api.state["clip"])

f = FakeEdit("hello gml", paste_lag=3)
expand(f)
api.state["clip"] = "user copied this meanwhile"
wx.run_later()
check("clipboard not overwritten if the user copied something meanwhile",
      api.state["clip"] == "user copied this meanwhile", api.state["clip"])

f = FakeEdit("hello gml", paste_lag=1000)
expand(f)
wx.run_later()
check("application never pastes: old clipboard restored after the time limit",
      api.state["clip"] == "previous clipboard", api.state["clip"])

f = FakeEdit("addr", crlf=True)
expand(f)
wx.run_later()
check("multi-line expansion in a \\r\\n editor; clipboard restored",
      f.text == "12 Main Street\r\nCairo" and api.state["clip"] == "previous clipboard",
      repr(f.text) + " " + api.state["clip"])

# ---------------------------------------------------------------- waiting for the selection
f = FakeEdit("hello gml", selection_delay=0.03)
check("selection shown 30 ms later (like a browser): pasted over the shortcut",
      expand(f) == "hello mohammed@example.com", f.text)
check("...after waiting only until the selection appeared", clock.total() == 0.03, clock.slept)
f = FakeEdit("hello gml", caret=8, selection_delay=0.5)
check("selection never appears in time, caret inside the shortcut: text unchanged",
      expand(f) == "hello gml" and "Failed to expand shortcut" in ui.messages, f.text + str(ui.messages))
check("...after waiting at most 0.1 seconds", clock.total() == 0.1, clock.slept)

# ---------------------------------------------------------------- controls that cannot select text
f = FakeEdit("hello gml", selection="raise")
check("selection not supported, caret at end: falls back to Backspace",
      expand(f) == "hello mohammed@example.com" and keyboardHandler.sent.count("backspace") == 3,
      f.text + str(keyboardHandler.sent))
check("...without waiting", clock.slept == [], clock.slept)
f = FakeEdit("hello gml", selection="ignore")
check("selection silently ignored, caret at end: falls back to Backspace",
      expand(f) == "hello mohammed@example.com", f.text)
check("...after waiting at most 0.1 seconds for the selection", clock.total() == 0.1, clock.slept)
f = FakeEdit("hello gml", caret=8, selection="raise")
check("selection not supported, caret inside shortcut: text unchanged",
      expand(f) == "hello gml" and "Failed to expand shortcut" in ui.messages
      and "backspace" not in keyboardHandler.sent, f.text + str(ui.messages))

# ---------------------------------------------------------------- fallback for controls without caret text
f = FakeEdit("say ty", caret_text=False)
check("no caret text: falls back to value and backspace", expand(f) == "say thank you", f.text)
check("fallback used backspaces", keyboardHandler.sent.count("backspace") == 2, keyboardHandler.sent)

f = FakeEdit("say ty", caret_text=False)
reset(f)
api.state["copy_fails"] = True
plugin.script_expandShortcut(None)
check("fallback: copy fails before any backspace, text unchanged",
      f.text == "say ty" and "backspace" not in keyboardHandler.sent, f.text + str(keyboardHandler.sent))

# ---------------------------------------------------------------- undo
f = FakeEdit("hello gml")
expand(f)
wx.run_later()
reset(f)
plugin.script_undoExpansion(None)
wx.run_later()
check("undo restores the shortcut", f.text == "hello gml", f.text)
check("undo selects with NVDA's text functions, not Shift+Left", "shift+leftArrow" not in keyboardHandler.sent,
      keyboardHandler.sent)
check("undo restores the clipboard", api.state["clip"] == "previous clipboard", api.state["clip"])

f = FakeEdit("addr", crlf=True)
expand(f)
wx.run_later()
reset(f)
plugin.script_undoExpansion(None)
check("undo a multi-line expansion in a \\r\\n editor", f.text == "addr", repr(f.text))

f = FakeEdit("مرحبا السلام عليكم")
expand(f)
reset(f)
plugin.script_undoExpansion(None)
check("undo a two-word shortcut", f.text == "مرحبا السلام عليكم", f.text)

f = FakeEdit("hello gml", selection_delay=0.02)
expand(f)
reset(f)
plugin.script_undoExpansion(None)
check("undo in a field that shows the selection late", f.text == "hello gml", f.text)

f = FakeEdit("hello gml")
expand(f)
f.caret = 2
f.sel = (2, 2)
reset(f)
plugin.script_undoExpansion(None)
check("undo refuses when the expansion is not before the cursor",
      f.text == "hello mohammed@example.com" and keyboardHandler.sent == []
      and "The text before the cursor is not the last expansion" in ui.messages, f.text + str(ui.messages))

f = FakeEdit("say ty", caret_text=False)
expand(f)
reset(f)
plugin.script_undoExpansion(None)
check("undo in a control without caret text (Shift+Left fallback)", f.text == "say ty", f.text)

f = FakeEdit("hello gml")
expand(f)
reset(f)
api.state["copy_fails"] = True
plugin.script_undoExpansion(None)
check("undo: copy fails, text unchanged", f.text == "hello mohammed@example.com", f.text)

# ---------------------------------------------------------------- Arabic keyboard layout
# Found in NVDA: with the Arabic layout active, building Control+V from the letter "v" failed,
# so the shortcut was selected but never replaced.
keyboardHandler.layout["letters"] = ""
f = FakeEdit("مرحبا السلام عليكم", caret=6)
check("Arabic keyboard layout: two-word shortcut expands (caret at its start)",
      expand(f) == "مرحبا السلام عليكم ورحمة الله وبركاته" and "Failed to expand shortcut" not in ui.messages,
      f.text + str(ui.messages))
reset(f)
plugin.script_undoExpansion(None)
check("Arabic keyboard layout: undo works", f.text == "مرحبا السلام عليكم", f.text)
f = FakeEdit("قال بارك", selection="raise")
check("Arabic keyboard layout: Backspace fallback works", expand(f) == "قال بارك الله فيك", f.text)
f = FakeEdit("قال بارك", caret_text=False)
expand(f)
reset(f)
plugin.script_undoExpansion(None)
check("Arabic keyboard layout: undo with Shift+Left works", f.text == "قال بارك", f.text)
keyboardHandler.layout["letters"] = "abcdefghijklmnopqrstuvwxyz"

real_send = keyboardHandler.KeyboardInputGesture.send


def failing_send(gesture):
    raise RuntimeError("could not send keys")


keyboardHandler.KeyboardInputGesture.send = failing_send
f = FakeEdit("hello gml")
check("keys cannot be sent: text unchanged and the old clipboard is put back at once",
      expand(f) == "hello gml" and api.state["clip"] == "previous clipboard" and wx.later == []
      and "Failed to expand shortcut" in ui.messages, (f.text, api.state["clip"], ui.messages))
keyboardHandler.KeyboardInputGesture.send = real_send

# ---------------------------------------------------------------- show shortcut
f = FakeEdit("hello gml", caret=7)
reset(f)
plugin.script_showShortcut(None)
check("show shortcut at caret", ui.messages == ["gml expands to: mohammed@example.com"], ui.messages)
f = FakeEdit("السلام عليكم")
reset(f)
plugin.script_showShortcut(None)
check("show a two-word shortcut", ui.messages == ["السلام عليكم expands to: السلام عليكم ورحمة الله وبركاته"],
      ui.messages)
reset(FakeEdit("السلام عليكم", caret=0))
plugin.script_showShortcut(None)
check("show a two-word shortcut with the caret at its start",
      ui.messages == ["السلام عليكم expands to: السلام عليكم ورحمة الله وبركاته"], ui.messages)
reset(FakeEdit("hello world"))
plugin.script_showShortcut(None)
check("show: a word that is not a shortcut", ui.messages == ["'world' is not a shortcut"], ui.messages)


# ---------------------------------------------------------------- live hints
class FakeBase(FakeEdit):
    def event_valueChange(self):
        self.base_called = True


HintField = type("HintField", (mod.EnhancedEditField, FakeBase), {})
h = HintField("typing ty")
reset(h)
h.event_valueChange()
check("live hint for a short expansion (no ellipsis)",
      ui.messages == ["Press NVDA+E to expand to: thank you"] and h.base_called, ui.messages)
plugin.shortcut_data.add("lng", "x" * 60)
h = HintField("lng")
reset(h)
h.event_valueChange()
check("live hint truncates long expansions", ui.messages == ["Press NVDA+E to expand to: " + "x" * 50 + "..."],
      ui.messages)
h = HintField("اللهم صل")
reset(h)
h.event_valueChange()
check("live hint for a two-word shortcut", ui.messages == ["Press NVDA+E to expand to: اللهم صل وسلم على نبينا محمد"],
      ui.messages)

overlays = []
plugin.chooseNVDAObjectOverlayClasses(types.SimpleNamespace(windowClassName="Edit"), overlays)
check("live hints offered in standard edit controls", overlays == [mod.EnhancedEditField], overlays)
overlays = []
plugin.chooseNVDAObjectOverlayClasses(types.SimpleNamespace(windowClassName="Edit", processID=globalVars.appPid),
                                      overlays)
check("no live hints in NVDA's own windows, such as the add-on's Add Shortcut dialog", overlays == [], overlays)
overlays = []
try:
    plugin.chooseNVDAObjectOverlayClasses(types.SimpleNamespace(), overlays)  # like the secure desktop object
    check("object without a window class (UAC secure desktop): no error, no hints", overlays == [], overlays)
except AttributeError as error:
    check("object without a window class (UAC secure desktop): no error, no hints", False, error)


# ---------------------------------------------------------------- dialogs
class FakeDialog:
    """A dialog whose parent is NVDA's main frame, like the add-on's own dialogs."""

    def __init__(self, result, fails=False):
        self.result, self.fails, self.destroyed, self.ok_called = result, fails, False, False

    def GetParent(self):
        return gui.mainFrame

    def ShowModal(self):
        gui.calls.append("ShowModal")
        if self.fails:
            raise RuntimeError("dialog failed")
        return self.result

    def Destroy(self):
        self.destroyed = True


gui.calls.clear()
d = FakeDialog(wx.ID_OK)
dialogs.run_modal(d, on_ok=lambda dlg: setattr(dlg, "ok_called", True))
check("dialogs use displayDialogAsModal (not the deprecated runScriptModalDialog)",
      ("displayDialogAsModal", "FakeDialog") in gui.message.calls and d.ok_called and d.destroyed)
check("focus goes back to the user's window when a dialog closes (prePopup/postPopup once each)",
      gui.calls == ["prePopup", "ShowModal", "postPopup"], gui.calls)
gui.calls.clear()
d = FakeDialog(wx.ID_OK, fails=True)
try:
    dialogs.run_modal(d)
except RuntimeError:
    pass
check("a failing dialog still gives focus back and is destroyed",
      gui.calls == ["prePopup", "ShowModal", "postPopup"] and d.destroyed, gui.calls)
d = FakeDialog(wx.ID_CANCEL)
dialogs.run_modal(d, on_ok=lambda dlg: setattr(dlg, "ok_called", True))
check("cancelled dialog: no OK action, still destroyed", not d.ok_called and d.destroyed)

gui.message.answer["confirm"] = gui.message.ReturnCode.OK
check("confirm uses MessageDialog with a custom button", dialogs.confirm("Delete?", "Confirm", "&Delete") is True
      and ("confirm", "Delete?", "&Delete") in gui.message.calls)
gui.message.answer["confirm"] = gui.message.ReturnCode.CANCEL
check("confirm returns False on Cancel", dialogs.confirm("Delete?", "Confirm", "&Delete") is False)

old_md, old_rc, old_dm = dialogs.MessageDialog, dialogs.ReturnCode, dialogs.displayDialogAsModal
dialogs.MessageDialog = dialogs.ReturnCode = dialogs.displayDialogAsModal = None
gui.calls.clear()
check("older NVDA: confirm falls back to gui.messageBox", dialogs.confirm("Delete?", "Confirm", "&Delete") is True
      and ("messageBox", "Delete?") in gui.calls)
d = FakeDialog(wx.ID_OK)
gui.calls.clear()
dialogs.run_modal(d, on_ok=lambda dlg: setattr(dlg, "ok_called", True))
check("older NVDA: modal dialog with prePopup/postPopup",
      d.ok_called and d.destroyed and gui.calls == ["prePopup", "ShowModal", "postPopup"], gui.calls)
dialogs.MessageDialog, dialogs.ReturnCode, dialogs.displayDialogAsModal = old_md, old_rc, old_dm

# When the list closes, focus is still in NVDA's dialog. NVDA cancels speech when focus goes back to
# the user's window, so the chosen shortcut must be spoken after that, or the user hears nothing.
nvda_dialog = types.SimpleNamespace(processID=globalVars.appPid)
user_window = FakeEdit("")
reset(nvda_dialog)
plugin.script_listShortcuts(None)
first = sorted(plugin.shortcut_data.get_all().items())[0]
check("shortcuts list waits until focus leaves the closed dialog", ui.messages == [], ui.messages)
wx.tick_hooks.append(lambda: api.state.update(focus=user_window))
wx.run_later()
wx.tick_hooks.clear()
check("shortcuts list speaks the chosen shortcut once focus is back", ui.messages == [f"{first[0]}: {first[1]}"],
      ui.messages)

reset(nvda_dialog)
ticks = []
wx.tick_hooks.append(lambda: ticks.append(1))
dialogs.speak_after_close("still spoken")
wx.run_later()
wx.tick_hooks.clear()
check("if focus stays in NVDA, the text is still spoken after a second",
      ui.messages == ["still spoken"] and len(ticks) == dialogs.FOCUS_RETURN_TIMEOUT_MS // dialogs.FOCUS_CHECK_MS,
      (ui.messages, len(ticks)))

# ---------------------------------------------------------------- shortcuts manager
store = plugin.shortcut_data
entry_plans = []  # what the user does in each Add/Edit dialog that opens
entry_shown = []  # (shortcut, expansion) each Add/Edit dialog showed when it opened


def user_types(*attempts):
    """The next Add/Edit dialog: the user types each (shortcut, expansion) in turn and presses OK.

    None keeps a field as it is. If every attempt is refused, the user presses Cancel.
    """
    entry_plans.append(attempts)


def fake_entry_show_modal(dialog):
    entry_shown.append((dialog.shortcut_text.GetValue(), dialog.expansion_text.GetValue()))
    for shortcut, expansion in entry_plans.pop(0):
        if shortcut is not None:
            dialog.shortcut_text.SetValue(shortcut)
        if expansion is not None:
            dialog.expansion_text.SetValue(expansion)
        event = FakeEvent()
        dialog.on_ok(event)
        if event.skipped:
            return wx.ID_OK
    return wx.ID_CANCEL


def alerts():
    return [call[1] for call in gui.message.calls if call[0] == "alert"]


def select(manager, shortcut):
    manager.listCtrl.Select(manager.visible.index(shortcut))


def saved_shortcuts():
    with open(store.config_file, encoding="utf-8") as file:
        return json.load(file)["shortcuts"]


dialogs.ShortcutEntryDialog.ShowModal = fake_entry_show_modal
reset(FakeEdit(""))
gui.message.calls.clear()
manager = dialogs.ShortcutManagerDialog(None, store)
check("manager opens with the first shortcut selected and Edit/Delete available",
      manager.listCtrl.GetFirstSelected() == 0 and manager.edit_btn.enabled and manager.delete_btn.enabled)
check("manager lists shortcuts sorted, ignoring case",
      manager.visible == sorted(store.get_all(), key=str.lower), manager.visible[:5])

long_text = "Dear team,\n" + "word " * 100
store.add("sig", long_text)
manager.refresh_list(shortcut="sig")
user_types((None, None))
manager.on_edit(None)
check("Edit shows the full saved text, not the shortened text of the list", entry_shown[-1] == ("sig", long_text),
      len(entry_shown[-1][1]))
check("...and OK without changes keeps it whole, with its trailing space", store.get("sig") == long_text,
      len(store.get("sig")))

user_types(("  greet  ", "  Hello,\nWorld\n"))
manager.on_add(None)
check("Add: spaces around the shortcut are removed, spaces and line breaks around the text are kept",
      store.get("greet") == "  Hello,\nWorld\n", repr(store.get("greet")))
check("Add: the new shortcut is selected in the list", manager.selected_shortcut() == "greet",
      manager.selected_shortcut())
check("Add: announced", "Shortcut 'greet' added" in ui.messages, ui.messages)

user_types(("tab", "a\\tb\\nc"))
manager.on_add(None)
check("\\t and \\n typed in the text become a tab and a new line", store.get("tab") == "a\tb\nc",
      repr(store.get("tab")))

gui.message.calls.clear()
user_types(("gml", "other text"), ("gml2", None))
manager.on_add(None)
check("adding an existing shortcut is refused, with the message the guide describes",
      store.get("gml") == "mohammed@example.com"
      and "Shortcut 'gml' already exists. Use Edit to modify it." in alerts(), alerts())
check("...and the dialog stays open, so the user can change the name and keep the text",
      store.get("gml2") == "other text", store.get("gml2"))

gui.message.calls.clear()
user_types(("", "text"), ("blank", "   \n"))
manager.on_add(None)
check("empty shortcut or blank text is refused",
      "blank" not in store.get_all()
      and alerts() == ["Please enter a shortcut.", "Please enter the expansion text."], alerts())

select(manager, "gml2")
user_types(("gml3", None))
manager.on_edit(None)
saved = saved_shortcuts()
check("Edit can rename: the old name is gone, the new one keeps the text, both saved together",
      "gml2" not in saved and saved.get("gml3") == "other text" and manager.selected_shortcut() == "gml3",
      [k for k in saved if k.startswith("gml")])
check("Edit: announced", "Shortcut updated" in ui.messages, ui.messages)

gui.message.calls.clear()
select(manager, "gml3")
user_types(("gml", None))
manager.on_edit(None)
check("Edit: renaming to an existing shortcut is refused",
      store.get("gml3") == "other text" and "Shortcut 'gml' already exists." in alerts(), alerts())

select(manager, "gml3")
row = manager.listCtrl.GetFirstSelected()
next_name = manager.visible[row + 1]
gui.message.answer["confirm"] = gui.message.ReturnCode.CANCEL
manager.on_delete(None)
check("Delete: Cancel keeps the shortcut", store.get("gml3") == "other text")
gui.message.answer["confirm"] = gui.message.ReturnCode.OK
manager.on_delete(None)
check("Delete: removed and announced", store.get("gml3") is None and "Shortcut 'gml3' deleted" in ui.messages)
check("Delete: the next shortcut is selected, the list does not jump to the top",
      manager.selected_shortcut() == next_name and manager.listCtrl.GetFirstSelected() == row,
      manager.selected_shortcut())

manager.search_ctrl.SetValue("THANK")
manager.on_search(None)
check("search finds shortcuts by their text, ignoring case", manager.visible == ["ty"], manager.visible)
manager.search_ctrl.SetValue("no such text")
manager.on_search(None)
check("search with no results: Edit and Delete unavailable",
      manager.visible == [] and not manager.edit_btn.enabled and not manager.delete_btn.enabled)
manager.search_ctrl.SetValue("")
manager.on_search(None)

user_types()
manager.on_key_down(FakeEvent(wx.WXK_F2))
check("F2 in the list opens Edit", entry_shown[-1][0] == manager.selected_shortcut(), entry_shown[-1])
user_types()
manager.on_key_down(FakeEvent(ord("A"), ctrl=True))
check("Control+A in the list opens Add", entry_shown[-1] == ("", ""), entry_shown[-1])
other_key = FakeEvent(ord("A"))
manager.on_key_down(other_key)
check("other keys reach the list", other_key.skipped)

reset(FakeEdit(""))
plugin.script_toggleEnabled(None)
check("NVDA+Alt+Shift+K while the manager is open updates its status",
      manager.status_text.label == "Status: Disabled" and manager.toggle_btn.label == "Ena&ble"
      and ui.messages == ["Keyboard shortcuts disabled"], (manager.status_text.label, ui.messages))
manager.on_toggle(None)
check("the manager's Enable button turns shortcuts back on",
      store.is_enabled() and manager.status_text.label == "Status: Enabled"
      and manager.toggle_btn.label == "Disa&ble" and ui.messages[-1] == "Keyboard shortcuts enabled")

gui.message.calls.clear()
plugin.script_openManager(None)
check("NVDA+Shift+K with the manager open brings it forward, no second copy",
      not any(call[0] == "displayDialogAsModal" for call in gui.message.calls), gui.message.calls)

export_path = os.path.join(TMP, "export.json")
wx.FileDialog.path = export_path
manager.on_export(None)
with open(export_path, encoding="utf-8") as file:
    exported = json.load(file)
check("Export writes every shortcut", exported == {"shortcuts": store.get_all(), "enabled": True})

import_path = os.path.join(TMP, "import.json")
with open(import_path, "w", encoding="utf-8") as file:
    json.dump({"new1": "first", "new2": "second"}, file)
wx.FileDialog.path = import_path
select(manager, "greet")
manager.on_import(None)
check("Import merges the shortcuts and keeps the selection",
      store.get("new1") == "first" and store.get("new2") == "second"
      and manager.selected_shortcut() == "greet" and "Imported 2 shortcuts" in ui.messages)

with open(import_path, "w", encoding="utf-8") as file:
    json.dump(["not", "shortcuts"], file)
gui.message.calls.clear()
before = store.get_all()
manager.on_import(None)
check("Import of a wrong file: error shown, nothing changed",
      store.get_all() == before and alerts() == ["Error importing shortcuts: Invalid shortcuts file"], alerts())

wx.FileDialog.modal_result = wx.ID_CANCEL
gui.message.calls.clear()
manager.on_import(None)
manager.on_export(None)
check("Import/Export cancelled: nothing happens", gui.message.calls == [] and store.get_all() == before)
wx.FileDialog.modal_result = wx.ID_OK
manager.Destroy()

gui.message.calls.clear()
plugin.script_openManager(None)
check("NVDA+Shift+K opens the manager", ("displayDialogAsModal", "ShortcutManagerDialog") in gui.message.calls
      and not wx.GetTopLevelWindows(), gui.message.calls)
check("no Add/Edit dialog left waiting", entry_plans == [], entry_plans)
for name in ("sig", "greet", "tab", "new1", "new2", "lng"):
    store.remove(name)

# ---------------------------------------------------------------- settings file
settings = os.path.join(USER_DIR, "keyboardShortcutsPro.json")
saved = json.load(open(settings, encoding="utf-8"))
check("shortcuts saved as valid JSON", saved["shortcuts"]["gml"] == "mohammed@example.com")
check("no temporary file left behind", not os.path.exists(settings + ".tmp"))

globalVars.appArgs.configPath = PORTABLE_DIR
portable_plugin = mod.GlobalPlugin()
check("portable copy: existing shortcuts copied from the default folder",
      portable_plugin.shortcut_data.get("gml") == "mohammed@example.com"
      and os.path.exists(os.path.join(PORTABLE_DIR, "keyboardShortcutsPro.json")))
portable_plugin.shortcut_data.add("only", "portable")
check("portable copy saves to its own folder, default folder untouched",
      "only" not in json.load(open(settings, encoding="utf-8"))["shortcuts"])
globalVars.appArgs.configPath = USER_DIR

for label, broken in (("invalid JSON", '{"shortcuts": {"a": "b"'), ("wrong structure", '{"shortcuts": ["a", "b"]}')):
    bad_dir = os.path.join(TMP, "bad_" + label.replace(" ", "_"))
    os.makedirs(bad_dir)
    with open(os.path.join(bad_dir, "keyboardShortcutsPro.json"), "w", encoding="utf-8") as fh:
        fh.write(broken)
    globalVars.appArgs.configPath = bad_dir
    config.DEFAULT = bad_dir
    loaded = data.ShortcutData()
    bak = os.path.join(bad_dir, "keyboardShortcutsPro.json.bak")
    check(f"unreadable settings ({label}): copy kept as .bak, defaults loaded",
          os.path.exists(bak) and open(bak, encoding="utf-8").read() == broken and loaded.get("brb") == "be right back")
globalVars.appArgs.configPath = USER_DIR
config.DEFAULT = USER_DIR

fresh_dir = os.path.join(TMP, "fresh")
os.makedirs(fresh_dir)
globalVars.appArgs.configPath = config.DEFAULT = fresh_dir
fresh = data.ShortcutData()
fresh.add("mine", "my text")
check("a new user starts with the default shortcuts, and adding one leaves the defaults list unchanged",
      fresh.get("brb") == "be right back" and "mine" not in data.DEFAULT_SHORTCUTS)
globalVars.appArgs.configPath = config.DEFAULT = USER_DIR

# ---------------------------------------------------------------- script categories
check("all six commands in the add-on's own category",
      mod.GlobalPlugin.scriptCategory == "Keyboard Shortcut Autocomplete Pro"
      and all("category" not in getattr(fn, "__scriptKwargs", {}) for fn in vars(mod.GlobalPlugin).values())
      and sum(1 for fn in vars(mod.GlobalPlugin).values() if hasattr(fn, "__scriptKwargs")) == 6)

# ---------------------------------------------------------------- old 1.1.1 copy under the misspelled name
legacy = addonHandler.make("keyboardShortcutsAutoconpletePro")
other = addonHandler.make("someOtherAddon")
addonHandler.installed[:] = [other, legacy]
gui.message.answer["confirm"] = gui.message.ReturnCode.OK
reset(FakeEdit(""))
mod._offer_legacy_removal()
check("old 1.1.1 copy found and removed after the user agrees",
      legacy.removed and not other.removed and "The older copy will be removed when NVDA restarts" in ui.messages,
      ui.messages)
calls_before = len(gui.message.calls)
mod._offer_legacy_removal()
check("not offered again once removal is pending", len(gui.message.calls) == calls_before)
legacy2 = addonHandler.make("keyboardShortcutsAutoconpletePro")
addonHandler.installed[:] = [legacy2]
gui.message.answer["confirm"] = gui.message.ReturnCode.CANCEL
mod._offer_legacy_removal()
check("old copy kept when the user says Cancel", not legacy2.removed)
addonHandler.installed[:] = []
calls_before = len(gui.message.calls)
mod._offer_legacy_removal()
check("no question when no old copy is installed", len(gui.message.calls) == calls_before)
wx.later.clear()
mod.GlobalPlugin()
check("plugin start schedules the old-copy check after a delay",
      any(fn is mod._offer_legacy_removal and ms == mod.LEGACY_CHECK_DELAY_MS for ms, fn, _a in wx.later))
wx.later.clear()

# ---------------------------------------------------------------- secure screens
globalVars.appArgs.secure = True
secure_mod = load_plugin()
check("secure screens: plugin replaced by an empty one", secure_mod.GlobalPlugin is globalPluginHandler.GlobalPlugin)
globalVars.appArgs.secure = False

errors = [m for level, m in log.records if level in ("error", "exception")]
print()
failed = [n for n, ok in results if not ok]
print(f"{len(results) - len(failed)}/{len(results)} passed")
print("logged errors (expected from the failure tests):", errors)
sys.exit(1 if failed else 0)
