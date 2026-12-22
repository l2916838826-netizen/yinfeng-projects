import {icon as i} from './icons.js'
import {MotionDetector, visible} from './detector.js'
import {trajectory} from './trajectories.js'
const round=x=>Math.round(x*1000)/1000
const $=id=>document.getElementById(id)
const rules={
  fall:['疑似跌倒','快速下落后躯干持续倾斜','activity','red'],
  climb:['床栏翻爬','抬膝越线并伴随髋部上移','alert','orange'],
  zone:['危险区域','手腕、髋部或脚踝进入选区','scan','purple'],
  mouth:['手靠近口部','手部靠近口部持续 1.6 秒','hand','blue'],
  lost:['跟踪中断','稳定跟踪后连续 3 秒不可用','hide','green']
}
const edges=[[11,12],[11,13],[13,15],[15,19],[12,14],[14,16],[16,20],[11,23],[12,24],[23,24],[23,25],[25,27],[27,31],[24,26],[26,28],[28,32]]
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x))
const stamp=t=>[Math.floor(t/60),Math.floor(t%60)].map(n=>String(n).padStart(2,'0')).join(':')
const presets={climb:{rail:.49},zone:{zone:{left:.72,right:.96,top:.18,bottom:.96}}}

function markup(demo){
  return `<div class="heading motion-head"><div><a class="ico" href="#home" aria-label="返回首页">${i('left')}</a><h1>动作识别</h1><span class="pill" id="motion-state">待启动</span></div>
    <a class="more" href="#alerts">告警记录${i('right',16)}</a></div>
    <div class="motion-layout">
      <section class="motion-left">
       <div class="motion-view" id="motion-view">
         <div id="motion-media"><video id="motion-video" muted playsinline></video><canvas id="skeleton"></canvas></div>
         <div class="motion-top"><span id="motion-source">${i('shield',16)} 本机处理</span><span id="motion-rate"></span></div>
         <div id="motion-idle"><h2>开始动作识别</h2><p>单人全身入镜，保持机位固定</p></div>
         <div id="motion-overlay" hidden></div>
         <div id="motion-banner" hidden></div>
       </div>
       <div class="motion-bar">
         <button class="primary" id="use-camera">${i('video',18)}开启摄像头</button>
         <button class="outline" id="use-file">${i('file',18)}本地视频</button>
         <input type="file" id="motion-file" accept="video/*" hidden>
         <button class="outline" id="stop-motion" hidden>${i('stop',15)}停止</button>
         <label class="motion-option"><input id="show-pose" type="checkbox" checked>骨架</label>
         <label class="motion-option"><input id="play-tone" type="checkbox" checked>提示音</label>
       </div>
       <div id="seekbar" hidden><button id="play-file" aria-label="暂停或继续">${i('pause',17)}</button><input aria-label="视频进度" type="range" id="position" min="0" step=".1" max="1" value="0"><time id="file-time"></time></div>
       <div class="motion-data">
          <div><small>当前姿态</small><strong id="posture">暂无画面</strong></div>
          <div><small>躯干可见度</small><strong id="visibility">—</strong></div>
          <div><small>本次触发</small><strong id="motion-count">0 次</strong></div>
       </div>
       <div id="motion-message" role="status"></div>
       <div id="motion-events" aria-live="polite"></div>
      </section>
      <div class="motion-right"><section class="panel motion-rules">
        <div class="section-head"><h2>预警规则</h2><button id="clear-lines" class="more">清除标记</button></div>
        ${Object.entries(rules).map(([key,[name,desc,icon,color]])=>`<div class="motion-rule">
           <span class="symbol ${color}">${i(icon,18)}</span>
           <div><b>${name}</b><small>${desc}</small></div>
           <span id="status-${key}"></span></div>`).join('')}
        <div class="mark-buttons"><button id="mark-rail" class="outline">${i('rail',17)}标床栏线</button><button id="mark-zone" class="outline">${i('scan',17)}画危险区</button></div>
        <p class="sub" id="motion-note">相机或视频开启后，按实际画面标记。未标记时不判断翻爬和区域风险。</p>
       </section>
       ${demo?`<section class="panel samples"><h2>轨迹演示</h2><p class="sub">用模拟关节轨迹测试规则，不调用摄像头。</p>
        <div>${['fall','climb','zone','mouth'].map((key,idx)=>`<button data-sample="${key}">${i('play',12)}${['跌倒','翻爬','越界','手靠近口部'][idx]}</button>`).join('')}</div></section>`:''}
      </div>
    </div>
    <p class="motion-privacy">${i('shield',17)} 请保持此页在前台。离开动作识别页后停止分析，画面不上传。通用姿态模型无法判断年龄或是否误食。</p>`
}

// Draw on a canvas fitted exactly to the decoded frame, including portrait video.
function draw(canvas,poses,marks,alert=false,synthetic=false){
  const g=canvas.getContext('2d')
  const w=canvas.width,h=canvas.height
  const factor=Math.max(1,Math.min(w,h)/(synthetic?245:390))
  g.clearRect(0,0,w,h)
  g.lineWidth=2*factor
  g.lineCap='round'
  g.lineJoin='round'
  g.setLineDash([7*factor,5*factor])
  if(marks.rail!=null){
    g.strokeStyle='#ffbd50'
    g.beginPath();g.moveTo(0,h*marks.rail);g.lineTo(w,h*marks.rail);g.stroke()
  }
  if(marks.zone){
    const {left,top,right,bottom}=marks.zone
    const rect=[left*w,top*h,(right-left)*w,(bottom-top)*h]
    g.fillStyle='rgba(255,99,63,.20)';g.fillRect(...rect)
    g.strokeStyle='#ff7855';g.strokeRect(...rect)
  }
  g.setLineDash([])
  for(const p of poses){
    const line=(a,b)=>{
      if(!visible(a)||!visible(b))return
      g.beginPath();g.moveTo(a.x*w,a.y*h);g.lineTo(b.x*w,b.y*h);g.stroke()
    }
    g.shadowColor='#002b38';g.shadowBlur=3*factor
    g.lineWidth=2.5*factor;g.strokeStyle=alert?'#ff8459':'#55f6d0'
    if(synthetic){
      g.fillStyle=alert?'#ff845938':'#55f6d022'
      g.beginPath()
      for(const id of [11,12,24,23])g.lineTo(p[id].x*w,p[id].y*h)
      g.fill()
    }
    for(const [a,b] of edges)line(p[a],p[b])
    if(visible(p[0])&&visible(p[11])&&visible(p[12])){
      const neck={x:(p[11].x+p[12].x)/2,y:(p[11].y+p[12].y)/2,visibility:1}
      line(p[0],neck)
      if(synthetic){
        g.beginPath();g.arc(p[0].x*w,p[0].y*h,.052*h,0,Math.PI*2)
        g.fillStyle=alert?'#7a463a':'#216463';g.fill();g.stroke()
      }
    }
    g.lineWidth=1.5*factor;g.fillStyle='#fff'
    for(const id of [11,12,13,14,15,16,19,20,23,24,25,26,27,28,31,32]){
      const a=p[id]
      if(!visible(a))continue
      g.beginPath();g.arc(a.x*w,a.y*h,3.6*factor,0,Math.PI*2);g.fill();g.stroke()
    }
    g.shadowBlur=0
  }
}

export function mountMotion(root,{demo,emit,stream}){
  root.innerHTML=markup(demo)
  const video=$('motion-video'),canvas=$('skeleton'),view=$('motion-view'),media=$('motion-media')
  const detector=new MotionDetector()
  let source='',worker=null,objectURL,trackStream,ready=false,active=true,job=0,epoch=0
  let frames=[],busy=false,previous=-1,issued=0,lastResult=0,total=0,raf,points=[],stage='待启动'
  let mode='',marks={},drag=null,sample='',start=0,elapsed=0,paused=false,duration=0,ctx
  let initialized=false,warningUntil=0,failedTimer,resizeObserver,bannerTimer
  let frameCallback,decodedTime
  const message=(str,urgent=false)=>{
    $('motion-message').textContent=str
    $('motion-message').classList.toggle('danger',urgent)
  }
  function status(label){
    stage=label
    $('motion-state').textContent=label
    $('motion-state').classList.toggle('running',label==='识别中')
  }
  function fit(){
    const aspect=canvas.width/canvas.height
    const width=Math.min(view.clientWidth,view.clientHeight*aspect)
    media.style.width=width+'px'
    media.style.height=width/aspect+'px'
  }
  function size(w,h){
    video.classList.toggle('portrait',h>w)
    canvas.width=w;canvas.height=h
    fit()
  }
  function chime(){
    if(!ctx||!$('play-tone').checked)return
    for(const delay of [0,.22]){
      const tone=ctx.createOscillator(),gain=ctx.createGain()
      const t=ctx.currentTime+delay
      tone.frequency.value=delay?780:620
      gain.gain.setValueAtTime(.0001,t)
      gain.gain.linearRampToValueAtTime(.075,t+.015)
      gain.gain.exponentialRampToValueAtTime(.0001,t+.20)
      tone.connect(gain).connect(ctx.destination)
      tone.start(t);tone.stop(t+.21)
    }
  }
  function soundReady(){
    if(!window.AudioContext)return
    ctx??=new AudioContext()
    ctx.resume().catch(()=>{})
  }
  function showRules(progress={}){
    for(const key in rules){
      const el=$('status-'+key)
      const off=key==='climb'&&marks.rail==null || key==='zone'&&!marks.zone
      const n=progress[key]
      el.textContent=off?'未标记':n>=1?'已触发':n!==undefined?'观察中':stage==='识别中'?'检测中':'待检测'
      el.className=off?'off':n>=1?'triggered':n!==undefined?'watching':''
    }
  }
  function paint(){
    if(drag)return
    draw(canvas,source?($('show-pose').checked?points:[]):trajectory('climb',1550),marks,performance.now()<warningUntil,!source||source==='sample')
  }
  function resetAnalysis(){
    detector.reset()
    points=[];frames=[];previous=-1;epoch++
    showRules()
    $('visibility').textContent='—'
    $('motion-rate').textContent=''
    $('posture').textContent=source?'等待画面':'暂无画面'
    paint()
  }
  function buttons(){
    $('stop-motion').hidden=!source
    $('seekbar').hidden=!['sample','file'].includes(source)||!ready
    for(const key of ['rail','zone']){
      const el=$('mark-'+key)
      el.disabled=!ready||source==='sample'
      el.classList.toggle('marking',key===mode)
    }
    $('clear-lines').disabled=source==='sample'||(!marks.rail&&!marks.zone)
    $('use-camera').disabled=source==='camera'
    $('motion-overlay').hidden=!mode
    $('motion-overlay').textContent=mode==='rail'?'点击画面中的床栏高度':'拖动画面框选危险区域'
    media.classList.toggle('editing',!!mode)
    view.classList.toggle('idle',!source)
    $('motion-idle').hidden=!!source
    video.hidden=source!=='camera'&&source!=='file'
    const label={camera:'本机摄像头',file:'本地视频 · 回放',sample:'模拟轨迹 · '+rules[sample]?.[0]}
    $('motion-source').innerHTML=i(source==='camera'?'video':source?'play':'shield',16)+' '+(label[source]||'本机处理')
    root.querySelectorAll('[data-sample]').forEach(b=>b.classList.toggle('chosen',source==='sample'&&b.dataset.sample===sample))
  }
  function stop(){
    job++
    clearTimeout(bannerTimer)
    $('motion-banner').hidden=true
    if(frameCallback!=null)video.cancelVideoFrameCallback(frameCallback)
    frameCallback=decodedTime=undefined
    clearTimeout(failedTimer);cancelAnimationFrame(raf)
    worker?.terminate();worker=null
    trackStream?.getTracks().forEach(t=>t.stop())
    trackStream=null
    video.pause();video.srcObject=null;video.removeAttribute('src');video.load()
    if(objectURL)URL.revokeObjectURL(objectURL)
    objectURL=null;ready=busy=paused=initialized=false;source=mode=sample='';marks={};drag=null
    elapsed=warningUntil=0
    status('待启动');size(1280,720);resetAnalysis();buttons();message('')
  }
  function fail(text){
    stop();status('已停止');message(text,true)
  }
  function trigger(event,t){
    warningUntil=performance.now()+1800
    total++
    $('motion-count').textContent=total+' 次'
    chime()
    const packet={...event,source}
    if(source!=='camera')packet.position_ms=Math.round(t)
    const text=rules[event.kind][0]
    const banner=$('motion-banner')
    banner.hidden=false
    banner.textContent=(source==='camera'?'请立即查看 · ':source==='file'?'回放提示 · ':'演示提示 · ')+text
    clearTimeout(bannerTimer)
    bannerTimer=setTimeout(()=>banner.hidden=true,2400)
    const entry=document.createElement('div')
    entry.className='motion-hit'
    const stampText=source==='camera'?new Date().toLocaleTimeString('zh-CN',{hour12:false}):stamp(t/1000)
    entry.innerHTML=`${i('alert',18)}<div><b>${text}</b><small>${source==='camera'?'摄像头 · 请立即查看':source==='file'?'视频回放':'轨迹演示'} · ${stampText}</small></div><span>正在保存</span>`
    const log=$('motion-events')
    log.prepend(entry)
    if(log.children.length>5)log.lastElementChild.remove()
    emit(packet,entry.querySelector('span'))
  }
  function analyze(poses,t){
    const now=performance.now()
    lastResult=now
    frames.push(now)
    frames=frames.filter(v=>now-v<1000)
    $('motion-rate').textContent=frames.length+' 帧/秒'
    points=poses
    const r=detector.sample(poses,t,canvas.width/canvas.height,marks)
    $('posture').textContent=r.posture
    $('visibility').textContent=r.quality?Math.round(r.quality*100)+'%':'—'
    if(stage!=='识别中')status('识别中')
    showRules(r.progress)
    for(const e of r.events)trigger(e,t)
    paint()
  }
  function setPlayback(){
    const seconds=source==='file'?video.currentTime:elapsed/1000
    $('position').max=duration
    $('position').value=seconds
    $('file-time').textContent=stamp(seconds)+' / '+stamp(duration)
    $('play-file').innerHTML=i(paused?'play':'pause',17)
  }
  function pause(){
    paused=true
    if(source==='file')video.pause()
    status('已暂停');showRules()
    setPlayback()
  }
  async function play(){
    const serial=job
    if(source==='file'){
      try{await video.play()}catch{
        if(serial===job){pause();message('请点击播放按钮继续。')}
        return
      }
    }
    if(serial!==job)return
    paused=false;start=performance.now()-elapsed;lastResult=performance.now()
    status('识别中');setPlayback();message('')
  }
  function finish(){
    pause()
    status('回放结束')
    $('motion-rate').textContent=''
    message('回放已结束，可点击播放键重新识别。')
  }
  function loop(now){
    if(!active||!ready)return
    raf=requestAnimationFrame(loop)
    if(paused||document.hidden)return
    if(source==='sample'){
      elapsed=Math.min(duration*1000,now-start)
      if(elapsed-previous>=66){
        previous=elapsed
        analyze(trajectory(sample,elapsed),elapsed)
      }
      setPlayback()
      if(elapsed>=duration*1000)finish()
      return
    }
    if(source==='file')setPlayback()
    if(now-lastResult>2300 && stage!=='画面中断'){
      status('画面中断')
      resetAnalysis()
      $('posture').textContent='请检查画面'
      message('未收到新的识别结果，请检查视频或摄像头。',true)
    }
    if(busy||video.readyState<2||video.seeking||now-issued<75)return
    // Count new decoded images only. One still frame must not satisfy a hold time.
    const t=video.requestVideoFrameCallback?decodedTime:video.currentTime*1000
    if(t==null||t===previous)return
    const serial=job,tag=epoch
    previous=t;busy=true;issued=now
    const factor=Math.min(1,840/Math.max(video.videoWidth,video.videoHeight))
    const width=Math.round(video.videoWidth*factor),height=Math.round(video.videoHeight*factor)
    createImageBitmap(video,{resizeWidth:width,resizeHeight:height,resizeQuality:'low'}).then(image=>{
      if(serial!==job){image.close();return}
      worker.postMessage({image,time:t,epoch:tag},[image])
    }).catch(()=>{if(serial===job)fail('读取视频帧失败，请换用浏览器支持的视频或摄像头。')})
  }
  function initialize(){
    if(!initialized||!video.videoWidth||ready)return
    clearTimeout(failedTimer)
    ready=true
    size(video.videoWidth,video.videoHeight)
    if(video.requestVideoFrameCallback){
      const onFrame=(_,info)=>{
        decodedTime=info.mediaTime*1000
        frameCallback=video.requestVideoFrameCallback(onFrame)
      }
      frameCallback=video.requestVideoFrameCallback(onFrame)
    }
    if(source==='file')duration=Number.isFinite(video.duration)?video.duration:0
    buttons();status('识别中');message('')
    lastResult=performance.now()
    if(source==='file')play()
    raf=requestAnimationFrame(loop)
  }
  function createWorker(serial){
    worker=new Worker('./pose-worker.js')
    worker.onerror=()=>{if(serial===job)fail('姿态模型启动失败，请使用支持 WebGL 2 的新版 Edge 或 Chrome。')}
    worker.onmessage=({data})=>{
      if(serial!==job)return
      if(data.error){
        console.error(data.error)
        fail('姿态模型无法运行，请检查模型文件和浏览器的 WebGL 2 支持。')
      }else if(data.ready){
        initialized=true;initialize()
      }else{
        busy=false
        if(data.epoch===epoch&&!paused&&!document.hidden){
          if(stage==='画面中断')message('')
          analyze(data.poses,data.time)
        }
      }
    }
    worker.postMessage({init:true})
  }
  async function begin(kind,input){
    stop()
    const serial=job
    source=kind
    total=0
    $('motion-count').textContent='0 次'
    $('motion-events').replaceChildren()
    if(kind==='sample'){
      sample=input;marks=presets[sample]||{}
      duration=5
      ready=true;buttons();resetAnalysis();play()
      raf=requestAnimationFrame(loop)
      return
    }
    status('正在启动');buttons();resetAnalysis()
    message(kind==='file'?'正在加载本机姿态模型…':'请允许摄像头访问。画面只在浏览器内分析。')
    try{
      if(kind==='camera'){
        const s=input||await navigator.mediaDevices.getUserMedia({video:{width:{ideal:1280}},audio:false})
        if(serial!==job){s.getTracks().forEach(t=>t.stop());return}
        trackStream=s
        s.getVideoTracks()[0].onended=()=>{if(serial===job)fail('摄像头已断开，识别已停止。')}
        video.srcObject=s
        await video.play()
        if(serial!==job)return
      }else{
        objectURL=URL.createObjectURL(input)
        video.src=objectURL
      }
      failedTimer=setTimeout(()=>{if(serial===job)fail('启动超时，请检查设备、视频格式与模型文件。')},18000)
      createWorker(serial)
    }catch{
      if(serial===job)fail(kind==='camera'?'无法打开摄像头，请检查权限和设备占用，或改用本地视频。':'无法打开视频或识别模型。')
    }
  }
  function marker(key){
    if(mode===key){mode='';buttons();return}
    if(source==='file'&&!paused)pause()
    mode=key;drag=null;buttons()
    if(view.getBoundingClientRect().top<0)view.scrollIntoView({block:'center'})
  }
  const point=e=>{
    const rect=canvas.getBoundingClientRect()
    return {x:clamp((e.clientX-rect.left)/rect.width,0,1),y:clamp((e.clientY-rect.top)/rect.height,0,1)}
  }
  function box(to){
    return {left:Math.min(drag.x,to.x),right:Math.max(drag.x,to.x),top:Math.min(drag.y,to.y),bottom:Math.max(drag.y,to.y)}
  }
  canvas.onpointerdown=e=>{
    if(!mode)return
    drag=point(e)
    canvas.setPointerCapture(e.pointerId)
  }
  canvas.onpointermove=e=>{
    if(!drag||!mode)return
    const pos=point(e)
    draw(canvas,$('show-pose').checked?points:[],{...marks,...(mode==='rail'?{rail:pos.y}:{zone:box(pos)})})
  }
  canvas.onpointerup=e=>{
    if(!drag||!mode)return
    const pos=point(e)
    if(mode==='rail')marks.rail=round(clamp(pos.y,.05,.95))
    else{
      const rect=box(pos)
      if(rect.right-rect.left<.04||rect.bottom-rect.top<.04){
        drag=null;paint();message('请拖出更大的矩形区域。',true);return
      }
      marks.zone=rect
    }
    mode='';drag=null;buttons();resetAnalysis()
    message('标记已生效。'+(paused?'点击播放继续分析。':'切换来源后需重新标记。'))
  }
  canvas.onpointercancel=()=>{drag=null;paint()}
  $('mark-rail').onclick=()=>marker('rail')
  $('mark-zone').onclick=()=>marker('zone')
  $('clear-lines').onclick=()=>{mode='';marks={};drag=null;buttons();resetAnalysis();message('已清除床栏线和危险区域。')}
  $('use-camera').onclick=()=>{soundReady();begin('camera')}
  $('use-file').onclick=()=>{$('motion-file').click()}
  $('motion-file').onchange=e=>{
    const file=e.target.files[0]
    if(file){soundReady();begin('file',file)}
    e.target.value=''
  }
  $('stop-motion').onclick=stop
  $('show-pose').onchange=paint
  $('play-tone').onchange=soundReady
  root.querySelectorAll('[data-sample]').forEach(el=>el.onclick=()=>{soundReady();begin('sample',el.dataset.sample)})
  $('play-file').onclick=()=>{
    if(!paused)return pause()
    if(stage==='回放结束'){
      elapsed=0
      if(source==='file')video.currentTime=0
      resetAnalysis()
    }
    play()
  }
  $('position').oninput=e=>{
    elapsed=Number(e.target.value)*1000
    start=performance.now()-elapsed
    if(source==='file')video.currentTime=elapsed/1000
    if(paused)status('已暂停')
    resetAnalysis()
    if(source==='sample')points=trajectory(sample,elapsed)
    paint();setPlayback()
  }
  video.onloadeddata=initialize
  video.onresize=()=>{
    if(ready && source!=='sample' && video.videoWidth && (canvas.width!==video.videoWidth || canvas.height!==video.videoHeight)){
      size(video.videoWidth,video.videoHeight)
      marks={};drag=null;mode='';resetAnalysis();buttons()
      message('画面尺寸已改变，请重新标记床栏线和危险区。',true)
    }
  }
  video.onended=()=>{if(source==='file')finish()}
  video.onerror=()=>{if(source==='file'&&video.error)fail('浏览器无法解码此视频，建议使用 MP4（H.264）或 WebM。')}
  function visibility(){
    if(!ready)return
    if(document.hidden){
      if(source==='file'||source==='sample')pause()
      else status('后台暂停')
      resetAnalysis()
    }else if(!paused){
      lastResult=performance.now()
      status('识别中')
    }
  }
  document.addEventListener('visibilitychange',visibility)
  resizeObserver=new ResizeObserver(fit)
  resizeObserver.observe(view)
  size(1280,720);paint();buttons();showRules()
  if(stream){soundReady();begin('camera',stream)}
  return ()=>{
    active=false
    document.removeEventListener('visibilitychange',visibility)
    resizeObserver.disconnect()
    stop()
    ctx?.close()
  }
}
