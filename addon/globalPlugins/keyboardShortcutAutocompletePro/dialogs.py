"""The shortcuts manager, the dialog for adding or editing a shortcut, and message boxes."""
import api
import globalVars
import gui
import ui
import wx
from logHandler import log

from .data import read_import_file

try:
    # NVDA 2025.1 and later: the current message dialog API.
    from gui.message import MessageDialog, ReturnCode
except ImportError:
    MessageDialog = ReturnCode = None

try:
    # Replaces the deprecated gui.runScriptModalDialog in current NVDA versions.
    from gui.message import displayDialogAsModal
except ImportError:
    displayDialogAsModal = None

JSON_WILDCARD = "JSON files (*.json)|*.json"
# How often, and for how long, to wait for focus to leave a closed dialog before speaking.
FOCUS_CHECK_MS = 50
FOCUS_RETURN_TIMEOUT_MS = 1000


def alert(message, caption, parent=None):
    """Show a message with an OK button."""
    if MessageDialog is not None:
        MessageDialog.alert(message, caption, parent)
    else:
        gui.messageBox(message, caption, wx.OK | wx.ICON_WARNING, parent)


def confirm(message, caption, ok_label, parent=None):
    """Ask the user to confirm an action. Returns True if they accept."""
    if MessageDialog is not None:
        return MessageDialog.confirm(message, caption, parent, okLabel=ok_label) == ReturnCode.OK
    return gui.messageBox(message, caption, wx.YES_NO | wx.ICON_QUESTION, parent) == wx.YES


def run_modal(dialog, on_ok=None):
    """Show a dialog modally on the GUI thread, call on_ok(dialog) if accepted, then destroy it.

    Must run on the GUI thread, so call it through wx.CallAfter from scripts. The dialog's parent
    should be gui.mainFrame. prePopup and postPopup are what send focus back to the user's window
    when the dialog closes, and NVDA's displayDialogAsModal only calls them for a dialog without
    a parent, so they are called here.
    """
    try:
        gui.mainFrame.prePopup()
        try:
            if displayDialogAsModal is not None:
                result = displayDialogAsModal(dialog)
            else:
                result = dialog.ShowModal()
        finally:
            gui.mainFrame.postPopup()
        if result == wx.ID_OK and on_ok is not None:
            on_ok(dialog)
    finally:
        dialog.Destroy()


def is_nvda_object(obj):
    """Whether obj belongs to NVDA itself, such as this add-on's own dialogs."""
    return getattr(obj, "processID", None) == globalVars.appPid


def speak_after_close(text, waited=0):
    """Speak text once focus has left NVDA's own windows after a dialog closes.

    NVDA cancels speech when focus goes back to the user's window, which would cut off a
    message spoken while the dialog is closing.
    """
    if is_nvda_object(api.getFocusObject()) and waited < FOCUS_RETURN_TIMEOUT_MS:
        wx.CallLater(FOCUS_CHECK_MS, speak_after_close, text, waited + FOCUS_CHECK_MS)
    else:
        ui.message(text)


def announce_state(enabled):
    """Say whether shortcuts are now enabled."""
    ui.message("Keyboard shortcuts enabled" if enabled else "Keyboard shortcuts disabled")


class ShortcutManagerDialog(wx.Dialog):
    """Lists the shortcuts, with buttons to add, edit, delete, import and export them.

    Every change is saved at once, so the dialog only needs a Close button.
    """

    def __init__(self, parent, shortcut_data):
        super().__init__(parent, title="Keyboard Shortcuts Manager", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.shortcut_data = shortcut_data
        # The shortcuts shown in the list, in list order.
        self.visible = []
        self.SetSize((700, 500))
        self._init_ui()
        self.Centre()

    def _init_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        header_panel = wx.Panel(self)
        header_sizer = wx.BoxSizer(wx.HORIZONTAL)
        status_label, toggle_label = self._state_labels()
        self.status_text = wx.StaticText(header_panel, label=status_label)
        header_sizer.Add(self.status_text, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)
        header_sizer.AddStretchSpacer()
        self.toggle_btn = self._add_button(header_panel, header_sizer, toggle_label, self.on_toggle)
        header_panel.SetSizer(header_sizer)
        main_sizer.Add(header_panel, 0, wx.EXPAND | wx.ALL, 10)

        search_panel = wx.Panel(self)
        search_sizer = wx.BoxSizer(wx.HORIZONTAL)
        search_sizer.Add(wx.StaticText(search_panel, label="&Search:"), 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)
        self.search_ctrl = wx.TextCtrl(search_panel)
        self.search_ctrl.Bind(wx.EVT_TEXT, self.on_search)
        search_sizer.Add(self.search_ctrl, 1, wx.ALL | wx.EXPAND, 5)
        search_panel.SetSizer(search_sizer)
        main_sizer.Add(search_panel, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)

        self.listCtrl = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL | wx.LC_HRULES | wx.LC_VRULES)
        self.listCtrl.InsertColumn(0, "Shortcut", width=200)
        self.listCtrl.InsertColumn(1, "Expands to", width=450)
        self.listCtrl.Bind(wx.EVT_KEY_DOWN, self.on_key_down)
        self.listCtrl.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.on_edit)
        self.listCtrl.Bind(wx.EVT_LIST_ITEM_SELECTED, self.on_selection_changed)
        main_sizer.Add(self.listCtrl, 1, wx.EXPAND | wx.ALL, 10)

        button_panel = wx.Panel(self)
        button_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self._add_button(button_panel, button_sizer, "&Add", self.on_add)
        self.edit_btn = self._add_button(button_panel, button_sizer, "&Edit", self.on_edit)
        self.delete_btn = self._add_button(button_panel, button_sizer, "&Delete", self.on_delete)
        button_sizer.AddStretchSpacer()
        self._add_button(button_panel, button_sizer, "&Import...", self.on_import)
        self._add_button(button_panel, button_sizer, "E&xport...", self.on_export)
        button_panel.SetSizer(button_sizer)
        main_sizer.Add(button_panel, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)

        main_sizer.Add(wx.Button(self, wx.ID_CLOSE), 0, wx.ALIGN_CENTER | wx.ALL, 10)
        # The Close button, Escape and the title bar close button all close the dialog.
        self.SetEscapeId(wx.ID_CLOSE)
        self.SetSizer(main_sizer)

        self.refresh_list()
        self.listCtrl.SetFocus()

    @staticmethod
    def _add_button(parent, sizer, label, handler):
        button = wx.Button(parent, label=label)
        button.Bind(wx.EVT_BUTTON, handler)
        sizer.Add(button, 0, wx.ALL, 5)
        return button

    def _state_labels(self):
        """Return the status text and the toggle button label for the current state."""
        if self.shortcut_data.is_enabled():
            return "Status: Enabled", "Disa&ble"
        return "Status: Disabled", "Ena&ble"

    def update_state(self):
        """Show whether shortcuts are enabled. Also called when they are toggled with NVDA+Alt+Shift+K."""
        status_label, toggle_label = self._state_labels()
        self.status_text.SetLabel(status_label)
        self.toggle_btn.SetLabel(toggle_label)

    def refresh_list(self, shortcut=None, row=0):
        """Show the shortcuts that match the search text.

        Selects `shortcut` if it is shown, otherwise row number `row` (or the last row).
        """
        search = self.search_ctrl.GetValue().lower()
        items = sorted(self.shortcut_data.get_all().items(), key=lambda item: item[0].lower())
        if search:
            items = [item for item in items if search in item[0].lower() or search in item[1].lower()]
        self.visible = [name for name, _expansion in items]
        self.listCtrl.DeleteAllItems()
        for index, (name, expansion) in enumerate(items):
            self.listCtrl.InsertItem(index, name)
            self.listCtrl.SetItem(index, 1, expansion)
        if self.visible:
            if shortcut in self.visible:
                row = self.visible.index(shortcut)
            row = max(0, min(row, len(self.visible) - 1))
            self.listCtrl.Select(row)
            self.listCtrl.Focus(row)
            self.listCtrl.EnsureVisible(row)
        self.update_button_states()

    def selected_shortcut(self):
        """Return the selected shortcut, or None."""
        row = self.listCtrl.GetFirstSelected()
        return self.visible[row] if 0 <= row < len(self.visible) else None

    def update_button_states(self):
        has_selection = self.selected_shortcut() is not None
        self.edit_btn.Enable(has_selection)
        self.delete_btn.Enable(has_selection)

    def on_selection_changed(self, event):
        self.update_button_states()
        event.Skip()

    def on_toggle(self, event):
        announce_state(self.shortcut_data.toggle_enabled())
        self.update_state()

    def on_search(self, event):
        self.refresh_list()

    def on_key_down(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_F2:
            self.on_edit(None)
        elif key == wx.WXK_DELETE:
            self.on_delete(None)
        elif key == ord("A") and event.ControlDown():
            self.on_add(None)
        else:
            event.Skip()

    def on_add(self, event):
        self._edit_shortcut("Add Shortcut")

    def on_edit(self, event):
        shortcut = self.selected_shortcut()
        if shortcut is not None:
            self._edit_shortcut("Edit Shortcut", shortcut)

    def _edit_shortcut(self, title, old=None):
        """Ask for a shortcut and its expansion, then save them. `old` is the shortcut being edited."""
        dialog = ShortcutEntryDialog(self, title, self.shortcut_data, old)
        try:
            if dialog.ShowModal() != wx.ID_OK:
                return
            shortcut, expansion = dialog.values
        finally:
            dialog.Destroy()
        self.shortcut_data.add(shortcut, expansion, replacing=old)
        self.refresh_list(shortcut=shortcut)
        ui.message(f"Shortcut '{shortcut}' added" if old is None else "Shortcut updated")

    def on_delete(self, event):
        shortcut = self.selected_shortcut()
        if shortcut is None:
            return
        if confirm(f"Are you sure you want to delete the shortcut '{shortcut}'?", "Confirm Delete", "&Delete", self):
            row = self.listCtrl.GetFirstSelected()
            self.shortcut_data.remove(shortcut)
            self.refresh_list(row=row)
            ui.message(f"Shortcut '{shortcut}' deleted")

    def _choose_file(self, title, style):
        """Ask for a JSON file. Returns its path, or None if the user cancels."""
        dialog = wx.FileDialog(self, title, wildcard=JSON_WILDCARD, style=style)
        try:
            return dialog.GetPath() if dialog.ShowModal() == wx.ID_OK else None
        finally:
            dialog.Destroy()

    def on_import(self, event):
        path = self._choose_file("Import Shortcuts", wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        if path is None:
            return
        try:
            shortcuts = read_import_file(path)
        except Exception as error:
            log.error("Error importing shortcuts", exc_info=True)
            alert(f"Error importing shortcuts: {error}", "Import Error", self)
            return
        count = len(shortcuts)
        if confirm(f"Import {count} shortcuts? This will merge with existing shortcuts.", "Confirm Import",
                   "&Import", self):
            self.shortcut_data.import_shortcuts(shortcuts)
            self.refresh_list(shortcut=self.selected_shortcut())
            ui.message(f"Imported {count} shortcuts")

    def on_export(self, event):
        path = self._choose_file("Export Shortcuts", wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT)
        if path is None:
            return
        try:
            self.shortcut_data.export(path)
        except Exception as error:
            log.error("Error exporting shortcuts", exc_info=True)
            alert(f"Error exporting shortcuts: {error}", "Export Error", self)
            return
        ui.message("Shortcuts exported successfully")


class ShortcutEntryDialog(wx.Dialog):
    """Asks for a shortcut and its expansion. After OK, `values` holds (shortcut, expansion).

    `shortcut` is the shortcut being edited, or None to add a new one.
    """

    def __init__(self, parent, title, shortcut_data, shortcut=None):
        super().__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.shortcut_data = shortcut_data
        self.original = shortcut
        self.values = None
        # The full text comes from the saved shortcuts: the list may show long texts shortened.
        expansion = shortcut_data.get(shortcut) or ""
        self.SetSize((500, 350))

        main_sizer = wx.BoxSizer(wx.VERTICAL)
        shortcut_sizer = wx.BoxSizer(wx.HORIZONTAL)
        shortcut_sizer.Add(wx.StaticText(self, label="&Shortcut:"), 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)
        self.shortcut_text = wx.TextCtrl(self, value=shortcut or "", size=(200, -1))
        shortcut_sizer.Add(self.shortcut_text, 1, wx.ALL | wx.EXPAND, 5)
        main_sizer.Add(shortcut_sizer, 0, wx.EXPAND | wx.ALL, 10)

        main_sizer.Add(wx.StaticText(self, label="&Expands to:"), 0, wx.LEFT | wx.RIGHT, 15)
        self.expansion_text = wx.TextCtrl(self, value=expansion, style=wx.TE_MULTILINE, size=(-1, 150))
        main_sizer.Add(self.expansion_text, 1, wx.EXPAND | wx.ALL, 15)

        help_text = wx.StaticText(self, label="Tip: Use \\n for new lines, \\t for tabs")
        help_text.SetForegroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT))
        main_sizer.Add(help_text, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 15)

        main_sizer.Add(self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL), 0, wx.ALIGN_CENTER | wx.ALL, 10)
        self.SetSizer(main_sizer)
        self.Centre()

        self.shortcut_text.SetFocus()
        self.shortcut_text.SelectAll()
        self.Bind(wx.EVT_BUTTON, self.on_ok, id=wx.ID_OK)

    def on_ok(self, event):
        shortcut = self.shortcut_text.GetValue().strip()
        # Spaces and line breaks at the start or end of the expansion are part of it, so they are kept.
        expansion = self.expansion_text.GetValue()
        if not shortcut:
            self._reject("Please enter a shortcut.", "Validation Error", self.shortcut_text)
        elif not expansion.strip():
            self._reject("Please enter the expansion text.", "Validation Error", self.expansion_text)
        elif shortcut != self.original and self.shortcut_data.get(shortcut) is not None:
            message = f"Shortcut '{shortcut}' already exists."
            if self.original is None:
                message += " Use Edit to modify it."
            self._reject(message, "Duplicate Shortcut", self.shortcut_text)
        else:
            self.values = (shortcut, expansion.replace("\\n", "\n").replace("\\t", "\t"))
            event.Skip()

    def _reject(self, message, caption, field):
        """Explain what is wrong and keep the dialog open, with the typed text, on the field to fix."""
        alert(message, caption, self)
        field.SetFocus()
