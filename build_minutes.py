#!/usr/bin/env python3

import argparse
import json
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT_FIELDS = {
    "title", "meeting", "overview", "topics", "decisions", "action_items",
    "open_questions", "risks", "next_meeting",
}
MEETING_FIELDS = {
    "date", "time", "location", "participants", "absentees", "facilitator", "note_taker",
}
PRIORITIES = {"high", "medium", "low"}
STATUSES = {"not_started", "in_progress", "done", "blocked"}
PRIORITY_LABELS = {"high": "高", "medium": "中", "low": "低"}
STATUS_LABELS = {"not_started": "待开始", "in_progress": "进行中", "done": "已完成", "blocked": "受阻"}


class ContractError(Exception):
    pass


def clean_text(value, field, errors, required=False):
    if value is None:
        if required:
            errors.append(f"{field} 不能为空")
        return None
    if not isinstance(value, str):
        errors.append(f"{field} 必须是字符串或 null")
        return None
    text = " ".join(value.split())
    if required and not text:
        errors.append(f"{field} 不能为空字符串")
    return text or None


def clean_list(value, field, errors):
    if value is None:
        return []
    if not isinstance(value, list):
        errors.append(f"{field} 必须是数组")
        return []
    result = []
    for index, item in enumerate(value):
        text = clean_text(item, f"{field}[{index}]", errors, required=True)
        if text is not None:
            result.append(text)
    return result


def clean_nullable_list(value, field, errors):
    if value is None:
        return None
    return clean_list(value, field, errors)


def check_fields(value, allowed, field, errors):
    if not isinstance(value, dict):
        errors.append(f"{field} 必须是对象")
        return False
    unknown = sorted(set(value) - allowed)
    if unknown:
        errors.append(f"{field} 包含未知字段：{', '.join(unknown)}")
    return True


def normalize_meeting(raw, errors):
    if raw is None:
        raw = {}
    if not check_fields(raw, MEETING_FIELDS, "meeting", errors):
        return {}
    result = {}
    for key in ("date", "time", "location", "facilitator", "note_taker"):
        result[key] = clean_text(raw.get(key), f"meeting.{key}", errors)
    for key in ("participants", "absentees"):
        result[key] = clean_list(raw.get(key), f"meeting.{key}", errors)
    return result


def normalize_topics(raw, errors):
    items = raw if raw is not None else []
    if not isinstance(items, list):
        errors.append("topics 必须是数组")
        return []
    result = []
    for index, item in enumerate(items):
        field = f"topics[{index}]"
        if not check_fields(item, {"topic", "discussion", "summary"}, field, errors):
            continue
        result.append({
            "topic": clean_text(item.get("topic"), f"{field}.topic", errors, required=True),
            "discussion": clean_list(item.get("discussion"), f"{field}.discussion", errors),
            "summary": clean_text(item.get("summary"), f"{field}.summary", errors),
        })
    return result


def normalize_decisions(raw, errors):
    if not isinstance(raw, list):
        errors.append("decisions 必须是数组")
        return []
    result = []
    for index, item in enumerate(raw):
        field = f"decisions[{index}]"
        if not check_fields(item, {"decision", "rationale", "evidence"}, field, errors):
            continue
        result.append({
            "decision": clean_text(item.get("decision"), f"{field}.decision", errors, required=True),
            "rationale": clean_text(item.get("rationale"), f"{field}.rationale", errors),
            "evidence": clean_text(item.get("evidence"), f"{field}.evidence", errors, required=True),
        })
    return result


def normalize_actions(raw, errors):
    if not isinstance(raw, list):
        errors.append("action_items 必须是数组")
        return []
    fields = {"task", "owner", "due_date", "due_text", "priority", "status", "dependencies", "evidence"}
    result = []
    for index, item in enumerate(raw):
        field = f"action_items[{index}]"
        if not check_fields(item, fields, field, errors):
            continue
        normalized = {
            "task": clean_text(item.get("task"), f"{field}.task", errors, required=True),
            "owner": clean_text(item.get("owner"), f"{field}.owner", errors),
            "due_date": clean_text(item.get("due_date"), f"{field}.due_date", errors),
            "due_text": clean_text(item.get("due_text"), f"{field}.due_text", errors),
            "priority": clean_text(item.get("priority"), f"{field}.priority", errors),
            "status": clean_text(item.get("status"), f"{field}.status", errors),
            "dependencies": clean_nullable_list(item.get("dependencies"), f"{field}.dependencies", errors),
            "evidence": clean_text(item.get("evidence"), f"{field}.evidence", errors, required=True),
        }
        if normalized["due_date"]:
            try:
                parsed = date.fromisoformat(normalized["due_date"])
                if parsed.isoformat() != normalized["due_date"]:
                    raise ValueError
            except ValueError:
                errors.append(f"{field}.due_date 必须采用 YYYY-MM-DD 格式且为有效日期")
        if normalized["priority"] is not None and normalized["priority"] not in PRIORITIES:
            errors.append(f"{field}.priority 必须是 high、medium、low 或 null")
        if normalized["status"] is not None and normalized["status"] not in STATUSES:
            errors.append(f"{field}.status 必须是 not_started、in_progress、done、blocked 或 null")
        result.append(normalized)
    return result


def normalize_questions(raw, errors):
    items = raw if raw is not None else []
    if not isinstance(items, list):
        errors.append("open_questions 必须是数组")
        return []
    result = []
    for index, item in enumerate(items):
        field = f"open_questions[{index}]"
        if not check_fields(item, {"question", "owner", "evidence"}, field, errors):
            continue
        result.append({
            "question": clean_text(item.get("question"), f"{field}.question", errors, required=True),
            "owner": clean_text(item.get("owner"), f"{field}.owner", errors),
            "evidence": clean_text(item.get("evidence"), f"{field}.evidence", errors, required=True),
        })
    return result


def normalize(raw):
    errors = []
    if not check_fields(raw, ROOT_FIELDS, "根对象", errors):
        raise ContractError("；".join(errors))
    result = {
        "title": clean_text(raw.get("title"), "title", errors, required=True),
        "meeting": normalize_meeting(raw.get("meeting"), errors),
        "overview": clean_text(raw.get("overview"), "overview", errors, required=True),
        "topics": normalize_topics(raw.get("topics"), errors),
        "decisions": normalize_decisions(raw.get("decisions"), errors),
        "action_items": normalize_actions(raw.get("action_items"), errors),
        "open_questions": normalize_questions(raw.get("open_questions"), errors),
        "risks": clean_list(raw.get("risks"), "risks", errors),
        "next_meeting": clean_text(raw.get("next_meeting"), "next_meeting", errors),
    }
    if errors:
        raise ContractError("；".join(errors))
    return result


def display(value):
    return value if value else "未明确"


def cell(value):
    return display(value).replace("\\", "\\\\").replace("|", "\\|")


def render_markdown(data):
    meeting = data["meeting"]
    lines = [
        f"# {data['title']}",
        "",
        "## 会议信息",
        "",
        f"- 日期：{display(meeting.get('date'))}",
        f"- 时间：{display(meeting.get('time'))}",
        f"- 地点：{display(meeting.get('location'))}",
        f"- 参会人员：{'、'.join(meeting.get('participants', [])) or '未明确'}",
        f"- 缺席人员：{'、'.join(meeting.get('absentees', [])) or '未明确'}",
        f"- 主持人：{display(meeting.get('facilitator'))}",
        f"- 记录人：{display(meeting.get('note_taker'))}",
        "",
        "## 摘要",
        "",
        data["overview"],
        "",
        "## 讨论与议题小结",
        "",
    ]
    if not data["topics"]:
        lines.append("原始记录中未单独整理讨论主题。")
    for index, topic in enumerate(data["topics"], 1):
        lines.extend([f"### {index}. {topic['topic']}", ""])
        for point in topic["discussion"]:
            lines.append(f"- {point}")
        lines.append(f"- 议题小结：{display(topic['summary'])}")
        lines.append("")
    lines.extend(["", "## 决策", ""])
    if not data["decisions"]:
        lines.append("原始记录中未明确记录决策。")
    for index, decision in enumerate(data["decisions"], 1):
        lines.append(f"{index}. {decision['decision']}")
        if decision["rationale"]:
            lines.append(f"   - 决策原因：{decision['rationale']}")
        lines.append(f"   - 原文依据：{decision['evidence']}")
    lines.extend(["", "## 待办事项", ""])
    if data["action_items"]:
        lines.extend([
            "| 编号 | 待办 | 负责人 | 截止日期 | 原文时间 | 优先级 | 状态 | 依赖 | 原文依据 |",
            "|---|---|---|---|---|---|---|---|---|",
        ])
        for index, action in enumerate(data["action_items"], 1):
            if action["dependencies"] is None:
                dependencies = "未明确"
            else:
                dependencies = "；".join(action["dependencies"]) or "无"
            priority = PRIORITY_LABELS.get(action["priority"], "未明确")
            status = STATUS_LABELS.get(action["status"], "未明确")
            values = [
                str(index), action["task"], display(action["owner"]), display(action["due_date"]),
                display(action["due_text"]), priority, status, dependencies, action["evidence"],
            ]
            lines.append("| " + " | ".join(cell(value) for value in values) + " |")
    else:
        lines.append("原始记录中未明确记录待办事项。")
    lines.extend(["", "## 未决问题", ""])
    if not data["open_questions"]:
        lines.append("原始记录中未明确记录未决问题。")
    for index, question in enumerate(data["open_questions"], 1):
        lines.extend([
            f"{index}. {question['question']}",
            f"   - 后续确认人：{display(question['owner'])}",
            f"   - 原文依据：{question['evidence']}",
        ])
    lines.extend(["", "## 风险", ""])
    if data["risks"]:
        lines.extend(f"- {risk}" for risk in data["risks"])
    else:
        lines.append("原始记录中未明确记录风险。")
    lines.extend(["", "## 下次会议", "", display(data["next_meeting"]), ""])
    return "\n".join(lines)


def stage_file(path, content):
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
    ) as handle:
        handle.write(content)
        return Path(handle.name)


def write_pair(json_path, markdown_path, json_content, markdown_content):
    staged = []
    backups = {}
    published = []
    try:
        staged = [
            (json_path, stage_file(json_path, json_content)),
            (markdown_path, stage_file(markdown_path, markdown_content)),
        ]
        for target, _ in staged:
            if target.exists():
                with tempfile.NamedTemporaryFile(dir=target.parent, prefix=f".{target.name}.backup.", delete=False) as handle:
                    backup = Path(handle.name)
                os.replace(target, backup)
                backups[target] = backup
        for target, temporary in staged:
            os.replace(temporary, target)
            published.append(target)
    except Exception:
        for target in reversed(published):
            if target.exists():
                target.unlink()
        for target, backup in backups.items():
            if backup.exists():
                os.replace(backup, target)
        raise
    finally:
        for _, temporary in staged:
            if temporary.exists():
                temporary.unlink()
        for backup in backups.values():
            if backup.exists():
                backup.unlink()


def build(input_path, output_dir, force=False):
    try:
        raw = json.loads(input_path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ContractError(f"输入不是合法 JSON：第 {exc.lineno} 行第 {exc.colno} 列，{exc.msg}") from exc
    data = normalize(raw)
    markdown = render_markdown(data)
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "meeting-minutes.json"
    markdown_path = output_dir / "meeting-minutes.md"
    existing = [str(path) for path in (markdown_path, json_path) if path.exists()]
    if existing and not force:
        raise ContractError(f"输出文件已存在：{', '.join(existing)}；确认覆盖时请使用 --force")
    write_pair(
        json_path,
        markdown_path,
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        markdown,
    )
    return markdown_path, json_path


def main():
    parser = argparse.ArgumentParser(description="校验会议纪要中间 JSON，并生成规范化的 Markdown 和 JSON 文件。")
    parser.add_argument("--input", required=True, type=Path, help="会议纪要中间 JSON 文件路径")
    parser.add_argument("--output-dir", required=True, type=Path, help="输出目录")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的 meeting-minutes.md 和 meeting-minutes.json")
    args = parser.parse_args()
    try:
        markdown_path, json_path = build(args.input, args.output_dir, args.force)
    except (ContractError, OSError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    result = {"status": "success", "data": {"markdown": str(markdown_path), "json": str(json_path)}}
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
