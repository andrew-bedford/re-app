"""Tests for asking the compositor for blur, with no Qt, no compositor and no KDE library.

The library is a dictionary of stand-in functions, which is all ctypes makes of one: these say what
re/app asks of it and what it makes of the answers, not whether this machine's compositor blurs.
"""

import ctypes
import unittest

import glass


class Function:
    """Stands in for a ctypes function: records its calls and answers with `result`."""

    def __init__(self, result=None):
        self.result = result
        self.calls = []

    def __call__(self, *args):
        self.calls.append(args)
        return self.result


def library(available=True):
    return {
        glass.IS_EFFECT_AVAILABLE: Function(available),
        glass.ENABLE_BLUR_BEHIND: Function(),
    }


class WorthTryingTests(unittest.TestCase):
    def test_native_wayland_is_worth_trying(self):
        self.assertTrue(glass.worth_trying("wayland"))

    def test_the_wayland_egl_platform_counts_as_wayland(self):
        self.assertTrue(glass.worth_trying("wayland-egl"))

    def test_xwayland_is_not_worth_trying(self):
        self.assertFalse(glass.worth_trying("xcb"))

    def test_an_unknown_platform_is_not_worth_trying(self):
        self.assertFalse(glass.worth_trying(None))


class LoadTests(unittest.TestCase):
    def test_a_missing_library_means_no_glass(self):
        def missing(name):
            raise OSError(f"{name}: cannot open shared object file")
        self.assertIsNone(glass.load(open_library=missing))

    def test_a_library_without_the_functions_means_no_glass(self):
        class Empty:
            def __getitem__(self, name):
                raise AttributeError(name)
        self.assertIsNone(glass.load(open_library=lambda name: Empty()))

    def test_the_library_is_asked_for_by_its_soname(self):
        asked = []
        glass.load(open_library=lambda name: asked.append(name) or library())
        self.assertEqual([glass.LIBRARY], asked)


class GlassTests(unittest.TestCase):
    def test_asks_about_blur_and_nothing_else(self):
        functions = library(available=True)
        self.assertTrue(glass.load(open_library=lambda name: functions).available())
        self.assertEqual([(glass.BLUR_BEHIND,)], functions[glass.IS_EFFECT_AVAILABLE].calls)

    def test_a_compositor_that_has_not_answered_yet_is_not_available(self):
        functions = library(available=False)
        self.assertFalse(glass.load(open_library=lambda name: functions).available())

    def test_blurs_behind_the_window_over_the_region_given(self):
        functions = library()
        pointers = {"window": 0x1000, "region": 0x2000}
        glass.load(open_library=lambda name: functions, pointer=pointers.get).blur_behind("window", "region")
        self.assertEqual([(0x1000, True, 0x2000)], functions[glass.ENABLE_BLUR_BEHIND].calls)

    def test_the_real_library_is_described_to_ctypes_with_the_right_types(self):
        functions = library()
        glass.load(open_library=lambda name: functions)
        enable = functions[glass.ENABLE_BLUR_BEHIND]
        self.assertEqual([ctypes.c_void_p, ctypes.c_bool, ctypes.c_void_p], enable.argtypes)
        self.assertEqual(ctypes.c_bool, functions[glass.IS_EFFECT_AVAILABLE].restype)


if __name__ == "__main__":
    unittest.main()
