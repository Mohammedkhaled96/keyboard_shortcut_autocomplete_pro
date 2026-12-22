"""The saved shortcuts: loading, saving, importing and exporting them."""
import json
import os
import shutil
import threading

import config
import globalVars
from logHandler import log

CONFIG_FILE_NAME = "keyboardShortcutsPro.json"

# Shortcuts a new user starts with.
DEFAULT_SHORTCUTS = {
    "brb": "be right back",
    "omw": "on my way",
    "ty": "thank you",
    "yw": "you're welcome",
    "pls": "please",
    "btw": "by the way",
    "fyi": "for your information",
    "asap": "as soon as possible",
    "etc": "et cetera",
    "eg": "for example",
    "ie": "that is",
    "ps": "postscript",
    "rsvp": "please respond",
    "eta": "estimated time of arrival",
    "diy": "do it yourself",
    "faq": "frequently asked questions",
    "tba": "to be announced",
    "tbd": "to be determined",
    "w/": "with",
    "w/o": "without",
    "b/c": "because",
    "b/w": "between",
    "c/o": "care of",
    "n/a": "not applicable",
    "aka": "also known as",
    "imho": "in my humble opinion",
    "imo": "in my opinion",
    "lol": "laughing out loud",
    "gtg": "got to go",
    "ttyl": "talk to you later",
    "cya": "see you",
    "np": "no problem",
    "nvm": "never mind",
    "jk": "just kidding",
    "tbh": "to be honest",
    "idk": "I don't know",
    "ikr": "I know, right?",
    "ISA": "In Shaa Allah",
    "بسملله": "بسم الله الرحمن الرحيم",
    "السلام عليكم": "السلام عليكم ورحمة الله وبركاته",
    "وعليكم": "وعليكم السلام ورحمة الله وبركاته",
    "جزاكم": "جزاكم الله خيرا",
    "بارك": "بارك الله فيك",
    "ماشاءالله": "ما شاء الله",
    "سبحانالله": "سبحان الله",
    "الحمدلله": "الحمد لله",
    "لااله": "لا إله إلا الله",
    "اللهم صل": "اللهم صل وسلم على نبينا محمد",
    "استغفرالله": "استغفر الله العظيم",
    "sa": "selamun Aleyküm",
    "as": "aleyküm selam",
    "kg": "kolay gelsin",
    "hg": "hoş geldin",
    "hb": "hoş buldum",
    "ao": "afiyet olsun",
    "kib": "kendine iyi bak",
    "tşk": "teşekkür ederim",
    "moh@": "mohammed.khaled.mahmoud1996@gmail.com",
}


def _config_file():
    """Return the shortcuts file in the configuration folder of the running NVDA copy.

    Portable copies keep their shortcuts with their own configuration. Older versions
    always used the default user folder, so a file found only there is copied over once.
    """
    config_dir = globalVars.appArgs.configPath or config.getUserDefaultConfigPath()
    config_file = os.path.join(config_dir, CONFIG_FILE_NAME)
    legacy_file = os.path.join(config.getUserDefaultConfigPath(), CONFIG_FILE_NAME)
    if (
        not os.path.exists(config_file)
        and os.path.exists(legacy_file)
        and os.path.normcase(os.path.abspath(legacy_file)) != os.path.normcase(os.path.abspath(config_file))
    ):
        try:
            shutil.copy2(legacy_file, config_file)
        except OSError:
            log.error("Could not copy shortcuts from the default NVDA configuration folder", exc_info=True)
    return config_file


def _checked(shortcuts):
    """Return `shortcuts` if it maps text to text, otherwise raise ValueError."""
    if not isinstance(shortcuts, dict) or not all(
        isinstance(shortcut, str) and isinstance(expansion, str) for shortcut, expansion in shortcuts.items()
    ):
        raise ValueError("Invalid shortcuts file")
    return shortcuts


def _read_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def _write_file(path, shortcuts, enabled):
    """Write shortcuts in the add-on's file format, used both for its settings and for exports."""
    with open(path, "w", encoding="utf-8") as file:
        json.dump({"shortcuts": shortcuts, "enabled": enabled}, file, ensure_ascii=False, indent=2)


def read_import_file(path):
    """Read shortcuts to import: a file exported by the add-on, or a plain {"shortcut": "text"} object."""
    data = _read_json(path)
    if isinstance(data, dict):
        data = data.get("shortcuts", data)
    return _checked(data)


class ShortcutData:
    """The user's shortcuts and whether expansion is enabled, saved after every change."""

    def __init__(self):
        self.shortcuts = {}
        self.enabled = True
        self._lock = threading.RLock()
        self.config_file = _config_file()
        self.load()

    def load(self):
        with self._lock:
            try:
                if os.path.exists(self.config_file):
                    data = _read_json(self.config_file)
                    self.shortcuts = _checked(data.get("shortcuts", dict(DEFAULT_SHORTCUTS)))
                    self.enabled = bool(data.get("enabled", True))
                else:
                    self.shortcuts = dict(DEFAULT_SHORTCUTS)
                    self.save()
            except Exception:
                log.error("Error loading shortcuts", exc_info=True)
                self._keep_unreadable_file()
                self.shortcuts = dict(DEFAULT_SHORTCUTS)
                self.enabled = True

    def _keep_unreadable_file(self):
        """Copy a shortcuts file that could not be read to .bak, before a save overwrites it."""
        if os.path.exists(self.config_file):
            backup = self.config_file + ".bak"
            try:
                shutil.copy2(self.config_file, backup)
                log.error(f"The unreadable shortcuts file was kept as {backup}")
            except OSError:
                log.error("Could not keep a copy of the unreadable shortcuts file", exc_info=True)

    def save(self):
        """Save the shortcuts. Returns True on success."""
        with self._lock:
            # Write to a temporary file first so a crash never leaves a half-written file.
            temp_file = self.config_file + ".tmp"
            try:
                _write_file(temp_file, self.shortcuts, self.enabled)
                os.replace(temp_file, self.config_file)
                return True
            except Exception:
                log.error("Error saving shortcuts", exc_info=True)
                return False

    def add(self, shortcut, expansion, replacing=None):
        """Save a shortcut. `replacing` names the shortcut it replaces when a shortcut is renamed."""
        with self._lock:
            if replacing is not None:
                self.shortcuts.pop(replacing, None)
            self.shortcuts[shortcut] = expansion
            return self.save()

    def remove(self, shortcut):
        with self._lock:
            if shortcut not in self.shortcuts:
                return False
            del self.shortcuts[shortcut]
            return self.save()

    def get(self, shortcut):
        with self._lock:
            return self.shortcuts.get(shortcut)

    def get_all(self):
        with self._lock:
            return self.shortcuts.copy()

    def import_shortcuts(self, shortcuts):
        """Add the given shortcuts, replacing those with the same name."""
        with self._lock:
            self.shortcuts.update(shortcuts)
            return self.save()

    def export(self, path):
        """Write all shortcuts to `path`. Raises OSError if the file cannot be written."""
        with self._lock:
            _write_file(path, self.shortcuts, self.enabled)

    def toggle_enabled(self):
        with self._lock:
            self.enabled = not self.enabled
            self.save()
            return self.enabled

    def is_enabled(self):
        with self._lock:
            return self.enabled
