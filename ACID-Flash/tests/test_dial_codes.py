import unittest
from src.core.dial_codes import DialCodeCatalog


class DialCodeCatalogTests(unittest.TestCase):
    def setUp(self):
        self.catalog = DialCodeCatalog()

    def test_universal_codes_available_for_unknown_device(self):
        items = self.catalog.for_device("unknown", "unknown")
        codes = {item.code for item in items}
        self.assertIn("*#06#", codes)
        self.assertIn("*#*#4636#*#*", codes)
        self.assertNotIn("*#*#6484#*#*", codes)

    def test_xiaomi_gets_cit_code(self):
        items = self.catalog.for_device("Xiaomi", "2201116TG")
        self.assertIn("*#*#6484#*#*", {item.code for item in items})

    def test_pixel_gets_official_repair_diagnostics(self):
        items = self.catalog.for_device("Google", "Pixel 8")
        self.assertIn("*#*#7287#*#*", {item.code for item in items})

    def test_query_filter(self):
        items = self.catalog.for_device("Samsung", "Galaxy S23", query="hardware")
        self.assertTrue(items)
        self.assertTrue(all("hardware" in (x.title + " " + x.description).casefold() for x in items))

    def test_no_destructive_reset_codes_in_catalog(self):
        codes = {item.code for item in self.catalog.codes}
        self.assertNotIn("*2767*3855#", codes)
        self.assertNotIn("*#*#7780#*#*", codes)


if __name__ == "__main__":
    unittest.main()
