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
