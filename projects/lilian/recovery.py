"""每日自评、图表、恢复安排及课表变更预览。"""
from datetime import date, timedelta
from PySide6.QtWidgets import QSlider, QCheckBox, QDoubleSpinBox
from widgets import *
from catalog import MOVES, LIFTS
import engine as eng
import power


class Trend(QWidget):
    def __init__(self, points):
        super().__init__()
        self.data=points
        self.setMinimumHeight(181)

    def paintEvent(self,e):
        q=QPainter(self)
        q.setRenderHint(QPainter.Antialiasing)
        q.setFont(QFont('Microsoft YaHei UI',9))
        w,h=self.width(),self.height()
        for value in range(0,101,25):
            y=16+(h-51)*(100-value)/100
            q.setPen(QColor('#e4ebe3'))
            q.drawLine(QPointF(30,y),QPointF(w-4,y))
            q.setPen(QColor(GRAY))
            q.drawText(QRectF(0,y-11,25,22),CENTER,str(value))
        for i,point in enumerate(self.data):
            x=34+(w-40)*(i+.5)/4
            for key,offset,color in [('plan',-16,GREEN),('rest',16,'#bddf5f')]:
                height=(h-51)*point[key]/100
                y=h-35-height
                q.setPen(Qt.NoPen)
                q.setBrush(QColor(color))
                q.drawRoundedRect(QRectF(x+offset-13,y,26,max(2,height)),4,4)
                q.setPen(QColor(GREEN))
                q.drawText(QRectF(x+offset-15,y-19,30,18),CENTER,str(point[key]))
            q.drawText(QRectF(x-42,h-28,84,24),CENTER,'今天' if not i else point['day'][5:])
        q.end()


def fmt(t):
    s=f"{t['sets']} × {t['reps']}"
    if 'kg' in t:
        s+=f"   {t['kg']:g} kg   RPE {t['rpe']:g}"
    return s


class RecoveryUI:
    def forecast(self,plan=None):
        return power.forecast(date.today(), self.store.days,self.store.records(),
                              plan if plan is not None else self.store.plan,self.store.active)

    def checkin(self):
        day=date.today().isoformat()
        days=self.store.days
        before=days.get(day,{}).get('check',{})
        last=next((days[k]['check'] for k in sorted(days,reverse=True) if 'check' in days[k]),{})
        d=popup(self,'每日恢复自评',625,644)
        panel=card(row(txt(day,15,GREEN,True),'*',badge('仅保存在本机')),gap=15,pad=19)
        def hours(val):
            x=QDoubleSpinBox()
            x.setRange(0,24)
            x.setDecimals(1)
            x.setSingleStep(.5)
            x.setValue(val)
            x.setSuffix(' 小时')
            return x
        sleep=hours(before.get('sleep',last.get('need',8)))
        need=hours(before.get('need',last.get('need',8)))
        add(panel,row((column(txt('昨晚实际睡眠',14,INK,True),sleep),1),
                      (column(txt('个人睡眠目标',14,INK,True),need),1)),rule(),
            txt('按今天的感受评分，0 表示没有，10 表示非常明显。',14,GRAY,wrap=True))
        widgets={}
        for k,label in [('mental','精神疲劳'),('focus','专注困难'),('stress','心理压力'),('sore','肌肉酸痛')]:
            x=QSlider(Qt.Horizontal)
            x.setRange(0,10)
            x.setValue(before.get(k,3))
            v=txt(f'{x.value()} / 10',14,GREEN,True)
            v.setFixedWidth(54)
            x.valueChanged.connect(lambda n,v=v:v.setText(f'{n} / 10'))
            widgets[k]=x
            add(panel,row(txt(label,15,INK,True),(x,1),v,gap=18))
        unwell=QCheckBox('今天身体不适，暂停训练与预测')
        unwell.setChecked(before.get('unwell',False))
        note=field(before.get('note',''),'恢复备注（可选）')
        note.setMaxLength(180)
        add(panel,unwell,note)
        add(d,(scroll(column(panel)),1))
        def save():
            if need.value()<=0:
                message(d,'请填写大于 0 的睡眠目标。')
                return
            entry=days.setdefault(day,{})
            entry['check']=dict(sleep=sleep.value(),need=need.value(),note=note.text(),
                                unwell=unwell.isChecked(),**{k:x.value() for k,x in widgets.items()})
            points=self.forecast()['points']
            entry['score']=points[0]['rest'] if points else None
            self.store.save()
            d.accept()
        add(d,row(button('取消',d.reject,'quiet'),'*',button('保存并查看预测',save,'dark')))
        if d.exec():
            self.recovery()

    def recovery(self):
        day=date.today().isoformat()
        f=self.forecast()
        check=f['check']
        state,desc=power.status(f)
        p=f['points']
        body=self.show_page('疲劳与恢复','疲劳与恢复',
              row(button('估算说明',self.method,'link','info',38),button('更新今日自评' if check else '记录今日状态',self.checkin,'dark','edit',40)))
        score=f"{p[0]['rest']} / 100" if p else '—'
        banner=column(txt('神经疲劳预测   /   今日参考指数',14,LIME,True),
            row(txt(score,33,'white',True),badge(state,LIME,GREEN),'*'),txt(desc,15,'white',wrap=True),
            txt('仅估算主观疲劳与训练压力，不测量中枢神经功能。分数越高表示估算疲劳越高。',13,'#cbded1',wrap=True),
            gap=8,pad=22,bg=GREEN,radius=18)
        add(body,banner)
        if p:
            trend=card(row(txt('未来三天',18,INK,True),'*',badge('按课表',GREEN,'white'),badge('持续休息','#c9eb77')),
                      Trend(p),txt('柱高为当日结束时的情景估值。两种情景均假设之后睡眠达标，无新增压力。',13,GRAY,wrap=True),gap=8,pad=18)
            factors=card(row(txt('今日影响因素',18,INK,True),'*',txt('贡献分',12,GRAY)),gap=9,pad=18)
            for label,n in sorted(f['factors'].items(),key=lambda kv:-kv[1]):
                l=txt(label,13,GRAY)
                l.setFixedWidth(65)
                bar=box(bg='#71986c',radius=4)
                bar.setFixedSize(max(2,round(n*6)),8)
                add(factors,row(l,bar,'*',txt(f'{n:.1f}',14,GREEN,True)))
            add(factors,rule(),txt('近 14 天自评中位数    '+(str(f['baseline']) if f['baseline'] is not None else '需至少 3 天历史'),13,GRAY))
            add(body,row((trend,6),(factors,4),gap=16))
            sessions=row(gap=8)
            for point in p:
                add(sessions,(column(txt(point['day'][5:],12,GRAY),txt(point['name'],14,GREEN,True,True),gap=5,bg='#e9efe4',pad=13),1))
            add(body,sessions)
        elif not check:
            add(body,card(txt('先记录今天的感受',18,INK,True),
               txt('输入睡眠时长、精神疲劳、专注困难、压力与酸痛程度。结合已完成的组和接下来的课表，比较继续训练与休息的走势。',14,GRAY,wrap=True),
               row(button('开始自评',self.checkin,'dark'),'*')))
        hard=[f"{power.NAMES[m]} {n} 组" for m,n in f['hard'].items() if n]
        if hard:
            add(body,row(symbol('pulse',21), (txt('近 7 天实际 RPE 高于目标至少 1 分的组数为'+'、'.join(hard)+'。核对对应动作的重量和恢复情况。',14,GREEN,True,True),1),bg='#e8efd7',pad=15))
        if self.store.active:
            add(body,txt('本次训练尚未结束，已记录的组已纳入估算。结束后可调整课表。',14,GREEN,wrap=True))
        elif eng.next_lesson(self.store.plan):
            lesson=eng.next_lesson(self.store.plan)
            controls=row(button('预览减量',lambda:self.adjust('reduce'),'soft') if not lesson.get('reduced') else badge('下一练已减量'),
                         button('预览顺延',lambda:self.adjust('delay'),'dark','cal'))
            add(body,card(row(txt('安排恢复',18,INK,True),'*',controls),
                txt(f"下一练    {lesson['date']}    ·    {lesson['name']}    ·    {eng.total(lesson['items'])} 组",15,GREEN,True),
                txt('减量仅改下一练。顺延保留课间间隔，已结束课次不会变动。',13,GRAY,wrap=True),gap=9))
        elif not self.store.plan:
            add(body,row(txt('启用力量举计划后，可以预览减量和顺延安排。',14,GRAY),'*',button('制定力量举计划',lambda:self.setup('力量举'))))
        completed=self.store.days.get(day,{}).get('tasks',[])
        count=badge(f'{len(completed)} / 4')
        tasks=card(row(txt('今日恢复清单',17,INK,True),'*',count),gap=5,pad=18)
        def mark(i,checked):
            saved=self.store.days.setdefault(day,{}).setdefault('tasks',[])
            if checked:
                saved.append(i)
            elif i in saved:
                saved.remove(i)
            self.store.save()
            count.setText(f'{len(saved)} / 4')
        for i,label in enumerate(power.TASKS):
            cb=QCheckBox(label)
            cb.setChecked(i in completed)
            cb.toggled.connect(lambda checked,i=i:mark(i,checked))
            add(tasks,cb)
        volume=card(row(txt('近 7 天训练负荷',17,INK,True),'*',txt('相对单位',12,GRAY)),gap=9,pad=18)
        for k,value in f['loads'].items():
            add(volume,row(txt(power.NAMES.get(k,'辅助动作'),14,GRAY),'*',txt(f'{value:.1f}',15,GREEN,True)))
        add(volume,txt(f"{f['missing']} 组未填 RPE，使用目标值或默认值 7。" if f['missing'] else '按实际重量、次数及 RPE 逐组累计。',12,GRAY,wrap=True))
        if f['missing_max']:
            add(volume,txt(f"{f['missing_max']} 组三项缺少极限重量基准，仅按辅助动作估算。",12,GRAY,wrap=True))
        add(body,row((tasks,1),(volume,1),gap=16))
        if self.store.days:
            hist=card(txt('恢复记录',18,INK,True))
            for k in sorted(self.store.days,reverse=True):
                entry=self.store.days[k]
                c=entry.get('check')
                if not c:
                    continue
                score=entry.get('score')
                add(hist,rule(),row(txt(k,14,INK,True),badge(f'自评时 {score}' if score is not None else '身体不适'),'*',
                  txt(f"睡眠 {c['sleep']:g} h    精神疲劳 {c['mental']}    专注困难 {c['focus']}    压力 {c['stress']}    酸痛 {c['sore']}",13,GRAY)))
                if c.get('note'):
                    add(hist,txt(c['note'],14,GRAY,wrap=True))
            add(body,hist)

    def adjust(self,mode):
        plan=self.store.plan
        try:
            preview=power.modify(plan,mode,date.today())
        except ValueError as e:
            message(self,str(e))
            return
        delay=mode=='delay'
        d=popup(self,'顺延未完成课次' if delay else '下一练减量',700,615)
        content=column(gap=12)
        before=eng.next_lesson(plan)
        after=eng.next_lesson(preview)
        add(content,txt('下一练及其后的待练课次一起后移，可能改变原训练星期。' if delay else
            '各动作少 1 组，至少保留 1 组。力量举目标重量下调约 5% 并取整，目标 RPE 降 1。只调整下一练。',14,GRAY,wrap=True))
        f1=self.forecast()['points']
        f2=self.forecast(preview)['points']
        if f1:
            add(content,card(txt('按课表训练的疲劳估值  ·  调整前 → 调整后',15,INK,True),
                row(*[(column(txt(a['day'][5:],13,GRAY),txt(f"{a['plan']}  →  {b['plan']}",16,GREEN,True)),1) for a,b in zip(f1,f2)]),pad=16))
        if delay:
            for a,b in zip(plan['lessons'],preview['lessons']):
                if not a['done']:
                    add(content,row(txt(a['name'],14,INK,True),'*',txt(a['date']+'     →     '+b['date'],14,GREEN),bg='white',pad=13))
        else:
            for a,b in zip(before['items'],after['items']):
                add(content,card(txt(MOVES[a['id']].name,15,INK,True),
                            row(txt(fmt(a),14,GRAY),txt(' → '),txt(fmt(b),14,GREEN,True),'*'),pad=14,gap=8))
        add(d,(scroll(content),1),row(button('保留原计划',d.reject),'*',button('确认顺延' if delay else '确认减量',d.accept,'dark')))
        if d.exec():
            self.store.plan=preview
            self.store.save()
            self.recovery()

    def method(self):
        d=popup(self,'如何理解预测',625,590)
        panel=card(gap=10,pad=18)
        for title,detail in [
          ('这是训练管理参考值','无法通过本程序测出中枢神经疲劳，也不能判断能否安全训练。算法未经临床验证，分值不是概率，不提供医学诊断。'),
          ('自评与近期负荷','精神疲劳、专注困难、压力、酸痛分别最多计 25、15、12、8 分。每少睡 1 小时计 4 分，最多 15 分。近 7 天逐组负荷每天保留 55%，累计最多贡献 25 分。'),
          ('力量举的影响','以深蹲、卧推、硬拉各自的单次极限重量（1RM）为参考，旧记录沿用当时的基准，同时考虑每组实际重量、次数和 RPE。未记录的计划组使用课表目标，辅助动作使用较低的固定权重。'),
          ('按计划或休息','未来三天不新增生活压力，自评部分每天保留 72%。深绿柱加入当日待练课次，浅绿柱不加入新训练。今天已完成的组在两条走势中都计算，在练课次的剩余组不预估。'),
          ('解读与复查','35 和 60 分是应用的提示分界。精神疲劳达 9 分或以上时优先提示休息。比个人中位数高 12 分也会提醒复查。权重、衰减和分界均为自定规则。每日重新自评比远期推算更重要。')]:
            add(panel,txt(title,16,GREEN,True),txt(detail,14,GRAY,wrap=True))
        add(d,(scroll(panel),1),button('知道了',d.accept,'dark'))
        d.exec()

