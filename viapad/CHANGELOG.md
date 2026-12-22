# Changelog

## 0.4.1

- 场景：小米平板 5 横屏浏览，左侧标签栏常驻；点击顶部箭头在 60dp 收窄态与展开态之间切换；展开时拖动右侧中部短柄，可在 148–360dp 间调整宽度；长按短柄恢复默认展开宽度 196dp。侧栏宽度会保存，但旧网页标签未必自动恢复。
- 导航：标签切换与关闭、四枚原生图标、“地址 / 搜索”展开收起；设置页返回后保持侧栏与网页边距。
- 实现：8 个自研 Java 源文件（`CompactNav`、`Pad`、`Rail`、`RailMotion`、`SoftTheme`、`TabHost`、`TabSnapshot`、`PadAppFactory`）及 `TabSnapshotTest`、`host_smoke`、`nav_smoke`。
- 构建：`python tools/build_addon.py` 生成 `build/addon/classes.dex`；支持 `--android-jar`、`--d8` 覆盖工具路径。本次参考 SHA-256 `10975eda0849b74b7d48c3d03858c75e6c129ac0408f4e08133f5bcc3b9bb829`（跨环境可不同）。
- 验收：`host_smoke` 150/150、`nav_smoke` 188/188；会话重启恢复未定义。
- 交付边界：不含 Via 原包和签名，单独 dex 不是可直接安装 APK。
