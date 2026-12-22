import {test} from 'node:test'
import assert from 'node:assert/strict'
import {MotionDetector} from '../web/detector.js'
import {trajectory} from '../web/trajectories.js'
const all={rail:.49,zone:{left:.72,right:.96,top:.18,bottom:.96}}
function run(poses,config=all,step=100,until=5100){
  const detector=new MotionDetector(),events=[]
  for(let t=0;t<until;t+=step)events.push(...detector.sample(poses(t),t,16/9,config).events)
  return events
}
const normal=()=>trajectory('standing',0)
const keys=events=>events.map(e=>e.kind)
test('Single trigger per action at multiple analysis speeds',()=>{
  for(const key of ['fall','climb','mouth','zone','lost']){
    for(const step of [75,125,200,300]){
      const events=run(t=>trajectory(key,t),all,step,6100)
      assert.deepEqual(keys(events),[key],key+' at '+step+' ms')
      assert(events[0].frames>=3)
    }
  }
})
test('An unmarked frame cannot trigger climbing or zone warnings',()=>{
  for(const key of ['climb','zone'])assert.deepEqual(run(t=>trajectory(key,t),{}),[])
})
test('No alarm for a static lying posture or gradual transition',()=>{
  assert.deepEqual(run(()=>trajectory('fall',2100)),[])
  assert.deepEqual(run(t=>trajectory('fall',1100+t*.09)),[])
})
test('A squat, an isolated raised knee and a brief hand movement do not qualify',()=>{
  const squat=t=>normal().map(p=>p.map((j,k)=>j&&k<25?{...j,y:j.y+.18*Math.sin(t/800)**2}:j))
  assert.deepEqual(run(squat),[])
  assert.deepEqual(run(t=>{
    const [p]=normal()
    if(t>1200)p[26].y=.3
    return [p]
  }),[])
  assert.deepEqual(run(t=>t>1000&&t<1700?trajectory('mouth',3000):normal()),[])
})
test('Occlusion interrupts a candidate. Multiple people do not become one track',()=>{
  const missing=t=>{
    const [p]=trajectory('fall',t)
    if(t>1500)p[11].visibility=.12
    return [p]
  }
  assert.deepEqual(keys(run(missing)),['lost'])
  assert.deepEqual(run(t=>[...trajectory('fall',t),...normal()]),[])
  assert.deepEqual(run(t=>t>1400&&t<2300?[]:normal()),[])
})
test('A seek, a repeated timestamp and missing frames break continuity',()=>{
  const d=new MotionDetector()
  for(const t of [0,100,200,300,300,300,3500,200,300,450]){
    assert.deepEqual(d.sample(trajectory('zone',2600),t,16/9,all).events,[])
  }
})
test('Sustained contact is rate limited, leaving the zone permits another alert',()=>{
  assert.deepEqual(keys(run(t=>trajectory('zone',3200),all,100,22000)),['zone','zone'])
  assert.deepEqual(keys(run(t=>trajectory('zone',t>1200&&t<3000?0:3000))),['zone','zone'])
})
