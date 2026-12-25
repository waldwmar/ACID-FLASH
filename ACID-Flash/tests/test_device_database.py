import unittest

from src.core.device_database import DeviceDatabase


class DeviceDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.database = DeviceDatabase()

    def test_searches_codename(self):
        matches = self.database.search('merlinx')
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].model, 'Redmi Note 9')

    def test_searches_alias(self):
        matches = self.database.search('Redmi Note 8T')
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].codename, 'ginkgo')

    def test_identifies_from_device_codename(self):
        matches = self.database.identify({'Zařízení': 'merlinx', 'Model': 'M2003J15SG'})
        self.assertEqual([item.codename for item in matches], ['merlinx'])

    def test_identifies_from_exact_model_alias_when_codename_unknown(self):
        matches = self.database.identify({'Model': 'Redmi Note 8T', 'Zařízení': 'nezjištěno'})
        self.assertEqual([item.codename for item in matches], ['ginkgo'])

    def test_unknown_device_is_not_guessed(self):
        self.assertEqual(self.database.identify({'Model': 'Unknown Phone 9000', 'Zařízení': 'mystery'}), [])

    def test_database_records_have_sources(self):
        self.assertGreaterEqual(len(self.database.records), 70)
        self.assertTrue(all(record.source_url.startswith('https://') for record in self.database.records))

    def test_searches_google_pixel_codename(self):
        matches = self.database.search('shiba')
        self.assertEqual([(item.model, item.codename) for item in matches], [('Pixel 8', 'shiba')])

    def test_searches_oneplus_device(self):
        matches = self.database.search('OnePlus 12')
        self.assertIn('waffle', {item.codename for item in matches})

    def test_huawei_legacy_record_is_marked(self):
        matches = self.database.search('charlotte')
        self.assertEqual(len(matches), 1)
        self.assertIn('no longer maintained', matches[0].catalogue_note)


if __name__ == '__main__':
    unittest.main()
