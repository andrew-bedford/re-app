"""Asks the compositor to blur what is behind the window, where it will.

re/app stands the page in front of a blurred desktop. It used to paint that blur itself, from a
screenshot or, on Wayland, from the wallpaper, because nothing better was on offer: a picture taken
when the window opened, which went stale as soon as anything behind it moved, and on Wayland was
never the desktop at all. A compositor that speaks ext-background-effect-v1 - COSMIC does - blurs
the real thing, live, as cosmic-term's glass is blurred.

Qt has no API for that protocol. KDE's window-system library does, as KWindowEffects, and it is what
is asked here, through ctypes rather than through bindings nobody packages for Python: the two
functions involved take nothing but a QWindow, a bool and a QRegion, which PyQt and PySide can both
hand over as the C++ objects they wrap. Like the rest of re/app this is forgiving: no library, no
protocol or no answer means None or False, and the window paints its own backdrop as before.
"""

import ctypes

# KWindowEffects::Effect::BlurBehind.
BLUR_BEHIND = 7

LIBRARY = "libKF6WindowSystem.so.6"
IS_EFFECT_AVAILABLE = "_ZN14KWindowEffects17isEffectAvailableENS_6EffectE"
ENABLE_BLUR_BEHIND = "_ZN14KWindowEffects16enableBlurBehindEP7QWindowbRK7QRegion"


def worth_trying(platform):
    """Whether to ask at all.

    Only native Wayland has been seen to work. Under XWayland the library falls back to an X11
    property COSMIC ignores, and making a window translucent there, with nothing to blur behind it,
    is a risk taken for nothing.
    """
    return (platform or "").startswith("wayland")


class Glass:
    """The library's two functions, and how to hand them a Qt object."""

    def __init__(self, library, pointer):
        self._available = library[IS_EFFECT_AVAILABLE]
        self._available.argtypes = [ctypes.c_int]
        self._available.restype = ctypes.c_bool
        self._enable = library[ENABLE_BLUR_BEHIND]
        self._enable.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_void_p]
        self._enable.restype = None
        self._pointer = pointer

    def available(self):
        """Whether the compositor has said it can blur.

        It says so a moment after the library first connects to it - about half a second on COSMIC -
        so a False soon after starting means "not yet" as often as "no": ask again before giving up.
        """
        return bool(self._available(BLUR_BEHIND))

    def blur_behind(self, window, region):
        """Blurs what is behind `window` (a QWindow) over `region` (a QRegion, in its coordinates).

        The region is given rather than left empty, as cosmic-term gives it: an empty one means the
        whole window only by KDE's convention, and the newer protocol is not KDE's.

        Both have to outlive the call, which is why they are parameters here and not converted to
        addresses by the caller: ctypes is handed a bare address, which keeps nothing alive, so a
        QRegion built in the same expression was freed before the library copied it - a crash in
        QRegion's copy constructor.
        """
        self._enable(self._pointer(window), True, self._pointer(region))


def load(open_library=ctypes.CDLL, pointer=None):
    """A Glass, or None where the library or its functions are not there to be had."""
    try:
        library = open_library(LIBRARY)
        return Glass(library, pointer or cpp_pointer)
    except (OSError, AttributeError):
        return None


def cpp_pointer(wrapped):
    """The address of the C++ object a Qt binding wraps, under whichever binding re/app runs on."""
    try:
        import shiboken6
        return shiboken6.getCppPointer(wrapped)[0]
    except ImportError:
        from PyQt6 import sip
        return sip.unwrapinstance(wrapped)
