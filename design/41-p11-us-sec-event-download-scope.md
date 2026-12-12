# 41 — P11 美国证券交易委员会事件文件下载扩展

## 1. 决策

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

## 7. 设计修订记录（2026-12-12）

本设计已按实现结果修订，当前本地候选提交为：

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
