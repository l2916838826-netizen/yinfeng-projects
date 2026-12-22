"""排课、组记录、反馈规则和本机 SQLite 存储。所有 UI 共用此处的业务逻辑。"""
from copy import deepcopy
from datetime import date, timedelta
import json
import sqlite3
import time
from uuid import uuid4

from power import power_plan
from catalog import POWER, LIFTS, MOVES, GEAR, SPLITS, GOALS, FOCUS, FREE, MACHINE, CABLE, allowed, candidates


def default_profile():
    return dict(one_rm={}, step=2.5, goal=GOALS[0], focus=FOCUS[0], height=175, weight=70.0,
                gear=GEAR.copy(), avoid=[], start=date.today().isoformat(),
                days=[0, 2, 4], minutes=45, split=SPLITS[0])


def routine(p):
    if p['split'] != SPLITS[0]:
        return p['split']
    return SPLITS[2] if len(p['days']) >= 5 else SPLITS[3] if len(p['days']) == 4 else SPLITS[1]


TEMPLATES = {
    SPLITS[1]: [
        ('全身 A', ['press', 'row', 'leg', 'curl', 'bridge', 'shoulder']),
        ('全身 B', ['leg', 'pull', 'press', 'shoulder', 'rope', 'bridge']),
        ('全身 C', ['row', 'leg', 'press', 'bridge', 'curl', 'dip'])],
    SPLITS[2]: [
        ('推', ['press', 'shoulder', 'dip', 'floor', 'rope', 'pushup']),
        ('拉', ['row', 'pull', 'curl', 'bent', 'ccurl', 'dcurl']),
        ('腿', ['leg', 'bridge', 'extend', 'goblet', 'dbridge', 'squat'])],
    SPLITS[3]: [
        ('上肢', ['press', 'row', 'shoulder', 'curl', 'dip', 'pull']),
        ('下肢', ['leg', 'bridge', 'extend', 'goblet', 'dbridge', 'squat'])],
}
QUICK = [('leg', 2), ('press', 2), ('curl', 3)]


def task(mid, sets, goal=GOALS[0]):
    small = MOVES[mid].group in ['肱二头肌', '肱三头肌']
    reps, rest = {GOALS[0]: ('8–12', 45 if small else 75),
                  GOALS[1]: ('6–8', 90), GOALS[2]: ('10–15', 60)}[goal]
    return dict(id=mid, sets=sets, reps=reps, rest=rest)


def estimate(tasks):
    return round(5 + sum(1.2 + t['sets'] * (0.6 + t['rest'] / 60) for t in tasks))


def total(items):
    return sum(x['sets'] for x in items)


def make_plan(p):
    if not p['days'] or not p['gear']:
        raise ValueError('请选择训练日和可用器材。')
    if p['goal'] == POWER:
        return power_plan(p)
    start = date.fromisoformat(p['start'])
    split = routine(p)
    phases = TEMPLATES[split]
    valid = [m for m in MOVES.values() if m.id not in LIFTS and allowed(m, p)]
    lessons = []
    for delta in range(28):
        d = start + timedelta(days=delta)
        if d.weekday() not in p['days']:
            continue
        i = len(lessons)
        name, primary = phases[i % len(phases)]
        targets = primary.copy()
        lower = lambda mid: MOVES[mid].group in ('腿部', '臀部')
        if split == SPLITS[1] and p['focus'] != FOCUS[0]:
            targets.sort(key=lambda mid: lower(mid) != (p['focus'] == FOCUS[2]))
        elif split == SPLITS[2] and (i // 3) % 2:
            targets[:2] = targets[:2][::-1]
        n = {20: 3, 30: 4, 45: 5, 60: 6}[p['minutes']]
        selected = []
        for mid in targets:
            matches = [m.id for m in valid if m.group == MOVES[mid].group and m.id not in selected]
            if matches:
                selected.append(mid if mid in matches else matches[0])
            if len(selected) == n:
                break
        if not selected:
            raise ValueError(f'当前条件下没有可用的「{name}」动作，请修改器械、避开动作或分化。')
        items = []
        for mid in selected:
            count = 2
            if p['focus'] != FOCUS[0] and lower(mid) == (p['focus'] == FOCUS[2]):
                count += 1
            items.append(task(mid, count, p['goal']))
        while estimate(items) > p['minutes'] and any(t['sets'] > 1 for t in items):
            max(reversed(items), key=lambda t: t['sets'])['sets'] -= 1
        if estimate(items) > p['minutes'] and len(items) > 1:
            items.pop()
        first = MOVES[items[0]['id']].group
        lessons.append(dict(uid=uuid4().hex, date=d.isoformat(), name=name, week=delta // 7 + 1,
                            focus=first + '优先', items=items, done=None))
    return dict(profile=deepcopy(p), split=split, start=p['start'],
                end=(start + timedelta(days=27)).isoformat(), lessons=lessons)


def next_lesson(plan):
    return next((x for x in plan['lessons'] if not x['done']), None) if plan else None


def quick_items(p):
    result = []
    for mid, n in QUICK:
        m = MOVES[mid]
        if not allowed(m, p):
            m = next((v for v in MOVES.values() if v.group == m.group and v.id not in LIFTS and allowed(v, p)), None)
        if m:
            result.append(task(m.id, n, GOALS[0] if p['goal'] == POWER else p['goal']))
    return result


def new_session(name, items, profile, lesson=None):
    if not items:
        raise ValueError('没有可跟练的动作。')
    return dict(uid=uuid4().hex, name=name, lesson=lesson and lesson['uid'],
                date=lesson['date'] if lesson else date.today().isoformat(),
                profile=deepcopy(profile), start=time.time(), end=None, reason='',
                index=0, busy=[], missing=[], rest_until=0, feedback=None,
                items=[dict(t, current=t['id'], logs=[], skipped=False) for t in items])


def left(t):
    return t['sets'] - len(t['logs'])


def stats(s):
    logs = [entry for t in s['items'] for entry in t['logs']]
    changed = sum(e['swap'] for e in logs)
    return dict(total=total(s['items']), done=len(logs), alt=changed, original=len(logs)-changed,
                complete=sum(left(t) == 0 for t in s['items']),
                missed=total(s['items']) - len(logs))


def pending(s):
    i = s['index']
    return [j for j in range(i+1, len(s['items'])) if left(s['items'][j]) and not s['items'][j]['skipped']] + [
        j for j in range(i) if left(s['items'][j]) and not s['items'][j]['skipped']]


def change(s, mid):
    t = s['items'][s['index']]
    if s['end'] or not left(t) or MOVES[mid] not in candidates(s) + candidates(s, FREE):
        raise ValueError('这个动作目前不可替换。')
    old = MOVES[t['current']]
    if old.gear in (MACHINE, CABLE) and old.code != MOVES[mid].code and old.code not in s['busy']:
        s['busy'].append(old.code)
    t['current'] = mid


def log_set(s, reps, kg=None, rpe=None, now=None):
    now = time.time() if now is None else now
    t = s['items'][s['index']]
    if s['end'] or left(t) < 1 or t['skipped']:
        raise ValueError('当前动作已结束。')
    if not isinstance(reps, int) or not 1 <= reps <= 999:
        raise ValueError('请填写实际次数（1 至 999 的整数）。')
    if kg is not None and not 0 <= kg <= 9999:
        raise ValueError('请填写有效重量，或留空。')
    if rpe is not None and not 1 <= rpe <= 10:
        raise ValueError('RPE 应在 1 至 10 之间。')
    if t['current'] in LIFTS and (kg is None or kg <= 0 or rpe is None):
        raise ValueError('力量举三项请填写实际重量和 RPE。')
    t['logs'].append(dict(rpe=rpe, id=t['current'], reps=reps, kg=kg, at=now, swap=t['current'] != t['id']))
    if not left(t):
        todo = pending(s)
        if not todo:
            return True
        s['index'] = todo[0]
    s['rest_until'] = now + t['rest']
    return False


def advice(record, plan, feel):
    """只允许改动尚未开始的最近一次同动作。"""
    base = dict(feel=feel, uid=None, message='', detail='', applied=False)
    if record['reason'] == '身体不适':
        base.update(message='本次训练已停止',detail='暂停训练并复查状态。')
        return base
    if (feel == '轻松' and (plan or {}).get('profile', {}).get('goal') == POWER):
        base.update(message='保留当前安排', detail='请在疲劳与恢复页复查状态，力量举不自动加量。')
        return base
    if feel in ('合适', '不适'):
        base['message'] = '保持当前计划' if feel == '合适' else '先暂停训练，记录本次不适'
        base['detail'] = '不调整工作组和休息时间。'
        return base
    delta = 1 if feel == '轻松' else -1
    trained = [t['id'] for t in record['items'] if any(not e['swap'] for e in t['logs'])]
    seen = set()
    for lesson in (plan or {}).get('lessons', []):
        if lesson['done'] or lesson['date'] < record['date']:
            continue
        for t in lesson['items']:
            mid = t['id']
            if mid not in trained or mid in seen:
                continue
            seen.add(mid)
            new = t['sets'] + delta
            if 1 <= new <= 5:
                base.update(uid=lesson['uid'], mid=mid, old=t['sets'], new=new,
                            message='下次' + ('多' if delta > 0 else '少') + '做 1 组',
                            detail=f"{lesson['date']}  ·  {MOVES[mid].name}，工作组从 {t['sets']} 改为 {new} 组。休息不变，其他课次不变。")
                return base
    base.update(message='仅记录本次感受', detail='当前计划没有可调整的后续同动作。')
    return base


class Store:
    """活动计划和未结束的训练保存在快照中，完成时与历史记录同事务提交。"""
    def __init__(self, path):
        self.db = sqlite3.connect(str(path))
        self.db.execute('CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, data TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS history (id TEXT PRIMARY KEY, ended REAL, data TEXT)')
        row = self.db.execute('SELECT data FROM state WHERE id=1').fetchone()
        data = json.loads(row[0]) if row else {}
        self.days = data.get('days', {})
        self.plan = data.get('plan')
        self.active = data.get('active')

    @property
    def profile(self):
        return self.plan['profile'] if self.plan else default_profile()

    def save(self, record=None):
        data = json.dumps(dict(plan=self.plan, active=self.active, days=self.days), ensure_ascii=False)
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO state VALUES (1,?)', (data,))
            if record:
                self.db.execute('INSERT OR REPLACE INTO history VALUES (?,?,?)',
                                (record['uid'], record['end'], json.dumps(record, ensure_ascii=False)))

    def records(self):
        return [json.loads(r[0]) for r in self.db.execute('SELECT data FROM history ORDER BY ended DESC')]

    def record(self, uid):
        return json.loads(self.db.execute('SELECT data FROM history WHERE id=?', (uid,)).fetchone()[0])

    def start(self, name, items, lesson=None):
        if self.active:
            raise ValueError('已有进行中的训练。')
        self.active = new_session(name, items, self.profile, lesson)
        self.save()

    def finish(self, reason=''):
        s = self.active
        s['end'] = time.time()
        s['reason'] = reason
        if self.plan:
            for item in self.plan['lessons']:
                if item['uid'] == s['lesson']:
                    item['done'] = s['uid']
                    item['completed'] = stats(s)['missed'] == 0
        self.active = None
        self.save(s)
        return s

    def confirm(self, record, suggestion, apply):
        if self.record(record['uid'])['feedback']:
            raise ValueError('本次反馈已经保存。')
        fb = deepcopy(suggestion)
        if apply:
            if self.active or not self.plan or fb != advice(record, self.plan, fb['feel']) or not fb['uid']:
                raise ValueError('计划已变化或正在跟练，请结束训练后重新预览。')
            lesson = next(l for l in self.plan['lessons'] if l['uid'] == fb['uid'])
            t = next(x for x in lesson['items'] if x['id'] == fb['mid'])
            t['sets'] = fb['new']
            fb['applied'] = True
        record['feedback'] = fb
        self.save(record)

