# 41 — P11 美国证券交易委员会事件文件下载扩展

## 0. 2026-12-12 第二次修订（基线 de0b82d8b）

本节优先于下方第一版记录。第一版的 6-K/A 成功结论撤回，原因是周期修订冲突规则误拦截单一事件。所有状态按本轮证据更新。

- 明确 EVENT 的年份为 SEC filingDate 自然年。按公司、年份、表单、公告编号精确命中，单份 6-K/A 独立下载并保留修订属性。周期申报仍按原有冲突规则处理。状态按同一编号查询最近一次观察。
- 新增美股 acquire-results 命令，接受股票代码或 CIK 和起止年。扫描当前及历史 submissions，从起始年起覆盖至最新已披露公告，保留次年及迟发的跨年业绩。年度报告复用 FY 规则。每一份 6-K 和 6-K/A 均保留完整提交、发现观察和来源证据，可按编号重查。下载按已验证包优先复用。
- 季度索引与 EVENT 分离。从正式提交的主文和业绩附件识别明确的季度与年份、半年报和全年业绩，记录原文片段、成员定位、原文及包哈希。拒绝把发布日、运营数据、预告或只有比较列的表格当成当期财务业绩。多份报告并存，冲突、未识别和下载失败应显式可查，不取代定期文件，不自动发布至 P8。
- HTHT 独立验收使用项目内 workspace/formal-tests/h41。2021 至 2025 每年核对 Q1 至 Q4、半年报、年度 20-F，2026 年核对截至 12 月 12 日已发布的期间。年末尚未到达的期间单列。核对原文重放、附件、各期覆盖和再次运行复用。源数据不进 Git，验收清单和缺口入 acceptance。仅同步功能分支。

## 1. 第一版决策

本次本地环境扩展在现有已验收的美国证券交易委员会下载链路之上，增加外国发行人 `6-K` 与 `6-K/A` 的精确 accession 下载能力。

现有周期文件能力保持不变：

- 美国本土发行人：`10-K`（年度）、`10-Q`（Q1/Q2/Q3）；
- 外国私人发行人：`20-F`、`40-F`（年度）；
- 外国发行人事件文件：`6-K`、`6-K/A`（按 accession 精确下载）。

## 2. 期间语义

`6-K` 不是证券交易委员会标准化的季度申报表。公司可能用多份 `6-K` 发布季度业绩、中期业绩、运营数据或其他重大事项，`reportDate` 也不总是财务期间截止日。因此：

- `6-K` 请求必须提供 `--accession`；
- `6-K` 请求使用 `--period EVENT`；
- `EVENT` 只表示“证券交易委员会事件文件”，不代表 Q1、H1 或 Q3；
- 不根据 filing date、文件标题或启发式日期自动把 `6-K` 映射为 Q1/H1/Q3；
- SEC submissions 中的 `reportDate` 仅作为官方候选元数据保存，不改变 `EVENT` 身份。

这样既覆盖季度和中期公告的正式文件下载，也遵守禁止猜测期间的规则。研究层如需把事件文件归入 Q1/H1/Q3，必须在上层依据文件正文和证据另行确认。

## 3. 下载与证据边界

事件文件与周期文件使用同一条官方来源链：

1. 从 SEC submissions 当前文件及确定性历史文件中查找指定 accession；
2. 校验 CIK、accession、form、primary document 和候选元数据；
3. 只从 SEC 官方 complete-submission `.txt` 下载原始提交；
4. 复用现有 SGML inventory、immutable source container、package 和 provenance；
5. 注册到 SEC Registry，期间为 `EVENT`；
6. `ingest` 仍执行现有解析、验证、Registry 和 P8 发布规则；质量门控失败时不得发布为 research-ready。

对于同一外国发行人同一财年的多份事件文件，`EVENT` 不是可覆盖的单一槽位。
Registry 绑定和本地 package 仍保存 `raw_fiscal_period=EVENT`，P8 的稳定身份
使用 `US / CIK / fiscal_year / EVENT:<accession>`；`selected_accession` 必须
是合法的 SEC accession。这样不同 `6-K/6-K/A` 可以同时进入本地 catalog，重复
执行同一 accession 时仍可安全复用，不能用另一份公告覆盖既有文件。

禁止把 6-K 作为周期槽位的自动候选，也禁止用公司投资者关系网站或非官方镜像替换 SEC 官方源。

## 4. CLI 契约

新增参数：

- `--accession`：SEC accession，格式为 `##########-##-######`；
- `--period EVENT`：仅用于 `6-K` 或 `6-K/A`；
- `--filing-type 6-K` 或 `--filing-type 6-K/A`：请求的正式表单类型。

非法组合必须 fail closed：

- `6-K/6-K/A` 缺少 accession；
- `6-K/6-K/A` 使用 Q1、H1、Q2、Q3 或 FY；
- 周期文件提供 accession；
- CN/HK 使用 EVENT 或 accession；
- 指定 accession 在官方 submissions 中不存在或表单不匹配。

`status --period EVENT` 同样要求 accession，并只返回该 accession 的 Registry、
P8 和发现观察状态；不把同一年度的其他事件公告混入状态结果。

## 5. 本地运行环境

生产入口继续使用项目根目录下的 `ffdf.cmd` 和 `.venv`。SEC 访问必须配置 `FFDF_SEC_CONTACT_EMAIL`（或兼容的 `SEC_CONTACT_EMAIL`）；代码不得内置或猜测邮箱。SEC 请求继续使用项目内 subprocess runtime、host/path allowlist、限速、超时和大小限制。

本扩展不启用远程 AI，不改变原始文件不可变、P8 只读查询或 P9 review overlay 边界。

## 6. 兼容性与验收要求

- 现有 CN/HK 与美国周期文件测试必须保持通过；
- 原有“6-K 自动映射被拒绝”的测试改为验证新的 accession + `EVENT` 契约；
- 新增 6-K/6-K/A 正例、缺失 accession、错误期间、表单不匹配、历史 submissions 查找、发现观察重放和 CLI 错误优先级测试；
- 不下载真实生产文件作为单元测试依赖；
- 生产候选完成后必须执行 focused US SEC、全量 unit、compileall、`git diff --check`，并记录项目内验收证据。

## 7. 第一版历史记录（已由第 0 节和第 8 节更新）

第一版实现提交为

```text
702e2fa3a43a7b23c0e78aaadabe2cc0b19af4bf
feat: enable deterministic US SEC event downloads
```

实现内容包括：

- current/history submissions 对 `6-K/6-K/A` 的显式发现；
- accession、表单和外国私人发行人身份门控；
- 官方 complete-submission 下载及既有不可变来源/provenance 链复用；
- `acquire`、`ingest`、`status` 的 `EVENT` 入口；
- 多份事件文件的 `EVENT:<accession>` P8 唯一身份；
- 本地用户级 `FFDF_SEC_CONTACT_EMAIL`、项目 `.venv` 和 SEC subprocess runtime 的配置核验。

开发证据保存在：

```text
development/229-p11-us-event-download-evidence.md
```

验证结果：美国 SEC 测试 292 项通过，全仓单元测试 822 项通过，compileall 和
`git diff --check` 均通过。该扩展当前状态为 `READY_FOR_REVIEW`；本设计修订和
实现提交位于 `codex/us-sec-full-download`，尚未合并到 `main`。真实 SEC 生产文件
下载仍需用户指定公司、财年、表单和 accession 后执行。

## 8. 第二版批量下载契约及核验结果

实施提交 `1c0b8a366dea9b392ace3d8f0a2c6905c67616e4`。设计基线 `496ee94b9a95cc768dbb64f80ede85d38e759325`。本节替代第一版中涉及手工输入、修订处理及真实下载待验证的说明。

```powershell
.\ffdf.cmd acquire-results --market US --ticker HTHT --from-year 2021 --to-year 2026
```

1. 输入为股票代码或 CIK，以及首尾财年。单份手工请求仍使用第 4 节的 EVENT 接口。批量路径从 SEC 当前及历史目录枚举 6-K 和 6-K/A，按编号逐一调用共享下载流程。事件共用一组官方目录快照。20-F 和 40-F 按各年度的历史范围单独检查，保留周期修订冲突规则。
2. 下载范围与报告范围分别计算。事件按提交年从起始年份至运行日下载，索引只接收所选报告年度。不得将提交日或 reportDate 当成季度归属。查询历史区间也可能下载其后发布的文件。完整提交不可变，复用前验证来源、包、登记与发现证据。
3. 按 EX-99 附件优先、主文其次检查网页及文本。识别明确的英文财报发布标题和六个月、九个月报表标题。合并发布的 Q2 和 H1 可共享同一附件。Q4 与全年业绩合并发布仍只计 Q4，FY 须由正式年报满足。单独的九个月报表计 9M，不代替 Q3。附件按来源哈希和原始文件名另存，保留相对提交原文的字节起止位置、标题片段及 SHA-256。已有副本内容不同则报错，禁止覆盖。
4. 清单包含全部事件和年报、匹配、覆盖、未到期、缺失、待复核及错误信息。未命中事件保留空匹配列表。同类同期间重复或命中修订版进入复核。独立报表可与合并公告并存。自然年公司按季度末确定未来窗口，其他财年不套用自然年豁免。9M 只作补充。缺期、冲突或单项失败不得报告完整。访问受限或触发限流时停止后续原文请求。初始目录不可核验则中止。
5. 该索引不写入周期槽位，不改变原始事实和报告期间，不由 MCP 发起下载。未覆盖的标题、语言、仅有图片或 PDF 的业绩需要人工复核。完成状态只说明本次定义的披露覆盖，不保证每一份附件均已分类。

2026 年 12 月 12 日 HTHT 本地实测通过。初测目录 h41 曾遇到并发锁，最终使用独立空目录 h42 重新验收。共下载 128 份官方提交，命中 33 份财报相关文件，复跑全部复用。详见[开发复核](../development/230-p11-us-results-download.md)与[验收记录](../acceptance/41-p11-htht-results-download.md)。未合并主分支。
