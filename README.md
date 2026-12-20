# EventSample

面向业务规则保持的时序数据归档语言与压缩优化工具。

EventSample 将整数测点的历史数据压缩到 SQLite。用户用 `.es` 文件写明需要保留的判断，工具选择编码方式和空间分配方案，再回读核对。比如，一间教室每 5 分钟采集一次 CO₂ 浓度，归档后仍能查询哪些时刻的 15 分钟均值超过了指定阈值。

[实验结果](results/README.md)　[复现实验](experiments/README.md)　[工作台操作](docs/workbench.md)　[设计与方法](docs/research.md)　[数据来源](data/README.md)

![EventSample 归档工作台](docs/screenshots/01-workbench.png)

## 启动工作台

在仓库根目录执行下列命令。项目使用 64 位 Python 3.12、[uv](https://docs.astral.sh/uv/getting-started/installation/) 和 [Rust](https://rustup.rs/) 编译器。实测环境为 Windows x64、Rust 1.90.0 GNU 工具链。首次运行时 uv 按 `uv.lock` 准备 Python 及依赖，后端自动编译本地编码器。使用 MSVC 工具链时需已安装相应的 C++ 链接工具。

```sh
uv run --locked python -m backend.server --open
```

Windows 也可以双击 `start.cmd`。工作台监听 [127.0.0.1:8771](http://127.0.0.1:8771/)，可用 `--port 8772` 切换端口。前端由同一个进程提供，无需安装 Node.js。按 Ctrl+C 停止服务。

### 试一次规则变更

1. 选择 2024 年 7 月 11 日的 B 教室，查看 11:10 的数据。原始 15 分钟均值为 1,001.33 ppm，压缩曲线复算为 999.50 ppm，独立标签保留了“超过 1,000 ppm”的判断。
2. 把 15 分钟均值的读取方式从“自动”改成“曲线”，点击“运行归档”。B 教室从 150 字节调整为 157 字节，复算均值回到 1,001.33 ppm。
3. 打开变更对比。当天三间教室的总编码量从 430 变成 428 字节，两份归档均复现 2,592 项原始判断。可导出 SQLite、Excel、CSV 或规则文件。

## 编写规则

以下为内置的 [pooled.es](examples/policies/pooled.es)，三间教室每天共享 432 字节。每条规则在每个采样点求值，窗口每天零点重置，日初使用已有读数。

```text
archive campus_co2
grid 5m
scope day partial
budget 432 bytes shared
keep peak     when value > 1000 via auto
keep quarter  when mean(15m) > 1000 via auto
keep hourly   when mean(60m) > 1000 via auto
minimize rmse
end
```

| 读取方式 | 保留的能力 |
| --- | --- |
| `curve` | 用还原曲线复算出原判断 |
| `tag` | 单独读取判断标签 |
| `both` | 同时支持曲线复算和独立查询 |
| `auto` | 按数据选择曲线、独立标签或纠正位 |

规则约束的是判断结果。数值本身允许有误差。自动模式下，报表应读取导出表中的 `answer_*` 列。其余示例包括[固定精度](examples/policies/quality.es)、[混合读取要求](examples/policies/mixed.es)和[广东电价差](examples/policies/guangdong.es)。

## 命令行归档与回放

单独使用 CLI 或实验脚本时，首次运行先编译 Rust 适配器。更新 Rust 源码后也请重新编译。若编译器没有加入 PATH，可将环境变量 `RUSTC` 指向 rustc 的可执行文件。

```sh
uv run --locked python -m backend.native
uv run --locked python -m backend.cli pack examples/policies/pooled.es data/classroom/rooms.csv 2024-07-11 runs/campus.sqlite
uv run --locked python -m backend.cli replay runs/campus.sqlite runs/campus.csv
```

命令行输入为完整自然日宽表，第一列为 `hall`，第二列为 `date`，之后依次为从 00:00 开始的等间距整数读数。请为每次运行提供新的输出文件名。回放使用本地生成的可信归档。可将输出与[参考回读结果](examples/outputs/campus.csv)核对。

## 实验与测试

实验使用同一个编译好的编码器。以下两条命令分别运行回归测试和完整实验。复现结果写到 `runs/results/`，最后自动核对 8 张 CSV。

```sh
uv run --locked python -m unittest discover -s tests -v
uv run --locked python -m experiments
```

| 实验条件 | 对照 | EventSample | 变化 |
| --- | ---: | ---: | ---: |
| 每教室日 144 字节，整体 RMSE | AlertSafe 2.4163 ppm | 1.5999 ppm | 降低 33.79% |
| 每教室日 RMSE ≤ 2 ppm，累计编码量 | AlertSafe 92,176 字节 | 77,561 字节 | 减少 15.86% |

两组都覆盖 622 个完整教室日。编码量统计记录本身，数据库整库开销另计。其余对照和统计方法见[结果说明](results/README.md)。

## 仓库结构

| 目录 | 内容 |
| --- | --- |
| [frontend/](frontend/) | HTML、CSS 与原生 JavaScript 模块 |
| [backend/](backend/) | HTTP 服务、命令行、DSL 编译、编码、优化与持久化 |
| [native/](native/) 和 [vendor/](vendor/) | Rust 适配器及保留上游许可的 AlertSafe 源码 |
| [examples/](examples/) | 可执行规则和 4 组参考回读 CSV |
| [data/](data/) | 教室与广东电力数据、筛选记录和引用 |
| [experiments/](experiments/) | 数据整理、对照实验和结果比对 |
| [results/](results/) | 正式汇总表和逐日明细 |
| [tests/](tests/) | 单元测试、归档核验和浏览器端到端测试 |
| [docs/](docs/) | 操作说明、设计分析与截图 |

本地生成的 `build/`、`runs/`、虚拟环境及浏览器测试依赖由 Git 忽略。第三方代码和数据的许可见[来源说明](THIRD_PARTY.md)。
