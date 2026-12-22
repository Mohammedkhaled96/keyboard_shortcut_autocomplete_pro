"""Keyboard Shortcut Autocomplete Pro: type a shortcut, press NVDA+E, and it becomes the full text.

The add-on is split into:
- data: the saved shortcuts
- expander: finding the shortcut at the caret and replacing it
- dialogs: the shortcuts manager and message boxes
"""
import addonHandler
import api
import globalPluginHandler
import globalVars
import gui
import queueHandler
import speech
import ui
import wx
from logHandler import log
from scriptHandler import script

from . import expander
from .data import ShortcutData
from .dialogs import ShortcutManagerDialog, announce_state, confirm, is_nvda_object, run_modal, speak_after_close

# Commands appear under this category in NVDA's Input Gestures dialog.
SCRIPT_CATEGORY = "Keyboard Shortcut Autocomplete Pro"

# Live hints are spoken in these standard Windows edit controls.
HINT_WINDOW_CLASSES = ("Edit", "RichEdit20", "RichEdit50W")
HINT_MAX_LENGTH = 50

# Version 1.1.1 was published under this misspelled add-on name. NVDA treats it as a
# different add-on, so installing a newer version leaves it in place next to this one.
LEGACY_ADDON_NAME = "keyboardShortcutsAutoconpletePro"
LEGACY_CHECK_DELAY_MS = 3000


def _disable_in_secure_mode(cls):
    """Load an empty plugin on secure screens (sign-in, UAC) so no dialogs or files are exposed there."""
    if globalVars.appArgs.secure:
        return globalPluginHandler.GlobalPlugin
    return cls


def _find_legacy_addon():
    """Return the installed 1.1.1 copy under the old name, unless it is already being removed."""
    try:
        for addon in addonHandler.getAvailableAddons():
            if addon.name == LEGACY_ADDON_NAME and not addon.isPendingRemove:
                return addon
    except Exception:
        log.debugWarning("Could not list installed add-ons", exc_info=True)
    return None


def _offer_legacy_removal():
    """Offer to remove the old copy, which also uses NVDA+E."""
    addon = _find_legacy_addon()
    if addon is None:
        return
    if confirm(
        f"An older copy of Keyboard Shortcut Autocomplete Pro (version {addon.version}) "
        "is also installed under a different add-on name, and it uses the same keys. "
        "Remove the older copy? Your shortcuts are kept. The removal finishes when NVDA restarts.",
        "Keyboard Shortcut Autocomplete Pro",
        "&Remove older copy",
    ):
        addon.requestRemove()
        ui.message("The older copy will be removed when NVDA restarts")


def _open_manager():
    """Return the shortcuts manager if it is open, else None."""
    return next((window for window in wx.GetTopLevelWindows() if isinstance(window, ShortcutManagerDialog)), None)


def _running_plugin():
    return next((plugin for plugin in globalPluginHandler.runningPlugins if isinstance(plugin, GlobalPlugin)), None)


def _shortcut_at_caret(obj, shortcuts):
    """Return (shortcut, target) at the caret. When there is none, say why and return (None, target)."""
    word, shortcut, target = expander.find_shortcut(obj, shortcuts)
    if not word:
        ui.message("No word at cursor")
    elif not shortcut:
        ui.message(f"'{word}' is not a shortcut")
    return shortcut, target


@_disable_in_secure_mode
class GlobalPlugin(globalPluginHandler.GlobalPlugin):

    scriptCategory = SCRIPT_CATEGORY

    def __init__(self):
        super().__init__()
        self.shortcut_data = ShortcutData()
        self.last_expanded = None
        log.info("Keyboard Shortcut Autocomplete Professional loaded")
        wx.CallLater(LEGACY_CHECK_DELAY_MS, _offer_legacy_removal)

    @script(
        description="Expand the typed shortcut",
        gesture="kb:nvda+e"
    )
    def script_expandShortcut(self, gesture):
        if not self.shortcut_data.is_enabled():
            ui.message("Keyboard shortcuts are disabled")
            return
        try:
            focus = api.getFocusObject()
            if not focus:
                ui.message("No focused control")
                return
            shortcuts = self.shortcut_data.get_all()
            shortcut, target = _shortcut_at_caret(focus, shortcuts)
            if not shortcut:
                return
            expansion = shortcuts[shortcut]
            if expander.expand(focus, shortcut, expansion, target):
                self.last_expanded = (shortcut, expansion)
                speech.speakText(expansion)
            else:
                ui.message("Failed to expand shortcut")
        except Exception:
            log.error("Error in expandShortcut", exc_info=True)
            ui.message("Error expanding shortcut")

    @script(
        description="Open keyboard shortcuts manager",
        gesture="kb:nvda+shift+k"
    )
    def script_openManager(self, gesture):
        def show_dialog():
            try:
                manager = _open_manager()
                if manager is not None:
                    manager.Raise()
                    manager.SetFocus()
                else:
                    run_modal(ShortcutManagerDialog(gui.mainFrame, self.shortcut_data))
            except Exception:
                log.error("Error opening manager", exc_info=True)
                ui.message("Error opening shortcuts manager")

        wx.CallAfter(show_dialog)

    @script(
        description="Enable or disable keyboard shortcuts",
        gesture="kb:nvda+alt+shift+k"
    )
    def script_toggleEnabled(self, gesture):
        announce_state(self.shortcut_data.toggle_enabled())
        manager = _open_manager()
        if manager is not None:
            manager.update_state()

    @script(
        description="Undo last expansion",
        gesture="kb:nvda+shift+e"
    )
    def script_undoExpansion(self, gesture):
        if not self.last_expanded:
            ui.message("Nothing to undo")
            return
        shortcut, expansion = self.last_expanded
        try:
            focus = api.getFocusObject()
            caret = expander.caret_info(focus)
            if caret is not None and expander.has_text_at_caret(caret):
                # Only replace the expansion if it is really right before the cursor.
                target = expander.text_before_caret(caret, expansion)
                if target is None:
                    ui.message("The text before the cursor is not the last expansion")
                    return
                done = expander.replace_range(focus, target, expansion, shortcut)
            else:
                done = expander.undo_with_keys(focus, shortcut, expansion)
            if done:
                self.last_expanded = None
                speech.speakText(f"Restored {shortcut}")
            else:
                ui.message("Failed to undo expansion")
        except Exception:
            log.error("Error undoing expansion", exc_info=True)
            ui.message("Failed to undo expansion")

    @script(
        description="Show shortcut at cursor",
        gesture="kb:nvda+shift+s"
    )
    def script_showShortcut(self, gesture):
        shortcuts = self.shortcut_data.get_all()
        shortcut, _target = _shortcut_at_caret(api.getFocusObject(), shortcuts)
        if shortcut:
            ui.message(f"{shortcut} expands to: {shortcuts[shortcut]}")

    @script(
        description="List all shortcuts",
        gesture="kb:nvda+shift+l"
    )
    def script_listShortcuts(self, gesture):
        shortcuts = self.shortcut_data.get_all()
        if not shortcuts:
            ui.message("No shortcuts defined")
            return

        def show_list():
            items = [f"{shortcut}: {expansion}" for shortcut, expansion in sorted(shortcuts.items())]
            dialog = wx.SingleChoiceDialog(
                gui.mainFrame, "Select a shortcut to hear its expansion:", "Shortcuts List", items
            )
            run_modal(dialog, on_ok=lambda d: speak_after_close(d.GetStringSelection()))

        wx.CallAfter(show_list)

    def chooseNVDAObjectOverlayClasses(self, obj, clsList):
        # Some objects, such as the secure desktop shown with UAC prompts, have no window class.
        # NVDA's own windows, such as this add-on's dialogs, get no hints.
        if getattr(obj, "windowClassName", None) in HINT_WINDOW_CLASSES and not is_nvda_object(obj):
            clsList.insert(0, EnhancedEditField)

    def terminate(self):
        log.info("Keyboard Shortcut Autocomplete Professional terminated")
        super().terminate()


class EnhancedEditField:
    """Live hints: announce when the text at the caret is a shortcut."""

    def event_valueChange(self):
        try:
            plugin = _running_plugin()
            if plugin is not None and plugin.shortcut_data.is_enabled():
                shortcuts = plugin.shortcut_data.get_all()
                _word, shortcut, _target = expander.find_shortcut(self, shortcuts)
                if shortcut:
                    expansion = shortcuts[shortcut]
                    if len(expansion) > HINT_MAX_LENGTH:
                        expansion = expansion[:HINT_MAX_LENGTH] + "..."
                    queueHandler.queueFunction(
                        queueHandler.eventQueue, ui.message, f"Press NVDA+E to expand to: {expansion}"
                    )
        except Exception:
            log.debugWarning("Live hint failed", exc_info=True)
        super().event_valueChange()
