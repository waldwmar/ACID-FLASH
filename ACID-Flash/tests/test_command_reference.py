import unittest
from src.core.command_reference import CommandReference


class CommandReferenceTests(unittest.TestCase):
    def setUp(self):
        self.reference = CommandReference()

    def test_has_adb_and_fastboot_commands(self):
        tools = {item.tool for item in self.reference.entries}
        self.assertEqual(tools, {"ADB", "Fastboot"})

    def test_unlock_command_marked_destructive(self):
        item = next(x for x in self.reference.entries if x.command.endswith("flashing unlock"))
        self.assertIn("Destruktiv", item.risk)

    def test_search_filters_by_tool(self):
        items = self.reference.search("devices", tool="Fastboot")
        self.assertTrue(items)
        self.assertTrue(all(x.tool == "Fastboot" for x in items))

    def test_search_filters_by_category(self):
        items = self.reference.search("reboot", tool="ADB", category="Restart")
        self.assertTrue(items)
        self.assertTrue(all(x.category == "Restart" for x in items))

    def test_categories_are_sorted(self):
        cats = self.reference.categories("ADB")
        self.assertEqual(cats, sorted(cats))


if __name__ == "__main__":
    unittest.main()
