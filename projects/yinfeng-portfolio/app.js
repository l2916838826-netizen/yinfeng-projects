'use strict'
const $ = selector => document.querySelector(selector)
const $$ = selector => [...document.querySelectorAll(selector)]
const icon = name => '<svg aria-hidden="true" viewBox="0 0 24 24"><use href="#'+name+'"/></svg>'
$$('[data-i]').forEach(i=>i.innerHTML=icon(i.dataset.i))
$$('[title]').forEach(el=>el.setAttribute('aria-label',el.title))
const projects = [
 {model:4,name:'伴我童行 · 智能居家看护',code:'CARE',stack:'Python / SQLite / MediaPipe / JavaScript',
  desc:'婴幼儿居家看护 Web 原型。家长可以标记床栏和危险区域，回看触发提醒的动作，并记录处理结果。',
  points:['在浏览器中用 MediaPipe 提取人体关键点。通过连续帧中的膝部越线、髋部上移等变化，识别疑似翻爬和跌倒。原始视频留在本机。',
          '区分摄像头实时提醒与演示复核。视频回放和模拟轨迹只产生待复核记录，可查看触发依据、持续时间和连续帧数。',
          '使用 Python 和 SQLite 保存告警、睡眠和喂养记录，支持七日趋势与数据导出。提供安抚声音和传感器特征模拟。'],
  summary:'在浏览器端使用 MediaPipe 分析人体姿态，结合床栏标线和连续帧判断疑似翻爬。用 Python 和 SQLite 实现告警复核、成长记录及趋势统计。',
  note:'这是使用通用姿态模型的演示原型，尚未经过真实婴幼儿危险场景验证，可能误报或漏报，不能替代成人看护。兔耳摄像头为作品展示模型。',
  screens:[['care-motion','翻爬识别','模拟轨迹中，膝部越过床栏线，系统标出触发动作。'],['care-review','告警复核','查看触发时长、连续帧数和动作依据，再决定是否标记误报。'],['care-home','守护首页','用演示数据展示睡眠、活动和环境记录。']]},
 {model:5,name:'明理 · 数学推理助手',code:'MATH',stack:'Python / SymPy / Tkinter / Matplotlib',
  desc:'离线数学推理工具。输入公式和已知条件，先看可以使用的定理与理由，再逐步推导或检查反例。',
  points:['为常见代数与微积分表达式编写解析规则，支持隐式乘法、根式和部分 LaTeX 语法。约分后保留原分母的非零限制。',
          '结合 SymPy 检查符号与取值范围。例如判断 x + 1/x ≥ 2 时，缺少条件可得到反例 x = −1。加上 x > 0 后可以使用均值不等式。',
          '用 Tkinter 和 Matplotlib 排版公式，支持带入下一步、返回上一步与复制推理过程。通过独立计算进程处理复杂表达式。'],
  summary:'编写公式解析与定理匹配规则，结合 SymPy 检查定义域、寻找反例。用 Tkinter 和 Matplotlib 呈现分步推理，打包为离线 Windows 程序。',
  note:'适用于常见实数初等代数和微积分。未找到反例时，程序不会据此判定命题成立。计算器为作品展示模型。',
  screens:[['math-preview','推理工作台','输入 x + 1/x ≥ 2 和条件 x > 0，对比均值不等式与作差法。']]},
 {model:0,screens:[["cargo-routes","物流地球","在三维地球上查看跨境线路，选中节点可查看转运信息。"],["cargo-ops","运营看板","查看运单量、待处理任务、订单录入趋势与流程进度。"],["cargo-orders","订单审核","筛选待审核的演示订单，核对目的地、申报货值和接入时间。"]],
  summary:'开发订单、仓储、运输和计费模块，使用 Three.js 展示物流线路。编写并通过 40 项单元测试，修复重复计费和异常行中断整批导入的问题。',name:'跨境电商物流管理系统', code:'CARGO', stack:'Python / SQLite / JavaScript / Three.js',
  desc:'从下单到清关，串联出口物流的九个业务模块。在 3D 地球上查看物流网络，按运单追踪每一批货物。',
  points:['用 Python 实现 REST 接口，按角色和数据范围控制访问权限。公开地图只展示汇总后的线路信息。','用状态机记录入库到出库的六个步骤，建立账单锁定和差异审批流程，避免重复计费。','编写并通过 40 项单元测试，修复数据库连接未释放和 CSV 异常行中断整批导入的问题。']},
 {model:1,screens:[["vision-demo","示例识别","程序为六种图形画出边界框，逐项列出颜色、置信度和位置。"],["vision-contours","轮廓测试","同一张测试图中，程序分别识别出倾斜的椭圆、矩形和圆形。"]],
  summary:'用 OpenCV 完成轮廓检测、多边形逼近和颜色分类，通过 MediaPipe 提取指尖关键点，实时识别手势构成的几何图形。',name:'图形与颜色识别',code:'VISION',stack:'Python / OpenCV / MediaPipe / NumPy',
  desc:'让摄像头读懂指尖围出的形状。支持图片、实时视频和命令行输入，标注图形的种类、位置与颜色。',
  points:['用轮廓检测和多边形逼近识别圆、椭圆与多种多边形，计算中心点、包围盒和面积。','在 HSV 颜色空间内区分 11 类颜色，用 MediaPipe 提取双手关键点，实时标注指尖构成的凸多边形。','同时提供图形界面与命令行，支持 JSON 输出和包含中文的图片路径。']},
 {model:2,screens:[["lift-plan","训练计划","按四周周期安排训练，列出每个动作的工作重量、组数和次数。"],["lift-train","组间记录","对照深蹲动作示范，记录本组次数、重量和主观用力程度。"],["lift-recover","恢复趋势","根据演示训练记录，对比继续训练与休息两种安排下的疲劳预测。"]],
  summary:'根据单次最大重量和杠铃片增量生成四周训练计划，结合主观疲劳与训练负荷估算恢复趋势，支持 Excel 日报导入导出。',name:'力练 · 训练与恢复管理',code:'LIFT',stack:'Python / PySide6 / SQLite / openpyxl',
  desc:'一款离线力量训练工具。输入单次最大重量，生成四周课表，记录每一组训练并对比不同恢复计划。',
  points:['按基础量、渐进、重训、减量编排四周训练，结合杠铃片增量取整。修改最大重量后只重算还没完成的训练。','结合专注度、疲劳、压力、酸痛和逐组负荷估算恢复趋势，比较按计划训练与减量休息两种情景。','通过 Excel 导入和导出每日记录，保留未练组。用 PyInstaller 打包成本地桌面程序。']},
 {model:3,screens:[["campus-courses","在线选课","查看上课时间与课程余量，可直接选课或填写课程号和教师账号。"],["campus-home","我的课程","学生端汇总已选课程、学分与成绩。画面中的成绩来自演示数据。"],["campus-admin","课程维护","管理员维护开课信息、任课教师、选课容量和上课安排。"]],
  summary:'开发学生选课、教师成绩录入和管理员课程维护功能。通过会话校验与 URL 权限隔离区分三类角色，用 SQL Server 保存选课记录。',name:'JavaEE 学生选课系统',code:'CAMPUS',stack:'Java / Servlet / JSP / SQL Server',
  desc:'一套面向学生、教师与管理员的选课系统。把选课、课程维护和成绩录入放进同一个 Web 应用。',
  points:['学生可以从课程表选择课程，或输入课程号与教师账号完成选课，并查看学分和成绩。','教师按课程管理学生成绩，管理员维护开课时间、容量、教室与开放状态。','通过会话校验与 URL 权限隔离区分三类身份，用 SQL Server 保存选课记录。']}
]
const skills=[
 ['后端开发','Java · Python','用 Servlet、JSP 和 JDBC 实现选课流程，用 Python 编写物流管理系统的 REST 接口与权限校验。'],
 ['前端与可视化','JavaScript · HTML · CSS · Three.js','开发响应式单页管理台，在三维地球上展示跨境运输线路与物流节点。'],
 ['数据管理','SQLite · SQL Server','设计关系模型、主外键及完整性约束，用多表查询、视图和聚合函数生成业务报表。'],
 ['计算机视觉','OpenCV · MediaPipe · NumPy','用 OpenCV 识别图形和颜色，在伴我童行中用 MediaPipe 分析连续姿态，识别膝部越线和髋部上移等动作。'],
 ['工程实践','Git · unittest · PyInstaller','为物流系统和明理编写单元测试，使用 PyInstaller 将明理与力练打包为可离线运行的桌面程序。']
]
function resumeHTML(){
 return '<div class="micro"><b class="hatch"></b>PUBLIC SOURCE EDITION</div><h2>个人简历附件已移除</h2><div class="role">隐私保护说明</div>'+
 '<p>公开源码版只保留作品集界面与项目展示，不包含个人简历 PDF、内嵌简历数据、邮箱、电话或其他直接联系方式。</p>'+
 '<p>本页用于保持界面交互完整；如需查看简历内容，请使用本地私有版本。</p>'
}
function clock(){
 const t=new Date()
 $('time').textContent=t.toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',hour12:false})
}
clock();setInterval(clock,10000)
const scenes=[['OBSERVATORY','云端观测站'],['CROSSING','跨海大桥'],['DATA CENTER','数据中心']]
let current=0, projectIndex=0, page='', homeView, projectView, ctx, sound=false
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
$('#motion').checked=!reduced

// A family of contour traces cut out the lower half of the solar disc.
function landscape(){
 const target=$('.mountains')
 const {sin,cos,exp}=Math
 const ridge=(x,i)=>147+41*sin(x*.013+i*.08)+14*cos(x*.032)+6*sin(x*.074+i*.05)
  +3*sin(x*.13)+1.3*sin(x*.62+i*.09)-44*exp(-((x-324)**2)/6800)
  -35*exp(-((x-845)**2)/13000)+i*5
 let paths=''
 for(let i=0;i<19;i++){
  let d='M0 '+ridge(0,i)
  for(let x=2;x<=1000;x+=2)d+='L'+x+' '+Math.round(ridge(x,i))
  paths+='<path d="'+d+'V325H0Z" class="ridge r'+i+'"/>'
 }
 target.innerHTML=paths
}
landscape()
const home=$('#home')
function lighting(){
 const on=!homeView.night
 homeView.night=on
 home.classList.toggle('night',on)
 const button=$('#light')
 button.setAttribute('aria-pressed',on)
 button.title=on?'切换日景':'切换夜景'
 button.setAttribute('aria-label',button.title)
 button.innerHTML='<i>'+icon(on?'day':'moon')+'</i>'
 if(homeView.wire||homeView.terrain)setMode(0)
 else homeView.update()
 animateUI('.sun',[{opacity:.42},{opacity:1}],480)
}
$('#light').onclick=lighting

function animateUI(selector,frames,duration=420,step=0){
 if(reduced||!$('#motion').checked)return
 $$(selector).forEach((el,i)=>el.animate(frames,{duration,delay:i*step,fill:'backwards',easing:'cubic-bezier(.16,.78,.3,1)'}))
}
function reveal(selector,delay=0){
 animateUI(selector,[{opacity:0,transform:'translateY(12px)',clipPath:'inset(0 100% 0 0)'},{opacity:1,transform:'none',clipPath:'inset(0)'}],520,delay)
}
function arrive(){
 if(page==='home'){
  reveal('.intro .micro,.intro h1,.subtitle,.primary',55)
  animateUI('.point',[{opacity:0,translate:'0 -16px'},{opacity:1,translate:'0 0'}],480,70)
  animateUI('.sky',[{scale:'.86',opacity:0},{scale:'1',opacity:1}],820)
 }else{
  reveal('#'+page+' .sectionTitle small, #'+page+' h2',58)
  if(page==='projects'){
   animateUI('article',[{translate:'28% 0',opacity:0},{translate:'0',opacity:1}],500)
   reveal('article h3,article .switch,article p',65)
  }
  if(page==='skills')animateUI('details',[{opacity:0,translate:'22px 0'},{opacity:1,translate:'0 0'}],380,60)
  if(page==='resume')animateUI('.badgeBox,.lanyard',[{translate:'0 -32%'},{translate:'0 1.5%',offset:.78},{translate:'0 0'}],680)
 }
}
function playTone(){
 if(!sound)return
 ctx??=new AudioContext()
 const o=ctx.createOscillator(), g=ctx.createGain(),t=ctx.currentTime
 o.frequency.setValueAtTime(920,t);o.frequency.exponentialRampToValueAtTime(510,t+.05)
 g.gain.setValueAtTime(.045,t);g.gain.exponentialRampToValueAtTime(.0001,t+.08)
 o.connect(g).connect(ctx.destination);o.start();o.stop(t+.09)
}
$('#audio').onclick=e=>e.currentTarget.setAttribute('aria-pressed',sound=!sound)
document.addEventListener('click',e=>{if(e.target.closest('button,a,summary'))playTone()})
$('#fullbtn').onclick=async()=>{
 try{
 if(document.fullscreenElement)await document.exitFullscreen()
 else await document.documentElement.requestFullscreen()
 }catch{$('#fullbtn').hidden=true}
}
if(!document.fullscreenEnabled)$('#fullbtn').hidden=true
document.onfullscreenchange=()=>$('#fullbtn').setAttribute('aria-pressed',!!document.fullscreenElement)
function toggleUI(){
 $('#hide').setAttribute('aria-pressed',$('#home').classList.toggle('clean'))
 closeMenus()
}
$('#hide').onclick=toggleUI
$$('nav a').forEach((a,i)=>{
 const ico=['cube','folder','star','id'][i]
 a.innerHTML='<i>'+icon(ico)+'</i>'+a.textContent
})
function closeMenus(){
 $('#options').hidden=$('#menu').hidden=true
 $('#nav').setAttribute('aria-expanded',false)
 $('#settings').setAttribute('aria-expanded',false)
}
for(let [key,id] of [['#nav','#menu'],['#settings','#options']]){
 $(key).onclick=()=>{
  let opening=$(id).hidden
  closeMenus();$(id).hidden=!opening;$(key).setAttribute('aria-expanded',opening)
 }
}
document.addEventListener('click',e=>{
 if(!e.target.closest('#nav,#settings,#options'))closeMenus()
})
$('[data-go]').onclick=()=>location.hash='projects'
function graph(){
 $('.profile svg').innerHTML=[0,1,2].map(k=>{
  let d='M0 36'
  for(let i=0;i<=180;i++){
   const h=Math.sin(Math.PI*i/180)
   let y=36-h*(13+Math.cos(i*.092+current*2)*6+Math.sin(i*.039)*2+Math.sin(i*.44+k)*1.6+k*2+Math.cos(i*1.5)*.7)
   d+='L'+i+' '+y.toFixed(1)
  }
  return '<path d="'+d+'" stroke="currentColor" stroke-width=".7" opacity="'+(.42+k*.24)+'" fill="none"/>'
 }).join('')+'<path stroke="#85878a" stroke-dasharray="2 2" d="M25 2v38M98 2v38M163 2v38"/>'
}
function loadScene(n){
 animateUI('.sceneInfo',[{opacity:.4,translate:'-6px 0'},{opacity:1,translate:'0 0'}],300)
 current=(n+3)%3
 $('#num').textContent='0'+(current+1)
 $('#code').textContent=scenes[current][0]
 $('#sceneName').textContent=scenes[current][1]
 graph()
 homeView.build(current)
}
$('#prev').onclick=()=>loadScene(current-1)
$('#next').onclick=()=>loadScene(current+1)
function setMode(n){
 $('#home').dataset.mode=n
 $$('.modes button').forEach((el,i)=>{
  el.classList.toggle('active',i===n);el.setAttribute('aria-pressed',i===n)
 })
 $('#home').classList.toggle('dark',n===1||n===2)
 $('#home').classList.toggle('night',Boolean(homeView.night)&&n!==1&&n!==2)
 Object.assign(homeView,{wire:n===1,terrain:n===2,split:n===3})
 homeView.update()
}
$$('.modes button').forEach((b,i)=>b.onclick=()=>setMode(i))
$('#angle').oninput=e=>{homeView.yaw=Number(e.target.value);homeView.invalidate()}
$('#resetBtn').onclick=()=>{homeView.reset();$('#auto').checked=false;$('#zoom').value=100;setMode(0)}
$('#auto').onchange=e=>homeView.auto=e.target.checked
$('#motion').onchange=e=>{
 document.body.classList.toggle('still',!e.target.checked)
 homeView.motion=e.target.checked
 if(projectView)projectView.motion=e.target.checked
}
$('#zoom').oninput=e=>{homeView.zoom=e.target.value/100;homeView.invalidate()}
const serial=n=>String(n).padStart(2,'0')
let showingShots=false, frame=0, builtModel=-1
const lightbox=$('#lightbox')
function writeProjectLink(){
 const slug=projects[projectIndex].code.toLowerCase()
 history.replaceState(null,'','#projects/'+slug+(showingShots?'/screens':''))
}
function loadProject(n,updateLink=true){
 reveal('article h3,.switch h4,article p,#tags',35)
 $('article').scrollTop=0
 projectIndex=(n+projects.length)%projects.length
 let p=projects[projectIndex]
 frame=0
 $('article h3').textContent=p.code
 $('.switch small').textContent=serial(projectIndex+1)+' / '+serial(projects.length)
 $('.switch h4').textContent=p.name
 $('article p').textContent=p.desc
 $('#tags').textContent=p.stack
 $$('#tabs button').forEach((el,i)=>{
  el.classList.toggle('active',i===projectIndex)
  el.setAttribute('aria-pressed',i===projectIndex)
 })
 if(updateLink)writeProjectLink()
 populateFrames()
 setMedium(showingShots)
}
$('#tabs').innerHTML=projects.map((p,i)=>'<button title="'+p.name+'" aria-label="'+p.name+'"><img alt="" src="assets/project'+p.model+'.webp"><span data-short="'+['看护','明理','物流','识别','力练','选课'][i]+'">'+serial(i+1)+' / '+p.code+'</span></button>').join('')
$$('#tabs button').forEach((el,i)=>el.onclick=()=>loadProject(i))
$$('.switch button').forEach((el,i)=>el.onclick=()=>loadProject(projectIndex+(i?1:-1)))
function refreshTools(){
 for(let [id,key] of [['#spin','auto'],['#cloud','cloud'],['#wire','wire'],['#split','split']]){
  $(id).classList.toggle('active',projectView[key]);$(id).setAttribute('aria-pressed',projectView[key])
  $(id).onclick=()=>{projectView[key]=!projectView[key]
   if(key==='cloud')projectView.wire=false
   if(key==='wire')projectView.cloud=false
   refreshTools()}
 }
 projectView.update()
}
$('#restore').onclick=()=>{projectView.reset();projectView.cloud=projectView.wire=projectView.split=false;refreshTools()}
function modal(html,showcase=false){
 $('dialog').classList.toggle('showcase',showcase)
 $('#content').innerHTML=html
 $('dialog').showModal();$('#content').scrollTop=0
 animateUI('dialog:not(#lightbox)',[{opacity:0,translate:'0 20px'},{opacity:1,translate:'none'}],290)
}
// The stage, detail sheet and full-screen inspector share one selection.
function populateFrames(){
 const list=projects[projectIndex].screens
 $('#frames').replaceChildren(...list.map((item,i)=>{
  const b=document.createElement('button'),img=new Image()
  img.alt='';img.loading='lazy';img.src='assets/'+item[0]+'.png'
  b.append(img,document.createTextNode(item[1]))
  b.title=item[1]+' · 再次点击放大'
  b.onclick=()=>i===frame?openLightbox():selectFrame(i)
  return b
 }))
}
function setMedium(isGallery){
 showingShots=isGallery
 const p=projects[projectIndex]
 $('#projects').classList.toggle('showing',showingShots)
 $('#object').hidden=$('.objtools').hidden=$('.actions').hidden=showingShots
 $('#gallery').hidden=$('#frames').hidden=!showingShots
 $('#medium').textContent=showingShots?'运行截图':$('#projects').classList.contains('noGL')?'模型预览':'项目模型'
 $('#pnum').textContent=(showingShots?'UI-':'MDL-')+serial(projectIndex+1)
 $('#showShots').setAttribute('aria-pressed',showingShots)
 $('#showShots').innerHTML=showingShots?'<i>'+icon('cube')+'</i>返回模型':'<i>'+icon('picture')+'</i>运行截图 <small>'+serial(p.screens.length)+'</small>'
 projectView.enabled=!showingShots
 if(showingShots)selectFrame(frame)
 else if(builtModel!==p.model){
  projectView.build(p.model)
  builtModel=p.model
 }else projectView.invalidate()
}
$('#showShots').onclick=()=>{setMedium(!showingShots);writeProjectLink()}
function selectFrame(n){
 const {name,screens}=projects[projectIndex]
 frame=(n+screens.length)%screens.length
 const [file,label,caption]=screens[frame],path='assets/'+file+'.png'
 const count=serial(frame+1)+' / '+serial(screens.length)
 const showImage=el=>{
  el.alt=name+' · '+label
  if(el.getAttribute('src')!==path)el.src=path
 }
 if(showingShots){
  showImage($('.capture img'))
  $('.shot-meta small').textContent=count
  $('.shot-meta strong').textContent=label
  $('.shot-meta p').textContent=caption
  $('.shot-meta .browse').hidden=screens.length<2
  animateUI('.capture img',[{opacity:.4,translate:'0 5px'},{opacity:1,translate:'none'}],300)
 }
 if($('dialog').open&&$('.shot-image')){
  showImage($('.shot-image img'))
  $('.shots figcaption').textContent=caption
 }
 for(const row of $$('#frames,.shot-tabs'))Array.from(row.children).forEach((b,i)=>b.setAttribute('aria-pressed',i===frame))
 if(lightbox.open){
  showImage($('.lb-scroll img'))
  $('.lb-head strong').textContent=name+'　/　'+label
  $('.lb-foot output').textContent=count
  $$('.lb-foot .browse button').forEach(btn=>btn.disabled=screens.length===1)
  zoomPhoto(1)
 }
}
$('.detail').onclick=()=>{
 const p=projects[projectIndex]
 const gallery='<figure class="shots"><div class="shot-tabs"></div><button class="shot-image" aria-label="放大运行截图"><img alt=""><span>放大 ↗</span></button><figcaption></figcaption></figure>'
 modal('<div class="micro"><b class="hatch"></b>'+p.code+' / '+serial(projectIndex+1)+'</div><h2>'+p.name+'</h2><p class="tech">'+p.stack+'</p>'+
  gallery+'<h4>项目概述</h4><p>'+p.desc+'</p><h4>实现细节</h4>'+p.points.map((point,i)=>'<p>'+serial(i+1)+' &nbsp; '+point+'</p>').join('')+
  (p.note?'<p class="scope-note">'+p.note+'</p>':''),true)
 for(const [index,[,title]] of p.screens.entries()){
  const button=document.createElement('button')
  button.textContent=title
  button.onclick=()=>selectFrame(index)
  $('.shot-tabs').append(button)
 }
 $('.shot-image').onclick=openLightbox
 selectFrame(frame)
}
const viewport=$('.lb-scroll'), photo=$('.lb-scroll img')
let magnification=1
function zoomPhoto(value,fx=.5,fy=.5){
 if(value>1&&!photo.naturalWidth)return
 magnification=Math.min(4,Math.max(1,value))
 const fit=magnification===1
 viewport.classList.toggle('zoomed',!fit)
 $('.lb-zoom button').disabled=fit
 $('.lb-zoom button:last-child').disabled=magnification===4
 $('.lb-zoom button:nth-child(2)').textContent=fit?'适应':Math.round(magnification*100)+'%'
 $('.lb-hint').textContent=fit?'轻触图片放大':'拖动查看细节'
 if(fit){photo.removeAttribute('style');return}
 const ratio=photo.naturalWidth/photo.naturalHeight
 photo.style.width=Math.min(viewport.clientWidth,viewport.clientHeight*ratio)*magnification+'px'
 viewport.scrollLeft=photo.clientWidth*fx-viewport.clientWidth/2
 viewport.scrollTop=photo.clientHeight*fy-viewport.clientHeight/2
}
function openLightbox(){
 lightbox.showModal()
 selectFrame(frame)
}
$('.capture img').onload=e=>{
 const image=e.currentTarget
 $('.capture').style.setProperty('--ratio',image.naturalWidth/image.naturalHeight)
}
$('.capture').onclick=openLightbox
$('.dismiss').onclick=()=>lightbox.close()
$$('.browse').forEach(bar=>{
 bar.querySelector('button').onclick=()=>selectFrame(frame-1)
 bar.querySelector('button:last-child').onclick=()=>selectFrame(frame+1)
})
$$('.lb-zoom button').forEach((btn,i)=>btn.onclick=()=>zoomPhoto(i===0?magnification/1.5:i===1?1:magnification*1.5))
window.addEventListener('resize',()=>{if(lightbox.open)zoomPhoto(1)})
// Swipe to browse at fit size. Enlarged images use native touch scrolling.
for(const target of [$('.capture'),viewport]){
 let start=null
 target.onpointerdown=e=>{
  if(!e.isPrimary||e.button!==0)return
  start={x:e.clientX,y:e.clientY,left:target.scrollLeft,top:target.scrollTop}
  if(target===viewport&&e.pointerType==='mouse'&&magnification>1)target.setPointerCapture(e.pointerId)
 }
 target.onpointermove=e=>{
  if(!start||target!==viewport||e.pointerType!=='mouse'||magnification===1)return
  target.scrollLeft=start.left+start.x-e.clientX
  target.scrollTop=start.top+start.y-e.clientY
 }
 target.onpointercancel=()=>start=null
 target.onpointerup=e=>{
  if(!start)return
  const dx=e.clientX-start.x,dy=e.clientY-start.y
  start=null
  if(Math.hypot(dx,dy)<9){
   if(target===viewport&&(e.target===photo||magnification>1)){
    const r=photo.getBoundingClientRect()
    zoomPhoto(magnification>1?1:2.5,(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height)
   }
   return
  }
  target.addEventListener('click',e=>e.stopImmediatePropagation(),{capture:true,once:true,signal:AbortSignal.timeout(320)})
  if((target!==viewport||magnification===1)&&Math.abs(dx)>38&&Math.abs(dx)>Math.abs(dy))selectFrame(frame+(dx<0?1:-1))
 }
}
$('dialog .close').onclick=()=>$('dialog').close()
$('dialog').onclick=e=>{if(e.target!==$('dialog'))return
 const r=e.target.getBoundingClientRect()
 if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close()}
$('#read').onclick=()=>modal(resumeHTML())
$('#stack').innerHTML=skills.map(([name,tech,desc],i)=>'<details name="stack" '+(i===0?'open':'')+'><summary>0'+(i+1)+' &nbsp; '+name+'</summary><p><b>'+tech+'</b></p><p>'+desc+'</p></details>').join('')
function skillDial(n){
 $('.dial').style.setProperty('--bearing',n*72+'deg')
 $('.dial svg').innerHTML=skills.map((s,k)=>'<circle cx="0" cy="0" r="'+(76+9*k)+'" fill="none" stroke="'+(n===k?'#ffe100':'#a9afbb')+'" stroke-width="'+(n===k?5:1)+'" pathLength="100" stroke-dasharray="'+(47+k*9)+' 100" transform="rotate('+(k*31+n*48)+')"/>').join('')
 animateUI('.dial svg',[{rotate:'-30deg',opacity:.32},{rotate:'0deg',opacity:1}],620)
 animateUI('.dial b',[{opacity:0,translate:'0 8px'},{opacity:1,translate:'none'}])
 animateUI('details[open] p',[{opacity:0,translate:'0 -5px'},{opacity:1,translate:'none'}],300,35)
 $('.dial b').style.setProperty('--fit',Math.min(1,6/Math.max(...skills[n][1].split(' · ').slice(0,2).map(s=>s.length))))
 $('.dial b').innerHTML=skills[n][1].toUpperCase().split(' · ').slice(0,2).join('<br>')
}
skillDial(0)
$$('details').forEach((el,i)=>el.ontoggle=()=>{if(el.open)skillDial(i)})
let turn=0,start,badge=$('#badge')
function flip(t){
 turn=t
 badge.style.transition='transform '+(reduced||!$('#motion').checked?'0':'.56')+'s cubic-bezier(.2,.65,.22,1)'
 badge.style.transform='rotateZ(4deg) rotateY('+turn+'deg)'
 $('#flip').innerHTML='<i>'+icon('rotate')+'</i>'+(turn%360?'翻到正面':'翻到背面')
}
$('#flip').onclick=()=>flip(turn+180)
badge.onpointerdown=e=>{badge.setPointerCapture(e.pointerId);start=e;badge.style.transition='none'}
badge.onpointerleave=()=>{
 badge.style.setProperty('--shine','-45%')
 if(!start&&!reduced&&$('#motion').checked)flip(turn)
}
badge.onpointermove=e=>{
 if(!start){
  if(e.pointerType==='mouse'&&!reduced&&$('#motion').checked){
   const box=badge.getBoundingClientRect()
   const x=(e.clientX-box.left)/box.width-.5,y=(e.clientY-box.top)/box.height-.5
   badge.style.transition='transform .17s ease-out'
   badge.style.transform='rotateZ(4deg) rotateX('+(-y*14)+'deg) rotateY('+(turn+x*19)+'deg)'
   badge.style.setProperty('--shine',(50+100*x)+'%')
  }
  return
 }
 badge.style.transform='rotateZ(4deg) rotateX('+Math.max(-32,Math.min(32,(start.clientY-e.clientY)/4))+'deg) rotateY('+(turn+(e.clientX-start.clientX)*.85)+'deg)'
}
badge.onpointerup=e=>{
 if(!start)return
 const dx=e.clientX-start.clientX
 flip(turn+(Math.abs(dx)<5?180:Math.abs(dx)<46?0:Math.sign(dx)*180))
 start=null
}
badge.onpointercancel=()=>{start=null;flip(turn)}
badge.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();flip(turn+180)}}
function navigate(){
 let [hash,slug,view]=location.hash.slice(1).split('/')
 page=['projects','skills','resume'].includes(hash)?hash:'home'
 closeMenus()
 if(lightbox.open)lightbox.close()
 if($('dialog').open)$('dialog').close()
 $$('main,section').forEach(s=>s.hidden=s.id!==page)
 $('.subnav').hidden=$('body>.close').hidden=page==='home'
 $$('.subnav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+page))
 if(homeView)homeView.enabled=page==='home'
 if(projectView)projectView.enabled=page==='projects'
 if(page==='home'&&!homeView){
  homeView=makeViewer($('#world'))
  homeView.motion=$('#motion').checked
  homeView.onAngle=n=>{$('.azimuth').style.transform='rotate('+(-n)+'deg)';$('output').textContent=String(n).padStart(3,'0')+'°';$('#angle').value=n}
  loadScene(0);setMode(0)
 }else if(page==='projects'){
  showingShots=view==='screens'
  const requested=projects.findIndex(p=>p.code.toLowerCase()===slug)
  if(!projectView){
   projectView=makeViewer($('#object'),true)
   projectView.motion=$('#motion').checked
   loadProject(Math.max(0,requested),false)
   refreshTools()
  }else if(requested>=0&&requested!==projectIndex)loadProject(requested,false)
  else setMedium(showingShots)
 }
 arrive()
}
window.onhashchange=navigate
window.addEventListener('keydown',e=>{
 if(e.ctrlKey||e.metaKey||e.altKey)return
 if(lightbox.open||$('dialog').open){
  if(lightbox.open||$('.shot-tabs')){
   if(e.key==='ArrowRight'||e.key==='ArrowLeft'){
    e.preventDefault()
    selectFrame(frame+(e.key==='ArrowRight'?1:-1))
   }
   if(lightbox.open&&['+','=','-','0'].includes(e.key))zoomPhoto(e.key==='0'?1:magnification*(e.key==='-'?1/1.5:1.5))
  }
  return
 }
 if(e.key==='Escape'){
  if(page!=='home')location.hash='home'
  else if($('#home').classList.contains('clean'))toggleUI()
  else closeMenus()
 }
 if(e.target.matches('input'))return
 if(page==='home'&&e.key.toLowerCase()==='n'&&!home.classList.contains('noGL'))lighting()
 if(e.key.toLowerCase()==='p')location.hash='projects'
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
  const diff=e.key==='ArrowLeft'?-1:1
  if(page==='home')loadScene(current+diff)
  if(page==='projects')loadProject(projectIndex+diff)
  if(page==='resume')flip(turn+diff*180)
 }
})
navigate()
