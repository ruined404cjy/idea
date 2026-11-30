"""构建原生形状 PPTX、等价 SVG、讲稿与逐项可审计的布局记录。"""
from __future__ import annotations
import html,json,re,math,os
from pathlib import Path
from PIL import ImageFont
from pptx import Presentation
from pptx.util import Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE,MSO_CONNECTOR
from pptx.enum.text import MSO_AUTO_SIZE
from pptx.oxml.xmlchemy import OxmlElement
from deck_data import SLIDES,SOURCES,TRACE_CURVE,MEASUREMENTS

ROOT=Path(__file__).resolve().parents[1]
NAME='Agent-Trace-轨迹复用与数据管理-20261128'
W,H=960,540
BG,WHITE,INK,SUB='F5F7F8','FFFFFF','263747','596B79'
BLUE,TEAL,AMBER,RED='55768A','397E76','AB8045','B3665E'
PALE,GREEN,SAND,BORDER='E7EEF2','EAF2EE','F4EEE3','D6DEE3'
FONT='Microsoft YaHei'
FP=Path(os.environ.get('SLIDES_LO_FONT_DIR',str(Path.home()/'.local/share/fonts')))
FONTS={}
CHECKS=[]


def font(size,bold=False):
    key=(size,bold)
    if key not in FONTS:
        FONTS[key]=ImageFont.truetype(str(FP/('msyhbd.ttc' if bold else 'msyh.ttc')),round(size*4))
    return FONTS[key]


def wrap(text,width,size,bold=False):
    """以真实字体测宽，长标识符也可在字符边界换行。"""
    f=font(size,bold);out=[]
    for para in str(text).split('\n'):
        line=''
        for token in re.findall(r'[A-Za-z0-9_.,%/+−–×=]+|.',para):
            if f.getlength(token)/4>width/1.025:
                units=list(token)
            else: units=[token]
            for unit in units:
                if line and f.getlength(line+unit)/4>width/1.025:
                    out.append(line.rstrip());line=unit.lstrip()
                else: line+=unit
        out.append(line.rstrip())
    return out


def rgb(c):return RGBColor.from_string(c)


class Canvas:
    """文字一律通过 text 记账；几何原语同时输出 PPTX 与 SVG。"""
    def __init__(self,prs,n,spec):
        self.slide=prs.slides.add_slide(prs.slide_layouts[6]);self.n=n;self.spec=spec;self.elements=[]
        self.slide.background.fill.solid();self.slide.background.fill.fore_color.rgb=rgb(BG)
        self.svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540"><rect width="960" height="540" fill="#{BG}"/>']
    def box(self,x,y,w,h,fill=WHITE,stroke=BORDER,rounding=6):
        sh=self.slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounding else MSO_SHAPE.RECTANGLE,Pt(x),Pt(y),Pt(w),Pt(h))
        if rounding:sh.adjustments[0]=min(.5,rounding/min(w,h))
        sh.fill.solid();sh.fill.fore_color.rgb=rgb(fill)
        if stroke:sh.line.color.rgb=rgb(stroke);sh.line.width=Pt(.7)
        else:sh.line.fill.background()
        sh._element.spPr.append(OxmlElement('a:effectLst'))
        self.svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rounding}" fill="#{fill}" stroke="#{stroke or fill}" stroke-width=".7"/>')
        return sh
    def text(self,x,y,w,h,t,size=14,bold=False,ink=INK):
        t=str(t);lines=wrap(t,w,size,bold);expected=len(lines)*size*1.22
        if expected>h+2:CHECKS.append(dict(slide=self.n,text=t,expected_height=round(expected,2),box_height=h))
        if x<44 or y<22 or x+w>916.1 or y+h>530.1:
            CHECKS.append(dict(slide=self.n,text=t,bounds=[x,y,w,h]))
        tb=self.slide.shapes.add_textbox(Pt(x),Pt(y),Pt(w),Pt(h));tf=tb.text_frame
        tf.clear();tf.word_wrap=False;tf.auto_size=MSO_AUTO_SIZE.NONE
        tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
        for i,line in enumerate(lines):
            p=tf.paragraphs[0] if i==0 else tf.add_paragraph();p.space_before=p.space_after=Pt(0);p.line_spacing=1.22
            run=p.add_run();run.text=line;run.font.name=FONT;run.font.size=Pt(size);run.font.bold=bold;run.font.color.rgb=rgb(ink)
            for tag in ['a:ea','a:cs']:
                el=OxmlElement(tag);el.set('typeface',FONT);run._r.get_or_add_rPr().append(el)
            self.svg.append(f'<text x="{x}" y="{y+size*.98+i*size*1.22}" font-family="Microsoft YaHei" font-size="{size}" font-weight="{700 if bold else 400}" fill="#{ink}">{html.escape(line)}</text>')
        self.elements.append(dict(kind='text',x=x,y=y,w=w,h=h,text=t,size=size,lines=lines))
    def line(self,x1,y1,x2,y2,ink=BORDER,width=1.0,arrow=False):
        sh=self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Pt(x1),Pt(y1),Pt(x2),Pt(y2))
        sh.line.color.rgb=rgb(ink);sh.line.width=Pt(width)
        if arrow:
            el=OxmlElement('a:tailEnd');el.set('type','triangle');el.set('w','sm');el.set('len','sm')
            sh._element.spPr.find('{http://schemas.openxmlformats.org/drawingml/2006/main}ln').append(el)
        self.svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#{ink}" stroke-width="{width}"/>')
        if arrow:
            a=math.atan2(y2-y1,x2-x1)
            pts=[(x2,y2),(x2-7*math.cos(a-.4),y2-7*math.sin(a-.4)),(x2-7*math.cos(a+.4),y2-7*math.sin(a+.4))]
            self.svg.append('<polygon points="'+' '.join(f'{x},{y}' for x,y in pts)+f'" fill="#{ink}"/>')
    def polyline(self,points,color=TEAL,width=2):
        # 连续原生连接器与节点圆点；SVG 中保留一条完整 polyline。
        for (x1,y1),(x2,y2) in zip(points,points[1:]):
            sh=self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Pt(x1),Pt(y1),Pt(x2),Pt(y2))
            sh.line.color.rgb=rgb(color);sh.line.width=Pt(width)
        self.svg.append('<polyline points="'+' '.join(f'{x},{y}' for x,y in points)+f'" fill="none" stroke="#{color}" stroke-width="{width}"/>')
        for x,y in points:
            sh=self.slide.shapes.add_shape(MSO_SHAPE.OVAL,Pt(x-1.7),Pt(y-1.7),Pt(3.4),Pt(3.4))
            sh.fill.solid();sh.fill.fore_color.rgb=rgb(color);sh.line.fill.background()
            self.svg.append(f'<circle cx="{x}" cy="{y}" r="1.7" fill="#{color}"/>')
    def stacked_bar(self,x,y,w,h,values,colors,maxval=None):
        """堆叠段共用真实零基线比例；图例和数字放在条外。"""
        total=sum(values);scale=w/(maxval if maxval is not None else total)
        self.line(x,y-2,x,y+h+2)
        for value,color in zip(values,colors):
            bw=value*scale
            if bw>0:self.box(x,y,bw,h,color,None,0)
            x+=bw
    def pill(self,x,y,w,t,color=TEAL):
        self.box(x,y,w,26,GREEN if color==TEAL else SAND,None,13)
        self.text(x+9,y+4,w-18,19,t,12,True,color)
    def code_box(self,x,y,w,h,t,size=12):
        self.box(x,y,w,h,PALE,None,4)
        self.text(x+12,y+10,w-24,h-20,t,size,ink=INK)
    def header(self):
        s=self.spec
        self.text(48,25,864,18,s['section']+'  |  '+s['topic'],11,True,BLUE)
        self.text(48,51,864,64,s['title'],26,True)
        if s['subtitle']:self.text(48,120,864,36,s['subtitle'],14,ink=SUB)
        self.page_number()
    def page_number(self):self.text(846,514,66,14,f'{self.n:02d} / {len(SLIDES):02d}',9,ink='A3ADB5')
    def finish(self):
        s=self.spec;refs='\n'.join(f"[{k}] {SOURCES[k]['title']}\n{SOURCES[k]['url']}\n{SOURCES[k]['detail']}" for k in s['sources'])
        self.slide.notes_slide.notes_text_frame.text=s['notes']+'\n\n来源\n'+refs
        self.svg.append('</svg>');(ROOT/'figures'/f'slide-{self.n:02d}.svg').write_text('\n'.join(self.svg))
        return dict(page=self.n,title=s['title'],elements=self.elements)


def txt(c,x,y,w,t,size=14,bold=False,color=INK):
    """按 1.22 行高计算显式裕量；不压缩字号。"""
    h=math.ceil(len(wrap(str(t),w,size,bold))*size*1.22)+3
    c.text(x,y,w,h,t,size,bold,color)
    return y+h


def panel(c,x,y,w,h,title,fill=WHITE):
    c.box(x,y,w,h,fill)
    txt(c,x+14,y+11,w-28,title,15,True,BLUE)


def prose(c,x,y,w,items,size=13,gap=9,limit=500):
    for t in items:y=txt(c,x,y,w,t,size)+gap
    if y-gap>limit:CHECKS.append(dict(slide=c.n,prose_bottom=y-gap,limit=limit))
    return y


def bars(c,x,y,w,rows,maxval=None,rowh=44,numberw=104):
    """标签在条上方，数值在条右侧；所有条以共同 0 起点绘制。"""
    maxval=maxval if maxval is not None else max(r[1] for r in rows)
    plot=w-numberw-8
    for i,(label,value,number,color) in enumerate(rows):
        yy=y+i*rowh
        txt(c,x,yy,w,label,11.5,True)
        by=yy+19;bw=plot*value/maxval
        c.line(x,by-2,x,by+13)
        if value>0:c.box(x,by,max(2.0,bw),11,color,None,0)
        txt(c,x+max(2.0,bw)+7,by-3,numberw,number,11.5,True,color)


def table(c,x,y,width,columns,rows,widths,rowh=42,size=12):
    hh=30;pos=[x]
    for ww in widths:pos.append(pos[-1]+ww)
    c.box(x,y,width,hh,PALE,None,0)
    for j,t in enumerate(columns):c.text(pos[j]+8,y+6,widths[j]-16,hh-8,t,11,True,BLUE)
    for i,row in enumerate(rows):
        yy=y+hh+i*rowh;c.box(x,yy,width,rowh,WHITE if i%2==0 else BG,None,0)
        for j,t in enumerate(row):c.text(pos[j]+8,yy+6,widths[j]-16,rowh-9,str(t),size,j==0)
        c.line(x,yy+rowh,x+width,yy+rowh)


def legend(c,x,y,entries,step=100):
    for i,(label,color) in enumerate(entries):
        xx=x+i*step;c.box(xx,y+3,8,8,color,None,0);txt(c,xx+13,y,step-16,label,11,color=SUB)


def render(c,s):
    k=s['kind']
    if k=='cover':
        txt(c,56,32,840,'AGENT TRACE  /  后训练数据管理',12,True,BLUE)
        c.box(56,151,6,164,TEAL,None,0)
        txt(c,88,153,790,s['title'],40,True)
        txt(c,89,233,780,s['subtitle'],22,color=SUB)
        for i,t in enumerate(['原理与数据形态','ExGRPO 存储实测','Agent Lightning 剖析与对照']):
            xx=56+i*292;txt(c,xx,365,274,f'0{i+1}',15,True,TEAL)
            txt(c,xx,401,274,t,17,True)
        txt(c,56,485,780,'组内技术汇报  ·  2026 年 11 月',12,color=SUB)
        c.page_number();return
    c.header()
    if k=='overview_contract':
        panel(c,48,166,442,332,'讨论对象与问题来源',WHITE)
        left_items=[
            ('01 执行轨迹（Trace）','模型完成数学推理或代码修复任务时留下的完整交互记录，包括输入题目、推理过程、多轮工具调用、环境返回与结果得分。',BLUE),
            ('02 轨迹保存与复用需求','生成长多轮轨迹消耗大量推理算力；保存历史成功轨迹可用于强化学习复用（如 ExGRPO），也可支持监督微调、失败分析与重评分。',TEAL),
            ('03 数据库与系统管理问题','多轮轨迹单条体积远超短文本，长期累积后引发内存容量、检查点保存停顿、每步读取放大、故障恢复与跨运行共享等问题。',AMBER)]
        for i,(head,body,col) in enumerate(left_items):
            yy=204+i*96
            c.box(62,yy,414,86,BG if i!=1 else GREEN,None,5);c.box(62,yy,4,86,col,None,0)
            txt(c,76,yy+7,390,head,13.5,True,col)
            txt(c,76,yy+30,390,body,11.5)
        panel(c,510,166,402,332,'汇报结构与研究主线',WHITE)
        right_items=[
            ('第一部分 · 原理与数据形态','介绍强化学习基本循环、GRPO 与 ExGRPO 工作流程，并剖析真实多轮编码轨迹的字段构成与前缀增长特征。',BLUE),
            ('第二部分 · ExGRPO 存储实测','以 ExGRPO 历史经验池为对象，对照全内存文件与 PostgreSQL，测量容量、刷盘停顿、每步读取、恢复与并发。',TEAL),
            ('第三部分 · Agent Lightning 与存储方案','剖析跨框架后训练中间件 Agent Lightning 的两代实现，对比原生数据库与“目录 + 前缀列存”方案的实测表现。',TEAL)]
        for i,(head,body,col) in enumerate(right_items):
            yy=204+i*96
            c.box(524,yy,374,86,WHITE,BORDER,5);c.box(524,yy,4,86,col,None,0)
            txt(c,538,yy+7,350,head,13.5,True,col)
            txt(c,538,yy+30,350,body,11.5)
    elif k=='rl_loop':
        steps=[('01 抽取题目','从题库取出一批\n数学或代码任务',BLUE),
               ('02 模型作答','每题独立生成\n多条候选过程',TEAL),
               ('03 程序判分','核验答案或单测\n给出 0 / 1 得分',BLUE),
               ('04 计算优势','比较同题多次作答\n区分鼓励与抑制',TEAL),
               ('05 更新参数','提高高分轨迹概率\n压低低分轨迹概率',AMBER)]
        for i,(head,body,col) in enumerate(steps):
            xx=48+i*177.5
            c.box(xx,166,154,76,WHITE);c.box(xx,166,154,4,col,None,0)
            txt(c,xx+10,175,134,head,13,True,col)
            txt(c,xx+10,199,134,body,11.5)
            if i<4:c.line(xx+156,204,xx+174,204,BLUE,1.2,True)
        # 底部回环连线表示参数更新后进入下一轮作答。
        c.line(835,243,835,260,TEAL,1.2)
        c.line(835,260,125,260,TEAL,1.2)
        c.line(125,260,125,245,TEAL,1.2,True)
        c.box(366,249,228,21,GREEN,None,10)
        txt(c,382,251,196,'用更新后的模型进入下一批作答',11,True,TEAL)
        cards=[('策略（Policy）','正在训练的大模型本身。给定题目与已生成内容，模型为下一个词元（token）分配生成概率。',BLUE,WHITE),
               ('轨迹（Trajectory / Rollout）','模型完整解答一次任务留下的全过程记录，包含推理过程、多轮工具调用、环境返回与最终答案。',TEAL,GREEN),
               ('奖励（Reward）','由答案核验器或单元测试给出的客观得分（答对记 1、答错记 0），用来区分值得学习的轨迹。',AMBER,WHITE),
               ('采集批（Batch）','每轮从题库抽取的一组题目（如 128 题）；模型对每题生成多条候选（如 8 条），合成该步训练数据。',BLUE,PALE)]
        for idx,(title,desc,col,fill) in enumerate(cards):
            col_i,row_i=idx%2,idx//2
            xx=48+col_i*442;yy=282+row_i*114
            c.box(xx,yy,422,102,fill);c.box(xx,yy,4,102,col,None,0)
            txt(c,xx+16,yy+11,392,title,15,True,col)
            txt(c,xx+16,yy+39,392,desc,12.5)
    elif k=='grpo':
        c.code_box(48,166,864,46,'同一道题生成 8 条候选 → 程序自动判分（0 或 1） → 以组内平均分为基准，计算每条候选的“相对优势”',13.5)
        for r,(label,vals,desc) in enumerate([
            ('部分成功\n2 对 / 6 错',[1,0,0,1,0,0,0,0],'组内均分 0.25\n答对 +0.75 · 答错 −0.25'),
            ('全部错误\n0 对 / 8 错',[0]*8,'组内均分 0.00\n相对优势全为 0')]):
            yy=232+r*96;txt(c,48,yy+6,132,label,15.5,True)
            for j,v in enumerate(vals):
                xx=192+j*55;c.box(xx,yy,44,48,GREEN if v else SAND,None,5)
                txt(c,xx+14,yy+8,26,str(v),22,True,TEAL if v else AMBER)
            txt(c,644,yy+4,268,desc,15,True,TEAL if r==0 else AMBER)
        panel(c,48,418,422,80,'普通 GRPO 的效率痛点',SAND)
        txt(c,62,448,394,'难题常连续出现“8 条全错”，已掌握题则“8 条全对”；推理算力已消耗，组内无差异导致优势为 0。',12)
        panel(c,490,418,422,80,'引出历史轨迹复用（ExGRPO）',GREEN)
        txt(c,504,448,394,'不少难题在更早轮次曾偶尔答对，普通 GRPO 用完即弃；保留历史成功轨迹供后续混入，可重启学习信号。',12)
    elif k=='exgrpo_diff':
        table(c,48,166,504,['对比维度','普通 GRPO','ExGRPO（历史经验复用）'],[
            ['候选构成','每题现生成 8 条新候选','经验题现生成 7 条新候选\n+ 混入 1 条历史成功轨迹'],
            ['历史数据','当批更新后即丢弃，\n无跨批次留存','按题建立历史经验池，\n留存多条成功轨迹（每题 R 条）'],
            ['难题全错时','8 条全错 → 均分 0，\n组内优势全为 0','7 新全错 + 1 旧成功 → 均分 1/8\n旧轨迹 +7/8，新候选 −1/8'],
            ['额外保存','仅当前批生成内容\n与即时得分','完整历史文本 + 当年采样时的\n逐词元概率（old_log_prob）']],
            [92,174,238],75,11.5)
        panel(c,572,166,340,158,'保存采样概率（old_log_prob）的原因',GREEN)
        txt(c,586,204,312,'旧轨迹由更早版本模型生成，与当前模型输出习惯不同（离策略数据）。参数更新时须对比当前与当年采样模型的概率差异，控制更新幅度、避免过时样本引入偏差。',12)
        panel(c,572,340,340,158,'多条历史中筛选单条（低熵优先）',WHITE)
        txt(c,586,378,312,'每道经验题在池中保存多条不同成功轨迹（记为 R 条，默认 R=4）。每轮先读出该题全部 R 条历史，用当前模型评估不确定度（熵），选当前模型最有把握（低熵）的 1 条混入本批。',12)
    elif k=='exgrpo_workflow':
        panel(c,48,166,500,332,'单次混合批工作流 · 128 题 / 1,024 个候选位置')
        c.code_box(64,204,468,48,'64 道普通题 → 每题现生成 8 条新候选（共 512 条）',13)
        c.code_box(64,264,468,70,'64 道经验题 → 从经验池读出全部 64×4 = 256 条历史\n当前模型评熵选 64 条低熵旧轨迹 + 现生成 448 条新候选',12.5)
        c.line(298,253,298,262,BLUE,1.1,True)
        c.line(298,335,298,348,TEAL,1.1,True)
        txt(c,64,352,468,'合成 1,024 条候选 → 统一判分 → 先采集新成功入池 → 再更新参数',12.5,True,TEAL)
        c.code_box(64,394,468,90,'经验池维护规则（按同题 8 条候选的答对数量）\n· 部分成功（1–7 对）：成功轨迹去重入池，保留后续复用\n· 全对（8/8）：题目视为已掌握，移出清理；全错：无新增',12)
        panel(c,568,166,344,102,'CPU 侧 · 长期维护跨批经验池',GREEN)
        txt(c,582,202,316,'按题索引与难度分桶保存历史文本和 old_log_prob，随训练检查点整池写盘。',12.5)
        panel(c,568,280,344,96,'GPU 侧 · 仅承担当前批计算',PALE)
        txt(c,582,316,316,'存放模型权重与当前批次前向/反向计算数据，单步更新完成后即释放。',12.5)
        panel(c,568,388,344,110,'由此引出的两类核心存储负担',SAND)
        prose(c,582,422,316,['① 容量与保存：长轨迹随训练累积达数十 GiB。','② 每步 R 倍读放大：最终复用 64 条（6.25%），但选择前须先读出 256 条（R=4）。'],11.5,gap=6)
    elif k=='paper_scale':
        panel(c,48,166,416,143,'六项数学均值 · 零基线')
        bars(c,62,204,388,[('On-Policy',45.3,'45.3',BLUE),('ExGRPO',48.3,'48.3',TEAL)],60,40)
        c.pill(319,174,128,'+3.0 pp')
        panel(c,488,166,424,143,'训练步耗时 / 秒')
        bars(c,502,204,396,[('On-Policy',155.38,'155.38 s',BLUE),('ExGRPO',184.92,'184.92 s',TEAL)],220,40)
        c.pill(781,174,112,'+19%',AMBER)
        table(c,48,322,864,['场景 / 参考','单批与上下文规模','单条 / 终池特征','存储管理含义'],[
            ['ExGRPO v2\n短数学','45K 题库\n每批 128 题 × 8 候选','202,011 条 ≈ 1.77 GB\n约 9 KiB/条','CPU 内存与 pickle\n承载短数学经验'],
            ['DAPO v2\n长推理','512 × 16 = 8,192\n上限约 20K tokens','动态补采增加\n在途与生成总量','高并发放大在途\n内存与传输'],
            ['SWE-smith\n编码长轨迹','平均 29.8 轮\np99 为 87 轮','核心 294–434 KiB/条\n16K / 64K 预算','十万条达到数十 GiB\n保存与读取瓶颈']],
            [148,222,258,236],48,11.5)
    elif k=='trace_anatomy':
        panel(c,48,166,415,332,'SWE-smith row #30 · resolved=true · 25 轮')
        c.code_box(62,203,387,148,
            'Turn 01  prompt 2.78 KB → reply 1.07 KB\n'
            'Turn 03  工具观测 +15.36 KB → 累计 23.5 KB\n'
            'Turn 12  补丁回复 +5.10 KB → 累计 42.5 KB\n'
            'Turn 25  prompt 73.59 KB；本轮新增 0.48 KB',12)
        prose(c,62,366,387,[
            'ExGRPO：question_id / text / token_ids / old_log_prob',
            'Lightning：Rollout → Attempt → Span(v0.3) / Event(v1.0)',
            '公共重载荷：历史消息前缀 / token IDs / MoE 路由'],12,gap=11)
        panel(c,483,166,429,332,'真实逐轮累计字节 / KB（十进制）')
        legend(c,535,201,[('逐轮全量重存',RED),('不可变前缀',TEAL)],175)
        px,py,pw,ph=539,239,296,166
        for v in [0,400,800,1200]:
            yy=py+ph-ph*v/1200;c.line(px,yy,px+pw,yy,BORDER,.6)
            txt(c,493,yy-7,41,str(v),10,color=SUB)
        for turn in [1,10,20,25]:
            xx=px+(turn-1)/24*pw;txt(c,xx-5,410,27,str(turn),10,color=SUB)
        for index,col in [(1,RED),(2,TEAL)]:
            pts=[(px+(r[0]-1)/24*pw,py+ph-r[index]/1000/1200*ph) for r in TRACE_CURVE]
            c.polyline(pts,col)
        txt(c,762,219,122,'1,093.8 KB',11,True,RED)
        txt(c,770,378,115,'73.8 KB',11,True,TEAL)
        c.pill(604,264,134,'单条 14.8×',AMBER)
        txt(c,856,410,42,'Turn',10,color=SUB)
        prose(c,497,440,398,['7.67 GB → 367.4 MB  ·  总体 20.87×',
                                 '重复 95.21%  ·  51+ 轮 34.88× / 97.13%'],12,gap=9)
    elif k=='workload_cache':
        panel(c,48,166,440,196,'1,600 条总核心载荷 / MiB')
        bars(c,62,205,412,[('短数学 1K · 16 KiB/条',25,'25.0',BLUE),
            ('长编码 16K · 294 KiB/条 · 18.4×',460.6,'460.6',TEAL),
            ('长编码 64K · 434 KiB/条 · 27.1×',678.5,'678.5',TEAL)],750,47)
        panel(c,48,374,440,124,'固定 64 MiB LRU · 缓存命中率')
        bars(c,62,411,412,[('短数学 1K',100,'100.0%',BLUE),('长编码 16K',6.7,'6.7%',RED)],100,40)
        panel(c,508,166,404,190,'两个独立容量规划维度',GREEN)
        prose(c,522,205,376,['长期容量：活跃题数 N × 每题历史数 R × 单条体积',
            '单步访问：每批经验题数 × R × 单条体积',
            '默认 64 道经验题、R=4：每步读 256 条（核心 73.5 MiB、解码 100.5 MiB），最终复用 64 条。'],12.5,gap=11)
        panel(c,508,369,404,129,'三后端同字段、同接口')
        prose(c,522,405,376,['pickle 全池同步保存；memory 读取基线；PG 事务写入。',
            '263 项基准：261 通过，2 项达 8 GiB 守卫。冷态 pickle RSS 82.0 → 759.8 MiB（9.3×）。'],12,gap=9)
    elif k=='arm_scale':
        panel(c,48,166,440,332,'全池 pickle 同步保存 / 秒')
        legend(c,62,204,[('dump+flush',BLUE),('fsync+replace',RED)],158)
        pending=MEASUREMENTS['arm_100k_64k']
        rows=[('16k @16K',40.48,None),('40k @16K',115.80,None),
              ('40k @64K',138.10,[29.8,108.3]),('100k @16K',266.88,[68.1,198.8])]
        if pending:rows.append(('100k @64K',pending['save_seconds'],[pending['dump_seconds'],pending['fsync_seconds']]))
        maximum=max(r[1] for r in rows)*1.04
        for i,(label,total,parts) in enumerate(rows):
            yy=233+i*45;txt(c,62,yy,396,label,12,True)
            vals=parts or [total];c.stacked_bar(62,yy+20,296,11,vals,[BLUE,RED],maximum)
            # 分项按记录精度显示，总值独立标注；两项和的舍入差不作数据补造。
            bw=sum(vals)/maximum*296;txt(c,62+bw+7,yy+16,104,f'{total:.2f} s',11.5,True,TEAL)
        if not pending:txt(c,62,422,406,'100k @64K：实测进行中（鲲鹏 ARM 节点）',12,color=SUB)
        if pending:
            txt(c,62,462,406,f"64K 100k：dump {pending['dump_seconds']:.1f} + fsync {pending['fsync_seconds']:.1f} s，文件 {pending['file_gib']:.2f} GiB；16K/40k 为整段。",10.5,color=SUB)
        else:
            txt(c,62,463,406,'分项：40k@64K 29.8 + 108.3 s；100k@16K 68.1 + 198.8 s。未拆分项以单色显示。',11,color=SUB)
        matrix=[['16k @16K','6.51','—','—'],['40k @16K','15.93','—','—'],
            ['100k @16K','40.02','38.90\n47.4 s','78.90\n1.97×'],
            ['40k @64K','21.20','20.73\n23.1 s','41.89\n1.98×']]
        if pending:
            ratio=pending['reload_peak_gib']/pending['steady_rss_gib']
            matrix.append(['100k @64K',f"{pending['steady_rss_gib']:.2f}",f"{pending['independent_rss_gib']:.2f}\n{pending['load_seconds']:.1f} s",f"{pending['reload_peak_gib']:.2f}\n{ratio:.2f}×"])
        else:matrix.append(['100k @64K','待实测','待实测','待实测'])
        txt(c,508,175,404,'内存 / GiB · 稳态与同进程双份峰值',14,True,BLUE)
        table(c,508,207,404,['规模预算','稳态 RSS','独立加载','双份峰值'],matrix,[114,90,99,101],39,11.5)
        c.box(508,445,404,53,SAND,None,4)
        txt(c,520,452,380,'WSL：20,032 条触及 8 GiB 守卫。大内存可装入稳态池，同步保存与双份重载峰值仍构成约束。',11,color=AMBER)
    elif k=='pg_checkpoint':
        panel(c,48,166,460,153,'单次检查点耗时 / 秒 · 16,000 条')
        bars(c,62,206,432,[('全池 pickle',10.87,'10.87 s',BLUE),('PG 状态快照',.0589,'0.0589 s',TEAL)],12,44)
        c.pill(353,174,137,'184.5×')
        panel(c,48,334,460,164,'检查点落盘增量 / MiB')
        bars(c,62,373,432,[('全池 pickle',6314.5,'6,314.5',BLUE),('PG 状态 + WAL',1.29,'1.29',TEAL)],6800,42)
        txt(c,62,465,424,'PG 仅计快照与 WAL 位置差；日常事务刷页另计。',11,color=SUB)
        c.pill(353,342,137,'4,895×')
        panel(c,528,166,384,188,'写入时机变化',GREEN)
        prose(c,542,206,356,['全池文件：检查点集中序列化并 fsync 整个池。',
            'PG：日常提交持续持久化每条轨迹，检查点只保存题目状态与成员引用。'],14,gap=15)
        panel(c,528,369,384,129,'驱动与服务端解耦 · 跨架构复现')
        txt(c,542,402,356,'WSL 24k：0.24 GiB  ·  ARM 40k：0.21 GiB',15,True,TEAL)
        txt(c,542,434,356,'ARM 40k PG 检查点 0.15 s（较全池 115.8 s 提速 783×）。',11.5,color=INK)
        txt(c,542,462,356,'服务端缓冲 / TOAST / OS 页缓存独立规划。',11,color=SUB)
    elif k=='read_breakdown':
        panel(c,48,166,490,332,'五种读取模式 / ms · 共同零基线')
        bars(c,62,205,462,[('PG 初始 · 193 SQL',3891.9,'3,891.9',RED),
            ('PG 连接复用 · 193 SQL',2201.6,'2,201.6',BLUE),
            ('PG 批量分页 · 6 SQL · 2.09×',1861.1,'1,861.1',TEAL),
            ('PG 固定首条 · 3 SQL · 仅 64 条',442.6,'442.6',TEAL),
            ('内存参考 · 256 条',25.4,'25.4',AMBER)],4200,48)
        txt(c,62,458,462,'批量 PG 为内存 73×；固定首条改变候选规则。',12,color=SUB)
        panel(c,558,166,354,137,'初始路径四段分解 / 秒')
        c.stacked_bar(572,205,326,18,[1.31,.38,.75,1.37],[BLUE,AMBER,RED,TEAL],3.81)
        prose(c,572,235,326,['建连 1.31（34%） / 元数据 0.38（10%）',
            '取行 0.75（20%） / 解码校验 1.37（36%）'],11.5,gap=5)
        panel(c,558,312,354,80,'候选选择的 R 倍读放大',GREEN)
        txt(c,572,344,320,'R=4：256 读入 → 64 复用；R=12 读 768 条。\n固定首条降至 0.44 s；批量路径仍受解码制约。',11.5)
        arm=MEASUREMENTS['arm_pg16']
        panel(c,558,402,354,96,'鲲鹏 ARM · 原生 PG 16.14（P1 实测）')
        if arm:
            txt(c,572,434,326,f"批量 {arm['batch_ms']:,.1f} ms（1.32×；解码 {arm['breakdown_seconds']['decode']:.2f} s 占 69.9%）",11,True,TEAL)
            vals=[arm['breakdown_seconds'][key] for key in ['connect','metadata','fetch','decode']]
            c.stacked_bar(572,456,326,10,vals,[BLUE,AMBER,RED,TEAL],3.82)
            txt(c,572,472,326,f"初始建连 {arm['baseline_connect_s']:.2f} s；R=12 批量 {arm['r12_batch_ms']/1000:.2f} s → 首条 {arm['r12_first_only_ms']/1000:.2f} s（12.9×）",10,color=SUB)
        else:txt(c,572,442,326,'实测进行中（鲲鹏 ARM 节点）',12,color=SUB)
    elif k=='deploy_restore_fix':
        panel(c,48,166,385,332,'受限内存 · TOAST 缓冲衰减')
        txt(c,62,204,357,'大字段表外存占总关系空间 97.8%',16,True,TEAL)
        bars(c,62,247,357,[('151 MiB · 读取 1.81 s',83.4,'83.4%',BLUE),
            ('738 MiB · 读取 2.04 s',28.2,'28.2%',AMBER),
            ('4.30 GiB · 读取 2.11 s（+16.7%）',27.2,'27.2%',RED)],100,51,82)
        txt(c,62,414,354,'ARM 40k（7.05 GiB / 99.0% TOAST）受限 128 MB 命中 26.9%，首条降未命中读块 74.6%；保留 OS 缓存，冷盘与并发另测。',11,color=SUB)
        panel(c,453,166,459,332,'恢复计划四方案 / 秒 · N=6,000')
        bars(c,467,205,431,[('原 SQL · Nested Loop / loops=6000',30.037925,'30.04 s',RED),
            ('CTE MATERIALIZED · 仍扫描 6000 次',7.16179,'7.16 s',AMBER),
            ('ANALYZE + 原 SQL · Hash Join / 含表锁',.3947,'0.39 s',BLUE),
            ('索引关联子查询 · pkey 倒序 Limit 1',.11746,'0.12 s',TEAL)],32,48)
        txt(c,467,402,431,'UPDATE 255.7×；Heap Fetches 73.04M → 6,000。关联索引免疫统计陈旧，免去 ANALYZE 表锁。',11.5,color=SUB)
        c.box(467,454,431,32,GREEN,None,4)
        txt(c,474,461,417,'WSL 24k 23.48→1.17 s（20.1×）；ARM 40k 2.14 s · 230 测全通',10.5,True,TEAL)
    elif k=='concurrency_exgrpo_summary':
        panel(c,48,166,395,332,'提交有效吞吐 / 组每秒')
        bars(c,62,213,367,[('1 生产线程',4.5,'4.50',BLUE),('4 生产线程',11.6,'11.60',TEAL)],13,61)
        c.pill(287,174,138,'2.58×')
        prose(c,62,355,360,['6 轮 / 864 次请求；每轮 128 唯一组成功。',
            '13 次重试幂等识别，3 次冲突按预期拒绝，修订号与回读一致。',
            '计时至组接收完毕，发布与回读另计。'],12,gap=13)
        table(c,463,166,449,['实测现象','存储设计含义与机制'],[
            ['100k@64K 保存 340.8 s\n同进程重载 104.3 GiB','全池 pickle 的 fsync 占 74–78%，\n同进程重载双份驻留，须分开规划'],
            ['PG 检查点 184.5×\n单步读取 1.86 s','PG 将全池写入转日常提交，每步读取与客户端解码（ARM 占 69.9%）成主预算'],
            ['每题读 R 条选 1 条\nR=4 读 256 复用 64','ExGRPO 候选规则产生 R 倍读放大，削减读取条数比纯 SQL 批优化更有效'],
            ['恢复 23.48→1.17 s\n4 线程并发 2.58×','主键倒序索引子查询免疫统计陈旧且免表锁；唯一键事务保障多生产者幂等']],
            [190,259],73,11.5)
    elif k=='lightning_arch_audit':
        for i,(a,b) in enumerate([('既有 Agent','保留控制循环与工具'),('代理 / 控制面','拦截请求、响应与奖励'),('训练适配','前缀可合则合轨，否则按调用拆分')]):
            xx=48+i*296;c.box(xx,166,272,65,PALE if i==1 else WHITE)
            txt(c,xx+12,175,248,a,15,True,TEAL);txt(c,xx+12,202,248,b,11.5)
            if i<2:c.line(xx+275,196,xx+291,196,BLUE,1.3,True)
        panel(c,48,246,422,252,'v0.3.0 · 3b5d7338 · LightningStore + Mongo')
        prose(c,62,282,382,[
            '7 集合混放队列与 Span；sqlite.py 为 72 B 占位，完整实现仅见未合并分支。',
            '全仓 projection= 为 0；find 前置 count_documents；add_span 8–9 命令 + 1 事务。',
            'extra_indexes 缺 partition_id 前缀；resources/workers 扁平配置建单字符键。',
            'atomic() 仅分派锁；10 s 轮询与惰性 Watchdog；Adapter 含 O(N²) 修复路径。'],11.5,gap=13)
        panel(c,490,246,422,252,'v1.0 · 2070bad5 · 18 行 Gateway 字典')
        prose(c,504,282,382,[
            '_rollouts / _events / _models / _terminal_order 四个无界结构，缺 TTL/LRU/WAL。',
            'VERL 消费后尽力 DELETE，漏清 _terminal_order 泄漏（rollouts.py:210–220）。',
            'record_event / 代理缺 attempt 隔离与终态拒绝（events.py:46–66）。',
            'model_request 全量留存请求响应，仅裁旧 routed_experts；drain 0.25 s 轮询。'],11.5,gap=13)
    elif k=='lightning_runtime_ledger':
        panel(c,48,166,425,332,'MongoLightningStore · 真实运行时')
        c.code_box(62,204,397,67,'resources.idx_u_p_d_a_t_e___t_i_m_e\nworkers.idx_s_t_a_t_u_s\n9 / 4 单字符键 → 内存 SORT 与全分区扫描',11.5)
        prose(c,62,285,397,[
            '50 轨 / 1,397 spans → 13,627 命令 + 1,556 事务；9.75 命令/span。add_span p95 41.4 ms。',
            'query_spans：p50 168.1 ms / p95 1,329.6 ms / max 2,856.6 ms；全文档读取。',
            '任务 0.51 s ACK → 10.01 s 返回，空等 9.50 s；静默 2.50 s 内 Watchdog 扫描 0 次。'],13,gap=15)
        panel(c,493,166,419,332,'多轮字段账本与轮数分桶')
        txt(c,507,201,391,'稠密：23.15 → 1.23 GB（18.8×）',12,True)
        c.stacked_bar(507,225,391,14,[66.2455592,31.0858092,2.1094351,.5591965],[BLUE,TEAL,AMBER,RED],100)
        txt(c,507,246,391,'IDs 66.2% / text 31.1% / meta 2.1% / log_probs 0.6%',10.5,color=SUB)
        txt(c,507,268,391,'MoE 路由：613.5 → 29.4 GB（20.8×）',12,True)
        c.stacked_bar(507,291,391,13,[96.36340146,3.63659854],[BLUE,AMBER],100)
        txt(c,507,311,391,'MoE+R3 占比：路由 96.4% / 其余 3.6%',10.5,color=SUB)
        # 五条紧凑零基线分桶条，数值及重复率置于条外。
        rows=[('1–10 轮',5.6,'5.6× / 82.3%',BLUE),('11–20 轮',9.8,'9.8× / 89.8%',BLUE),
              ('21–30 轮',14.3,'14.3× / 93.0%',TEAL),('31–50 轮',21,'21.0× / 95.2%',TEAL),
              ('51+ 轮',34.9,'34.9× / 97.1%',RED)]
        for i,(label,val,num,col) in enumerate(rows):
            yy=338+i*25;txt(c,507,yy,75,label,10.5)
            bw=158*val/36;c.box(586,yy+4,bw,9,col,None,0);c.line(586,yy+2,586,yy+15)
            txt(c,586+bw+6,yy,158,num,10.5,True,col)
        txt(c,507,468,391,'文本实测；张量估算 ceil(utf8/4)。MoE 示意：40 层 × top-8 × uint8。',10.5,color=SUB)
    elif k=='lightning_three_way_bench':
        panel(c,48,166,460,186,'顺序写入吞吐 / rollout/s · 越高越好')
        bars(c,62,202,432,[('原生 v0.3 Mongo',.94,'0.94',RED),
            ('强优化 Mongo · sync',10.66,'10.66',BLUE),
            ('前缀 Parquet+目录 · sync · 50.7×',47.69,'47.69',TEAL),
            ('前缀 Parquet+目录 · async · 3,731 轮/s',142.52,'142.52',TEAL)],150,36)
        panel(c,48,362,460,138,'读取并完整重建 p95 / ms · 越低越好')
        bars(c,62,395,432,[('原生 v0.3 Mongo',1955.4,'1,955.4',RED),
            ('强优化 Mongo · sync',1054.1,'1,054.1',BLUE),
            ('前缀 Parquet+目录 · sync · 较优化 53×',19.8,'19.8',TEAL)],2100,34)
        panel(c,528,166,384,172,'物理空间 / MB · 原始 567.1 MB')
        bars(c,542,203,356,[('原生 Mongo',438.6,'438.6',RED),('优化 Mongo',438.4,'438.4',BLUE),
            ('前缀 Parquet+目录 · 较原始 25.4×',22.35,'22.35',TEAL)],470,36,82)
        txt(c,542,314,356,'Parquet 9.24 + SQLite 13.11；较 Mongo 19.6×。',10.5,color=SUB)
        txt(c,528,348,384,'SIGKILL · 15 条 ACK 后强杀（写入进程）',13,True,BLUE)
        table(c,528,374,384,['方案','ACK 恢复','污染 / 孤儿'],[
            ['v1.0 内存','0 / 15','非持久'],['优化 Mongo','15 / 15','1 条部分写入'],
            ['前缀 + 目录','15 / 15','0 污染；回收 1/1']], [110,88,186],25,10.5)
        txt(c,528,483,384,'内存参照：写 8.75/s；读 p95 0.10 ms；RSS +6.71 MiB/条。',10,color=SUB)
    elif k=='unified_architecture':
        table(c,48,166,864,['系统','当前职责与管理对象','跨运行复用缺口'],[
            ['ExGRPO','按题成功经验池与混合组更新','全池文件或单库大字段，缺前缀去重'],
            ['Agent Lightning','代理既有 Agent 接入在线训练','v0.3 Mongo 放大；v1.0 易失内存'],
            ['TransferQueue','按字段就绪流转运行内热张量','热缓冲缺长期归档与重评分索引']],
            [175,328,361],38,12)
        txt(c,48,326,864,'统一契约  ·  先写对象并 fsync → 再发布目录事务 → 消费位点与模型检查点联合恢复',14,True,TEAL)
        for i,(a,b) in enumerate([
            ('01 元数据与载荷分离','控制面关系表 / 目录保留轻量索引与过滤字段。大文本和张量外置列存对象，投影按需读取。'),
            ('02 不可变前缀与版本绑定','按内容哈希共享多轮前缀，消除约 20× 写放大。log_probs 绑定策略，奖励按评分器追加。'),
            ('03 原子发布与联合恢复','对象先落盘再提交目录，强杀零污染。消费位点与模型检查点联合持久化，验证多机训练与重评分。')]):
            xx=48+i*296;panel(c,xx,367,272,131,a,GREEN if i==1 else WHITE)
            txt(c,xx+14,408,244,b,12)
    elif k=='end':
        c.box(48,200,6,156,TEAL,None,0)
        txt(c,82,206,820,'长轨迹后训练存储须同时解耦全池刷盘停顿、R 倍读放大与多轮前缀写放大。',22,True)
        for yy,a,b in [(310,'340.8 s / 184.5×','ExGRPO 100k@64K 全池 fsync 保存 / PG 检查点提速'),
                       (372,'20.1× / 230 项','主键索引子查询解统计陈旧恢复提速 / 回归测试全通过'),
                       (434,'50.7× / 25.4× / 0','SWE-smith 前缀分块+目录写提速 / 空间缩减 / 强杀污染')]:
            txt(c,82,yy,336,a,24,True,TEAL);txt(c,430,yy+6,480,b,14.5,color=SUB)
    else:raise ValueError(k)


def main():
    CHECKS.clear()
    for d in ['source','figures','previews','evidence']:(ROOT/d).mkdir(exist_ok=True)
    prs=Presentation();prs.slide_width=Pt(W);prs.slide_height=Pt(H)
    metrics=[]
    for i,s in enumerate(SLIDES,1):
        c=Canvas(prs,i,s);render(c,s);metrics.append(c.finish())
    # 只清理严格匹配的过期逐页 SVG，保留其他素材。
    for p in (ROOT/'figures').glob('slide-*.svg'):
        m=re.fullmatch(r'slide-(\d+)\.svg',p.name)
        if m and int(m.group(1))>len(SLIDES):p.unlink()
    prs.core_properties.title='Agent Trace 后训练：轨迹复用与数据管理'
    prs.core_properties.subject='ExGRPO 存储实验与 Agent Lightning 源码及存储实测'
    prs.core_properties.author='Agent Trace';prs.save(ROOT/(NAME+'.pptx'))
    (ROOT/'source/layout-metrics.json').write_text(json.dumps(dict(slides=metrics,checks=CHECKS),ensure_ascii=False,indent=2))
    (ROOT/'source/deck.json').write_text(json.dumps(SLIDES,ensure_ascii=False,indent=2))
    script=['# 逐页讲稿\n','适用受众：CS/DB 背景。18 分钟主线与 15 分钟精简路线；编排时长待排练。逐页口播已写入 PPTX 备注。\n',
        '## 核心结论二级速览\n\n| 研究对象与场景 | 核心二级结论（含触发机制） | 实测依据与边界 |\n|---|---|---|\n'
        '| ExGRPO 全内存经验池（SWE-smith 长编码 16K/64K，池规模至 100k 条） | 即使大内存主机可装入稳态经验池，全池 pickle 同步 fsync 刷盘停顿（占保存耗时 74%–78%）与同进程重载双份对象驻留峰值（约 1.98×）仍构成独立约束，须与稳态容量分别规划。 | 鲲鹏 ARM 100k@16K 稳态 40.02 GiB、保存 266.9 s、双份峰值 78.9 GiB；100k@64K 稳态 52.58 GiB、保存 340.8 s（fsync 264.9 s）、双份峰值 104.3 GiB；WSL 于 20,032 条触及 8 GiB 守卫。 |\n'
        '| ExGRPO 外置 PostgreSQL 后端（WSL PG 17.6 与 ARM 原生 PG 16.14，B=128、ρ=0.50、R=4/12） | PG 日常事务持续提交消除检查点停顿并将驱动内存压低至 0.21–0.24 GiB，同时将开销转移为每步读取与客户端解码；ExGRPO 每题读 R 条再评熵选 1 条，削减 R 倍读放大比纯连接/批优化更具决定性。 | WSL 16k 检查点提速 184.5×（10.87→0.0589 s）；ARM 40k 检查点 147.8 ms（783×）。WSL 批量读 1.86 s（内存 73×）；ARM 单核解码 2.03 s 占批量 2.90 s 的 69.9%，R=12 首条由 9.03 s 降至 0.70 s（12.9×）。 |\n'
        '| PG 受限内存、慢恢复修复与并发写入（shared_buffers=128 MB、restore_run 与 4 生产线程） | 长轨迹外存 TOAST 占总表空间 97.8%–99.0%，受限内存下批量命中率跌至约 27%；旧 restore_run 因统计陈旧误选 Nested Loop 扫描 6,000 次，改用主键倒序 Limit 1 关联子查询免疫统计陈旧且免表锁；唯一键事务保障并发幂等。 | 双架构 TOAST 命中率 27.2% / 26.9%，1ofR 均降未命中读块约 74.5%。回滚 UPDATE 30.04→0.12 s（255.7×，Heap Fetches 73.04M→6,000）；端到端恢复 WSL 24k 1.17 s（20.1×）、ARM 40k 2.14 s，230 测全通；4 线程并发 2.58×。 |\n'
        '| Agent Lightning 两代剖析与三方案对照（v0.3.0 Mongo、v1.0 内存字典与 3,013 条 SWE-smith 轨迹） | 两代实现均存在持久化盲区（v0.3 单字符无效索引、9.75 命令/span、10 s 轮询空等；v1.0 退回无界内存字典且 DELETE 泄漏）；多轮重传历史致 95.21% 前缀重复（20.87× 写放大），轻目录+不可变前缀 Parquet+先写后发全面胜出。 | 3,013 条文本 7.67 GB→367.4 MB（51+ 轮 34.88×）。100 条同口径对照（100% 无损重建）：前缀方案同步写入 47.69 rollout/s（原生 Mongo 50.7×），读重建 p95 19.8 ms（53×），空间 22.35 MB（原始 25.4×）；SIGKILL 15/15 恢复、0 污染、回收 1/1 孤儿。 |\n']
    mapping=['# 来源与逐页证据\n','固定论文、源码与落盘实验记录。\n','## 页面映射\n','| 页 | 标题 | 来源 |\n|---|---|---|']
    for i,s in enumerate(SLIDES,1):
        script.append(f"\n## {i:02d} {s['title']}\n\n{s['notes']}\n\n来源："+'；'.join(f"[{SOURCES[k]['title']}]({SOURCES[k]['url']})" for k in s['sources'])+'\n')
        mapping.append(f"| {i:02d} | {s['title']} | "+'、'.join(s['sources'])+' |')
    mapping.append('\n## 来源清单\n')
    for k,v in SOURCES.items():mapping.append(f"\n### {k} · {v['title']}\n\n[{v['title']}]({v['url']})\n\n{v['detail']}\n")
    supplement=(ROOT/'source/notes_supplement.md').read_text()
    # 与只读验证器保持逐字兼容；附录证据沿用 evidence 路径，新增 JSON 由 SOURCES 定位。
    script.append('\n---\n\n'+supplement.replace('# 备问与参数','# 补充与备问',1).replace('](../evidence/','](evidence/'))
    (ROOT/'逐页讲稿.md').write_text('\n'.join(script));(ROOT/'来源与证据.md').write_text('\n'.join(mapping))
    segments=[(1,2,'研究背景与汇报范围',60),(3,7,'RL 流程、GRPO、ExGRPO 原理与规模对照',230),
        (8,8,'真实多轮轨迹字段与前缀写放大实例',55),(9,11,'长轨迹负载、ARM 规模与 PG 检查点',150),
        (12,14,'PG 读取、受限内存、恢复修复与并发',160),(15,17,'Lightning 源码、Mongo 实证与三方案对照',175),
        (18,19,'统一数据架构、系统分工与收尾',70)]
    planned=sum(s['seconds'] for s in SLIDES)
    totals=[]
    for first,last,label,short in segments:
        full=sum(s['seconds'] for s in SLIDES[first-1:last]);totals.append(dict(first=first,last=last,seconds=full,short_seconds=short))
    # 彻底清理旧版讲述路线文件，避免残留在工作区或交付包中。
    old_route=ROOT/'讲述路线.md'
    if old_route.exists():old_route.unlink()
    timing=dict(planned_seconds=planned,short_seconds=sum(x['short_seconds'] for x in totals),segments=totals,
        note_characters=sum(len(s['notes']) for s in SLIDES),pages=len(SLIDES),scope='编排预算，待主讲人排练')
    (ROOT/'source/timing.json').write_text(json.dumps(timing,ensure_ascii=False,indent=2))
    print(json.dumps(dict(output=str(ROOT/(NAME+'.pptx')),pages=len(SLIDES),layout_warnings=CHECKS,timing=timing),ensure_ascii=False))


if __name__=='__main__':main()
