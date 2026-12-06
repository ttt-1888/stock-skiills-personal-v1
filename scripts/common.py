"""Common utilities for skill scripts."""


def try_import(module_path: str, *names: str):
    """Import names from an optional module.

    Returns a success flag and a mapping of requested names to objects.
    """
    result = {name: None for name in names}
    try:
        module = __import__(module_path, fromlist=list(names))
        for name in names:
            result[name] = getattr(module, name)
        return True, result
    except (ImportError, AttributeError):
        return False, result


try:
    import src.data.history as _history_store_mod  # noqa: F401
    HAS_HISTORY_STORE = True
except ImportError:
    HAS_HISTORY_STORE = False
