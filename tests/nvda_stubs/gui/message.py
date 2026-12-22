import enum

calls = []


class ReturnCode(enum.IntEnum):
    OK = 5100
    CANCEL = 5101


answer = {"confirm": ReturnCode.OK}


class MessageDialog:
    @classmethod
    def alert(cls, message, caption="", parent=None, *, okLabel=None):
        calls.append(("alert", message, caption))

    @classmethod
    def confirm(cls, message, caption="", parent=None, *, okLabel=None, cancelLabel=None):
        calls.append(("confirm", message, okLabel))
        return answer["confirm"]


def displayDialogAsModal(dialog):
    """Like NVDA: prePopup and postPopup are only called for a dialog without a parent."""
    import gui

    calls.append(("displayDialogAsModal", type(dialog).__name__))
    has_parent = bool(dialog.GetParent())
    if not has_parent:
        gui.mainFrame.prePopup()
    try:
        return dialog.ShowModal()
    finally:
        if not has_parent:
            gui.mainFrame.postPopup()
