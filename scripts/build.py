# -*- coding: utf-8 -*-
import os, json, gc
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
from lines_data import GROUPS, L, S, CANVAS_W, ORIG_W
try:
    from lines_data import FONT, FONT_BOLD, LEFT_CAP_GROUPS, PHOTO_TEXT_GROUPS, CAP_RULES
except ImportError:
    FONT, FONT_BOLD, LEFT_CAP_GROUPS, PHOTO_TEXT_GROUPS, CAP_RULES = 'AdobeHeitiStd-Regular', None, set(), set(), []

# 画布尺寸单一来源：lines_data 的 CANVAS_W/S；H 由组范围推导，环境变量仅作一致性校验
W=CANVAS_W; H=round(max(g[2] for g in GROUPS)*S)
assert W==round(S*ORIG_W), (W,S,ORIG_W)
if 'CANVAS_W' in os.environ: assert int(os.environ['CANVAS_W'])==W, 'env CANVAS_W 与 lines_data 不一致'
if 'CANVAS_H' in os.environ: assert int(os.environ['CANVAS_H'])==H, 'env CANVAS_H 与推导值不一致'
COLORS={'dark':(74,50,38),'body':(122,106,88),'red':(168,64,52),'white':(255,250,240),
        'cream':(245,236,222),'gray':(150,138,124)}
# 渲染字体与 PSD 声明字体同类别：黑体->NotoSansCJK，宋体->NotoSerifCJK，避免声明/缓存不一致
_fam='Sans' if ('Heiti' in FONT or 'Sans' in FONT) else 'Serif'
FONT_R=f'/usr/share/fonts/opentype/noto/Noto{_fam}CJK-Regular.ttc'
FONT_B=f'/usr/share/fonts/opentype/noto/Noto{_fam}CJK-Bold.ttc'
os.makedirs('layers',exist_ok=True)
scaled=Image.open('scaled.jpg').convert('RGB')
assert scaled.size==(W,H), scaled.size
final=Image.new('RGB',(W,H),(243,233,220))
font_cache={}
def font(size,bold):
    k=(size,bold)
    if k not in font_cache:
        font_cache[k]=ImageFont.truetype(FONT_B if bold else FONT_R,size,index=0)
    return font_cache[k]
def text_width(text,size,bold,tracking):
    f=font(size,bold); w=0
    for ch in text:
        w+=f.getlength(ch)+tracking
    return w-tracking if text else 0
def draw_text(draw,text,x,y,size,color,bold,tracking):
    f=font(size,bold); cx=x
    for ch in text:
        draw.text((cx,y),ch,font=f,fill=color)
        cx+=f.getlength(ch)+tracking
    return cx-x-tracking
# 预计算每行缩放坐标/bbox
for ln in L:
    ln['yt']=ln['y']*S
    ln['w']=text_width(ln['text'],ln['size'],ln['bold'],ln['tracking'])
    if ln['align']=='center' and ln['x'] is None:
        ln['xl']=(W-ln['w'])/2
    elif ln['align']=='center':  # x为中心原图坐标
        ln['xl']=ln['x']*S-ln['w']/2
    elif ln['align']=='right':
        ln['xl']=ln['x']*S-ln['w']
    else:
        ln['xl']=ln['x']*S
    ln['h']=ln['size']*1.18


def dilate(mask, r=6):
    m=Image.fromarray((mask*255).astype(np.uint8))
    from PIL import ImageFilter as IF
    return np.asarray(m.filter(IF.MaxFilter(r*2+1)))>0


def find_separators(ink):
    """找真正的分隔线: 长且细(上下/左右邻行无墨)的连续线"""
    sep_rows=[]; sep_cols=[]
    for y in range(ink.shape[0]):
        row=ink[y]
        if row.sum()<180: continue
        d=np.diff(np.concatenate(([0],row.view(np.int8),[0])))
        starts=np.where(d==1)[0]; ends=np.where(d==-1)[0]
        for s,e in zip(starts,ends):
            if e-s>180:
                above=ink[max(0,y-4),s:e].sum(); below=ink[min(ink.shape[0]-1,y+4),s:e].sum()
                if above<(e-s)*0.2 and below<(e-s)*0.2:
                    sep_rows.append((y,s,e))
    for x in range(ink.shape[1]):
        col=ink[:,x]
        if col.sum()<60: continue
        d=np.diff(np.concatenate(([0],col.view(np.int8),[0])))
        starts=np.where(d==1)[0]; ends=np.where(d==-1)[0]
        for s,e in zip(starts,ends):
            if e-s>60:
                left=ink[s:e,max(0,x-4)].sum(); right=ink[s:e,min(ink.shape[1]-1,x+4)].sum()
                if left<(e-s)*0.2 and right<(e-s)*0.2:
                    sep_cols.append((x,s,e))
    return sep_rows,sep_cols


def clean_plate(plate, boxes):
    """字形检测掩膜 + 全分辨率扩散填充去字 (v2)
    boxes: list of (x0,y0,x1,y1) 扩大后的文字行框(plate坐标)
    原理: 原字是锐利笔画, 与大半径模糊背景差值大; 纸纹/渐变/虚化照片差值小.
    只擦字形本身(膨胀6px覆盖抗锯齿晕), 不擦整框, 无矩形色块/残影切片."""
    arr=np.asarray(plate).astype(np.float32)
    blur=np.asarray(plate.filter(ImageFilter.GaussianBlur(14))).astype(np.float32)
    dist=np.abs(arr-blur).max(axis=2)
    roi=np.zeros(dist.shape,bool)
    ink=np.zeros(dist.shape,bool)
    ink_photo=np.zeros(dist.shape,bool)
    for (x0,y0,x1,y1,mode) in boxes:
        roi[y0:y1,x0:x1]=True
        if mode=='photo':
            ink_photo[y0:y1,x0:x1] |= dist[y0:y1,x0:x1]>16
        else:
            crop=arr[y0:y1,x0:x1]
            rowmed=np.median(crop,axis=1,keepdims=True)
            dist_row=np.abs(crop-rowmed).max(axis=2)
            ink[y0:y1,x0:x1] |= (dist_row>18) | (dist[y0:y1,x0:x1]>15)
    sep_rows,sep_cols=find_separators(ink)
    mask=(dilate(ink,5)|dilate(ink_photo,9)) & roi
    for (y,s,e) in sep_rows: mask[max(0,y-1):y+2,s:e]=False
    for (x,s,e) in sep_cols: mask[s:e,max(0,x-1):x+2]=False
    for (x0,y0,x1,y1,mode) in boxes:
        if x1-x0==48 and y1-y0==48:  # 君臣佐使圆标: 整圆擦除后重绘
            yy,xx=np.mgrid[y0:y1,x0:x1]
            mask[y0:y1,x0:x1] |= (xx-(x0+x1)/2)**2+(yy-(y0+y1)/2)**2 <= 21**2
    # 扩散填充: 初值用模糊图, 迭代邻域平均只更新掩膜内
    out=arr.copy()
    # 初值: 逐行掩膜段左右边缘色线性插值(匹配横向渐变)
    for yy in range(arr.shape[0]):
        row=mask[yy]
        if not row.any(): continue
        d=np.diff(np.concatenate(([0],row.view(np.int8),[0])))
        starts=np.where(d==1)[0]; ends=np.where(d==-1)[0]
        for s,e in zip(starts,ends):
            left=arr[yy,max(0,s-15):s].mean(axis=0) if s>0 else None
            right=arr[yy,e:e+15].mean(axis=0) if e<arr.shape[1] else None
            if left is None and right is None: continue
            if left is None: left=right
            if right is None: right=left
            t=np.linspace(0,1,e-s)[:,None]
            out[yy,s:e]=left*(1-t)+right*t
    m3=mask[:,:,None]
    for _ in range(140):
        avg=(np.roll(out,1,0)+np.roll(out,-1,0)+np.roll(out,1,1)+np.roll(out,-1,1))*0.25
        out=np.where(m3,avg,out)
    # 补纸纹噪声
    rng=np.random.default_rng(42)
    noise=rng.normal(0,1.3,out.shape).astype(np.float32)
    out=np.where(m3,out+noise,out)
    return Image.fromarray(np.clip(out,0,255).astype(np.uint8)), int(mask.sum())


def anchor_x_of(timg,left,align,xl):
    bbox=timg.getchannel('A').getbbox()
    if bbox is None: return float(xl)  # 全透明兜底
    if align=='center': return float(left+(bbox[0]+bbox[2])/2)
    if align=='right': return float(left+bbox[2])
    return float(xl)
manifest={'width':W,'height':H,'groups':[]}
layer_seq=0
def save_raw(img,name):
    global layer_seq; layer_seq+=1
    fn=f'layers/L{layer_seq:04d}.raw'
    img.convert('RGBA').tobytes()
    with open(fn,'wb') as f: f.write(img.convert('RGBA').tobytes())
    return fn

for gi,(gname,gy0,gy1,segs) in enumerate(GROUPS):
    top=int(round(gy0*S)); bottom=int(round(gy1*S)) if gi<len(GROUPS)-1 else H
    plate=scaled.crop((0,top,W,bottom))
    lines=[ln for ln in L if ln['g']==gi]
    boxes=[]
    for ln in lines:
        if ln['align']=='center':
            expand=max(36,ln['w']*0.22)
            x0=int(ln['xl']-expand); x1=int(ln['xl']+ln['w']+expand)
        elif ln['align']=='right':
            x0=int(ln['xl']-max(70,ln['w']*0.4)); x1=int(ln['xl']+ln['w']+20)
        else:
            x0=int(ln['xl']-20); x1=int(ln['xl']+ln['w']+max(70,ln['w']*0.4))
        # 保护区上限
        if ln['align']=='left' and gi in LEFT_CAP_GROUPS and ln['text'] not in ('“','”'): x1=min(x1,int(W*0.81))
        # 去字框保护规则（lines_data.CAP_RULES 配置，默认空；样例图的香方/细节卡/镜面规则不要带到新图）
        for rule in CAP_RULES:
            if rule.get('group') not in (None,gi): continue
            if not (rule.get('y0',0)<=ln['y']<rule.get('y1',10**9)): continue
            if 'xl_lt' in rule and not ln['xl']<rule['xl_lt']: continue
            if 'xl_gt' in rule and not ln['xl']>rule['xl_gt']: continue
            if 'x1_max' in rule: x1=min(x1,rule['x1_max'])
            if 'x0_min' in rule: x0=max(x0,rule['x0_min'])
            if 'columns' in rule:  # [(中心上限,左界,右界),...] 按文字中心选列
                cx=ln['xl']+ln['w']/2
                for cmax,lo,hi in rule['columns']:
                    if cx<cmax: x0=max(x0,lo); x1=min(x1,hi); break
        y0=int(ln['yt']-top-ln['size']*0.9); y1=int(ln['yt']-top+ln['h']+ln['size']*0.9)
        if ln['color']=='white' and len(ln['text'])==1 and ln['text'] in '君臣佐使':
            cx=ln['xl']+ln['w']/2; cy=ln['yt']-top+ln['h']/2
            x0,x1,y0,y1=int(cx-24),int(cx+24),int(cy-24),int(cy+24)
        mode='photo' if (gi in PHOTO_TEXT_GROUPS and ln['color'] in ('white','cream')) else 'plain'
        boxes.append((max(0,x0),max(0,y0),min(W,x1),min(bottom-top,y1),mode))
    cleaned,nmask=clean_plate(plate,boxes)
    print('  mask px',nmask,flush=True)
    del plate; gc.collect()
    glayers=[]
    # 分段像素层
    for (sy0,sy1,sname) in segs:
        stop=int(round(sy0*S)); sbot=int(round(sy1*S)) if sy1<51938 else H
        seg=cleaned.crop((0,stop-top,W,sbot-top))
        fn=save_raw(seg,sname)
        glayers.append(dict(type='pixel',name=sname,file=fn,left=0,top=stop,width=W,height=sbot-stop))
        final.paste(seg,(0,stop))
        del seg
    # 圆标元素层
    badges=[ln for ln in lines if ln['color']=='white' and len(ln['text'])==1 and ln['text'] in '君臣佐使']
    if badges:
        el=Image.new('RGBA',(W,bottom-top),(0,0,0,0)); d=ImageDraw.Draw(el)
        for ln in badges:
            cx=ln['xl']+ln['w']/2; cy=ln['yt']-top+ln['h']/2; r=15
            d.ellipse([cx-r,cy-r,cx+r,cy+r],fill=(74,50,38,255))
        fn=save_raw(el,'君臣佐使圆标')
        glayers.append(dict(type='pixel',name='君臣佐使圆标',file=fn,left=0,top=top,width=W,height=bottom-top))
        final.paste(el,(0,top),el); del el
    # 文字层
    for ln in lines:
        pad=4; tw=int(np.ceil(ln['w']))+pad*2; th=int(np.ceil(ln['h']))+pad*2
        timg=Image.new('RGBA',(tw,th),(0,0,0,0)); d=ImageDraw.Draw(timg)
        draw_text(d,ln['text'],pad,pad,ln['size'],COLORS[ln['color']]+(255,),ln['bold'],ln['tracking'])
        left=int(round(ln['xl']))-pad; ttop=int(round(ln['yt']))-pad
        fn=save_raw(timg,ln['text'])
        glayers.append(dict(type='text',name=ln['text'][:40],file=fn,left=left,top=ttop,width=tw,height=th,
            text=ln['text'],x=float(ln['xl']),baseline=float(ln['yt']+ln['size']*0.92),
            size=ln['size'],color=COLORS[ln['color']],tracking=ln['tracking'],bold=ln['bold'],align=ln['align'],
            anchor_x=anchor_x_of(timg,left,ln['align'],ln['xl']),
            font=(FONT_BOLD if (ln['bold'] and FONT_BOLD) else FONT), faux_bold=bool(ln['bold'] and not FONT_BOLD)))
        final.paste(timg,(left,ttop),timg); del timg
    manifest['groups'].append(dict(name=gname,layers=glayers))
    print(gi,gname,'lines',len(lines),'layers',len(glayers),flush=True)
    del cleaned; gc.collect()

final.save(os.environ.get('OUT_PNG','out.png'))
# 合并预览与PNG同源：同一次final写final.raw供assemble.js作PSD合并图，避免旧raw残留导致不一致
_raw=final.convert('RGBA').tobytes(); open('final.raw','wb').write(_raw)
import hashlib; manifest['final_raw_sha256']=hashlib.sha256(_raw).hexdigest()
with open('manifest.json','w') as _f: json.dump(manifest,_f,ensure_ascii=False)
# 分段预览 contact: 每组缩到宽260拼两列
thumbs=[]
for gi,(gname,gy0,gy1,segs) in enumerate(GROUPS):
    top=int(round(gy0*S)); bottom=int(round(gy1*S)) if gi<len(GROUPS)-1 else H
    t=final.crop((0,top,W,bottom)); t=t.resize((260,int(t.height*260/W)))
    thumbs.append(t)
cols=3; rows=(len(thumbs)+cols-1)//cols; ch=max(t.height for t in thumbs)
contact=Image.new('RGB',(cols*264,rows*(ch+4)),(255,255,255))
for i,t in enumerate(thumbs):
    contact.paste(t,((i%cols)*264+2,(i//cols)*(ch+4)+2))
contact.save(os.environ.get('OUT_PREVIEW','preview_contact.jpg'),quality=88)
with open('manifest.json','w') as f: json.dump(manifest,f,ensure_ascii=False)
print('final saved, contact',contact.size)
