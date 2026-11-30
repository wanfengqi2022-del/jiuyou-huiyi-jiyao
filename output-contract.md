# 中间 JSON 输出契约

Agent 将会议原文分析为下述 JSON，再交给生成脚本。JSON 必须是对象，不得包裹 Markdown 代码围栏。

## 完整示例

```json
{
  "title": "产品发布评审会纪要",
  "meeting": {
    "date": "2026-11-25",
    "time": "14:00-15:00",
    "location": "线上会议",
    "participants": ["张三", "李四"],
    "absentees": [],
    "facilitator": "张三",
    "note_taker": null
  },
  "overview": "会议确认发布范围，并安排上线前清单更新。",
  "topics": [
    {
      "topic": "发布范围",
      "discussion": ["讨论了未验收功能是否进入本期。"],
      "summary": "最终倾向缩小本期范围。"
    }
  ],
  "decisions": [
    {
      "decision": "本期发布仅包含已验收功能。",
      "rationale": "避免未验证功能影响发布稳定性。",
      "evidence": "张三：这期只发已经验收的功能。李四：同意，就这么定。"
    }
  ],
  "action_items": [
    {
      "task": "更新发布清单并移除未验收功能",
      "owner": "李四",
      "due_date": null,
      "due_text": "明天下午六点前",
      "priority": "high",
      "status": null,
      "dependencies": null,
      "evidence": "张三：李四明天下午六点前把发布清单改好。李四：收到。"
    }
  ],
  "open_questions": [
    {
      "question": "延后功能是否进入下一版本？",
      "owner": null,
      "evidence": "这些功能下个版本是否一定带上，还要再确认。"
    }
  ],
  "risks": ["张三明确指出，验收结果延迟可能影响发布清单更新。"],
  "next_meeting": "2026-11-27 10:00"
}
```

## 字段规则

| 字段 | 类型 | 要求 |
|------|------|------|
| `title` | string | 必填，简洁描述会议主题 |
| `meeting` | object | 可选；包含日期、时间、地点、参会人、缺席人、主持人、记录人 |
| `overview` | string | 必填，概述目标和整体结果 |
| `topics` | array | 可选；每项含 `topic`、`discussion`、`summary` |
| `decisions` | array | 必填，可为空；只收录明确达成的决定 |
| `action_items` | array | 必填，可为空；只收录已承诺、接受或指派的行动 |
| `open_questions` | array | 可选；记录仍需回答的问题 |
| `risks` | string array | 可选；只记录原文明确提及的风险 |
| `next_meeting` | string/null | 可选；保留原文可确定的下次会议信息 |

### 议题小结与决策

- `topics[].summary` 是不带决策确定性的议题小结，可使用“倾向”“讨论了”等措辞。
- 最终决策必须统一写入 `decisions`，不得只出现在议题小结中。
- 每项决策包含必填的 `decision`、可选的 `rationale` 和必填的 `evidence`。
- 决策依据必须体现同意、通过、确认或等价语义；单纯提议不算决策。

### 待办事项

每项包含：

- `task`：必填，以动作开头，结果可检查。
- `owner`：负责人姓名或角色；未知为 `null`，不得写“某人”来掩盖推测。
- `due_date`：明确的公历日期，格式为 `YYYY-MM-DD`；无法确定完整日期时为 `null`。
- `due_text`：忠实保留原文时间表达，如“下周五”“月底”；未知为 `null`。
- `priority`：`high`、`medium`、`low` 或 `null`。仅原文明确或可无损映射时填写。
- `status`：`not_started`、`in_progress`、`done`、`blocked` 或 `null`；原文未说明进度时为 `null`。
- `dependencies`：字符串数组或 `null`。原文明确无依赖时用 `[]`，未提及时用 `null`，不得将两者混同。
- `evidence`：必填，支持任务、承诺或指派及归属的简短原文依据。

建议某人做某事不等于正式待办。原文必须有负责人接受、明确指派、承诺或等价表述。已完成事项若纳入行动列表，应如实标为 `done`，不得默认改成未开始。

“下周五”不能自行换算为具体日期。只有会议日期和相对日期语义都明确、且用户需要日期换算时，Agent 才可同时填写 `due_text` 与计算后的 `due_date`，并复核换算结果。

### 未决问题

每项包含 `question`、`owner` 和 `evidence`。`owner` 表示后续确认人，只有原文明确指定时填写，否则为 `null`；`question` 与 `evidence` 必填。

## 缺失值与忠实性

- 除 `dependencies` 外，可选数组未知或为空时使用 `[]`；可选字符串和任务状态未知时使用 `null`。
- `evidence` 用于追溯，不得伪造逐字引文；无法逐字摘录时使用忠实转述，不添加引号伪装原话。
- 后续发言修改决策、负责人或日期时，以最终表述为准，并保留能体现最终结果的依据。
- 不将未决问题写成决策，不把建议性行动写成正式待办，不把分析推断的风险写成原文事实。
