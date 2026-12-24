'use strict'
const $ = selector => document.querySelector(selector)
const $$ = selector => [...document.querySelectorAll(selector)]
const icon = name => '<svg aria-hidden="true" viewBox="0 0 24 24"><use href="#'+name+'"/></svg>'
$$('[data-i]').forEach(i=>i.innerHTML=icon(i.dataset.i))
$$('[title]').forEach(el=>el.setAttribute('aria-label',el.title))
const repository=$('.repo').href
const sourceURL=p=>repository+'/tree/main/projects/'+p.folder
const projectHash=p=>'#projects/'+p.code.toLowerCase()
const projectByCode=code=>projects.find(p=>p.code===code)
const homeTitle=document.title
function resumeHTML(){
 const selected=['CAMPUS','CARGO','CARE','SITE'].map(projectByCode)
 return '<div class="micro"><b class="hatch"></b>CURRICULUM VITAE</div><h2>刘胤峰</h2>'+
 '<div class="role">全栈开发 / Java 后端 · 2028 届</div>'+
 '<h4>教育经历</h4><p>上海建桥学院 · 计算机科学与技术 · 本科<br>校级二等奖学金 · 蓝桥杯省赛三等奖</p>'+
 '<h4>技术方向</h4><p>用 Java 和 Python 开发 Web 应用，用 SQL 管理业务数据。也在探索计算机视觉与 Three.js 交互可视化。</p>'+
 '<h4>代表项目</h4>'+selected.map(p=>'<div class="item"><a href="'+projectHash(p)+'">'+p.name+' ↗</a><small>'+p.stack+'</small><p>'+p.summary+'</p></div>').join('')+
 '<a class="cut" href="'+repository+'" target="_blank" rel="noopener noreferrer">在 GitHub 查看全部项目 ↗</a>'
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
  reveal('.intro .micro,.intro h1,.subtitle,.education,.hero-links',50)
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
 const hidden=home.classList.toggle('clean')
 $('#hide').setAttribute('aria-pressed',hidden)
 $('#hide').title=hidden?'显示界面':'隐藏界面'
 $('#hide').setAttribute('aria-label',$('#hide').title)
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
for(const [key,id] of [['#nav','#menu'],['#settings','#options']]){
 $(key).onclick=e=>{
  let opening=$(id).hidden
  closeMenus();$(id).hidden=!opening;$(key).setAttribute('aria-expanded',opening)
  if(opening&&e.detail===0)$(id).querySelector('a,input').focus()
 }
}
document.addEventListener('click',e=>{
 if(!e.target.closest('#nav,#settings,#options'))closeMenus()
})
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
$('#auto').onchange=e=>{
 homeView.auto=e.target.checked
 homeView.invalidate()
}
$('#motion').onchange=e=>{
 document.body.classList.toggle('still',!e.target.checked)
 homeView.motion=e.target.checked
 homeView.invalidate()
 if(projectView)projectView.motion=e.target.checked
}
$('#zoom').oninput=e=>{homeView.zoom=e.target.value/100;homeView.invalidate()}
const serial=n=>String(n).padStart(2,'0')
let showingShots=false, frame=0, builtModel=-1
const lightbox=$('#lightbox')
const localFile=location.protocol==='file:'
const shareLabel=localFile?'复制源码链接':'复制链接'
let shareTimer
function resetShare(){
 clearTimeout(shareTimer)
 $('#share span').textContent=shareLabel
}
function currentProjectHash(){
 const path=projectHash(projects[projectIndex])
 return showingShots?path+'/screens/'+(frame+1):path
}
function writeProjectLink(){
 resetShare()
 history.replaceState(null,'',currentProjectHash())
}
$('#share').onclick=async()=>{
 const url=localFile?sourceURL(projects[projectIndex]):new URL(currentProjectHash(),location.href).href
 try{
  await navigator.clipboard.writeText(url)
  $('#share span').textContent='已复制'
  clearTimeout(shareTimer)
  shareTimer=setTimeout(resetShare,1800)
 }catch{
  window.prompt('请复制项目链接',url)
 }
}
function loadProject(n,updateLink=true,initialFrame=0){
 reveal('article h3,.switch h4,article p,#tags',35)
 $('article').scrollTop=0
 projectIndex=(n+projects.length)%projects.length
 const p=projects[projectIndex]
 frame=Number.isInteger(initialFrame)&&initialFrame>=0&&initialFrame<p.screens.length?initialFrame:0
 document.title=p.name+' · 刘胤峰作品集'
 $('#sourceLink').href=sourceURL(p)
 $('#sourceLink').setAttribute('aria-label','在 GitHub 查看'+p.name+'源码（新标签页）')
 if(!updateLink)resetShare()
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
$('#tabs').innerHTML=projects.map(p=>'<button title="'+p.name+'" aria-label="'+p.name+'"><img alt="" loading="lazy" src="assets/project'+p.model+'.webp"><span>'+p.label+'</span></button>').join('')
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
 $('#content h2').id='dialog-title'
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
 $('#medium').textContent=showingShots?'运行截图':'项目模型'
 $('#pnum').textContent=(showingShots?'UI-':'MDL-')+serial(projectIndex+1)
 $('#showShots').setAttribute('aria-pressed',showingShots)
 $('#showShots').innerHTML=showingShots?'<i>'+icon('cube')+'</i>返回模型':'<i>'+icon('picture')+'</i>运行截图 <small>'+serial(p.screens.length)+'</small>'
 if(showingShots){
  if(projectView)projectView.enabled=false
  selectFrame(frame,false)
  return
 }
 if(!projectView){
  projectView=makeViewer($('#object'),true)
  projectView.motion=$('#motion').checked
  refreshTools()
 }
 projectView.enabled=true
 if($('#projects').classList.contains('noGL'))$('#medium').textContent='模型预览'
 if(builtModel!==p.model){
  projectView.build(p.model)
  builtModel=p.model
 }else projectView.invalidate()
}
$('#showShots').onclick=()=>{setMedium(!showingShots);writeProjectLink()}
function selectFrame(n,updateLink=true){
 const {name,screens}=projects[projectIndex]
 frame=(n+screens.length)%screens.length
 const [file,label,caption]=screens[frame],path='assets/'+file+'.png'
 const count=serial(frame+1)+' / '+serial(screens.length)
 const showImage=el=>{
  el.alt=name+' · '+label
  if(el.getAttribute('src')!==path)el.src=path
 }
 if(showingShots){
  if(updateLink)writeProjectLink()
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
 modal('<div class="micro"><b class="hatch"></b>'+p.code+' / '+serial(projectIndex+1)+'</div><h2>'+p.name+'</h2>'+
  '<div class="tech">'+p.stack+'<a href="'+sourceURL(p)+'" target="_blank" rel="noopener noreferrer">GitHub 源码 ↗</a></div>'+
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
$('#stack').innerHTML=skills.map(([codes,name,tech,desc],i)=>{
 const links=codes.map(projectByCode).map(p=>'<a href="'+projectHash(p)+'">'+p.name+' ↗</a>').join('')
 return '<details name="stack" '+(i===0?'open':'')+'><summary>0'+(i+1)+' &nbsp; '+name+'</summary><p><b>'+tech+'</b></p><p>'+desc+'</p><div class="related">'+links+'</div></details>'
}).join('')
function skillDial(n){
 $('.dial').style.setProperty('--bearing',n*72+'deg')
 $('.dial svg').innerHTML=skills.map((s,k)=>'<circle cx="0" cy="0" r="'+(76+9*k)+'" fill="none" stroke="'+(n===k?'#ffe100':'#a9afbb')+'" stroke-width="'+(n===k?5:1)+'" pathLength="100" stroke-dasharray="'+(47+k*9)+' 100" transform="rotate('+(k*31+n*48)+')"/>').join('')
 animateUI('.dial svg',[{rotate:'-30deg',opacity:.32},{rotate:'0deg',opacity:1}],620)
 animateUI('.dial b',[{opacity:0,translate:'0 8px'},{opacity:1,translate:'none'}])
 animateUI('details[open] p',[{opacity:0,translate:'0 -5px'},{opacity:1,translate:'none'}],300,35)
 const labels=skills[n][2].split(' · ').slice(0,2)
 $('.dial b').style.setProperty('--fit',Math.min(1,6/Math.max(...labels.map(s=>s.length))))
 $('.dial b').innerHTML=labels.map(s=>s.toUpperCase()).join('<br>')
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
 const previous=page
 const [hash,slug,view,shot]=location.hash.slice(1).split('/')
 page=['projects','skills','resume'].includes(hash)?hash:'home'
 document.title=page==='home'?homeTitle:$('#'+page+' h2').textContent+' · 刘胤峰作品集'
 closeMenus()
 if(home.classList.contains('clean'))toggleUI()
 if(lightbox.open)lightbox.close()
 if($('dialog').open)$('dialog').close()
 $$('main,section').forEach(s=>s.hidden=s.id!==page)
 $('.subnav').hidden=$('body>.close').hidden=page==='home'
 $$('.subnav a').forEach(a=>{
  const active=a.hash==='#'+page
  a.classList.toggle('active',active)
  if(active)a.setAttribute('aria-current','page')
  else a.removeAttribute('aria-current')
 })
 if(homeView)homeView.enabled=page==='home'
 if(projectView)projectView.enabled=false
 if(page==='home'&&!homeView){
  homeView=makeViewer($('#world'))
  homeView.motion=$('#motion').checked
  homeView.onAngle=n=>{$('.azimuth').style.transform='rotate('+(-n)+'deg)';$('output').textContent=String(n).padStart(3,'0')+'°';$('#angle').value=n}
  loadScene(0);setMode(0)
 }else if(page==='projects'){
  showingShots=view==='screens'
  const requested=projects.findIndex(p=>p.code.toLowerCase()===slug)
  loadProject(Math.max(0,requested),false,Number(shot)-1)
 }
 if(previous&&previous!==page){
  const heading=$('#'+page+' :is(h1,h2)')
  heading.tabIndex=-1
  heading.focus({preventScroll:true})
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
  else{
   if(!$('#menu').hidden)$('#nav').focus()
   if(!$('#options').hidden)$('#settings').focus()
   closeMenus()
  }
  return
 }
 if(e.target.matches('input')||!$('#menu').hidden||!$('#options').hidden)return
 if(page==='home'&&e.key.toLowerCase()==='n'&&!home.classList.contains('noGL'))lighting()
 if(e.key.toLowerCase()==='p'&&page!=='projects')location.hash='projects'
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
  const diff=e.key==='ArrowLeft'?-1:1
  if(page==='home')loadScene(current+diff)
  if(page==='projects'){
   if(showingShots&&!e.shiftKey)selectFrame(frame+diff)
   else loadProject(projectIndex+diff)
  }
  if(page==='resume')flip(turn+diff*180)
 }
})
navigate()
