import subprocess
import unittest
from unittest.mock import Mock

from src.core.bootloader_wizard import BootloaderWizard, BootloaderWizardError


def result(code=0, out="", err=""):
    return subprocess.CompletedProcess(args=[], returncode=code, stdout=out, stderr=err)


class BootloaderWizardTests(unittest.TestCase):
    def test_requires_exact_confirmation_phrase(self):
        wizard = BootloaderWizard("adb", "fastboot", runner=Mock())
        with self.assertRaises(BootloaderWizardError):
            wizard.unlock("SER123", "standard", "yes")

    def test_unlock_ability_zero_blocks_with_real_device_guidance(self):
        runner = Mock(side_effect=[
            result(out="SER123 fastboot\n"),
            result(err="(bootloader) product: demo\n"),
            result(err="(bootloader) unlocked: no\n"),
            result(err="(bootloader) secure: yes\n"),
            result(out="0\n"),
        ])
        wizard = BootloaderWizard("adb", "fastboot", runner=runner)
        with self.assertRaisesRegex(BootloaderWizardError, "OEM unlocking"):
            wizard.unlock("SER123", confirmation_phrase="ODEMKNI", manufacturer="Google")

    def test_already_unlocked_does_not_send_unlock(self):
        runner = Mock(side_effect=[
            result(out="SER123 fastboot\n"),
            result(err="(bootloader) product: demo\n"),
            result(err="(bootloader) unlocked: yes\n"),
            result(err="(bootloader) secure: yes\n"),
            result(out="1\n"),
        ])
        wizard = BootloaderWizard("adb", "fastboot", runner=runner)
        self.assertIn("již odemčený", wizard.unlock("SER123", confirmation_phrase="ODEMKNI", manufacturer="Google"))
        self.assertEqual(runner.call_count, 5)

    def test_legacy_method_uses_oem_unlock(self):
        runner = Mock(side_effect=[
            result(out="SER123 fastboot\n"),
            result(err="(bootloader) product: demo\n"),
            result(err="(bootloader) unlocked: no\n"),
            result(err="(bootloader) secure: yes\n"),
            result(out="1\n"),
            result(out="OKAY\n"),
        ])
        wizard = BootloaderWizard("adb", "fastboot", runner=runner)
        wizard.unlock("SER123", method="legacy", confirmation_phrase="ODEMKNI", manufacturer="Google")
        self.assertEqual(runner.call_args.args[0], ["fastboot", "-s", "SER123", "oem", "unlock"])


    def test_fastboot_only_xiaomi_unlock_is_blocked_before_fastboot_calls(self):
        runner = Mock()
        wizard = BootloaderWizard("adb", "fastboot", runner=runner)
        with self.assertRaisesRegex(BootloaderWizardError, "Mi Unlock"):
            wizard.unlock("SER123", confirmation_phrase="ODEMKNI", manufacturer="Xiaomi")
        runner.assert_not_called()

    def test_fastboot_only_unknown_vendor_unlock_is_blocked(self):
        runner = Mock()
        wizard = BootloaderWizard("adb", "fastboot", runner=runner)
        with self.assertRaisesRegex(BootloaderWizardError, "ověřen v Androidu"):
            wizard.unlock("SER123", confirmation_phrase="ODEMKNI", manufacturer="UnknownOEM")
        runner.assert_not_called()

    def test_prepare_requires_authorized_adb(self):
        runner = Mock(return_value=result(code=1, out="unauthorized\n"))
        wizard = BootloaderWizard("adb", "fastboot", runner=runner)
        with self.assertRaisesRegex(BootloaderWizardError, "autorizované ADB"):
            wizard.reboot_to_bootloader("SER123")

    def test_parse_fastboot_variable(self):
        self.assertEqual(BootloaderWizard._parse_var("(bootloader) unlocked: yes", "unlocked"), "yes")

    def test_samsung_recommends_download_mode_not_fastboot(self):
        text = BootloaderWizard.unlock_recommendation("Samsung", "SM-S918B", "1")
        self.assertIn("Download Mode", text)
        self.assertIn("Do not send fastboot", text)

    def test_xiaomi_recommends_official_mi_unlock(self):
        text = BootloaderWizard.unlock_recommendation("Xiaomi", "Redmi Note", "1")
        self.assertIn("Mi Unlock", text)

    def test_known_standard_fastboot_vendor_gets_eligibility_guidance(self):
        text = BootloaderWizard.unlock_recommendation("Google", "Pixel", "1")
        self.assertIn("Fastboot flashing unlock", text)

    def test_unknown_vendor_does_not_assume_standard_unlock(self):
        text = BootloaderWizard.unlock_recommendation("ExampleOEM", "X1", "")
        self.assertIn("not recognized", text)

    def test_automated_unlock_runs_adb_to_fastboot_then_unlock(self):
        props = (
            "[ro.product.manufacturer]: [Google]\n"
            "[ro.product.model]: [Pixel 8]\n"
            "[ro.oem_unlock_supported]: [1]\n"
            "[ro.build.display.id]: [AP1A.test]\n"
        )
        runner = Mock(side_effect=[
            result(out=props),
            result(out="device\n"),  # adb get-state
            result(out=""),  # adb reboot bootloader
            result(out="SER123 fastboot\n"),  # Wait for the selected serial
            result(out="SER123 fastboot\n"),  # Fastboot preflight listing
            result(err="(bootloader) product: panther\n"),
            result(err="(bootloader) unlocked: no\n"),
            result(err="(bootloader) secure: yes\n"),
            result(out="get_unlock_ability: 1\n"),
            result(out="OKAY [  0.1s ]\nFinished. Total time: 0.1s\n"),
        ])
        wizard = BootloaderWizard("adb", "fastboot", runner=runner)
        text = wizard.unlock_from_android("SER123", confirmation_phrase="ODEMKNI", poll_interval=0.1)
        self.assertIn("Pixel 8", text)
        self.assertEqual(runner.call_args.args[0], ["fastboot", "-s", "SER123", "flashing", "unlock"])

    def test_automated_unlock_refuses_vendor_managed_xiaomi_route(self):
        props = "[ro.product.manufacturer]: [Xiaomi]\n[ro.product.model]: [Redmi]\n[ro.oem_unlock_supported]: [1]\n"
        runner = Mock(side_effect=[result(out=props)])
        wizard = BootloaderWizard("adb", "fastboot", runner=runner)
        with self.assertRaisesRegex(BootloaderWizardError, "Mi Unlock"):
            wizard.unlock_from_android("SER123", confirmation_phrase="ODEMKNI")
        self.assertEqual(runner.call_count, 1)  # No reboot and no generic unlock command.


    def test_android_unknown_vendor_is_rejected_before_reboot(self):
        props = "[ro.product.manufacturer]: [UnknownOEM]\n[ro.product.model]: [X1]\n[ro.oem_unlock_supported]: [1]\n"
        runner = Mock(side_effect=[result(out=props)])
        wizard = BootloaderWizard("adb", "fastboot", runner=runner)
        with self.assertRaisesRegex(BootloaderWizardError, "výrobce není v podporovaném seznamu"):
            wizard.unlock_from_android("SER123", confirmation_phrase="ODEMKNI")
        self.assertEqual(runner.call_count, 1)

    def test_automated_unlock_refuses_oem_unlock_unsupported(self):
        props = "[ro.product.manufacturer]: [Google]\n[ro.oem_unlock_supported]: [0]\n"
        runner = Mock(side_effect=[result(out=props)])
        wizard = BootloaderWizard("adb", "fastboot", runner=runner)
        with self.assertRaisesRegex(BootloaderWizardError, "ro.oem_unlock_supported=0"):
            wizard.unlock_from_android("SER123", confirmation_phrase="ODEMKNI")
        self.assertEqual(runner.call_count, 1)


if __name__ == "__main__":
    unittest.main()
