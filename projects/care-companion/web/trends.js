// All durations are split at day boundaries. A manual entry can overlap the
// automatic log. Count the union, never two copies of the same interval.
function minutes(intervals){
  let sum=0, end=-Infinity
  for(const [left,right] of intervals.sort((a,b)=>a[0]-b[0])){
    sum+=Math.max(0,right-Math.max(left,end))
    end=Math.max(end,right)
  }
  return sum/60
}

export function aggregate(state,start,end,now){
  const result={feed:0,temp:[]}
  const spans={sleep:[],activity:[],soothe:[]}
  function include(k,a,b){
    if(a<end && b>start)spans[k].push([Math.max(start,a),Math.min(end,b)])
  }
  for(const row of state.records){
    if(Object.hasOwn(spans,row.kind)){
      include(row.kind,row.at-60*row.value,row.at)
    }else if(row.at>=start && row.at<end){
      if(row.kind==='feed')result.feed+=row.value
      if(row.kind==='temp')result.temp.push(row.value)
    }
  }
  const kind={asleep:'sleep',awake:'activity'}[state.activity]
  if(kind){
    const stop=state.scene==='input'?Math.min(now,state.received+60):now
    include(kind,state.since,stop)
  }
  for(const k in spans)result[k]=minutes(spans[k])
  return result
}

function median(list){
  const sorted=[...list].sort((a,b)=>a-b)
  return (sorted[Math.floor((list.length-1)/2)]+sorted[Math.floor(list.length/2)])/2
}

// Flag unusual diary values against the individual's median. This only
// prompts a record check and never drives medical advice or behavior alerts.
export function checkDiary(days){
  const flags=[]
  for(const [key,name,unit] of [['sleep','睡眠','分钟'],['activity','活动','分钟'],['feed','喂奶','ml'],['temp','体温','℃']]){
    const value=d=>key==='temp'?d.temp[0]:d[key]
    const prior=days.slice(0,-1).map(value).filter(x=>x>0)
    const last=value(days.at(-1))
    if(prior.length<4 || !last)continue
    const center=median(prior)
    const mad=median(prior.map(n=>Math.abs(n-center)))
    if(mad>0 && Math.abs(last-center)>3*1.4826*mad){
      flags.push(name+'记录与此前 '+prior.length+' 天差异较大（中位数 '+Number(center.toFixed(1))+' '+unit+'）。请核对时间、单位和漏记情况。')
    }
  }
  return flags
}
