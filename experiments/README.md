# 复现实验

从仓库根目录执行。已经包含整理后的输入数据，重现实验无需另行下载数据集。

```sh
uv run --locked python -m backend.native
uv run --locked python -m experiments
```

第一条命令构建本机 Rust 动态库。第二条依次运行三组实验，并自动调用 [check.py](check.py)。仅运行某一组时，可使用下表中的命令。

| 命令 | 数据和参数 | 结果文件名 |
| --- | --- | --- |
| `uv run --locked python -m experiments.classroom` | 622 个教室日，每天 96、144、192、240 字节或 RMSE 上限 1、2、5、10 ppm | all、paired、quality、quality_summary |
| `uv run --locked python -m experiments.shared` | 三间教室同时有记录的 75 天，每天共 288、432、576、720 字节，等额与共享 | shared、shared_summary |
| `uv run --locked python -m experiments.guangdong` | 2026 年 1 至 4 月，120 天，每天 36、48、60 字节 | gd_days、gd_summary |
| `uv run --locked python -m experiments.check` | 核对全部 8 张表中的记录、列名、顺序及数值，仅跳过联合搜索耗时 `search_ms` | 终端报告，出现差异时返回非零退出码 |

临时输出位于 `runs/results/details/` 与 `runs/results/summary/`。重复运行会更新对应的本地 CSV。如需保留参数变更前的多轮输出，请先在本地另存。正式参照文件位于 [results/](../results/README.md)。比对器按 CSV 字段严格比对，运行平台、编码器版本或参数改变都可能产生差异。

## 实验约定

- 课堂实验使用 [classroom.es](../examples/policies/classroom.es) 和 [pooled.es](../examples/policies/pooled.es)。独立核验代码在 [common.py](common.py)，三条规则分别取 1、3、12 个样本。若修改规则，同步调整核验逻辑。请保留 Python 断言。
- AlertSafe 使用[作者提供的 Rust 实现](../THIRD_PARTY.md)，遍历 30 个误差上限。非空规则集的 slack 取 1、2、4、8，空规则集取 1。直接要求全部规则成立的是 `AlertSafe`。单独保存所有标签的对照是 `AlertSafe_free_tags`。
- `ZFP_tags` 使用 zfpy 压缩曲线，并附加独立标签。分别尝试 32 位和 64 位浮点，固定码率从 3 到 12，步长 0.25，另测试有限误差档。
- `uniform_Rice_tags` 是普通均匀量化、差分 Rice 和全量独立标签。整数编码尝试 44 个步长，并对普通量化和阈值对齐量化做比较。其余策略与消融结果见[结果说明](../results/README.md)。
- EventSample 也将对照编码器纳入候选集合。按规则筛选后，固定空间时优先选择最小平方误差，固定精度时优先选择最短记录。共享分配在合格候选上执行动态规划。

## 复验单日示例

```sh
uv run --locked python -m unittest tests.test_samples -v
```

这项测试只处理 2024 年 7 月 11 日的三间教室，重新生成四组数据库和回放 CSV。适合先确认环境和归档逻辑，再做完整实验。
