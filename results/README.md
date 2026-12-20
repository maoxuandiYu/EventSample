# 实验结果

这里保存汇报采用的 4 张汇总表和 4 张明细表。重新运行时，结果写入 `runs/results/`，可用[复现命令](../experiments/README.md)逐行比对。各实验均从二进制记录回读，再与原始数据上的判断逐项核对。

| 实验 | 约束与样本 | 对照结果 | EventSample | 汇总 | 明细 |
| --- | --- | --- | --- | --- | --- |
| 固定空间 | 144 字节/教室日，622 个教室日 | AlertSafe 2.4163 ppm | 1.5999 ppm | [paired.csv](summary/paired.csv) | [all.csv](details/all.csv) |
| 固定精度 | 每教室日 RMSE ≤ 2 ppm，622 个教室日 | AlertSafe 92,176 字节，ZFP 加标签 218,861 字节 | 77,561 字节 | [quality_summary.csv](summary/quality_summary.csv) | [quality.csv](details/quality.csv) |
| 共享预算 | 三间教室每天共 432 字节，75 天 | EventSample 等额 1.5845 ppm，AlertSafe 共享 1.6826 ppm | 共享 1.3691 ppm | [shared_summary.csv](summary/shared_summary.csv) | [shared.csv](details/shared.csv) |
| 广东电价差 | 每天 48 字节，120 天 | AlertSafe 0.0210 元/兆瓦时 | 0.0106 元/兆瓦时 | [gd_summary.csv](summary/gd_summary.csv) | [gd_days.csv](details/gd_days.csv) |

## 固定空间

[教室数据](../data/README.md)共 179,136 个读数。每个采样时刻检查单点、15 分钟均值、60 分钟均值是否大于实验阈值 1,000 ppm，合计 537,408 项判断。

在 `paired.csv` 中筛选 `budget=144`。自动方案相对 AlertSafe 的整体 RMSE 降低 33.79%，593 个教室日更低，29 个持平。查看 `all.csv` 中的 EventSample 行，直接从曲线复算有 26 项差异，经标签或纠正位恢复后，归档查询的差异为 0。

| 同一预算下的配置 | CSV 中的 method | 整体 RMSE（ppm） |
| --- | --- | ---: |
| 原版 AlertSafe | `AlertSafe` | 2.41627 |
| 全部规则保存独立标签 | `best_tags` | 1.94072 |
| 全部规则从曲线复算 | `best_curve` | 1.62833 |
| 关闭整数差分编码 | `no_Rice` | 2.15842 |
| 关闭阈值对齐候选 | `no_alignment` | 1.63979 |
| 关闭纠正位 | `no_patch` | 1.60515 |
| 完整方案 | `EventSample` | 1.59986 |

消融实验逐项关闭功能。整数差分编码相对关闭该功能时降低了 25.88% 的整体 RMSE。各项降幅的分母各不相同。

## 固定精度与共享预算

- 筛选 `quality_summary.csv` 中 `tolerance=2` 且 `method=AlertSafe` 的记录。总计少用 14,615 字节，降幅 15.86%。每个教室日单独满足误差上限。
- 筛选 `shared_summary.csv` 中 `budget=432` 的记录。列 `shared` 为 0 表示等额分配，1 表示共享分配。EventSample 相对于自身等额分配降低 13.59% 的 RMSE，相对于使用同一分配器的 AlertSafe 降低 18.63%。

## 统计口径

- 整体 RMSE 按配对样本的平方误差总和除以总读数，再开平方。汇总表中的百分比先用原始精度计算，再舍入。
- 比较限定在两种方法均找到可行编码的样本。请连同 `matched` 或 `paired` 一起看。例如 ZFP 加标签在 144 字节约束下有 613 个可行教室日，在 2 ppm 约束下覆盖全部 622 个教室日。
- 载荷包括实际保存的曲线、记录头、标签、索引和补齐字节。SQLite 页、实体键、公共规则、原始数据留存及传输开销单独考虑。
- `curve_errors` 是仅复算还原曲线产生的判断差异，`replay_errors` 或 `bad` 是最终查询差异。明细中的 `search_ms` 是同一批候选的联合搜索耗时，多个预算复用，不能用来排列单个编码器的运行速度。
- 教室和广东电力是两套数据，单位与窗口定义见[数据说明](../data/README.md)。
