<img src="brand/logo.png" width="96" alt="ViaPad" />

# ViaPad 0.4.1

ViaPad 给 Via 7.6.2（20261214）平板浏览补上一条可拖动的左侧标签栏，面向小米平板 5 横屏。浏览网页时，标签、四枚导航图标和“地址 / 搜索”常驻左侧。点击顶部箭头可在 60dp 收窄态与展开态之间切换；展开时拖动右侧中部短柄，可在 148–360dp 间调整宽度；长按该短柄恢复默认展开宽度 196dp。侧栏宽度（收窄状态与展开宽度）会保存，但旧网页标签未必自动恢复。进入设置再返回时，侧栏布局与网页边距保持一致。

## 构建与验证

环境：JDK 21、Android SDK platform android-35、build-tools 35.0.0、Python 3.10+。

```powershell
cd viapad
$env:JAVA_HOME = "<JDK 21 路径>"
$env:ANDROID_SDK_ROOT = "<Android SDK 路径>"
python tools/build_addon.py
python qa/host_smoke.py
python qa/nav_smoke.py
```

如果 `android.jar` 或 `d8` 不在默认 SDK 路径，可用参数覆盖：

```powershell
python tools/build_addon.py --android-jar "<android.jar 路径>" --d8 "<d8 路径>"
```

产物：`build/addon/classes.dex`。本次参考 SHA-256：`10975eda0849b74b7d48c3d03858c75e6c129ac0408f4e08133f5bcc3b9bb829`（仅用于本次产物核对，跨环境数值可不同）。本包只含增强层源码与文档，不含 Via 原包和签名；单独 dex 不是可直接安装的 APK。

离线烟测：`qa/host_smoke.py` 150 项、`qa/nav_smoke.py` 188 项通过。会话重启后的侧栏状态恢复未定义。

## English

ViaPad adds a collapsible left tab rail for Via 7.6.2 (20261214) on Xiaomi Pad 5. Tap the top arrow to switch between the 60dp compact rail and the expanded rail. When expanded, drag the short handle at the middle of the right edge to adjust its width from 148dp to 360dp; long-press that handle to restore the default expanded width of 196dp. The rail width (collapsed state and expanded width) is saved, but previous web tabs may not be restored automatically. Settings return keeps the rail and page margin in sync. Build with JDK 21, Android SDK platform android-35, build-tools 35.0.0 and Python 3.10+ via `python tools/build_addon.py`; override tool paths with `--android-jar` and `--d8`. The output `build/addon/classes.dex` is a standalone dex, not an installable APK; the original Via package and signing material are excluded. Reference SHA-256 for this build: 10975eda0849b74b7d48c3d03858c75e6c129ac0408f4e08133f5bcc3b9bb829.
