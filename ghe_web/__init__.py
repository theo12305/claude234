"""Web interface for GHEtool."""
import sys
import types


def _import_ghetool_without_torch() -> None:
    """GHEtool imports PyTorch only for its Muovi ellipse pipe (a small neural network), which this app does not
    offer. Loading PyTorch costs about 1.5 s and several hundred MB of memory on the server, so GHEtool is imported
    with a stand-in that raises an error if the Muovi pipe is ever used. The stand-in is removed again right after,
    so any other package that imports PyTorch gets the real one."""
    if "GHEtool" in sys.modules or "torch" in sys.modules:
        return

    class _NotLoaded:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("PyTorch is not loaded in GHEtool & Co. (ghe_web/__init__.py): the Muovi ellipse "
                               "pipe of GHEtool is not available.")

    class _Stub(types.ModuleType):
        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            return type(name, (_NotLoaded,), {})

    torch, nn = _Stub("torch"), _Stub("torch.nn")
    torch.nn = nn
    sys.modules.update({"torch": torch, "torch.nn": nn})
    try:
        import GHEtool  # noqa: F401
    finally:
        for name in ("torch", "torch.nn"):
            if sys.modules.get(name) in (torch, nn):
                del sys.modules[name]


_import_ghetool_without_torch()
