# 测试

以下命令均从仓库根目录执行。先构建 Rust 适配器，再运行 Python 测试。

```sh
uv run --locked python -m backend.native
uv run --locked python -m unittest discover -s tests -v
```

- `test_policy.py` 验证语法、窗口边界、阈值对齐、标签压缩、独立读取和共享预算优化。
- `test_samples.py` 在临时目录从头生成四份 SQLite。将回放的 CSV 和参考文件逐项对照，再用 SQLite 窗口函数独立核对 15 分钟和 60 分钟判断。
- `test_web.py` 验证表格导入、文件导出、读取方式和非法输入。

## 浏览器测试

另外需要 Node.js、npm 和本机 Chrome。Windows PowerShell 可使用 `npm.cmd` 调用 npm。

```sh
npm ci --prefix tests/e2e
uv run --locked python -m tests.browser
```

测试在空闲本机端口启动独立服务并在结束时关闭，覆盖规则变更、DSL 校验、Excel 往返、SQLite 下载、历史记录、精度模式和窄屏布局。截图写到 `runs/screenshots/`，仓库中的文档截图保持原样。
