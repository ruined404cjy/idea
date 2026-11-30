"""刷新完整交付的发布快照与ZIP，或验证现有快照逐字节一致。"""
import argparse,hashlib,json,zipfile
from datetime import datetime,timezone
from pathlib import Path
from build_slides import NAME

ROOT=Path(__file__).resolve().parents[2]
MANIFEST=ROOT/'slides/source/artifact-manifest.json'
ZIP=ROOT/(NAME+'-交付包.zip')


def files():
    """枚举完整交付文件，排除ZIP、清单自身与Python缓存。"""
    return sorted(p for p in ROOT.rglob('*') if p.is_file() and p!=MANIFEST and p.suffix!='.zip' and '__pycache__' not in p.parts and p.suffix!='.pyc')


def digest(path):
    """返回文件SHA256，用于发布快照与ZIP成员核对。"""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    """默认刷新清单及ZIP；--check只验证快照、成员集合与成员字节。"""
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');args=p.parse_args()
    current=files()
    if not args.check:
        verify=json.loads((ROOT/'slides/evidence/verification.json').read_text())
        if verify.get('content_status')!='PASS':raise ValueError('当前内容验收未通过')
        for name,sha in verify['sha256'].items():
            if digest(ROOT/'slides'/name)!=sha:raise ValueError('验收后的文件已变化：'+name)
        manifest={'scope':'完整private源交付发布快照；重建内容验收独立执行','root':'group-talk-20261128',
                  'created_utc':datetime.now(timezone.utc).isoformat(),'excludes':['slides/source/artifact-manifest.json','*.zip','__pycache__','*.pyc'],
                  'files':[{'path':str(x.relative_to(ROOT)),'bytes':x.stat().st_size,'sha256':digest(x)} for x in current]}
        MANIFEST.write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
        with zipfile.ZipFile(ZIP,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for path in sorted(current+[MANIFEST]):z.write(path,str(path.relative_to(ROOT)))
    manifest=json.loads(MANIFEST.read_text());recorded={x['path']:x for x in manifest['files']}
    actual={str(x.relative_to(ROOT)):x for x in current}
    if set(recorded)!=set(actual):raise ValueError('清单文件集合不一致')
    for name,path in actual.items():
        if recorded[name]['bytes']!=path.stat().st_size or recorded[name]['sha256']!=digest(path):raise ValueError('清单字节不一致：'+name)
    with zipfile.ZipFile(ZIP) as z:
        expected=set(actual)|{str(MANIFEST.relative_to(ROOT))}
        if len(z.namelist())!=len(expected) or set(z.namelist())!=expected:raise ValueError('ZIP成员不一致或重复')
        if z.testzip():raise ValueError('ZIP CRC校验失败')
        for name in expected:
            if hashlib.sha256(z.read(name)).hexdigest()!=digest(ROOT/name):raise ValueError('ZIP字节不一致：'+name)
    print(json.dumps({'status':'PASS','manifest_entries':len(actual),'zip_entries':len(expected),'zip_sha256':digest(ZIP),'zip_bytes':ZIP.stat().st_size},ensure_ascii=False))

if __name__=='__main__':main()
