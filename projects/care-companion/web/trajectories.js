// Deterministic joint paths for the in-app practice mode. No camera or model here.
const ease=x=>.5-.5*Math.cos(Math.PI*Math.max(0,Math.min(1,x)))

export function trajectory(kind,t){
  const p=Array(33).fill(null)
  const progress=ease((t-1100)/(kind==='fall'?550:1000))
  const fall=kind==='fall'?progress:0, climb=kind==='climb'?progress:0
  const step=kind==='zone'?progress:0, hand=kind==='mouth'?progress:0
  if(kind==='lost' && t>1500)return []
  // Place joints in units of frame height (a 16:9 preview).
  const x=(kind==='zone'?.33:.49)+step*.33
  const base=.57+.21*fall-.105*climb
  const theta=fall*1.42
  const put=(id,u,v)=>{p[id]={x:x+u*9/16,y:base+v,visibility:1}}
  const upper=(id,u,v)=>put(id,u*Math.cos(theta)-v*Math.sin(theta),v*Math.cos(theta)+u*Math.sin(theta))
  for(const side of [0,1]){
    const dir=side===0?-1:1
    upper(23+side,.077*dir,0)
    upper(11+side,.122*dir,-.29)
    upper(9+side,.014*dir,-.353)
    upper(7+side,.057*dir,-.393)
    const gesture=hand*side
    upper(13+side,(.18+.07*gesture)*dir,-.145-.11*climb-.053*gesture)
    upper(15+side,(.222-.168*gesture)*dir,-.015-.29*gesture-.335*climb)
    upper(19+side,(.247-.23*gesture)*dir,.018-.368*gesture-.393*climb)
    const swing=dir*(.025+.06*Math.sin(step*2*Math.PI))
    const lift=climb*side
    put(25+side,.1*dir+swing-.21*fall+.14*lift,.17-.145*fall-.16*lift)
    put(27+side,.125*dir-swing-.38*fall+.085*lift,.335-.27*fall-.16*lift+.105*climb*(1-side))
    put(31+side,.157*dir-swing-.425*fall+.085*lift,.36-.30*fall-.16*lift+.105*climb*(1-side))
  }
  upper(0,0,-.396)
  return [p]
}
