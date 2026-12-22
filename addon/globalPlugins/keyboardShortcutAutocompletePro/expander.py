"""Finding the shortcut at the caret and replacing it with its expansion.

Text is replaced by selecting it and pasting the new text with Control+V, which works in
editors, browsers and word processors alike. The previous clipboard text is put back afterwards.
"""
import re
import time

import api
import keyboardHandler
import textInfos
import wx
from logHandler import log

# Windows error code for "Element not found", raised when the clipboard has no text.
ERROR_NOT_FOUND = 1168

# Some applications, such as browsers, apply a new selection a moment after NVDA sets it.
# The selection is checked up to SELECTION_CHECKS times, SELECTION_CHECK_INTERVAL seconds apart.
SELECTION_CHECKS = 10
SELECTION_CHECK_INTERVAL = 0.01

# The previous clipboard text is put back once the pasted text has appeared,
# checked every CLIPBOARD_POLL_MS, and at the latest after CLIPBOARD_RESTORE_TIMEOUT_MS.
CLIPBOARD_FIRST_CHECK_MS = 200
CLIPBOARD_POLL_MS = 100
CLIPBOARD_RESTORE_TIMEOUT_MS = 2000

# The word at the caret is read this many characters at a time, doubling each time.
WORD_READ_STEP = 12

# Control+V is sent by virtual-key codes. Building it from the name "control+v" fails while
# the keyboard layout has no Latin "v", such as Arabic or Russian.
VK_CONTROL = 0x11
VK_V = 0x56


# ---------------------------------------------------------------- clipboard and keys

def _get_clipboard_text():
    """Return the clipboard text, or None when the clipboard has no text."""
    try:
        return api.getClipData()
    except OSError as error:
        # Windows reports ERROR_NOT_FOUND when Unicode text is unavailable.
        if getattr(error, "winerror", None) != ERROR_NOT_FOUND:
            raise
        return None


def _restore_clipboard(obj, pasted, old_clip, waited=0):
    """Put the previous clipboard text back once the paste has landed.

    Restoring too early would make a slow application paste the old text instead.
    The clipboard is left alone if something else was copied in the meantime.
    """
    if not old_clip:
        return
    if waited < CLIPBOARD_RESTORE_TIMEOUT_MS and not _paste_landed(obj, pasted):
        wx.CallLater(CLIPBOARD_POLL_MS, _restore_clipboard, obj, pasted, old_clip, waited + CLIPBOARD_POLL_MS)
        return
    try:
        current = _get_clipboard_text()
    except OSError:
        log.debugWarning("Could not read the clipboard before restoring it", exc_info=True)
        return
    if current == pasted:
        api.copyToClip(old_clip)


def _paste(obj, text, old_clip, key=None, count=0):
    """Put `text` on the clipboard, press `key` `count` times, then paste with Control+V.

    The clipboard is set first: if that fails, no key has been pressed. The previous
    clipboard text `old_clip` is put back once the paste has landed. Returns True on success.
    """
    if api.copyToClip(text) is False:
        return False
    try:
        for _i in range(count):
            keyboardHandler.KeyboardInputGesture.fromName(key).send()
        keyboardHandler.KeyboardInputGesture([(VK_CONTROL, False)], VK_V, 0, False).send()
    except Exception:
        # Nothing was pasted, so put the previous clipboard text back at once.
        if old_clip:
            api.copyToClip(old_clip)
        raise
    wx.CallLater(CLIPBOARD_FIRST_CHECK_MS, _restore_clipboard, obj, text, old_clip, CLIPBOARD_FIRST_CHECK_MS)
    return True


# ---------------------------------------------------------------- reading text around the caret

def _normalize_newlines(text):
    """Treat \\r\\n, \\r and \\n alike: editors store line breaks differently."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _move(info, count, endpoint=None):
    """Move a TextInfo, or one of its ends, by `count` characters. Returns how far it moved."""
    return info.move(textInfos.UNIT_CHARACTER, count, endPoint=endpoint)


def caret_info(obj):
    """Return a collapsed TextInfo at the caret, or None if the control has no caret text."""
    try:
        return obj.makeTextInfo(textInfos.POSITION_CARET)
    except Exception:
        log.debugWarning("Control does not expose text at the caret", exc_info=True)
        return None


def has_text_at_caret(caret):
    """True if the control reports any text right before or after the caret."""
    probe = caret.copy()
    _move(probe, -1, "start")
    _move(probe, 1, "end")
    return bool(probe.text)


def text_before_caret(caret, text):
    """Return a TextInfo covering `text` right before the caret, or None if it is not there."""
    wanted = _normalize_newlines(text)
    # A line break may take one or two characters (\n or \r\n) in the control.
    for length in sorted({len(text), len(wanted), len(wanted) + wanted.count("\n")}):
        target = caret.copy()
        if abs(_move(target, -length, "start")) == length and _normalize_newlines(target.text) == wanted:
            return target
    return None


def _paste_landed(obj, pasted):
    """True when `pasted` is right before the caret, or when this cannot be checked."""
    caret = caret_info(obj)
    if caret is None:
        return True
    try:
        return text_before_caret(caret, pasted) is not None
    except Exception:
        log.debugWarning("Could not check the pasted text", exc_info=True)
        return True


def _value(obj):
    try:
        return obj.value or ""
    except Exception:
        return ""


def _word_range(caret):
    """Return a TextInfo covering the whole word around the caret, or None.

    A word is a run of non-space characters, so it may start before the caret and end after it.
    """
    parts = []
    for endpoint, direction, pattern in (("start", -1, r"\S+\Z"), ("end", 1, r"^\S+")):
        span = caret.copy()
        step = WORD_READ_STEP
        while True:
            moved = _move(span, direction * step, endpoint)
            text = span.text or ""
            match = re.search(pattern, text)
            if not moved or not match or match.group() != text:
                break
            step *= 2
        parts.append(match.group() if match else "")
    before, after = parts
    if not before and not after:
        return None
    target = caret.copy()
    if before:
        _move(target, -len(before), "start")
    if after:
        _move(target, len(after), "end")
    return target if target.text == before + after else None


def _find_word(obj):
    """Find the word at the caret.

    Returns (word, target). target is the TextInfo covering the word, or None when the control
    does not expose text around its caret: the word then comes from the end of the control's value.
    """
    caret = caret_info(obj)
    if caret is not None:
        try:
            target = _word_range(caret)
            if target is not None:
                return target.text, target
            if has_text_at_caret(caret):
                # There is text at the caret, but the caret is not in a word.
                return None, None
        except Exception:
            log.debugWarning("Could not read the word at the caret", exc_info=True)
    match = re.search(r"\S+$", _value(obj))
    return (match.group(), None) if match else (None, None)


# ---------------------------------------------------------------- matching shortcuts

def _starts_word(span):
    """True if the range starts at the beginning of the text or right after whitespace."""
    probe = span.copy()
    return not _move(probe, -1, "start") or probe.text[:1].isspace()


def _ends_word(span):
    """True if the range ends at the end of the text or right before whitespace."""
    probe = span.copy()
    return not _move(probe, 1, "end") or probe.text[-1:].isspace()


def _word_offsets(shortcut, word):
    """Offsets where `word` is a whole word of `shortcut`, last one first."""
    offsets = []
    start = shortcut.find(word)
    while start != -1:
        end = start + len(word)
        if (start == 0 or shortcut[start - 1].isspace()) and (end == len(shortcut) or shortcut[end].isspace()):
            offsets.append(start)
        start = shortcut.find(word, start + 1)
    return offsets[::-1]


def _span_holding(target, shortcut, word):
    """Return a TextInfo covering `shortcut` as whole words around `target` (which holds `word`), or None."""
    for offset in _word_offsets(shortcut, word):
        after = len(shortcut) - offset - len(word)
        try:
            span = target.copy()
            if offset and abs(_move(span, -offset, "start")) != offset:
                continue
            if after and _move(span, after, "end") != after:
                continue
            if span.text == shortcut and _starts_word(span) and _ends_word(span):
                return span
        except Exception:
            log.debugWarning("Could not check a shortcut that contains spaces", exc_info=True)
    return None


def _value_ends_with(obj, shortcut):
    """True if the control's value ends with `shortcut` as whole words."""
    value = _value(obj)
    before = value[:-len(shortcut)]
    return value.endswith(shortcut) and (not before or before[-1].isspace())


def _match_shortcut(obj, word, target, shortcuts):
    """Return (shortcut, target) for the longest shortcut that contains the word at the caret.

    Shortcuts may contain spaces, such as "السلام عليكم": they match when the text around
    the word completes them, so the caret may be in any of their words.
    Returns (None, target) when nothing matches.
    """
    candidates = [
        shortcut for shortcut, expansion in shortcuts.items()
        if expansion and (shortcut == word or (len(shortcut) > len(word) and _word_offsets(shortcut, word)))
    ]
    for shortcut in sorted(candidates, key=len, reverse=True):
        if shortcut == word:
            return shortcut, target
        if target is None:
            # Without text at the caret, only the end of the control's value can be checked.
            if _value_ends_with(obj, shortcut):
                return shortcut, None
            continue
        span = _span_holding(target, shortcut, word)
        if span is not None:
            return shortcut, span
    return None, target


def find_shortcut(obj, shortcuts):
    """Find the shortcut at the caret.

    Returns (word, shortcut, target): the word at the caret (None if there is none), the
    matching shortcut (None if the word is not a shortcut), and the TextInfo covering the
    shortcut (None when the control does not expose text at the caret).
    """
    word, target = _find_word(obj)
    if not word:
        return None, None, None
    shortcut, target = _match_shortcut(obj, word, target, shortcuts)
    return word, shortcut, target


# ---------------------------------------------------------------- replacing text

def _selected_text(obj):
    try:
        return _normalize_newlines(obj.makeTextInfo(textInfos.POSITION_SELECTION).text)
    except Exception:
        return None


def _nothing_selected(obj):
    try:
        return obj.makeTextInfo(textInfos.POSITION_SELECTION).isCollapsed
    except Exception:
        # The control cannot report a selection, so selecting did not change anything.
        return True


def _caret_at_end(obj, target):
    try:
        return obj.makeTextInfo(textInfos.POSITION_CARET).compareEndPoints(target, "endToEnd") == 0
    except Exception:
        return False


def _wait_for_selection(obj, expected):
    """Return True as soon as the control reports `expected` as selected, False if it never does.

    Most controls apply a selection at once, so this usually returns without waiting.
    """
    for _attempt in range(SELECTION_CHECKS):
        if _selected_text(obj) == expected:
            return True
        time.sleep(SELECTION_CHECK_INTERVAL)
    return False


def replace_range(obj, target, expected, replacement):
    """Select `target`, check that it holds `expected`, then paste `replacement` over it.

    If the control cannot select text but the caret is still right after `expected`,
    Backspace is used instead. Returns True on success.
    """
    expected = _normalize_newlines(expected)
    if _normalize_newlines(target.text) != expected:
        return False
    old_clip = _get_clipboard_text()
    try:
        target.updateSelection()
        selected = _wait_for_selection(obj, expected)
    except (NotImplementedError, RuntimeError):
        log.debugWarning("Control cannot select text", exc_info=True)
        selected = False
    if selected:
        return _paste(obj, replacement, old_clip)
    if _nothing_selected(obj) and _caret_at_end(obj, target):
        # Selection is not supported here, but the caret is right after the text,
        # so deleting it with Backspace is safe.
        return _paste(obj, replacement, old_clip, "backspace", len(expected))
    return False


def expand(obj, shortcut, expansion, target):
    """Replace the shortcut with its expansion. Returns True on success."""
    try:
        if target is None:
            # Controls without caret text: delete the shortcut with Backspace, then paste.
            return _paste(obj, expansion, _get_clipboard_text(), "backspace", len(shortcut))
        return replace_range(obj, target, shortcut, expansion)
    except Exception:
        log.exception("Error selecting or expanding shortcut")
        return False


def undo_with_keys(obj, shortcut, expansion):
    """Undo in controls without caret text: select the expansion with Shift+Left, then paste the shortcut."""
    count = len(_normalize_newlines(expansion))
    return _paste(obj, shortcut, _get_clipboard_text(), "shift+leftArrow", count)
