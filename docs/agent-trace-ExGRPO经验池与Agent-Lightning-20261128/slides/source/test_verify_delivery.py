"""在隔离副本注入交付错误，检查来源缺失不会掩盖内容错误。"""
import argparse,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
from pptx import Presentation


def run_cases(slides,work):
    """复制交付到work内，对真实文件运行验收器；返回逐项结果。"""
    results=[]
    with tempfile.TemporaryDirectory(prefix='verify-regression-',dir=work) as temp:
        package=Path(temp)/'delivery'
        shutil.copytree(slides.parent,package,ignore=shutil.ignore_patterns('__pycache__','*.zip'))
        root=package/'slides'
        # 外部缺失来源是可见的依赖；内容模式不应把它算成备注差异。
        with (root/'逐页讲稿.md').open('a') as f:f.write('\n测试外部依赖：[原件](../../absent-source.md)\n')
        def check(name,mode='content',expected=True,notes=True,category=None):
            p=subprocess.run([sys.executable,str(root/'source/verify_delivery.py'),'--mode',mode],capture_output=True,text=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
            r=json.loads((root/'evidence/verification.json').read_text())
            ok=(p.returncode==0)==expected and r['notes_match']==notes
            if category:ok=ok and bool(r.get(category))
            results.append({'case':name,'passed':ok,'exit_code':p.returncode,'notes_match':r['notes_match'],'errors':r.get('errors',[])})
        report=package/'report.md';original_report=report.read_bytes();report.unlink()
        check('missing_package_report_fails',expected=False,category='content_errors');report.write_bytes(original_report)
        check('missing_external_content_passes')
        check('missing_external_full_sources_fails','full-sources',False,True,'source_errors')
        md=root/'逐页讲稿.md';original_md=md.read_text()
        md.write_text(original_md+'\n[包内缺图](figures/absent.svg)\n')
        check('missing_internal_link_fails',expected=False,category='content_errors');md.write_text(original_md)
        pptx=next(root.glob('*.pptx'));original_pptx=pptx.read_bytes()
        prs=Presentation(pptx);prs.slides[0].notes_slide.notes_text_frame.text='被破坏的备注';prs.save(pptx)
        check('changed_pptx_notes_fails',expected=False,notes=False,category='content_errors');pptx.write_bytes(original_pptx)
        prs=Presentation(pptx)
        for sh in prs.slides[0].shapes:
            if sh.has_text_frame and sh.text.strip():sh.text='被破坏的投影文字';break
        prs.save(pptx)
        check('changed_pptx_text_fails',expected=False,category='content_errors');pptx.write_bytes(original_pptx)
        supplement=root/'source/notes_supplement.md';original=supplement.read_text();supplement.write_text(original+'\n附录源已变但未重建\n')
        check('stale_markdown_supplement_fails',expected=False,notes=False,category='content_errors');supplement.write_text(original)
        timing=root/'source/timing.json';original=timing.read_text();d=json.loads(original)
        if 'segments' in d:d['segments'][0]['seconds']+=1
        else:d['planned_seconds']+=1
        timing.write_text(json.dumps(d))
        check('timing_segment_drift_fails',expected=False,category='content_errors');timing.write_text(original)
        check('restored_content_passes')
    return results

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--slides',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--work',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    results=run_cases(a.slides.resolve(),a.work.resolve());a.output.write_text(json.dumps(results,ensure_ascii=False,indent=2));print(json.dumps([{'case':x['case'],'passed':x['passed']} for x in results],ensure_ascii=False))
    sys.exit(0 if all(x['passed'] for x in results) else 1)
