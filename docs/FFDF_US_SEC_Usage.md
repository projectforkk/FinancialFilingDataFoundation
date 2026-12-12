# FFDF 美国证券交易委员会下载说明

项目根目录：`D:\Codex\FinancialFilingDataFoundation`

FFDF 的美国文件下载使用官方 SEC submissions 和 Archives。入口是项目根目录的 `ffdf.cmd`，运行时使用项目 `.venv` 和现有 SEC 标准库 subprocess runtime。

## 本机前置条件

PowerShell 中必须存在受监控的 SEC 联系邮箱：

```powershell
$env:FFDF_SEC_CONTACT_EMAIL = 'your-monitored-email@example.com'
```

当前本机用户环境已经配置该变量。代码不会内置邮箱，也不会使用未配置的匿名请求。`FFDF_P11_US_DEV` 仅保留为历史兼容测试变量，生产 CLI 不依赖它。

## 支持范围

| 发行人类型 | 期间 | SEC 表单 |
|---|---|---|
| 美国本土发行人 | FY | 10-K |
| 美国本土发行人 | Q1/Q2/Q3 | 10-Q |
| 外国私人发行人 | FY | 20-F 或 40-F |
| 外国发行人事件文件 | EVENT | 6-K 或 6-K/A |

`6-K` 不是标准化季度表单。同一家公司可能用多份 `6-K` 发布 Q1、H1、Q3 业绩或其他公告，SEC `reportDate` 也不保证等于财务期间截止日。因此 FFDF 不自动把 `6-K` 猜成 Q1、H1 或 Q3。

## 命令示例

年度或周期文件：

```powershell
.\ffdf.cmd acquire --market US --ticker HTHT --year 2025 --period FY
.\ffdf.cmd acquire --market US --ticker AAPL --year 2025 --period Q3
```

### 按财年批量发现外国发行人业绩

```powershell
.\ffdf.cmd acquire-results --market US --ticker HTHT --from-year 2021 --to-year 2026
```

也可用 `--cik 0001483994` 替换 `--ticker HTHT`。无需手工提供公告编号。年报按报告年度查找 20-F 或 40-F。为保留跨年第四季度和迟报，事件从起始年元旦扫描到运行日，即使结束年度早于当年也会下载其后披露的 6-K 和 6-K/A。范围较大时，首次执行会同时保存运营公告等非财报文件。再次执行刷新官方目录，优先复用已验证的原始包。

查看输出中的 `manifest`。清单的 `annuals[].primary_path` 指向年度主文，`events[].matches[].member_path` 指向季度或中期文件。事件行的 `year` 为提交年份，匹配项的 `year` 为业绩年份。按 `coverage` 查各期公告编号，同一公告可同时披露 Q2 和 H1。独立半年报、九个月报与合并业绩公告分别保留。没有匹配的事件仍可通过 `source_path` 查看原始提交。

只有明确的英文业绩表述和指定的报表期间标题参与索引。扫描主文及 EX-99 的网页或文本内容，未支持的附件格式需人工查看。缺期、冲突、命中修订公告或单份获取出错时检查 `missing`、`review`、`errors`，汇总状态为 `REVIEW_REQUIRED` 时退出码为 6。自然年公司尚未结束的期间列入 `future`。命令不解析财务指标，不发布至 P8。

批量命令还可以用于 PDD，例如 `.\ffdf.cmd acquire-results --market US --ticker PDD --from-year 2021 --to-year 2026`。当公告标题仅标明单季时，需结合累计报表表头核对季度、截止日及年份，才把同一份公告同时列入 H1 或 9M。统计独立文件数量时按路径去重。

同编号的多份附件都保留定位信息。同类同期间存在不同内容的附件时需复核。若官方目录或原文请求最终因拒绝访问或限流而失败，批量下载会停止。事件仍可在目录中查询，但不会作为最新定期财报返回。

### 精确下载外国发行人的单份公告

`--year` 使用 SEC 提交日的自然年。例如 2025 年第四季度业绩于 2026 年发布，查询该事件应使用 2026。

```powershell
.\ffdf.cmd acquire --market US --ticker HTHT --year 2026 --period EVENT --filing-type 6-K --accession 0001104659-26-109789
```

`6-K/A` 使用相同方式，只需把 `--filing-type` 改为 `6-K/A` 并提供对应 accession。`--accession` 必须是 `##########-##-######` 格式；缺失、格式错误、表单不匹配或 SEC 官方 submissions 中不存在时，命令 fail closed。

如需解析：

```powershell
.\ffdf.cmd ingest --market US --ticker HTHT --year 2026 --period EVENT --filing-type 6-K --accession 0001104659-26-109789
```

解析后的 `EVENT` 文件只有在现有 P7 质量门控和来源证据链均通过时才会进入 P8；公告没有结构化事实或存在阻塞问题时，原始包仍保留，但不会被标记为 research-ready。

## 数据位置与来源链

```text
workspace/ingest/
  raw-store/       不可变的 SEC 原始提交、文件包及来源证据
  registry.sqlite  登记记录
  us/discovery/    SEC 发现记录
  us/results/      按 CIK 保存的批次清单和业绩附件
workspace/mcp/p8-live-catalog.json
```

原始提交只从 SEC 官方 complete-submission `.txt` 获取。成员包、来源容器、provenance、Registry 和发现观察均保留哈希绑定；不会用投资者关系网站或镜像替换 SEC 原始来源。
