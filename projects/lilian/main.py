"""力练 · Python 桌面版。运行 python main.py。"""
import os
import sys
from pathlib import Path
from datetime import date, datetime
from PySide6.QtCore import QLockFile, QStandardPaths
from PySide6.QtWidgets import QMainWindow, QMessageBox, QButtonGroup, QDateEdit
from PySide6.QtCore import QDate
from widgets import *
from catalog import *
import engine as eng
import power
import daily
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QFileDialog
from training import TrainingUI
from recovery import RecoveryUI


def summary_line(item):
    result = f"{item['sets']} 组 × {item['reps']} 次"
    if 'kg' in item:
        result += f"   ·   {item['kg']:g} kg   ·   {item['pct']:g}% {item.get('basis','TM')}   ·   RPE {item['rpe']:g}"
    return result


def max_inputs(profile):
    current=profile.get('one_rm',{})
    edits={}
    for mid in LIFTS:
        x=field(f"{current[mid]:g}" if mid in current else '', '输入 kg')
        x.setObjectName('rm_'+mid)
        x.setAccessibleName(power.NAMES[mid]+'极限重量，单位千克')
        edits[mid]=x
    fields=row(*[(column(txt(power.NAMES[mid]+'  /  kg',14,INK,True),edits[mid],gap=6),1)
                 for mid in LIFTS],gap=14)
    info='填写每项能完成 1 次的最大含杆总重，可用已有记录或估计值。'
    if profile['goal']!=POWER:
        info+='常规训练可留空。'
    return edits,column(fields,txt(info,13,GRAY,wrap=True),gap=8)


def max_line(profile):
    values=power.basis(profile)
    if not values:
        return ''
    label='极限重量 1RM' if profile.get('one_rm') else '旧计划基准 TM'
    return label+'    '+'    '.join(f'{power.NAMES[m]} {values[m]:g} kg' for m in LIFTS if m in values)


class Main(QMainWindow, TrainingUI, RecoveryUI):
    def __init__(self, db):
        super().__init__()
        self.store = eng.Store(db)
        self.setWindowTitle('力练  ·  力量训练与恢复管理')
        self.setWindowIcon(QIcon(logo(96)))
        screen = self.screen().availableGeometry()
        self.setMinimumSize(900, 590)
        self.resize(min(1140,screen.width()-24), min(822,screen.height()-66))
        self.root = column(gap=0)
        self.setCentralWidget(self.root)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.page = ''
        self.home()

    def closeEvent(self, event):
        self.store.db.close()
        super().closeEvent(event)

    def show_page(self, page, heading='', right=None, width=1080):
        self.page = page
        clear(self.root)
        nav = row(pixlabel(logo(40)),txt('力练',25,GREEN,True),12,gap=9)
        entries = [('首页', self.home), ('训练计划', self.plan_page), ('疲劳与恢复',self.recovery),
                   ('动作与器械',self.library), ('训练记录',self.history)]
        for name, f in entries:
            add(nav,button(name,f,'selected' if name==page else 'nav',height=40))
        add(nav, '*')
        if self.store.active and page != '跟练':
            add(nav,button('继续跟练',self.workout,'dark','play',36))
        else:
            add(nav,button('训练资料',self.setup,'quiet','user',38))
        nav.setMaximumWidth(1128)
        nav.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Preferred)
        header=row((nav,1),bg='white',radius=0,pad=(24,0,24,0))
        header.setFixedHeight(76)
        self.body = column(gap=19, pad=(26,25,26,32))
        self.body.setMaximumWidth(width+52)
        surface = column((self.body,0,Qt.AlignHCenter),gap=0)
        self.body.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Preferred)
        surface.layout().setAlignment(Qt.AlignTop)
        # 嵌套水平布局让窄屏幕随窗口收缩，宽屏幕居中
        surface.layout().setAlignment(self.body, Qt.Alignment())
        self.area = scroll(surface)
        add(self.root, header, rule(), (self.area,1))
        if heading:
            add(self.body,row(txt(heading,25,INK,True),'*',right))
        return self.body

    def home(self):
        body=self.show_page('首页')
        s=self.store.active
        p=self.store.plan
        lesson=eng.next_lesson(p)
        hero=Hero()
        small='L I L I A N    T R A I N I N G'
        if s:
            a=eng.stats(s)
            title='继续训练'
            desc=f"{s['name']}     ·     已完成 {a['done']} / {a['total']} 组"
            cta=button('继续跟练   →',self.workout,'lime',height=48)
        elif lesson:
            small=f"第 {lesson['week']} 周    /    {lesson['focus']}"
            title=lesson['name']
            desc=f"{lesson['date']}    ·    {len(lesson['items'])} 个动作    ·    {eng.total(lesson['items'])} 组"
            cta=button('开始跟练   →', lambda:self.begin_lesson(lesson),'lime',height=48)
        else:
            title='安排第一周' if not p else '本期计划已结束'
            desc='告诉力练什么时候能来，照着计划就能练。' if not p else '查看训练记录，安排下一个四周周期。'
            cta=button('制定力量举计划   →',lambda:self.setup(POWER),'lime',height=48)
        cta.setMinimumWidth(178)
        secondary=button('查看计划' if lesson or s else '常规训练',
                         self.plan_page if lesson or s else lambda:self.setup(GOALS[0]),'glass',height=48)
        add(hero,txt(small,13,LIME,True),4,txt(title,39,'#ffffff',True),txt(desc,16,'#d2dfd5'),
            13,row(cta,secondary,'*',gap=12))
        add(body,hero)
        now=date.today()
        add(body,row(txt('今日训练',21,INK,True),8,symbol('cal',17,GRAY),
                     txt(f'{now.month} 月 {now.day} 日   {DAYS[now.weekday()]}',14,GRAY),'*',
                     button('导入填报表',self.import_excel,'link',height=38),
                     button('生成今日 Excel',self.export_excel,'dark','save',38),gap=7))
        f=self.forecast()
        today_status,desc=power.status(f)
        status_text=(f"{f['points'][0]['rest']} / 100   ·   " if f['points'] else '')+today_status
        first=card(row(symbol('pulse',25),txt('神经疲劳预测',18,INK,True),'*',badge(status_text)),
                   txt(desc,14,GRAY,wrap=True),
                   button('查看恢复管理' if f['check'] else '记录今日状态',self.recovery if f['check'] else self.checkin,'soft'),
                   gap=16,pad=21)
        items=eng.quick_items(self.store.profile)
        action='三项连练' if len(items)==3 else '快速跟练'
        line='、'.join(MOVES[t['id']].name for t in items)
        fast=button('开始连练' if items else '浏览动作',lambda:self.begin(action,items) if items else self.library(),'dark','play')
        second=card(row(symbol('bar',25),txt(action,18,INK,True),'*',badge(f'共 {eng.total(items)} 组') if items else None),
                    txt(line or '从动作库选择一个动作开始。',14,GRAY,wrap=True),fast,gap=16,pad=21)
        add(body,row((first,1),(second,1),gap=18))
        add(body,row(symbol('shield',16,GRAY),txt('仅保存在本机',12,GRAY),'*',txt('力练   /   训练计划 V3',12,GRAY),gap=6))

    def excel_dir(self):
        return Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation))/'力练日报'

    def export_excel(self):
        try:
            path=daily.create_sheet(self.store,self.excel_dir())
        except (OSError,ValueError) as e:
            message(self,str(e),'表格生成失败')
            return
        d=popup(self,'今日 Excel 已生成',560)
        def open_file(target):
            if QDesktopServices.openUrl(QUrl.fromLocalFile(str(target))):
                d.accept()
            else:
                message(d,'请使用 Excel 或 WPS 手动打开文件。')
        add(d,txt(str(path),14,GREEN,True,True),
            txt('填写黄色单元格。可以只做每日自评，也可以只填训练组。自主训练行可在动作列选择三项。保存后，从首页导入填报表。',14,GRAY,wrap=True),
            row(button('关闭',d.reject,'quiet'),'*',button('打开文件夹',lambda:open_file(path.parent)),
                button('打开表格',lambda:open_file(path),'dark')))
        d.exec()

    def import_excel(self):
        path,_=QFileDialog.getOpenFileName(self,'选择今日填报表',str(self.excel_dir()),'Excel (*.xlsx)')
        if not path:
            return
        try:
            data=daily.preview_import(self.store,path)
        except Exception as e:
            message(self,str(e) if isinstance(e,ValueError) else '无法读取文件，请检查是否为力练日报，保存并关闭表格后重试。','暂未导入')
            return
        desc=data['day']+'    ·    新增 '+str(data['count'])+' 个工作组。'
        if data['check']:
            desc+='将更新今天的自评。'
        if data['partial']:
            desc+='其余组可在「继续跟练」里完成。'
        elif data['count']:
            desc+='将保存为独立的自主训练。' if data['extra'] else '将结束本次训练并保存记录。'
        if confirm(self,'确认导入今日数据？',desc,'导入'):
            try:
                daily.commit(self.store,data)
            except ValueError as e:
                message(self,str(e))
                return
            self.recovery() if data['check'] else self.home() if data['partial'] else self.history()

    def setup(self, goal=None):
        if self.store.active:
            message(self,'请先完成或结束当前训练，再更新计划。')
            return
        self.draft=eng.deepcopy(self.store.profile)
        self.draft.setdefault('one_rm',{})
        if self.draft['start'] < date.today().isoformat():
            self.draft['start']=date.today().isoformat()
        if goal:
            self.draft['goal']=goal
        self.step(0)

    def step(self,i):
        p=self.draft
        ispower=p['goal']==POWER
        body=self.show_page('训练资料','训练资料',button('返回首页',self.home,'quiet','back',36),920)
        names=['目标','基础','日程','工作重量' if ispower else '分化','最后核对']
        progress=row(gap=7)
        for j,label in enumerate(names):
            b=button(f'{j+1}   {label}',lambda j=j:self.step(j), 'dark' if i==j else ('lime' if j<i else 'soft'),height=39)
            b.setEnabled(j<=i)
            add(progress,(b,1))
        add(body,progress)
        panel=card(gap=17,pad=25)
        def chips(key,values,multi=False,idx=False,per=6):
            holder=column(gap=7)
            group=QButtonGroup(holder)
            group.setExclusive(not multi)
            for pos,v in enumerate(values):
                if pos%per==0:
                    line=row(gap=7)
                    add(holder,line)
                val=pos if idx else v
                b=button(str(v),kind='chip',height=38)
                if key=='step':
                    b.setMinimumWidth(68)
                b.setCheckable(True)
                b.setChecked(val in p[key] if multi else val==p[key])
                group.addButton(b)
                def change(on,val=val):
                    if multi:
                        if on and val not in p[key]:
                            p[key].append(val)
                        if not on and val in p[key]:
                            p[key].remove(val)
                    elif on:
                        p[key]=val
                        if key=='goal':
                            self.step(0)
                b.toggled.connect(change)
                add(line,b)
                if pos%per==per-1 or pos==len(values)-1:
                    add(line,'*')
            return holder
        def group(label,w):
            add(panel,column(txt(label,16,INK,True),w))
        validate=lambda:None
        if i==0:
            group('想练什么？',chips('goal',[POWER]+GOALS[:3]))
            if ispower:
                add(panel,column(txt('力量举四周周期',20,GREEN,True),
                      txt('按深蹲、卧推、硬拉各自的单次极限重量（1RM）安排工作重量，逐组记录重量与 RPE。每天自评后，可比较训练与休息两种疲劳走势。',15,GREEN,wrap=True),
                      row(*[badge(f'{k+1}   {name}','white') for k,name in enumerate(power.PHASES)],'*'),
                      pad=22,bg='#eef5e7'))
                add(panel,txt('请确认有适合三项训练的器械和保护条件。可填写已知或估算的极限重量，无需现场测试。',14,GRAY,wrap=True))
            else:
                group('训练侧重',chips('focus',FOCUS))
                add(panel,txt('按训练日和可用器材安排 4 周计划。稍后可以选择推荐分化或自己选练法。',14,GRAY,wrap=True))
        elif i==1:
            edits,inputs=max_inputs(p)
            group('单次极限重量  ·  1RM',inputs)
            if p.get('tm') and not p['one_rm']:
                add(panel,txt(max_line(p)+'。旧值仅供参考，请按实际 1RM 填写。',13,GREEN,wrap=True))
            h=field(p['height'],width=110)
            weight=field(f"{p['weight']:g}",width=110)
            add(panel,row(txt('身高'),h,txt('cm',14,GRAY),15,txt('体重'),weight,txt('kg',14,GRAY),'*'))
            group('可用器材  ·  多选',chips('gear',GEAR,True,per=7))
            group('长期避开的动作  ·  可不选',chips('avoid',LIMITS,True))
            def validate():
                maxima=power.parse_maxima({m:x.text() for m,x in edits.items()},ispower)
                try:
                    height,kg=int(h.text()),float(weight.text())
                    if not (50<=height<=280 and 15<=kg<=600):
                        raise ValueError
                except ValueError:
                    raise ValueError('请核对身高和体重。')
                p.update(height=height,weight=kg,one_rm=maxima)
                p.pop('level',None)
                p.pop('tm',None)
                if not p['gear']:
                    raise ValueError('请至少选择一种器材。')
                if ispower and not all(allowed(MOVES[k],p) for k in LIFTS):
                    raise ValueError('力量举计划需要直杆杠铃，并允许深蹲和俯身。请核对器材和动作限制。')
        elif i==2:
            start=QDateEdit(QDate.fromString(p['start'],'yyyy-MM-dd'))
            start.setDisplayFormat('yyyy-MM-dd')
            start.setCalendarPopup(True)
            start.setMinimumDate(QDate.currentDate())
            start.dateChanged.connect(lambda d:p.update(start=d.toString('yyyy-MM-dd')))
            add(panel,row(txt('计划开始日',16,INK,True),start,txt('共 4 周',14,GRAY),'*'))
            group('每周哪些天能练？',chips('days',DAYS,True,True,7))
            group('每次可用时间（分钟）',chips('minutes',[20,30,45,60]))
            add(panel,txt('力量举每周选择 2 至 5 天，建议分散安排。20 或 30 分钟采用短课模板。' if ispower else '尽量将训练日分散安排，给自己留出休息日。',14,GRAY,wrap=True))
            def validate():
                if not p['days'] or (ispower and len(p['days']) not in power.SCHEMES):
                    raise ValueError('请核对每周训练日数量。')
        elif i==3 and ispower:
            add(panel,txt('四周主项工作重量',20,INK,True),txt(max_line(p),14,GREEN,True))
            group('最小总重量增量（kg）',chips('step',[0.5,1,1.25,2.5,5]))
            table=column(gap=10)
            def weights():
                clear(table)
                def line(values,head=False):
                    return row(*[(txt(v,14,GREEN if head else INK,head,align=CENTER),1) for v in values],
                               pad=8,bg='#eff5ea' if head else None,radius=8)
                add(table,line(['周次','占 1RM']+[power.NAMES[m]+' (kg)' for m in LIFTS],True))
                for j,(primary,_) in enumerate(power.WAVES):
                    pct=primary[2]
                    loads=[power.round_load(p['one_rm'][m]*pct/100,p['step']) for m in LIFTS]
                    add(table,line([f'第 {j+1} 周',f'{pct:g}%']+[f'{v:g}' for v in loads]))
            weights()
            for b in panel.findChildren(QPushButton):
                b.clicked.connect(weights)
            add(panel,table,txt('以上为主项参考重量，按装片增量取整。次项使用单独的百分比，完整安排可在下一步核对。',14,GRAY,wrap=True))
        elif i==3:
            group('选择练法',chips('split',SPLITS))
            add(panel,txt('推荐规则为每周 1 至 3 天练全身，4 天上下肢轮换，5 天以上推拉腿轮换。按可用器材和需避开的动作筛选。',15,GRAY,wrap=True))
        else:
            preview=eng.make_plan(p)
            self.preview=preview
            add(body,self.plan_header(preview,True))
            add(panel,row(txt('核对你的安排',18,INK,True),'*',txt('仅保存在本机',13,GRAY)))
            detail=[p['goal']+('' if ispower else '  ·  '+p['focus']),
                    (max_line(p)+'\n' if max_line(p) else '')+f"{p['height']} cm    {p['weight']:g} kg    "+'、'.join(p['gear'])+('    避开 '+'、'.join(p['avoid']) if p['avoid'] else ''),
                    f"每周 {len(p['days'])} 练    "+'、'.join(DAYS[d] for d in sorted(p['days']))+f"    每次 {p['minutes']} 分钟",
                    f"按 1RM 比例排课，最小总重量增量 {p['step']:g} kg" if ispower else p['split']]
            for j,line in enumerate(detail):
                add(panel,row(txt(names[j],14,GRAY),(txt(line,14,INK,True,True),1),button('修改',lambda j=j:self.step(j),'link',height=32)))
        def advance():
            try:
                validate()
                if i<4:
                    self.step(i+1)
                else:
                    if self.store.plan and not confirm(self,'启用新计划？','当前课表将被替换。已保存的训练记录和恢复记录会保留。','启用'):
                        return
                    self.store.plan=self.preview
                    self.store.save()
                    self.plan_page()
            except ValueError as e:
                message(self,str(e))
        add(body,panel,row(button('上一步',lambda:self.step(i-1)) if i else None,'*',
            button(['下一步','下一步','下一步','预览计划','确认使用计划'][i]+'    →',advance,'dark',height=46)))
        if i==4:
            self.lessons(body,preview,True)

    def plan_header(self,plan,preview=False):
        p=plan['profile']
        done=sum(bool(x['done']) for x in plan['lessons'])
        return column(txt('计划预览  ·  尚未启用' if preview else f"已结束 {done} / {len(plan['lessons'])} 练",13,LIME,True),
              txt(plan['split'],26,'white',True),txt(f"{plan['start']}  至  {plan['end']}     ·     {p['goal']}     ·     每周 {len(p['days'])} 练",14,'#dae6dc'),
              txt(max_line(p),14,'#d7e69a',True) if max_line(p) and not preview else None,
              pad=23,bg=GREEN,radius=19)

    def plan_page(self):
        p=self.store.plan
        actions=row(button('更新极限重量',self.update_maxima,'dark','bar',38) if p and not self.store.active else None,
                    button('修改训练资料',self.setup,'soft','edit',38))
        body=self.show_page('训练计划','训练计划',actions)
        if not p:
            add(body,card(txt('安排第一周',22,GREEN,True),txt('选择训练目标、日程和可用器材，生成四周安排。',15,GRAY),
                          row(button('制定力量举计划',lambda:self.setup(POWER),'dark'),button('常规训练',self.setup),'*')))
            return
        add(body,self.plan_header(p))
        self.lessons(body,p)

    def update_maxima(self):
        plan=self.store.plan
        profile=plan['profile']
        d=popup(self,'更新单次极限重量（1RM）',665)
        edits,inputs=max_inputs(profile)
        if max_line(profile):
            add(d,txt(max_line(profile),14,GREEN,True,True))
        add(d,card(inputs,pad=18))
        power_plan=profile['goal']==POWER
        description=('工作重量按新的 1RM 和原课表百分比重新计算。已结束的课次与手动指定的重量保留原值。'
                     if power_plan else '新数值用于以后记录的三项负荷估算。现有常规训练的安排不变。')
        add(d,txt(description,14,GRAY,wrap=True))
        def save():
            try:
                revised=power.revise_maxima(plan,{m:x.text() for m,x in edits.items()})
            except ValueError as e:
                message(d,str(e))
                return
            if power_plan:
                changes=[]
                for a,b in zip(plan['lessons'],revised['lessons']):
                    if a['done']:
                        continue
                    for old,new in zip(a['items'],b['items']):
                        if old.get('kg')!=new.get('kg'):
                            changes.append(f"{a['date']}   {power.NAMES[old['id']]}   {old['kg']:g} → {new['kg']:g} kg")
                if changes:
                    overview=f'将调整 {len(changes)} 个待练动作的工作重量。\n\n'+'\n'.join(changes[:5])
                    if len(changes)>5:
                        overview+='\n其余调整可在课表查看。'
                    if not confirm(d,'确认更新工作重量？',overview,'确认更新'):
                        return
            self.store.plan=revised
            self.store.save()
            d.accept()
        add(d,row(button('取消',d.reject,'quiet'),'*',button('保存极限重量',save,'dark')))
        if d.exec():
            self.plan_page()

    def lessons(self,body,p,preview=False):
        for w in range(1,5):
            data=[l for l in p['lessons'] if l['week']==w]
            heading=f'第 {w} 周'
            if p['profile']['goal']==POWER:
                heading+='    '+power.PHASES[w-1]
            add(body,row(txt(heading,19,INK,True),'*',txt(f"{sum(eng.total(l['items']) for l in data)} 个工作组",14,GRAY)))
            for l in data:
                if preview:
                    cta=None
                elif l['done']:
                    cta=button('已完成' if l.get('completed') else '已结束',lambda l=l:self.summary(self.store.record(l['done'])),'soft','check',36)
                elif self.store.active and self.store.active['lesson']==l['uid']:
                    cta=button('继续跟练',self.workout,'dark','play',36)
                else:
                    cta=button('开始跟练',lambda l=l:self.begin_lesson(l),'dark','play',36)
                day=date.fromisoformat(l['date'])
                top=row(txt(l['name'],18,INK,True),badge(l['date']+'  '+DAYS[day.weekday()]),
                    badge('已减量') if l.get('reduced') else None,'*',txt(f"{eng.total(l['items'])} 组   ·   约 {eng.estimate(l['items'])} 分钟",13,GRAY),cta)
                if not preview and not l['done'] and not self.store.active and p['profile']['goal']==POWER:
                    top.layout().insertWidget(top.layout().count()-1,button('编辑',lambda l=l:self.edit_lesson(l),'link','edit',36))
                c=card(top,rule(),gap=8,pad=18)
                for t in l['items']:
                    add(c,row(txt(MOVES[t['id']].name,14,GREEN,True),'*',txt(summary_line(t),14,GRAY)))
                add(body,c)

    def edit_lesson(self,lesson):
        plan=self.store.plan
        d=popup(self,'编辑课次  ·  '+lesson['date'],665)
        add(d,txt('按你的力量举安排修改目标，保存后会同步更新负荷预测。重量含杆。',14,GRAY,wrap=True))
        panels=[]
        for t in lesson['items']:
            fields=[field(f'{v:g}') for v in [t['sets'],int(t['reps']),t['kg'],t['rpe']]]
            panels.append(fields)
            add(d,card(txt(MOVES[t['id']].name,16,INK,True),
                row(*[(column(txt(n,13,GRAY),x,gap=4),1) for n,x in zip(['工作组','每组次数','目标 kg','目标 RPE'],fields)]),pad=14,gap=7))
        def save():
            updated=eng.deepcopy(lesson['items'])
            try:
                for t,fields in zip(updated,panels):
                    a,b,c,e=[f.text() for f in fields]
                    sets,reps,kg,rpe=int(a),int(b),float(c),float(e)
                    if not (1<=sets<=12 and 1<=reps<=50 and 0<kg<=9999 and 1<=rpe<=10):
                        raise ValueError
                    if kg!=t['kg']:
                        t['manual_kg']=True
                        t['pct']=round(100*kg/power.basis(plan['profile'])[t['id']],2)
                    t.update(sets=sets,reps=str(reps),kg=kg,rpe=rpe)
            except ValueError:
                message(d,'请输入 1–12 组、1–50 次、正数重量及 1–10 的 RPE。')
                return
            lesson.update(items=updated,reduced=False)
            self.store.save()
            d.accept()
        add(d,row('*',button('取消',d.reject),button('保存课次',save,'dark')))
        if d.exec():
            y=self.area.verticalScrollBar().value()
            self.plan_page()
            QTimer.singleShot(20,lambda:self.area.verticalScrollBar().setValue(y))


def main():
    app=QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName('Lilian')
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    folder=Path(os.environ.get('LILIAN_DATA') or QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    folder.mkdir(parents=True,exist_ok=True)
    lock=QLockFile(str(folder/'lilian.lock'))
    if not lock.tryLock(200):
        QMessageBox.information(None,'力练','当前数据目录已经打开。请切换到正在运行的力练窗口。')
        return
    w=Main(folder/'training.db')
    w.show()
    app.exec()
    lock.unlock()


if __name__=='__main__':
    main()


