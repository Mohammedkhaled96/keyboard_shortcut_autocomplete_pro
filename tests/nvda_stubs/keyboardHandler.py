"""Stand-in for NVDA's keyboardHandler: gestures are sent to the focused fake edit field.

Like NVDA, fromName looks up single letters in the keyboard layout of the focused
application, so a letter the layout does not have raises LookupError.
"""
import api

sent = []
# Letters the current keyboard layout can type. Tests set it to "" for a layout such as Arabic.
layout = {"letters": "abcdefghijklmnopqrstuvwxyz"}

VK_SHIFT, VK_CONTROL = 0x10, 0x11
_NAMED_KEYS = {
    "backspace": (0x08, False),
    "leftarrow": (0x25, True),
    "shift": (VK_SHIFT, False),
    "control": (VK_CONTROL, False),
}
_KEY_NAMES = {0x08: "backspace", 0x25: "leftArrow"}
_MODIFIER_NAMES = {VK_CONTROL: "control", VK_SHIFT: "shift"}


class KeyboardInputGesture:
    def __init__(self, modifiers, vkCode, scanCode, isExtended):
        self.modifiers = set(modifiers)
        self.vkCode = vkCode
        self.scanCode = scanCode
        self.isExtended = isExtended

    @classmethod
    def fromName(cls, name):
        keys = []
        for key in name.split("+"):
            if len(key) == 1:
                if key.lower() not in layout["letters"]:
                    raise LookupError(key)  # as winUser.VkKeyScanEx does
                keys.append((ord(key.upper()), False))
            else:
                keys.append(_NAMED_KEYS[key.lower()])
        vk, extended = keys[-1]
        return cls(keys[:-1], vk, 0, extended)

    @property
    def name(self):
        modifiers = [_MODIFIER_NAMES[vk] for vk in (VK_CONTROL, VK_SHIFT) if (vk, False) in self.modifiers]
        key = _KEY_NAMES.get(self.vkCode) or chr(self.vkCode).lower()
        return "+".join(modifiers + [key])

    def send(self):
        sent.append(self.name)
        api.state["focus"].press(self.name)
