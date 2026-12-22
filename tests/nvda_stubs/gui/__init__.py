import types

calls = []
mainFrame = types.SimpleNamespace(
    prePopup=lambda: calls.append("prePopup"),
    postPopup=lambda: calls.append("postPopup"),
)


def messageBox(message, caption="", style=0, parent=None):
    calls.append(("messageBox", message))
    return 2  # wx.YES
