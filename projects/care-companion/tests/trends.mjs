import assert from 'node:assert/strict'
import {aggregate,checkDiary} from '../web/trends.js'

const state={activity:'asleep',since:900,scene:'sleep',records:[
 {kind:'sleep',at:1200,value:10},{kind:'sleep',at:750,value:5},
 {kind:'feed',at:840,value:150},{kind:'feed',at:480,value:120}
]}
const t=aggregate(state,600,1800,1800)
assert.equal(t.sleep,20)
assert.equal(t.feed,150)
assert.equal(aggregate({...state,scene:'input',received:930,records:[]},600,1800,1800).sleep,1.5)
const days=[40,41,42,39,40,43,130].map(activity=>({activity,temp:[]}))
assert.equal(checkDiary(days).length,1)
assert.equal(checkDiary(days.slice(-4)).length,0)
console.log('Diary interval and comparison tests passed')
