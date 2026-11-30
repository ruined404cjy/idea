"""读取实际PPTX导出的PDF，生成逐页图与可审计文本检查结果。"""
import json,re,unicodedata,math
from pathlib import Path
import pymupdf
from PIL import Image,ImageDraw,ImageFont
from build_slides import NAME,ROOT,FP

def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
pdf=pymupdf.open(ROOT/(NAME+'.pdf'))
metrics=json.loads((ROOT/'source/layout-metrics.json').read_text())
if len(pdf)!=len(metrics['slides']):
    raise ValueError('PDF页数与构建结果不一致')
checks=[]
for i,p in enumerate(pdf):
    p.get_pixmap(matrix=pymupdf.Matrix(1.5,1.5)).save(str(ROOT/'previews'/f'slide-{i+1:02d}.png'))
    txt=norm(p.get_text());missing=[];outside=[]
    for e in metrics['slides'][i]['elements']:
        for line in e['lines']:
            if norm(line) and norm(line) not in txt:missing.append(line)
    for b in p.get_text('dict')['blocks']:
        for ln in b.get('lines',[]):
            for sp in ln['spans']:
                x0,y0,x1,y1=sp['bbox']
                if x0<-.5 or y0<-.5 or x1>p.rect.width+.5 or y1>p.rect.height+.5:outside.append({'text':sp['text'],'bounds':sp['bbox']})
    checks.append({'page':i+1,'missing_lines':missing,'text_outside_page':outside})
for start in range(0,len(pdf),6):
    board=Image.new('RGB',(1600,1440),'#E4E9ED');draw=ImageDraw.Draw(board)
    f=ImageFont.truetype(str(FP/'msyh.ttc'),19)
    for n in range(min(6,len(pdf)-start)):
        im=Image.open(ROOT/'previews'/f'slide-{start+n+1:02d}.png');im.thumbnail((768,432));x=20+(n%2)*790;y=15+(n//2)*475
        board.paste(im,(x,y));draw.text((x,y+436),f'{start+n+1:02d}',fill='#596B79',font=f)
    board.save(ROOT/'previews'/f'contact-{start//6+1}.png')
# 仅清理页号或拼图号超出现有交付范围的旧文件，保留其他预览素材。
for pattern,maximum in [('slide-*.png',len(pdf)),('contact-*.png',math.ceil(len(pdf)/6))]:
    for stale in (ROOT/'previews').glob(pattern):
        match=re.fullmatch(r'(?:slide|contact)-(\d+)\.png',stale.name)
        if match and int(match.group(1))>maximum:stale.unlink()
report={'source':'LibreOffice 7.3 actual PPTX export','pages':len(pdf),'checks':checks}
(ROOT/'source/render-checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({'pages':len(pdf),'missing':sum(len(c['missing_lines']) for c in checks),'outside':sum(len(c['text_outside_page']) for c in checks),'flagged':[c for c in checks if c['missing_lines'] or c['text_outside_page']]},ensure_ascii=False))
