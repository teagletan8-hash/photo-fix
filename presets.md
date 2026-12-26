# 参数与预设（规则与口径分离）

通用规则在 `scripts/photo_cleanup.py`；本文件只放「谁用、填什么参数」。分享给他人时，只改本文件与命令行参数，不改脚本。

## 一、默认预设（示例，使用者可替换）

| 参数 | 默认值 | 说明 |
|---|---|---|
| 角标风格 | `blue_sticker` | 希望蓝 · 贴纸对勾款（宝蓝→深蓝渐变 + 白色 ✓ 圆标 + 细投影 + 白字），寓意「希望」 |
| 角标文案 | `ENGLISH PRACTICE` | 脚本内 `add_badge(label=...)`，如需改文案传对应参数 |
| 角标日期 | 当天 `YYYY-MM-DD` | `--date TODAY` 自动填当天；`--date ""` 取消日期 |
| 光线处理 | `--even-light` | 照度场归一化 + 轻度 CLAHE + 纸面白平衡 |
| 旋转角 | `--rotate 90` | 逆时针转正；已摆正传 `--rotate 0` |
| 常见水印 | 豆包生成图右下角浅灰「豆包 AI 生成」 | 去水印时点名该水印，保留其上方署名 |
| 需保留署名 | `<填写自己的署名>` | 必须写进 erase prompt 的「保留」清单，不替使用者预设 |

## 二、他人复用时自填（不要替别人定口径）

- 角标风格：从下表选，或改 `add_badge` 文案为自已的品牌/课程名。
- 日期：是否需要、用什么日期格式。
- 署名与水印：按实际图片上的文字替换 erase prompt 中的「要擦」与「要留」两项。
- 输出目录：默认与输入同目录、不覆盖原图。

## 三、可选角标风格清单（`--badge-style`）

| 值 | 视觉 |
|---|---|
| `blue_sticker` | 希望蓝贴纸对勾（示例默认） |
| `blue` | 希望蓝渐变胶囊（无对勾） |
| `orange` | 橙红渐变胶囊 |
| `outline` | 白底橙框橙字 + 橙圆点（最不遮纸面） |
| `sticker` | 橙红贴纸对勾 |
| `duo` | 玫红转暖橙 + EN 方块 |
| `green` / `slate` | 墨绿 / 深灰胶囊 |

## 四、去水印 prompt 模板（模式 B 直接套用）

```text
Remove only the <水印颜色/位置> "<水印原文>" watermark;
keep the "<必须保留的署名/文字>" line and all other text, layout and background texture unchanged.
```

自检要点：水印完全消失；保留项零可见改动；背景无修补痕迹；输入 < 4 MB。

## 五、环境依赖

- Python 3.7+；`opencv-python-headless`、`numpy`、`Pillow`（本地已装则直接用）。
- Windows 下脚本已兼容中文路径（`np.fromfile` + `imdecode` / `imencode` + `tofile`）。
- 模式 B 依赖 WorkBuddy 内置 `buddy-image-processing` 技能与云服务连接，不在此包内自带凭据。
