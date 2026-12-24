/* Orthographic models, authored in local coordinates. */
const makeViewer = (()=>{
const T=window.THREE, tau=Math.PI*2, {sin,cos}=Math
const white=0xf6f5ef,gray=0xb1b4b6,steel=0x666e78,black=0x292f38,ink=0x131820,yellow=0xffdc00
let parts,L,seed
function random(){seed=seed*16807%2147483647;return seed/2147483647}
function put(g,x,y,z,c,ry=0,rz=0,rx=0,edge=true){
 g.rotateX(rx);g.rotateZ(rz);g.rotateY(ry);g.translate(x,y,z)
 parts.push({g,c,l:L,edge})
}
function box(x,y,z,w,h,d,c=white,ry=0,rz=0,rx=0,edge=true){put(new T.BoxGeometry(w,h,d),x,y,z,c,ry,rz,rx,edge)}
function cyl(x,y,z,r,h,c=white,n=24,rx=0){put(new T.CylinderGeometry(r,r,h,n),x,y,z,c,0,0,rx)}
function beam(a,b,d,c){
 const u=new T.Vector3(...a),v=new T.Vector3(...b),m=u.clone().lerp(v,.5),g=new T.BoxGeometry(d,d,u.distanceTo(v))
 g.lookAt(v.sub(u));put(g,m.x,m.y,m.z,c)
}
 function plate(x,y,z,w,h,d,c,r=.1){
  let a=w/2,b=h/2
  let path=new T.Shape()
  path.moveTo(r-a,-b);path.lineTo(a-r,-b);path.quadraticCurveTo(a,-b,a,r-b)
  path.lineTo(a,b-r);path.quadraticCurveTo(a,b,a-r,b)
  path.lineTo(r-a,b);path.quadraticCurveTo(-a,b,-a,b-r)
  path.lineTo(-a,r-b);path.quadraticCurveTo(-a,-b,r-a,-b)
  put(new T.ExtrudeGeometry(path,{depth:d,bevelEnabled:true,bevelSize:.027,bevelThickness:.029,bevelSegments:2,curveSegments:4}),x,y,z-d/2,c)
 }
function ring(x,y,z,r,d,c,ry=0,rx=0){
 put(new T.TorusGeometry(r,d,8,64),x,y,z,c,ry,0,rx)
}
function glassCap(x,y,z,r,depth,c){
 put(new T.SphereGeometry(1,44,24).scale(r,r,depth),x,y,z,c,0,0,0,false)
}
function fastener(x,y,z,r=.056){
 cyl(x,y,z,r,.038,steel,12,Math.PI/2)
 box(x,y,z+.019,r*1.42,r*.24,.01,ink,0,.74)
}
function island(x,z,y,r,n,aspect=1){
 const phase=random()*tau
 for(let j=0;j<n;j++){
  L=-Math.floor((n-1-j)/6)
  let rr=r*(1-j/n*.73), s=new T.Shape()
  for(let i=0;i<100;i++){
   let a=i*tau/100,rad=rr*(1+.112*sin(3*a+phase)+.08*cos(5*a+phase)+.039*sin(9*a+j*.08)+.021*cos(14*a+phase)+.014*cos(20*a))
   let X=rad*cos(a)+j*.018,Z=rad*sin(a)*aspect
   if(i)s.lineTo(X,Z);else s.moveTo(X,Z)
  }
  s.closePath()
  let h=y-(n-j)*.185
  put(new T.ExtrudeGeometry(s,{depth:.185,bevelEnabled:false}),x,h,z,j===5||j===6&&n>20?yellow:j<5?gray:j%6===0?0xd4d6d6:0xe9e9e4,0,0,-Math.PI/2)
 }
 L=0
}
function mast(x,y,z,h=1){
 cyl(x,y+.16,z,.115,.32,steel,8)
 cyl(x,y+h*.5,z,.034,h,yellow,8)
 cyl(x,y+h+.1,z,.018,.2,black,6)
}
function unit(x,y,z,w,h,d){
 box(x,y+h/2,z,w,h,d)
 box(x,y+h-.23,z,w+.04,.32,d+.04,steel)
 box(x,y+h,z,w+.13,.15,d+.12)
 box(x-.06,y+h+.19,z,w*.64,.3,d*.6,gray)
 if(random()>.24)mast(x-.1,y+h+.29,z,random()+.25)
 box(x+w*.27,y+.54*h,z+d/2,w*.13,h*.68,.04,gray)
 const lit=random()>.52
 if(lit)box(x,y+h-.2,z+d*.5+.031,w*.4,.1,.04,yellow)
 if(h<1.5)return
 const levels=Math.min(6,Math.floor((h-.35)/.29))
 for(let i=0;i<levels;i++){
  const yy=y+h-.53-i*.28
  box(x-w*.13,yy,z+d/2+.008,w*.47,.087,.03,(lit&&i%3===0)?panel:glass)
  if(i<3)box(x+w/2,yy,z,d*.045,.1,d*.54,i%3===0?panel:steel)
 }
 box(x-w*.443,y+h*.49,z+d/2,.058,h*.79,.057,steel)
 if(w>.92){
  box(x+.094,y+h+.46,z,w*.4,.29,d*.47,steel)
  box(x+.095,y+h+.64,z,w*.39,.08,d*.48,white)
 }
 if(h>3)box(x+w*.28,y+h*.64,z+d/2+.05,.06,h*.4,.075,yellow)
}
function towers(outer=true){
 L=1
 for(let i=0;i<30;i++){
  let x=random()*14-5,z=random()*-4-3.4
  unit(x,-1,z,.48+random()*.82,1+random()*3.6,.75)
 }
 if(!outer)return
 for(let i=0;i<10;i++){
  let a=i*.64,x=cos(a)*4.4,z=sin(a)*3
  if(z<1.7)unit(x,-.5,z,.9,1.45+random()*1.15,.93)
 }
}
// Blue glass, signal lamps and strip lighting have separate night colours.
const glass=0x597586, beacon=0xff6542, panel=0x94cde2
function gantry(x,y,z,w){
 for(let h of [0,.18])box(x,y+h,z,w,.024,.024,black)
 let posts=Math.ceil(w/.22)
 for(let i=0;i<=posts;i++)box(x-w/2+i*w/posts,y+.09,z,.021,.21,.021,steel)
}
function windowBand(x,y,z,w,h,n){
 box(x,y,z,w,h,.048,glass)
 for(let i=0;i<n;i++){
  const p=x-w/2+(i+.5)*w/n
  box(p,y,z+.033,w/n*.74,h*.87,.027,(i*7+n)%5===1?panel:ink)
 }
}
// A parabolic receiver with a feed horn on three struts.
function dish(x,y,z,r){
 cyl(x,y+.07,z,.48*r,.16,black,18)
 cyl(x,y+.26,z,.22*r,.35,gray,12)
 const pivot=new T.Vector3(x,y+.48,z)
 const axis=new T.Vector3(-.83,.84,.53).normalize()
 const rot=new T.Quaternion().setFromUnitVectors(new T.Vector3(0,1,0),axis)
 const profile=[]
 for(let i=0;i<=8;i++)profile.push(new T.Vector2(i*r/8,r*.32*(i/8)**2))
 for(let i=8;i>=0;i--)profile.push(new T.Vector2(i*r/8,r*(.32*(i/8)**2-.08)))
 const shell=new T.LatheGeometry(profile.reverse(),36)
 shell.applyQuaternion(rot)
 put(shell,...pivot.toArray(),white)
 const rim=new T.TorusGeometry(r,.024,5,36).rotateX(Math.PI/2).applyQuaternion(rot)
 put(rim,...pivot.clone().addScaledVector(axis,r*.315).toArray(),black)
 const apex=pivot.clone().addScaledVector(axis,r*.92)
 for(let i=0;i<3;i++){
  let a=i*tau/3
  const start=new T.Vector3(cos(a)*r,r*.32,sin(a)*r).applyQuaternion(rot).add(pivot)
  beam(start.toArray(),apex.toArray(),.023,steel)
 }
 put(new T.CylinderGeometry(.074,.052,.18,10).applyQuaternion(rot),...apex.toArray(),yellow)
}
function towerTrim(){
 L=3
 // Upper cantilevered service deck and beacons.
 gantry(.74,7.28,.94,2.47)
 windowBand(.72,6.96,.898,2.2,.21,12)
 for(let i of [-.39,1.86]){
  box(i,7.32,.91,.09,.23,.09,steel)
  box(i,7.48,.91,.09,.11,.09,beacon)
 }
 for(let i=0;i<4;i++){
  box(1.88,6.96,-1+i*.48,.06,.12,.32,i===0?yellow:glass)
 }
 for(let [x,h] of [[1.44,1.06],[.38,.52],[-.14,.87]]){
  cyl(x,8.22+h/2,-.79,.022,h,black,8)
  cyl(x,8.22+h,-.79,.034,.09,beacon,8)
 }
 L=2
 box(1.81,5.24,.22,.12,3,.16,black)
 box(1.82,5.29,.22,.123,.91,.16,yellow)
 for(let i=0;i<9;i++)box(1.782,4.2+i*.21,-.53,.08,.045,.84,steel)
 for(let i=0;i<3;i++){
  box(1.22,6.48-i*.086,.78,.32,.042,.075,i?black:yellow)
  box(.027,4.97-i*.19,.91,.22,.084,.1,steel)
 }
 box(-.35,5.27,.57,.18,2.97,.18,steel)
 box(-.35,5.22,.57,.185,1,.185,yellow)
 box(.7,3.71,-.22,3.04,.092,2.93,white)
 gantry(.71,3.79,1.19,2.86)
 box(.71,3.53,1.14,2.75,.038,.065,yellow)
 L=1
 dish(-1.68,3.33,.81,.63)
 windowBand(-1.58,2.78,1.31,1.81,.23,8)
 windowBand(.24,1.73,1.906,5.56,.44,32)
 for(let i=0;i<4;i++){
  box(3.21,2.06,1.44-i*.95,.16,.25,.36,black)
  box(3.3,2.06,1.44-i*.95,.08,.14,.24,yellow)
 }
 for(let i=0;i<3;i++){
  const x=.77+i*.34
  box(x,2.51,1.66,.29,.34,.53,gray)
  for(let k=0;k<4;k++)box(x,2.69,1.49+k*.095,.23,.029,.042,steel)
 }
}
// Service ladders, conduit risers and cable trays on the station's exposed flank.
function serviceDeck(){
 L=2
 for(let z of [-1.05,-.68])box(1.89,5.29,z,.07,2.98,.044,black)
 for(let i=0;i<14;i++)box(1.909,3.96+i*.212,-.866,.081,.034,.42,i%4===0?yellow:gray)
 for(let s of [-1,1]){
  const x=.72+s*1.45
  for(let k=0;k<6;k++)box(x,3.85,-1.64+k*.49,.031,.24,.031,steel)
  box(x,3.969,-.41,.033,.033,2.52,black)
 }
 for(let x of [.035,.35]){
  beam([x,3.93,.924],[x,4.79,.924],.043,steel)
  beam([x,4.79,.924],[x+.12,4.9,.924],.042,steel)
 }
 L=3
 for(let j=0;j<4;j++){
  const x=j*.5-.05
  for(let h of [7.93,8.05,8.17])box(x,h,.151,.231,.039,.062,steel)
  box(x,7.556,.535,.319,.117,.062,j%2?panel:yellow)
 }
 for(let x of [-.45,1.96])beam([x,7.29,-1.21],[.45+x*.43,8.57,-.33],.021,steel)
 L=1
 // Boarding canopy and its two trusses end at the platform, clear of the train.
 for(let i=0;i<4;i++){
  const x=-2.59+i*.72
  box(x,2.125,2.257,.064,1.15,.067,black)
  beam([x,2.31,2.258],[x,2.688,2.64],.047,steel)
  box(x,2.712,2.349,.056,.056,.74,yellow)
 }
 box(-1.52,2.766,2.34,2.42,.053,.751,steel)
 for(let j=0;j<6;j++)box(-2.51+j*.395,2.803,2.34,.34,.023,.62,j%2?glass:0x6f8998)
 box(-1.52,2.698,2.703,2.44,.057,.048,panel)
 box(-2.294,2.416,2.383,.547,.214,.11,black)
 for(let i=0;i<4;i++)box(-2.489+i*.131,2.42,2.447,.073,.087,.026,i===3?yellow:panel)
 for(let i=0;i<5;i++)box(2.751,2.291,1.44-i*.33,.235,.159,.199,steel)
 for(let j=0;j<2;j++){
  const z=1.19-j*.63
  box(2.749,2.485,z,.43,.296,.57,gray)
  cyl(2.751,2.638,z,.18,.044,black)
  for(let q=0;q<3;q++)box(2.752,2.671,z,.324,.041,.063,steel,q*1.047)
 }
}
function trainCar(layer){
 L=layer
 box(0,.265,0,1.22,.39,.64,white)
 box(0,.14,0,1.28,.15,.658,yellow)
 box(0,.33,0,1.248,.21,.66,ink)
 for(let side of [-1,1]){
  box(side*.635,.27,0,.04,.17,.61,black)
  box(side*.65,.17,0,.048,.053,.43,panel)
  for(let j=-2;j<3;j++)box(j*.236,.33,side*.334,.18,.144,.009,j===-1?panel:glass)
  box(side*.46,.19,0,.035,.38,.675,yellow)
 }
 box(0,.463,0,1.01,.08,.55,gray)
 for(let j=-2;j<3;j++)box(j*.165,.53,0,.1,.06,.42,steel)
 for(let x of [-.4,.4])box(x,.047,0,.26,.09,.46,black)
}
function station(){
 island(0,0,1.1,8,20,.88);island(6,.5,1.86,4.3,24);island(-6,1,.01,4,14);island(1,-6,.5,7,16)
 towers()
 L=2
 // Station service hatch, panel seams and lateral vents.
 box(.85,3,1.1,1.66,.84,.12,steel)
 for(let i=0;i<10;i++)box(.13+i*.16,3,1.18,.115,.74,.06,gray)
 for(let i=0;i<4;i++)box(1.74,5.5,-.9+i*.22,.12,2.47,.105,0x878a91)
 box(1.76,6.56,-.56,.09,.15,1.21,yellow)
 box(.28,4.1,.8,.2,.15,.06,steel)
 box(1.24,4.42,.84,.19,.86,.1,gray)
 box(1.25,4.33,.91,.1,.14,.04,black)

 L=1
 box(0,1.03,0,6,.64,4,gray)
 box(0,1.39,0,6.28,.16,4.24)
 box(.24,1.77,0,5.6,.62,3.83,black)
 for(let i=0;i<32;i++)box(-2.48+i*.173,1.77,1.92,.053,.62,.06,i===10?yellow:gray)
 for(let i=0;i<21;i++)box(3.05,1.77,1.85-i*.18,.06,.62,.05,gray)
 box(.1,2.11,0,6.31,.2,4.34)
 box(.2,2.27,0,5.92,.12,4.02,gray)
 for(let i=0;i<16;i++){
  box(-2.78+i*.26,2.47,2,.023,.31,.023,steel)
  box(-2.78+i*.26,2.62,2,.26,.02,.023,black)
 }
 for(let i=0;i<10;i++)box(-2.69+i*.19,2.1,2.185,.09,.19,.04,i%2?yellow:black,0,.52)
 unit(-1.58,2.31,.55,1.94,.68,1.46)
 box(-1.83,3.22,.82,.47,.18,.5,yellow)
 L=2
 box(.71,2.96,-.18,2.69,1.26,2.53)
 box(.71,3.6,-.18,2.91,.17,2.75,steel)
 for(let z of [-1.17,.82])for(let side of [-1,1])beam([.71+side*1.88,2.34,z],[.71+side*.9,4.26,z],.32,gray)
 box(.73,5.26,-.25,2,3.45,2)
 box(.11,5.4,.8,.49,3,.09,gray)
 box(.61,5.32,.83,.44,3.43,.14,black)
 for(let i=0;i<31;i++)box(.61,3.71+i*.103,.912,.36,.036,.029,i===4||i===5?yellow:gray)
 for(let i=0;i<6;i++)box(1.25,5.71+i*.115,.766,.38,.052,.04,steel)
 box(1.71,5.2,.4,.16,3.25,.46,gray)
 box(1.26,5.13,.8,.42,.21,.19,yellow)
 box(.04,5.8,.91,.6,.76,.16)
 box(.04,5.8,1,.31,.44,.04,black)
 box(.04,5.8,1.03,.16,.34,.02,white)
 L=3
 box(.73,6.95,-.25,2.35,.33,2.26,black)
 box(.73,7.17,-.25,2.6,.18,2.5)
 box(.1,7.16,1.02,1,.17,.05,yellow)
 for(let i=0;i<4;i++){
  let x=i*.5-.05
  box(x,7.55,-.22,.44,.73,1.45,[gray,black,steel,white][i])
  box(x,8.02,-.36,.32,.52,1,white)
  mast(x,8.22,-.34,i%2?.9:.46)
 }
 L=1
 for(let [x,y,z] of [[6,1.84,.5],[4,.7,3],[-5,-.1,1],[-3,-.4,5]])unit(x,y,z,.86,.7,.83)
 towerTrim()
 serviceDeck()
 for(let i=0;i<58;i++){
  let x=-15+i*.27,z=3.15+.043*(x+1)**2,rot=Math.atan(-.086*(x+1))
  box(x,1.31,z,.39,.39,1.12,gray,rot)
  for(let d of [-.55,.55]){
   box(x,1.45,z+d,.38,.085,.07,yellow,rot)
   box(x,1.7,z+d,.38,.025,.025,steel,rot)
   box(x,1.6,z+d,.024,.24,.025,steel)
  }
  for(let d of [-.23,.23])box(x,1.51,z+d,.38,.058,.055,black,rot)
  if(i%3===0)box(x,1.264,z+.573,.56,.08,.034,steel,rot)
  if(i%9===5){
   box(x,1.12,z+.61,.45,.15,.045,ink,rot)
   box(x,1.14,z+.637,.28,.04,.012,panel,rot)
   box(x,-.83,z,.35,4,.56)
   box(x,1.02,z,.61,.38,1,steel)
   box(x,.81,z,.48,.12,.7,yellow)
  }
 }
 box(.42,1.38,2.89,.91,.32,1.67,gray)
 box(.41,1.57,2.56,.89,.08,.97,white)
 box(.47,1.72,3.16,.12,.43,1.14,black)
 for(let i=0;i<5;i++)box(.396,1.72,2.72+i*.22,.04,.4,.105,yellow,0,0,.45)
 trainCar(4)
 trainCar(5)
}
function bridge(){
 island(-7,-1,.2,5,14);island(7,0,.62,5,16);island(3,-7,.1,6,14);towers(false)
 L=0
 box(0,-1.68,0,21,.13,9,0xced4d8)
 for(let i=0;i<60;i++)box(random()*7-3.5,-1.605,random()*8-4,random()*.8,.02,.03,white)
 L=1
 for(let x of [-4,3]){
  box(x,0,0,1.45,3.28,3,gray)
  box(x,-1.34,0,1.76,.48,3.29,steel)
  box(x,-1.14,0,1.8,.12,3.35,yellow)
  for(let z of [-1.05,1.05]){
   beam([x,1,z],[x,7,z*.3],.37,white)
   box(x,6.7,z*.31,.41,.38,.41,yellow)
   mast(x,7,z*.3,.9)
   for(let d of [-1,1])for(let i=1;i<12;i++)beam([x,4.6+i*.18,z*.51],[x+d*i*.31,1.55,z],.026,i%3?steel:yellow)
  }
 }
 L=2
 box(0,1.23,0,24,.48,2.35)
 box(0,1.5,0,24,.07,2.14,steel)
 for(let z of [-1.13,1.13])box(0,1.5,z,24,.13,.14,yellow)
 for(let i=-24;i<24;i++){
  box(i*.5,1.556,0,.3,.02,.05)
  for(let z of [-1.13,1.13]){
   box(i*.5,1.7,z,.037,.32,.037,black)
   box(i*.5,1.86,z,.5,.03,.045,steel)
  }
 }
 for(let x of [-4,3]){
  L=1
  for(let k of [-1,1]){
   box(x,6.947,k*.322,.276,.12,.466,black)
   cyl(x,7.98,k*.327,.056,.117,beacon,12)
   for(let i=0;i<4;i++)box(x,-.84+i*.265,k*1.508,1.17,.059,.059,i===1?yellow:steel)
   for(let d of [-1,1])beam([x,.007,k*.85],[x+d*1.61,1.029,k*.85],.156,steel)
  }
  box(x,4.541,0,.258,.22,1.31,gray)
  box(x,4.751,0,.184,.171,1.17,yellow)
 }
 L=2
 for(let k of [-1,1]){
  box(0,1.19,k*1.177,23.997,.177,.047,steel)
  for(let i=-11;i<=11;i++){
   box(i,1.191,k*1.208,.076,.448,.067,gray)
   if(i%3===0){
    box(i,2.133,k*1.147,.053,1.253,.061,black)
    beam([i,2.746,k*1.148],[i,2.865,k*.805],.048,steel)
    box(i,2.86,k*.76,.126,.063,.221,panel)
   }
  }
 }
 for(let i=0;i<4;i++){
  L=i+4
  box(0,.14,0,.92,.22,.37,i%2?yellow:white)
  box(0,.279,0,.57,.13,.33,black)
  box(0,.361,0,.51,.044,.33,i%2?white:yellow)
  for(let j of [-1,1]){
   box(.464,.135,j*.116,.03,.08,.092,panel)
   box(-.464,.13,j*.113,.03,.053,.077,beacon)
  }
 }
}
function dataCenter(){
 island(0,0,.6,9,17);island(5,-5,.2,5,17);towers()
 for(let i=0;i<5;i++){
  L=i+1
  let y=1+i*1.13,w=5.5-i*.5
  cyl(0,y,0,w*.72,.26,white,8)
  cyl(0,y+.5,0,w*.66,.77,black,8)
  cyl(0,y+.8,0,w*.68,.08,yellow,8)
  for(let k=0;k<8;k++){
   const a=(k+.5)*tau/8,r=w*.633
   box(r*sin(a),y+.4,r*cos(a),w*.194,.244,.11,ink,a)
   for(let j=-1;j<=1;j++)box(r*sin(a)+j*.165*cos(a),y+.4,r*cos(a)-j*.165*sin(a),.116,.084,.132,j===1&&i%2?yellow:panel,a)
  }
  for(let j=0;j<64;j++){
   let a=j*tau/64
   box(w*.646*sin(a),y+.44,w*.646*cos(a),.09,.52,.16,j%4?gray:yellow,a)
  }
 }
 L=6;cyl(0,6.65,0,2.1,.39,white,8);cyl(0,7,0,1.42,.44,gray,16);mast(0,7.1,0,1.76);dish(-.86,7.19,.35,.62);dish(.89,7.19,-.35,.48)
 ring(0,6.989,0,1.797,.035,steel,0,Math.PI/2)
 for(let i=0;i<24;i++){
  const a=i*tau/24
  box(1.796*sin(a),6.902,1.796*cos(a),.056,.284,.059,i%3?steel:yellow,a)
  if(i%6===0)cyl(1.797*sin(a),7.135,1.797*cos(a),.054,.209,beacon,10)
 }
 L=1
 for(let i=0;i<5;i++)box(0,.44+i*.12,4.343-i*.135,2.11,.132,.354,i===4?yellow:gray)
 box(0,1.52,3.564,1.82,.883,.541,steel)
 box(0,1.459,3.859,1.22,.824,.083,ink)
 for(let j of [-1,1])box(j*.565,1.462,3.914,.074,.709,.041,panel)
 box(0,1.951,3.691,2,.079,.853,yellow)
}
// The two display models are visual metaphors for the software, built in separate layers.
function monitor(){
 const oval=(x,y,z,w,h,d,c,tilt=0)=>put(new T.SphereGeometry(1,40,26).scale(w,h,d),x,y,z,c,0,tilt,0,false)
 L=-1
 cyl(0,-2.45,0,1.97,.22,ink,64)
 cyl(0,-2.24,0,2.04,.24,white,64)
 cyl(0,-2.10,0,1.92,.10,yellow,64)
 put(new T.CylinderGeometry(1.20,1.93,.52,64),0,-1.80,0,white)
 cyl(0,-1.46,0,.95,.23,black,48)
 for(let i=0;i<22;i++){
  const a=i*tau/22
  box(1.76*sin(a),-1.96,1.76*cos(a),.07,.23,.12,steel,a)
 }
 L=0
 oval(0,.15,0,2.35,1.98,1.84,white)
 oval(0,.14,1.04,2.02,1.58,1.04,ink)
 for(const side of [-1,1]){
  for(let [off,r,d,c] of [[2.27,.75,.27,black],[2.43,.66,.13,yellow],[2.54,.52,.12,white]]){
   put(new T.CylinderGeometry(r,r,d,36),side*off,.12,0,c,0,Math.PI/2)
  }
  for(let j=-2;j<=2;j++){
   put(new T.CylinderGeometry(.045,.045,.07,10),side*2.59,.12+j*.128,0,black,0,Math.PI/2)
  }
 }
 L=1
 // Lens and concentric focusing rings face the viewer.
 for(let [z,r,c] of [[1.94,1.13,steel],[2.03,1.06,black],[2.14,.98,yellow],[2.22,.90,ink],[2.30,.76,steel],[2.37,.68,ink]]){
  cyl(0,.22,z,r,.13,c,56,Math.PI/2)
 }
 for(let i=0;i<36;i++){
  const a=i*tau/36
  box(.94*sin(a),.22+.94*cos(a),2.21,.048,.071,.038,ink,0,-a)
 }
 oval(0,.22,2.44,.56,.56,.145,0x294059)
 oval(.02,.22,2.52,.38,.38,.088,0x0a1421)
 oval(-.12,.39,2.61,.115,.115,.022,0xbce4fa)
 oval(.23,.09,2.6,.046,.046,.02,white)
 for(let x of [-1.37,1.37])oval(x,.17,1.819,.082,.082,.075,x<0?white:yellow)
 L=2
 for(let side of [-1,1]){
  const tilt=-side*.35
  oval(side*1.26,2.37,-.11,.52,1.38,.52,white,tilt)
  oval(side*1.3,2.51,.095,.34,1.01,.365,yellow,tilt)
 }
 // The hinge drum stays with the body when the lens is pulled forward.
 L=0
 for(let s of [-1,1]){
  ring(s*2.60,.12,0,.424,.031,steel,Math.PI/2)
  for(let y=-1;y<=1;y++)for(let z of [-.14,.14])
   put(new T.CylinderGeometry(.04,.04,.06,10),s*2.6,.12+y*.136,z,ink,0,Math.PI/2)
  for(let k=-2;k<=2;k++){
   const a=.73*k
   glassCap(s*(1.37+.11*cos(a)),.18+.135*k,1.846-.069*Math.abs(k),.043,.04,k===0?yellow:0x738c9b)
  }
 }
 for(let y of [-.31,-.16,0,.16,.31])box(0,y+.06,-1.81,.86,.052,.064,steel)
 L=-1
 ring(0,-2.36,0,2.009,.036,steel,0,Math.PI/2)
 plate(0,-2.245,2.036,.61,.106,.045,black,.035)
 box(0,-2.246,2.09,.302,.051,.017,0x67dac3)
 L=1
 ring(0,.22,2.421,.621,.024,0x667f90)
 ring(0,.22,2.548,.411,.019,0x5f92ac)
 for(let i=0;i<8;i++){
  const a=i*tau/8
  fastener(.811*sin(a),.22+.811*cos(a),2.345,.039)
 }
 L=2
 for(let s of [-1,1]){
  put(new T.CylinderGeometry(.39,.43,.21,36),s*.99,1.905,-.11,gray,0,-s*.35)
  put(new T.CylinderGeometry(.398,.425,.09,36),s*1.032,2.004,-.11,black,0,-s*.35)
 }
}
function calculator(){
 // Bevel the keys and the shell so the silhouette survives the small thumbnails.

 L=-1
 plate(0,0,-.33,4.75,6.55,.46,ink,.38)
 plate(0,0,-.08,4.77,6.57,.085,yellow,.38)
 for(let side of [-1,1])for(let j of [-1,1])cyl(side*1.94,j*2.82,-.59,.14,.095,steel,24,Math.PI/2)
 L=0
 plate(0,0,.18,4.75,6.55,.39,white,.38)
 plate(0,-1.02,.412,4.29,3.94,.11,black,.16)
 for(let i=0;i<12;i++)box(-1.86+i*.14,2.94,.413,.071,.17,.04,ink,0,-.4)
 plate(1.46,2.95,.407,1.2,.16,.031,black,.06)
 for(let i=0;i<3;i++)box(1.14+i*.3,2.95,.47,.22,.084,.04,i===0?yellow:steel)
 L=1
 plate(0,1.92,.472,4.32,1.62,.14,ink,.16)
 plate(0,1.92,.579,4.01,1.32,.04,0x97acaa)
 // A sampled parabola and coordinate axes on the LCD.
 box(-.1,1.71,.64,3.39,.026,.018,steel)
 box(-.47,1.91,.64,.027,1.05,.018,steel)
 const f=t=>[t-.47,1.46+.53*t*t,.66]
 for(let i=-18;i<18;i++)beam(f(i/14),f((i+1)/14),.043,ink)
 for(let i=0;i<3;i++)box(1.55+i*.085,2.34,.656,.051,.08+i*.052,.02,ink)
 L=2
 const segments=['abcdef','bc','abged','abgcd','fgbc','afgcd','afgecd','abc','abcdefg','abfgcd']
 function stroke(x,y,angle=0,w=.18,c=white){box(x,y,.795,w,.028,.02,c,0,angle)}
 for(let row=0;row<4;row++)for(let col=0;col<4;col++){
  const x=(col-1.5)*1.015,y=.366-row*.922
  const top=col===3?yellow:row===3?gray:steel
  const digit=['789+','456-','123*','0.=÷'][row][col]
  plate(x,y,.604,.84,.72,.22,top,.105)
  plate(x,y,.742,.76,.64,.024,col===3?yellow:row===3?white:black,.1)
  const color=col===3||row===3?ink:white
  const mark=(u,v,a=0,w=.19)=>stroke(x+u,y+v,a,w,color)
  if(/\d/.test(digit)){
   const seg=segments[+digit]
   for(let [i,ch] of [...'agd'].entries())if(seg.includes(ch))mark(0,.17-i*.17)
   for(let [i,ch] of [...'bcfe'].entries())if(seg.includes(ch))mark(i<2?.095:-.095,i%2?-.086:.086,Math.PI/2,.15)
  }else if(digit==='.'){mark(0,-.12,0,.06)}
  else if(digit==='='){mark(0,-.06,0,.28);mark(0,.06,0,.28)}
  else if(digit==='*'){mark(0,0,.785,.35);mark(0,0,-.785,.35)}
  else{
   mark(0,0,0,.33)
   if(digit==='+')mark(0,0,Math.PI/2,.33)
   if(digit==='÷'){mark(0,.13,0,.064);mark(0,-.13,0,.064)}
  }
 }
 L=1
 for(let i=-5;i<=8;i++)box(i*.218-.47,1.71,.65,.016,i%3?.063:.122,.012,0x536062)
 for(let t of [-.687,.687])glassCap(t-.47,1.71,.693,.054,.034,ink)
 for(let i=-3;i<=3;i++)box(-.47,1.84+i*.15,.655,.072,.012,.011,steel)
 L=0
 for(let s of [-1,1]){
  for(let t of [-1,1])fastener(s*2.18,t*2.99,.407,.073)
  for(let j=0;j<8;j++)box(s*2.401,-.26-j*.219,.177,.057,.076,.328,gray)
  box(s*2.41,1.558,.173,.072,.627,.241,black)
  box(s*2.445,1.658,.173,.043,.291,.154,yellow)
 }
 L=-1
 plate(0,-1.69,-.618,3.52,1.89,.067,black,.125)
 for(let i=0;i<6;i++)box(0,-1.121-i*.107,-.689,1.72,.034,.042,steel)
 for(let s of [-1,1])cyl(1.47*s,-2.32,-.689,.103,.053,gray,16,Math.PI/2)
 // Tilt the calculator back so the keys face the camera.
 for(const p of parts)p.g.rotateX(-.33)
}
// The handle, cast shell, weight badge and rubber foot separate on inspection.
function kettlebell(){
 L=-1
 cyl(0,-2.66,0,1.78,.30,ink,64)
 cyl(0,-2.49,0,1.84,.12,steel,64)
 for(let i=0;i<44;i++){
  const a=tau*i/44
  box(1.78*sin(a),-2.66,1.78*cos(a),.09,.18,.032,black,a)
 }
 L=0
 const profile=[[0,-2.46],[1.77,-2.46],[1.99,-2.24],[2.22,-1.73],[2.31,-1.10],
  [2.30,-.67],[2.18,-.16],[1.95,.29],[1.54,.73],[1.1,.99],[.67,1.08],[0,1.08]]
 put(new T.LatheGeometry(profile.map(([x,y])=>new T.Vector2(x,y)),64),0,0,0,yellow)
 for(const side of [-1,1]){
  cyl(side*1.63,.45,0,.58,.72,black,32)
  cyl(side*1.63,.79,0,.54,.09,steel,32)
 }
 L=1
 const curve=new T.CatmullRomCurve3([[-1.63,.66],[-1.75,1.67],[-1.68,2.35],[-1.29,2.69],
  [-.72,2.76],[.72,2.76],[1.29,2.69],[1.68,2.35],[1.75,1.67],[1.63,.66]]
  .map(([x,y])=>new T.Vector3(x,y,0)))
 put(new T.TubeGeometry(curve,54,.37,24),0,0,0,ink)
 for(const side of [-1,1]){
  cyl(side*1.63,.97,0,.448,.35,black,32)
  cyl(side*1.63,1.09,0,.46,.085,yellow,32)
 }
 for(let k=-10;k<=10;k++)ring(k*.105,2.77,0,.377,.028,Math.abs(k)===10?yellow:black,Math.PI/2)
 L=2
 cyl(0,-.77,2.06,1.28,.44,ink,56,Math.PI/2)
 cyl(0,-.77,2.29,1.15,.052,black,56,Math.PI/2)
 ring(0,-.77,2.33,1.12,.032,steel)
 // Raised seven-segment 24 marking.
 for(const [x,segments] of [[-.38,'abdeg'],[.38,'bcfg']]){
  for(const [i,k] of ['a','g','d'].entries()){
   if(segments.includes(k))box(x,-.68+(i-1)*-.53,2.35,.59,.14,.08,white)
  }
  for(const [k,dx,dy] of [['f',-1,1],['b',1,1],['e',-1,-1],['c',1,-1]]){
   if(segments.includes(k))box(x+dx*.226,-.68+dy*.265,2.35,.14,.45,.08,white)
  }
 }
 for(let i=-2;i<=2;i++)box(i*.15,-1.57,2.35,.082,.165,.062,yellow,0,-.38)
 for(const p of parts)p.g.rotateY(.2)
}
function notebook(){
 // Shell, keyboard and display use independent layers.
 L=-1
 box(0,-1.83,0,6.96,.17,4.42,steel)
 box(0,-1.73,0,7,.06,4.45,yellow)
 for(const s of [-1,1]){
  for(const z of [-1.82,1.82])cyl(3.08*s,-1.96,z,.18,.09,ink)
  for(let j=0;j<9;j++)box(s*3.487,-1.84,-1.76+j*.105,.02,.10,.058,ink)
 }
 L=0
 box(0,-1.61,0,7,.19,4.45,gray)
 box(0,-1.52,-.49,5.95,.08,2.47,ink)
 for(let j=0;j<5;j++)for(let i=0;i<13;i++){
  const space=j===4&&i===6
  if(j===4&&!space&&Math.abs(i-6)<3)continue
  const x=(i-6)*.45,z=-1.41+j*.45
  box(x,-1.45,z,space?2.18:.385,.11,.375,(i===0&&!j)||(j===3&&i===12)?yellow:black)
  if(!space)box(x-.07,-1.388,z-.08,.108,.014,.035,white)
 }
 box(0,-1.50,1.42,2.26,.05,1.22,steel)
 box(0,-1.47,1.42,2.18,.035,1.14,gray)
 box(0,-1.62,2.23,1.52,.08,.018,black)
 for(const s of [-1,1]){
  for(let j=0;j<19;j++)box(s*3.23,-1.5,-1.49+j*.11,.24,.03,.04,steel)
  put(new T.CylinderGeometry(.17,.17,1.05,24),s*2.47,-1.38,-1.97,black,0,Math.PI/2)
 }
 L=1
 plate(0,.77,-1.98,7,4.22,.19,ink,.18)
 plate(0,.77,-2.095,6.98,4.2,.045,steel,.18)
 plate(0,.77,-1.84,6.56,3.71,.04,white)
 glassCap(0,2.73,-1.84,.065,.035,steel)
 // A miniature of the portfolio's skyline and LY monogram.
 box(0,2.31,-1.79,6.55,.32,.05,black)
 for(let i=0;i<3;i++)glassCap(-3+i*.24,2.31,-1.75,.066,.04,i?gray:yellow)
 cyl(1.39,.77,-1.78,1.25,.075,yellow,64,Math.PI/2)
 for(const [x,h] of [[.1,.78],[.7,1.24],[1.33,2.05],[1.93,1.6],[2.52,.92]]){
  box(x,h/2-.76,-1.65,.53,h,.15,black)
  box(x,h-.74,-1.65,.56,.09,.19,steel)
  for(let i=0;i<h*4-1;i++)box(x,h-.97-i*.25,-1.56,.34,.088,.05,i%3?gray:yellow)
 }
 box(1.33,1.52,-1.65,.045,.52,.05,ink)
 box(-2.78,.97,-1.71,.28,1.32,.12,ink)
 box(-2.35,.45,-1.71,1.08,.28,.12,ink)
 for(const side of [-1,1])box(-1.37+side*.23,1.27,-1.71,.30,.95,.12,ink,0,side*-.56)
 box(-1.37,.64,-1.71,.29,.67,.12,ink)
 box(-2.11,-.15,-1.71,1.6,.36,.10,yellow)
 for(let k=0;k<3;k++)box(-2.65+k*.18,-.15,-1.64,.085,.18,.05,ink,0,-.34)
 for(const p of parts)if(p.l===1)p.g.translate(0,1.34,1.98).rotateX(-.19).translate(0,-1.34,-1.98)
}
function project(n){
 if(n===6)return kettlebell()
 if(n===7)return notebook()
 if(n===4)return monitor()
 if(n===5)return calculator()
 if(n===0){
  for(let i=0;i<5;i++){
   L=-1;box(0,-1.55+i*.2,0,6+i*.4,.22,2.1+i*.18,i===0?yellow:ink)
  }
  box(0,-.58,0,7.7,.1,2.75,gray)
  for(let i=0;i<16;i++)box(-3.3+i*.44,-.89,1.305,.22,.091,.06,i%3===0?yellow:gray)
  for(let s of [-1,1]){
   for(let i=0;i<28;i++)box(-3.72+i*.27,-.43,s*1.395,.025,.22,.025,white)
   box(0,-.32,s*1.395,7.52,.032,.032,white)
  }
  for(let i=0;i<3;i++)for(let j=0;j<3;j++)for(let k=0;k<(i===0?1:2);k++){
   L=k+1;let x=-2.69+i*1.75,y=-.08+k*.88,z=(j-1)*.9,c=[steel,white,yellow,gray][(i+j+k)%4]
   box(x,y,z,1.69,.82,.82,c)
   for(let s of [-1,1]){
    box(x+s*.8,y,z+s*.43,.041,.8,.033,steel)
    box(x,y+.422,z+s*.37,1.65,.033,.036,gray)
    for(let door of [-1,1]){
     box(x+s*.852,y,z+door*.29,.042,.715,.025,gray)
     box(x+s*.859,y+.012,z+door*.178,.042,.04,.19,ink)
    }
   }
   if(j===2){
    box(x-.43,y+.183,z+.46,.43,.176,.021,c===white?steel:white)
    for(let n=0;n<3;n++)box(x-.545+n*.095,y+.18,z+.477,.046,.127,.016,c===white?white:ink,0,.36)
   }
   for(let t=-4;t<=4;t++)box(x+t*.16,y+.413,z,.058,.03,.62,c)
   for(let t=-5;t<=5;t++)box(x+t*.139,y,z+.43,.063,.73,.041,c)
   for(let t of [-1,1])box(x+.86,y,z+t*.22,.035,.75,.05,black)
  }
  L=2;box(2.78,.2,0,1.5,1.5,2.27);box(2.78,1,0,1.63,.35,2.62,black);box(2.78,1.22,0,1.8,.12,2.78);mast(2.7,1.28,0,1);mast(2.3,1.28,.8,.6)
  for(let i=0;i<4;i++){
   box(2.2+.38*i,1,0,.035,.32,2.65,gray)
   box(2.2+.38*i,.54,1.145,.22,.16,.06,steel)
   box(3.55,.54,.45-i*.32,.1,.16,.16,black)
  }
  for(let i=0;i<6;i++)box(3.54,-.4+i*.115,-.94,.06,.042,.21,steel)
  box(2.78,-.12,1.14,1.4,.04,.07,gray)
  box(2.51,.09,1.14,.5,.28,.07,yellow)
  for(let i=0;i<5;i++)box(2.35+i*.08,.08,1.18,.035,.27,.04,ink,0,.26)
  box(3.11,.05,1.14,.32,.49,.09,gray)
  cyl(3.16,1.4,-.71,.27,.35,black)
  cyl(3.16,1.59,-.71,.27,.07,yellow)
  // Projected bow, rubbing strakes and safety rail around the forecastle.
  L=-1
  function prow(y,reach,width,depth,c){
   const p=new T.Shape()
   p.moveTo(-3.54,width);p.bezierCurveTo(-4.17,width,-reach,.37,-reach,0)
   p.bezierCurveTo(-reach,-.37,-4.17,-width,-3.54,-width);p.closePath()
   put(new T.ExtrudeGeometry(p,{depth,bevelEnabled:false,curveSegments:12}),0,y,0,c,0,0,-Math.PI/2)
  }
  prow(-1.62,4.09,.96,.22,yellow);prow(-1.43,4.48,1.12,.28,black)
  prow(-1.15,4.78,1.29,.32,ink);prow(-.84,4.92,1.42,.24,black)
  prow(-.61,4.97,1.43,.09,white)
  box(0,-1.27,0,6.9,.071,2.58,yellow)
  for(const side of [-1,1]){
   for(let i=0;i<7;i++){
    const point=(k,h)=>[-3.62-1.28*sin(k*.217),h,1.38*side*cos(k*.217)]
    beam(point(i,-.32),point(i+1,-.32),.031,white)
    beam(point(i,-.32),point(i,-.53),.024,gray)
   }
   cyl(-3.97,-.44,.54*side,.132,.17,steel);cyl(-3.97,-.34,.54*side,.139,.05,yellow)
   for(let i=0;i<8;i++){
    const x=-3.14+i*.87
    box(x,-.68,side*1.423,.39,.044,.038,white)
    box(x,-1.04,side*1.316,.14,.43,.106,steel)
   }
   L=2
   for(let i=0;i<3;i++)box(2.21+i*.36,.078,side*1.346,.24,.55,.19,side>0?0xffab13:steel)
   box(2.76,.78,side*1.35,1.66,.07,.22,gray)
   for(let i=0;i<5;i++)box(2.1+i*.31,1,side*1.319,.228,.215,.03,i===1?panel:glass)
   box(3.60,.25,side*.88,.052,.96,.05,gray)
   L=-1
  }
  mast(-4.49,-.51,.03,.64)
  box(-4.49,-.055,.03,.045,.04,.53,black)
  for(let i=0;i<7;i++)box(3.781,-.855,-.91+i*.31,.065,.085,.16,gray)
  L=2
  for(let k=0;k<7;k++)box(3.603,1,-1.055+k*.35,.05,.218,.269,k%3===0?panel:glass)
  for(let z of [-.88,.88])box(3.59,1.289,z,.096,.16,.095,z>0?beacon:panel)
  box(2.67,2.06,0,.086,.055,1.2,steel)
  cyl(2.67,2.18,0,.1,.18,black);box(2.67,2.29,0,.24,.081,.92,white,.35)
  gantry(2.72,1.3,1.32,1.63)
  for(let z of [-.61,-.36,-.11])box(3.59,.17,z,.045,.49,.06,steel)
  for(let x of [2.09,3.43])beam([2.69,2.04,0],[x,1.29,1.20],.017,steel)
  L=-1
  for(let z of [-.48,.52])box(3.836,-.84,z,.09,.105,.58,yellow)
 }else if(n===1){
  L=0;plate(0,0,0,5.75,2.95,1.55,black,.20);plate(-2.08,-.1,.85,1.37,2.72,.6,ink,.17)
  box(-1.39,-.1,1.16,.08,2.6,.05,yellow);plate(.71,0,.88,3.92,2.66,.16,white,.14)
  for(let i=0;i<25;i++)box(-2.7+i*.052,-.17,1.17,.027,2.53,.025,black)
  box(-2.26,.72,1.19,.42,.22,.04,steel)
  box(2.13,.93,1.02,.65,.31,.05,ink)
  box(2.29,.93,1.065,.14,.18,.05,yellow)
  L=1;plate(0,1.78,0,5.7,.45,1.52,white,.095);box(1.68,1.8,.8,1.24,.32,.09,ink)
  for(let i of [-2.1,2.1]){cyl(i,2.19,0,.54,.32,steel,42);cyl(i,2.35,0,.45,.08,i<0?yellow:gray)}
  box(-.83,1.8,.8,1.32,.25,.09,steel)
  box(-.83,1.8,.851,1.1,.14,.035,white)
  for(let x of [-2.1,2.1])for(let i=0;i<40;i++){
   let a=i*tau/40
   box(x+.54*sin(a),2.19,.54*cos(a),.028,.29,.02,black,a)
  }
  for(let i=0;i<9;i++){
   L=i<2?0:i<5?2:3
   const r=1.31-i*.042
   put(new T.TorusGeometry(r-.108,.12,10,56),.5,0,1.1+i*.235,[ink,steel,yellow,black,ink,steel,black,ink,0x293954][i])
   if(i===3||i===6||i===7)for(let j=0;j<56;j++){
    const a=j*tau/56
    box(.5+r*sin(a),r*cos(a),1.1+i*.235,.045,.055,.226,j===1?yellow:steel,0,-a)
   }
  }
  cyl(.5,0,3.07,.94,.13,ink,48,Math.PI/2);
  L=0
  for(let x of [-1.15,2.54])for(let y of [-1.17,1.16])fastener(x,y,1.0,.069)
  plate(.04,-.03,-.839,4.08,2.48,.085,ink,.08)
  plate(.04,-.03,-.919,3.78,2.195,.029,0x344755,.08)
  for(let i=0;i<4;i++)cyl(2.43,.96-i*.45,-.851,.135,.098,i===0?yellow:steel,22,Math.PI/2)
  for(let i=0;i<8;i++)box(2.888,-.46+i*.145,0,.05,.06,.98,steel)
  for(let d of [-1,1])ring(d*2.918,1.09,0,.16,.044,gray,Math.PI/2)
  for(let k=0;k<12;k++)box(1.94+k*.047,-1.106,1.01,.02,.075+k%3*.035,.046,ink)
  L=1
  for(let x of [-2.1,2.1]){
   for(let j=0;j<24;j++){
    const a=j*tau/24
    box(x+.35*sin(a),2.397,.35*cos(a),.029,.02,j%3?.087:.152,ink,a)
   }
   cyl(x,2.43,0,.203,.085,black,40)
   cyl(x,2.48,0,.157,.045,x>0?beacon:steel,40)
  }
  plate(1.64,1.79,.84,.92,.203,.045,0x284257,.043)
  box(1.42,1.81,.901,.326,.092,.023,panel)
  for(let j=0;j<9;j++)box(-1.3+j*.115,1.8,.88,.024,.165,.027,gray)
  for(let s of [-1,1])box(.27+s*.47,2.119,-.14,.155,.141,.81,steel)
  box(.27,2.077,-.14,.84,.085,.74,ink)
  for(let j=-1;j<=1;j++)cyl(.27+j*.195,2.13,0,.05,.03,yellow,14)
  L=3
  for(let k=0;k<60;k++){
   const a=k*tau/60
   box(.5+.84*sin(a),.84*cos(a),3.147,k%5?.014:.035,k%5?.057:.111,.021,k%5?gray:yellow,0,-a)
  }
  ring(.5,0,3.164,.729,.025,steel)
  glassCap(.5,0,3.208,.661,.145,0x214a60)
  ring(.5,0,3.31,.514,.021,0x78c2df)
  glassCap(.5,0,3.337,.479,.077,0x14293a)
  for(let k=0;k<8;k++){
   const a=k*tau/8
   box(.5+.323*sin(a),.323*cos(a),3.40,.253,.082,.028,0x325167,0,-a-.29)
  }
  glassCap(.5,0,3.426,.282,.044,0x0e151e)
  glassCap(.29,.23,3.447,.108,.028,0xc5edff)
  glassCap(.394,.064,3.48,.045,.024,white)
  glassCap(.744,-.263,3.44,.056,.023,0x6ed3eb)
 }else if(n===2){
  L=0;put(new T.CylinderGeometry(.15,.15,7.6,24),0,0,0,gray,0,Math.PI/2)
  for(let j=-14;j<15;j++)put(new T.CylinderGeometry(.163,.163,.048,16),j*.079,0,0,steel,0,Math.PI/2)
  for(let s of [-1,1])for(let i=0;i<5;i++){
   L=s*(i+1);put(new T.CylinderGeometry(1.86-i*.22,1.86-i*.22,.38,40),s*(1.45+i*.42),0,0,[ink,steel,yellow,black,gray][i],0,Math.PI/2)
   put(new T.TorusGeometry(1.73-i*.22,.048,6,40),s*(1.65+i*.42),0,0,black,Math.PI/2)
   if(i===4){put(new T.CylinderGeometry(.46,.46,.31,36),s*3.46,0,0,ink,0,Math.PI/2);put(new T.CylinderGeometry(.47,.47,.08,36),s*3.53,0,0,yellow,0,Math.PI/2)}
  }
  // Cross-hatched grip, shoulders, cast rims and a six-bolt end cap.
  L=0
  for(let i=0;i<24;i++){
   let a=i*tau/24
   for(let d of [-1,1])for(let j=0;j<6;j++){
    const v=(u,t)=>[u,.166*cos(t),.166*sin(t)]
    beam(v(-1.13+j*.38,a),v(-1.13+(j+1)*.38,a+.72*d),.015,gray)
   }
  }
  for(let s of [-1,1]){
   function axial(x,r,depth,c,segments=48,y=0,z=0){
    put(new T.CylinderGeometry(r,r,depth,segments),x*s,y,z,c,0,Math.PI/2)
   }
   for(let [x,r,w,c] of [[1.14,.224,.12,black],[1.22,.255,.075,yellow],[1.287,.34,.123,steel]])axial(x,r,w,c)
   L=s
   ring(s*1.24,0,0,1.685,.05,steel,Math.PI/2)
   ring(s*1.244,0,0,.665,.05,yellow,Math.PI/2)
   for(let i=0;i<5;i++){
    L=s*(i+1)
    const x=1.45+i*.42,r=1.86-i*.22
    for(let k=0;k<32;k++){
     let a=k*tau/32
     box(s*x,r*sin(a),r*cos(a),.236,.063,.03,i===2?0xe1b220:0x4e5662,0,0,-a)
    }
    ring(s*(x+.186),0,0,r-.036,.048,i===2?yellow:i===0?steel:gray,Math.PI/2)
   }
   L=5*s
   axial(3.338,.808,.091,black)
   ring(s*3.39,0,0,.74,.028,yellow,Math.PI/2)
   for(let i=0;i<6;i++){
    const a=i*tau/6
    axial(3.419,.092,.107,gray,6,.59*cos(a),.59*sin(a))
    axial(3.478,.043,.019,ink,6,.59*cos(a),.59*sin(a))
   }
   axial(3.632,.345,.129,steel,8)
   axial(3.719,.271,.078,ink,8)
   axial(3.801,.186,.036,gray,6)
   axial(3.823,.096,.025,black,6)
   for(let d of [-1,1])box(s*3.574,d*.25,0,.18,.12,.59,black)
  }
 }else{
  for(let i=0;i<3;i++){
   const start=parts.length
   L=i;box(0,i*.68-1,0,4.98,.53,3.48,0xfff7dc)
   for(let j=-2;j<=2;j++){
    box(0,i*.68-1+j*.083,1.752,5,.014,.02,gray)
    box(2.51,i*.68-1+j*.083,0,.02,.014,3.5,gray)
   }
   box(1.42-i*.37,i*.68-1,1.96,.34,.04,.59,i===1?black:yellow)
   for(let y of [-.27,.27])box(0,i*.68-1+y,0,5.2,.1,3.65,[black,yellow,steel][i])
   box(-2.54,i*.68-1,0,.12,.6,3.6,[black,yellow,steel][i])
   const y=i*.68-1
   for(let s of [-1,1]){
    box(2.47,y+s*.241,.12,.08,.052,3.15,gray)
    box(-2.54,y,s*1.45,.18,.61,.072,i===1?ink:yellow)
    box(-2.54,y,s*1.30,.16,.61,.035,i===1?ink:yellow)
    box(2.35,y+.327,1.61,.46,.024,.4,i===1?black:yellow)
   }
   box(-2.55,y,0,.162,.35,1.18,white)
   for(let j=-3;j<4;j++)box(-2.638,y,j*.134,.035,.21,.061,steel)
   const ribbon=i===1?black:yellow
   const x=1.42-i*.37
   box(x,y-.14,2.238,.34,.31,.045,ribbon)
   for(let k=0;k<8;k++){
    const h=.035*Math.abs(k-3.5)
    box(x+(k-3.5)*.042,y-.29-h/2,2.238,.043,h,.047,ribbon)
   }
   for(let k=start;k<parts.length;k++)parts[k].g.rotateY([-.125,.045,-.04][i])
  }
  L=3
  put(new T.CylinderGeometry(1.52,1.34,1,64),0,1.22,0,black)
  for(let [y,r,c] of [[.77,1.366,steel],[.84,1.37,yellow],[1.61,1.512,ink]])ring(0,y,0,r,.035,c,0,Math.PI/2)
  for(let i=0;i<30;i++){
   const a=i*tau/30
   beam([1.363*sin(a),.87,1.363*cos(a)],[1.52*sin(a),1.656,1.52*cos(a)],.027,0x393f49)
  }
  box(0,1.76,0,3.95,.2,3.95,ink,.52)
  const top=parts.length
  for(let s of [-1,1]){
   box(s*1.872,1.869,0,.029,.018,3.774,steel)
   box(0,1.869,s*1.872,3.774,.018,.029,steel)
   for(let j=0;j<6;j++)box(s*(1.71-j*.095),1.872,s*1.728,.049,.019,.131,j%2?steel:yellow,0)
  }
  for(let i=top;i<parts.length;i++)parts[i].g.rotateY(.52)
  cyl(0,1.915,0,.216,.1,steel,44);cyl(0,1.98,0,.174,.079,yellow,44)
  for(let d of [-.036,.036]){
   beam([0,1.925,d],[1.37,1.91,.53+d],.05,yellow)
   beam([1.37,1.91,.53+d],[2.55,1.91,.86+d],.05,yellow)
  }
  beam([2.55,1.91,.86],[2.59,1.27,.89],.072,yellow)
  cyl(2.59,1.24,.89,.128,.19,0xd69923)
  for(let j=0;j<17;j++){
   const a=j*tau/17
   beam([2.59+.09*sin(a),1.18,.89+.09*cos(a)],[2.665+.175*sin(a),.57+.04*sin(3*a),.97+.175*cos(a)],.052,j%4?yellow:0xf7a900)
  }
  for(let y of [1.14,1.29])ring(2.59,y,.89,.131,.022,black,0,Math.PI/2)
 }
}
// Sample the actual triangles proportionally to their area, not just vertices.
function scanCloud(geo){
 const pos=geo.attributes.position, col=geo.attributes.color
 const pts=[],rgb=[],a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3(),cross=new T.Vector3()
 for(let i=0;i<pos.count;i+=3){
  a.fromBufferAttribute(pos,i)
  b.fromBufferAttribute(pos,i+1).sub(a)
  c.fromBufferAttribute(pos,i+2).sub(a)
  let count=Math.floor(cross.crossVectors(b,c).length()*211+random())
  let gold=col.getX(i)>.8&&col.getZ(i)<.12
  for(let j=0;j<count;j++){
   let r=Math.sqrt(random()),s=random()*r, h=.09+.62*col.getX(i)+.15*random()
   pts.push(a.x+b.x*(r-s)+c.x*s,a.y+b.y*(r-s)+c.y*s,a.z+b.z*(r-s)+c.z*s)
   if(gold)rgb.push(1,.77,.015)
   else rgb.push(h*.82,h*.96,h*1.1)
  }
 }
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(pts,3))
 g.setAttribute('color',new T.Float32BufferAttribute(rgb,3))
 return new T.Points(g,new T.PointsMaterial({vertexColors:true,size:1.25,sizeAttenuation:false,transparent:true,opacity:.86,depthWrite:false}))
}
// Emit light only from signal paint, glass and lamps; leave the terrain moonlit.
function illuminate(material){
 const dusk={value:0}
 material.onBeforeCompile=shader=>{
  shader.uniforms.dusk=dusk
  shader.fragmentShader='uniform float dusk;\n'+shader.fragmentShader.replace('#include <opaque_fragment>', `
   #ifdef USE_COLOR
    if(dusk>0.0){
     vec3 pigment=vColor.rgb;
     vec3 emission=vec3(0.0);
     if(pigment.r>.92 && pigment.b<.09){
      emission=pigment.g>.33?vec3(1.0,.62,.023):vec3(1.0,.075,.018);
     }else if(pigment.b>.68 && pigment.r<.4){
      emission=vec3(.38,.85,1.0);
     }else if(pigment.b>.21 && pigment.r<.13){
      emission=vec3(.015,.093,.14);
     }
     outgoingLight+=emission*dusk;
    }
   #endif
   #include <opaque_fragment>`)
 }
 material.userData.dusk=dusk
}
// A pair of softbox reflections. Keep the line and point passes unlit.
function studio(material){
 material.onBeforeCompile=shader=>{
  shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>', `
   #ifdef USE_COLOR
    vec3 r=reflect(vec3(0.,0.,-1.),normal);
    float edge=pow(1.0-abs(normal.z),3.0);
    float strip=smoothstep(.90,.985,dot(r,normalize(vec3(-.74,.58,.35))));
    float sheen=.095*strip+.13*edge;
    outgoingLight+=vec3(.8,.91,1.)*sheen*(.68+.5*vColor.b);
   #endif
   #include <opaque_fragment>`)
 }
}
function batches(scene,isProject){
 let groups={}
 for(const {g,c,l,edge} of parts){
  let b=groups[l]??={pos:[],normals:[],colors:[],lines:[],lc:[]},col=new T.Color(c),a=g.getAttribute('position'),normal=g.getAttribute('normal'),ids=g.index?.array
  for(let i=0;i<(ids?ids.length:a.count);i++){
   let j=ids?ids[i]:i
   b.pos.push(a.getX(j),a.getY(j),a.getZ(j))
   b.normals.push(normal.getX(j),normal.getY(j),normal.getZ(j))
   b.colors.push(col.r,col.g,col.b)
  }
  if(edge){
   let eg=new T.EdgesGeometry(g,19),ep=eg.attributes.position.array
   let ec=new T.Color(c===yellow?yellow:l<=0&&!isProject?0x83868b:0x323740)
   for(let i=0;i<ep.length;i+=3){b.lines.push(ep[i],ep[i+1],ep[i+2]);b.lc.push(ec.r,ec.g,ec.b)}
   eg.dispose()
  }
  // Longitudes and parallels give curved shells a readable wire view.
  if(isProject&&g.type==='SphereGeometry'&&g.parameters.radius>.5){
   const {widthSegments:w,heightSegments:h}=g.parameters
   const segment=(i,j)=>{
    const p=b.grid??=[]
    p.push(a.getX(i),a.getY(i),a.getZ(i),a.getX(j),a.getY(j),a.getZ(j))
   }
   for(let row=1;row<h;row+=3)for(let k=0;k<w;k++){
    const i=row*(w+1)+k
    segment(i,i+1)
   }
   for(let k=0;k<w;k+=3)for(let row=0;row<h;row++){
    const i=row*(w+1)+k
    segment(i,i+w+1)
   }
  }
  g.dispose()
 }
 parts=[]
 return Object.entries(groups).map(([l,b])=>{
  function geo(p,c){
   const g=new T.BufferGeometry()
   g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.setAttribute('color',new T.Float32BufferAttribute(c,3));return g
  }
  let g=geo(b.pos,b.colors)
  g.setAttribute('normal',new T.Float32BufferAttribute(b.normals,3))
  const mesh=new T.Mesh(g,new T.MeshStandardMaterial({vertexColors:true,roughness:isProject?.49:.72,metalness:isProject?.16:.08,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1}))
  mesh.castShadow=mesh.receiveShadow=true
  const lines=new T.LineSegments(geo(b.lines,b.lc),new T.LineBasicMaterial({vertexColors:true,transparent:true,opacity:.15}))
  const obj=new T.Group();obj.add(mesh,lines);scene.add(obj)
  if(!isProject)illuminate(mesh.material)
  else studio(mesh.material)
  let grid
  if(b.grid){
   const meridians=new T.BufferGeometry()
   meridians.setAttribute('position',new T.Float32BufferAttribute(b.grid,3))
   grid=new T.LineSegments(meridians,new T.LineBasicMaterial({color:0xc2dced,transparent:true,opacity:.59}))
   obj.add(grid)
  }
  return {mesh,lines,l:+l,obj,grid}
 })
}
return function(el,isProject=false){
 let renderer
 try{renderer=new T.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true})}
 catch{
  // Keep the portfolio readable when WebGL is unavailable.
  const preview=new Image()
  preview.className='preview'
  el.append(preview)
  el.parentNode.classList.add('noGL')
  return {build(n){
    preview.src='assets/'+(isProject?'project':'scene')+n+'.webp'
    preview.alt=(isProject?projects.find(p=>p.model===n).name:scenes[n][1])+' · 静态预览'
  },reset(){},update(){},invalidate(){}}
 }
 const canvas=renderer.domElement;el.append(canvas)
 renderer.setPixelRatio(Math.min(1.8,Math.max(isProject?1.25:1,devicePixelRatio)))
 renderer.shadowMap.enabled=true;renderer.shadowMap.autoUpdate=false;renderer.shadowMap.type=T.PCFSoftShadowMap
 const scene=new T.Scene(),camera=new T.OrthographicCamera(-10,10,8,-8,.1,120)
 const hemi=new T.HemisphereLight(0xf8faff,0xd1d5e0,1.74)
 scene.add(hemi)
 const rim=new T.DirectionalLight(0xa1c4fa,.52)
 rim.position.set(3,5,-7)
 scene.add(rim)
 const sun=new T.DirectionalLight(0xfff8e5,2.36)
 sun.position.set(-9,18,8);sun.castShadow=true
 Object.assign(sun.shadow.camera,{left:-15,right:15,top:15,bottom:-15,far:60})
 if(isProject)Object.assign(sun.shadow.camera,{left:-8,right:8,top:8,bottom:-8})
 sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=.022;sun.shadow.bias=-.00023
 scene.add(sun)
 const frameH=[8.85,8.12,8.25,7.48,9.65,9.8,8.6,8.95],frameW=[11.45,9.55,10.55,9.4,9.6,9.84,8,10]
 let groups=[],index=0,dirty=true,height,spread=0,drag,last=0,t=0
 let enabled=true,pending=false
 function schedule(){
  if(pending||!enabled||!groups.length||document.hidden)return
  pending=true
  requestAnimationFrame(draw)
 }
 function redraw(){dirty=true;schedule()}
 document.addEventListener('visibilitychange',schedule)
 let velocity=0,zoom=1,lastAngle=-1
 const pxRatio=renderer.getPixelRatio()
 
 const state={yaw:0,pitch:isProject?.38:.34,auto:false,night:false,cloud:false,motion:true,wire:false,split:false,terrain:false,zoom:1,
  set enabled(value){enabled=value;if(enabled)redraw()},
  get enabled(){return enabled},
  build(n){
   index=n;velocity=0;t=0
   for(let g of groups){
    scene.remove(g.obj);for(let m of g.obj.children){m.geometry.dispose();m.material.dispose()}
   }
   parts=[];L=0;seed=457
   if(isProject)project(n);else [station,bridge,dataCenter][n]()
   groups=batches(scene,isProject);state.update()
   if(state.motion)canvas.animate([{opacity:.2,transform:'translateY(8px)'},{opacity:1,transform:'none'}],{duration:350})
  },
  update(){
   renderer.shadowMap.needsUpdate=true
   const dark=state.wire||state.terrain||state.cloud
   const night=state.night&&!dark
   hemi.color.set(night?0x8cabe1:0xf6f8ff)
   hemi.groundColor.set(night?0x22335d:0xc2cbd9)
   hemi.intensity=night?.38:isProject?1.63:1.46
   sun.color.set(night?0x95c2ff:0xfff9ec)
   sun.intensity=night?.39:2.25
   rim.intensity=night?.84:isProject?1.27:.50
   for(let g of groups){
    const {l,mesh,lines,obj}=g
    const vehicle=!isProject && index!==2 && l>=4
    obj.visible=!state.terrain||l<=0
    mesh.castShadow=!vehicle
    mesh.visible=true
    lines.visible=!state.cloud
    if(g.grid)g.grid.visible=state.wire
    if(state.cloud&&!g.cloud){
     g.cloud=scanCloud(mesh.geometry)
     g.cloud.material.size=pxRatio*(el.clientWidth<500?1.04:1.54)
     obj.add(g.cloud)
    }
    if(g.cloud)g.cloud.visible=state.cloud
    if(!isProject)mesh.material.userData.dusk.value=night?1:0
    const recompile=mesh.material.vertexColors===dark
    mesh.material.vertexColors=!dark
    mesh.material.color.set(state.cloud?0x111824:dark?0x1b2230:0xffffff)
    lines.material.vertexColors=!dark
    if(dark)lines.material.color.set(l===-2||l===3?yellow:0xd8e9f7)
    else lines.material.color.set(night?0x6f9abc:0xffffff)
    lines.material.opacity=dark?(l<=0?.56:.86):night?.33:isProject?.11:l<=0?.14:.22
    if(recompile){mesh.material.needsUpdate=true;lines.material.needsUpdate=true}
   }
   redraw()
  },
  reset(){velocity=0;state.yaw=0;state.pitch=isProject?.38:.34;state.zoom=1;state.auto=false;redraw()},
  invalidate(){velocity=0;redraw()}
 }
 function draw(time){
  pending=false
  if(!enabled||document.hidden)return
  const dt=Math.min(.065,(time-last)*.001)
  if(dt<((drag||Math.abs(velocity)>.35) ? .014 : .028))return schedule()
  last=time
  const train=!isProject&&index!==2&&state.motion&&!state.terrain&&!state.split
  if(!drag&&state.motion&&!state.auto&&Math.abs(velocity)>.35){
   state.yaw+=velocity*dt;velocity*=Math.exp(-6.3*dt);dirty=true
  }
  if(Math.abs(zoom-state.zoom)>.0001){
   zoom=state.motion?zoom+(state.zoom-zoom)*(1-Math.exp(-14*dt)):state.zoom;dirty=true
  }
  if(state.auto&&!drag){state.yaw+=dt*9;dirty=true}
  if(train){t+=dt;dirty=true}
  const target=state.split?1:0
  if(Math.abs(spread-target)>.0005){spread=state.motion?spread+(target-spread)*.12:target;dirty=true;renderer.shadowMap.needsUpdate=true}
  if(!dirty)return
  dirty=false
  // Return to idle once the scene and all interpolated controls have settled.
  if(train||state.auto||(!drag&&state.motion&&Math.abs(velocity)>.35)||
    Math.abs(zoom-state.zoom)>.0001||Math.abs(spread-target)>.0005)schedule()
  let ratio=el.clientWidth/(el.clientHeight||1)
  if(!ratio)return
  height=(isProject?Math.max(frameH[index],frameW[index]/ratio):Math.max(14.6,18.8/ratio))*(1+spread*(index===2&&!isProject?.64:.36))*(state.terrain?1.28:1)/zoom
  camera.top=height/2;camera.bottom=-height/2;camera.left=-height*ratio/2;camera.right=-camera.left
  camera.updateProjectionMatrix()
  let a=(isProject?.59:.45)+state.yaw*tau/360, b=state.pitch+(state.terrain?.29:0)
  let cy=isProject?[.04,.20,0,.32,.24,.18,.05,.6][index]+(index===3?.65*spread:0):state.terrain?-.35:3.08+spread*(index===2?1.9:0)
  camera.position.set(40*sin(a)*cos(b),cy+40*sin(b),40*cos(a)*cos(b))
  camera.lookAt(0,cy,0)
  for(let {obj,l} of groups){
   obj.position.y=l*spread*(isProject?.75:1.02)
   if(isProject&&index===2){obj.position.x=l*spread*.42;obj.position.y=0}
   if(isProject&&index===1&&l>1){obj.position.z=spread*(l-1)*1.05;obj.position.y=0}
   if(isProject&&index===1&&l===1)obj.position.y=spread*1.6
   if(isProject&&index===4){
    obj.position.y=l===1?0:l<0?-spread*1.28:l*spread*.62
    obj.position.z=l===1?spread*1.82:0
   }
   if(isProject&&index===5){
    obj.position.y=l===1?.78*spread:l===2?-.24*spread:l*.45*spread
    obj.position.z=l<0?-1.75*spread:l>0?1.66*spread:0
   }
   if(isProject&&index===6){
    obj.position.y=l===2?0:l*spread*1.26
    obj.position.z=l===2?spread*2.1:0
   }
   if(isProject&&index===7)obj.position.y=l*spread*1.23
   if(!isProject&&index===1&&l>=4){
    let d=l%2?1:-1
    let x=((t*1.6+(l-4)*6+2)%24-12)*d
    obj.position.set(x,1.56,d*.55)
    obj.rotation.y=d>0?0:Math.PI
    obj.visible=!state.split&&!state.terrain
   }
   if(!isProject&&index===0&&l>=4){
    let lead=-5.4+Math.sin(t*.25)*4.58
    let x=lead-(l-4)*1.34/Math.hypot(1,.086*(lead+1))
    obj.position.set(x,1.56,3.15+.043*(x+1)**2)
    obj.rotation.y=Math.atan(-.086*(x+1));obj.visible=!state.split&&!state.terrain
   }
  }
  renderer.render(scene,camera)
  if(isProject&&state.split)annotate()
  else if(isProject)for(const pin of pins)pin.hidden=true
  const angle=Math.round((state.yaw%360+360)%360)
  if(!isProject && (lastAngle!==angle||Number(document.querySelector("#angle").value)!==angle)){lastAngle=angle;state.onAngle?.(angle)}
 }
 // Project technical callouts stay anchored while the model rotates.
 const specs=[
  [[-1,-3.95,-.59,1.21,'船体'],[1,-1,.2,1.34,'集装箱'],[2,2.9,1,1.3,'驾驶台']],
  [[0,-2.06,.4,1.22,'握柄'],[1,1.8,1.85,.87,'顶盖'],[3,.5,.12,3.42,'镜头']],
  [[-2,-1.9,1.41,.72,'配重片'],[0,0,0,0,'握杆'],[5,3.72,.22,.15,'锁环']],
  [[0,-1,-1,1.78,'教材'],[2,.62,.26,2.22,'书签'],[3,1.5,1.78,1.2,'学位帽']],
   [[-1,-1.55,-2.2,1.12,'底座'],[1,.49,.35,2.48,'镜头'],[2,1.42,2.96,.23,'兔耳外壳']],
   [[-1,2.1,-.72,-.3,'后盖'],[1,-1.28,2.16,-.02,'显示屏'],[2,1.51,-1.39,1.31,'键盘']],
   [[-1,-.73,-2.65,1.57,'防滑底座'],[1,1,2.75,.15,'握把'],[2,.51,-.76,2.24,'重量标牌']],
   [[-1,2.72,-1.8,2.19,'底壳'],[0,-2,-1.41,0,'键盘'],[1,1.1,1.2,-2.15,'屏幕']]
 ]
 let pins=[]
 if(isProject)for(let i=0;i<3;i++){
  let pin=document.createElement('div')
  pin.className='callout p'+i;pin.hidden=true
  pin.innerHTML='<span></span>';el.append(pin);pins.push(pin)
 }
 function annotate(){
  pins.forEach((pin,i)=>{
   const [l,x,y,z,name]=specs[index][i]
   const v=new T.Vector3(x,y,z).add(groups.find(g=>g.l===l).obj.position).project(camera)
   const px=50+50*v.x,py=50-50*v.y
   pin.hidden=!state.split||px<3||px>91||py<8||py>92
   if(pin.hidden)return
   if(pin.dataset.index!==String(index)){
    pin.dataset.index=String(index)
    pin.firstChild.textContent='0'+(i+1)+' '+name
   }
   pin.style.left=px+'%';pin.style.top=py+'%'
   pin.classList.toggle('left',px>54)
   pin.classList.toggle('down',py>52)
  })
 }
 new ResizeObserver(()=>{
  if(!el.clientWidth||!el.clientHeight)return
  renderer.setSize(el.clientWidth,el.clientHeight)
  redraw()
 }).observe(el)
 const fingers=new Map()
 function scale(v){
  state.zoom=T.MathUtils.clamp(v,.7,1.45)
  redraw()
  if(!isProject)document.querySelector('#zoom').value=Math.round(state.zoom*100)
 }
 canvas.onwheel=e=>{
  if(e.ctrlKey||e.metaKey)return
  e.preventDefault()
  scale(state.zoom*Math.exp(-e.deltaY*.001))
 }
 canvas.onpointerdown=e=>{
  if(e.button!==0)return
  canvas.setPointerCapture(e.pointerId);fingers.set(e.pointerId,e);drag=e;velocity=0
 }
 canvas.onpointermove=e=>{
  if(!fingers.has(e.pointerId))return
  const old=fingers.get(e.pointerId)
  fingers.set(e.pointerId,e)
  if(fingers.size===2){
   const other=[...fingers.values()].find(p=>p.pointerId!==e.pointerId)
   const distance=p=>Math.hypot(p.clientX-other.clientX,p.clientY-other.clientY)
   scale(state.zoom*distance(e)/Math.max(4,distance(old)));velocity=0;return
  }
  const delta=(old.clientX-e.clientX)*.36
  state.yaw+=delta
  const speed=delta*1000/Math.max(e.timeStamp-old.timeStamp,10)
  velocity=T.MathUtils.clamp(velocity*.4+speed*.6,-215,215)
  state.pitch=T.MathUtils.clamp(state.pitch+(e.clientY-old.clientY)*.006,-.02,1.25)
  drag=e;redraw()
 }
 canvas.onlostpointercapture=e=>{
  if(!drag||e.timeStamp-drag.timeStamp>80||state.auto||!state.motion)velocity=0
  fingers.delete(e.pointerId);drag=fingers.values().next().value
  redraw()
 }
 canvas.ondblclick=()=>{
  state.pitch=isProject?.38:.34;state.yaw=0;velocity=0;scale(1)
 }
 return state
}
})()
