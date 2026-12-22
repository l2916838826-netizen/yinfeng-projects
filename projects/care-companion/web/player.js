// Local Web Audio sources. No audio requests or recording.
export const sounds = [
 ['rain','森林雨声','细雨和轻柔的草木声'],
 ['wave','海浪轻拍','缓慢起伏的海浪声'],
 ['note','星光摇篮曲','轻柔的八音盒旋律'],
 ['activity','白噪音','均匀连续的背景声']
]
export class Player {
 constructor(onChange, onLog){
   this.onChange=onChange
   this.log=onLog
   this.index=0
   this.minutes=20
   this.volume=20
   this.reset()
   setInterval(()=>{if(this.playing && this.remaining()<=0)this.stop()},300)
 }
 reset(){
   this.playing=false
   this.seconds=0
   this.sources=[]
 }
 elapsed(){
   return this.seconds+(this.playing ? (Date.now()-this.start)/1000 : 0)
 }
 remaining(){
   return Math.max(0, this.minutes*60-this.elapsed())
 }
 setVolume(n){
   this.volume=n
   if(this.out)this.out.gain.setTargetAtTime(this.level(),this.ctx.currentTime,.04)
 }
 level(){return (this.volume/100)**1.6*.42}
 async toggle(){
   if(this.playing){this.pause();return}
   this.ctx ||= new AudioContext()
   await this.ctx.resume()
   const c=this.ctx
   this.out=c.createGain()
   this.out.gain.value=0
   this.out.connect(c.destination)
   this.setVolume(this.volume)
   if(this.index===2){
     this.melody()
   }else{
     const buf=c.createBuffer(1,c.sampleRate*8,c.sampleRate)
     const samples=buf.getChannelData(0)
     for(let i=0;i<samples.length;i++) samples[i]=Math.random()*2-1
     const src=c.createBufferSource()
     src.buffer=buf
     src.loop=true
     const filter=c.createBiquadFilter()
     filter.type='lowpass'
     filter.frequency.value=[3200,530,0,14000][this.index]
     const amp=c.createGain()
     amp.gain.value=[.63,.88,0,.29][this.index]
     src.connect(filter).connect(amp).connect(this.out)
     src.start()
     this.sources.push(src)
     if(this.index<2){
       const lfo=c.createOscillator(), depth=c.createGain()
       lfo.frequency.value=this.index===1?.106:.26
       depth.gain.value=this.index===1?.7:.08
       lfo.connect(depth).connect(amp.gain)
       lfo.start()
       this.sources.push(lfo)
     }
   }
   this.start=Date.now()
   this.playing=true
   this.onChange()
 }
 melody(){
   const notes=[0,4,7,12,9,7,4,null,2,5,9,14,12,7,4,null,9,7,4,0,2,4,7,null,5,4,2,-5,0,null,null,null]
   const c=this.ctx
   let idx=Math.floor(this.seconds/.76)
   let t=c.currentTime
   const schedule=()=>{
     while(t<c.currentTime+1.6){
       const n=notes[idx++%notes.length]
       if(n!==null){
         const osc=c.createOscillator(), g=c.createGain()
         osc.frequency.value=261.63*2**(n/12)
         g.gain.setValueAtTime(0,t)
         g.gain.linearRampToValueAtTime(.28,t+.035)
         g.gain.exponentialRampToValueAtTime(.0001,t+2.2)
         osc.connect(g).connect(this.out)
         osc.start(t);osc.stop(t+2.3)
       }
       t+=.76
     }
   }
   schedule()
   this.timer=setInterval(schedule,500)
 }
 pause(){
   if(!this.playing)return
   this.seconds=this.elapsed()
   this.playing=false
   this.out.gain.setTargetAtTime(0,this.ctx.currentTime,.03)
   const old=this.out
   this.sources.forEach(s=>s.stop(this.ctx.currentTime+.15))
   this.sources=[]
   clearInterval(this.timer)
   setTimeout(()=>old.disconnect(),220)
   this.onChange()
 }
 stop(){
   this.pause()
   if(this.seconds>=1)this.log(sounds[this.index][1],Math.min(this.seconds,this.minutes*60))
   this.reset()
   this.onChange()
 }
}
