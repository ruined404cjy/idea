"""生成报告四张SVG；使用留存基准汇总值，分开平台、计量对象与读取路径。"""
from pathlib import Path
from html import escape

OUT=Path(__file__).resolve().parents[2]/'figures'
BLUE,TEAL,RED,SUB='#55768A','#65877B','#A36E68','#596B79'

class Figure:
    """用绝对坐标记录文本和形状，输出960×440的独立SVG。"""
    def __init__(self,title,subtitle):
        self.parts=['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="440" viewBox="0 0 960 440" role="img">',f'<title>{escape(title)}</title>', '<rect width="960" height="440" fill="white"/>']
        self.text(25,32,title,21,bold=True);self.text(25,58,subtitle,13,SUB)
    def text(self,x,y,s,size=15,color='#263747',bold=False):
        self.parts.append(f'<text x="{x}" y="{y}" font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" font-size="{size}" fill="{color}" font-weight="{700 if bold else 400}">{escape(s)}</text>')
    def rect(self,x,y,w,h,color):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')
    def line(self,x1,y1,x2,y2,color='#D6DEE3'):
        self.parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1"/>')
    def circle(self,x,y,r,color):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')
    def save(self,name):
        OUT.mkdir(exist_ok=True);(OUT/name).write_text('\n'.join(self.parts+['</svg>']))

def main():
    """写入4张报告图；小柱严格按数值比例绘制，文字单独标注。"""
    f=Figure('图1：固定1,600条的总核心载荷与客户端缓存命中率','400道活跃题 × 每题4条；真实SWE-smith文本配合确定性合成数组')
    f.text(35,101,'总核心载荷 / MiB',18,bold=True);f.text(535,101,'64 MiB客户端LRU热缓存命中率',18,bold=True)
    for i,(label,v,col) in enumerate([('短数学 1K',25,BLUE),('长轨迹 16K',460.6,TEAL),('长轨迹 64K',678.5,TEAL)]):
        y=155+i*76;f.text(35,y+19,label);f.rect(160,y,v/700*250,26,col);f.text(170+v/700*250,y+19,f'{v:g}',15,col,True)
    for i,(label,v,col) in enumerate([('短数学1K',100,TEAL),('长轨迹16K',6.7,RED)]):
        y=155+i*115;f.text(535,y-12,label);f.rect(535,y,300*v/100,28,col);f.text(540+300*v/100,y+20,f'{v:.1f}%',16,col,True)
    f.text(35,387,'核心载荷增加18.4倍（16K）或27.1倍（64K）。缓存结果对应memory/PG后端。',14,SUB)
    f.text(35,414,'核心只计文本、token ID与旧对数概率；16K/64K是数组元素预算。',13,SUB)
    f.save('fig1_workload_gap.svg')

    f=Figure('图2：WSL检查点停顿缩短，ARM全池保存达115.8秒','左侧分开标记平台和测量阶段；右侧全池保存包括序列化、写入与同步')
    f.text(35,101,'驱动内存观测 / GiB',18,bold=True)
    f.text(535,101,'同步检查点耗时 / 秒',18,bold=True)
    # 内存观测逐项列示，不将跨平台稳态、加载峰值和停止阈值连接。
    observations=[('ARM 16k 稳态',6.51,TEAL),('ARM 40k 稳态',15.93,TEAL),('WSL 16k 含加载峰值',11.38,BLUE),('WSL PG至24k 客户端',.24,BLUE)]
    for i,(label,v,col) in enumerate(observations):
        y=143+i*47;f.text(35,y,label,14);f.circle(238+v/16*172,y-5,4,col);f.text(246+v/16*172,y,f'{v:g}',14,col,True)
    f.parts.append('<path d="M 324 336 L 330 342 L 324 348 L 318 342 Z" fill="#A1835D"/>')
    f.text(35,346,'WSL 20,032条停止阈值',14);f.text(337,346,'8 GiB（主动停止）',14,'#A1835D')
    for i,(label,v,col) in enumerate([('WSL PG 16k',.0589,TEAL),('WSL pickle 16k',10.87,BLUE),('ARM pickle 16k',40.48,RED),('ARM pickle 40k',115.8,RED)]):
        y=142+i*53;f.text(535,y-6,label,13);width=v/120*300;f.rect(535,y,width,19,col)
        f.text(543+width,y+16,f'{v:g}',14,col,True)
        if i==0:f.line(535+width,y+19,570,y+26,TEAL)
    f.text(35,389,'ARM仅比较全池对象；WSL同机16k保存：10.87秒 / 0.0589秒 ≈ 184.5倍。',14,SUB)
    f.text(35,414,'PG 0.24 GiB只计客户端；日常事务写入、服务端内存与OS缓存另计。',13,SUB)
    f.save('fig2_scale_and_checkpoint.svg')

    f=Figure('图3：连接复用与批量查询降低读取耗时，剩余访问仍有成本','B=128、ρ=0.50、R=4；全候选路径读256条、解码对象100.5 MiB/步')
    f.text(35,96,'读取耗时：每轮12步中位数，再取3轮中位数 / 毫秒',17,bold=True)
    for i,(label,v,col) in enumerate([('PG初始（193 SQL）',3891.9,RED),('PG连接复用（193 SQL）',2201.6,BLUE),('PG批量查询（6 SQL）',1861.1,TEAL),('PG固定首条（3 SQL）',442.6,TEAL),('内存参考',25.4,BLUE)]):
        y=126+i*43;f.text(35,y+18,label,15);f.rect(275,y,v/4000*445,23,col);f.text(284+v/4000*445,y+18,f'{v:,.1f}',15,col,True)
        if i==3:f.text(455,y+18,'64条，解码对象25.4 MiB',14,SUB)
    f.text(35,361,'初始路径分项：建连＋元数据约1.69秒；取行＋解码校验约2.13秒。',14,SUB)
    f.text(35,384,'分项分别汇总，合计不作为3.892秒总耗时的完整分解；横条只画实测总耗时。',13,SUB)
    f.text(35,413,'批量PG仍为内存约73倍；固定首条改变选择规则与查询路径。',14,SUB)
    f.save('fig3_read_opt_and_cost.svg')

    f=Figure('图4：固定内存限额下的读取与生产线程并发','左：PG容器始终512 MiB；右：4核PG、单客户端进程，1与4个生产线程')
    f.text(35,101,'扩大关系数据后的TOAST缓冲命中',17,bold=True);f.text(535,101,'接收轨迹组阶段有效吞吐 / 组每秒',17,bold=True)
    for i,(label,v,lat) in enumerate([('151 MiB',83.4,1.81),('738 MiB',28.2,2.04),('4.30 GiB',27.2,2.11)]):
        y=148+i*65;f.text(35,y+18,label,15);f.rect(145,y,v/100*235,25,BLUE);f.text(153+v/100*235,y+18,f'{v}%',14,BLUE,True);f.text(145,y+44,f'中位读取 {lat:.2f}秒',13,SUB)
    for i,(label,v) in enumerate([('1个生产线程',4.50),('4个生产线程',11.60)]):
        y=153+i*92;f.text(535,y-12,label);f.rect(535,y,v/12*255,27,TEAL);f.text(545+v/12*255,y+20,f'{v:.2f}',16,TEAL,True)
    f.text(535,326,'每轮128组成功、13次重复、3次冲突',14)
    f.text(35,374,'每个并发度3轮、432次请求；两档合计864次。发布修订号与回读条数均通过检查。',14,SUB)
    f.text(35,401,'吞吐计时至全部组接收完毕，训练步发布与回读另计。',13,SUB)
    f.text(35,424,'受限内存实验使用本机NVMe、串行读并保留OS缓存。',13,SUB)
    f.save('fig4_cache_and_concurrency.svg')

if __name__=='__main__':main()
