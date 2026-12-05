# GIMP AI Plugin / GIMP AI 插件

![PhotoGIMP AI demo](assets/demo-5m28.gif)

## English

This repository contains a GIMP 3 plug-in that adds ZenMux-powered AI image tools to GIMP.

Current features:

- Generate images from prompts.
- Inpaint the active selection.
- Store the ZenMux API key locally with macOS Keychain support.
- Model-specific editing behavior for OpenAI, Qwen, and Gemini image models.

Supported models:

- `openai/gpt-image-2`
- `qwen/qwen-image-2.0-pro`
- `google/gemini-3-pro-image-preview`

### Install

Copy the plug-in folder into your GIMP 3 plug-ins directory:

```bash
mkdir -p "$HOME/Library/Application Support/GIMP/3.2/plug-ins"
cp -R photogimp-ai "$HOME/Library/Application Support/GIMP/3.2/plug-ins/photogimp-ai"
chmod +x "$HOME/Library/Application Support/GIMP/3.2/plug-ins/photogimp-ai/photogimp-ai.py"
```

Restart GIMP, then open the `AI` menu.

### Usage

1. Open `AI > Settings...`.
2. Enter your ZenMux API key.
3. Use `AI > Generate Image...` for text-to-image.
4. Select an area, then use `AI > Inpaint Selection...` for selection-based editing.

## 中文

这个仓库包含一个 GIMP 3 插件，为 GIMP 添加基于 ZenMux 的 AI 绘图能力。

当前功能：

- 根据提示词生成图片。
- 对当前选区进行 AI inpaint / 局部编辑。
- API Key 本地保存，支持 macOS Keychain。
- 针对 OpenAI、Qwen、Gemini 图像模型做了不同的编辑调用策略。

支持模型：

- `openai/gpt-image-2`
- `qwen/qwen-image-2.0-pro`
- `google/gemini-3-pro-image-preview`

### 安装

把插件目录复制到 GIMP 3 的 plug-ins 目录：

```bash
mkdir -p "$HOME/Library/Application Support/GIMP/3.2/plug-ins"
cp -R photogimp-ai "$HOME/Library/Application Support/GIMP/3.2/plug-ins/photogimp-ai"
chmod +x "$HOME/Library/Application Support/GIMP/3.2/plug-ins/photogimp-ai/photogimp-ai.py"
```

重启 GIMP 后，在菜单栏中打开 `AI` 菜单。

### 使用

1. 打开 `AI > Settings...`。
2. 输入 ZenMux API Key。
3. 使用 `AI > Generate Image...` 进行文生图。
4. 先选择画面区域，再使用 `AI > Inpaint Selection...` 进行选区局部编辑。

## Notice for users in the European Union (EU)

The maintainer offers this community release free of charge for education, research and personal experimentation. This describes the maintainer’s non-commercial distribution. Your rights to use, modify and redistribute the software are governed by the applicable licenses.

Back up important files before running experimental workflows. Use copies of your data and review any permissions you grant. Where a feature runs commands, automates a browser or modifies a system, test it in an isolated environment first. Verify AI-generated output before acting on it. If you enable an external service, review which files, prompts or other data it receives.

The software and any pre-built binaries are provided “as is” to the extent permitted by applicable law. Your mandatory rights under EU law remain unaffected.
