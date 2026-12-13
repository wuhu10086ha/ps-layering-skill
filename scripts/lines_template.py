# -*- coding: utf-8 -*-
"""lines_data.py 模板：每张详情页复制一份改名 lines_data.py 后填数据。
坐标系：y/x 用原图坐标（原图宽 ORIG_W），size 用缩放后画布字号。
S = 画布宽 / 原图宽。build.py 按 S 把坐标换算到画布。
"""
ORIG_W = 1500          # 原图宽度
CANVAS_W = ORIG_W      # 默认按原图尺寸交付（达标不主动缩）；仅高度超30000时按最小必要比例改小
FONT = 'AdobeHeitiStd-Regular'   # PSD文字层字体名，按样例/原图选：黑体此值，宋体 'AdobeSongStd-Light'
FONT_BOLD = None                 # 真Bold字重名（如有）；None时用fauxBold并在报告注明
LEFT_CAP_GROUPS = set()          # 需限制去字框右界的组号（样例图专用，换图重设）
PHOTO_TEXT_GROUPS = set()        # 照片上白字的组号（只用模糊差检测）
CAP_RULES = []                   # 去字框保护规则，默认空。例:
# {'group':4,'y0':15521,'y1':16100,'xl_lt':300,'x1_max':468}  # 左栏不越竖分隔线
# {'group':2,'y0':9400,'columns':[(270,40,282),(480,295,466),(10**9,480,752)]}  # 三列不越竖线
S = CANVAS_W / ORIG_W

# 板块组：(组名, 原图y起, 原图y止, [(段y起, 段y止, 像素层名), ...])
# 段 = 组内分段像素层（背景板/照片），段与段首尾相接覆盖整组
GROUPS = [
    ("01-首屏与标题", 0, 3600, [(0, 1850, "背景板-首屏"), (1850, 3600, "主图")]),
    ("02-正文板块", 3600, 7200, [(3600, 6100, "背景板-正文"), (6100, 7200, "产品图")]),
    # ... 按原图板块继续添加，最后一组 y止 = 原图高度
]

L = []
def add(g, text, y, x, size, color, align='left', tracking=0, bold=False):
    """g=组序号(0起) text=文字 y=原图y_top x=原图x(left为左边缘/center为中心/right为右边缘)
    size=画布字号 color=COLORS键 align=left/center/right tracking=字距(px,画布) bold=粗体"""
    L.append(dict(g=g, text=text, y=y, x=x, size=size, color=color,
                  align=align, tracking=tracking, bold=bold))
def C(g, text, y, size, color, tracking=0, bold=False):
    add(g, text, y, None, size, color, 'center', tracking, bold)   # 水平居中
def Lf(g, text, y, x, size, color, tracking=0, bold=False):
    add(g, text, y, x, size, color, 'left', tracking, bold)
def R(g, text, y, x, size, color, tracking=0, bold=False):
    add(g, text, y, x, size, color, 'right', tracking, bold)

# 示例（坐标为原图坐标，字号为画布字号）
Lf(0, "东方", 91, 113, 24, 'dark')
C(0, "主标题·产品名", 1376, 44, 'dark')
C(0, "ENGLISH SUBTITLE", 1752, 13, 'dark', tracking=3)
Lf(1, "正文第一行", 4498, 218, 26, 'body')
Lf(1, "强调行", 4596, 218, 26, 'red', bold=True)
