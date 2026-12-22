// Coordinates use image width/height; distances use frame height, then torso lengths.
export const visible = p => !!p && p.visibility>=.55 && p.x>=0 && p.x<=1 && p.y>=0 && p.y<=1
const middle = (a,b) => ({x:(a.x+b.x)/2,y:(a.y+b.y)/2,visibility:Math.min(a.visibility,b.visibility)})
const distance = (a,b,aspect) => Math.hypot((a.x-b.x)*aspect,a.y-b.y)
const round = v => Math.round(v*1000)/1000
const HOLD = {fall:400,climb:500,zone:550,mouth:1600,lost:3000}

function posture(points,aspect){
  if(![11,12,23,24].every(i=>visible(points[i])))return null
  const shoulders=middle(points[11],points[12]), hips=middle(points[23],points[24])
  const size=distance(shoulders,hips,aspect)
  if(size<.065)return null
  const tilt=Math.acos(Math.max(-1,Math.min(1,(hips.y-shoulders.y)/size)))*180/Math.PI
  return {shoulders,hips,size,tilt,quality:Math.min(shoulders.visibility,hips.visibility)}
}

function zoneHit(p,zone){
  for(const [idx,part] of [[23,'hip'],[24,'hip'],[27,'ankle'],[28,'ankle'],[15,'wrist'],[16,'wrist']]){
    const point=p[idx]
    if(visible(point) && point.x>=zone.left && point.x<=zone.right && point.y>=zone.top && point.y<=zone.bottom)
      return {part,zone,visibility:point.visibility}
  }
}

function mouthDistance(p,size,aspect){
  if(!visible(p[9]) || !visible(p[10]))return
  const mouth=middle(p[9],p[10])
  let nearest
  for(const i of [15,16,19,20]){
    if(!visible(p[i]))continue
    const ratio=distance(p[i],mouth,aspect)/size
    if(!nearest || ratio<nearest.distance)nearest={distance:round(ratio),visibility:Math.min(p[i].visibility,mouth.visibility)}
  }
  return nearest
}

export class MotionDetector{
  constructor(){
    this.reset()
  }
  reset(){
    this.history=[]
    this.pending={}
    this.sent={}
    this.lastTime=null
    this.trackedSince=null
    this.wasTracked=false
  }
  sample(poses,t,aspect,config={}){
    if(this.lastTime!==null && (t<=this.lastTime || t-this.lastTime>650))this.reset()
    this.lastTime=t
    const p=poses.length===1 ? poses[0] : []
    const body=posture(p,aspect)
    const events=[], progress={}
    const check=(kind,metrics,quality)=>{
      const mark=this.pending[kind]
      if(!metrics){
        delete this.pending[kind]
        if(this.sent[kind] && t-this.sent[kind].last>1300)delete this.sent[kind]
        return
      }
      const q=mark || (this.pending[kind]={start:t,frames:0,quality:1})
      q.frames++
      q.quality=Math.min(q.quality,quality)
      const ms=Math.floor(t-q.start)
      progress[kind]=Math.min(1,ms/HOLD[kind])
      if(this.sent[kind])this.sent[kind].last=t
      if(ms>=HOLD[kind] && q.frames>=3 && (!this.sent[kind] || t-this.sent[kind].at>=20000)){
        events.push({kind,duration_ms:ms,frames:q.frames,visibility:round(q.quality),metrics})
        this.sent[kind]={at:t,last:t}
      }
    }
    if(!body){
      this.history=[]
      this.trackedSince=null
      const reason=poses.length>1?'multiple':p.length?'occluded':'absent'
      for(const key of ['climb','fall','mouth','zone'])check(key,null)
      check('lost',this.wasTracked?{reason}:null,0)
      return {events,progress,posture:{multiple:'多人入镜',occluded:'身体遮挡',absent:'未见人体'}[reason],quality:0}
    }
    const {hips,shoulders,size,tilt,quality}=body
    const prev=this.history.at(-1)
    if(prev && (distance(prev.hips,hips,aspect)>1.4*prev.size || Math.abs(Math.log(size/prev.size))>.64)){
      this.history=[]
      this.pending={}
      this.trackedSince=null
      this.wasTracked=false
    }
    this.trackedSince??=t
    if(t-this.trackedSince>=800)this.wasTracked=true
    check('lost',null)
    this.history=this.history.filter(x=>t-x.t<=1900)
    let fall,climb
    const upright=tilt<42
    const knees=[25,26].map(idx=>visible(p[idx])?p[idx]:null)
    // A sudden change needs a previously upright reference, not just a low pose.
    if(tilt>=58 && tilt<123){
      for(const ref of this.history){
        if(ref.tilt>34 || t-ref.t<180 || t-ref.t>1150)continue
        const drop=(shoulders.y-ref.shoulders.y)/ref.size
        const hipDrop=(hips.y-ref.hips.y)/ref.size
        if(drop>=.85 && hipDrop>=.16 && ref.stable){
          fall={drop:round(drop),hip_drop:round(hipDrop),tilt:Math.round(tilt),transition_ms:Math.floor(t-ref.t)}
          break
        }
      }
    }
    // Maintain the confirmed candidate while the final posture persists.
    if(fall)this.lastFall=fall
    if(!fall && this.pending.fall && tilt>=58 && tilt<123)fall=this.lastFall
    check('fall',fall,quality)

    const line=config.rail
    if(line!=null && upright){
      for(let side=0;side<2;side++){
        const knee=knees[side]
        if(!knee || knee.y>line-.008 || knee.y-hips.y>size*.38)continue
        const ref=this.history.find(x=>x.knees[side]?.y>line+.015 && x.hips.y-hips.y>=size*.22
          && x.knees[side].y-knee.y>=size*.38 && t-x.t>=160)
        if(ref){
          climb={line,rise:round((ref.hips.y-hips.y)/size),lift:round((ref.knees[side].y-knee.y)/size),side}
          this.lastClimb=climb
          break
        }
        if(this.pending.climb && this.lastClimb.side===side)climb=this.lastClimb
      }
    }
    check('climb',climb,climb?Math.min(quality,knees[climb.side].visibility):0)
    const hit=config.zone && zoneHit(p,config.zone)
    check('zone',hit?{zone:hit.zone,part:hit.part}:null,hit?Math.min(quality,hit.visibility):0)
    const near=mouthDistance(p,size,aspect)
    check('mouth',near && near.distance<=.235?{distance:near.distance}:null,near?Math.min(quality,near.visibility):0)
    this.history.push({...body,t,knees,stable:prev && prev.tilt<37 && t-this.trackedSince>=160})
    const label=tilt>=58?'躯干倾斜':climb?'抬膝上移':tilt>=34?'身体前倾':prev && distance(prev.hips,hips,aspect)>.06*size?'移动中':'躯干直立'
    return {events,progress,posture:label,quality}
  }
}
