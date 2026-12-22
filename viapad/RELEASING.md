# Releasing 0.4.1

## 品牌与文档

- README 首行引用 `brand/logo.png`（width=96，相对路径）；确认品牌文件存在、图片与文案一致。
- CHANGELOG 记录拖动短柄、长按恢复、设置返回、构建与验收。

## 脚本与环境

环境：JDK 21、Android SDK platform android-35、build-tools 35.0.0、Python 3.10+。

```powershell
cd viapad
$env:JAVA_HOME = "<JDK 21 路径>"
$env:ANDROID_SDK_ROOT = "<Android SDK 路径>"
python tools/build_addon.py
python qa/host_smoke.py
python qa/nav_smoke.py
```

工具路径覆盖：

```powershell
python tools/build_addon.py --android-jar "<android.jar 路径>" --d8 "<d8 路径>"
```

产物：`build/addon/classes.dex`。本次参考 SHA-256：`10975eda0849b74b7d48c3d03858c75e6c129ac0408f4e08133f5bcc3b9bb829`（仅本次参考，跨环境可不同）。本包不含 Via 原包和签名，单独 dex 不是安装 APK。

## 合并流程

- `master` 仅保存上游镜像；自研增强代码按以下路径流转。
- `feature/*` 与 `hotfix/*` 完成后合入 `develop`；`hotfix/*` 同时合入当前 `release/0.4.1`。
- 从 `develop` 切出 `release/0.4.1`，冻结 0.4.1 候选并执行上面的构建与 150/188 烟测。
- 通过后将 `release/0.4.1` 合入 `main`，再回并 `develop`。
- 正式发布阶段再创建 tag 与 Release；发布物以源码与单独 dex 为准。
