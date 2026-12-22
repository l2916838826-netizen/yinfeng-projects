"""力量举模板和恢复情景演算。无生理测量功能，系数是可读的产品假设。"""
from datetime import date, timedelta, datetime
from copy import deepcopy
from statistics import median
from uuid import uuid4
from catalog import MOVES, LIFTS, POWER, allowed

PHASES = ['基础量', '渐进', '重训', '减量']
# 每周主项、次项分别使用 (工作组, 次数, 极限重量百分比, 目标RPE)
WAVES = [
    ((4, 5, 72.5, 7), (3, 5, 65, 6)),
    ((4, 4, 77.5, 7.5), (3, 4, 70, 6.5)),
    ((3, 3, 85, 8), (3, 3, 72.5, 7)),
    ((2, 4, 60, 6), (2, 4, 55, 5)),
]
SCHEMES = {
    2: [('back', 'bench'), ('dead', 'bench')],
    3: [('back', 'bench'), ('bench', 'dead'), ('dead', 'back')],
    4: [('back', 'bench'), ('bench',), ('dead', 'back'), ('bench', 'dead')],
    5: [('back',), ('bench',), ('dead',), ('back', 'bench'), ('bench', 'dead')]
}
NAMES = dict(back='深蹲', bench='卧推', dead='硬拉')
TASKS = ['给今晚留足睡眠时间', '记录饮食与补水情况', '核对训练量，按状态安排休息', '训练前复查疲劳和不适']


def round_load(kg, step):
    return max(step, round(int(kg / step + 0.5) * step, 2))


def basis(profile):
    """已有 TM 计划只读沿用旧基准，直到用户明确录入 1RM。"""
    return profile.get('one_rm') or profile.get('tm', {})


def parse_maxima(raw, required=True):
    values = {}
    for mid in LIFTS:
        v = raw.get(mid)
        if v is None or str(v).strip() == '':
            if required:
                raise ValueError(f'请填写{NAMES[mid]}的单次极限重量（1RM）。')
            continue
        try:
            kg = float(v)
            if not 1 <= kg <= 1000:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError(f'{NAMES[mid]}的极限重量应在 1 至 1000 kg 之间，可输入小数。') from None
        values[mid] = kg
    return values


def profile_with_maxima(profile, raw):
    new = deepcopy(profile)
    new['one_rm'] = parse_maxima(raw, profile['goal'] == POWER)
    new.pop('level', None)
    new.pop('tm', None)
    return new


def revise_maxima(plan, raw):
    """在副本上调整尚未结束课次。已手动指定的公斤数不跟随百分比移动。"""
    changed = deepcopy(plan)
    p = profile_with_maxima(plan['profile'], raw)
    changed['profile'] = p
    for lesson in changed['lessons']:
        if lesson['done']:
            continue
        for t in lesson['items']:
            if t['id'] not in LIFTS or 'kg' not in t:
                continue
            rm = p['one_rm'][t['id']]
            if t.get('manual_kg'):
                t['pct'] = round(100 * t['kg'] / rm, 2)
            else:
                t['kg'] = round_load(rm * t['pct'] / 100, p['step'])
            t['basis'] = '1RM'
    return changed


def power_plan(p):
    p = profile_with_maxima(p, p.get('one_rm',{}))
    if len(p['days']) not in SCHEMES:
        raise ValueError('力量举模板每周需选择 2 至 5 个训练日。')
    if any(not allowed(MOVES[mid], p) for mid in LIFTS):
        raise ValueError('力量举模板需要直杆杠铃并允许深蹲与俯身。请核对资料或选用常规训练。')
    start = date.fromisoformat(p['start'])
    scheme = SCHEMES[len(p['days'])]
    lessons = []
    for day in range(28):
        d = start + timedelta(days=day)
        if d.weekday() not in p['days']:
            continue
        w = day // 7
        lifts = scheme[len(lessons) % len(scheme)]
        items = []
        for j, mid in enumerate(lifts):
            sets, count, pct, rpe = WAVES[w][j]
            if p['minutes'] <= 30:
                sets = min(sets, 2)
            if len(scheme) == 2 and mid == 'bench' and len(lessons) % 2:
                _, count, pct, rpe = WAVES[w][0]
            kg = round_load(p['one_rm'][mid] * pct / 100, p['step'])
            items.append(dict(id=mid, sets=sets, reps=str(count), rest=180 if j == 0 else 120,
                              pct=pct, kg=kg, rpe=rpe, basis="1RM"))
        name = ' + '.join(NAMES[x] for x in lifts)
        lessons.append(dict(date=d.isoformat(), week=w+1, uid=uuid4().hex, name=name, items=items,
                            focus=PHASES[w], done=None))
    return dict(profile=deepcopy(p), split='力量举四周周期', lessons=lessons, start=p['start'],
                end=(start + timedelta(days=27)).isoformat())


def work(mid, reps, kg, rpe, p):
    """每个工作组的相对负荷单位。RPE 和相对重量对压力的作用只用于场景比较。"""
    reference = basis(p).get(mid, 0)
    rel = min(1.3, kg / reference) if reference and kg is not None else None
    strain = (0.65 + 0.35 * min(12, reps) / 5) * (0.45 + 0.55 * (rpe / 7) ** 2)
    return strain * (0.65 + 0.35 * (rel / 0.75) ** 3 if rel is not None else 0.65)


def expected(lesson, p):
    return sum(t['sets'] * work(t['id'], int(t['reps'].split('–')[0]), t.get('kg'),
                                t.get('rpe', 7), p) for t in lesson['items'])


def actual(record):
    by = {mid: 0.0 for mid in LIFTS + ('other',)}
    for t in record['items']:
        for e in t['logs']:
            mid = e['id']
            by[mid if mid in LIFTS else 'other'] += work(mid, e['reps'], e['kg'],
                e.get('rpe') or t.get('rpe', 7), record['profile'])
    return by


def forecast(today, days, records, plan, active=None):
    """输出今天和未来三天的日末估计，分别模拟停练和按计划训练。"""
    key = today.isoformat()
    row = days.get(key, {})
    check = row.get('check')
    recent, missing, loads = 0, 0, {m: 0.0 for m in LIFTS + ('other',)}
    hard = {m: 0 for m in LIFTS}
    missing_max = 0
    for r in records + ([active] if active else []):
        ago = (today - datetime.fromtimestamp(r['end'] or r['start']).date()).days
        if 0 <= ago <= 6:
            for t in r['items']:
                for e in t['logs']:
                    if e['id'] in LIFTS:
                        if not basis(r['profile']).get(e['id']):
                            missing_max += 1
                        if t.get('rpe') and not e['swap'] and e.get('rpe') and e['rpe'] >= t['rpe'] + 1:
                            hard[e['id']] += 1
            values = actual(r)
            for m, value in values.items():
                loads[m] += value
            recent += sum(values.values()) * (0.55 ** ago)
            missing += sum(not e.get('rpe') for t in r['items'] for e in t['logs'])
    out = dict(hard=hard, missing_max=missing_max, loads=loads, recent=recent, missing=missing, check=check, points=[])
    if not check or check['unwell']:
        return out
    # 相对本人设定的睡眠需求，专注困难和精神疲劳权重较高
    deficit = max(0, check['need'] - check['sleep'])
    factors = {'精神疲劳': check['mental'] * 2.5, '专注困难': check['focus'] * 1.5,
               '压力': check['stress'] * 1.2, '肌肉酸痛': check['sore'] * 0.8,
               '睡眠缺口': min(15, deficit * 4), '近期训练': min(25, recent * 2.4)}
    base = sum(factors.values()) - factors['近期训练']
    out['factors'] = factors
    planned = 0
    for offset in range(4):
        day = (today + timedelta(days=offset)).isoformat()
        lessons = [l for l in (plan or {}).get('lessons', []) if l['date'] == day
                   and not l['done'] and (not active or l['uid'] != active['lesson'])]
        planned = planned * 0.55 + sum(expected(l, plan['profile']) for l in lessons)
        subj = base * (0.72 ** offset)
        residual = recent * (0.55 ** offset)
        out['points'].append(dict(day=day, rest=round(subj + min(25, residual * 2.4)),
                                  plan=round(subj + min(25, (residual + planned) * 2.4)),
                                  name='、'.join(l['name'] for l in lessons) or '休息'))
    history = [days.get((today-timedelta(days=i)).isoformat(), {}).get('score') for i in range(1, 15)]
    history = [n for n in history if n is not None]
    out['baseline'] = round(median(history)) if len(history) >= 3 else None
    return out


def status(f):
    if not f['check']:
        return '待自评', '记录今天的睡眠和感受后，再查看预测。'
    if f['check']['unwell']:
        return '身体不适', '暂停训练，先关注身体状况。如不适持续或加重，请及时就医。'
    value = f['points'][0]['rest']
    if value >= 60 or f['check']['mental'] >= 9:
        return '疲劳偏高', '优先考虑休息，明天重新自评。可预览顺延课表。'
    if value >= 35 or (f['baseline'] is not None and value - f['baseline'] >= 12):
        return '留意恢复', '可预览减量方案。训练中如感到不适，请停止。'
    if f['points'][0]['plan'] >= 35:
        return '留意今日负荷', '按课表训练后的疲劳估值可能升高。可比较原计划和减量后的走势。'
    return '疲劳较低', '结合热身表现复查状态，按实际感受决定是否训练。'


def modify(plan, mode, today):
    """返回预览副本；已结束的课次不变。"""
    clone = deepcopy(plan)
    todo = [l for l in clone['lessons'] if not l['done']]
    if not todo:
        raise ValueError('没有待调整的课次。')
    first = todo[0]
    if mode == 'delay':
        days = max(1, (today - date.fromisoformat(first['date'])).days + 1)
        for l in todo:
            l['date'] = (date.fromisoformat(l['date']) + timedelta(days=days)).isoformat()
        clone['end'] = max(clone['end'], todo[-1]['date'])
    else:
        if first.get('reduced'):
            raise ValueError('下一练已经减量。')
        for t in first['items']:
            t['sets'] = max(1, t['sets'] - 1)
            if 'kg' in t:
                t['pct'] = round(t['pct'] * 0.95, 2)
                t['kg'] = min(t['kg'], round_load(basis(clone['profile'])[t['id']] * t['pct'] / 100,
                                                  clone['profile']['step']))
                t['rpe'] = max(4, t['rpe'] - 1)
        if first['items'] == next(l for l in plan['lessons'] if not l['done'])['items']:
            raise ValueError('下一练已是最低组数，可选择顺延。')
        first['reduced'] = True
    return clone

