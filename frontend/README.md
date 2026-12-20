# 归档工作台前端

浏览器直接加载 ES 模块，静态文件由 [backend/server.py](../backend/server.py) 提供。请从仓库根目录运行 `uv run --locked python -m backend.server --open`，通过 HTTP 打开页面。

| 文件 | 职责 |
| --- | --- |
| [index.html](index.html)、[styles.css](styles.css) | 页面结构与桌面、窄屏布局 |
| [app.js](app.js) | 数据导入、规则编辑、归档、变更对比和会话记录 |
| [policy.js](policy.js) | 生成 DSL、窗口均值和核验统计 |
| [chart.js](chart.js) | 绘制曲线、阈值、光标与键盘选点 |
| [api.js](api.js) | 请求本机接口和下载文件 |
| [ui.js](ui.js) | 文本转义、数值格式化、图标与表格 |

新增浏览器模块时，在服务端 `FILES` 静态资源白名单中登记路径。交互验证见[浏览器测试](../tests/README.md)。
