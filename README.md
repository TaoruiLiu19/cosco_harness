# 中远海运大件运输综合验算系统 0.9

Windows x64 桌面应用。在同一窗口切换 AI工作和验算工作台。稳定性、吊装和弯道通过性按需加载，从空白工程开始。填写示意可在输入时查看，结果图在验算后生成。

- 稳定性提供分步输入、参数表格、填写示意、工程导入保存和结果复核。
- 吊装先选单机或双机，再录入工况、选择机型和验算。
- 弯道通过性提供车辆及道路编辑、DXF 相关操作、轨迹回放和结果查看。
- 道路勘测按原系统布局提供多项目管理、四类障碍登记、照片/路线图上传及 Word/PDF 报告预览导出（不含登录）。
- 绑扎验算按原系统布局提供运输环境、货物、挂车参数与绑扎坐标录入，生成三视图、逐项验算及 Word 报告（不含登录与导出口令）。
- 新增模块按需懒加载：首次点击对应任务时才加载其脚本与内核。道路勘测 PDF 导出复用本机 WPS/Word（依赖 pywin32），无办公软件时请改用 Word 导出。
- AI工作可读取当前工程做复核。资料提取的候选修改需核对后再写入。使用在线模型前请自行配置服务并检查发送内容。

## 从源码运行

仓库提供桌面外壳、编辑器源码及其内嵌脚本、本地计算模块、设备参数库、构建脚本和测试。运行时、个人配置、演示工程和免安装压缩包不在仓库中。

1. 使用 Windows x64、.NET Framework 4.8 和 WebView2 Runtime。将 Microsoft.Web.WebView2 SDK 文件展开到 `build/webview2/`，保留 `lib/net462`、`runtimes/win-x64/native` 及许可文件。
2. 将 DSH 桌面运行环境完整放到 `runtime/DSH/`，入口为 `DeepSeek Harness.exe`。仅复制程序文件，不要包含个人配置。
3. 准备 Python 3.12 x64 环境，确保 `runtime/venv/Scripts/python.exe` 可用。用该解释器执行 `-m pip install -r requirements.txt`。依赖版本取自 0.9 测试环境。
4. 在项目根目录双击 `启动测试.cmd`。桌面冒烟检查可执行 `启动测试.cmd --verify`。验算可在本地运行，模型服务另行设置。

## 开发和验证

- `src/` 为桌面程序、AI 集成、编辑器及计算桥接代码。`engines/` 为计算模块、参数库和方法说明。
- 稳定性和吊装的内嵌脚本已提交。编辑对应源码后，分别运行 `node tools/build_stability.cjs` 和 `node tools/build_hoist.mjs`。可通过 `COSCO_TYPESCRIPT` 指定 TypeScript 模块路径，通过 `LIFT_VUE_ROOT` 指定已安装 Vue、Vite 和 @vitejs/plugin-vue 的前端工程目录。
- `node build.mjs` 生成插件和离线界面预览。完整验算和 AI 联调使用桌面程序。
- `tests/` 中的模型回归脚本使用外部测试工程，运行前请检查本机示例目录和 Playwright 依赖。测试工程不进入交付包。
- 构建免安装版时，另备可迁移的 Python 环境和 WebView2 x64 固定版运行时。将后者放到 `build/fixed-webview/Microsoft.WebView2.FixedVersionRuntime.*.x64/`，使用 PowerShell 7 执行 `./tools/build_portable.ps1 -Verify -Zip`。输出在 `交付/`，使用方式见 [使用说明](使用说明.txt)。

软件回归检查仅验证程序流程。实际工程需由专业人员核对输入、适用条件和验算结果。
