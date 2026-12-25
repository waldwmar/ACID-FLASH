from __future__ import annotations

import subprocess
import unittest
from unittest.mock import Mock

from src.core.adb_connection_manager import ADBConnectionManager
from src.core.bugreport_inspector import BugreportInspector
from src.core.perfetto_recorder import PerfettoRecorder


class V052PerfettoCategoryTests(unittest.TestCase):
    def test_available_categories_are_parsed_and_allowlisted(self):
        runner = Mock(return_value=subprocess.CompletedProcess(
            [], 0,
            "Available categories:\n  gfx - Graphics\n  sched - CPU scheduling\n  camera - camera\n  unknown_category - OEM extra\n",
            "",
        ))
        recorder = PerfettoRecorder("adb", runner=runner)
        categories = recorder.available_categories("SERIAL-A")
        self.assertEqual(categories, ("gfx", "sched", "camera"))
        self.assertEqual(runner.call_args.args[0], [
            "adb", "-s", "SERIAL-A", "shell", "atrace", "--list_categories"
        ])

    def test_available_categories_reject_empty_or_invalid_device_output(self):
        runner = Mock(return_value=subprocess.CompletedProcess([], 0, "not a category list", ""))
        recorder = PerfettoRecorder("adb", runner=runner)
        with self.assertRaisesRegex(Exception, "nevrátilo rozpoznatelné"):
            recorder.available_categories("SERIAL-A")


class V052ADBHealthTests(unittest.TestCase):
    def test_health_check_reports_enabled_mdns_and_connect_pairing_counts_without_mutation(self):
        def runner(argv, **kwargs):
            if argv[-1] == "server-status":
                return subprocess.CompletedProcess(argv, 0,
                    'version: "37.0.3"\nmdns_enabled: true\nmdns_backend: LIBADBMDNS\n', "")
            if argv[-2:] == ["mdns", "check"]:
                return subprocess.CompletedProcess(argv, 0, "mdns daemon version 1", "")
            if argv[-2:] == ["mdns", "services"]:
                return subprocess.CompletedProcess(argv, 0,
                    "adb-A _adb-tls-connect._tcp 192.168.1.10:37123\n"
                    "adb-B _adb-tls-pairing._tcp 192.168.1.10:38123\n", "")
            raise AssertionError(f"Unexpected command: {argv}")

        manager = ADBConnectionManager("adb", runner=runner)
        health = manager.health_check()
        self.assertTrue(health.mdns_enabled)
        self.assertEqual(health.tls_connect_services, 1)
        self.assertEqual(health.tls_pairing_services, 1)
        rendered = health.render_text()
        self.assertIn("TLS connect služby: 1", rendered)
        self.assertIn("nic nepáruje ani nepřipojuje", rendered)

    def test_health_check_warns_when_mdns_disabled_and_pairing_only(self):
        calls = []
        def runner(argv, **kwargs):
            calls.append(argv)
            if argv[-1] == "server-status":
                return subprocess.CompletedProcess(argv, 0, "mdns_enabled: false\n", "")
            if argv[-2:] == ["mdns", "check"]:
                return subprocess.CompletedProcess(argv, 0, "daemon available", "")
            if argv[-2:] == ["mdns", "services"]:
                return subprocess.CompletedProcess(argv, 0,
                    "adb-B _adb-tls-pairing._tcp 192.168.1.10:38123\n", "")
            raise AssertionError(f"Unexpected command: {argv}")
        health = ADBConnectionManager("adb", runner=runner).health_check()
        self.assertEqual(health.tls_connect_services, 0)
        self.assertEqual(health.tls_pairing_services, 1)
        self.assertTrue(any("vypnuté mDNS" in item for item in health.diagnostics))
        self.assertTrue(any("pairing služby" in item for item in health.diagnostics))
        self.assertEqual(calls, [
            ["adb", "server-status"], ["adb", "mdns", "check"], ["adb", "mdns", "services"]
        ])

    def test_health_check_survives_mdns_subcommand_failures(self):
        def runner(argv, **kwargs):
            if argv[-1] == "server-status":
                return subprocess.CompletedProcess(argv, 0, "mdns_enabled: true\n", "")
            return subprocess.CompletedProcess(argv, 1, "", "mDNS unsupported")
        health = ADBConnectionManager("adb", runner=runner).health_check()
        self.assertEqual(health.discovered_services, 0)
        self.assertTrue(any("check se nezdařil" in item for item in health.diagnostics))
        self.assertTrue(any("Seznam mDNS služeb nelze načíst" in item for item in health.diagnostics))


class V052ANRTimelineTests(unittest.TestCase):
    def test_merges_logcat_anr_and_am_anr_and_matches_main_thread_by_pid(self):
        report = """01-02 03:04:05.001  100 200 I am_anr: [0,1234,com.example.app,123,executing service com.example.app/.SyncService]
01-02 03:04:05.002  100 200 E ActivityManager: ANR in com.example.app
01-02 03:04:05.003  100 200 E ActivityManager: PID: 1234
01-02 03:04:05.004  100 200 E ActivityManager: Reason: Input dispatching timed out
----- pid 1234 at 2026-01-02 03:04:05 -----
Cmd line: com.example.app
DALVIK THREADS (12):
  "main" prio=5 tid=1 Native
    at java.lang.Thread.sleep(Native Method)
----- end 1234 -----
"""
        events = BugreportInspector._extract_anr_timeline(report)
        self.assertEqual(len(events), 1)
        event = events[0]
        self.assertEqual(event.package, "com.example.app")
        self.assertEqual(event.pid, 1234)
        self.assertIn("am_anr", event.source)
        self.assertIn("ANR in", event.source)
        self.assertIn("Input dispatching timed out", event.reason)
        self.assertTrue(event.stack_excerpt.lstrip().startswith('"main"'))
        self.assertNotIn("----- end", event.stack_excerpt)

    def test_anr_without_pid_or_unique_package_stack_does_not_guess(self):
        report = """01-02 03:04:05.001 E ActivityManager: ANR in com.example.app
01-02 03:04:05.002 E ActivityManager: Reason: Input dispatching timed out
----- pid 1001 at 2026-01-02 03:00:00 -----
Cmd line: com.example.app
  "main" prio=5 tid=1 Native
----- end 1001 -----
----- pid 1002 at 2026-01-02 03:01:00 -----
Cmd line: com.example.app
  "main" prio=5 tid=1 Native
----- end 1002 -----
"""
        events = BugreportInspector._extract_anr_timeline(report)
        self.assertEqual(len(events), 1)
        self.assertIsNone(events[0].pid)
        self.assertEqual(events[0].stack_excerpt, "")

    def test_distinct_anrs_for_same_package_keep_separate_pids(self):
        report = """01-02 03:04:05.001 I am_anr: [0,1001,com.example.app,10,reason one]
01-02 03:06:05.001 I am_anr: [0,1002,com.example.app,10,reason two]
"""
        events = BugreportInspector._extract_anr_timeline(report)
        self.assertEqual([event.pid for event in events], [1001, 1002])


if __name__ == "__main__":
    unittest.main()
