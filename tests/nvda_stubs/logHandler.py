class _Log:
    def __init__(self):
        self.records = []

    def _add(self, level, message):
        self.records.append((level, message))

    def info(self, message, *args, **kwargs):
        self._add("info", message)

    def debug(self, message, *args, **kwargs):
        self._add("debug", message)

    def debugWarning(self, message, *args, **kwargs):
        self._add("debugWarning", message)

    def error(self, message, *args, **kwargs):
        self._add("error", message)

    def exception(self, message, *args, **kwargs):
        self._add("exception", message)


log = _Log()
