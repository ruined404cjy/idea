"""从页面内容构建原生可编辑PPTX、SVG与逐页讲稿，并检查文本布局。"""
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
from deck_data import SLIDES,SOURCES

ROOT=Path(__file__).resolve().parents[1]
NAME='Agent-Trace-轨迹复用与数据管理-20261128'
W,H=960,540
BG,WHITE,INK,SUB='F5F7F8','FFFFFF','263747','596B79'
BLUE,TEAL,AMBER,RED='55768A','65877B','A1835D','A36E68'
PALE,GREEN,SAND,BORDER='E7EEF2','EAF0EC','F2EEE7','D6DEE3'
FONT='Microsoft YaHei'
FP=Path(os.environ.get('SLIDES_LO_FONT_DIR', str(Path.home()/'.local/share/fonts')))
FONTS={}
CHECKS=[]

def font(size,bold=False):
    """获取四倍测量字号的中文字体。"""
    key=(size,bold)
    if key not in FONTS:FONTS[key]=ImageFont.truetype(str(FP/('msyhbd.ttc' if bold else 'msyh.ttc')),round(size*4))
    return FONTS[key]

def wrap(text,width,size,bold=False):
    """按实测字宽换行，尽量保持英文词及数字完整。"""
    f=font(size,bold);out=[]
    for para in text.split('\n'):
        line=''
        for token in re.findall(r'[A-Za-z0-9_.,%/+−–×=]+|.',para):
            if line and f.getlength(line+token)/4>width/1.025:
                out.append(line.rstrip());line=token.lstrip()
            else:line+=token
        out.append(line.rstrip())
    return out

def rgb(c):return RGBColor.from_string(c)

class Canvas:
    """同时记录PowerPoint形状和等价SVG，以便编辑、预览与复用素材。"""
    def __init__(self,prs,n,spec):
        self.slide=prs.slides.add_slide(prs.slide_layouts[6]);self.n=n;self.spec=spec;self.elements=[]
        self.slide.background.fill.solid();self.slide.background.fill.fore_color.rgb=rgb(BG)
        self.svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540"><rect width="960" height="540" fill="#{BG}"/>']
    def box(self,x,y,w,h,fill=WHITE,stroke=BORDER,rounding=8):
        shape=self.slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounding else MSO_SHAPE.RECTANGLE,Pt(x),Pt(y),Pt(w),Pt(h))
        if rounding:shape.adjustments[0]=min(.5,rounding/min(w,h))
        shape.fill.solid();shape.fill.fore_color.rgb=rgb(fill)
        if stroke:shape.line.color.rgb=rgb(stroke);shape.line.width=Pt(.7)
        else:shape.line.fill.background()
        shape._element.spPr.append(OxmlElement('a:effectLst'))
        self.svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rounding}" fill="#{fill}" stroke="#{stroke or fill}" stroke-width=".7"/>')
        return shape
    def text(self,x,y,w,h,t,size=19,bold=False,ink=INK):
        lines=wrap(t,w,size,bold);expected=len(lines)*size*1.22
        if expected>h+2:CHECKS.append({'slide':self.n,'text':t,'expected_height':round(expected,2),'box_height':h})
        if min(x,y)<0 or x+w>W+.1 or y+h>H+.1:CHECKS.append({'slide':self.n,'text':t,'bounds':[x,y,w,h]})
        tb=self.slide.shapes.add_textbox(Pt(x),Pt(y),Pt(w),Pt(h));tf=tb.text_frame
        tf.clear();tf.word_wrap=False;tf.auto_size=MSO_AUTO_SIZE.NONE
        tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
        for i,line in enumerate(lines):
            p=tf.paragraphs[0] if i==0 else tf.add_paragraph();p.space_before=p.space_after=Pt(0);p.line_spacing=1.14
            run=p.add_run();run.text=line;run.font.name=FONT;run.font.size=Pt(size);run.font.bold=bold;run.font.color.rgb=rgb(ink)
            for tag in ['a:ea','a:cs']:
                el=OxmlElement(tag);el.set('typeface',FONT);run._r.get_or_add_rPr().append(el)
            self.svg.append(f'<text x="{x}" y="{y+size*.98+i*size*1.14}" font-family="Microsoft YaHei" font-size="{size}" font-weight="{700 if bold else 400}" fill="#{ink}">{html.escape(line)}</text>')
        self.elements.append({'kind':'text','x':x,'y':y,'w':w,'h':h,'text':t,'size':size,'lines':lines})
    def line(self,x1,y1,x2,y2,ink=BORDER,width=1.2,arrow=False):
        sh=self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Pt(x1),Pt(y1),Pt(x2),Pt(y2));sh.line.color.rgb=rgb(ink);sh.line.width=Pt(width)
        if arrow:
            el=OxmlElement('a:tailEnd');el.set('type','triangle');el.set('w','sm');el.set('len','sm');sh._element.spPr.find('{http://schemas.openxmlformats.org/drawingml/2006/main}ln').append(el)
        self.svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#{ink}" stroke-width="{width}"/>')
        if arrow:
            a=math.atan2(y2-y1,x2-x1);points=[(x2,y2),(x2-7*math.cos(a-.4),y2-7*math.sin(a-.4)),(x2-7*math.cos(a+.4),y2-7*math.sin(a+.4))]
            self.svg.append('<polygon points="'+' '.join(f'{x},{y}' for x,y in points)+f'" fill="#{ink}"/>')
    def header(self):
        s=self.spec
        self.text(48,26,864,21,s['section']+'  |  '+s['topic'],11,True,BLUE)
        self.text(48,64,864,45,s['title'],28,True)
        if s['subtitle']:self.text(48,116,864,48,s['subtitle'],15,ink=SUB)
        self.line(48,505,912,505,BORDER,2.5)
        self.text(846,514,66,16,f'{self.n:02d} / {len(SLIDES):02d}',9,ink=SUB)
    def card(self,x,y,w,h,title,body,fill=WHITE,accent=BLUE):
        self.box(x,y,w,h,fill);self.text(x+18,y+16,w-36,55,title,21,True,accent)
        self.text(x+18,y+80,w-36,h-90,body,18,ink=INK)
    def note(self,t,y=464):self.text(48,y,864,34,t,12,ink=SUB)
    def finish(self):
        s=self.spec;refs='\n'.join(f"[{k}] {SOURCES[k]['title']}\n{SOURCES[k]['url']}\n{SOURCES[k]['detail']}" for k in s['sources'])
        self.slide.notes_slide.notes_text_frame.text=s['notes']+'\n\n来源\n'+refs
        self.svg.append('</svg>');(ROOT/'figures'/f'slide-{self.n:02d}.svg').write_text('\n'.join(self.svg))
        return {'page':self.n,'title':s['title'],'elements':self.elements}

def bar(c,x,y,w,value,maxval,label,number,color=BLUE,labelw=150):
    """绘制零基线横条，数值标签置于条形之外。"""
    c.text(x,y-1,labelw-12,32,label,17,True)
    bw=(w-labelw-96)*value/maxval
    c.box(x+labelw,y,max(.1,bw),27,color,None,0)
    c.text(x+labelw+bw+9,y-1,105,33,number,18,True,color)

def table(c,x,y,width,columns,rows,widths=None,rowh=62,size=17):
    """使用原生文本与矩形绘制紧凑的可编辑表格。"""
    widths=widths or [width/len(columns)]*len(columns)
    pos=[x]
    for ww in widths:pos.append(pos[-1]+ww)
    c.box(x,y,width,37,PALE,None,0)
    for j,t in enumerate(columns):c.text(pos[j]+10,y+8,widths[j]-20,27,t,14,True,BLUE)
    for i,row in enumerate(rows):
        yy=y+37+i*rowh;c.box(x,yy,width,rowh,WHITE if i%2==0 else BG,None,0)
        for j,t in enumerate(row):c.text(pos[j]+10,yy+8,widths[j]-20,rowh-14,str(t),size,bold=j==0)
        c.line(x,yy+rowh,x+width,yy+rowh)

def render(c,s):
    """依据页面类型绘制图文；所有数值图使用原生可编辑形状。"""
    k=s['kind']
    if k in ('cover','end'):
        c.text(56,45,840,28,'AGENT TRACE  /  后训练数据管理',13,True,BLUE)
        c.box(56,136,7,190,TEAL,None,0)
        c.text(87,146,790,110,s['title'],40,True)
        c.text(89,270,765,100,s['subtitle'],23,ink=SUB)
        if k=='cover':
            for i,(n,t) in enumerate([('01','轨迹复用'),('02','存储实验'),('03','执行接口与后续验证')]):
                x=88+i*275;c.text(x,400,240,25,n,13,True,TEAL);c.text(x,431,260,35,t,22,True)
            c.text(88,497,780,20,'组内技术汇报  ·  2026 年 11 月 28 日',12,ink=SUB)
        return
    c.header()
    if k=='flow':
        for i,(a,b) in enumerate(s['nodes']):
            x=48+i*298;c.card(x,191,268,208,a,b,[WHITE,PALE,GREEN][i]);
            if i<2:c.line(x+272,292,x+291,292,BLUE,1.6,True)
        c.text(48,432,864,45,s['band'],18,True,TEAL)
    elif k=='grpo':
        c.text(48,177,864,36,'同一题 → 生成 8 条候选 → 评分 → 组内比较 → 更新策略',21,True,BLUE)
        for r,(label,vals,desc) in enumerate([('有对有错',[1,0,0,1,0,0,0,0],'相对优势有正有负'),('全部错误',[0]*8,'奖励相同，相对优势为 0')]):
            yy=247+r*108;c.text(48,yy+12,125,35,label,20,True)
            for j,v in enumerate(vals):
                x=187+j*52;c.box(x,yy,42,48,GREEN if v else SAND,None,6);c.text(x+14,yy+9,28,32,str(v),22,True,TEAL if v else AMBER)
            c.text(635,yy+9,277,60,desc,20,True,TEAL if r==0 else AMBER)
        c.note('二元奖励示例：正确为 1，错误为 0。全对组的相对奖励优势也为 0。')
    elif k=='mix':
        c.card(48,180,246,130,'64 道普通题','每题 8 条新候选',WHITE)
        c.card(48,330,246,130,'64 道经验题','每题 7 新 + 1 旧',GREEN,TEAL)
        c.box(340,180,310,280,WHITE);c.text(360,198,268,35,'旧轨迹的选择',23,True,TEAL)
        for j,t in enumerate(['读取该题全部 R 条成功轨迹','当前策略评估候选','选 1 条低熵旧轨迹']):
            c.text(362,254+j*62,270,50,t,19)
            if j<2:c.line(489,299+j*62,489,310+j*62,TEAL,1.4,True)
        c.line(294,395,335,395,TEAL,1.5,True)
        c.card(694,180,218,280,'整组更新','重评分与相对优势\n\n逐 token 概率校正\n\n共 1,024 个候选位置',PALE)
        c.line(654,310,688,310,BLUE,1.5,True)
        c.line(294,224,322,224,BLUE,1.2)
        c.line(322,224,322,168,BLUE,1.2)
        c.line(322,168,677,168,BLUE,1.2)
        c.line(677,168,677,224,BLUE,1.2)
        c.line(677,224,688,224,BLUE,1.2,True)
        c.note('历史占位 64 / 1,024 = 6.25%；旧轨迹仍需前向与评分。')
    elif k=='lifecycle':
        c.box(48,177,527,250,WHITE);c.text(68,195,480,35,'CPU 经验池',23,True,TEAL)
        table(c,68,247,487,['索引与状态','轨迹字段'],[['题目、难度桶','成功文本 text'],['活跃 / 退出','逐 token 旧对数概率']],[205,282],56,17)
        c.card(620,177,292,250,'GPU 当前训练批','模型权重与激活\n\n候选评分、概率计算\n参数更新',PALE)
        c.line(579,302,614,302,BLUE,1.6,True)
        c.text(48,446,864,40,'部分成功 → 去重入池       全对 → 退出并清理       全错 → 无成功轨迹入池',16,True,TEAL)
    elif k=='paper':
        c.text(48,180,390,35,'六项数学基准均值',22,True)
        bar(c,48,246,408,45.3,60,'On-Policy','45.3',BLUE,130)
        bar(c,48,309,408,48.3,60,'ExGRPO','48.3',TEAL,130)
        c.text(506,180,406,35,'平均训练步耗时 / 秒',22,True)
        bar(c,506,246,406,155.38,230,'On-Policy','155.38',BLUE,130)
        bar(c,506,309,406,184.92,230,'ExGRPO','184.92',TEAL,130)
        c.box(48,389,864,63,GREEN,None,5);c.text(68,408,824,35,'作者 8 GPU 配置：202,011 条经验，约 1.77 GB；平均单步开销 +19%。',19,True,TEAL)
        c.note('作者论文结果；成绩取 Table 1，时间与内存取 v2 附录 E.5。总训练成本另需匹配训练步数。')
    elif k=='experiment':
        table(c,48,180,864,['后端','保存方式','比较用途'],[
          ['全池 pickle','Python 内存 + 整池文件','容量、保存与恢复对照'],['memory','相同字段与读取接口','读取性能基线'],['PostgreSQL','事务持续写入 + 状态检查点','外部存储与共享提交']],[186,337,341],66,18)
        c.box(48,426,864,55,SAND,None,4);c.text(66,439,828,36,'512条真实文本循环扩展，数组按固定规则合成；测量数据存储。',18,True,AMBER)
    elif k=='matrix':
        table(c,48,180,864,['基础对照','改变的条件','观察的影响'],[
          ['E1 · 负载','短数学 / 长编码文本','单条体积与缓存表现'],['E2 · 池容量','活跃题数 N_active\n客户端缓存固定64 MiB','总容量与驱动内存'],['E3 · 单步读取','批题数B、经验题比例ρ\n每题历史数R、缓存容量C','候选读取量与延迟'],['E4 · 持久化与并发','恢复方式、生产线程数P','保存停顿、恢复与提交']],[185,330,349],60,18)
        c.note('补充对照：P1 连接与查询优化；P2 更大经验池；P3 受限内存；P4 张量预算。')
    elif k=='sizes':
        c.text(48,178,410,32,'单条核心数据 / KiB',22,True)
        for y,v,l,n,col in [(244,16,'短数学','16',BLUE),(306,294,'长轨迹 16K','约 294',TEAL),(368,434,'长轨迹 64K','约 434',TEAL)]:bar(c,48,y,440,v,500,l,n,col,157)
        c.box(535,178,377,263,WHITE);c.text(555,198,338,32,'两个需要分别规划的规模',20,True,BLUE)
        c.text(555,258,337,72,'经验池核心数据\n≈ N活跃 × R × 单条大小',20,True)
        c.text(555,353,337,72,'每个采集批候选核心数据\n≈ B × ρ × R × 单条大小',20,True)
        c.note('核心数据：文本、token ID、旧 log_probs。16K / 64K 为合成张量预算，保留完整真实文本。')
    elif k=='arm':
        table(c,48,188,864,['轨迹数','稳态进程内存','同步保存耗时','核心原始数据'],[
            ['16,000','6.51 GiB','40.48 秒','4.48 GiB'],['40,000','15.93 GiB','115.80 秒','11.19 GiB']],[181,233,236,214],83,22)
        c.box(48,415,864,64,GREEN,None,5);c.text(69,432,822,40,'四万条占15.93 GiB，同步保存约两分钟（115.80秒）。',20,True,TEAL)
    elif k=='checkpoint':
        c.text(48,178,402,35,'检查点保存耗时 / 秒',22,True)
        bar(c,48,250,470,10.87,12,'全池 pickle','10.87',BLUE,155)
        bar(c,48,320,470,.0589,12,'PG 状态快照','0.0589',TEAL,155)
        c.card(568,180,344,242,'写入时机改变','全池文件：检查点集中写入\n\nPG：日常提交持续写入\n检查点保存状态与引用',GREEN,TEAL)
        c.text(48,433,864,41,'24,000 条规模：PG 驱动内存约 0.24 GiB；服务端与操作系统缓存另计。',18,True,BLUE)

    elif k=='read':
        for yy,v,l,n,col in [(190,3891.9,'PG 初始路径','3,891.9',BLUE),(255,2201.6,'连接复用','2,201.6',BLUE),(320,1861.1,'批量查询与分页','1,861.1',TEAL),(385,25.4,'内存参考','25.4',AMBER)]:bar(c,48,yy,710,v,4500,l,n,col,197)
        c.text(785,195,127,92,'中位读取\n毫秒',18,True,SUB)
        c.text(785,312,127,103,'SQL 次数\n193 → 6',21,True,TEAL)
        c.note('相同批配置下的读取时间；批量PG仍为内存约73倍。计时到客户端解码与校验结束。')
    elif k=='selection':
        c.card(48,185,253,220,'读取全部 R 条','64 经验题 × 4 条\n\n读取 256 条历史候选',WHITE)
        c.card(349,185,243,220,'当前策略选择','评估各候选\n\n每题选 1 条历史成功轨迹',PALE)
        c.card(640,185,272,220,'最终复用 64 条','256 条读入 → 64 条使用\n\n历史数越多，读取越大',GREEN,TEAL)
        c.line(306,286,343,286,BLUE,1.5,True);c.line(597,286,634,286,BLUE,1.5,True)
        c.text(48,431,864,55,'批量读取全部候选：1.86秒；固定首条：0.44秒（R=4，选择规则改变）。',19,True,AMBER)
    elif k=='deploy':
        c.card(48,180,414,274,'服务端内存受限','容器始终限512 MiB\n数据151 MiB → 4.30 GiB\n读取中位数1.81 → 2.11秒\nTOAST命中83.4% → 27.2%',PALE)
        c.card(498,180,414,274,'运行状态恢复','24,000 条恢复：22.74 秒\n\n独立诊断：重复聚合6,000次\nUPDATE耗时28.95秒',GREEN,TEAL)
        c.note('左：保留OS缓存、本机NVMe串行读。右：独立回滚诊断，统计信息与物化方案待验证。')
    elif k=='concurrency':
        c.text(48,185,510,35,'提交阶段有效组 / 秒',23,True)
        bar(c,48,267,565,4.5,14,'1 个生产线程','4.50',BLUE,165)
        bar(c,48,352,565,11.6,14,'4 个生产线程','11.60',TEAL,165)
        c.box(659,183,253,248,GREEN);c.text(681,207,211,51,'2.58×',36,True,TEAL)
        c.text(681,275,211,145,'每轮128组成功\n13次重试获识别\n3次冲突按预期拒绝',18)
        c.note('计时至全部组接收完毕；训练步发布及回读另计。每档432次，两档共864次请求。')
    elif k=='findings':
        table(c,48,183,864,['观察','设计含义'],[
            ['长轨迹 + 累积经验','同时测量容量与保存停顿'],['持续持久化 + 按需读取','分开规划驱动内存、服务端和每步访问'],['先读 R 条、再选 1 条','消费规则决定数据访问成本'],['共享写入 + 运行恢复','明确提交、重试和继续消费的条件']],[300,564],64,20)
    elif k=='lightning':
        c.card(48,196,261,236,'既有 Agent','应用控制循环\n工具与执行环境\n\n模型请求与奖励',WHITE)
        c.card(349,196,262,236,'代理与执行协调','OpenAI 兼容接口\n记录请求、响应和奖励\n\n控制 rollout 生命周期',PALE)
        c.card(651,196,261,236,'训练适配与优化','一次模型调用形成训练单元\n满足前缀条件后合并轨迹\n\n训练器更新模型',GREEN,TEAL)
        c.line(313,307,343,307,BLUE,1.5,True);c.line(615,307,645,307,BLUE,1.5,True)
        c.note('示意数据流；环境、启动配置、奖励上报仍需集成。不同版本的状态后端分别讨论。')
    elif k=='versions':
        table(c,48,181,864,['维度','v0.3.0','v1.0 系列'],[
          ['核心组织','LightningStore + Adapter','Gateway + Controller + Trainer'],['运行数据','Rollout → Attempt → Span','Rollout → Event → 训练批'],['所查状态后端','内存 / MongoDB','进程内字典'],['主要职责','多范式数据与资源协调','沿用Agent执行框架\n开展在线强化学习']],[160,352,352],60,18)
        c.note('v0.3可持久化运行记录；v1.0网关以进程内状态协调当前运行。')
    elif k=='contract':
        table(c,48,182,864,['需要保留的内容','复用时的作用'],[
          ['任务/调用/执行尝试标识','关联任务、调用、工具结果与环境'],['token、掩码、编码版本','保持推理与训练的序列对齐'],['旧 log_probs、策略与采样版本','用采样策略概率校正旧样本权重'],['奖励、评分器与数据集快照','追加重评分，重建具体训练输入']],[395,469],60,19)
        c.note('共享不可变输入块；概率绑定策略，奖励绑定评分器。')
    elif k=='systems':
        table(c,48,184,864,['系统','主要管理对象','对应消费'],[
          ['ExGRPO','按题组织的成功经验','经验选择与混合组更新'],['Agent Lightning','执行状态、模型交互与奖励','既有 Agent 接入训练'],['TransferQueue','训练中样本字段与大张量','训练进程按字段就绪情况读取']],[195,340,329],76,19)
        c.text(48,464,864,29,'进一步验证：一次运行结束后，轨迹如何供其他训练、重评分和分析任务继续使用。',16,True,TEAL)
    elif k=='proposal':
        c.box(48,180,864,57,PALE,None,5);c.text(69,194,822,35,'在线执行与训练接口    →    明确写入确认与交付条件',22,True,BLUE)
        for i,(a,b) in enumerate([('按需读取','元数据与大字段分开\n先筛选，再读取所需内容'),('内容与版本','共享不可变输入块\n概率绑定策略\n奖励绑定评分器'),('快照与恢复','固定样本及转换规则\n对齐消费位置与检查点')]):
            c.card(48+i*296,269,272,188,a,b,WHITE,TEAL)

    elif k=='validation':
        c.text(48,180,864,35,'① 真实访问记录     →     ② 对齐比较条件     →     ③ 验证消费与故障恢复',20,True,BLUE)
        table(c,48,235,425,['三种对照方案'],[
          ['合理索引与投影的 MongoDB'],['对象存储上的Parquet文件＋元数据目录'],['待验证的按需读取与共享原型']],[425],60,17)
        c.box(495,235,417,217,GREEN)
        c.text(515,250,377,32,'共同指标：每种方案均测全部项目',18,True,TEAL)
        c.text(515,301,377,139,'样本重建、字段与版本完整性\nP95 / P99、传输与解码开销\n训练等待\n崩溃后丢失与重复',18)
        c.note('统一持久化确认条件与资源预算；按结果判断新增机制的价值。')
    else:raise ValueError(k)


def main():
    """生成演示文件、讲稿、来源表与布局诊断。"""
    for d in ['source','figures','previews','evidence']:(ROOT/d).mkdir(exist_ok=True)
    prs=Presentation();prs.slide_width=Pt(W);prs.slide_height=Pt(H)
    # 关闭主题的默认形状阴影，保留原生可编辑对象。
    metrics=[]
    for i,s in enumerate(SLIDES,1):
        c=Canvas(prs,i,s);render(c,s);metrics.append(c.finish())
    prs.core_properties.title='Agent Trace 后训练：轨迹复用与数据管理'
    prs.core_properties.subject='ExGRPO 存储实验与 Agent Lightning 调研'
    prs.core_properties.author='Agent Trace'
    prs.save(ROOT/(NAME+'.pptx'))
    (ROOT/'source'/'layout-metrics.json').write_text(json.dumps({'slides':metrics,'checks':CHECKS},ensure_ascii=False,indent=2))
    (ROOT/'source'/'deck.json').write_text(json.dumps(SLIDES,ensure_ascii=False,indent=2))
    script=['# 逐页讲稿\n','适用受众：CS/DB背景。主讲15–20分钟；补充参数和备问附于本文末尾，不计入主讲。逐页完整句讲稿已写入PPTX备注。\n',
      '## 开场前速览\n\n- ExGRPO论文：7B参数模型六项数学评测均值提高3.0个百分点，平均训练步耗时约+19%。\n- 本组PostgreSQL（PG）实验：长轨迹增加容量与访问量；PG降低驱动内存和检查点停顿，并增加持续读取成本。\n- 后续重点：记录SQL或编程轨迹被训练或重评分再次读取的过程，在同一负载下比较三种保存方案。\n']
    mapping=['# 来源与逐页证据\n','本页记录技术来源。技术来源与发布范围见 evidence/source-conversations.md。\n','## 页面映射\n','| 页 | 标题 | 来源 |\n|---|---|---|']
    for i,s in enumerate(SLIDES,1):
        script.append(f"\n## {i:02d} {s['title']}\n\n{s['notes']}\n\n来源："+'；'.join(f"[{SOURCES[k]['title']}]({SOURCES[k]['url']})" for k in s['sources'])+'\n')
        mapping.append(f"| {i:02d} | {s['title']} | "+'、'.join(s['sources'])+' |')
    mapping.append('\n## 来源清单\n')
    for k,v in SOURCES.items():mapping.append(f"\n### {k} · {v['title']}\n\n[{v['title']}]({v['url']})\n\n{v['detail']}\n")
    supplement=(ROOT/'source/notes_supplement.md').read_text()
    script.append('\n---\n\n'+supplement.replace('# 备问与参数', '# 补充与备问', 1).replace('](../evidence/', '](evidence/'))
    (ROOT/'逐页讲稿.md').write_text('\n'.join(script));(ROOT/'来源与证据.md').write_text('\n'.join(mapping))
    segments=[(1,2,'目标与消费场景',40),(3,6,'GRPO、ExGRPO、经验字段与论文测量',225),
              (7,9,'构造、变量与字节口径',115),(10,13,'容量、保存与读取',155),
              (14,16,'部署、恢复与并发',100),(17,20,'Lightning接口、版本与数据要求',170),
              (21,23,'后续验证',95)]
    route=['# 讲述路线\n','23页；15–20分钟为编排预算，实际时长待主讲人排练。问答另计。\n',
           '| 页码 | 讲述重点 | 20分钟路线 | 15分钟路线 |', '|---|---|---:|---:|']
    totals=[]
    for first,last,label,short in segments:
        full=sum(s['seconds'] for s in SLIDES[first-1:last]);totals.append(dict(first=first,last=last,seconds=full,short_seconds=short))
        route.append(f'| {first}–{last} | {label} | {full}秒 | {short}秒 |')
    route += ['| **合计** | | **1,200秒** | **900秒** |',
              '\n15分钟路线按主讲段落选择展开程度：3–4页保留两个奖励算例与概率解释，9页保留256条读入、64条复用及字节区分。14–15页各保留测量对象、数字与条件，其余细节转备问。',
              '\nPPTX备注包含逐页主讲、本页备问与来源；完整参数及文末附录见[逐页讲稿](逐页讲稿.md)。柱条与表格由可编辑形状和文本组成，图值与条长在构建源中维护。']
    (ROOT/'讲述路线.md').write_text('\n'.join(route)+'\n')
    timing={'planned_seconds':sum(s['seconds'] for s in SLIDES),'short_seconds':sum(x['short_seconds'] for x in totals),
            'segments':totals,'note_characters':sum(len(s['notes']) for s in SLIDES),'pages':len(SLIDES),
            'scope':'编排预算，待主讲人排练'}
    (ROOT/'source'/'timing.json').write_text(json.dumps(timing,ensure_ascii=False,indent=2))
    print(json.dumps({'output':str(ROOT/(NAME+'.pptx')),'pages':len(SLIDES),'layout_warnings':CHECKS,'timing':timing},ensure_ascii=False))

if __name__=='__main__':main()
