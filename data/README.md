# 实验数据

## 教室 CO₂ 浓度

[rooms.csv](classroom/rooms.csv) 来自 Christina Kakoulli、Michalis Michaelides、Alexis Kyriacou 的 [Indoor Environmental Quality Measurements of University Lecture Halls](https://doi.org/10.5281/zenodo.18385830)。数据于 2026 年 1 月 27 日发布，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。

原始数据覆盖塞浦路斯利马索尔三间大学教室，观测期为 2023 年 9 月至 2024 年 8 月。仓库提取了 CO₂ 列，排除两次夏令时切换日，仅保留每个 5 分钟格中恰有一个有效读数的完整自然日，按测点和日期转为宽表。列名表示时间格起点，单位为 ppm。A、B、C 三间教室分别保留 177、207、238 天。[audit.json](classroom/audit.json) 记录原文件校验值和筛选计数。

如需重新整理数据，将三个 `Lecture Hall A_raw_data.csv`、`Lecture Hall B_raw_data.csv`、`Lecture Hall C_raw_data.csv` 和保存为 `18385830.json` 的[记录元数据](https://zenodo.org/api/records/18385830) 放到 `data/raw/`，从仓库根目录执行以下命令。

```sh
uv run --locked python -m experiments.prepare data/raw
```

输出写入 `runs/data/classroom/`，原参照文件保留。清华四教的案例用于说明应用场景，实验阈值、预算和读取方式由本项目设定。

## 广东电力现货价差

[legacy_settlement.csv](guangdong/legacy_settlement.csv) 来自 Hongyan Liu 等的 [GD-Spot v1.1](https://doi.org/10.5281/zenodo.23856339)，于 2026 年 11 月 2 日发布，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。仓库保留原数据包中的这一张表。

迁移实验只取 2026 年 1 月 1 日至 4 月 30 日，共 120 天、2,880 个小时。输入为实时电价减日前电价，先乘 100 转成整数，误差换回元/兆瓦时。逐小时价差及日内滚动 4 小时均价差是否为负是实验规则。

## 输入文件校验

| 文件 | SHA-256 |
| --- | --- |
| `classroom/rooms.csv` | `c687b1fd09b9d78a52a4ad6ea9b157259c5c42d3701ff7baed98a17ee42f51ea` |
| `guangdong/legacy_settlement.csv` | `15fbb1ba024b046cc0318bcdb53a83c55f2c14c6edae4d9726045799e9487ae1` |

Git 对 CSV 保持原始字节，避免跨平台检出时改变换行符。
