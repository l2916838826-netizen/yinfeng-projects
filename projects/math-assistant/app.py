"""明理 · Local formula coach for Windows."""
import sys
import os
import time
import io
import base64
import multiprocessing as mp
from pathlib import Path

def worker(pipe):
    from engine import analyze,InputError
    from matplotlib.mathtext import math_to_image
    from matplotlib.font_manager import FontProperties
    from PIL import Image
    from functools import lru_cache

    @lru_cache(maxsize=120)
    def typeset(formula,size):
        if not formula or len(formula)>280:return None
        try:
            stream=io.BytesIO()
            math_to_image('$'+formula+'$',stream,prop=FontProperties(size=size),dpi=155,
                          format='png',color='#182c3f')
            im=Image.open(stream)
            im.thumbnail((580,94),Image.Resampling.LANCZOS)
            output=io.BytesIO()
            im.save(output,format='PNG')
            return output.getvalue()
        except Exception:
            return None

    while True:
        try:
            args=pipe.recv()
        except (EOFError,OSError):return
        try:
            data=analyze(*args)
            data['image']=typeset(data['latex'],16)
            for card in data['cards']:
                card['math']=[(f,typeset(f,12)) for f in (card['rule'],card['result']) if f]
            pipe.send(data)
        except InputError as e:pipe.send({'error':str(e)})
        except Exception as e:
            if '--test' in sys.argv and sys.stdout:print(type(e),str(e),flush=True)
            pipe.send({'error':'无法分析该表达式。请检查实数定义域、括号和变量，并尝试拆成更小的步骤。'})

import tkinter as tk
from tkinter import ttk, messagebox
NAV='#112938'
INK='#183344'
SOFT='#637784'
ACCENT='#007d70'
MINT='#b4f4d8'
PAPER='#f2f5f5'
LINE='#dce5e6'
WHITE='#ffffff'
FONT='Microsoft YaHei UI'

def font(n,b=False):
    return (FONT,-n,'bold' if b else 'normal')

def lab(box,text,size=14,color=INK,bold=False,**kw):
    return tk.Label(box,text=text,font=font(size,bold),fg=color,bg=box['bg'],
        justify='left',bd=0,highlightthickness=0,**kw)

def button(parent,text,cmd,bg=ACCENT,fg=WHITE,size=14,**kw):
    b=tk.Button(parent,text=text,command=cmd,bg=bg,fg=fg,activeforeground=fg,
           activebackground='#05675e' if bg==ACCENT else '#31505f' if bg==NAV else '#d5ebe6',
           font=font(size,True),bd=0,padx=12,pady=7,relief='flat',cursor='hand2',**kw)
    b.bind('<Enter>',lambda e:b.config(bg=b['activebackground']))
    b.bind('<Leave>',lambda e:b.config(bg=bg))
    return b

def frame(parent,color=WHITE,**kw):
    return tk.Frame(parent,bg=color,**kw)

def hr(parent,color=LINE):
    frame(parent,color,height=1).pack(fill='x')

class App:
    def __init__(self,root):
        from examples import GOALS,EXAMPLES
        self.root=root
        self.examples=EXAMPLES
        root.title('明理  ·  数学推理助手')
        root.configure(bg=PAPER)
        w,h=min(root.winfo_screenwidth()-60,1210),min(root.winfo_screenheight()-90,855)
        root.geometry(f'{w}x{h}+{max(0,(root.winfo_screenwidth()-w)//2)}+{max(0,(root.winfo_screenheight()-h)//2-18)}')
        root.minsize(840,585)
        style=ttk.Style()
        style.theme_use('clam')
        style.configure('TCombobox',fieldbackground=WHITE,foreground=INK,bordercolor=LINE,
                        arrowsize=13,padding=(8,6),arrowcolor=INK)
        style.map('TCombobox',fieldbackground=[('readonly',WHITE)],selectbackground=[('readonly',WHITE)],selectforeground=[('readonly',INK)])
        style.configure('Vertical.TScrollbar',gripcount=0,background='#bbcfd0',troughcolor=PAPER,borderwidth=0,arrowsize=11)
        root.option_add('*TCombobox*Listbox.font',font(14))
        self.fields=[tk.StringVar() for _ in range(5)]
        self.history=[]
        self.images=[]
        self.proc=None
        self.job=None
        self.shown=None
        self.input_boxes=[]
        self.back=[]
        self.history_mode=False
        self.detail=False
        self.topic=tk.StringVar(value='题型示例')
        root.protocol('WM_DELETE_WINDOW',self.close)
        side=frame(root,NAV,width=220)
        side.pack(side='left',fill='y')
        side.pack_propagate(False)
        brand=frame(side,NAV)
        brand.pack(fill='x',padx=19,pady=(24,3))
        mark=lab(brand,' ∑ ',26,NAV,True)
        mark.config(bg=MINT)
        mark.pack(side='left',padx=(0,10))
        lab(brand,'明理',23,WHITE,True).pack(side='left')
        lab(side,'MATH   /   推理工作台',12,'#9bbbc5',True).pack(anchor='w',padx=20,pady=(7,22))
        hr(side,'#284451')
        bottom=frame(side,NAV)
        bottom.pack(side='bottom',fill='x',padx=16,pady=(10,16))
        button(bottom,'?    输入说明',self.help,'#e3eff0',NAV,13).pack(fill='x',pady=(0,12))
        lab(bottom,'●  本地计算   ·   实数范围',12,MINT).pack()
        tabs=frame(side,NAV)
        tabs.pack(fill='x',padx=13,pady=(16,10))
        self.exbtn=button(tabs,'题型示例',lambda:self.sidebar(False),NAV,WHITE,13)
        self.hisbtn=button(tabs,'推理记录',lambda:self.sidebar(True),NAV,WHITE,13)
        self.exbtn.pack(side='left',expand=True,fill='x')
        self.hisbtn.pack(side='left',expand=True,fill='x')
        self.listbox=tk.Listbox(side,bg=NAV,fg='#d6e4e9',selectbackground='#254c56',
            selectforeground=MINT,font=font(14),bd=0,highlightthickness=0,activestyle='none',exportselection=False)
        self.listbox.pack(fill='both',expand=True,padx=13,pady=5)
        self.listbox.bind('<<ListboxSelect>>',self.choose)
        self.sidebar(False)
        right=frame(root,PAPER)
        right.pack(side='left',fill='both',expand=True,padx=(24,20),pady=(18,12))
        top=frame(right,PAPER)
        top.pack(fill='x',pady=(0,12))
        lab(top,'公式推理',23,INK,True).pack(side='left')
        button(top,'清空',self.clear,PAPER,SOFT,13).pack(side='right')
        button(top,'↶  上一步',self.undo,PAPER,ACCENT,13).pack(side='right')
        sheet=frame(right,WHITE,highlightthickness=1,highlightbackground=LINE)
        sheet.pack(fill='x')
        editor=frame(sheet)
        editor.pack(fill='x',padx=18,pady=(14,10))
        editor.columnconfigure(0,weight=1)
        lab(editor,'当前公式',13,SOFT,True).grid(row=0,column=0,sticky='w')
        lab(editor,'目标',13,SOFT,True).grid(row=0,column=1,sticky='w',padx=(14,0))
        self.eq=self.entry(editor,0,18,True)
        self.eq.grid(row=1,column=0,sticky='ew',ipady=6,pady=(5,12))
        self.mode=ttk.Combobox(editor,values=GOALS,state='readonly',textvariable=self.fields[2],font=font(14),width=15)
        self.mode.grid(row=1,column=1,sticky='ew',padx=(14,0),pady=(5,12))
        self.mode.bind('<<ComboboxSelected>>',self.goal_change)
        types=frame(editor)
        types.grid(row=2,column=0,columnspan=2,sticky='ew')
        lab(types,'已知条件',13,SOFT,True).pack(side='left',padx=(0,10))
        self.cond=self.entry(types,1,14)
        self.cond.pack(side='left',fill='x',expand=True,ipady=5)
        lab(types,'变量',13,SOFT,True).pack(side='left',padx=(14,6))
        self.x=self.entry(types,3,14,width=5)
        self.x.pack(side='left',ipady=5)
        self.limitbox=frame(types)
        lab(self.limitbox,'趋近于',13,SOFT,True).pack(side='left',padx=(12,5))
        self.entry(self.limitbox,4,14,width=6).pack(side='left',ipady=5)
        tools=frame(sheet)
        tools.pack(fill='x',padx=18,pady=(2,14))
        self.submit=button(tools,'开始推理   ↵',self.run)
        self.submit.pack(side='right')
        for k,t in [('x²','^2'),('xⁿ','^'),('√','sqrt()'),('π','pi'),('≥','>='),('≤','<='),('≠','!='),('|x|','abs()'),('sin','sin()'),('ln','ln()')]:
            b=button(tools,k,lambda t=t:self.insert(t),'#eef4f4',INK,13)
            b.configure(padx=8,pady=5)
            b.pack(side='left',padx=(0,5))
        bar=frame(right,PAPER)
        bar.pack(fill='x',pady=(14,10))
        self.heading=lab(bar,'推理建议',16,INK,True)
        self.heading.pack(side='left')
        self.copy_btn=button(bar,'复制推理',self.copy,PAPER,ACCENT,13)
        self.copy_btn.config(pady=3)
        self.copy_btn.pack(side='right')
        self.reveal_btn=button(bar,'查看结论',self.reveal,'#e1efec',ACCENT,13)
        self.reveal_btn.config(pady=4)
        self.reveal_btn.pack(side='right',padx=5)
        scroll=frame(right,PAPER)
        scroll.pack(expand=True,fill='both')
        self.canvas=tk.Canvas(scroll,bg=PAPER,highlightthickness=0,bd=0)
        sb=ttk.Scrollbar(scroll,command=self.canvas.yview)
        sb.pack(side='right',fill='y')
        self.canvas.pack(side='left',fill='both',expand=True)
        self.canvas.config(yscrollcommand=sb.set)
        self.feed=frame(self.canvas,PAPER)
        self.window=self.canvas.create_window(0,0,anchor='nw',window=self.feed)
        self.feed.bind('<Configure>',lambda e:self.canvas.config(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',self.resize)
        root.bind_all('<MouseWheel>',self.wheel,add='+')
        root.bind('<Return>',self.run)
        root.bind('<Control-Return>',self.run)
        root.bind('<Control-z>',lambda e:self.undo())
        self.active=self.eq
        self.listbox.selection_set(2)
        self.load(EXAMPLES[1][1:])
        self.fields[3].set('')
        self.eq.focus_set()
        root.after(120,self.run)

    def entry(self,master,i,size,main=False,width=10):
        widget=tk.Entry(master,textvariable=self.fields[i],width=width,font=('Consolas' if main else FONT,-size),
                        bg='#f9fbfb',fg=INK,insertbackground=ACCENT,selectbackground=ACCENT,
                        relief='flat',bd=3,highlightthickness=1,highlightbackground=LINE,highlightcolor=ACCENT)
        if i in (0,1):
            widget.bind('<FocusIn>',lambda e:setattr(self,'active',widget))
        self.input_boxes.append(widget)
        return widget

    def sidebar(self,history):
        self.history_mode=history
        for b,active in [(self.exbtn,not history),(self.hisbtn,history)]:
            b.configure(fg=MINT if active else '#a0b6c0')
        self.listbox.delete(0,'end')
        entries=self.history if history else self.examples
        for i,row in enumerate(entries):
            text=row[0]
            self.listbox.insert('end',f'  {i+1:02d}   '+(text if len(text)<16 else text[:14]+'…'))
            self.listbox.insert('end','')
        if history and not entries:self.listbox.insert('end','   暂无推理记录')

    def choose(self,e):
        sel=self.listbox.curselection()
        if not sel:return
        i=sel[0]//2
        if self.history_mode and not self.history:return
        item=self.history[i] if self.history_mode else self.examples[i][1:]
        self.listbox.selection_clear(0,'end')
        self.listbox.selection_set(i*2)
        self.back.append(self.read())
        self.load(item)
        self.run()

    def read(self):return tuple(u.get().strip() for u in self.fields)
    def load(self,row):
        for u,val in zip(self.fields,row):u.set(val)
        self.goal_change()
        self.eq.icursor('end')
        self.active=self.eq

    def goal_change(self,e=None):
        if self.fields[2].get()=='极限':self.limitbox.pack(side='left')
        else:self.limitbox.pack_forget()

    def insert(self,t):
        w=self.active
        if w.selection_present():
            first=w.index('sel.first')
            text=w.selection_get()
            w.delete('sel.first','sel.last')
            t=t.replace('()', '('+text+')') if t.endswith('()') else ('('+text+')'+t if t.startswith('^') else t)
            w.icursor(first)
        w.insert('insert',t)
        if t.endswith('()'):w.icursor(w.index('insert')-1)
        w.focus_set()

    def resize(self,e):
        self.canvas.itemconfigure(self.window,width=e.width)
        for item in getattr(self,'wrapped',[]):
            if item.winfo_exists():item.config(wraplength=max(320,e.width-70))
    def wheel(self,e):
        if e.widget==self.listbox or e.widget==self.mode:return
        if self.feed.winfo_height()>self.canvas.winfo_height():
            self.canvas.yview_scroll(-int(e.delta/120)*2,'units')
    def wipe(self):
        for child in self.feed.winfo_children():child.destroy()
        self.images=[]
        self.wrapped=[]
        self.canvas.yview_moveto(0)
    def para(self,parent,text,size=14,fg=INK,bold=False,pad=3):
        l=lab(parent,text,size,fg,bold,anchor='w',wraplength=max(320,self.canvas.winfo_width()-70))
        l.pack(fill='x',pady=pad)
        self.wrapped.append(l)
        return l

    def panel(self,accent=None):
        border=frame(self.feed,highlightbackground=LINE,highlightthickness=1)
        border.pack(fill='x',pady=(0,10))
        if accent:frame(border,accent,width=4).pack(side='left',fill='y')
        body=frame(border)
        body.pack(side='left',fill='both',expand=True,padx=17,pady=12)
        return body
    def math(self,parent,source,img):
        if not img:
            self.para(parent,source,14,ACCENT)
            return
        im=tk.PhotoImage(data=base64.b64encode(img))
        if im.width()>self.canvas.winfo_width()-55:im=im.subsample(2,2)
        self.images.append(im)
        tk.Label(parent,image=im,bg=WHITE,bd=0).pack(anchor='w',pady=6)

    def run(self,e=None):
        if self.job is not None:self.abort()
        self.submit.config(text='开始推理   ↵')
        self.reveal_btn.config(text='查看结论')
        args=self.read()
        self.wipe()
        self.shown=None
        if not args[0]:
            self.para(self.panel(),'在上方输入公式，或从左侧选择一个例题。',15)
            return
        self.current=args
        self.heading.config(text='正在匹配定理…')
        self.submit.config(text='重新推理   ↵')
        self.para(self.panel(ACCENT),'正在检查定义域与已知条件…',14)
        if self.proc is None or not self.proc.is_alive():
            self.pipe,other=mp.Pipe()
            self.proc=mp.Process(target=worker,args=(other,),daemon=True)
            self.proc.start()
            other.close()
        self.pipe.send(args)
        self.started=time.monotonic()
        self.job=self.root.after(55,self.receive)

    def receive(self):
        self.job=None
        if self.pipe.poll():
            try:res=self.pipe.recv()
            except (EOFError,OSError):res={'error':'计算进程已退出，请重试。'}
        elif not self.proc.is_alive() or time.monotonic()-self.started>20:
            self.abort()
            res={'error':'计算超时或问题过于复杂。请把原式拆成较小的步骤。'}
        else:
            self.job=self.root.after(60,self.receive)
            return
        self.submit.config(text='开始推理   ↵')
        self.wipe()
        if 'error' in res:
            self.heading.config(text='检查输入')
            self.para(self.panel('#cf844c'),res['error'],15,'#914824')
            return
        if self.current!=self.read():
            self.heading.config(text='输入已修改')
            self.para(self.panel(),'请按 Enter 分析当前公式。')
            return
        self.shown=res
        if self.current in self.history:self.history.remove(self.current)
        self.history.insert(0,self.current)
        del self.history[40:]
        if self.history_mode:self.sidebar(True)
        self.detail=False
        self.render()

    def render(self):
        self.wipe()
        d=self.shown
        self.heading.config(text='推理建议   /   '+d['goal'])
        self.reveal_btn.config(text='收起结论' if self.detail else '查看结论')
        box=self.panel(ACCENT)
        header=frame(box)
        header.pack(fill='x')
        lab(header,'解析结果',12,SOFT,True).pack(side='left')
        lab(header,'变量  '+d['x'],12,SOFT).pack(side='right')
        self.math(box,d['formula'],d['image'])
        if d['guards']:self.para(box,'原式限制    '+d['guards'],13,'#946022')
        if self.current[1]:self.para(box,'已知条件    '+self.current[1],13,SOFT)
        if self.detail:self.para(box,d['status'],16,ACCENT,True,6)
        for i,c in enumerate(d['cards']):
            body=self.panel()
            top=frame(body)
            top.pack(fill='x',pady=(0,5))
            lab(top,f"{i+1:02d}   ",14,ACCENT,True).pack(side='left')
            lab(top,c['name'],16,INK,True).pack(side='left')
            warn=c['tag'] in ('反例','需补条件','需核对条件','需要核对')
            tag=lab(top,'  '+c['tag']+'  ',12,'#994e22' if warn else ACCENT,True)
            tag.configure(bg='#ffefda' if warn else '#e3f5ee',pady=3)
            tag.pack(side='right')
            if not self.detail and c['tag'] in ('计算结果','候选结果','已求解'):
                self.para(body,'点击上方「查看结论」核对计算结果。',13,SOFT)
                continue
            self.para(body,c['why'],14,SOFT)
            for formula,img in c['math']:
                if formula==c['rule'] or self.detail:self.math(body,formula,img)
            self.para(body,c['step'],14,INK)
            if c['next'] and c['next'].replace(' ','')!=self.current[0].replace(' ',''):
                button(body,'带入下一步  →',lambda t=c['next']:self.advance(t),'#e7f3f1',ACCENT,13).pack(anchor='w',pady=(6,0))

    def advance(self,t):
        self.back.append(self.current)
        d=self.shown
        self.load((t,d['assumptions'],d['goal'],d['x'],self.current[4]))
        self.run()

    def undo(self):
        if self.back:
            self.load(self.back.pop())
            self.run()
    def clear(self):
        self.back.append(self.read())
        self.load(('','','自动判断','','0'))
        self.run()
        self.heading.config(text='推理建议')
        self.eq.focus_set()
    def reveal(self):
        if self.shown:
            self.detail=not self.detail
            self.render()
    def copy(self):
        if not self.shown:return
        d=self.shown
        lines=[self.current[0],'目标：'+d['goal'],'条件：'+(d['assumptions'] or '实数范围'),d['status']]
        for i,c in enumerate(d['cards']):
            lines.extend(['',str(i+1)+'. '+c['name']+'  '+c['tag'],c['why'],c['step']])
            if c['next']:lines.append('下一式：'+c['next'])
        self.root.clipboard_clear()
        self.root.clipboard_append('\n'.join(lines))
        self.copy_btn.config(text='复制成功')
        self.root.after(1600,lambda:self.copy_btn.config(text='复制推理'))
    def help(self):
        messagebox.showinfo('明理  /  输入说明',
        '输入一条实数公式，按 Enter 分析。点击示例可直接试用。\n\n'
        '乘法用 *，也可以写 2x、xy；幂用 ^，分母请加括号。\n'
        '根式 sqrt(x)，绝对值 abs(x)，自然对数 ln(x) 或 log(x)。\n'
        '支持 sin(x)、cos(x)、tan(x)、exp(x)、π、e 等。\n'
        '已知条件用逗号分隔，例如 a>0,b>0 或 0<x<1。\n'
        '变量栏留空时优先选择 x，否则按字母顺序选择。\n'
        '极限填 0、0+、0-、∞ 或 -∞。积分为不定积分。\n\n'
        '自动判断侧重表达式化简、一元方程求解和不等式证明。'
        '若要解不等式，请指定“解方程 / 不等式”。\n'
        '结果中的“可尝试”是方向提示。“带入下一步”会保留定义域。'
        '记录只保留在本次运行中。',parent=self.root)
    def abort(self):
        if self.job is not None:self.root.after_cancel(self.job);self.job=None
        if self.proc:
            if self.proc.is_alive():self.proc.terminate()
            self.proc.join(timeout=.25)
            self.pipe.close()
            self.proc=None
    def close(self):
        self.abort()
        self.root.destroy()

def main():
    import ctypes
    if sys.platform=='win32':
        try:ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:pass
    root=tk.Tk()
    icon=Path(__file__).with_name('sigma.png')
    if icon.exists():
        root.logo=tk.PhotoImage(file=str(icon))
        root.iconphoto(True,root.logo)
    app=App(root)
    if '--test' in sys.argv:
        from gui_test import verify
        root.after(400,verify,app)
    root.mainloop()

if __name__=='__main__':
    mp.freeze_support()
    main()

