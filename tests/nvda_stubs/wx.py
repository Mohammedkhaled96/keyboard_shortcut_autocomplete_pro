"""Stand-in for wxPython: timers, and just enough of the controls used by the add-on's dialogs."""

ID_OK, ID_CANCEL, ID_CLOSE = 5100, 5101, 5104
YES, NO, OK, CANCEL = 2, 8, 4, 16
WXK_F2, WXK_DELETE = 341, 127

# Distinct event types, so a control can hold one handler per event.
EVT_BUTTON = "EVT_BUTTON"
EVT_TEXT = "EVT_TEXT"
EVT_KEY_DOWN = "EVT_KEY_DOWN"
EVT_LIST_ITEM_ACTIVATED = "EVT_LIST_ITEM_ACTIVATED"
EVT_LIST_ITEM_SELECTED = "EVT_LIST_ITEM_SELECTED"

# A Windows list view does not always give back the full text of a long item.
LIST_TEXT_LIMIT = 259

later = []
tick_hooks = []
_top_windows = []


def CallLater(ms, function, *args):
    later.append((ms, function, args))


def CallAfter(function, *args):
    function(*args)


def run_later():
    """Run pending timers in order; each timer is one 'tick' of time passing."""
    while later:
        for hook in list(tick_hooks):
            hook()
        _ms, function, args = later.pop(0)
        function(*args)


def GetTopLevelWindows():
    return list(_top_windows)


class _Control:
    """Accepts any constructor arguments. Layout, colour and focus calls do nothing."""

    def __init__(self, parent=None, id=None, label="", value="", **kwargs):
        self.parent = parent
        self.label = label
        self.value = value
        self.enabled = True
        self.handlers = {}

    def __getattr__(self, name):
        return lambda *args, **kwargs: None

    def Bind(self, event, handler, *args, **kwargs):
        self.handlers[event] = handler

    def GetParent(self):
        return self.parent

    def SetLabel(self, label):
        self.label = label

    def GetLabel(self):
        return self.label

    def Enable(self, enable=True):
        self.enabled = enable

    def GetValue(self):
        return self.value

    def SetValue(self, value):
        self.value = value


class Panel(_Control):
    pass


class BoxSizer(_Control):
    pass


class StaticText(_Control):
    pass


class Button(_Control):
    pass


class TextCtrl(_Control):
    pass


class ListCtrl(_Control):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rows = []
        self.selected = -1
        self.focused = -1

    def DeleteAllItems(self):
        self.rows = []
        self.selected = self.focused = -1

    def InsertItem(self, index, text):
        self.rows.insert(index, [text, ""])
        return index

    def SetItem(self, index, column, text):
        self.rows[index][column] = text

    def GetItemCount(self):
        return len(self.rows)

    def GetItemText(self, index, column=0):
        return self.rows[index][column][:LIST_TEXT_LIMIT]

    def Select(self, index, on=True):
        self.selected = index if on else -1

    def Focus(self, index):
        self.focused = index

    def GetFirstSelected(self):
        return self.selected


class Dialog(_Control):
    """ShowModal returns `modal_result`, which tests can set on the class or the instance."""

    modal_result = ID_OK

    def __init__(self, parent=None, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        _top_windows.append(self)

    def ShowModal(self):
        return self.modal_result

    def Destroy(self):
        if self in _top_windows:
            _top_windows.remove(self)


class FileDialog(Dialog):
    path = ""

    def GetPath(self):
        return self.path


class SingleChoiceDialog(Dialog):
    def __init__(self, parent, message, caption, choices, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.choices = choices
        self.selection = 0

    def GetStringSelection(self):
        return self.choices[self.selection]


class SystemSettings:
    @staticmethod
    def GetColour(colour):
        return None


def __getattr__(name):
    # Style flags, sizes and colours are not needed by the tests.
    return 0
