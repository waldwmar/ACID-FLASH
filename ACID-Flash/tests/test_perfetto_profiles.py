import unittest

from src.core.perfetto_profiles import PerfettoProfileLibrary, PerfettoProfileError


class PerfettoProfileLibraryTests(unittest.TestCase):
    def test_profile_catalog_has_three_named_opt_in_profiles(self):
        self.assertEqual(len(PerfettoProfileLibrary.PROFILES), 3)
        self.assertIn("UI Lag / odezva rozhraní", PerfettoProfileLibrary.names())
        self.assertIn("CPU Scheduler / vytížení procesoru", PerfettoProfileLibrary.names())
        self.assertIn("Graphics / vykreslování", PerfettoProfileLibrary.names())

    def test_resolver_filters_categories_to_device_capabilities_and_preserves_order(self):
        profile = PerfettoProfileLibrary.get("ui_lag")
        resolved = PerfettoProfileLibrary.resolve(profile, ("wm", "sched", "camera", "gfx"))
        self.assertEqual(resolved.supported_categories, ("sched", "gfx", "wm"))
        self.assertIn("view", resolved.unavailable_categories)
        self.assertNotIn("camera", resolved.supported_categories)

    def test_resolver_rejects_no_supported_categories_and_unknown_key(self):
        with self.assertRaises(PerfettoProfileError):
            PerfettoProfileLibrary.resolve("ui_lag", ("camera",))
        with self.assertRaises(PerfettoProfileError):
            PerfettoProfileLibrary.get("unknown")

    def test_resolver_rejects_invalid_profile_object(self):
        with self.assertRaises(PerfettoProfileError):
            PerfettoProfileLibrary.resolve(object(), ("sched",))


if __name__ == "__main__":
    unittest.main()
