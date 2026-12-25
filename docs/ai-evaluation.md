# 真实 AI 评测与实际失败记录

`make ai-observed` 构造三组有缺陷的合成暂存数据，实际执行 SQL 质量引擎，再依据观测到的差异数与差异记录建立稳定的 Gold 评测集。预期标签由注入条件人工指定。

`make ai-real` 需要 LAB_AI_API_BASE、LAB_AI_MODEL、LAB_AI_API_KEY。可选的 LAB_AI_INPUT_PRICE / LAB_AI_OUTPUT_PRICE 指定每百万 Token 的价格。若缺少价格或使用量，成本为 null。对支持 JSON 对象但不支持 JSON Schema 的提供方，设置 LAB_AI_STRUCTURED_MODE=json。

`make ai-local` 下载固定校验和的 llama.cpp b12900 与 Qwen2.5-0.5B Instruct Q4_K_M，启动仅监听本地回环地址的 CPU 服务，在同一数据集运行仅 JSON 和 Schema 约束两种提示词、比较结果，随后停止服务。

| 指标 | V1 JSON | V2 Schema |
|---|---:|---:|
| 响应 Schema 有效 | 0/3 | 3/3 |
| 标签集合完全匹配 | 0/3 | 0/3 |
| 微平均 F1（Micro F1） | 0 | 0.5455 |
| 根因完全匹配 | 0/3 | 1/3 |
| 工具选择正确 / 实际检查 | 0/3 | 3/3 |
| 引用覆盖率 | 0/3 | 2/3 |
| 引用无依据的 ID | 不可用，无引用 | 3/3 |
| Tokens | 754 | 950 |

受约束的模型仍会过度预测标签并虚构证据 ID，未满足准确分类及有证据支撑的引用这一语义验收要求。工具分派是采用结构化选择的只读应用功能；提供方原生工具调用协议仍未验证。本地 API Token 费用为零，但 CPU 能耗及计算成本未测量。三个样例只能建立基线，不能估计整体准确率。

[V1 实际结果](../evidence/ai-real-v1.json) · [V2 实际结果](../evidence/ai-real-v2.json) ·
[Gold 评测集](../evidence/ai-observed-gold.json) · [模型](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) ·
[llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b12900)

## 引用证据召回率（AI-01）

引用存在不代表引用充分。原有指标可以识别虚构 ID，却不能识别模型遗漏已标注的关键证据。
新增 `citation_recall_micro`，在最终预测的 `citations` 上计算：

```text
sum_i |set(citations_i) ∩ set(relevant_i)| / sum_i |set(relevant_i)|
```

按题内去重；跨题相同 ID 分别计数。结构不合法的预测不参与命中，但其相关证据仍计入分母。
缺失或空 `relevant` 贡献零分母；全量无标注时返回 JSON `null`，不是零或 NaN。
预测 ID 集合必须与 Gold 完全一致，不能通过省略预测跳过难题。
原始预测保留在 `prediction` 中；新增稳定排序后的 `citation_ids`、`relevant_ids`、
`matched_relevant_ids`、`missing_relevant_ids` 和 `relevant_hit_count`，
已有 `unsupported_citations` 保留。无效结构的有效引用集合为空，不对原始预测内容做补全。

| 指标 | 含义 |
|---|---|
| Schema Validity (`schema_valid`) | 结构有效的题数 / 总题数 |
| Citation Coverage (`citation_coverage`) | 至少引用一个 ID 的有效预测题数 / 总题数；不判断相关性 |
| Unsupported Citation Rate (`unsupported_citation_rate`) | 无依据引用 ID 数 / 引用 ID 总数（题内去重）；无引用时 null |
| Citation Recall (`citation_recall_micro`) | 最终引用命中的相关证据数 / Gold 相关证据数（微平均） |
| Retrieval Recall@K (`retrieval_recall_at_k`) | 去重后的 ranking 前 K 个对相关证据的召回率（题级平均） |
| MRR (`mrr`) | ranking 首个相关 ID 的倒数排名（题级平均） |
| Root Cause Accuracy (`root_cause_exact_match`) | 有根因标注的题中根因完全正确的比例；无标注时 null |
| Tool Selection Accuracy (`tool_call_accuracy`) | 工具选择与 Gold 一致的题数 / 总题数；不等同真实执行 |

无相关标注的题不参与 Retrieval Recall@K 或 MRR 的题级平均；全量无标注返回 null。
这是原本除零或缺键场景的新定义，有标注数据的历史口径不变。
标签 exact match、precision、recall、F1、根因、工具指标互相独立。
引用召回下降不是根因、分类、工具选择或整体语义错误的自动判定。

### 独立复现与本地执行

基线：`65ae28ded2543807e7d0e7f71148cc61279f7db8`，使用原始 Gold v1（SHA-256
`d743e1ee1676afe239f7be21c7e50f10c6f64062ec56a18d74a1890848e66ab1`）。
仅将最终引用改为 case-01 的 `rule-fare`、case-02 的 `fk-trip`、case-03 的 `offset-1`；
标签、根因、排名、工具和建议不变。

| 指标 | 修复前完整 | 修复前缩减 | 修复后完整 | 修复后缩减 |
|---|---:|---:|---:|---:|
| Citation Coverage | 1 | 1 | 1 | 1 |
| Unsupported Citation Rate | 0 | 0 | 0 | 0 |
| Citation Recall Micro | 不存在 | 不存在 | 1 | 0.25 |
| Retrieval Recall@3 / MRR | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| Schema / F1 / Tool Selection | 1 / 1 / 1 | 1 / 1 / 1 | 1 / 1 / 1 | 1 / 1 / 1 |
| Root Cause Accuracy | null | null | null | null |

独立预期：case-01 命中 0/1（缺 row-7），case-02 命中 0/1（缺 row-3），
case-03 命中 1/2（缺 offset-2），共 1/4。
参见 [修复前完整](../evidence/citation-recall/before-full.json)、
[修复前缩减](../evidence/citation-recall/before-reduced.json)、
[修复后完整](../evidence/citation-recall/after-full.json)、
[修复后缩减](../evidence/citation-recall/after-reduced.json)。
`compare()` 仍要求数据集 SHA、K 和 provider 一致；旧 baseline 缺少新字段时不输出该 delta，
不将不可比较视为零。新旧完整/缩减的旧指标一致；两份新结果比较的新指标 delta 为 -0.75。

```sh
uv sync --frozen
.venv/bin/pytest tests/test_citation_recall.py tests/test_ai.py tests/test_ai_provider.py -q
make lint test audit
make ai ai-observed
```

PR 快速门禁同时运行两种离线入口。CLI 输出 JSON 文件路径；通过
`python -m lakehouse_lab.ai_eval --predictions <预测文件> --baseline <旧结果文件>`
可生成带 delta 的结果文件（默认 artifacts 目录）。
[本轮执行记录](../evidence/citation-recall/README.md)保留红绿测试、两种 CLI JSON 及独立预期。
Observed 模式真实执行 SQLite 合成质量规则，固定 mock 召回 3/3；
HTTP MockTransport 回归还验证只引用真实 count ID 时为 0/3，旧指标仍为 1 或 0。
本轮未调用真实模型，之前的真实模型失败记录未修改。

## 独立审核第一轮修复：输入契约与评测快照

审核基线为 PR #3 的 `eb1e4ac839e9ca04daf68ffecdfb29200225e625`。
独立审核附件 4 项在原提交实际得到 2 failed / 2 passed；修复后原始附件 4/4 通过。
原件及红阶段记录保存在 [审核证据](../evidence/citation-recall/review-round-1/README.md)，
同样的测试函数（仅格式化并增加 pytest 标记）已进入 unit/regression 质量门禁。

- **预测输入失败关闭**：只有省略 CLI `--predictions` 才请求 fixed mock；
  显式文件必须为以案例 ID 为键的 JSON 对象，且与 Gold ID 完全一致。
  文件内容为 null、数组、标量、畸形 JSON、重复键或非有限数字时退出非零，
  不生成新评测结果，也不覆盖已有报告。Python API 历史的 `evaluate(path, None)`
  仍为固定 mock；映射内单题 null 或其他合法 JSON 的非法预测结构仍按无效预测零命中计分。
- **报告快照**：预测按题深拷贝，嵌套 tool、列表及无效预测原始结构均与调用方隔离；
  fixed mock 的 citation、ranking 列表也不再共享原证据数组。返回报告可由调用方编辑，
  但不会反向修改输入预测；这里不宣称报告对象本身不可变。
- **Gold 契约**：version、case ID、rule、dataset 为非空字符串；cases 为非空数组且 ID 唯一；
  labels、input.evidence 和 relevant 为非空字符串组成的数组（数组本身可为空），
  relevant 必须属于该题 evidence。缺失 relevant 仍视为无标注；
  显式 null 或字符串不是合法标注。保留题内 ID 去重、跨题独立计数。
  tool 必须包含 name/dataset，dataset 必须与输入一致；带 root_cause 的观测 Gold
  遵循既有三类标签和 inspect_samples 工具契约。
  如果提供 observations，其对象 ID 必须唯一并与 evidence 集合一致；Provider 路径要求有 observations。
- **Provider 快照**：在第一笔模型请求前校验完整 Gold，一次读取的原始 bytes 及其解析内容
  贯穿模型输入、评测、SHA 和只读工具证据；即使评测期间文件替换也不混用新旧内容。
  每次调用立即复制预测及统计数据，不接受后续调用复用对象导致的污染。
  模型响应 JSON 拒绝重复键、非有限数字；非法模型 content 仍按单题失败计分。
  负数、布尔值及非整数 token 计量视为未知，不生成伪造费用；有效 token 计费口径不变。
- **Baseline 比较**：保留 dataset SHA、k、provider 的一致性要求，非法 envelope 拒绝；
  缺失/null/布尔/非有限指标不计入 delta，溢出差值也不输出。
  文件 JSON 中的 NaN/Infinity 与重复键直接拒绝。k 必须为正整数。

历史三题完整/缩减引用仍分别为 1.0/0.25；加权跨题审核反例为 2/5，
全无标注返回 null。本轮还使用仓库保留的真实模型 V1/V2 原始预测及 Gold
进行**无网络离线回放**，确认原 Gold SHA、全部历史指标（含 tool_execution_success）、
token 和成本均与历史记录一致；新增引用召回均为 0.0，不改写原始证据。
这不是重新运行真实模型，也不宣称模型质量提升。
