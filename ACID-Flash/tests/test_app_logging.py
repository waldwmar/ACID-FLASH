import logging
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core import app_logging


class AppLoggingTests(unittest.TestCase):
    def tearDown(self):
        logger = logging.getLogger("acid_flash")
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()

    def test_creates_rotating_log_in_user_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(app_logging, "log_directory", return_value=Path(temp)):
                logger, path = app_logging.configure_logging()
                logger.info("test message")
                for handler in logger.handlers:
                    handler.flush()
                self.assertTrue(path.is_file())
                self.assertIn("test message", path.read_text(encoding="utf-8"))

    def test_reuses_handler_instead_of_duplicating_it(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(app_logging, "log_directory", return_value=Path(temp)):
                logger, _ = app_logging.configure_logging()
                before = len(logger.handlers)
                app_logging.configure_logging()
                self.assertEqual(len(logger.handlers), before)


if __name__ == "__main__":
    unittest.main()
