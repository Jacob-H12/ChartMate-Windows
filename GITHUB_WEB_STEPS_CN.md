# 在 Mac 浏览器中生成 Windows 安装包

这是一份更新后的 Windows 源码包，不是已经生成的 EXE。不要覆盖 Mac 工程。

1. 解压 ZIP，打开 ChartMate_Windows 文件夹。
2. 打开你之前的 GitHub 仓库，切换到 main 分支。
3. Code → Add file → Upload files。把文件夹内部的所有普通文件和子文件夹拖进去（不要上传 ZIP，也不要把外层 ChartMate_Windows 文件夹一起拖进去）。这会更新同路径的旧文件。
4. 点击 Commit changes。仓库根目录必须直接看到 package.json、backend、desktop、scripts。
5. 已有 .github/workflows/windows-build.yml 的仓库可继续使用原工作流。若没有，选择 Add file → Create new file，文件名输入 .github/workflows/windows-build.yml，把本包同路径文件的全部内容粘贴进去并提交。Mac Finder 按 Command+Shift+. 可显示 .github。
6. Actions → Build ChartMate Windows → Run workflow，选择 main，再点击绿色 Run workflow。
7. 等本次运行变为绿色。点击进入本次运行，下方 Artifacts 下载 ChartMate-Windows-x64。
8. 解压下载结果，发送 ChartMate-Setup-0.3.1-win-x64.exe 给 Windows x64 测试者。

构建在 GitHub 服务器执行，开始后可以关掉 Mac。若运行变红，打开失败步骤，复制末尾 30–50 行错误信息；不要使用旧的成功构建冒充新版本。

首次打开应用需要联网下载约 7 GB 模型。测试者无需安装 Python、Node.js 或 Ollama。安装包没有代码签名，系统可能显示未知发布者。

源码自动化检查已通过；完整构建、安装、麦克风及真实模型推理仍需在 Windows 上验证。请先请一名测试者完成录音→转写→两种转表格模式→导出全流程，再扩大分发。
