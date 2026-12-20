# 后端

工作台与命令行共用 `core/storage.py` 中的归档流程。所有路径在 [paths.py](paths.py) 中定义。请从仓库根目录以模块方式执行 Python 命令。

| 模块 | 职责 |
| --- | --- |
| [server.py](server.py) | 本机 HTTP 服务、静态资源白名单、请求校验 |
| [service.py](service.py) | CSV / Excel 读入，按天归档，生成核验明细和下载文件 |
| [cli.py](cli.py) | 命令行打包与独立回放 |
| [core/language.py](core/language.py) | 解析规则，检查窗口、阈值、预算和读取约束 |
| [core/archive.py](core/archive.py) | 构造候选、压缩标签与纠正位、解码和验证 |
| [core/integer_codec.py](core/integer_codec.py) | 阈值对齐、整数差分和分块 Rice 编码 |
| [core/pooling.py](core/pooling.py) | 共享预算下按动态规划选择可行组合 |
| [core/storage.py](core/storage.py) | 执行计划、回读检查和 SQLite 持久化 |
| [native.py](native.py) | 编译并调用 [Rust 适配器](../native/bridge.rs) |

## 本机接口

默认地址为 `http://127.0.0.1:8771`。POST 使用 JSON，文件内容以 Base64 传输。

| 方法和路径 | 请求 | 响应 |
| --- | --- | --- |
| GET `/api/start` | 无 | 默认规则文本、编译计划和教室数据 |
| GET `/template.xlsx` | 无 | 2024-07-11 三间教室的长表模板 |
| POST `/api/import` | `name`、`file` | 采样间隔 `step` 和按日期、测点组织的 `data` |
| POST `/api/check` | `source` 规则文本 | 计划和每条规则的窗口长度、读取方式 |
| POST `/api/run` | `day`、`source`、`rooms` | `stats`、`plan` 和可导出的 `sqlite`、`csv`、`xlsx` |

`rooms` 将测点名映射到按时间排列的完整一天整数数组。归档时先核对解码结果，再写入临时数据库回读。每个测点的 `truth`、`curve`、`answer` 都按规则和时间两个维度排列。事件报表读取 `answer`，曲线复算使用 `curve`。

## 归档格式

`policy(source)` 保存 DSL 规则文本，`history(hall, day, packet)` 以测点和日期作为联合主键。回放只需可信的本地归档库及本项目解码器。比较实验统计 `packet` 的长度，数据库文件还含页、索引和公共规则文本。
