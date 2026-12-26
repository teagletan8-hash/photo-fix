# 修图与去水印 · Photo Fix & Watermark Eraser

一个给 WorkBuddy 用的 Skill：把每天拍歪、光线不匀的手写打卡照一键修净并加日期角标；也能点名擦掉 AI 生成图上的水印，同时保住自己的署名。

One Skill for two everyday image jobs in WorkBuddy: clean up skewed, unevenly lit handwriting check-in photos with a dated badge, and erase a named watermark from AI-generated images without touching your signature.

> 规则与参数分离：`photo-fix/SKILL.md` 与 `photo-fix/scripts/photo_cleanup.py` 是通用规则；个人角标风格、文案、署名与水印名称集中在 `photo-fix/references/presets.md`，换个人用只改这一份。
> Rules and personal settings are separated: edit only `photo-fix/references/presets.md` to adapt it for yourself.

## 功能 / What it does

| 模式 | 触发说法 | 处理内容 |
|---|---|---|
| A 打卡修图 | 「打卡修图」「裁剪拉正」「光线不均」「加角标」 | 纸张四角检测 → 透视拉正 → 裁净布纹 → LAB 照度场归一化 + 轻度 CLAHE + 白平衡 → 日期角标（不覆盖原图） |
| B 去水印 | 「去水印」「擦掉水印」「豆包水印」 | 点名只擦指定水印文字与位置，明确保留署名、正文、版式与纸纹 |
| A + B | 「先去水印再拉正」 | 先擦后修，避免把水印残留放大 |

## 安装 / Install

1. **直接导入**：点右上角 Releases 下载 `photo-fix.zip`，或在本地运行 `python build.py` 生成；把 zip 导入 WorkBuddy 技能即可。
   Download `photo-fix.zip` from Releases, or run `python build.py`, then import the zip into WorkBuddy.
2. **仓库方式**：Clone 后把 `photo-fix/` 整个目录放到 WorkBuddy 的用户技能目录（`~/.workbuddy/skills/`）。
   Or copy the `photo-fix/` folder into `~/.workbuddy/skills/`.

## 一句话用法 / Quick start

发一张图，加一句：

- 「把这张手写打卡照裁正、调匀光线，打上今天的日期角标」
- 「只去掉右下角豆包 AI 生成水印，保留上方我的署名」
- 「用修图去水印 skill 处理这张图」

English:

- "Straighten this handwritten check-in photo, even out lighting and add today's date badge"
- "Remove only the bottom-right AI-generated watermark and keep my signature"
- "Process this image with the photo fix skill"

## 命令行 / CLI

```bash
python photo-fix/scripts/photo_cleanup.py input.jpg output.jpg \
  --rotate 90 --even-light --badge --date TODAY --badge-style blue_sticker
```

`--badge-style` 可选：`blue_sticker`（默认示例）、`blue`、`orange`、`outline`、`sticker`、`duo`、`green`、`slate`。
`--date TODAY` 自动填当天日期；`--date ""` 取消日期；`--rotate 0` 表示纸面已摆正。

依赖：Python 3.7+，`opencv-python-headless`、`numpy`、`Pillow`。
模式 B 依赖 WorkBuddy 内置 `buddy-image-processing` 与云服务连接，本仓库不附带任何凭据。

## 合规 / Ethics

仅用于整理自己拍摄的照片与去除自己生成图片上的平台水印。去水印时必须点名具体水印并列出必须保留的署名，不做泛化删字；不用于绕过他人版权保护或伪造署名。
For your own photos and your own AI-generated images only. Never use it to remove attribution from someone else's work.

## License

MIT — 见 [LICENSE](LICENSE)。
