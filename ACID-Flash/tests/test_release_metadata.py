import unittest
from pathlib import Path

from src import __version__

ROOT = Path(__file__).resolve().parents[1]


class ReleaseMetadataTests(unittest.TestCase):
    def test_release_version_matches_installer_and_readme(self):
        installer = (ROOT / "installer" / "ACIDFlash.iss").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f'#define MyAppVersion "{__version__}"', installer)
        self.assertIn(f"## Version {__version__}", readme)

    def test_windows_workflow_builds_portable_and_installer_artifacts(self):
        workflow = (ROOT / ".github" / "workflows" / "windows-build.yml").read_text(encoding="utf-8")
        self.assertIn("actions/checkout@v7", workflow)
        self.assertIn("actions/setup-python@v7", workflow)
        self.assertIn("actions/upload-artifact@v7", workflow)
        self.assertIn("installer/ACIDFlash.iss", workflow)
        self.assertIn("python -m unittest discover -s tests -v", workflow)


if __name__ == "__main__":
    unittest.main()
