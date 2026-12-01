# Real AI evaluation and observed failures

`make ai-observed` constructs three defective synthetic staging datasets,
executes the actual SQL quality engine, then builds a stable gold dataset
from observed mismatch counts and rows. Expected labels are manually specified
from the injected conditions.

`make ai-real` expects LAB_AI_API_BASE, LAB_AI_MODEL, LAB_AI_API_KEY.
Optional LAB_AI_INPUT_PRICE / LAB_AI_OUTPUT_PRICE specify the price per million
tokens. If price or usage is missing, cost is null. Set LAB_AI_STRUCTURED_MODE=json
for providers supporting JSON objects without JSON Schema.

`make ai-local` downloads checksum-pinned llama.cpp b12900 and Qwen2.5-0.5B
Instruct Q4_K_M, starts a loopback-only CPU server, runs JSON-only and schema
prompts on the same dataset, compares results, then stops the server.

| Metric | V1 JSON | V2 schema |
|---|---:|---:|
| Valid response schema | 0/3 | 3/3 |
| Exact label-set match | 0/3 | 0/3 |
| Micro F1 | 0 | 0.5455 |
| Root cause exact | 0/3 | 1/3 |
| Correct tool selection / executed inspection | 0/3 | 3/3 |
| Citation coverage | 0/3 | 2/3 |
| Unsupported cited IDs | unavailable, no citations | 3/3 |
| Tokens | 754 | 950 |

The constrained model still overpredicts labels and invents evidence IDs.
It fails the semantic acceptance requirement of accurate classification and
grounded citations. Tool dispatch is a read-only application function using
structured selection. Vendor-native tool-call protocols remain unverified.
Local API token charge is zero; CPU energy/compute cost is unmeasured.
Three examples establish a baseline and cannot estimate general accuracy.

[Actual V1](../evidence/ai-real-v1.json) · [Actual V2](../evidence/ai-real-v2.json) ·
[Gold](../evidence/ai-observed-gold.json) · [Model](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) ·
[llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b12900)
