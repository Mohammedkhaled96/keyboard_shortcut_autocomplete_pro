state = {"focus": None, "clip": "", "get_error": None, "copy_fails": False}


def getFocusObject():
    return state["focus"]


def getClipData():
    if state["get_error"] is not None:
        raise state["get_error"]
    return state["clip"]


def copyToClip(text, notify=False):
    if not isinstance(text, str) or not text or state["copy_fails"]:
        return False
    state["clip"] = text
    return True
