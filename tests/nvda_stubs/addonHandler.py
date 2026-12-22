import types

installed = []


def getAvailableAddons():
    return iter(installed)


def make(name, version="1.1.1"):
    """Create a fake installed add-on that records whether removal was requested."""
    addon = types.SimpleNamespace(name=name, version=version, isPendingRemove=False, removed=False)

    def requestRemove():
        addon.removed = True
        addon.isPendingRemove = True

    addon.requestRemove = requestRemove
    return addon
