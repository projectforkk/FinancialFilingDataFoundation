# P11 季度财报合并前复核

2026 年 12 月 12 日。起点 `31ea7abc7a0bf3d683edb6b2fa09e4e2397b69b3`，设计 `1bdc29234967449618dd4bfb192809ced7cb3751`，PDD 格式补充 `81f4fc1a8b7aa701dbbaa98bfa04f95f34034e8c`，实现 `45966607363669feec346cde4c5a27a8e411e211`。

[设计第 8.1 和 9 节](../design/41-p11-us-sec-event-download-scope.md)与[新增回归测试](../tests/unit/us_sec/test_results_guardrails.py)逐项对照如下。

| 要求 | 代码检查 | 验证 |
| --- | --- | --- |
| 排除日期及会议通知 | us_sec/results.py 的 labels 仅在标题紧邻位置判断通知措辞 | 7 类组合通知无法填补季度，后文出现电话会议章节仍保留正式业绩 |
| 区分同编号独立附件和封面引用 | index_results 保存附件位置，summarize_results 以年度、期间和类型检查编号及内容哈希 | 两份不同附件保留并触发复核，相同副本保留但不冲突，主文引用不重复计数 |
| 遇到访问限制停止批次 | us_sec/http.py 检查剩余等待预算，acquisition.py 保留终止原因，user_cli.py 据此终止循环 | 对当前目录、历史目录和原文分别模拟 403 与 429，逐次核对请求顺序、退出 6 和清单原因。等待超预算时不重试 |
| 最新定期财报排除事件 | mcp/report_safe.py 保留事件列表，latest_filing 排除事件，补齐 Q2 和 FY 顺序 | 只有事件时为空，跨年事件不覆盖年报，正常季度仍可成为最新财报 |
| 合并发布的财年和累计期 | us_sec/results.py 核验重复年份、拆开的财年末位、列日期及两组比较年份 | 5 个财年标题用例、2 个累计表头用例，拒绝年份或日期不符及只有比较列的文本 |

首轮新增 19 项，在基线下出现 15 项失败、4 项通过。后续增加 8 项测试。最终新增 27 项全通过。美股专项 326 项通过，全仓 856 项通过，专项计入全仓。编译及差异检查通过。单项故障通过本地模拟复现，不向 SEC 发起人为限流请求。

```powershell
& .\.venv\Scripts\python.exe -X utf8 -B -m pytest -o pythonpath=src -q --tb=short --basetemp D:/Codex/FinancialFilingDataFoundation/workspace/t/p tests/unit/us_sec
& .\.venv\Scripts\python.exe -X utf8 -B -m pytest -o pythonpath=src -q --tb=short --basetemp D:/Codex/FinancialFilingDataFoundation/workspace/t/o tests
& .\.venv\Scripts\python.exe -m compileall -q src tests
```

上述临时目录仅用于本轮。复验应使用项目内新的短路径。真实回放见[PDD 验收](../acceptance/42-p11-pdd-results-download.md)。
