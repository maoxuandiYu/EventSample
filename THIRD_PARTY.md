# 第三方代码与数据

## AlertSafe

[vendor/alertsafe/](vendor/alertsafe/) 包含 Bogdan Serykh 发布的 Rust 规则和编码模块源码，取自[上游仓库固定提交 6e7c704](https://github.com/ProgrammerPeasant/alert-preserving-compression/tree/6e7c70439479fa9df5cb6737f32fa89af5c568fb)，保留[上游 MIT 许可](vendor/alertsafe/LICENSE)。相关论文为 [Alert-Preserving Lossy Compression of Monitoring Time Series](https://arxiv.org/abs/2611.32894)。

[native/bridge.rs](native/bridge.rs) 和 [backend/native.py](backend/native.py) 是本项目的调用适配器。动态库由本地 Rust 编译器构建，源仓库不分发预编译库。

## 实验数据

- Christina Kakoulli、Michalis Michaelides、Alexis Kyriacou，[大学教室环境监测数据](https://doi.org/10.5281/zenodo.18385830)。本项目提取 CO₂ 列并整理为完整教室日宽表。
- Hongyan Liu 等，[GD-Spot v1.1](https://doi.org/10.5281/zenodo.23856339)。保留数据包中的原始结算价表，选取 2026 年前四个月进行实验。

两份数据按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。详见[处理流程和校验信息](data/README.md)。

## 运行依赖

Python 依赖由 [pyproject.toml](pyproject.toml) 和 [uv.lock](uv.lock) 声明。ZFP 对照通过 [zfpy](https://pypi.org/project/zfpy/) 调用。本项目单独实现判断标签层。浏览器测试依赖见 [tests/e2e/package-lock.json](tests/e2e/package-lock.json)。以上第三方许可仅对应各自的代码或数据。
