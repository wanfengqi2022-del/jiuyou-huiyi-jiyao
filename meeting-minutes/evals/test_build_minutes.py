import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build_minutes.py"
SPEC = importlib.util.spec_from_file_location("build_minutes", SCRIPT)
BUILD_MINUTES = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILD_MINUTES)


class BuildMinutesTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def run_script(self, payload, output_name="output", cwd=None, raw_text=None):
        input_path = self.root / f"{output_name}-input.json"
        input_path.write_text(raw_text if raw_text is not None else json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        command = [sys.executable, str(SCRIPT), "--input", str(input_path), "--output-dir", str(self.root / output_name)]
        return subprocess.run(command, cwd=cwd or self.root, capture_output=True, text=True)

    def minimal_payload(self):
        return {
            "title": "TEST DATA ONLY - 项目同步会",
            "overview": "TEST DATA ONLY - 同步项目状态。",
            "decisions": [],
            "action_items": [],
        }

    def test_full_minutes_and_relative_date(self):
        payload = self.minimal_payload()
        payload.update({
            "meeting": {
                "date": "2026-11-25",
                "participants": ["张三", "李四"],
                "facilitator": "张三",
            },
            "topics": [{"topic": "发布范围", "discussion": ["讨论未验收功能"], "summary": "倾向缩小范围"}],
            "decisions": [{"decision": "仅发布已验收功能", "rationale": "降低风险", "evidence": "张三：只发已验收功能。李四：同意。"}],
            "action_items": [{
                "task": "更新发布清单",
                "owner": "李四",
                "due_date": None,
                "due_text": "下周五",
                "priority": "high",
                "status": "in_progress",
                "dependencies": ["验收完成"],
                "evidence": "李四：我下周五前更新清单。",
            }],
            "open_questions": [{"question": "下一版范围是什么", "owner": None, "evidence": "下一版范围待确认"}],
            "risks": ["张三：验收延期会影响发布。"],
            "next_meeting": "下周一 10:00",
        })
        result = self.run_script(payload)
        self.assertEqual(result.returncode, 0, result.stderr)
        status = json.loads(result.stdout)
        markdown_path = Path(status["data"]["markdown"])
        json_path = Path(status["data"]["json"])
        markdown = markdown_path.read_text(encoding="utf-8")
        normalized = json.loads(json_path.read_text(encoding="utf-8"))
        self.assertIn("仅发布已验收功能", markdown)
        self.assertIn("下周五", markdown)
        self.assertIn("进行中", markdown)
        self.assertIn("议题小结", markdown)
        self.assertIn("TEST DATA ONLY", markdown)
        self.assertIsNone(normalized["action_items"][0]["due_date"])
        self.assertEqual(normalized["meeting"]["absentees"], [])

    def test_missing_information_is_not_invented(self):
        payload = self.minimal_payload()
        payload["action_items"] = [{"task": "补充测试", "evidence": "李四：我来补充测试。"}]
        result = self.run_script(payload)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = self.root / "output"
        markdown = (output / "meeting-minutes.md").read_text(encoding="utf-8")
        normalized = json.loads((output / "meeting-minutes.json").read_text(encoding="utf-8"))
        self.assertIn("未明确", markdown)
        self.assertNotIn("待开始", markdown)
        self.assertIn("原始记录中未明确记录决策", markdown)
        action = normalized["action_items"][0]
        self.assertIsNone(action["owner"])
        self.assertIsNone(action["due_date"])
        self.assertIsNone(action["status"])
        self.assertIsNone(action["dependencies"])

    def test_explicit_empty_dependencies_remain_empty(self):
        payload = self.minimal_payload()
        payload["action_items"] = [{"task": "补充测试", "dependencies": [], "evidence": "李四：我独立补充测试，无依赖。"}]
        result = self.run_script(payload)
        self.assertEqual(result.returncode, 0, result.stderr)
        normalized = json.loads((self.root / "output" / "meeting-minutes.json").read_text(encoding="utf-8"))
        markdown = (self.root / "output" / "meeting-minutes.md").read_text(encoding="utf-8")
        self.assertEqual(normalized["action_items"][0]["dependencies"], [])
        self.assertIn("| 无 |", markdown)

    def test_invalid_date_and_enum_fail_without_output(self):
        payload = self.minimal_payload()
        payload["action_items"] = [{
            "task": "更新文档",
            "due_date": "下周五",
            "priority": "urgent",
            "evidence": "下周五前更新",
        }]
        result = self.run_script(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("due_date", result.stderr)
        self.assertIn("priority", result.stderr)
        self.assertFalse((self.root / "output" / "meeting-minutes.md").exists())

    def test_malformed_json_and_missing_file_fail(self):
        result = self.run_script(None, raw_text="{broken")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("合法 JSON", result.stderr)
        missing = subprocess.run(
            [sys.executable, str(SCRIPT), "--input", str(self.root / "missing.json"), "--output-dir", str(self.root / "missing")],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("error", missing.stderr)

    def test_table_escaping_and_arbitrary_cwd(self):
        payload = self.minimal_payload()
        payload["action_items"] = [{
            "task": "核对 A|B 方案",
            "owner": "张|三",
            "evidence": "核对 A\\|B 方案",
        }]
        other_cwd = self.root / "other-cwd"
        other_cwd.mkdir()
        result = self.run_script(payload, cwd=other_cwd)
        self.assertEqual(result.returncode, 0, result.stderr)
        markdown = (self.root / "output" / "meeting-minutes.md").read_text(encoding="utf-8")
        self.assertIn("A\\|B", markdown)
        self.assertIn("张\\|三", markdown)
        self.assertIn("A\\\\\\|B", markdown)
        self.assertNotIn("张\\\\|三", markdown)

    def test_existing_output_requires_force(self):
        payload = self.minimal_payload()
        first = self.run_script(payload)
        self.assertEqual(first.returncode, 0, first.stderr)
        second_input = self.root / "second.json"
        second_input.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        base_command = [sys.executable, str(SCRIPT), "--input", str(second_input), "--output-dir", str(self.root / "output")]
        second = subprocess.run(base_command, capture_output=True, text=True)
        self.assertNotEqual(second.returncode, 0)
        self.assertIn("--force", second.stderr)
        third = subprocess.run(base_command + ["--force"], capture_output=True, text=True)
        self.assertEqual(third.returncode, 0, third.stderr)

    def test_second_file_failure_restores_previous_outputs(self):
        output = self.root / "output"
        output.mkdir()
        json_path = output / "meeting-minutes.json"
        markdown_path = output / "meeting-minutes.md"
        json_path.write_text("old json", encoding="utf-8")
        markdown_path.write_text("old markdown", encoding="utf-8")
        original_replace = os.replace

        def fail_markdown_publish(source, target):
            source_name = Path(source).name
            is_new_markdown = source_name.startswith(".meeting-minutes.md.") and ".backup." not in source_name
            if is_new_markdown and Path(target) == markdown_path:
                raise OSError("TEST DATA ONLY - injected failure")
            return original_replace(source, target)

        with mock.patch.object(BUILD_MINUTES.os, "replace", side_effect=fail_markdown_publish):
            with self.assertRaises(OSError):
                BUILD_MINUTES.write_pair(json_path, markdown_path, "new json", "new markdown")
        self.assertEqual(json_path.read_text(encoding="utf-8"), "old json")
        self.assertEqual(markdown_path.read_text(encoding="utf-8"), "old markdown")
        self.assertCountEqual(list(output.iterdir()), [json_path, markdown_path])


if __name__ == "__main__":
    unittest.main()
