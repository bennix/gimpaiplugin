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

[MITNC-1.0](LICENSE) · [Independent work by bennix only / 仅限 bennix 可独立授权的原创内容](LICENSING.md)

## Official distribution territory and assumption of risk

**Worldwide distribution excluding the European Economic Area (EEA).** The maintainer offers this non-commercial community release outside the EEA. The maintainer distributes this release free of charge, does not display advertisements in it, and does not collect or monetize users’ personal data in connection with its distribution. The EEA comprises the Member States of the European Union, Iceland, Liechtenstein and Norway. The maintainer does not offer official installers, system images, pre-built binaries, binary updates or support to persons located in the EEA. If you are located in the EEA, please do not download these materials from the maintainer’s official distribution channels.

**Source code and future releases.** The license accompanying each version governs that version. For any future version expressly released under separate terms excluding the EEA, persons located in the EEA must not download, clone or compile the covered source code to the extent provided by those terms and permitted by applicable law. This notice preserves rights already granted, including rights under applicable open-source and third-party licenses.

**Disclaimer and user responsibility.** To the fullest extent permitted by applicable law, the software and associated materials are provided “as is,” without warranty of any kind. Users assume the risks of their own acquisition, compilation, installation and use, and are responsible for complying with laws applicable to their conduct. Back up important data, isolate experimental workflows and verify automated output. To the fullest extent permitted by law, the maintainer disclaims liability for loss of data, damage to systems or other loss arising from such use. Mandatory statutory rights and liability that cannot lawfully be excluded remain unaffected.
