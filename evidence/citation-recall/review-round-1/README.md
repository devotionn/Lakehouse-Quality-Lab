# PR #3 第一次独立审核修复执行证据

- 审核基线：eb1e4ac839e9ca04daf68ffecdfb29200225e625。
- 原始附件：test_lakehouse_review.py（2358 bytes，SHA-256
  4670ea845736e29bbc202f7596ce97e6edb98ae041dd189e49d2d66c99829987）。
- 原始附件独立执行：修复前 2 failed / 2 passed，修复后 4 passed。
  CI 测试副本 tests/test_lakehouse_review.py 仅格式化、增加 unit/regression 标记；
  逐函数 AST 比较一致，包括所有断言。原件未修改。
- expanded-red.txt：第一批扩展边界及独立测试在审核 HEAD 实测 42 failed / 16 passed。
- usage-red.txt：统计数据规范化前实测 3 failed。所有红阶段记录仅保留测试失败摘要。
- final-checks.json：本轮实际核验后的关键数值；ai-evaluation.json、ai-observed-evaluation.json
  为本轮 Make 命令实际输出。历史归档未修改。

| 场景 | 修复前 | 修复后 |
|---|---|---|
| 明确指定 null predictions 文件 | 退出 0，产生 mock 满分报告 | 退出 2，不写入报告，不覆盖旧报告 |
| 修改预测嵌套内容 | 历史报告被污染 | 快照一致、输入与报告双向隔离 |
| Gold relevant 字符串/未知 ID | 被拆分或被错误计分 | ValueError，拒绝评分 |
| Provider 在中途 Gold 被替换 | 重复读取，范围和 SHA 可能不一致 | 单一已校验字节快照 |
| 真实模型历史 V1/V2 离线回放 | 历史结果已归档 | SHA、历史全部指标、token、cost 完全一致 |

本地执行环境 Python 3.12.16 / uv 0.13.15。
2026-12-26 实际执行：

| 门禁 | 结果 |
|---|---|
| uv sync --frozen | PASS，43 个包 |
| make lint | PASS，46 个文件格式检查，24 个源码文件 Mypy |
| AI 相关回归 tests/test_ai*.py、tests/test_lakehouse_review.py、tests/test_citation_recall.py | PASS，101 passed |
| make test | PASS，130 passed / 28 deselected，既有 StarletteDeprecationWarning 1 条 |
| make audit | PASS，45 个依赖，0 已知漏洞；Bandit -lll 0 |
| make ai | PASS，完整引用 1.0 |
| make ai-observed | PASS，观察 Gold 1.0、MRR 0.5 |

Unit Suite 总覆盖率 59%，ai_eval.py 88%，ai_provider.py 80%。
本轮无网络模型推理；历史 V1/V2 通过 MockTransport 禁止 HTTP 的离线回放测试。
未重跑外部真实服务及持久化矩阵；28 项非 unit 测试按原门禁未选择。
