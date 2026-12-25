import hashlib
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from src.core.apk_manager import APKManager, APKManagerError


class APKManagerTests(unittest.TestCase):
    def setUp(self):
        self.manager = APKManager("/fake/adb")
        self.manager._adb = lambda: "adb-test"
        self.tmp = tempfile.TemporaryDirectory()
        self.apk = Path(self.tmp.name) / "sample.apk"
        self._make_apk(self.apk, "com.example.sample")

    @staticmethod
    def _utf8_len(value):
        length = len(value)
        if length < 0x80:
            return bytes([length])
        return bytes([(length >> 8) | 0x80, length & 0xFF])

    @classmethod
    def _string_pool(cls, strings):
        encoded = []
        offsets = []
        for value in strings:
            raw = value.encode("utf-8")
            offsets.append(sum(len(item) for item in encoded))
            encoded.append(cls._utf8_len(value) + cls._utf8_len(value) + raw + b"\x00")
        header_size = 28
        strings_start = header_size + len(strings) * 4
        payload = b"".join(encoded)
        size = strings_start + len(payload)
        return (
            struct.pack("<HHI", 0x0001, header_size, size)
            + struct.pack("<IIIII", len(strings), 0, 0x100, strings_start, 0)
            + struct.pack("<" + "I" * len(offsets), *offsets)
            + payload
        )

    @classmethod
    def _binary_manifest(cls, package, split=None):
        strings = ["manifest", "package", package]
        attrs = [("package", package)]
        if split:
            strings.extend(["split", split])
            attrs.append(("split", split))
        index = {value: i for i, value in enumerate(strings)}
        pool = cls._string_pool(strings)
        attr_data = b"".join(
            struct.pack("<IIIHBBI", 0xFFFFFFFF, index[name], index[value], 8, 0, 0x03, index[value])
            for name, value in attrs
        )
        attribute_start = 20
        attribute_size = 20
        element_size = 16 + attribute_start + len(attr_data)
        element = (
            struct.pack("<HHI", 0x0102, 16, element_size)
            + struct.pack("<II", 1, 0xFFFFFFFF)
            + struct.pack("<IIHHHHHH", 0xFFFFFFFF, index["manifest"], attribute_start,
                          attribute_size, len(attrs), 0, 0, 0)
            + attr_data
        )
        total_size = 8 + len(pool) + len(element)
        return struct.pack("<HHI", 0x0003, 8, total_size) + pool + element

    @classmethod
    def _make_apk(cls, path, package, split=None):
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("AndroidManifest.xml", cls._binary_manifest(package, split))
            archive.writestr("classes.dex", b"dex")

    def tearDown(self):
        self.tmp.cleanup()

    def test_inspects_apk_and_hashes_file(self):
        result = self.manager.inspect_apk(self.apk)
        self.assertTrue(result.has_manifest)
        self.assertEqual(result.archive_entries, 2)
        self.assertEqual(result.sha256, hashlib.sha256(self.apk.read_bytes()).hexdigest())

    def test_rejects_non_apk_and_missing_manifest(self):
        wrong = Path(self.tmp.name) / "bad.apk"
        wrong.write_text("not a zip")
        with self.assertRaises(APKManagerError):
            self.manager.inspect_apk(wrong)
        no_manifest = Path(self.tmp.name) / "no-manifest.apk"
        with zipfile.ZipFile(no_manifest, "w") as archive:
            archive.writestr("classes.dex", b"dex")
        with self.assertRaisesRegex(APKManagerError, "AndroidManifest"):
            self.manager.inspect_apk(no_manifest)

    def test_validates_serial_before_adb(self):
        with patch.object(APKManager, "_run") as run:
            with self.assertRaises(APKManagerError):
                self.manager.list_packages("SERIAL;reboot")
        run.assert_not_called()

    def test_lists_only_valid_packages(self):
        with patch.object(APKManager, "_run", side_effect=[("device\n", "", 0),
              ("package:com.example.one\npackage:com.bad name\npackage:com.example_two\n", "", 0)]):
            self.assertEqual(self.manager.list_packages("SERIAL"), ["com.example.one", "com.example_two"])

    def test_reads_binary_manifest_package_and_split_name(self):
        base = self.manager.read_apk_manifest(self.apk)
        split_path = Path(self.tmp.name) / "config.en.apk"
        self._make_apk(split_path, "com.example.sample", "config.en")
        split = self.manager.read_apk_manifest(split_path)
        self.assertEqual(base.package, "com.example.sample")
        self.assertIsNone(base.split)
        self.assertEqual(split.split, "config.en")

    def test_inspects_split_apk_set_and_checks_package_match(self):
        base = Path(self.tmp.name) / "base.apk"
        split = Path(self.tmp.name) / "config.en.apk"
        self._make_apk(base, "com.example.bundle")
        self._make_apk(split, "com.example.bundle", "config.en")
        result = self.manager.inspect_apk_set([str(base), str(split)])
        self.assertEqual(result.package, "com.example.bundle")
        self.assertEqual(result.split_names, ("config.en",))
        other = Path(self.tmp.name) / "other.apk"
        self._make_apk(other, "com.example.other", "config.fr")
        with self.assertRaisesRegex(APKManagerError, "různých balíčků"):
            self.manager.inspect_apk_set([str(base), str(other)])

    def test_split_apk_set_requires_one_base_and_unique_split_names(self):
        base = Path(self.tmp.name) / "base.apk"
        split1 = Path(self.tmp.name) / "split1.apk"
        split2 = Path(self.tmp.name) / "split2.apk"
        self._make_apk(base, "com.example.bundle")
        self._make_apk(split1, "com.example.bundle", "config.en")
        self._make_apk(split2, "com.example.bundle", "config.en")
        with self.assertRaisesRegex(APKManagerError, "duplicitní"):
            self.manager.inspect_apk_set([str(base), str(split1), str(split2)])
        with self.assertRaisesRegex(APKManagerError, "přesně jeden"):
            self.manager.inspect_apk_set([str(split1), str(split2)])

    def test_install_apk_set_uses_serial_scoped_install_multiple(self):
        base = Path(self.tmp.name) / "base.apk"
        split = Path(self.tmp.name) / "config.en.apk"
        self._make_apk(base, "com.example.bundle")
        self._make_apk(split, "com.example.bundle", "config.en")
        with patch.object(APKManager, "_run", side_effect=[("device\n", "", 0), ("Success", "", 0)]) as run:
            result = self.manager.install_apk_set("SERIAL", [str(base), str(split)])
        self.assertIn("com.example.bundle", result)
        command = run.call_args_list[1].args[0]
        self.assertEqual(command[1:5], ["-s", "SERIAL", "install-multiple", "-r"])
        self.assertEqual(command[-2:], [str(base.resolve()), str(split.resolve())])

    def test_install_apk_set_rejects_bad_device_before_install(self):
        base = Path(self.tmp.name) / "base.apk"
        split = Path(self.tmp.name) / "config.en.apk"
        self._make_apk(base, "com.example.bundle")
        self._make_apk(split, "com.example.bundle", "config.en")
        with patch.object(APKManager, "_run", return_value=("unauthorized\n", "", 1)) as run:
            with self.assertRaisesRegex(APKManagerError, "unauthorized"):
                self.manager.install_apk_set("SERIAL", [str(base), str(split)])
        self.assertEqual(run.call_count, 1)

    def test_install_xapk_installs_base_and_pushes_obb(self):
        xapk = Path(self.tmp.name) / "bundle.xapk"
        base = Path(self.tmp.name) / "base-xapk.apk"
        self._make_apk(base, "com.example.xapk")
        with zipfile.ZipFile(xapk, "w") as archive:
            archive.write(base, "base.apk")
            archive.writestr("Android/obb/com.example.xapk/main.1.com.example.xapk.obb", b"obb-data")
        with patch.object(self.manager, "_require_device"), \
             patch.object(APKManager, "_run", return_value=("Success", "", 0)) as run:
            result = self.manager.install_xapk("SERIAL", xapk)
        self.assertIn("com.example.xapk", result)
        self.assertIn("OBB přeneseno", result)
        self.assertEqual(run.call_count, 3)
        self.assertIn("install", run.call_args_list[0].args[0])
        self.assertIn("mkdir", run.call_args_list[1].args[0])
        self.assertIn("push", run.call_args_list[2].args[0])

    def test_install_xapk_supports_split_apk_sets(self):
        xapk = Path(self.tmp.name) / "split.xapk"
        base = Path(self.tmp.name) / "xbase.apk"
        split = Path(self.tmp.name) / "xsplit.apk"
        self._make_apk(base, "com.example.split")
        self._make_apk(split, "com.example.split", "config.en")
        with zipfile.ZipFile(xapk, "w") as archive:
            archive.write(base, "base.apk")
            archive.write(split, "config.en.apk")
        with patch.object(self.manager, "_require_device"), \
             patch.object(APKManager, "_run", return_value=("Success", "", 0)) as run:
            result = self.manager.install_xapk("SERIAL", xapk)
        self.assertIn("com.example.split", result)
        self.assertIn("install-multiple", run.call_args.args[0])

    def test_install_xapk_rejects_path_traversal(self):
        xapk = Path(self.tmp.name) / "unsafe.xapk"
        with zipfile.ZipFile(xapk, "w") as archive:
            archive.writestr("../outside.apk", b"not an apk")
        with patch.object(self.manager, "_require_device"):
            with self.assertRaisesRegex(APKManagerError, "nebezpečnou cestu"):
                self.manager.install_xapk("SERIAL", xapk)

    def test_install_xapk_rejects_unrelated_package_splits(self):
        xapk = Path(self.tmp.name) / "mismatch.xapk"
        base = Path(self.tmp.name) / "mismatch-base.apk"
        split = Path(self.tmp.name) / "mismatch-split.apk"
        self._make_apk(base, "com.example.one")
        self._make_apk(split, "com.example.two", "config.en")
        with zipfile.ZipFile(xapk, "w") as archive:
            archive.write(base, "base.apk")
            archive.write(split, "config.en.apk")
        with patch.object(self.manager, "_require_device"):
            with self.assertRaisesRegex(APKManagerError, "různých balíčků"):
                self.manager.install_xapk("SERIAL", xapk)

    def _make_bundletool_jar(self, path):
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\nMain-Class: com.android.tools.build.bundletool.BundleToolMain\n")
            archive.writestr("com/android/tools/build/bundletool/BundleToolMain.class", b"class")

    def test_inspects_bundletool_apks_archive(self):
        archive_path = Path(self.tmp.name) / "device.apks"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("toc.pb", b"protobuf")
            archive.writestr("splits/base-master.apk", b"apk-data")
        result = self.manager.inspect_apks_archive(archive_path)
        self.assertEqual(result["apk_entries"], 1)
        self.assertEqual(result["path"], str(archive_path.resolve()))

    def test_apks_inspector_rejects_non_bundletool_zip(self):
        archive_path = Path(self.tmp.name) / "not-apks.apks"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("base.apk", b"apk-data")
        with self.assertRaisesRegex(APKManagerError, "toc.pb"):
            self.manager.inspect_apks_archive(archive_path)

    def test_apks_inspector_rejects_path_traversal(self):
        archive_path = Path(self.tmp.name) / "unsafe.apks"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("toc.pb", b"protobuf")
            archive.writestr("../outside.apk", b"apk-data")
        with self.assertRaisesRegex(APKManagerError, "nebezpečnou cestu"):
            self.manager.inspect_apks_archive(archive_path)

    def test_install_apks_archive_uses_bundletool_and_selected_device(self):
        archive_path = Path(self.tmp.name) / "device.apks"
        jar_path = Path(self.tmp.name) / "bundletool-all.jar"
        java_path = Path(self.tmp.name) / "java.exe"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("toc.pb", b"protobuf")
            archive.writestr("splits/base-master.apk", b"apk-data")
        self._make_bundletool_jar(jar_path)
        java_path.write_bytes(b"java executable")
        with patch.object(self.manager, "_require_device"), \
             patch.object(APKManager, "_run", return_value=("Installed", "", 0)) as run:
            result = self.manager.install_apks_archive(
                "SERIAL-123", archive_path, jar_path, java_path=str(java_path), allow_downgrade=True
            )
        self.assertIn("SERIAL-123", result)
        command = run.call_args.args[0]
        self.assertEqual(command[0:3], [str(java_path.resolve()), "-jar", str(jar_path.resolve())])
        self.assertIn("install-apks", command)
        self.assertIn("--device-id=SERIAL-123", command)
        self.assertIn("--adb=adb-test", command)
        self.assertIn("--allow-downgrade", command)

    def test_install_checks_device_and_uses_fixed_install_command(self):
        with patch.object(APKManager, "_run", side_effect=[("device\n", "", 0), ("Performing Streamed Install\nSuccess", "", 0)]) as run:
            result = self.manager.install_apk("SERIAL", self.apk)
        self.assertIn("Success", result)
        command = run.call_args_list[1].args[0]
        self.assertEqual(command[1:4], ["-s", "SERIAL", "install"])
        self.assertIn("-r", command)

    def test_install_apk_for_selected_user_uses_pm_flags_and_cleans_temp_file(self):
        with patch.object(APKManager, "_run", side_effect=[
            ("device\n", "", 0), ("1 file pushed", "", 0),
            ("Success", "", 0), ("", "", 0),
        ]) as run:
            result = self.manager.install_apk(
                "SERIAL", self.apk, user_id=10, allow_downgrade=True,
                grant_permissions=True, allow_test=True,
            )
        self.assertIn("Cílový Android user: 10", result)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertEqual(commands[0][3:], ["get-state"])
        self.assertEqual(commands[1][3], "push")
        install = commands[2]
        self.assertEqual(install[3:7], ["shell", "pm", "install", "-r"])
        self.assertIn("-t", install)
        self.assertIn("-g", install)
        self.assertIn("-d", install)
        self.assertIn("--user", install)
        self.assertEqual(install[install.index("--user") + 1], "10")
        self.assertEqual(commands[3][3:6], ["shell", "rm", "-f"])
        self.assertEqual(commands[1][-1], commands[2][-1])

    def test_install_apk_rejects_bad_selected_user_before_push(self):
        with patch.object(APKManager, "_run", side_effect=[("device\n", "", 0)]) as run:
            with self.assertRaisesRegex(APKManagerError, "user ID"):
                self.manager.install_apk("SERIAL", self.apk, user_id="10;reboot")
        self.assertEqual(run.call_count, 1)

    def test_launch_app_uses_installed_package_and_fixed_launcher_intent(self):
        with patch.object(APKManager, "_run", side_effect=[("device\n", "", 0),
              ("package:com.example.launcher\n", "", 0), ("Events injected: 1", "", 0)]) as run:
            result = self.manager.launch_app("SERIAL", "com.example.launcher")
        self.assertIn("Events injected", result)
        self.assertEqual(run.call_args_list[2].args[0][1:], [
            "-s", "SERIAL", "shell", "monkey", "-p", "com.example.launcher",
            "-c", "android.intent.category.LAUNCHER", "1",
        ])

    def test_launch_app_rejects_not_installed_package(self):
        with patch.object(APKManager, "_run", side_effect=[("device\n", "", 0), ("", "", 0)]):
            with self.assertRaisesRegex(APKManagerError, "není v zařízení"):
                self.manager.launch_app("SERIAL", "com.example.missing")

    def test_uninstall_system_package_for_user(self):
        with patch.object(self.manager, "_require_device"), \
             patch.object(APKManager, "_run", return_value=("Success", "", 0)) as run:
            self.assertEqual(self.manager.uninstall_package("SERIAL", "com.android.settings", user_id=0), "Success")
        self.assertEqual(run.call_args.args[0][-6:], ["shell", "pm", "uninstall", "--user", "0", "com.android.settings"])

    def test_uninstall_user_app_uses_package_manager_for_selected_user(self):
        with patch.object(self.manager, "_require_device"), \
             patch.object(APKManager, "_run", return_value=("Success", "", 0)) as run:
            self.assertEqual(self.manager.uninstall_user_app("SERIAL", "com.example.user"), "Success")
        self.assertEqual(run.call_args.args[0][-6:], ["shell", "pm", "uninstall", "--user", "0", "com.example.user"])


    def test_install_rejects_unauthorized_device_before_install(self):
        with patch.object(APKManager, "_run", return_value=("unauthorized\n", "", 1)) as run:
            with self.assertRaisesRegex(APKManagerError, "unauthorized"):
                self.manager.install_apk("SERIAL", self.apk)
        self.assertEqual(run.call_count, 1)

    def test_package_info_extracts_metadata(self):
        listing = ("package:com.example.app\n", "", 0)
        dump = ("versionCode=42 minSdk=23 targetSdk=34\nversionName=1.2.3\n"
                "firstInstallTime=2025-01-02 03:04:05\nlastUpdateTime=2025-02-03 04:05:06\n")
        with patch.object(APKManager, "_run", side_effect=[("device\n", "", 0), listing,
                                                               (dump, "", 0)]):
            info = self.manager.package_info("SERIAL", "com.example.app")
        self.assertEqual(info.version_name, "1.2.3")
        self.assertEqual(info.version_code, "42")

    def test_rejects_package_injection(self):
        with patch.object(self.manager, "_require_device") as require, patch.object(APKManager, "_run") as run:
            with self.assertRaises(APKManagerError):
                self.manager.uninstall_user_app("SERIAL", "com.example.app;reboot")
        require.assert_not_called()
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
