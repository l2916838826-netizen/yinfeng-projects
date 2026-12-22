"""动作库、跟练、现场替换、训练总结。"""
import time
from datetime import datetime
from PySide6.QtWidgets import QButtonGroup, QCheckBox
from widgets import *
from catalog import *
import engine as eng
from motions import diagram, poses
from power import status as eng_status


def clock(t):
    return datetime.fromtimestamp(t).strftime('%H:%M')


def duration(seconds):
    t=max(0,int(seconds))
    return f'{t//60:02d}:{t%60:02d}'


def banner(m):
    file=ASSETS/(m.code+'.jpg')
    if file.exists():
        p=QPixmap(str(file)).scaled(120,112,Qt.KeepAspectRatio,Qt.SmoothTransformation)
        p.setDevicePixelRatio(2)
    else:
        p=diagram(m.id,False,57)
    return row(pixlabel(p),column(txt(m.name,18,INK,True),txt(f'{m.code}   {m.device}',13,GRAY),gap=4),'*',badge(m.group))


def pill_line(values, current, callback):
    w=row(gap=6)
    g=QButtonGroup(w)
    for v in values:
        b=button(v,lambda v=v:callback(v),'chip',height=36)
        b.setCheckable(True)
        b.setChecked(v==current)
        g.addButton(b)
        add(w,b)
    return add(w,'*')


class TrainingUI:
    def library(self):
        body=self.show_page('动作与器械','动作与器械',txt(f'{len(MOVES)} 个动作',14,GRAY))
        search=field('','搜索动作、部位、器械名称或编号')
        result=column(gap=12)
        choices=['全部','全部']
        def filter_by(k,v):
            choices[k]=v
            render()
        add(body,card(search,
            pill_line(['全部']+GROUPS,'全部',lambda v:filter_by(0,v)),
            pill_line(['全部']+GEAR,'全部',lambda v:filter_by(1,v)),gap=10,pad=16),result)
        def render():
            clear(result)
            count=0
            for m in MOVES.values():
                if choices[0] not in ('全部',m.group) or choices[1] not in ('全部',m.gear):
                    continue
                if search.text().strip().lower() not in (m.name+m.group+m.device+m.code+m.gear).lower():
                    continue
                if count%2==0:
                    line=row(gap=12)
                    add(result,line)
                details=column(txt(m.name,17,INK,True),txt(m.device,12,GRAY),
                         row(badge(m.group),button('查看动作',lambda m=m:self.detail(m,quick=True),'link','go',34),'*',gap=5),gap=6)
                add(line,(row(pixlabel(diagram(m.id,True,105)),(details,1),pad=14,gap=13,bg='white',edge=True),1))
                count+=1
            if count%2:
                add(line,(QWidget(),1))
            if not count:
                add(result,txt('没有匹配的动作，试试其他条件。',15,GRAY))
        search.textChanged.connect(render)
        render()

    def detail(self,m,quick=False,swap=None,parent=None):
        d=popup(parent or self,m.name,595,648)
        panel=card(banner(m),poses(m.id,148),txt(m.cue,15,INK,True,True),rule(),
                   txt('调节与所需器材',14,GREEN,True),txt(m.setup,14,GRAY,wrap=True),
                   txt('要领与注意事项',14,GREEN,True),txt(m.note,14,GRAY,wrap=True),gap=10,pad=16)
        add(d,(scroll(column(panel)),1))
        f=None
        if quick:
            if not self.store.plan and m.id in LIFTS:
                f=button('制定力量举计划',d.accept,'dark')
            elif allowed(m,self.store.profile):
                f=button('单项跟练  ·  3 组',d.accept,'dark')
            else:
                add(d,txt('此动作不符合当前训练资料中的器材或动作限制。',13,RED,wrap=True))
        elif swap:
            add(d,txt('仅替换未完成的组。替代组计入训练量，不计为原专项达标。',13,GRAY,wrap=True))
            f=button('确认替换',d.accept,'dark')
        add(d,row('*',button('返回',d.reject),f))
        if d.exec():
            if swap:
                swap()
            elif quick:
                if m.id in LIFTS and not self.store.plan:
                    self.setup(POWER)
                else:
                    t=eng.task(m.id,3)
                    if m.id in LIFTS:
                        t.update(reps='5',rest=180)
                    self.begin(m.name,[t])

    def begin_lesson(self,lesson):
        self.begin(lesson['name'],lesson['items'],lesson)

    def begin(self,name,items,lesson=None):
        if self.store.active:
            if confirm(self,'有进行中的训练','继续未结束的跟练，所有已完成组都会保留。','继续跟练'):
                self.workout()
            return
        f=self.forecast()
        state,desc=eng_status(f)
        if state in ('疲劳偏高','身体不适','留意恢复'):
            if confirm(self,state,desc+'\n是否先查看恢复管理？','查看恢复'):
                self.recovery()
                return
            if state=='身体不适' or not confirm(self,'开始跟练？','请根据今天的实际状态决定是否继续。','开始跟练'):
                return
        self.store.start(name,items,lesson)
        self.workout()

    def tick(self):
        if self.page!='跟练' or not self.store.active:
            return
        s=self.store.active
        self.elapsed.setText(duration(time.time()-s['start']))
        seconds=int(s['rest_until']-time.time()+0.99)
        self.rest_box.setVisible(seconds>0)
        self.submit.setEnabled(seconds<=0)
        self.rest_label.setText('组间休息  '+duration(seconds))

    def workout(self):
        s=self.store.active
        if not s:
            self.home()
            return
        ix=s['index']
        t=s['items'][ix]
        m=MOVES[t['current']]
        changed=t['id']!=m.id
        a=eng.stats(s)
        self.elapsed=txt('',16,GREEN,True)
        top=row(symbol('clock',18),self.elapsed,10,button('结束训练',self.end_early,'warn',height=38))
        body=self.show_page('跟练',s['name'],top)
        remaining=eng.left(t)
        reps='8–12' if changed and t['id'] in LIFTS else t['reps']
        left=card(row(badge(f'第 {ix+1} / {len(s["items"])} 项'),txt('替代动作' if changed else '原计划',13,GRAY),'*',
                      badge(f'剩 {remaining} 组')),banner(m),
                  txt(f"{t['sets']} 组 × {reps} 次    ·    组间休息 {t['rest']} 秒",15,GREEN,True),
                  gap=11,pad=20)
        if changed:
            add(left,txt('原计划为'+MOVES[t['id']].name+'。只替换未完成的组。',13,GRAY,wrap=True))
        elif 'kg' in t:
            add(left,txt(f"目标 {t['kg']:g} kg    ·    {t['pct']:g}% {t.get('basis','TM')}    ·    RPE {t['rpe']:g}",16,GREEN,True))
        add(left,poses(m.id,163),txt(m.cue,15,INK,wrap=True),
            button('查看调节、要领和注意事项',lambda:self.detail(m),'soft','info',40))
        right=column(gap=12)
        progress=card(row(txt('本次进度',16,INK,True),'*',txt(f"{a['done']} / {a['total']} 组",15,GREEN,True)),gap=6,pad=16)
        for j,other in enumerate(s['items']):
            button_text='已跳过' if other['skipped'] else f"{len(other['logs'])} / {other['sets']} 组"
            label=txt('  '+MOVES[other['current']].name,14,GREEN if j==ix else GRAY,j==ix)
            add(progress,row(symbol('play' if j==ix else 'check' if not eng.left(other) else 'bar',14,GREEN if j==ix else GRAY),
                  label,'*',txt(button_text,13,GRAY),gap=3,bg='#eef5e7' if j==ix else None,pad=(7,4,7,4),radius=7))
        add(right,progress)
        self.rest_label=txt('组间休息',15,GREEN,True)
        def rest(more):
            s['rest_until']=s['rest_until']+15 if more else 0
            self.store.save()
            self.tick()
        self.rest_box=row(self.rest_label,'*',button('+15 秒',lambda:rest(True),'soft',height=32),
                          button('结束休息',lambda:rest(False),'dark',height=32),pad=10,bg='#e6f3cf')
        bars=row(gap=5)
        for n in range(t['sets']):
            b=box(bg=GREEN if n<len(t['logs']) else '#caed58' if n==len(t['logs']) else '#e7ece4',radius=3)
            b.setFixedHeight(6)
            add(bars,(b,1))
        self.reps=field('',f'目标 {reps} 次')
        last=t['logs'][-1] if t['logs'] and t['logs'][-1]['id']==m.id else {}
        kg=last.get('kg')
        self.kg=field('' if kg is None else f'{kg:g}',('实际 kg' if m.id in LIFTS else '可不填'))
        self.rpe=field('','1–10' if m.id in LIFTS else '选填 1–10')
        grid=row(*[(column(txt(label,12,GRAY),w,gap=6),1) for label,w in
                   [('实际次数',self.reps),(m.load+' kg',self.kg),('实际 RPE',self.rpe)]])
        self.submit=button('完成本组',self.finish_set,'dark','check',46)
        self.error=txt('',13,RED,wrap=True)
        self.error.hide()
        entry=card(self.rest_box,row(txt(f"第 {len(t['logs'])+1} 组",20,INK,True),'*',
                 txt(f"已完成 {len(t['logs'])} 组",13,GRAY)),bars,grid,
                 txt('RPE 10 表示极限，8 表示还能做约 2 次。',12,GRAY),self.error,
                 row((button('重选条件' if changed else '平替器械',self.replace,'soft','swap',46),2),(self.submit,3)),
                 gap=11,pad=16)
        add(right,entry)
        panels=row(gap=16)
        add(panels,(left,11,TOP),(right,10,TOP))
        add(body,panels)
        self.tick()

    def finish_set(self):
        if not self.submit.isEnabled():
            return
        s=self.store.active
        try:
            reps=int(self.reps.text())
            kg=float(self.kg.text()) if self.kg.text().strip() else None
            rpe=float(self.rpe.text()) if self.rpe.text().strip() else None
        except ValueError:
            self.error.setText('请填写整数次数，重量与 RPE 请用数字。')
            self.error.show()
            return
        try:
            done=eng.log_set(s,reps,kg,rpe)
        except ValueError as e:
            self.error.setText(str(e))
            self.error.show()
            return
        self.submit.setEnabled(False)
        if done:
            self.summary(self.store.finish())
        else:
            self.store.save()
            self.workout()

    def end_early(self,reason='提前结束'):
        if confirm(self,'结束本次训练？','已完成的组会保存，剩余组将记为未练。','结束并保存'):
            self.summary(self.store.finish(reason))

    def replace(self):
        s=self.store.active
        t=s['items'][s['index']]
        d=popup(self,'选择替代动作',645,740)
        add(d,txt(f"{MOVES[t['current']].name}    ·    剩 {eng.left(t)} 组    ·    仅本次训练生效",14,GRAY))
        choices=set()
        area=column(gap=12)
        tabs=row()
        add(d,tabs,(scroll(area),1))
        def show(mode):
            clear(area)
            clear(tabs)
            for n,lab in enumerate(['选一台空闲器械','换个动作']):
                add(tabs,(button(lab,lambda n=n:show(n),'dark' if mode==n else 'soft'),1))
            results=column()
            def render():
                clear(results)
                available=eng.candidates(s,None if mode==0 else choices)
                if not available:
                    add(results,txt('请先选择可用器材。' if mode and not choices else '当前条件下没有同部位的替代动作，请更换条件或稍后再练。',14,GRAY,wrap=True))
                for m in available:
                    def pick(m=m):
                        def apply():
                            eng.change(s,m.id)
                            self.store.save()
                            d.accept()
                        self.detail(m,swap=apply,parent=d)
                    label='同类' if not mode else '近似'
                    add(results,card(banner(m),row(badge(f"{label}  ·  {m.gear}  ·  约 {eng.left(t)*1.5:g} 分钟"),'*'),
                       txt(contrast(t['id'],m),14,INK,wrap=True),txt(m.setup,13,GRAY,wrap=True),
                       button('查看动作与所需器材',pick),gap=10,pad=15))
            if not mode:
                parts=row(gap=5)
                def toggle(on,part):
                    if on:
                        s['missing'].append(part)
                    else:
                        s['missing'].remove(part)
                    self.store.save()
                    render()
                for part in PARTS:
                    b=button(part,kind='chip',height=32)
                    b.setCheckable(True)
                    b.setChecked(part in s['missing'])
                    b.toggled.connect(lambda on,part=part:toggle(on,part))
                    add(parts,b)
                add(area,txt('确认替换后，当前器械仅在本次训练中记为占用。',13,GRAY,wrap=True),
                    txt('现场缺少的配件  ·  多选',14,INK,True),parts)
            else:
                group=row(gap=7)
                for v in FREE:
                    b=button(v,kind='chip',height=36)
                    b.setCheckable(True)
                    b.setChecked(v in choices)
                    b.setEnabled(v in s['profile']['gear'])
                    def flip(on,v=v):
                        choices.add(v) if on else choices.discard(v)
                        render()
                    b.toggled.connect(flip)
                    add(group,b)
                add(area,txt('你现在能用什么？  ·  多选',15,INK,True),add(group,'*'),
                    txt('按主训练部位、可用器材和长期限制筛选。',13,GRAY))
            add(area,results)
            render()
        def defer(skip):
            if skip and not confirm(d,'跳过剩余组？','已完成的组会保留。','跳过'):
                return
            todo=eng.pending(s)
            if not skip and not todo:
                d.reject()
                self.home()
                return
            t['skipped']=skip
            d.accept()
            if not todo:
                self.summary(self.store.finish('跳过剩余组'))
            else:
                s['index']=todo[0]
                self.store.save()
        def stop():
            d.reject()
            self.end_early('身体不适')
        add(d,row(button('稍后再练',lambda:defer(False)),button('跳过',lambda:defer(True)),
                  button('身体不适，停止',stop,'warn'),'*',button('取消',d.reject,'quiet')))
        show(0)
        if d.exec() and self.store.active:
            self.workout()

    def history(self):
        body=self.show_page('训练记录','训练记录',button('疲劳与恢复',self.recovery,'soft','pulse',38))
        records=self.store.records()
        if not records:
            add(body,card(txt('还没有训练记录',20,GREEN,True),txt('完成一节跟练后，可以在这里查看每组重量、次数和 RPE。',14,GRAY),
                          row(button('去训练',self.home,'dark'),'*')))
            return
        add(body,row(*[(card(txt(label,14,GRAY),txt(num,25,GREEN,True),gap=6,pad=18),1)
                       for label,num in [('训练次数',len(records)),('累计工作组',sum(eng.stats(x)['done'] for x in records)),
                          ('替代组',sum(eng.stats(x)['alt'] for x in records))]]))
        for r in records:
            a=eng.stats(r)
            add(body,card(row(txt(r['name'],17,INK,True),badge(r['reason'] or '已结束'),
                 badge(r['feedback']['feel']) if r['feedback'] else None,'*',
                 txt(datetime.fromtimestamp(r['start']).strftime('%Y-%m-%d  %H:%M'),14,GRAY),
                 button('查看总结',lambda r=r:self.summary(r),'soft','go',36)),
                 txt(f"{a['done']} / {a['total']} 组    ·    原动作 {a['original']} 组    ·    替代 {a['alt']} 组    ·    未练 {a['missed']} 组",14,GRAY),pad=17))

    def summary(self,r):
        body=self.show_page('训练记录','训练总结',button('全部记录',self.history,'soft','back',36))
        a=eng.stats(r)
        status='已完成' if not a['missed'] else '已结束'
        metrics=row(*[(column(txt(v,28,LIME,True),txt(k,13,'#e5eee7'),gap=3),1)
          for k,v in [('工作组',f"{a['done']} / {a['total']}"),('完成动作',a['complete']),('替代组',a['alt']),('未练组',a['missed'])]])
        time_line=datetime.fromtimestamp(r['start']).strftime('%Y-%m-%d   %H:%M')+' 至 '+clock(r['end'])+'    ·    起止间隔 '+duration(r['end']-r['start'])
        if r.get('excel'):
            time_line=datetime.fromtimestamp(r['end']).strftime('%Y-%m-%d')+'    ·    含 Excel 填报'
        add(body,column(row(txt(r['name']+'   ·   '+status,23,'white',True),'*',txt(time_line,13,'#d7e7db')),
                      metrics,txt(f"原动作 {a['original']} 组    ·    替代组计入训练量，不计为原专项达标。",13,'#d7e7db'),bg=GREEN,pad=22,radius=18))
        if r['reason']=='身体不适':
            add(body,txt('本次因身体不适停止。请暂停训练，先关注身体状况。',15,RED,True))
        fb=r['feedback']
        if fb:
            add(body,card(row(txt('训练感受  ·  '+fb['feel'],17,INK,True),badge('已确认调整' if fb['applied'] else '已保存反馈'),'*'),
                          txt(fb['detail'] if fb['applied'] else '未调整训练计划。',14,GRAY,wrap=True)))
        else:
            feedback=column()
            selected=['']
            def pick(v):
                selected[0]=v
                clear(feedback)
            def preview():
                if not selected[0]:
                    message(self,'请先选择本次训练感受。')
                    return
                suggestion=eng.advice(r,self.store.plan,selected[0])
                clear(feedback)
                def save(apply):
                    try:
                        self.store.confirm(r,suggestion,apply)
                        self.summary(r)
                    except ValueError as e:
                        message(self,str(e))
                add(feedback,rule(),txt(suggestion['message'],17,GREEN,True),txt(suggestion['detail'],14,GRAY,wrap=True),
                    row(button('保存反馈并确认调整',lambda:save(True),'dark') if suggestion['uid'] else None,
                    button('只保存反馈，不改计划',lambda:save(False)),'*'))
            add(body,card(txt('这次练起来怎么样？',18,INK,True),
                row((pill_line(['轻松','合适','偏难','不适'],'',pick),1),button('预览下次建议',preview,'dark')),feedback,gap=10,pad=18))
        nxt=eng.next_lesson(self.store.plan)
        add(body,row(txt('下一练',17,INK,True),txt(f"{nxt['date']}    {nxt['name']}    ·    {eng.total(nxt['items'])} 组" if nxt else '暂无待练课次',14,GRAY),
                  '*',button('查看计划',self.plan_page),button('查看恢复预测',self.recovery,'dark','pulse')))
        details=card(txt('逐组记录',18,INK,True))
        for t in r['items']:
            add(details,rule(),txt(MOVES[t['id']].name,15,GREEN,True))
            for j,e in enumerate(t['logs']):
                kg='未填重量' if e['kg'] is None else f"{e['kg']:g} kg"
                rpe=f"RPE {e['rpe']:g}" if e.get('rpe') else 'RPE 未填'
                add(details,row(txt(f'第 {j+1} 组',14,GRAY),txt(MOVES[e['id']].name),badge('替代') if e['swap'] else None,'*',
                    txt(f"{e['reps']} 次    ·    {kg}    ·    {rpe}     {clock(e['at'])}",14,GRAY)))
            if eng.left(t):
                add(details,txt(f"未练 {eng.left(t)} 组",13,GRAY))
        add(body,details)


