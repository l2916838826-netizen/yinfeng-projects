"""把当天快照写入随程序分发的 Excel 模板，回读前先核对版本和所有输入。"""
from datetime import date, datetime
from pathlib import Path
from copy import deepcopy
import json
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED, BadZipFile
from xml.etree import ElementTree as ET
from catalog import MOVES, LIFTS
import engine as eng
import power

TEMPLATE = Path(__file__).parent/'assets'/'daily.xlsx'
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
FIELDS = ['sleep','need','mental','focus','stress','sore']
START, END = 15,44


def snapshot(store, today):
    day = today.isoformat()
    check = store.days.get(day,{}).get('check')
    lesson = next((l for l in (store.plan or {}).get('lessons',[])
                   if not l['done'] and l['date']==day),None)
    active = store.active
    pending = active or lesson
    saved = []
    for rec in reversed(store.records()):
        for t in rec['items']:
            for j,e in enumerate(t['logs']):
                if datetime.fromtimestamp(e['at']).date()==today:
                    saved.append((t,j,e,e['id'],None))
    next_rows=[]
    if pending:
        for i,t in enumerate(pending['items']):
            for j in range(t['sets']):
                logs=t.get('logs',[])
                if j<len(logs):
                    e=logs[j]
                    next_rows.append((t,j,e,e['id'],None))
                elif not t.get('skipped'):
                    next_rows.append((t,j,None,t.get('current',t['id']),i))
    limit=END-START+1
    if len(next_rows)>limit:
        raise ValueError('当前课次超过 30 组，请先在程序里完成部分训练。')
    rows=(saved+next_rows)[-limit:]
    data=[day,check,rows,pending and pending['uid']]
    token=sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()[:20]
    return check,rows,token,pending,len(saved)+len(next_rows)>limit


def create_sheet(store,folder,today=None):
    today=today or date.today()
    check,rows,token,pending,truncated=snapshot(store,today)
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    base='力练日报_'+today.isoformat()
    target=folder/(base+'.xlsx')
    n=1
    while target.exists():
        n+=1
        target=folder/(base+f'_{n}.xlsx')
    with ZipFile(TEMPLATE) as src:
        part='xl/worksheets/sheet1.xml'
        root=ET.fromstring(src.read(part))
        cells={c.get('r'):c for c in root.iter(NS+'c')}
        def put(addr,value):
            if value is None:
                return
            c=cells[addr]
            for node in list(c):
                c.remove(node)
            if isinstance(value,str):
                c.set('t','inlineStr')
                ET.SubElement(ET.SubElement(c,NS+'is'),NS+'t').text=value
            else:
                c.set('t','n')
                ET.SubElement(c,NS+'v').text=str(value)
        put('D3',(today-date(1899,12,30)).days)
        put('E3',token)
        if truncated:
            put('F3','仅显示最近 30 组和本次待练组，完整记录见程序。')
        if check:
            for col,k in zip('BCDEFG',FIELDS):
                put(col+'8',check[k])
            put('H8','是' if check['unwell'] else '否')
            put('C9',check.get('note',''))
        count=reps=0
        for n,(t,j,e,mid,idx) in enumerate(rows,START):
            put(f'B{n}',MOVES[mid].name)
            put(f'C{n}',j+1)
            if mid==t['id']:
                put(f'D{n}',t.get('kg'))
                put(f'F{n}',t.get('rpe'))
                put(f'E{n}',int(t['reps']) if t['reps'].isdigit() else t['reps'])
            if e:
                for col,k in zip('GHI',['kg','reps','rpe']):
                    put(f'{col}{n}',e.get(k))
                    cells[f'{col}{n}'].set('s',cells[f'C{n}'].get('s'))
                count+=1
                reps+=e['reps']
            put(f'J{n}','已记录' if e else '待填')
        for n in range(START+len(rows),END+1):
            cells[f'B{n}'].set('s',cells['B8'].get('s'))
            put(f'J{n}','自主训练')
        for addr,v in [('I8',count),('J8',reps)]:
            cells[addr].find(NS+'v').text=str(v)
        for rule in root.iter(NS+'dataValidation'):
            rule.set('showErrorMessage','1')
            rule.set('allowBlank','1')
            rule.set('errorTitle','请核对填报值')
            rule.set('error','请在指定范围内填写，未练的组留空。')
            if rule.get('sqref')=='B15:B44' and len(rows)<30:
                rule.set('sqref',f'B{START+len(rows)}:B44')
        with ZipFile(target,'x',ZIP_DEFLATED) as out:
            for name in src.namelist():
                out.writestr(name,ET.tostring(root,encoding='utf-8',xml_declaration=True) if name==part else src.read(name))
    return target


def read_sheet(path):
    from openpyxl import load_workbook
    with ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist())>12*1024*1024:
            raise ValueError('请选择力练生成的单日填报表。')
    wb=load_workbook(path,read_only=True,data_only=False,keep_links=False)
    try:
        if '今日填报' not in wb.sheetnames:
            raise ValueError('缺少「今日填报」工作表。')
        ws=wb['今日填报']
        data={c.coordinate:c.value for row in ws.iter_rows(min_row=2,max_row=END,max_col=10)
              for c in row if c.value is not None}
        return data
    finally:
        wb.close()


def preview_import(store,path,today=None):
    today=today or date.today()
    day=today.isoformat()
    data=read_sheet(path)
    stamp=data.get('D3')
    if isinstance(stamp,datetime):
        stamp=stamp.date()
    if stamp!=today:
        raise ValueError('请使用今天导出的表格，日期须保持不变。')
    check,rows,token,pending,_=snapshot(store,today)
    if data.get('E3')!=token:
        raise ValueError('这份表已导入或本机记录、课表已有变动。请重新生成，避免重复计算。')
    def num(addr,lo,hi,whole=False,optional=False):
        n=data.get(addr)
        if n is None and optional:
            return None
        if type(n) not in (int,float) or not lo<=n<=hi or (whole and int(n)!=n):
            raise ValueError(f'{addr} 请填写 {lo} 到 {hi} 的'+('整数。' if whole else '数值。'))
        return int(n) if whole else n
    updated=None
    if any(col+'8' in data for col in 'BCDEFGH') or data.get('C9'):
        if data.get('H8','否') not in ('是','否'):
            raise ValueError('H8 身体不适请选择是或否。')
        updated=dict(sleep=num('B8',0,24),need=num('C8',0.1,24),unwell=data.get('H8')=='是',
                     note=str(data.get('C9',''))[:180])
        for col,k in zip('DEFG',FIELDS[2:]):
            updated[k]=num(col+'8',0,10,True)
        if check==updated:
            updated=None
    session=deepcopy(store.active)
    if not session and pending:
        session=eng.new_session(pending['name'],pending['items'],store.profile,pending)
    count=0
    extra=[]
    for n in range(START,END+1):
        row=rows[n-START] if n-START<len(rows) else None
        name=data.get('B'+str(n))
        values=[data.get(c+str(n)) for c in 'GHI']
        if row:
            t,j,e,mid,idx=row
            if MOVES[mid].name!=name or data.get('C'+str(n))!=j+1:
                raise ValueError(f'第 {n} 行的课表信息已变动，请保留原动作和组次。')
            if e:
                if values!=[e.get(k) for k in ['kg','reps','rpe']]:
                    raise ValueError(f'第 {n} 行已在本机记录，请保留原值。')
                continue
        if not any(v is not None for v in values):
            continue
        if not row:
            mid=next((k for k in LIFTS if MOVES[k].name==name),None)
            if not mid:
                raise ValueError(f'请在 B{n} 选择三项动作。')
        kg=num(f'G{n}',0,9999,optional=mid not in LIFTS)
        reps=num(f'H{n}',1,999,True)
        rpe=num(f'I{n}',1,10,optional=mid not in LIFTS)
        if mid in LIFTS and kg<=0:
            raise ValueError(f'G{n} 需要填写含杆总重。')
        if row:
            dest=session['items'][idx]
            if len(dest['logs'])!=j:
                raise ValueError(f'第 {n} 行前还有空组，同一动作请从第一组依次填写。')
            session['index']=idx
            eng.log_set(session,reps,kg,rpe)
        else:
            extra.append((mid,reps,kg,rpe))
        count+=1
    if not updated and not count:
        raise ValueError('没有新增数据。请填写自评或实际训练组，保存后再导入。')
    used=count-len(extra)
    if extra and used:
        raise ValueError('课表组和自主训练请分开导入。先填课表，重新导出后再填自主训练。')
    if extra:
        items=[]
        for mid,reps,kg,rpe in extra:
            if items and items[-1]['id']==mid:
                items[-1]['sets']+=1
            else:
                items.append(eng.task(mid,1))
        session=eng.new_session('自主力量举',items,store.profile)
        for mid,reps,kg,rpe in extra:
            eng.log_set(session,reps,kg,rpe)
    if count:
        session['rest_until']=0
        session['excel']=True
        incomplete=[i for i,t in enumerate(session['items']) if eng.left(t) and not t['skipped']]
        if incomplete:
            session['index']=incomplete[0]
    return dict(check=updated,day=day,session=session if count else None,count=count,
                extra=bool(extra),token=token,partial=bool(count and incomplete))


def commit(store,preview):
    if preview['token']!=snapshot(store,date.today())[2]:
        raise ValueError('数据发生变化，请重新生成表格。')
    day=preview['day']
    if preview['check']:
        store.days.setdefault(day,{})['check']=preview['check']
    record=None
    if preview['session']:
        s=preview['session']
        if preview['partial']:
            store.active=s
        else:
            s['end']=eng.time.time()
            if not preview['extra']:
                store.active=None
                for l in (store.plan or {}).get('lessons',[]):
                    if l['uid']==s['lesson']:
                        l.update(done=s['uid'],completed=eng.stats(s)['missed']==0)
            record=s
    if preview['check']:
        f=power.forecast(date.today(),store.days,store.records()+([record] if record else []),store.plan,store.active)
        store.days[day]['score']=f['points'][0]['rest'] if f['points'] else None
    store.save(record)

