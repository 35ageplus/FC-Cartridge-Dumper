"""Windows GUI. Communication runs on one worker, all Tk updates stay on the UI thread."""
import os,shutil,subprocess,queue,threading
import tkinter as tk
from tkinter import filedialog,messagebox,ttk
import fc60
try:
    from serial.tools.list_ports import comports
except ImportError:
    raise SystemExit('请先在工程根目录运行 python -m pip install -r requirements.txt')


def flash_command(port, baud):
    portable = fc60.TOOLS / 'avrdude'
    exe = portable / 'bin' / 'avrdude.exe'
    conf = portable / 'etc' / 'avrdude.conf'
    if exe.is_file() and conf.is_file():
        cmd = [str(exe), '-C', str(conf)]
    elif installed := shutil.which('avrdude'):
        cmd = [installed]
    else:
        raise fc60.ReaderError('找不到 AVRDUDE，请安装并加入 PATH，或指定 FC60_TOOLS。')
    if not (fc60.ROOT/'firmware/fc60.hex').is_file():
        raise fc60.ReaderError('缺少 firmware/fc60.hex。')
    return cmd + ['-p','atmega328p','-c','arduino','-P',port,'-b',baud,'-D','-U','flash:w:firmware/fc60.hex:i']
choices={'握手检查（可空槽）':'ping','只读探测':'probe','导出游戏  .nes':'dump','当前程序窗口  32 KiB':'window','当前图形窗口  8 KiB':'pattern','当前存档窗口  8 KiB':'save'}
profiles=['0   NROM','1   MMC1','2   UxROM','3   CNROM','4   MMC3']
mirrors={'自动 / 默认':'auto','水平':'h','垂直':'v','四屏':'four'}
class Reader:
    def __init__(self,root):
        self.root=root;root.title('FC60  ·  USB 读卡器     /     Rev B')
        self.queue=queue.Queue();self.busy=False
        root.configure(bg='#eef2f1')
        style=ttk.Style(root)
        style.theme_use('clam')
        style.configure('.',font=('Microsoft YaHei UI',10))
        style.configure('TFrame',background='#eef2f1')
        style.configure('TLabel',background='#eef2f1',foreground='#213c38')
        style.configure('TCheckbutton',background='#eef2f1')
        style.configure('Run.TButton',foreground='white',background='#086c57',padding=(14,8))
        style.map('Run.TButton',background=[('disabled','#8f9f9a'),('active','#085340')])
        style.configure('TButton',padding=(9,5))
        body=ttk.Frame(root,padding=20);body.grid(sticky='nsew');root.columnconfigure(0,weight=1);root.rowconfigure(0,weight=1)
        body.columnconfigure(0,weight=1);body.rowconfigure(8,weight=1)
        def line(n):
            f=ttk.Frame(body);f.grid(row=n,column=0,sticky='ew',pady=4);return f
        def lbl(f,s):
            ttk.Label(f,text=s).pack(side='left',padx=(0,7))
        def combo(f,opts,w):
            e=ttk.Combobox(f,width=w,values=list(opts),state='readonly');e.pack(side='left',padx=(0,10))
            if opts:e.current(0)
            return e
        tk.Label(body,text='FC60    /    卡带备份',font=('Microsoft YaHei UI',18,'bold'),fg='#14453e',bg='#eef2f1').grid(row=0,sticky='w')
        tk.Label(body,text='插拔卡带和 JP1 前必须拔掉 USB。默认取下 JP1。卡带正面朝向 Nano。',fg='#813c16',bg='#fff1d6',anchor='w',padx=10,pady=8,font=('Microsoft YaHei UI',10)).grid(row=1,sticky='ew',pady=9)
        f=line(2);lbl(f,'串口');self.port=combo(f,[],11)
        ttk.Button(f,text='刷新',command=self.refresh).pack(side='left',padx=(0,16))
        lbl(f,'操作');self.action=combo(f,choices.keys(),25)
        self.action.bind('<<ComboboxSelected>>',self.options)
        self.props=f=line(3);lbl(f,'芯片');self.mapper=combo(f,profiles,12)
        lbl(f,'PRG  KiB');self.prg=combo(f,[16,32,64,128,256,512],5)
        lbl(f,'CHR  KiB');self.chr=combo(f,[0,8,16,32,64,128,256],5);self.chr.current(1)
        lbl(f,'镜像');self.mirror=combo(f,mirrors.keys(),12)
        self.flags=f=line(4)
        self.battery=tk.BooleanVar();self.allow=tk.BooleanVar()
        ttk.Checkbutton(f,text='电池标志（仅影响文件头）',variable=self.battery).pack(side='left')
        ttk.Checkbutton(f,text='已确认卡型和容量，允许写换页寄存器',variable=self.allow).pack(side='left',padx=10)
        self.mapper.bind('<<ComboboxSelected>>',self.options)
        f=line(5);self.go=ttk.Button(f,text='开始',command=self.go_read,style='Run.TButton');self.go.pack(side='left')
        self.bar=ttk.Progressbar(f,mode='indeterminate');self.bar.pack(side='left',fill='x',expand=True,padx=12)
        self.help=ttk.Button(f,text='打开工程目录',command=lambda:os.startfile(fc60.ROOT));self.help.pack(side='right')
        ttk.Separator(body).grid(row=6,sticky='ew',pady=7)
        f=line(7);lbl(f,'首次烧录  /  仅空槽');self.boot=combo(f,['新引导 115200','旧引导 57600'],17)
        self.flash=ttk.Button(f,text='烧录 Nano 固件',command=self.go_flash);self.flash.pack(side='left')
        self.logbox=tk.Text(body,width=84,height=10,wrap='word',font=('Microsoft YaHei UI',10),padx=12,pady=10,relief='flat',bg='#113735',fg='#e2f4ed')
        self.logbox.grid(row=8,sticky='nsew',pady=(10,0));self.logbox.configure(state='disabled')
        self.log('先空槽烧录，再做握手检查。未知卡先用只读探测，切勿试遍所有 Mapper。')
        self.log('导出 .nes 必须确认芯片和容量。原始窗口不代表完整游戏或有效存档。')
        self.refresh();self.options()
        root.after(100,self.poll)
        root.protocol('WM_DELETE_WINDOW',self.close)
    def close(self):
        if self.busy:messagebox.showinfo('正在运行','请等当前操作结束后再关闭。')
        else:self.root.destroy()
    def options(self,*_):
        self.allow.set(False)
        for widget in [self.props,self.flags]:
            if self.action.current()==2:widget.grid()
            else:widget.grid_remove()
    def log(self,t):
        self.logbox.configure(state='normal')
        self.logbox.insert('end',str(t)+'\n');self.logbox.see('end')
        self.logbox.configure(state='disabled')
    def refresh(self):
        if self.busy:return
        ports=list(comports());self.port.set('');self.port.configure(values=[p.device for p in ports])
        if ports:
            if len(ports)==1:self.port.current(0)
            for p in ports:self.log(f'{p.device}   {p.description}')
        else:self.log('尚未找到串口，请连接 Nano 后刷新。')
    def poll(self):
        while not self.queue.empty():
            m=self.queue.get()
            if m is None:
                self.busy=False;self.bar.stop()
                for b in (self.go,self.flash):b.configure(state='normal')
            else:self.log(m)
        self.root.after(100,self.poll)
    def task(self,work):
        if self.busy:return
        def runner():
            try:work()
            except Exception as e:self.queue.put('失败  '+str(e))
            finally:self.queue.put(None)
        self.busy=True;self.bar.start(15)
        for b in (self.go,self.flash):b.configure(state='disabled')
        threading.Thread(target=runner,daemon=True).start()
    def go_read(self):
        port=self.port.get()
        if not port:return self.log('请选择串口。')
        act=choices[self.action.get()]
        p=None;allow=False;out=None
        if act=='dump':
            p=fc60.Profile(self.mapper.current(),int(self.prg.get()),int(self.chr.get()),mirrors[self.mirror.get()],self.battery.get())
            allow=self.allow.get()
            try:p.validate(allow)
            except fc60.ReaderError as e:return self.log(str(e))
            if p.mapper and not messagebox.askyesno('确认卡型',f'Mapper {p.mapper}，PRG {p.prg} KiB，CHR {p.chr} KiB。\n将写入换页寄存器。错误卡型可能损坏存档。\n仅在已断电装好 JP1、确认卡型且接受风险时继续。'):return
        if act not in ('ping','probe'):
            ext={'dump':'.nes','save':'.sav'}.get(act,'.bin')
            out=filedialog.asksaveasfilename(title='另存为新文件',defaultextension=ext,filetypes=[('目标文件','*'+ext)])
            if not out:return
        self.log('正在连接 '+port)
        self.task(lambda:fc60.run(port,act,out,p,allow,self.queue.put))
    def go_flash(self):
        port=self.port.get();baud=('115200','57600')[self.boot.current()]
        if not port:return self.log('请选择串口。')
        if not messagebox.askyesno('仅用于空槽 Nano 328P',f'将覆盖 {port} 上 ATmega328P 的原程序。\n确认串口正确、卡槽为空、JP1 已取下？'):return
        def upload():
            cmd=flash_command(port,baud)
            proc=subprocess.run(cmd,cwd=fc60.ROOT,capture_output=True,timeout=65,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if proc.returncode:
                self.queue.put(proc.stderr.decode(errors='replace')[-950:])
                raise fc60.ReaderError('烧录失败，请检查芯片、端口与新旧引导选项。')
            self.queue.put('固件已烧录并校验。请做空槽握手检查。')
        self.log('正在烧录，请勿断开 USB。')
        self.task(upload)
if __name__=='__main__':
    root=tk.Tk();Reader(root);root.mainloop()
