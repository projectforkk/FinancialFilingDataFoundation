# 拼多多控股（PDD）美股财报下载复验

2026 年 12 月 12 日，本地验收通过。代码 `45966607363669feec346cde4c5a27a8e411e211`。对象为 PDD Holdings Inc.，CIK 0001737806。核对[官方申报目录](https://data.sec.gov/submissions/CIK0001737806.json)、[年报目录](https://investor.pddholdings.com/financial-information/annual-reports)和[最新三季度业绩](https://investor.pddholdings.com/news-releases/news-release-details/pdd-holdings-announces-third-quarter-2026-unaudited-financial)。

## 实际执行与复用

在项目虚拟环境中调用用户命令入口，进程内 FFDF_ROOT 指向项目内 `workspace/formal-tests/pdd41`，使用已有 SEC 联系配置及真实网络传输。仅统计传输响应，不替换响应。日常使用的等价调用如下。

```powershell
.\ffdf.cmd acquire-results --market US --ticker PDD --from-year 2021 --to-year 2026
```

- 初次获取 46 份 6-K 和 5 份 20-F，共 89,219,767 字节。51 次原文请求、6 次目录请求和 1 次股票表请求均返回 200。初次清单状态 REVIEW_REQUIRED，未识别 5 份第四季度业绩和 6 个半年期。未采用首次识别结果作为通过依据。
- 复核发现第四季度标题同时列示两个年份，其中一份财年数字跨越网页标签。累计数据位于季度公告的合并财务报表。补充设计与实现后两次联网复跑均返回 COMPLETE，退出 0。每次刷新股票表 1 次、官方目录 6 次，原文请求 0 次。最终清单按公告编号与首次下载比较，来源、包及来源证明哈希全部一致。
- 逐份核对 SEC 目录、登记、发现快照、包来源和原文字节，重建附件索引。共 81 个包成员、28 份财报文件。23 份季报加 5 份年报，6 个半年期和 6 个九个月期与季度共用原文，合计 40 个年度与期间组合。其他 23 份事件未计入财报数量。缺失、冲突和错误均为 0。2026 年第四季度及全年尚未结束。
- 另用原 HTHT 验收脚本回放 128 份提交，188 个包成员、35 个期间组合、33 份财报文件均通过。对 123 份事件用本次实现重新识别，逐份匹配及期间覆盖与原清单一致。
- 此次验收限于下载和索引，未批量发布至 P8。故障场景和事件排序使用[离线回归测试](../development/231-p11-results-guardrails.md)验证。原始文件和离线索引留在本机，不随 Git 分发。

## 只读复验

```powershell
$env:PYTHONPATH=(Resolve-Path .\src).Path
& .\.venv\Scripts\python.exe -X utf8 -B acceptance/p11_verify_pdd_results.py workspace/formal-tests/pdd41/workspace/ingest/us/results/0001737806/2021-2026-qqcmes_7.json workspace/formal-tests/pdd41/workspace/ingest/us/results/0001737806/2021-2026-548gpv7b.json
& .\.venv\Scripts\python.exe -X utf8 -B acceptance/p11_verify_htht_results.py workspace/formal-tests/h42/workspace/ingest/us/results/0001483994/2021-2026-s7u3cwcu.json workspace/formal-tests/h42/workspace/ingest/us/results/0001483994/2021-2026-zw3e5x_f.json
```

```text
PASS 51 89219767 81 40 28
SEC snapshot 40eb687b6efe5256cbf0816cc1f7f619a18e30a4c3354c4a73aa8c2f08380a89
2021-2026-qqcmes_7.json cb71f12d9ba48d2eb85c14d52ab5703457c875b9189eaa10d3e1c8b8ee6dd0d6
2021-2026-548gpv7b.json 13809c7ec30e650fc893820e0381dffc71df950ad26b15dd4932502721311a59
```

## 原始提交清单

摘要对应季度业绩附件或年报主文。链接指向 SEC 完整原始提交。

| 年度 | 期间 | 提交日期 | 编号 | 文件 SHA-256 |
| --- | --- | --- | --- | --- |
| 2021 | Q1 | 2021-06-01 | [0001104659-21-074531](https://www.sec.gov/Archives/edgar/data/1737806/000110465921074531/0001104659-21-074531.txt) | `fa7036902fc00f6189d20fbbf0bdac95f00764b773089b964795a6d1f55f56f2` |
| 2021 | Q2/H1 | 2021-08-25 | [0001104659-21-109167](https://www.sec.gov/Archives/edgar/data/1737806/000110465921109167/0001104659-21-109167.txt) | `7cfaf664911e06c58fc5ab2361e8d05dad3b5f75555eb98e280398b1b11dc8b2` |
| 2021 | Q3/9M | 2021-12-03 | [0001104659-21-146102](https://www.sec.gov/Archives/edgar/data/1737806/000110465921146102/0001104659-21-146102.txt) | `c2fc26e7e4b4a3708a5c7eb5992c2f94d05cb25771f2f311074163a368a1bec2` |
| 2021 | Q4 | 2022-03-22 | [0001104659-22-036291](https://www.sec.gov/Archives/edgar/data/1737806/000110465922036291/0001104659-22-036291.txt) | `efd733892404cd78ed31bec0cc92bdadc587ca6a24697823b5fb8965fc13e55f` |
| 2021 | FY | 2022-04-25 | [0001104659-22-049283](https://www.sec.gov/Archives/edgar/data/1737806/000110465922049283/0001104659-22-049283.txt) | `410fd48b5930f0700fffde20dc7ad024816bca22e487634b9d08a73f33bf8dea` |
| 2022 | Q1 | 2022-05-31 | [0001104659-22-066095](https://www.sec.gov/Archives/edgar/data/1737806/000110465922066095/0001104659-22-066095.txt) | `58cc3e084abe44c638c9eb09228092f399e7ddc9fb18eeb518c3a7f8cab6eb45` |
| 2022 | Q2/H1 | 2022-08-30 | [0001104659-22-095811](https://www.sec.gov/Archives/edgar/data/1737806/000110465922095811/0001104659-22-095811.txt) | `8541541593a6c746bc8c7bb09b978ea05b882a68ca3774782cf112123b88836f` |
| 2022 | Q3/9M | 2022-11-28 | [0001104659-22-122478](https://www.sec.gov/Archives/edgar/data/1737806/000110465922122478/0001104659-22-122478.txt) | `329d21e4cbb69394fb90b6f14a01511eaa4223cbb6ea85cb87f33a282d927114` |
| 2022 | Q4 | 2023-03-22 | [0001104659-23-035269](https://www.sec.gov/Archives/edgar/data/1737806/000110465923035269/0001104659-23-035269.txt) | `09909bbaef8a3c16cd5d3978c0aa3bf3447bc59bd6c8ef8f36ac66dafdbc0255` |
| 2022 | FY | 2023-04-26 | [0001104659-23-049927](https://www.sec.gov/Archives/edgar/data/1737806/000110465923049927/0001104659-23-049927.txt) | `dcf1817d66040760f977d1513ab9ea07dc2db76810830358bf5fd4372bf6773c` |
| 2023 | Q1 | 2023-05-30 | [0001104659-23-065610](https://www.sec.gov/Archives/edgar/data/1737806/000110465923065610/0001104659-23-065610.txt) | `c5bfca8b0f5279c8049878c488d635f1f7d8e1fbdfafef1969506cec489022c4` |
| 2023 | Q2/H1 | 2023-08-29 | [0001104659-23-096546](https://www.sec.gov/Archives/edgar/data/1737806/000110465923096546/0001104659-23-096546.txt) | `cda7806a580ae098f75b76429fb3ed177bcd1c862eb44335142cba6a91fd5cd8` |
| 2023 | Q3/9M | 2023-11-28 | [0001104659-23-121457](https://www.sec.gov/Archives/edgar/data/1737806/000110465923121457/0001104659-23-121457.txt) | `fa2f49c41d3630dd7c2c6eea7db322cf8c30f0387c2749d0a059dbc8776a2b9b` |
| 2023 | Q4 | 2024-03-21 | [0001104659-24-036850](https://www.sec.gov/Archives/edgar/data/1737806/000110465924036850/0001104659-24-036850.txt) | `75042affe166c171ec6f63782dd40f80b05c7dde265145981561bab26057229f` |
| 2023 | FY | 2024-04-25 | [0001104659-24-051610](https://www.sec.gov/Archives/edgar/data/1737806/000110465924051610/0001104659-24-051610.txt) | `53705f6d4730aa0bfab4eb0af1acb17b9e03349c0a13a6fb130fee8b544ecb80` |
| 2024 | Q1 | 2024-05-22 | [0001104659-24-064321](https://www.sec.gov/Archives/edgar/data/1737806/000110465924064321/0001104659-24-064321.txt) | `f19c73ea9ec1af4a93dac554fd9cbb57c00efb54ce42568850d7c54ea77e228e` |
| 2024 | Q2/H1 | 2024-08-26 | [0001104659-24-092851](https://www.sec.gov/Archives/edgar/data/1737806/000110465924092851/0001104659-24-092851.txt) | `1fa4e9f0042f2fcb1f57a699c5344dfa493505af46aaa9112d5478de54b74511` |
| 2024 | Q3/9M | 2024-11-21 | [0001104659-24-121500](https://www.sec.gov/Archives/edgar/data/1737806/000110465924121500/0001104659-24-121500.txt) | `39c1fbe58dd07a03285670ebb31b458cdc57fc47e3acd28f253a6b29724d3f99` |
| 2024 | Q4 | 2025-03-20 | [0001104659-25-026115](https://www.sec.gov/Archives/edgar/data/1737806/000110465925026115/0001104659-25-026115.txt) | `947395acad943072b4601212fe2dbe932a5c21232f88bbb2c47166c17dfbf0cb` |
| 2024 | FY | 2025-04-28 | [0001410578-25-000951](https://www.sec.gov/Archives/edgar/data/1737806/000141057825000951/0001410578-25-000951.txt) | `21ac3dca4091809148fdc96970f86502ee12cc0807af505140fa3496f16f8fcc` |
| 2025 | Q1 | 2025-05-27 | [0001104659-25-053013](https://www.sec.gov/Archives/edgar/data/1737806/000110465925053013/0001104659-25-053013.txt) | `2e72b139a47448e3cabb255a5bcad3579909d306a5283c9952b3e3b05f7cfed2` |
| 2025 | Q2/H1 | 2025-08-25 | [0001104659-25-082502](https://www.sec.gov/Archives/edgar/data/1737806/000110465925082502/0001104659-25-082502.txt) | `b03f56bb88436dcce6b9a43d5ffb330f6cb57d80b7f140f61ded17b47283c0fc` |
| 2025 | Q3/9M | 2025-11-18 | [0001104659-25-113490](https://www.sec.gov/Archives/edgar/data/1737806/000110465925113490/0001104659-25-113490.txt) | `b9cd910f25e8e9942b914f87664120eff208b53296e127f9d32de7ddd7648cfb` |
| 2025 | Q4 | 2026-03-26 | [0001104659-26-034813](https://www.sec.gov/Archives/edgar/data/1737806/000110465926034813/0001104659-26-034813.txt) | `1865461b21968ae640818c9ba3801cb11cb380bb7cd0605bc4751fd2e534f0e5` |
| 2025 | FY | 2026-04-29 | [0001104659-26-050727](https://www.sec.gov/Archives/edgar/data/1737806/000110465926050727/0001104659-26-050727.txt) | `c048eee1d1b6193c560301157059f7352623d9adc70611419ee8add9c9d7949a` |
| 2026 | Q1 | 2026-05-28 | [0001104659-26-067186](https://www.sec.gov/Archives/edgar/data/1737806/000110465926067186/0001104659-26-067186.txt) | `e9515640b49b7c64d8e2d06a314233ad30f63bde2e81f3b9323ff937bb28a4c0` |
| 2026 | Q2/H1 | 2026-08-25 | [0001104659-26-100534](https://www.sec.gov/Archives/edgar/data/1737806/000110465926100534/0001104659-26-100534.txt) | `3f5819fad57bec114211bef5f58052c8b6f8c4b2a29c30857f70f943cffa4d3a` |
| 2026 | Q3/9M | 2026-11-19 | [0001104659-26-130116](https://www.sec.gov/Archives/edgar/data/1737806/000110465926130116/0001104659-26-130116.txt) | `f08301d237379820f11fd1c534ad368bf01783df407f5501f4565091c383e938` |
