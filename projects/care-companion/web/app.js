import { icon as i, avatar } from './icons.js'
import { Player, sounds } from './player.js'
import { aggregate, checkDiary } from './trends.js'
import { mountMotion } from './motion.js'

const $=s=>document.querySelector(s)
const $$=s=>[...document.querySelectorAll(s)]
const dialog=$('#dialog')
const esc=x=>String(x??'').replace(/[&<>"']/g,a=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[a]))
const pad=n=>String(n).padStart(2,'0')
const time=(s,seconds=false)=>{let d=new Date(s*1000);return [d.getHours(),d.getMinutes(),...(seconds?[d.getSeconds()]:[])].map(pad).join(':')}
const clock=s=>[Math.floor(s/3600),Math.floor(s/60)%60,Math.floor(s)%60].map(pad).join(':')
const date=(s,year=false)=>new Date(s*1000).toLocaleDateString('zh-CN',{year:year?'numeric':undefined,month:'long',day:'numeric'})
function dayStart(d=0){let t=new Date(); t.setHours(0,0,0,0); t.setDate(t.getDate()+d); return t/1000}
const dateKey=s=>{let d=new Date(s*1000);return [d.getFullYear(),pad(d.getMonth()+1),pad(d.getDate())].join('-')}
const dur=m=>`${m>=60?Math.floor(m/60)+'小时':''}${Math.floor(m%60)}分`
const pages={home:['home','守护首页'],motion:['scan','动作识别'],alerts:['bell','风险告警'],companion:['heart','安抚陪伴'],history:['chart','成长记录']}
const tags={high:'高风险',medium:'需查看',observe:'需检查'}
const scenes={
 sleep:['moon','安稳入睡','查看睡眠时长及环境数据','purple'],
 awake:['sun','清醒活动','切换为清醒状态','orange'],
 climb:['alert','床栏翻爬','MC-001 · 三类特征同时触发','red'],
 knee:['activity','单膝抬高','仅视觉提示越线','orange'],
 blocked:['hide','画面遮挡','视觉遮挡 92%，降低权重','blue'],
 conflict:['wave','信号冲突','雷达与视觉结论不一致','purple']
}
const types={
 asleep:['moon','进入睡眠','purple'],awake:['sun','宝宝醒来','orange'],unknown:['activity','状态未知','blue'],
 sleep:['moon','睡眠','purple','分钟'],activity:['activity','活动','orange','分钟'],
 feed:['feed','喂奶','blue','ml'],temp:['temp','体温','red','℃'],
 soothe:['note','安抚陪伴','green','分钟'],note:['book','随手记','green',''],
 alert:['bell','告警','red']
}
const mode=new URLSearchParams(location.search).get('mode')==='local'?'local':'demo'
const demo=mode==='demo'
const base='/api/'+mode+'/'
let unmountMotion
const playback=e=>['sample','file'].includes(e.result.source)
const origin=e=>({sample:'轨迹演示',file:'本地视频回放',camera:'摄像头识别'})[e.result.source] || (e.scene==='input'?'特征输入':'场景模拟')
let state,stream,hidden=false,online=true,filter='all',offset=0,metric='sleep',activeDay=dayStart()
let page,opened,reminded={},seenAlerts=new Set(),timer,focusEvent,breathing=0
const player=new Player(updatePlayer,(name,seconds)=>post('records',{kind:'soothe',note:name,value:Math.round(seconds/60*100)/100}).catch(error))
const now=()=>Date.now()/1000
const ic=(name,action,label,size=20)=>`<button class="ico" data-do="${action}" title="${label}" aria-label="${label}">${i(name,size)}</button>`
const badge=(name,color)=>`<span class="symbol ${color}">${i(name,19)}</span>`
const more=(hash,text)=>`<a class="more" href="#${hash}">${text}${i('right',15)}</a>`
const stateName=()=>state.activity==='asleep'?'安睡中':state.activity==='awake'?'清醒中':'暂无状态'
const stale=()=>state.scene==='input' && now()-state.received>60
const pending=()=>state.events.filter(e=>!e.closed&&!playback(e)).sort((a,b)=>Object.keys(tags).indexOf(a.level)-Object.keys(tags).indexOf(b.level))
function toast(text){
  $('#toast').textContent=text
  $('#toast').className='show'
  clearTimeout(timer)
  timer=setTimeout(()=>$('#toast').className='',3200)
}
function error(err){
  if(dialog.open && $('#err'))$('#err').textContent=err.message
  else toast(err.message)
}
function modal(title,html,kind='plain'){
  opened=kind
  dialog.className=kind
  dialog.innerHTML=`<div class="modal-head"><h2>${title}</h2>${ic('x','close','关闭')}</div><div class="modal-body">${html}<div role="alert" id="err"></div></div>`
  if(!dialog.open)dialog.showModal()
  dialog.scrollTop=0
}
dialog.addEventListener('close',()=>{
  if(dialog.open)return
  if(opened==='event')window.speechSynthesis?.cancel()
  opened='';focusEvent=null
})
dialog.addEventListener('click',e=>{if(e.target===dialog && (e.clientX<dialog.getBoundingClientRect().left||e.clientX>dialog.getBoundingClientRect().right))dialog.close()})
async function post(route,body){
  const r=await fetch(base+route,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...body,request_id:crypto.randomUUID()})})
  const data=await r.json()
  if(!r.ok)throw new Error(data.error||'操作失败')
  accept(data)
  return data
}
// Local display precedes delivery. Retrying the same ID cannot duplicate a record.
async function publishMotion(packet,slot){
  const body=JSON.stringify({...packet,request_id:crypto.randomUUID()})
  for(let attempt=0;attempt<10;attempt++){
    try{
      const r=await fetch(base+'motion',{method:'POST',headers:{'Content-Type':'application/json'},body,signal:AbortSignal.timeout(4500)})
      if(r.status===400){slot.textContent='无法保存';return}
      if(!r.ok)throw Error()
      const next=await r.json()
      accept(next)
      const item=next.events.find(e=>e.scene==='motion-'+packet.source+'-'+packet.kind)
      if(item)slot.innerHTML='<button class="more" data-do="event:'+item.id+'">查看详情 '+i('right',14)+'</button>'
      return
    }catch{
      slot.textContent='重试保存中'
      await new Promise(resolve=>setTimeout(resolve,2500))
    }
  }
  slot.textContent='保存失败'
  toast('动作提醒未保存，请检查本机服务。')
}
async function watch(){
  while(true){
    try{
      const r=await fetch(base+'state'+(state && online?'?after='+state.instance+'-'+state.revision:''),{signal:AbortSignal.timeout(26000)})
      if(!r.ok)throw Error()
      if(!online){online=true;$('#connection').innerHTML=''}
      if(r.status!==204)accept(await r.json())
    }catch(err){
      if(online){online=false;$('#connection').textContent='本地服务已断开，以下为上次同步的状态。正在尝试重连…';if(state)render()}
      await new Promise(r=>setTimeout(r,2500))
    }
  }
}
function accept(next){
  if(state?.instance===next.instance && state.revision>=next.revision){
    if(online && $('.offline'))render()
    return
  }
  const first=!state
  state=next
  render()
  if(dialog.open && opened==='event')eventDialog(focusEvent,true)
  for(const e of pending()){
    if(!e.ack && !seenAlerts.has(e.id)){
      seenAlerts.add(e.id)
      reminded[e.id]=now()
      if(!first && e.level==='high'){
        if(document.fullscreenElement)document.exitFullscreen().catch(()=>{})
        if(dialog.open && !['event','scenes'].includes(opened)){
          $('#err').textContent='收到高风险告警，请成人立即到场查看。'
          $('#err').scrollIntoView({block:'nearest'})
        }
        if(player.playing)player.pause()
        if(state.profile.voice && e.result.companion_action.enabled)speak(e.result.companion_action.message)
        if(!dialog.open || opened==='scenes')eventDialog(e.id)
      }
    }
  }
}
function render(){
  page=Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):'home'
  document.title=pages[page][1]+' · 伴我童行'
  const p=state.profile
  $('#nav').innerHTML=Object.entries(pages).map(([key,[icon,name]])=>`<a href="#${key}" ${page===key?'aria-current="page"':''}>${i(icon)}${name}${key==='alerts'&&pending().length?'<b>'+pending().length+'</b>':''}</a>`).join('')
  $('#user').innerHTML=`${ic('settings','settings','看护设置',21)}<span class="sep"></span><button class="profile" data-do="settings">${avatar}<span>${esc(p.name)}<small>${p.months} 个月</small></span>${i('down',15)}</button>`
  const current=pending()[0]
  $('#notice').innerHTML=current?`<button class="warning ${current.level}" data-do="event:${current.id}">${i('alert')}<strong>${current.result.title}</strong><span>${current.ack?'已到场 · 待反馈':'请成人立即现场查看'}</span><b>查看${i('right',16)}</b></button>`:''
  if(page==='motion'){
    if(!unmountMotion){
      const existing=stream
      stream=null
      unmountMotion=mountMotion($('#main'),{demo,emit:publishMotion,stream:existing})
    }
    $('footer').textContent=(demo?'演示档案':'本地档案')+' · 识别可能漏报或误报，不能替代成人现场看护。'
    return
  }
  if(unmountMotion){unmountMotion();unmountMotion=null}
  if(page==='home' && stream && $('#live') && !hidden && !$('#monitor').classList.contains('private')){
    // Preserve an active MediaStream when a new feature packet arrives.
    const content=document.createElement('template')
    content.innerHTML=home()
    for(const target of ['.heading','.overview','.log','.screen-top']){
      $(target).replaceWith(content.content.querySelector(target))
    }
  }else{
    $('#main').innerHTML=({home,alerts,companion,history:historyPage})[page]()
  }
  $('footer').innerHTML=`${i('shield',15)}${demo?(stream?'演示模式 · 本机预览与模拟信号独立':'演示模式 · 画面与传感数据均为模拟'):'本地模式 · 数据保存在本机'}，仅供原型测试，不能替代成人看护或医疗判断。`
  const video=$('#live')
  if(stream && video && video.srcObject!==stream){
    video.muted=true
    video.srcObject=stream
    video.play().catch(()=>{
      if(video.isConnected && stream)toast('预览播放失败，请关闭后重新打开摄像头')
    })
  }
  updatePlayer()
  tick()
}
window.addEventListener('hashchange',()=>{
  if(!state)return
  dialog.close()
  if(!['#home','#motion'].includes(location.hash)||hidden)stopCamera()
  if(location.hash==='#history')offset=0
  if(location.hash!=='#companion')breathing=0
  render()
  window.scrollTo(0,0)
})
const sceneBtn=()=>demo?`<button class="outline" data-do="scenes">${i('sliders',17)}模拟场景${i('down',15)}</button>`:''
function home(){
  let status=!online?'服务离线':demo?'模拟设备在线':stale()?'信号超时':state.received?'已接收特征':'等待数据'
  const hero=demo && state.scene==='sleep'
  const show=stream||hero
  return `<div class="heading"><div><h1>实时守护</h1><button class="pill ${!online?'offline':''}" data-do="device"><em></em>${status}</button></div>
    <div><span class="today">${i('calendar',17)}${date(now(),true)}&nbsp; 周${'日一二三四五六'[new Date().getDay()]}</span>${sceneBtn()}</div></div>
    <div class="dashboard">
    <section id="monitor" class="${hidden?'private':''}">
      ${stream?'<video id="live" autoplay muted playsinline></video>':hero?'<img class="photo" src="nursery.png" alt="宝宝睡眠示意图">':''}
      <div id="signal">${hidden?`${i('hide',40)}<p>画面已隐藏</p><button class="outline" data-do="hide">恢复画面</button>`:show?'':signalPanel()}</div>
      <div class="screen-top"><span><em></em>${esc(state.profile.room)}<span class="pipe"></span>${stream?'本机预览':hero?'模拟画面':demo?'模拟信号':'特征监测'}</span>${stream&&!hidden?'<a class="analyze-link" href="#motion">'+i('scan',17)+' 开始识别</a>':'<time id="clock"></time>'}</div>
      <div class="screen-foot"><div class="sleep-label">${i(stream?'video':state.activity==='asleep'?'moon':'sun',29)}<div><strong>${stream?'本机画面':stale()?'信号超时':stateName()}</strong><div id="elapsed"></div></div></div>
        <div class="controls">${ic('video','camera',stream?'关闭本机摄像头':'本机摄像头预览')}${show&&!hidden?ic('camera','snapshot','保存截图'):''}${ic('hide','hide',hidden?'恢复画面':'隐藏画面')}${ic('full','full','切换全屏')}</div></div>
    </section>
    <section class="panel overview"><div class="section-head"><h2>今日概览</h2>${more('history','查看详情')}</div>${overview()}</section>
    <section class="panel log"><div class="section-head"><h2>看护动态</h2>${more('history','全部记录')}</div>
      ${timeline(allRows().slice(0,3),true)}</section>
    <section class="companion-card">${art()}<div class="intro"><h2>安抚兔陪伴</h2><p>轻柔的声音，陪宝宝安心入睡</p>
      <div class="mini-player"><button class="round" data-do="toggle" aria-label="播放或暂停"></button><div><b class="song"></b><small class="duration"></small></div></div>
      ${more('companion','进入陪伴')}</div></section>
    </div>`
}
function signalPanel(){
  const result=state.result
  return `<div class="radar">${i(result && result.risk_level!=='normal'?'alert':'activity',34)}</div>
    <strong>${stale()?'信号超时':scenes[state.scene]?.[1]||result?.title||'尚未接入设备'}</strong>
    <button data-do="device">${result?'查看信号详情':'查看接入方式'}${i('right',14)}</button>`
}
function art(){
 return `<div class="art"><svg viewBox="0 0 450 234" preserveAspectRatio="none"><path fill="#cef0e5" d="M0 216Q104 150 210 199T450 133V240H0"/><path fill="#baeadb" d="M0 200Q95 245 245 201T450 194V240H0"/>
 <path fill="#fff" opacity=".7" d="M205 76q2-12 14-11a17 17 0 0 1 32 2q12-2 14 9zM390 110q2-12 15-11a18 18 0 0 1 34 1q9-1 11 10Z"/>
 <path fill="#ffbb58" d="M${page==='companion'?68:241} 29l3 8 8 3-8 3-3 8-3-8-8-3 8-3zM398 139l 3 7 7 3-7 2-3 7-2-7-7-2 7-3z"/>
 <path fill="#fff" d="m206 138 4 9 8 3-8 3-4 10-3-10-9-3 9-3zm202-112 3 7 7 3-7 2-3 7-2-7-7-2 7-3z"/></svg>
 <span class="music-mark">${i('note',24)}</span><img alt="抱着星星的安抚兔" src="bunny.png"></div>`
}
function totals(start,end=start+86400){
 return aggregate(state,start,end,now())
}
const units=m=>`<strong>${Math.floor(m/60)}</strong>时<strong>${Math.floor(m%60)}</strong>分`
function spark(data,k){
 if(data.length<2)return ''
 let min=Math.min(...data),scale=24/(Math.max(...data)-min||1),d=''
 data.forEach((v,j)=>{
   let x=j*180/(data.length-1),y=31-(v-min)*scale
   let half=90/(data.length-1)
   d+=j?' C'+(x-half)+' '+(31-(data[j-1]-min)*scale)+' '+(x-half)+' '+y+' '+x+' '+y:'M0 '+y
 })
 return `<svg class="spark" viewBox="0 0 180 48" preserveAspectRatio="none"><defs><linearGradient id="g${k}" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".26"/><stop offset="1" stop-color="currentColor" stop-opacity=".01"/></linearGradient></defs><path d="${d}V48H0Z" fill="url(#g${k})"/><path d="${d}" stroke="currentColor" stroke-width="2" vector-effect="non-scaling-stroke" fill="none"/></svg>`
}
function overview(){
 const t=totals(dayStart()),env=state.ambient.at(-1)
 const last=Array.from({length:12},(_,k)=>totals(now()-(12-k)*5400,now()-(11-k)*5400))
 const series=k=>state.ambient.slice(-12).map(row=>row[k]).filter(n=>n!=null)
 return `<div class="stats">${[
  ['moon','睡眠时长','purple',units(t.sleep),last.map(x=>x.sleep),'history'],
  ['activity','活动时长','orange',units(t.activity),last.map(x=>x.activity),'activity'],
  ['temp','环境温度','green','<strong>'+(env?.temperature??'—')+'</strong>℃',series('temperature'),'device'],
  ['drop','环境湿度','blue','<strong>'+(env?.humidity??'—')+'</strong>%',series('humidity'),'device']
 ].map(([icn,label,color,num,points,action],k)=>`<button data-do="${action}" class="stat ${color}"><span>${i(icn,19)}${label}</span><div>${num}</div>${spark(points,k)}</button>`).join('')}</div>`
}
function allRows(){
 return [...state.records,...state.events.map(e=>({...e,kind:'alert'}))].sort((a,b)=>b.at-a.at)
}
function timeline(rows,compact=false){
 return rows.length?`<div class="timeline">${rows.map(r=>{
   const [icon,title,color,suffix]=types[r.kind]
   const value=r.kind==='alert'?r.closed?'已处理':playback(r)?origin(r):tags[r.level]:r.kind==='note'?r.note:r.kind==='soothe'?r.note+' · '+(r.value<1?Math.round(r.value*60)+'秒':dur(r.value)):suffix?(suffix==='分钟'?dur(r.value):r.value+' '+suffix):''
   return `<button class="row" data-do="${r.kind==='alert'?'event':'record'}:${r.id}">${badge(icon,color)}
    <strong>${r.result?.title||title}</strong><span>${esc(value)}</span>
    <time>${compact&&r.at<dayStart()?date(r.at)+' ':''}${time(r.at)}</time>${compact?'':i('right',15)}</button>`
 }).join('')}</div>`:`<div class="placeholder">${i('book',27)}暂无记录<button data-do="add" class="more">添加记录</button></div>`
}

function alerts(){
 const rows=state.events.filter(e=>filter==='all'||(filter==='open'?!e.closed:e.closed))
 return `<div class="heading"><h1>风险告警</h1>${sceneBtn()}</div>
 <section class="panel">
 <div class="section-head"><div class="tabs">${[['all','全部'],['open','待处理'],['closed','已处理']].map(([k,v])=>`<button class="${filter===k?'chosen':''}" data-do="filter:${k}">${v}${k==='open'?' '+state.events.filter(e=>!e.closed).length:''}</button>`).join('')}</div>${ic('settings','settings','提醒设置')}</div>
 ${rows.length?rows.map(e=>`<button class="event-row" data-do="event:${e.id}">${badge(e.closed?'check':'alert',e.closed?'green':e.level==='high'?'red':'orange')}<div><strong>${e.result.title}</strong><span class="tag ${e.level}">${tags[e.level]}</span><small>${date(e.at)} ${time(e.at,true)} · ${origin(e)} · ${e.hits} 次触发</small></div><span>${e.closed?'已处理':playback(e)?'待复核':e.ack?'已到场':'待确认'}</span>${i('right',17)}</button>`).join(''):`<div class="placeholder spacious">${i('shield',48)}<h2>${filter==='closed'?'暂无已处理记录':filter==='all'?'暂无告警记录':'暂无待处理告警'}</h2>${demo?'<button class="more" data-do="scenes">模拟一次告警</button>':'收到提示后请及时到场确认'}</div>`}</section>`
}
function details(result){
 return `<h3>多模态证据</h3>${Object.values(result.details).map(d=>`<div class="reading"><div><strong>${d.label}</strong><small>${d.summary}</small></div><span class="${d.positive&&d.valid?'hot':''}">${d.message}${d.valid?'':'（已降权）'}</span></div>`).join('')}
 ${result.issues.length?`<p class="hint">${result.issues.join('。')}</p>`:''}
 <small>${result.model_version} · 规则演示值，未经真实场景验证</small>`
}
function motionDetails(e){
  const f=e.frame,r=e.result
  const position=f.position_ms!=null?' · 片段 '+(f.position_ms/1000).toFixed(1)+' 秒':''
  return `<div class="pair"><div>持续时长 <strong>${(f.duration_ms/1000).toFixed(1)} 秒</strong></div>
    <div>连续采样 <strong>${f.frames} 帧</strong></div></div>
    <h3>动作依据${position}</h3>
    ${r.evidence.map(line=>'<div class="reading">'+esc(line)+'</div>').join('')}
    <p class="sub">${esc(r.model_version)} · ${f.source==='sample'?'模拟关节轨迹':f.kind==='lost'?'无法持续跟踪':'相关关键点最低可见度 '+Math.round(f.visibility*100)+'%'}。仅供辅助查看。</p>`
}
function eventDialog(id,sync=false){
 const e=state.events.find(r=>r.id===id)
 if(!e){dialog.close();return}
 if(sync && opened==='event' && e.id===focusEvent && dialog.dataset.phase===(e.closed?'done':e.ack?'ack':'new'))return
 dialog.dataset.phase=e.closed?'done':e.ack?'ack':'new'
 const r=e.result
 focusEvent=id
 modal('告警详情',`<div class="event-title ${e.level}"><h2>${i('alert',22)}${r.title}<span class="tag">${tags[e.level]}</span></h2>
   <p>${date(e.at)} ${time(e.at,true)} · ${e.scene==='climb'?'MC-001 · ':''}${r.historical?'历史帧补传':origin(e)}</p>
   ${e.closed?'<strong>已于 '+time(e.closed)+' 处理 · '+(e.outcome==='reviewed'?'已复核':e.outcome==='handled'?'已现场处理':'标记为误报')+'</strong>':r.recommended_actions.join('')}</div>
   ${playback(e)&&!e.closed?`<div class="pair"><button class="outline wide" data-do="false_alarm:${id}">标记误报</button><button class="primary wide" data-do="reviewed:${id}">完成复核</button></div>`:''}
   ${!playback(e)&&!e.closed&&!e.ack?`<button class="primary wide urgent" data-do="ack:${id}">我已到场，开始观察</button>`:''}
   ${e.ack&&!e.closed?`<form id="resolution" data-id="${id}"><p>已于 ${time(e.ack)} 确认到场，若仍有风险，请继续处理并保留告警。</p>
    <div class="inline"><select aria-label="处理结果" name="outcome"><option value="handled">已现场处理</option><option value="false_alarm">确认误报</option></select><input name="note" maxlength="150" placeholder="备注（可选）"></div>
    <button class="primary wide" id="finish" data-ack="${e.ack}" disabled>观察中</button></form>`:''}
   ${e.note?`<p>处理备注　${esc(e.note)}</p>`:''}
   ${r.source?motionDetails(e):`<div class="pair"><div>规则分数 <strong>${r.risk_score.toFixed(2)}</strong></div><div>融合置信度 <strong>${r.confidence.toFixed(2)}</strong></div></div>
   ${details(r)}`}
   <details><summary>原始输入与判定 · ${e.hits} 次触发</summary><pre>${esc(JSON.stringify({input:e.frame,output:r},null,2))}</pre></details>
   ${!e.closed&&r.companion_action.enabled&&e.level==='high'?`<button class="outline wide" data-do="speak">${i('volume',16)}<span id="speech">播放安抚语音</span></button>`:''}`,'event')
 tick()
}
function historyPage(){
 const start=dayStart(offset),end=dayStart(offset+1),t=totals(start,end)
 const week=Array.from({length:7},(_,k)=>totals(dayStart(offset+k-6),dayStart(offset+k-5)))
 const rows=allRows().filter(e=>e.at>=start&&e.at<end)
 const flags=checkDiary(offset?week:week.map((_,k)=>{
   const from=dayStart(k-6)
   return totals(from,from+now()-dayStart())
 }))
 const quantity=x=>metric==='temp'?x.temp[0]:x[metric]
 const max=Math.max(1,...week.map(x=>quantity(x)||0))
 const avg=week.slice(0,6).map(quantity).filter(Boolean)
 const value=quantity(t)||0
 const diff=avg.length?value-avg.reduce((a,b)=>a+b,0)/avg.length:0
 const hint=!value||avg.length<2?'多记录几天，方便对照宝宝的日常变化。':`与此前 ${avg.length} 个有记录日的均值相比，${types[metric][1]}${Math.abs(diff)<(metric==='temp'?.05:.5)?'接近平均值':(metric==='temp'?(diff>0?'高':'低'):(diff>0?'多':'少'))+Math.abs(diff).toFixed(metric==='temp'?1:0)+' '+types[metric][3]}。${offset===0?'今天的数据仍在累积。':''}`
 return `<div class="heading"><h1>成长记录</h1><div><a href="${base}export" title="导出全部 JSON" class="outline">${i('download',17)}导出</a><button class="primary" data-do="add">${i('plus',17)}添加记录</button></div></div>
 <div class="history-grid"><section class="panel">
 <div class="section-head"><h2>近七日趋势</h2><select class="small-select" aria-label="趋势指标" id="metric">${['sleep','activity','feed','temp','soothe'].map(k=>`<option value="${k}" ${k===metric?'selected':''}>${types[k][1]}</option>`).join('')}</select></div>
 <div class="reading-main">${metric==='temp'?value?value+' ℃':'—':metric==='feed'?value+' ml':dur(value)} <small>${offset===0?'今日':date(start)}${metric==='temp'?'最近一次':'累计'}</small></div>
 <div class="bars">${week.map((x,k)=>`<button data-do="day:${offset+k-6}" ${offset+k-6<-25?'disabled':''}><small>${quantity(x)?(metric==='temp'?quantity(x):Math.round(quantity(x))):'—'}</small><span style="height:${Math.max(1,(quantity(x)||0)/max*75)}%"></span>${dateKey(dayStart(offset+k-6)).slice(5).replace('-','/')}</button>`).join('')}</div>
 <small>单位为${types[metric][3]}，横线表示暂无记录</small><p class="tip">${hint}</p>
 <div class="report"><h3>日常记录摘要</h3>${flags.map(text=>'<p class="hint">'+text+'</p>').join('')}<div>睡眠 ${dur(t.sleep)}　活动 ${dur(t.activity)}　喂奶 ${t.feed} ml</div><div>最近体温 ${t.temp.length?t.temp[0]+' ℃':'未记录'}　安抚 ${dur(t.soothe)}</div>
 <p>${t.temp.length?'保留测量时间和测量方式，便于对照记录。':'可以在添加记录里补充体温和测量方式。'}如有健康疑虑，请咨询专业人员。</p></div></section>
 <section class="panel history-log"><div class="section-head">${offset>-25?ic('left','day:'+(offset-1),'前一天'):'<span></span>'}<h2>${date(start)}${offset===0?' · 今天':''}</h2>${offset<0?ic('right','day:'+(offset+1),'后一天'):'<span></span>'}</div>${timeline(rows)}</section></div>`
}
function addRecord(){
 modal('添加记录',`<form id="add-form">
  <label>记录类型<select name="kind" id="kind">${['feed','temp','sleep','activity','soothe','note'].map(k=>`<option value="${k}">${types[k][1]}</option>`).join('')}</select></label>
  <label id="value-field"></label>
  <label>记录时间（时长类填写结束时间）<input name="at" required type="datetime-local" min="${dateKey(dayStart(-25))}T00:00" max="${dateKey(now())}T${time(now())}" value="${dateKey(dayStart(offset))}T${time(now())}"></label>
  <label>备注<input name="note" maxlength="150" placeholder="记录当时的情况"></label>
  <button class="primary wide">保存记录</button></form>`)
 valueField()
}
function valueField(){
 const k=$('#kind').value
 const [min,max]=({feed:[1,2000],temp:[25,45],sleep:[1,1440],activity:[1,1440],soothe:[.01,1440],note:[]})[k]
 $('#value-field').hidden=k==='note'
 $('#value-field').innerHTML=k==='note'?'':`${types[k][1]}（${types[k][3]}）<input required type="number" name="value" min="${min}" max="${max}" step="${k==='temp'?'.1':k==='soothe'?'.01':'1'}">`
 $('#add-form [name=note]').required=k==='note'
}
function settings(){
 const p=state.profile
 modal('看护设置',`<form id="profile">
 <div class="inline"><label>宝宝昵称<input required maxlength="12" name="name" value="${esc(p.name)}"></label><label>月龄<input type="number" name="months" value="${p.months}" min="0" max="36" required></label></div>
 <label>房间名称<input name="room" maxlength="16" required value="${esc(p.room)}"></label>
 <label>未确认告警的重复提醒间隔（秒）<input type="number" name="repeat" required min="15" max="300" value="${p.repeat}"></label>
 <label class="check"><input type="checkbox" name="voice" ${p.voice?'checked':''}>高风险时尝试播放安抚语音</label>
 <small>需保持页面打开。语音取决于浏览器权限与本机中文语音包。</small>
 <button class="primary wide">保存设置</button></form>
 <div class="switch"><h3>${demo?'当前为演示模式':'当前为本地模式'}</h3><p>两种模式独立保存档案与记录。切换后只接收当前模式的提醒，播放和摄像头预览将停止。</p>
 <a class="outline wide" href="?mode=${demo?'local':'demo'}">切换到${demo?'本地模式（空白档案）':'演示模式'}</a></div>`)
}
function sceneDialog(){
 modal('模拟场景',`<p class="sub">切换后会立即运行风险规则，并写入演示记录。已触发的告警需单独确认。</p>
 ${Object.entries(scenes).map(([key,[icon,label,sub,color]])=>`<button class="scene-row" data-do="scene:${key}">${badge(icon,color)}<div><strong>${label}</strong><small>${sub}</small></div>${i(state.scene===key?'check':'right',17)}</button>`).join('')}`,'scenes')
}
function device(){
 const env=state.ambient.at(-1)
 modal('设备与数据',`<h3>${esc(state.profile.room)} · ${demo?'模拟设备':'本地输入'}</h3>
 <p>${demo?'示意图不随传感器实时更新。模拟用例通过特征接口进行判定。':'设备可向下方接口发送带时间戳的 JSON 特征，格式见项目说明。'}</p>
 <pre>POST ${base}frames</pre>
 ${state.received?`<small>最近接收　${date(state.received)} ${time(state.received,true)}</small>`:''}
 ${state.result?details(state.result):''}
 ${env?`<h3>最近环境采样</h3><p>${date(env.at)} ${time(env.at)}　${env.temperature??'—'} ℃　${env.humidity??'—'} %</p>`:''}
 <p class="sub">首页仅预览。进入动作识别页后，可用摄像头或本地视频分析姿态。画面不上传。</p>
 <button class="primary wide" data-do="camera">${stream?'停止本机预览':'打开本机摄像头'}</button>`)
}
function companion(){
 return `<div class="heading"><h1>安抚陪伴</h1></div>
 <div class="companion-grid"><section class="bunny-scene"><h2>安抚兔陪你</h2><p id="breath-label">和安抚兔一起，慢慢放松</p>${art()}<div class="halo"></div>
 <button class="outline" data-do="breathe" id="breath-toggle">开始呼吸引导</button></section>
 <section class="panel audio"><div class="section-head"><h2>安抚声音</h2><select id="minutes" aria-label="播放定时" class="small-select">${[1,5,10,15,20,30,60].map(n=>`<option ${player.minutes===n?'selected':''} value="${n}">${n} 分钟</option>`).join('')}</select></div>
 ${sounds.map(([icon,label,sub],k)=>`<button class="scene-row track" data-do="track:${k}">${badge(icon,['green','blue','orange','purple'][k])}<div><strong>${label}</strong><small>${sub}</small></div>${i('check',18)}</button>`).join('')}
 <div class="volume">${i('volume',18)}<input type="range" id="volume" min="0" max="100" aria-label="音量" value="${player.volume}"><small id="volume-label">${player.volume}%</small></div>
 <div class="playbar"><div><b class="song"></b><small class="duration"></small></div>${ic('stop','stop','结束并记录')}<button class="round" data-do="toggle" aria-label="播放或暂停"></button></div>
 <p class="sub">请从低音量开始。播放结束后记录时长，页面关闭后停止播放。</p></section></div>`
}
function updatePlayer(){
 $$('.round').forEach(el=>{el.innerHTML=i(player.playing?'pause':'play',19);el.setAttribute('aria-label',player.playing?'暂停播放':'开始播放')})
 $$('.track').forEach((el,k)=>el.classList.toggle('chosen',k===player.index))
 $$('.song').forEach(el=>el.textContent=sounds[player.index][1])
 document.body.classList.toggle('playing',!!player.playing)
 updateTime()
}
function updateTime(){
 $$('.duration').forEach(el=>el.textContent=player.playing||player.seconds?'剩余 '+clock(Math.ceil(player.remaining())):player.minutes+' 分钟')
 if($('#breath-toggle')){
   $('.bunny-scene').classList.toggle('breathing',!!breathing)
   $('#breath-toggle').textContent=breathing?'结束引导':'开始呼吸引导'
   $('#breath-label').textContent=breathing?((now()-breathing)%8<4?'慢慢吸气':'轻轻呼气'):'和安抚兔一起，慢慢放松'
 }
}

function tick(){
 updateTime()
 if(!state)return
 if($('#clock'))$('#clock').textContent=time(now(),true)
 if($('#elapsed'))$('#elapsed').textContent=stream?'仅在本机显示':stale()?'请检查数据输入':state.activity==='unknown'?'等待设备接入':(state.activity==='asleep'?'已入睡 ':'已清醒 ')+clock(Math.max(0,now()-state.since))
 if($('#finish')){
    let n=Math.ceil(15-now()+Number($('#finish').dataset.ack))
    $('#finish').disabled=n>0
    $('#finish').textContent=n>0?'继续观察 '+n+' 秒':'确认处理结果'
 }
}
setInterval(()=>{
 tick()
 if(!state)return
 if(dayStart()!==activeDay){activeDay=dayStart();render()}
 if(stale() && page==='home' && !stream && !$('.sleep-label').textContent.includes('信号超时'))render()
 const e=pending().find(e=>!e.ack && now()-(reminded[e.id]||now())>=state.profile.repeat)
 if(e){
   reminded[e.id]=now()
   if(!dialog.open)eventDialog(e.id)
   else if(opened==='event' && e.id===focusEvent)$('#err').textContent='尚未确认到场，请成人立即现场查看。'
   else $('#notice').classList.toggle('flash')
 }
},500)
setInterval(()=>{if(state && page==='home' && $('.stats'))$('.stats').outerHTML=overview()},30000)
function stopCamera(){
 if(stream){stream.getTracks().forEach(t=>t.stop());stream=null}
}
window.addEventListener('pagehide',()=>{
  if(unmountMotion){unmountMotion();unmountMotion=null}
  stopCamera();window.speechSynthesis?.cancel()
})
window.addEventListener('pageshow',e=>{if(e.persisted && state)render()})
async function camera(){
 if(stream){stopCamera();render();return}
 try{
   stream=await navigator.mediaDevices.getUserMedia({video:{width:{ideal:1280}},audio:false})
   stream.getVideoTracks()[0].onended=()=>{stopCamera();render();toast('摄像头已断开')}
   hidden=false
   if(page!=='home')location.hash='home'
   render()
 }catch{throw Error('无法打开摄像头，请检查设备和浏览器权限。')}
}
function capture(){
 const source=stream?$('#live'):$('.photo')
 const c=document.createElement('canvas')
 c.width=source.videoWidth||source.naturalWidth;c.height=source.videoHeight||source.naturalHeight
 if(!c.width || (stream && source.readyState<2))throw Error('请等待画面加载')
 c.getContext('2d').drawImage(source,0,0)
 c.toBlob(blob=>{
   const a=document.createElement('a')
   a.href=URL.createObjectURL(blob)
   a.download=(stream?'本机截图':'模拟画面')+Date.now()+'.png'
   a.click()
   setTimeout(()=>URL.revokeObjectURL(a.href),30000)
 })
}
function speak(text){
 if(!window.speechSynthesis){error(Error('浏览器不支持语音播放'));return}
 const speech=window.speechSynthesis
 if(speech.speaking||speech.pending){speech.cancel();return}
 const u=new SpeechSynthesisUtterance(text)
 u.lang='zh-CN';u.rate=.85;u.volume=player.volume/100
 const voice=speech.getVoices().find(v=>v.lang.startsWith('zh')&&v.localService)
 if(voice)u.voice=voice
 u.onstart=()=>{if($('#speech'))$('#speech').textContent='停止安抚语音'}
 u.onend=()=>{if($('#speech'))$('#speech').textContent='播放安抚语音'}
 u.onerror=e=>{u.onend();if(!['canceled','interrupted'].includes(e.error))error(Error('无法播放，请检查本机中文语音和浏览器权限。'))}
 speech.speak(u)
}
document.addEventListener('click',async ev=>{
 const el=ev.target.closest('[data-do]')
 if(!el||el.disabled)return
 ev.preventDefault()
 const [cmd,arg]=el.dataset.do.split(':')
 const id=Number(arg)
 try{
 switch(cmd){
 case 'settings':settings();break
 case 'scenes':sceneDialog();break
 case 'device':device();break
 case 'scene':{
   el.disabled=true
   const next=await post('scene',{name:arg})
   const event=next.events.find(e=>e.scene===arg&&!e.closed)
   if(event)eventDialog(event.id)
   else{dialog.close();toast('已切换到'+scenes[arg][1])}
   break
 }
 case 'event':eventDialog(id);break
 case 'reviewed':case 'false_alarm':await post('review',{id,outcome:cmd});dialog.close();toast('已保存复核结果');break
 case 'ack':el.disabled=true;await post('ack',{id});break
 case 'speak':speak(state.events.find(e=>e.id===focusEvent).result.companion_action.message);break
 case 'filter':filter=arg;render();break
 case 'day':offset=id;render();break
 case 'history':case 'activity':metric=cmd==='activity'?'activity':'sleep';offset=0;location.hash='history';break
 case 'add':addRecord();break
 case 'record':{
   const r=state.records.find(r=>r.id===id)
   const [,label,,unit]=types[r.kind]
   modal('看护记录',`<h3>${label}　${unit?r.value+' '+unit:''}</h3><p>${date(r.at,true)} ${time(r.at,true)}</p><p>${esc(r.note)}</p>
    <small>${({sample:'模拟样例',manual:'本地记录',system:'系统记录'})[r.source]}</small>
    ${r.source==='manual'?`<button class="outline wide hot" data-do="remove:${id}">${i('trash',16)}删除记录</button>`:''}`)
   break
 }
 case 'remove':modal('删除这条记录？',`<p>删除后无法恢复。</p><button class="primary wide urgent" data-do="delete:${id}">确认删除</button>`);break
 case 'delete':await post('remove',{id});dialog.close();toast('记录已删除');break
 case 'close':dialog.close();break
 case 'hide':hidden=!hidden;render();break
 case 'full':if(document.fullscreenElement)await document.exitFullscreen();else await $('#monitor').requestFullscreen();break
 case 'camera':if(dialog.open)dialog.close();await camera();break
 case 'snapshot':capture();break
 case 'toggle':await player.toggle();break
 case 'stop':player.stop();break
 case 'track':{
   if(player.index!==id){
     const playing=player.playing
     player.stop();player.index=id;updatePlayer()
     if(playing)await player.toggle()
   }else await player.toggle()
   break
 }
 case 'breathe':breathing=breathing?0:now();updateTime();break
 }
 }catch(err){el.disabled=false;error(err)}
})
document.addEventListener('change',e=>{
 if(e.target.id==='kind')valueField()
 if(e.target.id==='metric'){metric=e.target.value;render()}
 if(e.target.id==='minutes'){
   player.minutes=Number(e.target.value)
   if(player.remaining()<=0)player.stop()
   updatePlayer()
 }
})
document.addEventListener('input',e=>{
 if(e.target.id==='volume'){
    player.setVolume(Number(e.target.value))
    $('#volume-label').textContent=player.volume+'%'
 }
})
dialog.addEventListener('submit',async e=>{
 e.preventDefault()
 const form=e.target
 const data=Object.fromEntries(new FormData(form))
 const button=form.querySelector('button')
 button.disabled=true
 try{
   if(form.id==='resolution'){
     await post('resolve',{...data,id:Number(form.dataset.id)})
   }else if(form.id==='profile'){
     await post('profile',{...data,months:+data.months,repeat:+data.repeat,voice:!!data.voice})
   }else if(form.id==='add-form'){
     let at=new Date(data.at)/1000
     await post('records',{...data,value:Number(data.value||0),at})
     offset=Math.round((new Date(data.at.slice(0,10)+'T00:00')/1000-dayStart())/86400)
     render()
   }
   dialog.close()
   toast(form.id==='resolution'?'已记录处理结果':'已保存')
 }catch(err){button.disabled=false;error(err)}
})
watch()
