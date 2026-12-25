import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.apk_component_inspector import APKComponentInspector, APKComponentInspectorError


MANIFEST = '''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="com.example.audit" android:versionCode="4" android:versionName="1.2">
    <uses-sdk android:minSdkVersion="23" android:targetSdkVersion="35" />
    <uses-permission android:name="android.permission.CAMERA" />
    <permission android:name="com.example.audit.INTERNAL" android:protectionLevel="signature" />
    <application>
        <activity android:name=".MainActivity" android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
                <data android:scheme="acid" android:host="open" />
            </intent-filter>
        </activity>
        <service android:name=".PrivateService" android:exported="false" />
        <receiver android:name=".LegacyReceiver">
            <intent-filter><action android:name="com.example.ACTION" /></intent-filter>
        </receiver>
        <provider android:name=".OpenProvider" android:authorities="com.example.audit.provider" android:exported="true" />
    </application>
</manifest>'''


class APKComponentInspectorTests(unittest.TestCase):
    def test_parses_manifest_metadata_permissions_and_components(self):
        report = APKComponentInspector.parse_manifest(MANIFEST)
        self.assertEqual(report.package, "com.example.audit")
        self.assertEqual(report.version_name, "1.2")
        self.assertEqual(report.min_sdk, "23")
        self.assertIn("android.permission.CAMERA", report.permissions)
        self.assertIn("com.example.audit.INTERNAL", report.custom_permissions)
        self.assertEqual(len(report.components), 4)

    def test_exported_component_intent_filters_are_exposed_as_metadata(self):
        report = APKComponentInspector.parse_manifest(MANIFEST)
        activity = next(item for item in report.components if item.kind == "Activity")
        self.assertIs(activity.exported, True)
        self.assertIn("android.intent.action.MAIN", activity.actions)
        self.assertIn("android.intent.category.LAUNCHER", activity.categories)
        self.assertIn("acid", activity.data_schemes)
        self.assertIn("open", activity.data_hosts)

    def test_warns_about_exported_components_without_permission(self):
        report = APKComponentInspector.parse_manifest(MANIFEST)
        self.assertTrue(any("MainActivity" in warning and "exportovaný" in warning for warning in report.warnings))
        self.assertTrue(any("OpenProvider" in warning and "provider" in warning for warning in report.warnings))

    def test_missing_exported_with_intent_filter_is_unknown_and_warned(self):
        report = APKComponentInspector.parse_manifest(MANIFEST)
        receiver = next(item for item in report.components if item.kind == "Broadcast receiver")
        self.assertIsNone(receiver.exported)
        self.assertTrue(any("LegacyReceiver" in warning and "android:exported" in warning for warning in report.warnings))

    def test_sensitive_permission_is_not_called_malicious(self):
        report = APKComponentInspector.parse_manifest(MANIFEST)
        self.assertTrue(any("android.permission.CAMERA" in warning and "zkontroluj" in warning for warning in report.warnings))
        self.assertFalse(any("malware" in warning.casefold() for warning in report.warnings))

    def test_rejects_malformed_or_wrong_root_xml(self):
        with self.assertRaises(APKComponentInspectorError):
            APKComponentInspector.parse_manifest("<manifest><application>")
        with self.assertRaises(APKComponentInspectorError):
            APKComponentInspector.parse_manifest("<resources />")

    def test_inspects_text_manifest_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "AndroidManifest.xml"
            path.write_text(MANIFEST, encoding="utf-8")
            report = APKComponentInspector.inspect(path)
            self.assertEqual(report.package, "com.example.audit")

    def test_apk_uses_apkanalyzer_without_shell(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "app.apk"
            path.write_bytes(b"not actually parsed by fake apkanalyzer")
            runner = Mock(return_value=subprocess.CompletedProcess([], 0, MANIFEST, ""))
            report = APKComponentInspector.inspect(path, apkanalyzer_path="apkanalyzer", runner=runner)
            self.assertEqual(report.package, "com.example.audit")
            self.assertEqual(runner.call_args.args[0], ["apkanalyzer", "manifest", "print", str(path.resolve())])
            self.assertFalse(runner.call_args.kwargs.get("shell", False))

    def test_apkanalyzer_failure_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "app.apk"
            path.write_bytes(b"test")
            runner = Mock(return_value=subprocess.CompletedProcess([], 1, "", "bad archive"))
            with self.assertRaisesRegex(APKComponentInspectorError, "bad archive"):
                APKComponentInspector.inspect(path, apkanalyzer_path="apkanalyzer", runner=runner)

    def test_rejects_non_apk_non_xml(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "file.zip"
            path.write_bytes(b"test")
            with self.assertRaises(APKComponentInspectorError):
                APKComponentInspector.inspect(path)


if __name__ == "__main__":
    unittest.main()
