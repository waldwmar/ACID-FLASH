import unittest
from src.core.external_tool_catalog import ExternalToolCatalog


class ExternalToolCatalogTests(unittest.TestCase):
    def setUp(self):
        self.catalog = ExternalToolCatalog()

    def test_includes_official_and_community_sources(self):
        keys = {item.key for item in self.catalog.entries}
        self.assertIn("xiaomi-community", keys)
        self.assertIn("mi-unlock-official", keys)
        self.assertIn("miforge-miunlocktool", keys)
        self.assertIn("termux-adb", keys)

    def test_instant_service_is_clearly_unverified_and_not_automated(self):
        item = self.catalog.get("instant-unlock-provider")
        self.assertIn("NEOVĚŘENÁ", item.trust)
        self.assertIn("nevolá", item.integration)
        self.assertTrue(any("heslo Mi účtu" in note for note in item.caveats))

    def test_not_found_repository_is_not_treated_as_installed_tool(self):
        item = self.catalog.get("matvel-miunlockappproved")
        self.assertIn("404", item.trust)
        self.assertIn("Neintegrováno", item.integration)

    def test_search_is_case_insensitive_and_matches_caveats(self):
        self.assertEqual(self.catalog.search("nohajc"), [self.catalog.get("termux-adb")])
        self.assertEqual(self.catalog.search("session", trust="VEŘEJNÝ ZDROJ – KOMUNITNÍ")[0].key, "miforge-miunlocktool")

    def test_categories_are_unique_and_sorted(self):
        self.assertEqual(self.catalog.categories, tuple(sorted(set(self.catalog.categories), key=str.casefold)))

    def test_every_entry_has_a_source_and_integration_policy(self):
        for item in self.catalog.entries:
            with self.subTest(key=item.key):
                self.assertTrue(item.source_url.startswith("https://"))
                self.assertTrue(item.integration)
                self.assertTrue(item.trust)


if __name__ == "__main__":
    unittest.main()
