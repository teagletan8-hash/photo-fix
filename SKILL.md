---
name: photo-fix
display_name: 修图与去水印
display_name_en: Photo Fix & Watermark Eraser
description: "修图与去水印（口头亦称「修图去水印 skill」）。Use when the user provides an image and asks to remove a specific watermark, logo or AI-generation mark while keeping their own signature, OR to clean up daily handwriting check-in photos with rotation, perspective crop, uneven-lighting correction and a dated badge. 触发词：去水印、修图去水印、擦掉水印、豆包水印、打卡修图、裁剪拉正、光线不均、打标签、加角标、photo fix、remove watermark, straighten photo."
description_zh: "拍歪、光线不匀的打卡照一键修净并加日期角标；AI 生成图点名擦水印，不误伤署名。"
description_en: "One-click cleanup for skewed, unevenly lit check-in photos, plus targeted watermark erasing that keeps your signature."
version: 1.0.0
author: "<填写发布者名称>"
examples_zh: ["把这张手写打卡照裁正、调匀光线，打上今天的日期角标", "只去掉右下角豆包 AI 生成水印，保留上方我的署名", "用修图去水印 skill 处理这张图", "先去水印，再把这张拍歪的纸拉正加标签"]
examples_en: ["Straighten this handwritten check-in photo, even out lighting and add today's date badge", "Remove only the bottom-right AI-generated watermark and keep my signature", "Process this image with the photo fix skill", "Erase the watermark first, then straighten the paper and add a dated badge"]
agent_created: true
---

# 修图与去水印（photo-fix）

## 目的与分工

用一个 skill 处理两类高频图片动作：每日打卡照片一键修图、AI 生成图水印擦除。

遵循「通用规则与参数分离」：
- 通用规则固化在 `scripts/photo_cleanup.py` 与下文流程中，不写死个人口径；
- 个人/公司参数（角标风格、角标文案、署名、水印名称与位置）集中在 `references/presets.md`，供使用者自填。

## 模式选择

- 用户发来带水印的图，或说「去水印 / 擦掉水印 / 豆包水印」→ **模式 B**
- 用户发来每日英语手写打卡照，或说「裁剪 / 拉正 / 光线不均 / 打标签 / 加角标」→ **模式 A**
- 同一张图既有水印又需拉正修图 → **先 B 后 A**（先擦水印，再做几何与光线处理，避免放大水印残留）

## 模式 A：每日打卡修图

1. 取得输入图片的绝对路径；剪贴板图片先落盘，再处理。
2. 调用通用脚本（不覆盖原图，输出放在同一工作目录）：

```bash
python "<SKILL_DIR>/scripts/photo_cleanup.py" "<input>" "<output>" \
  --rotate 90 --even-light --badge --date TODAY --badge-style blue_sticker
```

参数说明：
- `--rotate`：逆时针旋转角度（0/90/180/270）。纸面已摆正时传 `0`；首次拍摄方向不明先看图再定。
- `--even-light`：LAB 照度场归一化 + 轻度 CLAHE + 纸面白平衡，专治「有的地方暗、光线不均」；不要用单纯全局提亮替代。
- `--badge`：右下角加打卡角标；`--date TODAY` 自动填当天 `YYYY-MM-DD`，传 `--date ""` 可取消日期。
- `--badge-style`：默认 `blue_sticker` 为示例默认预设；按 `references/presets.md` 替换成使用者自己的风格。
- 脚本另会自动输出 `_预览.jpg` 缩略图。

3. 自检后再宣布完成：目视核验四角无布纹、墨迹清晰无过曝、角标未压字迹；需要量化时比对九宫格亮度极差（光线不均照片通常可由 ~50 降到 ~12）。
4. 用 `present_files` 展示高清成品，并给出完整文件路径。

## 模式 B：AI 水印擦除

1. 加载内置 `buddy-image-processing` skill，严格按其 `image-edit --operation erase` 流程执行：先 `connect_cloud_service`，再提交一次 erase 任务，轮询至 `completed`，读取 `result_files[].path`。不要自行改用像素涂盖，也不要绕过该流程。
2. 构造 `--prompt` 的两条硬规则：
   - **点名具体水印**：写清水印文字与位置，例：「只擦最右下角浅灰色『豆包 AI 生成』水印」；
   - **点名必须保留的内容**：例：「保留上方黑色『<你的署名>』及其余所有文字、版式、纸纹」；
   - 禁止传「去掉所有文字」这类泛化指令，否则可能连署名一起擦掉。
3. 保存结果到清晰的文件名（不覆盖原图），并目视核验：水印完全消失、需保留署名与正文零可见改动、背景纹理自然。若有残留或误伤，如实说明，不宣称完成。
4. 输入图须非空且小于 4 MB；若命令超时拿到 `task_id`，只查询该任务，不自动重新提交。

## 复用与分档上手

- **手机最省事**：把图发进对话，说「用修图去水印 skill 处理」「打卡修图」或「去水印」，自动匹配模式。
- **电脑可定制**：命令行直调 `scripts/photo_cleanup.py`，按需改 `--rotate`、`--date`、`--badge-style`。
- **分享给别人**：分发整个 skill 文件夹（或打包 zip），对方只改 `references/presets.md` 里的个人参数即可，无需改动脚本规则。
