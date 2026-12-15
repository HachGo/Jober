# 推广测试素材

先运行 `python3 marketing/render.py` 生成，再打开 `index.html` 一次看全部图片。生成的文件不进 git。

## 目录

| 路径 | 内容 | 能不能直接改 |
| --- | --- | --- |
| `brand.json` | **唯一的数据源**：产品名、状态、真实数字、颜色、4 个变体的文案、图片尺寸、二维码链接 | ✅ 改这里 |
| `copy/*.md` | 文案原稿，`{jobs}` 这类写法是变量 | ✅ 改这里 |
| `templates/` | 图片的 HTML 模板（`poster.html` 管版式，`visuals/` 是 4 个界面示意） | ✅ 改版式时才动 |
| `images/` | 生成的图片：每个变体 × 4 种尺寸，共 16 张 | ❌ 自动生成 |
| `ready/*.md` | 填好数字、可以直接复制的文案 | ❌ 自动生成 |
| `index.html` | 预览页 | ❌ 自动生成 |
| `test-plan.md` | 测试计划：时间、渠道、指标、判定规则 | ✅ |
| `results.csv` | 数据记录表，一行一条记录 | ✅ 每次记数据时填 |
| `stats.py` / `render.py` | 刷新数字 / 生成图片和文案 | |

## 常用操作

```bash
# 1. 从数据库刷新数字（岗位数、单位数、来源数、日期）
uv run --project server python marketing/stats.py

# 2. 重新生成图片、文案成品和预览页
python3 marketing/render.py            # 全部
python3 marketing/render.py --only A   # 只生成变体 A
```

- `render.py` 需要 Chrome 或 Edge。找不到时用 `CHROME=/路径/chrome` 指定。
- **改文案：** 改 `brand.json` 或 `copy/*.md`，再运行 `render.py`。`\n` 表示换行。
- **加变体：** 在 `brand.json` 的 `variants` 里加一项。`visual` 字段指向 `templates/visuals/` 下的一个界面示意。
- **加尺寸：** 在 `formats` 里加一项。`layout` 字段取 portrait、square、story、banner 之一。

## 二维码

每个变体用自己的问卷链接，扫码数才能分开统计（见 `copy/survey.md`）。两种做法，二选一：

- **把链接填进 `brand.json` 对应变体的 `url`：** 运行时会自动生成二维码，需要 segno 库：
  `uv run --with segno python3 marketing/render.py`
- **自己准备好二维码图片：** 放到 `assets/qr/<变体 id>.png`，例如 `assets/qr/A.png`。

两样都没有时，图上画的是虚线占位框，不能直接发出去。

小红书尺寸（xhs）的图不放二维码：平台不允许站外导流。

## 各渠道图片规格

| 文件后缀 | 尺寸 | 用在哪 |
| --- | --- | --- |
| `_xhs` | 1080×1440（3:4） | 小红书笔记封面 |
| `_square` | 1080×1080 | 朋友圈、社群、公众号 1:1 缩略图 |
| `_story` | 1080×1920（9:16） | 校园海报、视频号或抖音封面 |
| `_banner` | 900×383（2.35:1） | 公众号头图 |

## 发出去之前检查

- [ ] `stats.py` 是最近跑过的，图上和文案里的数字是当天的
- [ ] 文案对照过 `copy/positioning.md` 的“红线”
- [ ] 小红书正文里的【】都填成了真实内容，或者已经删掉
- [ ] 带二维码的图已经换成真二维码，扫码能打开对应变体的问卷
- [ ] 问卷开头有隐私说明
- [ ] 在 `results.csv` 记下了发布时间和渠道
