# ps-layering-skill

把扁平图片（banner、logo、VI手册、传单、电商详情页、海报、商品图、套图、易拉宝、长图等 15 类）复刻成合格分层 PSD + 同名 PNG 的 Muse skill，适用于 PS 图片分层处理项目。

- 板块分组、背景板/照片像素层与逐行可编辑文字层分离
- 同层级字体字号统一，满足 PS 生产审核口径（图/文分层、文字可编辑、无 AI 图层）
- 核心工具：ag-psd（写可编辑文字层）+ Python PIL/numpy（去字背景板、文字渲染）+ tesseract OCR

## 使用

把本仓库克隆到 Muse 的 custom skills 目录：

```bash
git clone https://github.com/wuhu10086ha/ps-layering-skill.git ~/workspace/custom-skills/ps-layering-skill
```

之后给 Muse 发原图 + 要求文档（+ 合格样例），它会按 `SKILL.md` 的流程执行：
先吃透要求、拆样例，再转录定位、去字背景板、组装 PSD、回读校验、打包交付。

## 核心规则（详见 SKILL.md）

- 图层下限：除 logo 外图层数必须 ≥5，少于 5 层即不合格；≥15 层建组
- AI 图层缺陷无返修机会，单张直接不合格，同批 >15% 整批不结算
- 成品必须提交派单方多维表格并标注生产日期/生产人/psd和图片情况，
  命名 大类+小类+编号+序号，PSD/PNG 同名配对
- 尺寸达标按原尺寸交付不主动缩，仅超 PSD 高度上限 30000 时最小必要缩放
- 每种图片类型差异先确认（样例/词表），不套用单一口径
- 交付前必须在真实 Photoshop 打开验证文字可编辑与对齐

## 内容

- `SKILL.md` — 完整流程与避坑（残影去字、PSD 30000px 上限、字体口径、交付方式）
- `scripts/lines_template.py` — 文字行数据模板（每张图填一份）
- `scripts/build.py` — 背景板去字 + 文字渲染 + manifest + 合成 PNG（参考实现，按图调整）
- `scripts/assemble.js` — ag-psd 组装 PSD（参考实现）
