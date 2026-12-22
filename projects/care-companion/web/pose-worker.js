// Classic worker: the vision runtime loads its local WASM glue with importScripts.
let engine
let frameTime = 0

async function initialize(){
  const {FilesetResolver, PoseLandmarker} = await import('./pose/vision_bundle.mjs')
  const url = name => new URL('./pose/'+name, self.location).href
  const wasm = await FilesetResolver.forVisionTasks(url('wasm'))
  engine = await PoseLandmarker.createFromOptions(wasm, {
    baseOptions: {modelAssetPath: url('pose_landmarker_lite.task'), delegate:'CPU'},
    runningMode:'VIDEO', numPoses:2, minPoseDetectionConfidence:.55,
    minPosePresenceConfidence:.55, minTrackingConfidence:.55
  })
  self.postMessage({ready:true})
}

self.onmessage = async ({data})=>{
  try{
    if(data.init) return await initialize()
    frameTime = Math.max(frameTime+1, Math.round(performance.now()))
    const result = engine.detectForVideo(data.image,frameTime)
    self.postMessage({poses:result.landmarks, time:data.time, epoch:data.epoch})
  }catch(error){
    self.postMessage({error:String(error)})
  }finally{
    data.image?.close()
  }
}
