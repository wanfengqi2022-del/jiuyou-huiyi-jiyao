# 会议纪要整理助手 jiuyou-huiyi-jiyao

> 把冗长、散乱的会议文字整理成可核对、可执行、可继续处理的会议纪要。

本项目是华为 × 小红书 Skill 创新赛参赛作品「会议纪要整理助手」，Skill ID：`jiuyou-huiyi-jiyao`，版本 1.0.0。
2026 年 11 月 25 日已在华为云 Skill 市场与小红书 Skill 市场上线，8 项测试全部通过。

## 能做什么

输入会议原始记录或转写稿，输出结构化会议纪要：

- 会议摘要（目标与整体结果，不按发言顺序复述）
- 讨论议题小结、最终决策、待办事项（含负责人、截止时间）
- 未决问题与风险
- Markdown 与 JSON 双格式输出，内容一致

## 关键约束（写进 Skill 的）

- 只有文字稿才是事实来源，不用外部知识补齐会议事实
- 建议、意向和争论不能写成决策；待办必须有原文依据
- 未明确的信息用 `null`，不臆测负责人、日期、结论与风险
- 每条决策、待办和未决问题都带简短原文依据，便于回溯

## 怎么用

1. 把会议文字粘贴给 Agent，或指定 TXT / Markdown 文件（PDF、Word 先提取文字；音视频先转写）。
2. Agent 按 `references/output-contract.md` 的契约构造中间 JSON。
3. 运行校验与生成脚本：

```bash
python3 scripts/build_minutes.py --input <中间JSON路径> --output-dir <输出目录>
```

脚本零第三方依赖，生成 `meeting-minutes.md` 与 `meeting-minutes.json`，校验失败时修正 JSON 后重试，不绕过校验。

## 目录结构

```
meeting-minutes/
├── SKILL.md                    # Skill 定义与工作流
├── references/
│   └── output-contract.md      # 中间 JSON 的完整字段、示例与语义约束
├── scripts/
│   └── build_minutes.py        # 零第三方依赖的校验与双格式生成脚本
└── evals/
    ├── test_build_minutes.py   # 自动化测试
    └── semantic-cases.md       # 语义用例
```

## 测试

`evals/test_build_minutes.py`：8 项测试全部通过（2026-11-25）。

## 许可与说明

- 作者：九幽
- 参赛活动：华为 × 小红书 Skill 创新赛
- 本仓库仅含 Skill 本身的代码与文档；会议内容由使用者自行提供，不含任何真实会议数据。

---
*说明：本文件由助手 2026-11-30 根据本地包 `~/workspace/meeting-minutes-jiuyou.zip`（2026-11-25 打包，含 SKILL.md、scripts/build_minutes.py、evals）整理，仅供提交华为开发者作品展览馆时使用；公开仓库已于 2026-11-30 建立：https://github.com/wanfengqi2022-del/jiuyou-huiyi-jiyao。*
