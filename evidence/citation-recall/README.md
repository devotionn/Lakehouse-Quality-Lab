# 引用召回回归证据

- 本地执行日期：2026-12-26；Python 3.12.16，uv 0.13.15。
- 原始代码：65ae28ded2543807e7d0e7f71148cc61279f7db8。
- before-full / before-reduced 从该提交的独立 detached worktree 执行，无模型调用。
- after-full / after-reduced 使用相同预测重新评估；固定独立预期为 4/4、1/4。
- 首次捕获 full 时，在序列化之前复用了可变预测字典，导致报告行被缩减预测污染，指标未变。
  保留该无效捕获为 invalid-initial-full-capture.json，仅审计用，不作为 baseline。
  已在独立 worktree 分别构建并立即序列化两份预测，且回归测试以深拷贝隔离完整预测。
- red-phase.txt：变更前新增测试真实失败摘要，14 failed / 1 passed。
- ai-evaluation.json / ai-observed-evaluation.json：本轮实际 Make CLI 输出；
  observed-gold.json：本轮真实 SQLite 合成规则执行产生的 Gold。
- before/after 原始预测、数据集 SHA、旧指标经过独立逐项比对。CLI mock 延迟为实测值，
  不要求字节级复现；诊断集合已排序、分数可复现。

| 本地命令 | 结果 |
|---|---|
| uv sync --frozen | PASS，43 个锁定包安装 |
| make lint | PASS，Ruff 检查与格式检查、Mypy 24 个源码文件 |
| make test | PASS，50 passed / 28 deselected（unit 门禁），1 条既有 StarletteDeprecationWarning |
| make audit | PASS，45 个依赖，0 已知漏洞；Bandit -lll 选定严重度 0 |
| make ai | PASS，mock 4/4，citation_recall_micro=1 |
| make ai-observed | PASS，SQLite 实际规则 + mock 3/3，citation_recall_micro=1，MRR=0.5 |

非 unit 标记的集成测试未执行。无付费模型调用，无原始 Gold、旧证据、依赖锁文件或覆盖要求改动。
