# 229 — P11 美国证券交易委员会事件文件下载开发证据

状态：**READY_FOR_REVIEW**

本记录对应分支 `codex/us-sec-full-download`，基线为
`270fc98ef52c83dc1ddae6f4054f3cd6dde75fa2`。本次工作只改变当前本地候选
工作树；没有合并或改写 `main`，也没有触碰用户已有的未提交文件。

## 1. 本次交付范围

在已经可用的美国证券交易委员会周期文件链路上，补齐外国私人发行人的：

- `6-K` 与 `6-K/A` 精确 accession 发现；
- 官方 current/history submissions 查找；
- 官方 complete-submission 原始提交下载；
- 原始提交、来源容器、provenance、Registry 和发现观察的同一证据链；
- `acquire`、`ingest`、`status` 命令行入口；
- 同一财年多份 `EVENT` 文件按 accession 并存，避免相互覆盖。

周期文件保持原行为：美国本土发行人使用 `10-K/10-Q`，外国私人发行人年度
文件使用 `20-F/40-F`。`6-K` 不自动映射为 `Q1/H1/Q3`，必须显式使用
`--period EVENT --accession ...`；这不是缺陷，而是避免把非标准化公告期间猜错。

## 2. 本地环境核验

| 项目 | 结果 |
|---|---|
| 项目入口 | `D:\Codex\FinancialFilingDataFoundation\ffdf.cmd` 存在 |
| 项目 Python | `.venv\Scripts\python.exe` 存在 |
| SEC 联系邮箱 | 当前进程和当前用户级 `FFDF_SEC_CONTACT_EMAIL` 均已配置；值不写入证据 |
| SEC 运行时 | `p11-sec-stdlib-runtime-v1`，doctor 返回 `OK` |
| `FFDF_P11_US_DEV` | 未配置；生产 CLI 不依赖该历史兼容开关 |
| 临时目录 | 测试均显式使用项目内 `workspace\t\...` |

`ffdf.cmd` 会自动设置项目根目录和 `PYTHONPATH`，美国 SEC 访问使用现有项目
`.venv` 与 subprocess runtime，不需要额外安装远程 AI 或网络代理组件。

## 3. 验证命令与结果

所有命令均在项目根目录执行，测试临时目录位于项目内：

```text
python -m pytest -q --basetemp workspace\t\u2 tests\unit\us_sec\test_event_download.py tests\unit\us_sec
292 passed in 21.29s
exit=0
```

```text
python -m pytest -q --basetemp workspace\t\b tests\unit
822 passed in 66.62s
exit=0
```

```text
python -m compileall -q src tests
exit=0

git diff --check
exit=0
```

命令行与运行时冒烟检查：

```text
ffdf acquire --help
```

已显示 `--accession`，并明确说明该参数用于 `6-K/6-K/A EVENT` 请求。

```text
python -m financial_filing_data_foundation.us_sec.runner doctor
{"status": "OK", "runtime": "p11-sec-stdlib-runtime-v1"}
exit=0
```

无 accession 的事件请求按预期 fail closed：

```text
P11_EVENT_ACCESSION_REQUIRED
exit=10
```

把 `6-K` 与 `H1` 混用也按预期 fail closed：

```text
P11_EVENT_PERIOD_REQUIRED
exit=10
```

## 4. 未执行事项与边界

本次只验证本地下载能力、确定性 fixture、运行时和 CLI 契约，没有执行真实
SEC 生产文件下载，也没有改写原始财报或 P8 catalog。真实下载应在用户指定
公司、财年、期间和 accession 后执行。

事件文件的 `EVENT` 只表示 SEC 事件文件身份；研究层若要把公告归入 Q1、H1
或 Q3，必须依据公告正文和证据另行确认。解析或质量门控失败的事件文件可以
保留原始包和验证结果，但不得标记为 research-ready。

## 5. 当前结论

```text
LOCAL US SEC DOWNLOAD CANDIDATE: READY_FOR_REVIEW
PERIODIC US FILINGS: PASS
FPI 6-K/6-K/A EVENT DOWNLOAD: PASS
FULL UNIT REGRESSION: PASS (822 passed)
LIVE PRODUCTION DOWNLOAD: NOT RUN
MAIN MERGE: NOT PERFORMED
```
