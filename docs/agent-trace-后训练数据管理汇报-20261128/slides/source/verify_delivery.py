"""分别核验生成内容、包内引用和原工作区来源；内容模式可在独立解包后执行。"""
import argparse,hashlib,json,os,re,sys,unicodedata
from pathlib import Path
from xml.etree import ElementTree
import pymupdf
from pptx import Presentation
from build_slides import ROOT,NAME
from deck_data import SLIDES,SOURCES


def norm(text):
    """规范化Unicode与空白，比较不同容器导出的同一段文字。"""
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',text))


def check_sources(root):
    """返回包内引用错误和外部依赖状态；HTTPS记录定位，不作在线可用性测试。"""
    package=root.parent
    internal=[f'完整交付缺少：{name}' for name in ['README.md','report.md','speaker-notes.md'] if not (package/name).is_file()]
    external={};remote=set()
    refs=[('来源键 '+key,root,value['url']) for key,value in SOURCES.items()]
    for p in sorted(package.rglob('*.md')):
        if '__pycache__' in p.parts:continue
        # 代码块中的路径是示例命令，不属于Markdown链接。
        text=re.sub(r'```.*?```','',p.read_text(),flags=re.S)
        refs += [(str(p.relative_to(package)),p.parent,url) for url in re.findall(r'\]\(([^)]+)\)',text)]
    for label,base,url in refs:
        if url.startswith(('https:','http:')):remote.add(url);continue
        if url.startswith('#'):continue
        target=re.sub(r':\d+$','',url.split('#')[0].strip('<>'))
        path=(base/target).resolve()
        # ZIP在内容验收后生成，其成员与字节由发布快照检查负责。
        if path==package/(NAME+'-交付包.zip'):continue
        if path.is_relative_to(package):
            if not path.exists():internal.append(f'{label}包内链接缺失：{url}')
        else:
            key=os.path.relpath(path,root)
            external.setdefault(key,{'path':key,'exists':path.exists(),'references':[]})['references'].append(label)
    return internal,list(external.values()),sorted(remote)


def verify(root,mode):
    """检查当前文件实物并返回报告；来源错误始终与备注内容错误独立。"""
    content=[];note_errors=[];expected=len(SLIDES)
    pptx=root/(NAME+'.pptx');pdf_path=root/(NAME+'.pdf')
    prs=Presentation(pptx);pdf=pymupdf.open(pdf_path)
    if len(prs.slides)!=expected or len(pdf)!=expected:content.append('页面数量不一致')
    layout=json.loads((root/'source/layout-metrics.json').read_text())
    if layout['checks']:content.append('布局检查存在异常')
    if len(layout['slides'])!=expected:content.append('布局记录页数不一致')
    missing=[];outside=[]
    for n,(slide,spec) in enumerate(zip(prs.slides,SLIDES),1):
        refs='\n'.join(f"[{k}] {SOURCES[k]['title']}\n{SOURCES[k]['url']}\n{SOURCES[k]['detail']}" for k in spec['sources'])
        if slide.notes_slide.notes_text_frame.text != spec['notes']+'\n\n来源\n'+refs:note_errors.append(f'第{n}页PPTX备注不一致')
        metric=layout['slides'][n-1]
        actual=[norm(sh.text) for sh in slide.shapes if sh.has_text_frame and sh.text.strip()]
        wanted=[norm(e['text']) for e in metric['elements'] if e['kind']=='text' and e['text'].strip()]
        if actual!=wanted:content.append(f'第{n}页PPTX正文与布局记录不一致')
        if norm(spec['title']) not in ''.join(actual):content.append(f'第{n}页标题与页面源不一致')
        svg=ElementTree.parse(root/'figures'/f'slide-{n:02d}.svg')
        svg_text=[norm(''.join(e.itertext())) for e in svg.iter() if e.tag.endswith('}text') and norm(''.join(e.itertext()))]
        lines=[norm(line) for e in metric['elements'] for line in e['lines'] if norm(line)]
        if svg_text!=lines:content.append(f'第{n}页SVG文字不一致')
        if not (root/'previews'/f'slide-{n:02d}.png').is_file():content.append(f'第{n}页预览缺失')
        if n<=len(pdf):
            page=pdf[n-1];text=norm(page.get_text())
            missing += [{'page':n,'line':line} for line in lines if line not in text]
            for b in page.get_text('dict')['blocks']:
                for ln in b.get('lines',[]):
                    for sp in ln['spans']:
                        x0,y0,x1,y1=sp['bbox']
                        if x0<-.5 or y0<-.5 or x1>page.rect.width+.5 or y1>page.rect.height+.5:outside.append({'page':n,'text':sp['text']})
    if missing:content.append('实际PDF存在文字缺失')
    if outside:content.append('实际PDF存在文字越界')
    notes=(root/'逐页讲稿.md').read_text()
    sections=re.split(r'\n## \d{2} ',notes)[1:]
    if len(sections)!=expected:note_errors.append('Markdown逐页章节数量不一致')
    for n,spec in enumerate(SLIDES,1):
        if n>len(sections) or spec['notes'] not in sections[n-1]:note_errors.append(f'第{n}页Markdown讲稿不一致')
    supplement=(root/'source/notes_supplement.md').read_text().replace('# 备问与参数','# 补充与备问',1).replace('](../evidence/','](evidence/')
    if supplement not in notes:note_errors.append('Markdown附录与构建源不一致')
    timing=json.loads((root/'source/timing.json').read_text())
    if timing['planned_seconds']!=sum(s['seconds'] for s in SLIDES):content.append('总时间预算不一致')
    segments=timing.get('segments',[])
    route=(root/'讲述路线.md').read_text()
    if len(segments)!=7:content.append('分段时间记录不完整')
    for seg in segments:
        total=sum(s['seconds'] for s in SLIDES[seg['first']-1:seg['last']])
        if total!=seg['seconds']:content.append('分段时间预算不一致')
        pattern=rf"\| {seg['first']}–{seg['last']} \| [^|]+ \| {total}秒 \| {seg['short_seconds']}秒 \|"
        if not re.search(pattern,route):content.append('路线文档与逐页预算不一致')
    if sum(x['short_seconds'] for x in segments)!=900:content.append('15分钟路线总数不一致')
    internal,external,remote=check_sources(root)
    source_errors=['原工作区来源缺失：'+x['path'] for x in external if not x['exists']]
    content+=note_errors+internal
    errors=content+(source_errors if mode=='full-sources' else [])
    return {'status':'PASS' if not errors else 'FAIL','mode':mode,'pages':expected,
            'native_shapes':sum(len(s.shapes) for s in prs.slides),'notes_match':not note_errors,
            'content_status':'PASS' if not content else 'FAIL',
            'source_status':('PASS' if not source_errors else 'FAIL') if mode=='full-sources' else 'NOT_REQUIRED',
            'external_missing_count':len(source_errors),'external_dependencies':external,
            'https_references':remote,'https_scope':'固定出处定位；本命令不验证网站在线可用性',
            'pdf_missing_lines':len(missing),'pdf_text_outside_page':len(outside),
            'planned_speaking_seconds':sum(s['seconds'] for s in SLIDES),'timing_scope':'编排预算，尚待主讲人排练',
            'export':'LibreOffice 7.3.7.2；实际PPTX转PDF','powerpoint_live_playback_tested':False,
            'sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [pptx,pdf_path,root/'逐页讲稿.md']},
            'content_errors':content,'note_errors':note_errors,'source_errors':source_errors,'errors':errors}


def main():
    """执行content或full-sources模式；将独立的内容和来源状态写入JSON。"""
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=['content','full-sources'],default='content')
    p.add_argument('--output',type=Path)
    args=p.parse_args();report=verify(ROOT.resolve(),args.mode)
    output=args.output or ROOT/'evidence/verification.json'
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({k:report[k] for k in ['status','mode','pages','notes_match','content_status','source_status','external_missing_count','pdf_missing_lines','pdf_text_outside_page','errors']},ensure_ascii=False))
    sys.exit(0 if report['status']=='PASS' else 1)

if __name__=='__main__':main()
