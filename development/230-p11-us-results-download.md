# P11 外国发行人季度财报自动下载开发复核

2026 年 12 月 12 日，分支 `codex/us-sec-full-download`。起点 `de0b82d8be0f7e66f295591a83a0a59de585bb5e`，设计 `496ee94b9a95cc768dbb64f80ede85d38e759325`，实现 `1c0b8a366dea9b392ace3d8f0a2c6905c67616e4`。

## 故障与修复

- 原先只有单份 EVENT 入口。当前批量命令在官方目录中找到公告编号，对每份提交登记并验证，在 EX-99 和主文内建立报告期间索引。原文路径、来源及附件位置均可从清单追溯。
- 单一 6-K/A 曾被周期修订冲突逻辑拦截。现在按明确请求独立下载并重放，修订属性保留。年报申报及修订冲突规则不变。
- EVENT 发现补充 SEC 提交年份约束。请求、发现记录、原始提交的主文表单须相符。公告编号仅允许标准半角数字和分隔符。
- 旧状态查询先取同年最新记录，再比较公告编号，导致早期事件没有发现记录。现按编号过滤后取该编号最新记录。实查 HTHT 2021 年第一季度 `0001104659-21-071567`，返回同一编号，登记为 SOURCE_CONFIRMED，发现状态为 UNAMBIGUOUS。

## 代码复核与回归

复核范围包括事件与周期隔离、历史目录重放、跨年披露、附件优先次序、重复与预告过滤、不可变写入、失败退出、原始包复用和状态查询。新增 7 项测试。首次全仓测试 827 项通过，2 项失败。两份既有 10-K 测试使用不带 period 的观察对象。将入口校验限定到 EVENT 请求或含 6-K 系列的候选，保留原有测试及其断言。最终复跑如下。

```powershell
& .\.venv\Scripts\python.exe -X utf8 -B -m pytest -o pythonpath=src -q --tb=short --basetemp D:/Codex/FinancialFilingDataFoundation/workspace/t/m tests/unit/us_sec
& .\.venv\Scripts\python.exe -X utf8 -B -m pytest -o pythonpath=src -q --tb=short --basetemp D:/Codex/FinancialFilingDataFoundation/workspace/t/l tests
& .\.venv\Scripts\python.exe -m compileall -q src tests
.\ffdf.cmd acquire-results --help
git diff --cached --check
```

美股专项 299 项通过，全仓 829 项通过（包含专项），无跳过。编译、帮助及实现提交差异检查均成功。测试目录是本轮专用路径，复测请使用新的项目内空目录。

[HTHT 实测证据](../acceptance/41-p11-htht-results-download.md)覆盖下载和来源回放。仅在本地完成代码复核和本次指定验收，未代表独立审批或全市场验收。
