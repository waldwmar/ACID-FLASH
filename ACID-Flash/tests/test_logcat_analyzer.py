from __future__ import annotations

import unittest

from src.core.logcat_analyzer import AndroidLogcatAnalyzer, LogcatAnalysisError


class LogcatAnalyzerTests(unittest.TestCase):
    def setUp(self):
        self.analyzer = AndroidLogcatAnalyzer()

    def test_detects_java_crash_and_extracts_process_and_stack_evidence(self):
        text = "\n".join([
            "12-25 12:00:00.001  1234  1234 E AndroidRuntime: FATAL EXCEPTION: main",
            "12-25 12:00:00.002  1234  1234 E AndroidRuntime: Process: com.example.app, PID: 1234",
            "12-25 12:00:00.003  1234  1234 E AndroidRuntime: java.lang.IllegalStateException: bad state",
            "12-25 12:00:00.004  1234  1234 E AndroidRuntime:     at com.example.app.MainActivity.onCreate(MainActivity.java:12)",
            "12-25 12:00:00.005  4321  4321 I ActivityManager: Start proc",
        ])
        report = self.analyzer.analyze(text)
        self.assertEqual(len(report.issues), 1)
        issue = report.issues[0]
        self.assertEqual(issue.category, "JAVA_CRASH")
        self.assertEqual(issue.process, "com.example.app")
        self.assertEqual(len(issue.evidence), 4)
        self.assertEqual(report.parsed_line_count, 5)
        self.assertEqual(report.error_line_count, 4)

    def test_detects_anr_native_crash_watchdog_oom_and_permission_denial(self):
        rows = [
            "12-25 12:00:00.001  1  1 E ActivityManager: ANR in com.example.app",
            "12-25 12:00:00.002  2  2 F libc: Fatal signal 11 (SIGSEGV)",
            "12-25 12:00:00.003  3  3 E Watchdog: WATCHDOG KILLING SYSTEM PROCESS",
            "12-25 12:00:00.004  4  4 E AndroidRuntime: java.lang.OutOfMemoryError: failed",
            "12-25 12:00:00.005  5  5 W ActivityManager: Permission Denial: opening provider",
        ]
        report = self.analyzer.analyze("\n".join(rows))
        self.assertEqual([item.category for item in report.issues], [
            "ANR", "NATIVE_CRASH", "WATCHDOG", "OUT_OF_MEMORY", "PERMISSION_DENIAL"
        ])
        self.assertEqual(report.critical_count, 3)
        self.assertEqual(report.warning_count, 1)

    def test_unrecognized_logs_do_not_claim_that_device_is_healthy(self):
        report = self.analyzer.analyze("12-25 12:00:00.001  123  123 I ActivityManager: service started")
        self.assertEqual(report.issues, ())
        self.assertIn("Neznamená to, že je zařízení bez problémů", report.render_text())

    def test_ignores_non_threadtime_header_lines(self):
        report = self.analyzer.analyze("ACID FLASH | LIVE LOGCAT\n====\n12-25 12:00:00.001  1  1 E Tag: error")
        self.assertEqual(report.line_count, 3)
        self.assertEqual(report.parsed_line_count, 1)

    def test_java_stack_context_does_not_cross_an_intervening_tag(self):
        text = "\n".join([
            "12-25 12:00:00.001  1234  1234 E AndroidRuntime: FATAL EXCEPTION: main",
            "12-25 12:00:00.002  1234  1234 I ActivityManager: unrelated event",
            "12-25 12:00:00.003  1234  1234 E AndroidRuntime: java.lang.IllegalStateException: later error",
        ])
        report = self.analyzer.analyze(text)
        self.assertEqual(len(report.issues), 1)
        self.assertEqual(len(report.issues[0].evidence), 1)

    def test_error_lines_count_error_and_fatal_priorities(self):
        text = "\n".join([
            "12-25 12:00:00.001  1  1 E Tag: generic error",
            "12-25 12:00:00.002  1  1 F Tag: fatal event",
            "12-25 12:00:00.003  1  1 W Tag: warning",
        ])
        self.assertEqual(self.analyzer.analyze(text).error_line_count, 2)

    def test_input_size_and_line_limits_are_enforced(self):
        old_chars = self.analyzer.MAX_INPUT_CHARS
        old_lines = self.analyzer.MAX_LINES
        try:
            self.analyzer.MAX_INPUT_CHARS = 5
            with self.assertRaises(LogcatAnalysisError):
                self.analyzer.analyze("123456")
            self.analyzer.MAX_INPUT_CHARS = 100
            self.analyzer.MAX_LINES = 2
            with self.assertRaises(LogcatAnalysisError):
                self.analyzer.analyze("a\nb\nc")
        finally:
            self.analyzer.MAX_INPUT_CHARS = old_chars
            self.analyzer.MAX_LINES = old_lines

    def test_non_text_input_is_rejected(self):
        with self.assertRaises(LogcatAnalysisError):
            self.analyzer.analyze(None)

    def test_report_contains_severity_and_source_evidence(self):
        text = "12-25 12:00:00.001  100  100 E AndroidRuntime: FATAL EXCEPTION: main"
        rendered = self.analyzer.analyze(text).render_text()
        self.assertIn("KRITICKÁ", rendered)
        self.assertIn("FATAL EXCEPTION", rendered)
        self.assertIn("Analýza je heuristická", rendered)


if __name__ == "__main__":
    unittest.main()
