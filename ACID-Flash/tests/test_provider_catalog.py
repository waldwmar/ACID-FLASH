import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.provider_catalog import (
    ProviderCatalog, ProviderCatalogError, PROVIDERS,
)


class ProviderCatalogTests(unittest.TestCase):
    def test_current_provider_catalog_has_three_vendors(self):
        catalog = ProviderCatalog()
        self.assertEqual({"octoplus", "chimera", "unlocktool"}, set(catalog.providers))

    def test_search_matches_vendor_and_service_mode(self):
        catalog = ProviderCatalog()
        self.assertEqual(["octoplus"], [p.provider_id for p in catalog.list_providers("Unisoc ADL")])
        self.assertIn("chimera", [p.provider_id for p in catalog.list_providers("Preloader")])

    def test_unknown_provider_is_rejected(self):
        with self.assertRaises(ProviderCatalogError):
            ProviderCatalog().get("unknown")

    def test_executable_must_exist_and_be_exe(self):
        with tempfile.TemporaryDirectory() as folder:
            not_exe = Path(folder) / "tool.txt"
            not_exe.write_text("x", encoding="utf-8")
            with self.assertRaises(ProviderCatalogError):
                ProviderCatalog.validate_executable(not_exe)
            with self.assertRaises(ProviderCatalogError):
                ProviderCatalog.validate_executable(Path(folder) / "missing.exe")

    def test_launch_uses_argument_list_without_shell(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "Provider.exe"
            exe.write_text("stub", encoding="utf-8")
            popen = Mock(return_value="started")
            catalog = ProviderCatalog(popen=popen)
            result = catalog.launch("octoplus", exe)
            self.assertEqual("started", result)
            popen.assert_called_once_with([str(exe.resolve())], cwd=str(exe.resolve().parent))

    def test_provider_sources_are_https(self):
        self.assertTrue(all(p.source_url.startswith("https://") for p in PROVIDERS))


if __name__ == "__main__":
    unittest.main()
