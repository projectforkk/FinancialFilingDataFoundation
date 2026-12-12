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

精确下载外国发行人的 `6-K`：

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
workspace/ingest/us/
  discovery/       SEC submissions 观察及其哈希
  raw-store/       immutable SEC package/source container
  p7/              SEC validation artifacts
  p11/             SEC parsed artifacts
workspace/mcp/p8-live-catalog.json
```

原始提交只从 SEC 官方 complete-submission `.txt` 获取。成员包、来源容器、provenance、Registry 和发现观察均保留哈希绑定；不会用投资者关系网站或镜像替换 SEC 原始来源。
