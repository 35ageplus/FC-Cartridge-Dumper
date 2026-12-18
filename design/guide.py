"""A4 dimensional template, assembly guide and first use notes. ReportLab + Microsoft YaHei."""
from board import *
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
for k,s in [('R',''),('B','bd')]:
    pdfmetrics.registerFont(TTFont(k,'C:/Windows/Fonts/msyh'+s+'.ttc',subfontIndex=0))
out=ROOT/'docs';out.mkdir(exist_ok=True,parents=True)
pdf=canvas.Canvas(str(out/'FC60-RevB-Guide.pdf'),pagesize=A4)
pdf.setTitle('FC60 Rev B | 孔位校对、装配与读取指南')
pdf.setAuthor('FC60  /  Rev B')
ink='#103632';grey='#506467';mint='#057060';amber='#983D17';white='#ffffff';pale='#e6f3ef';sand='#fff1e1';thin='#c2d1cd';black='#132420'
def line(x,y,X,Y,col=thin,w=.25):
    pdf.setLineWidth(w*mm);pdf.setStrokeColor(colors.HexColor(col))
    pdf.line(x*mm,(297-y)*mm,X*mm,(297-Y)*mm)
def box(x,y,w,h,bg=None,stroke=None,sw=.23,r=0):
    pdf.setLineWidth(sw*mm)
    if stroke:pdf.setStrokeColor(colors.HexColor(stroke))
    if bg:pdf.setFillColor(colors.HexColor(bg))
    pdf.roundRect(x*mm,(297-y-h)*mm,w*mm,h*mm,r*mm,stroke=int(stroke is not None),fill=int(bg is not None))
def dot(x,y,r,fill=None,stroke=ink,sw=.14):
    pdf.setLineWidth(sw*mm)
    if fill:pdf.setFillColor(colors.HexColor(fill))
    pdf.setStrokeColor(colors.HexColor(stroke))
    pdf.circle(x*mm,(297-y)*mm,r*mm,stroke=1,fill=int(bool(fill)))
def text(x,y,s,n=10,col=ink,b=False,align='left',limit=None):
    face='B' if b else 'R';w=pdfmetrics.stringWidth(s,face,n)/mm
    if limit and w>limit:raise RuntimeError((s,round(w,2),limit))
    pdf.setFont(face,n);pdf.setFillColor(colors.HexColor(col))
    f={'left':pdf.drawString,'mid':pdf.drawCentredString,'right':pdf.drawRightString}[align]
    f(x*mm,(297-y)*mm,s)
def heading(no,title,tag):
    box(0,0,210,3.1,mint)
    text(16,15,'FC60    /    REV B',10,mint,True);text(194,15,tag,9,grey,True,'right')
    line(16,20,194,20,thin)
    text(16,33,title,21,ink,True)
    line(16,280,194,280,thin)
    text(16,287,'FC60    /    USB CARTRIDGE READER                                      工程样板，尚未接实卡验证',8,grey)
    text(194,287,f'0{no}    /    03',8.5,ink,True,'right')
def item(x,y,i,t,lines):
    box(x,y-4.2,7.2,6.2,pale,r=1.2);text(x+3.6,y+.05,str(i).zfill(2),8.1,mint,True,'mid')
    text(x+10.5,y,t,11.1,ink,True)
    for j,s in enumerate(lines):text(x+10.5,y+6.1*(j+1),s,9.6,grey,limit=166)
def alert(y,lines):
    box(16,y,178,7+len(lines)*5.8,sand,r=1.5)
    for i,t in enumerate(lines):text(20,y+6.6+5.7*i,t,9.5,amber,i==0,limit=170)
heading(1,'打板前，先用实物对孔','MECHANICAL CHECK    /    A4    /    1 : 1')
text(16,42,'打印时选「实际大小」或 100%，关闭适合纸张、缩放和无边距扩展。先量下方标尺，再对孔。',10,grey,limit=178)
# Both rulers are exactly 50 mm from mark center to mark center.
for j in range(51):
    x=16+j;line(x,57,x,57-(3 if j%10==0 else 2 if j%5==0 else 1),ink,.15)
line(16,57,66,57,ink,.16)
text(41,51,'50.00 mm',9.2,mint,True,'mid')
text(78,52,'主板元件面俯视    /    96.52 × 86.36 mm',11,ink,True)
text(78,58,'印出的 50 mm 标尺偏差超过 0.2 mm 时请重新打印。',9,grey)
ox=56.74;oy=73
def label(x,y,s,n=6,co=ink,b=True):text(x+ox,y+oy,s,n,co,b,'mid')
def frame(x,y,w,h,bg=None,stroke=mint):box(ox+x,oy+y,w,h,bg,stroke,.13)
frame(0,0,W,H,None,black)
frame(7.33,4.05,81.86,12.22,pale)
label(48.26,3,'J1     /     60P   FC',6.4)
for x,y,s in [(11.43,6,'31   +5V'),(11.43,15.5,'1   GND'),(85.09,6,'60'),(85.09,15.5,'30   +5V')]:label(x,y,s,5.1,amber)
label(48.26,10.92,'卡带正面朝向 Nano 一侧',5.7,mint)
for x,y in holes:dot(ox+x,oy+y,1.6,white,grey)
for c in parts.values():
    p,q=c.pads[0],c.pads[-1];x,y=p.x,p.y
    if c.ref.startswith('U'):
        L=(len(c.pads)//2-1)*2.54
        frame(x-L-1.15,y-1.08,L+2.3,9.78,'#f3f7f6')
        label(x-L/2,y+4.6,c.ref+'  '+c.value,5.7)
        label(x,y+2.65,'1',4.7,amber)
    if c.ref=='A1':
        frame(1.09,58.41,42.85,17.8,'#f3f7f6')
        label(23,66.7,'A1   /   NANO   5 V',7)
        label(6,68,'USB',6,mint);label(40,63,'TX',5);label(40,73,'VIN',5)
    if c.ref.startswith('R'):
        if x==q.x:
            label(x,y+4.5,c.ref,4.7)
        else:label(x+3.81,y+.65,c.ref,5.2)
    if c.ref.startswith('C'):
        if c.ref=='C5':label(x+2.5,y+.6,'+',7.1,amber)
        label((x+q.x)/2,y+2.95 if c.ref not in ['C6','C7'] else y-1.55,c.ref,4.9)
    if c.ref in ['JP1','TP1','F1']:label((x+q.x)/2,y-2,c.ref,6.5)
for p in pads:
    x=ox+p.x;y=oy+p.y
    col=amber if p.ref=='J1' and p.no in (1,30,31,60) else ink
    dot(x,y,p.dia/2,None,col,.09)
    dot(x,y,p.drill/2,white,col,.11)
    line(x-.18,y,x+.18,y,col,.08);line(x,y-.18,x,y+.18,col,.08)
label(67.3,65,'默认断开',5.3,amber)
label(82.55,65,'+5V',5.1);label(87.63,65,'GND',5.1)
label(72,75,'FC60   /   REV B',8)
label(48.26,83.5,'断电后再插拔卡带或跳帽',7.1,amber)
for x in [ox+11.43,ox+85.09]:line(x,66,x,72,grey,.17)
line(ox+11.43,68,ox+85.09,68,grey,.15)
box(93,65,24,6,white)
text(105,69,'73.66 mm',8.4,ink,True,'mid')
for j in range(51):
    line(169,89+j,169+(3 if j%10==0 else 1),89+j,ink,.15)
line(169,89,169,139,ink,.15);text(174,115,'50 mm',8,mint,True)
text(18,94,'J1 排距',9,ink,True);text(18,100,'5.08 mm',10,mint,True);text(18,112,'同排针距',9,ink,True);text(18,118,'2.54 mm',10,mint,True);text(18,130,'成品孔径',9,ink,True);text(18,136,'1.05 mm',10,mint,True)
line(16,167,194,167)
item(16,177,1,'卡槽先买一只，拿焊脚对实线圆孔',[
'用 FC 直插式双面卡座，2 排各 30 脚。量同排第 1 至第 30 脚的中心距，应为 73.66 mm。',
'确认焊脚粗细、两排间距、卡槽宽度和外壳避让。此版无定位柱孔，不能硬扳不匹配的焊脚。'])
item(16,202,2,'核对朝向和接触片',[
'近 Nano 的一排从左到右为 1 至 30，远排为 31 至 60。用通断档确认弹片与焊脚没有交叉。',
'左下 1 脚接地，左上 31 脚接电源，右下 30 脚接电源。不能只看插槽厂家印的脚号。'])
item(16,227,3,'核对 Nano 和安装孔',[
'经典 Nano 两排各 15 脚，排距 15.24 mm，USB 朝左。四个安装孔直径 3.2 mm，建议用尼龙柱。',
'与实物吻合后，上传 FC60-RevB-JLCPCB.zip。选择双层 FR-4、板厚 1.6 mm、外层 1 oz。'])
alert(252,['这里只校对读卡器主板。卡槽需适合你手中卡带的金手指厚度和触点长度。','卡带不明、外壳翻修或需要用力才能插到底时，请停止操作，先核对卡带 PCB 的地线和电源。'])
pdf.showPage()
heading(2,'焊接与首次上电','ASSEMBLY    /    THROUGH-HOLE')
text(16,43,'先焊矮件，最后装卡槽和 Nano。四片逻辑芯片均为直插封装，顶面缺口朝右，右上角是 1 脚。',10,grey,limit=178)
rows=[
('位号','数量','元件规格','装配提示'),
('A1','1','Nano 328P，5 V / 16 MHz','USB 朝左，TX 位于右上角'),
('J1','1','FC 60P 直插，排距 5.08 mm','先按第 1 页实测卡槽'),
('U1、U2','2','74HC595，DIP-16','串入并出，缺口朝右'),
('U3、U4','2','74HCT245，DIP-20','注意 HCT 字样，缺口朝右'),
('R1 至 R8','8','330 Ω，1/8 W','CPU 数据线串联'),
('R9 至 R13、R17 至 R19','8','10 kΩ，1/8 W','复位和空闲电平'),
('R14 至 R16','3','1 kΩ，1/8 W','固定图形侧电平'),
('R20 至 R22','3','68 Ω，1/8 W','串行时钟、锁存与数据'),
('C1 至 C4、C6、C7','6','100 nF，标记 104，脚距 2.54 mm','小型无极性陶瓷电容'),
('C5','1','4.7 μF / 16 V，脚距 2.54 mm','电解电容正极朝右侧 + 号'),
('F1','1','自恢复保险丝，保持电流 0.30 A','脚距 5.08 mm，勿短接'),
('JP1、TP1','各 1','跳帽排针、测压焊盘','JP1 默认不装帽，TP1 仅测压')]
for j,row in enumerate(rows):
    y=51+8.4*j;box(16,y,178,8.4,ink if j==0 else ('#eef5f3' if j%2==1 else '#f9fbfa'))
    for z,(s,x,w) in enumerate(zip(row,[19,63,77,139],[43,12,60,54])):
        text(x,y+5.55,s,8.65,white if j==0 else ink,j==0 or z==0,limit=w)
item(16,172,1,'断电测通断，先不插卡',[
'检查焊桥、芯片方向和电容极性。TP1 两端不能持续近似短路。J1 的 1、16 应通 GND，',
'30、31 应通 VCC。JP1 断开，J1 的 14 脚经 R13 接 VCC。确认无误后再装模块。'])
item(16,198,2,'空槽烧录和握手',[
'先取下 JP1。连接 Nano 数据线，双击 Start-FC60.cmd，选对串口后烧录。新引导用 115200，',
'旧引导用 57600。烧录成功后执行握手检查。通信通过只能说明电脑与固件能够对话。'])
item(16,224,3,'测供电和控制线',[
'TP1 左侧是 VCC、右侧是地。空槽和带载均需检查电压，按 4.75 至 5.25 V 验收。若偏低，',
'请检查 USB 线、电源、Nano 降压二极管和 F1 压降。空闲时 14、17、44、47 脚应为高，32 脚应为低。'])
alert(251,['只能通过 Nano 的 USB 供电。F1 仅为辅助保护，不能防插反、热插拔或所有过流情况。','首测建议使用带限流保护的 USB 电源和可替代的普通卡。异常发热、电压跌落或反复掉线立即断电。'])
pdf.showPage()
heading(3,'先只读，再按卡型导出','FIRST BACKUP    /    DIGITAL VERIFICATION')
text(16,43,'首测建议用确定为 NROM 的普通 FC 卡。请先断开 USB、取下 JP1，插好卡后再连电脑。',10,grey,limit=178)
item(16,57,1,'未知卡先选「只读探测」',[
'重复读当前程序窗口并查看镜像线。必要时用「当前程序窗口」和「当前图形窗口」保留原始文件。',
'探测不能确定 Mapper 或容量。程序窗口相同可能由镜像、未选页、接触不良等多种原因造成。'])
item(16,83,2,'核对卡内的 PCB 丝印和芯片，再填 KiB 数值',[
'导出 .nes 前确认程序 ROM 和图形 ROM 的容量。卡带使用 CHR RAM 时，图形 ROM 一栏填 0。',
'确认换页类型后，断开 USB、装 JP1、再上电，并勾选允许写换页寄存器。每次换卡均先取下 JP1。'])
tbl=[('Mapper','PRG 容量 / KiB','CHR 容量 / KiB','读取方式'),
('0   NROM','16 或 32','0 或 8','JP1 断开，固定窗口'),
('1   MMC1','32 / 64 / 128 / 256','0 / 8 / 16 / 32 / 64 / 128','标准 MMC1，需换页'),
('2   UxROM','64 / 128 / 256','0','固定末页选同值字节'),
('3   CNROM','16 或 32','16 或 32','PRG 中选同值字节'),
('4   MMC3','32 / 64 / 128 / 256 / 512','0 / 8 / 16 / 32 / 64 / 128 / 256','R6、R2 逐页读取')]
for j,row in enumerate(tbl):
    y=106+9*j;box(16,y,178,9,ink if j==0 else ('#eef5f3' if j%2==1 else '#f9fbfa'))
    for z,(s,x,w) in enumerate(zip(row,[19,52,99,152],[32,46,52,41])):
        text(x,y+5.95,s,8.45,white if j==0 else ink,j==0 or z==0,limit=w)
text(16,168,'此表列出软件可选范围。特殊接线、扩展大容量板、合卡、加密卡和部分兼容芯片需要单独分析。',9.3,grey,limit=178)
item(16,181,3,'存档单独备份',[
'存档窗口仅读 CPU $6000 至 $7FFF，共 8 KiB。保持 JP1 断开，先于任何换页操作执行。',
'电池复选框仅设置 .nes 文件头标志。未启用的 RAM、分银行存档和 EEPROM 不能靠此项可靠备份。'])
item(16,207,4,'保留校验报告',[
'电脑端对每个 512 字节块校验 CRC16，再完整读取两遍并逐字节比较，输出同名 .json 报告。',
'两遍相同仍可能选错卡型。建议再冷启动读一次，比较 SHA-256，并在模拟器中核对画面和关卡。'])
item(16,233,5,'失败时先断电',[
'全为相同值、重复页、串口报错或两次不同，都应先查供电、卡槽触点与焊点。不要尝试逐个切换 Mapper。'])
alert(251,['珍贵原卡和唯一存档请暂缓使用首版样板。先在同类可替代卡上验证，尤其是 MMC1 与 MMC3。','程序没有烧写卡带或回写存档的功能。装上 JP1 后存在真实的寄存器写周期，选错卡型可能影响存档。'])
pdf.showPage();pdf.save()
