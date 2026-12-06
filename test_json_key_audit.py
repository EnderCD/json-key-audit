import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from json_key_audit import Finding, audit, main


class AuditTests(unittest.TestCase):
    def test_detects_nested_duplicate_decoded_keys_with_escaped_pointer(self):
        result = audit(r'{"a/b":{"~x":[{"z":1,"\u007a":2,"z":3}]}}')
        self.assertEqual(
            result,
            [
                Finding("/a~1b/~0x/0/z", "duplicate key (occurrence 2)"),
                Finding("/a~1b/~0x/0/z", "duplicate key (occurrence 3)"),
            ],
        )

    def test_checks_both_values_of_a_duplicate_key(self):
        result = audit('{"":{"a":NaN},"":{"a":Infinity,"b":-Infinity}}')
        self.assertEqual([finding.pointer for finding in result], ["//a", "/", "//a", "//b"])
        self.assertEqual(
            [finding.message for finding in result],
            [
                "non-finite constant NaN is not valid JSON",
                "duplicate key (occurrence 2)",
                "non-finite constant Infinity is not valid JSON",
                "non-finite constant -Infinity is not valid JSON",
            ],
        )

    def test_root_and_array_locations(self):
        self.assertEqual(audit("NaN"), [Finding("", "non-finite constant NaN is not valid JSON")])
        self.assertEqual(audit("[0, -Infinity]"), [Finding("/1", "non-finite constant -Infinity is not valid JSON")])

    def test_numbers_in_range_or_large_are_not_coerced(self):
        self.assertEqual(audit('{"large":1e9000,"int":' + "9" * 4500 + "}"), [])
        self.assertEqual(audit('{"text":"NaN","one":{"same":3},"two":{"same":4}}'), [])

    def test_other_malformed_json_is_rejected_with_position(self):
        with self.assertRaises(json.JSONDecodeError) as result:
            audit('{\n"a":1,\n}')
        self.assertGreaterEqual(result.exception.lineno, 2)


class CliTests(unittest.TestCase):
    def run_cli(self, *paths):
        return subprocess.run(
            [sys.executable, "-m", "json_key_audit", *(str(path) for path in paths)],
            cwd=Path(__file__).resolve().parent,
            capture_output=True,
            check=False,
            text=True,
            timeout=10,
        )

    def test_clean_bom_and_unicode(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data table.json"
            path.write_text('{"title":"Örnek"}', encoding="utf-8-sig")
            result = self.run_cli(path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OK", result.stdout)

    def test_findings_exit_one_and_errors_take_precedence(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.json"
            path.write_text('{"item":1,"item":NaN}', encoding="utf-8")
            result = self.run_cli(path)
            self.assertEqual(result.returncode, 1)
            self.assertIn('"/item": duplicate key', result.stderr)
            self.assertIn('"/item": non-finite constant NaN', result.stderr)
            result = self.run_cli(path, path.with_name("missing.json"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("error:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_malformed_file_has_line_and_column(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.json"
            path.write_text("[,]", encoding="utf-8")
            result = self.run_cli(path)
        self.assertEqual(result.returncode, 2)
        self.assertIn("line 1 column 2", result.stderr)

    def test_size_limit_rejects_before_parsing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.json"
            path.write_text('{"abc": true}', encoding="utf-8")
            stderr = io.StringIO()
            with patch("json_key_audit._MAX_BYTES", 4), contextlib.redirect_stderr(stderr):
                self.assertEqual(main([str(path)]), 2)
        self.assertIn("input exceeds the 4-byte limit", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
