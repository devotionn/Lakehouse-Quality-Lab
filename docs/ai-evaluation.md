# 真实 AI 评测与失败分析

```mermaid
flowchart TD
  D["三组注入故障的合成数据"] --> Q["真实 SQL 质量引擎"]
  Q --> G["观测差异与人工预期标签"]
  G --> P["固定或真实模型预测"]
  P --> E["结构、标签、工具、引用评分"]
  E --> R["原始 JSON 与语义门禁"]
```

`make ai-observed` 构造三个有缺陷的暂存数据集，执行真实 SQL 质量引擎，以实际差异数量和行构建稳定 Gold；预期标签由注入条件人工指定。

`make ai-real` 需要 LAB_AI_API_BASE、LAB_AI_MODEL、LAB_AI_API_KEY。可选 LAB_AI_INPUT_PRICE / LAB_AI_OUTPUT_PRICE 为每百万 token 价格，价格或用量缺失时成本为 null。仅支持 JSON 对象、不支持 JSON Schema 的服务可设置 LAB_AI_STRUCTURED_MODE=json。

`make ai-local` 下载 SHA-256 固定的 llama.cpp b12900 与 Qwen2.5-0.5B Instruct Q4_K_M，启动仅回环访问的 CPU 服务，在相同样本执行 JSON-only 和 Schema 提示、比较结果后停止服务。

| 指标 | V1 JSON | V2 Schema |
|---|---:|---:|
| 响应结构合法 | 0/3 | 3/3 |
| 标签集合完全匹配 | 0/3 | 0/3 |
| Micro F1 | 0 | 0.5455 |
| 根因完全匹配 | 0/3 | 1/3 |
| 工具选择正确 / 执行检查 | 0/3 | 3/3 |
| 引用覆盖 | 0/3 | 2/3 |
| 无依据引用 ID | 无引用，不适用 | 3/3 |
| Token | 754 | 950 |

约束后模型仍过度预测标签并虚构证据 ID，未通过分类与引用可靠性的语义门禁。工具分派是结构化选择后的只读应用函数；厂商原生工具调用协议未验证。本地 API token 费用为零，但 CPU 能耗/算力成本未测。三个样本只建立基线，不能估计总体准确率。

[评测代码](../src/lakehouse_lab/ai_eval.py) · [Provider](../src/lakehouse_lab/ai_provider.py) · [测试](../tests/test_ai_provider.py) · [V1](../evidence/ai-real-v1.json) · [V2](../evidence/ai-real-v2.json) · [Gold](../evidence/ai-observed-gold.json) · [模型](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) · [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b12900)
