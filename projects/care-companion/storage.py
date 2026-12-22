"""One SQLite file per workspace. Timestamps are seconds since the epoch."""
from contextlib import contextmanager
from datetime import date, datetime, timedelta
import json
import sqlite3
import time
from threading import Condition
from uuid import uuid4

from fusion import analyze, number, scenario, timestamp
from motion import motion_event

LIMITS = {'sleep': (1, 1440), 'feed': (1, 2000), 'temp': (25, 45),
          'activity': (1, 1440), 'soothe': (0, 1440), 'note': (0, 0)}


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False)


def short(value, length=150):
    if not isinstance(value, str) or len(value.strip()) > length:
        raise ValueError(f'文本最长 {length} 个字')
    return value.strip()


def record(db, at, kind, value=0, note='', source='system'):
    db.execute('INSERT INTO records(at,kind,value,note,source) VALUES(?,?,?,?,?)',
               (at, kind, value, note, source))


def seed(db, t):
    for i in range(7, 0, -1):
        start = datetime.combine(date.today() - timedelta(days=i), datetime.min.time()).timestamp()
        record(db, start + 9*3600, 'sleep', 465 + i*11 % 55, '夜间睡眠', 'sample')
        record(db, start + 12*3600, 'activity', 65 + i*13 % 30, '日间活动', 'sample')
        record(db, start + 17*3600, 'sleep', 83 + i*19 % 31, '午睡', 'sample')
        record(db, start + 18*3600, 'temp', 36.4 + (i*3 % 5)/10, '晚间测量', 'sample')
    for minutes, kind, value, note in [(620,'sleep',330,'夜间睡眠'), (560,'activity',32,'早间活动'),
            (515,'temp',36.6,'日常测量'), (430,'sleep',70,'午睡'), (340,'activity',48,'自由活动'),
            (218,'feed',150,''), (195,'activity',22,'玩耍结束'), (168,'feed',120,'睡前喂奶'),
            (142,'soothe',7,'森林雨声'), (135,'asleep',0,'')]:
        if t - minutes*60 >= datetime.combine(date.today(), datetime.min.time()).timestamp() or minutes <= 195:
            record(db, t - minutes*60, kind, value, note, 'sample')
    for i, (c,h) in enumerate(zip([23,23.1,23.5,23.4,23,23.1,23.5,23.4,23.8,24,23.9,23.8],
                                  [52,54,55,55,52,51,53,54,57,56,55,56])):
        db.execute('INSERT INTO ambient VALUES(?,?,?)', (t-(11-i)*900, c, h))


class Store:
    def __init__(self, path, demo=False):
        self.path = path
        self.demo = demo
        self.changed = Condition()
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY, data TEXT);
            CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY, at REAL, kind TEXT,
                                               value REAL, note TEXT, source TEXT);
            CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, at REAL, updated REAL,
                level TEXT, scene TEXT, frame TEXT, result TEXT, ack REAL, closed REAL,
                outcome TEXT, note TEXT, hits INTEGER DEFAULT 1);
            CREATE TABLE IF NOT EXISTS ambient(at REAL, temperature REAL, humidity REAL);
            CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY, at REAL);
            CREATE INDEX IF NOT EXISTS by_time ON records(at);
            """)
            if not db.execute('SELECT 1 FROM state').fetchone():
                t = time.time()
                s = dict(revision=1, instance=uuid4().hex, demo=demo,
                         profile=dict(name='小满' if demo else '宝宝', months=20 if demo else 0,
                                      room='婴儿房', repeat=30, voice=False),
                         scene='sleep' if demo else 'idle', activity='asleep' if demo else 'unknown',
                         since=t-8100 if demo else t, received=t if demo else None,
                         result=analyze(scenario('sleep')) if demo else None)
                if demo:
                    seed(db, t)
                db.execute('INSERT INTO state VALUES(1, ?)', (encode(s),))
            elif demo:
                s = self.state(db)
                t = time.time()
                if s['scene'] in ('sleep', 'awake') and t - s['since'] > 43200:
                    # Restart the demo clock after a long break, without discarding logs.
                    s['since'] = s['received'] = t
                    s['revision'] += 1
                    record(db, t, s['activity'], note='演示重新开始')
                    db.execute('UPDATE state SET data=? WHERE id=1', (encode(s),))

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def state(db):
        return json.loads(db.execute('SELECT data FROM state').fetchone()[0])

    def snapshot(self, export=False):
        with self.connect() as db:
            db.execute('BEGIN')
            s = self.state(db)
            limit = '' if export else ' WHERE at >= ' + str(time.time()-32*86400)
            s['records'] = [dict(row) for row in db.execute(
                'SELECT * FROM records'+limit+' ORDER BY at DESC, id DESC')]
            s['ambient'] = [dict(row) for row in db.execute('SELECT * FROM ambient ORDER BY at DESC LIMIT 48')][::-1]
            s['events'] = []
            for row in db.execute('SELECT * FROM events' + ('' if export else
                                  ' WHERE closed IS NULL OR id IN (SELECT id FROM events ORDER BY id DESC LIMIT 150)') +
                                  ' ORDER BY id DESC'):
                e = dict(row)
                for key in ('result','frame'):
                    e[key] = json.loads(e[key])
                s['events'].append(e)
            s['now'] = time.time()
            return s

    def watch(self, version):
        with self.changed:
            def updated():
                with self.connect() as db:
                    s = self.state(db)
                    return version != f"{s['instance']}-{s['revision']}"
            return self.changed.wait_for(updated, 18)

    def write(self, route, data):
        if not isinstance(data, dict):
            raise ValueError('请求需要 JSON 对象')
        response = None
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            s, t = self.state(db), time.time()
            request_id = short(data.get('request_id',''), 80)
            if request_id:
                if not db.execute('INSERT OR IGNORE INTO receipts VALUES(?,?)',(request_id,t)).rowcount:
                    return {'duplicate': True, 'revision': s['revision']}
            if route == 'profile':
                name, room = short(data.get('name'), 12), short(data.get('room'), 16)
                if not name or not room or type(data.get('voice')) is not bool:
                    raise ValueError('请完整填写档案')
                months = number(data.get('months'), 0, 36, '月龄')
                repeat = number(data.get('repeat'), 15, 300, '提醒间隔')
                s['profile'] = dict(name=name, room=room, months=int(months), repeat=int(repeat), voice=data['voice'])
            elif route == 'scene' and self.demo:
                name = short(data.get('name'))
                self.ingest(db, s, name, scenario(name), t)
            elif route == 'frames':
                response = self.ingest(db, s, 'input', data.get('input',data), t)
            elif route == 'motion':
                frame, result = motion_event(data,self.demo)
                # Keep camera, replay, synthetic and sensor events independent.
                scene = 'motion-' + frame['source'] + '-' + frame['kind']
                self.save_event(db, scene, frame, result, t)
            elif route in ('ack','resolve','review'):
                event = db.execute('SELECT * FROM events WHERE id=? AND closed IS NULL',
                                   (number(data.get('id'),1,1e12,'事件编号'),)).fetchone()
                if not event:
                    raise ValueError('该事件已结束或不存在')
                playback = event['scene'].startswith(('motion-file-', 'motion-sample-'))
                if playback != (route == 'review'):
                    raise ValueError('请按告警来源选择处置方式')
                if route == 'review':
                    if data.get('outcome') not in ('reviewed','false_alarm'):
                        raise ValueError('请选择复核结果')
                    db.execute('UPDATE events SET closed=?,outcome=? WHERE id=?',
                               (t,data['outcome'],event['id']))
                elif route == 'ack':
                    db.execute('UPDATE events SET ack=coalesce(ack,?) WHERE id=?',(t,event['id']))
                else:
                    if not event['ack'] or t - event['ack'] < 15:
                        raise ValueError('请先到场确认并观察满 15 秒')
                    if data.get('outcome') not in ('handled','false_alarm'):
                        raise ValueError('请选择处理结果')
                    db.execute('UPDATE events SET closed=?,outcome=?,note=? WHERE id=?',
                               (t,data['outcome'],short(data.get('note','')),event['id']))
                    if self.demo and s['scene'] == event['scene'] and s['scene'] != 'input':
                        self.ingest(db, s, 'awake', scenario('awake'), t)
            elif route == 'records':
                kind = short(data.get('kind'), 12)
                if kind not in LIMITS:
                    raise ValueError('未知记录类型')
                value = number(data.get('value',0), *LIMITS[kind], '记录值')
                note = short(data.get('note',''))
                at = number(data.get('at',t), t-31*86400, t+2, '记录时间')
                if kind == 'note' and not note:
                    raise ValueError('请输入内容')
                record(db, at, kind, round(value,2), note, 'manual')
            elif route == 'remove':
                if not db.execute("DELETE FROM records WHERE id=? AND source='manual'",
                                  (number(data.get('id'),1,1e12,'记录编号'),)).rowcount:
                    raise ValueError('仅可删除自己添加的记录')
            else:
                raise ValueError('不支持此操作')
            s['revision'] += 1
            db.execute('UPDATE state SET data=? WHERE id=1',(encode(s),))
        with self.changed:
            self.changed.notify_all()
        if response:
            return {**response, 'revision': s['revision']}

    def ingest(self, db, s, scene, frame, t):
        result = analyze(frame)
        activity = frame.get('subject',{}).get('activity_state','unknown')
        captured = timestamp(frame['timestamp']) if scene == 'input' else t
        if captured > t+60:
            raise ValueError('采集时间超前，请检查设备时钟')
        history = scene == 'input' and (captured < t-60 or captured < s.get('last_capture',0))
        result['historical'] = history
        if history:
            result['issues'].append('延迟或历史帧，仅供回查，不代表当前状态')
        else:
            gap = s['scene'] == 'input' and t - s['received'] > 60
            if activity != s['activity'] or gap:
                end = s['received'] + 60 if gap else t
                if s['activity'] in ('asleep','awake') and end-s['since'] >= 1:
                    record(db, end, 'sleep' if s['activity']=='asleep' else 'activity',
                           round((end-s['since'])/60,2), '信号超时' if gap else '状态切换')
                s.update(activity=activity, since=t)
                record(db,t,activity)
            s.update(scene=scene,result=result,received=t,last_capture=captured)
            env = frame.get('environment')
            if env:
                db.execute('INSERT INTO ambient VALUES(?,?,?)',(t,env.get('temperature'),env.get('humidity')))
                db.execute('DELETE FROM ambient WHERE rowid <= (SELECT max(rowid)-5000 FROM ambient)')
        if result['risk_level'] != 'normal':
            self.save_event(db, scene, frame, result, t, history)
        return result

    @staticmethod
    def save_event(db, scene, frame, result, t, history=False):
        level = result['risk_level']
        old = db.execute('SELECT * FROM events WHERE closed IS NULL AND scene=? AND level=? ORDER BY id DESC LIMIT 1',
                         (scene,level)).fetchone()
        if (old and not history and not scene.startswith(('motion-sample-', 'motion-file-'))
                and t-old['updated'] < 60 and not json.loads(old['result']).get('historical')):
            db.execute('UPDATE events SET hits=hits+1,updated=? WHERE id=?',(t,old['id']))
        else:
            db.execute('INSERT INTO events(at,updated,level,scene,frame,result) VALUES(?,?,?,?,?,?)',
                       (t,t,level,scene,encode(frame),encode(result)))
