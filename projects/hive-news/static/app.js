'use strict'
const $ = id => document.getElementById(id)
const esc = v => String(v ?? '').replace(/[<>&"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
})[c])
const count = v => Number(v).toLocaleString('zh-CN')
const pct = (v, n = 1) => v == null ? '—' : (v * 100).toFixed(n) + '%'
const prob = v => v == null ? '—' : (v > 0 && v < .0005 ? '<0.1%' : (v < 1 && v > .9995 ? '>99.9%' : pct(v)))
const ms = v => (v < .01 ? '<0.01' : v.toFixed(2)) + ' ms'
const modelName = id => state.meta?.models.find(m => m.id === id)?.name || id
const chosen = () => state.meta?.models.find(m => m.id === $('model').value)
const options = (items, current = '') => items.map(it =>
  `<option value="${esc(it.value)}" ${it.value === current ? 'selected' : ''} ${it.disabled ? 'disabled' : ''}>${esc(it.label)}</option>`).join('')
const labels = () => state.meta.labels.map(x => ({value: x, label: x}))
const samples = [
  '国产手机厂商发布新一代折叠屏旗舰，搭载自研芯片，支持在手机上离线运行人工智能大模型。',
  '中国女排直落三局战胜对手，晋级世界联赛半决赛。',
  '多所高校公布本科招生计划，新设人工智能专业。',
  '首套房贷款利率下调，二手房成交量回暖。',
  '多家上市公司发布年报，股价开盘涨停。',
  '春节档多部新片上映，全国影院票房再创新高。',
  '网络游戏新版本上线，新增团队副本与职业技能。',
  '消防员深夜救出被困电梯的三名居民。',
  '外交部发言人就两国元首会晤答记者问。',
  '央行公布最新货币政策执行报告，保持流动性合理充裕。'
]
const makeDraft = (text, sample) => ({text, sample, model: '', result: null, compare: null, active: 0})
const state = {
  meta: null, mode: 'single', sample: 0, batchSample: 0, busy: false,
  single: makeDraft(samples[0], true), batch: makeDraft(samples.slice(0, 5).join('\n'), true),
  report: null, historyPage: 0, historyId: 0, view: 'classify'
}
const draft = () => state[state.mode]
const isBatch = () => state.mode === 'batch'
const lines = text => text.split(/\r?\n/).map(s => s.trim()).filter(Boolean)
const empty = (text, glyph = 'scan') => `<div class="empty">${icon(glyph, 30)}<span>${esc(text)}</span></div>`

let toastTimer, priorFocus
function toast(text) {
  $('toast').hidden = false
  $('toast').textContent = text
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => { $('toast').hidden = true }, 2600)
}
function warn(text = '') {
  $('input-error').textContent = text
  $('input-error').hidden = !text
}
async function api(url, body, method = body === undefined ? 'GET' : 'POST') {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), url.endsWith('/batch') ? 180000 : 45000)
  try {
    const response = await fetch(url, {method, signal: controller.signal,
      ...(body === undefined ? {} : {headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})})
    const data = await response.json()
    if (!response.ok) throw new Error(data.error || '请求未完成，请稍后再试')
    return data
  } catch (err) {
    if (err.name === 'AbortError') throw new Error('请求已超时，请检查服务状态后再试')
    if (err instanceof TypeError) throw new Error('无法连接本地服务，请确认运行窗口仍然打开')
    throw err
  } finally {
    clearTimeout(timer)
  }
}
function modal(title, html) {
  const dialog = $('dialog')
  if (!dialog.open) priorFocus = document.activeElement
  $('dialog-title').textContent = title
  $('dialog-content').innerHTML = html
  if (!dialog.open) dialog.showModal()
  dialog.scrollTop = 0
  $('close-dialog').focus({preventScroll: true})
}
$('close-dialog').onclick = () => $('dialog').close()
$('dialog').addEventListener('close', () => {
  if (priorFocus?.isConnected) priorFocus.focus({preventScroll: true})
})
$('dialog').addEventListener('click', e => {
  if (e.target !== $('dialog')) return
  const rect = e.target.getBoundingClientRect()
  if (e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom) e.target.close()
})

function showGuide() {
  modal('使用指南', `<article class="prose">
    <h3>单条分类</h3><p>输入标题或导语，选择模型后点击“开始分类”，也可按 Ctrl + Enter。示例只做预览，手动提交时才按勾选项保存。</p>
    <p>模型主要在短标题上训练。BERT 直接处理 38 字以内的标题，更长的文本分成不超过 28 字的近等长片段，相邻片段重叠 6 字。按每段新增字数加权，首段权重加倍。长文请优先提供标题和导语。</p>
    <h3>批量处理</h3><p>每行一条，可粘贴或导入 UTF-8 的 TXT、CSV，一次最多 200 条，每条最多 2,000 字。CSV 使用 text 列，附加 label 列可对照参考频道。编辑导入的正文会移除参考标签。</p>
    <h3>结果与复核</h3><p>置信度为模型在十个频道间的相对概率。新闻主题交叉、上下文不足或不属于这些频道时，结果可能偏差。历史记录里可以复核或更正标签，原预测会一并保留。</p>
    <h3>支持的频道</h3><p>${esc(state.meta?.labels.join('、') || '')}。</p>
    <h3>模型和数据</h3>${(state.meta?.models || []).map(m => `<p><b>${esc(m.name)}</b>　${esc(m.description)}</p>`).join('')}
    <p>本地模型和历史记录无需联网。使用 DeepSeek 需在启动前设置 DEEPSEEK_API_KEY，服务会在你确认后将当前文本发往该接口。接口用量可能产生费用。</p>
    <p>历史记录存在本机 instance 目录。详细训练步骤及 API 示例见项目 README。</p>
    </article>`)
}
$('guide').onclick = showGuide

function updateCounter() {
  const raw = $('news').value
  $('counter').textContent = isBatch() ? `${lines(raw).length} / 200 条` : `${count(Array.from(raw).length)} / 2,000`
  $('sample-label').hidden = !draft().sample
  $('clear').disabled = state.busy || !raw
  $('submit').disabled = state.busy || !raw.trim() || !chosen()?.available
}
function inputHint() {
  const remote = chosen()?.id === 'llm', qwen = chosen()?.id === 'qwen'
  $('model-hint').hidden = !remote && !qwen
  if (qwen) $('model-hint').textContent = '离线大模型只读取开头 128 字，首次加载可能需要几秒。'
  if (remote) $('model-hint').textContent = chosen().local ? '使用本机大模型服务，不提供分类概率。' :
    '提交前会确认是否发送文本至外部大模型服务。'
}
function fillModels() {
  const list = state.meta.models.filter(m => !isBatch() || m.batch)
  if (!draft().model) draft().model = isBatch() && list.find(m => m.id === 'fasttext')?.available ? 'fasttext' : state.meta.default
  $('model').innerHTML = options(list.map(m => ({value: m.id, label: m.name + (m.available ? '' : '（未配置）'),
    disabled: !m.available})), draft().model)
  inputHint()
}
function setMode(mode) {
  if (!state.meta || state.busy) return
  state.mode = mode
  $('single-mode').setAttribute('aria-pressed', !isBatch())
  $('batch-mode').setAttribute('aria-pressed', isBatch())
  $('text-label').textContent = isBatch() ? '新闻列表' : '新闻文本'
  $('news').placeholder = isBatch() ? '每行一条新闻，最多 200 条…' : '输入或粘贴一条新闻标题或导语…'
  $('news').maxLength = isBatch() ? 810000 : 4000
  $('news').value = draft().text
  $('file-label').hidden = !isBatch()
  $('submit').querySelector('span').textContent = isBatch() ? '批量分类' : '开始分类'
  fillModels()
  updateCounter()
  warn()
  renderResult()
}
$('single-mode').onclick = () => setMode('single')
$('batch-mode').onclick = () => setMode('batch')

function invalidate(custom = true) {
  Object.assign(draft(), {text: $('news').value, result: null, compare: null})
  if (custom) Object.assign(draft(), {sample:false, truth:null})
  $('only-wrong').checked = false
  warn()
  updateCounter()
  renderResult()
}
$('news').addEventListener('input', () => invalidate())
$('news').addEventListener('keydown', e => {
  if ((e.metaKey || e.ctrlKey) && e.key === 'Enter' && !e.isComposing) {
    e.preventDefault()
    if (!$('submit').disabled) $('editor').requestSubmit()
  }
})
$('clear').onclick = () => {
  $('news').value = ''
  invalidate()
  $('news').focus()
}
$('model').onchange = () => {
  draft().model = $('model').value
  invalidate(false)
  inputHint()
}
$('sample').onclick = () => {
  if (isBatch()) {
    state.batchSample = 1 - state.batchSample
    const start = state.batchSample * 5
    $('news').value = samples.slice(start, start + 5).join('\n')
  } else {
    state.sample = (state.sample + 1) % samples.length
    $('news').value = samples[state.sample]
  }
  draft().sample = true
  draft().truth = null
  invalidate(false)
  if (chosen().id !== 'llm') run(true)
}
$('file').onchange = async () => {
  const file = $('file').files[0]
  $('file').value = ''
  if (!file) return
  if (file.size > 2 * 1024 * 1024) return warn('文件超过 2 MB，请拆分后导入')
  if (!isBatch() || state.busy) return
  lock(true)
  try {
    let value = new TextDecoder('utf-8', {fatal: true}).decode(await file.arrayBuffer())
    let truth = null
    if (file.name.toLowerCase().endsWith('.csv')) {
      const data = await api('/api/parse-csv', {csv: value})
      value = data.texts.join('\n')
      truth = data.labels
    }
    if (!lines(value).length) return warn('文件中没有可分类的新闻')
    $('news').value = value
    draft().truth = truth
    draft().sample = false
    invalidate(false)
  } catch(e) { warn(e instanceof TypeError ? '请使用 UTF-8 编码的 TXT 或 CSV 文件' : e.message) }
  finally { lock(false) }
}
function lock(value) {
  state.busy = value
  for (const id of ['model', 'sample', 'single-mode', 'batch-mode', 'save', 'file']) $(id).disabled = value
  $('news').readOnly = value
  $('editor').setAttribute('aria-busy', value)
  $('submit').querySelector('span').textContent = value ? '分类中…' : (isBatch() ? '批量分类' : '开始分类')
  updateCounter()
}
async function run(preview = false, external = false) {
  if (state.busy || !state.meta) return
  const d = draft(), model = d.model, text = d.text.trim()
  const batch = isBatch(), save = !preview && $('save').checked
  const rows = batch ? lines(text) : [text]
  if (!text || !rows.length) return warn('请先输入新闻内容')
  if (rows.length > 200) return warn('一次最多 200 条，请分批提交')
  const tooLong = rows.findIndex(t => Array.from(t).length > 2000)
  if (tooLong !== -1) return warn(`${batch ? '第 ' + (tooLong+1) + ' 条' : '文本'}超过 2,000 字，请缩短内容`)
  if (model === 'llm' && !chosen().local && !external) {
    modal('使用外部大模型', `<p>本次将把输入的新闻发送至已配置的 ${esc(chosen().name)} 接口，可能产生费用。请先确认文本中没有敏感内容。</p>
      <div class="modal-actions"><button class="outline" id="cancel-send">取消</button><button class="ts-button" id="allow-send">确认发送</button></div>`)
    $('cancel-send').onclick = () => $('dialog').close()
    $('allow-send').onclick = () => { $('dialog').close(); run(false, true) }
    return
  }
  lock(true)
  warn()
  try {
    const data = batch ? await api('/api/batch', {texts: rows, model, save}) :
      await api('/api/classify', {text, model, save, compare: model !== 'llm', allow_external: external})
    d.result = data
    d.compare = data.comparison || null
    if (batch) d.rows = rows
    renderResult()
    if (save) toast(batch ? `已保存 ${rows.length} 条分类记录` : '已保存到历史记录')
    if (!preview && state.view === 'classify' && matchMedia('(max-width:850px)').matches) {
      $('result-panel').focus({preventScroll: true})
      $('result-panel').scrollIntoView({block: 'start'})
    }
  } catch (e) { warn(e.message) }
  finally { lock(false) }
}
$('editor').onsubmit = e => { e.preventDefault(); run() }

function bars(ranks) {
  return `<div class="bars">${ranks.map((r, i) => `<div class="score-row">
    <span>${esc(r.label)}</span><div class="track"><span class="${i === 0 ? 'lead' : ''}" style="width:${100 * r.score}%"></span></div>
    <span class="numeric">${esc(prob(r.score))}</span></div>`).join('')}</div>`
}
function resultHeader(r) {
  return `<div class="feature">
    <div><div class="feature-label">${esc(r.label)}</div>
    <div class="feature-data">${r.confidence == null ? '大模型建议' : `<b>${esc(prob(r.confidence))}</b> 置信度`}</div></div>
    ${illustration(r.label)}</div>`
}
function describeEvidence(r) {
  const list = r.evidence
  if (!list?.length) return ''
  return `<div class="terms"><button type="button" class="plain" id="word-help">影响词语 ${icon('help', 15)}</button>
    ${list.slice(0,4).map(e => `<button class="term" type="button" title="删去后，${esc(r.label)}频道概率减少 ${(100*e.drop).toFixed(3)} 个百分点">${esc(e.word)}</button>`).join('')}</div>`
}
function renderResult() {
  const d = draft(), r = d.result
  $('copy').disabled = !r
  $('comparison').hidden = isBatch() || !d.compare
  $('batch-panel').hidden = !isBatch() || !r
  $('evidence').innerHTML = ''
  if (!r) {
    $('result').innerHTML = empty(isBatch() ? '批量分类后查看各频道数量' : '提交新闻后，这里将显示分类结果')
    $('evidence').textContent = isBatch() ?
      (d.truth ? `已有 ${d.truth.filter(Boolean).length} 个参考标签，改写文本将清除标签。` : '每行一条。CSV 可用 text、label 两列核对预测。') :
      '建议输入新闻标题或简短导语。'
    return
  }
  if (isBatch()) {
    const stats = {}
    const labeled = d.truth?.filter(Boolean).length || 0
    const matches = r.results.filter((row,i)=>row.label === d.truth?.[i]).length
    $('only-wrong-label').hidden = !labeled
    $('only-wrong').checked = false
    for (const row of r.results) stats[row.label] = (stats[row.label] || 0) + 1
    const sorted = Object.entries(stats).sort((a, b) => b[1] - a[1])
    $('result').innerHTML = `<div class="batch-total"><b>${r.count}</b> 条新闻，覆盖 <strong>${sorted.length}</strong> 个频道
      ${labeled ? `<div>参考标签命中 ${matches} / ${labeled} · 准确率 ${pct(matches/labeled)}</div>` : ''}</div>
      <div class="distribution">${sorted.map(([label, n]) => `<div class="score-row">
        <span>${esc(label)}</span><div class="track"><span class="lead" style="width:${100*n/r.count}%"></span></div>
        <span>${n} 条</span></div>`).join('')}</div>`
    $('evidence').textContent = `${r.results.filter(x=>x.review).length} 条建议复核，详见下方逐条结果。`
    $('batch-body').innerHTML = `<div class="table-scroll"><table class="batch-table"><thead><tr><th>序号</th><th>新闻文本</th><th>预测频道</th><th>置信度</th><th>提示</th></tr></thead>
      <tbody>${r.results.map((row,i)=>`<tr><td>${i+1}</td><td class="news-cell">${esc(d.rows[i])}</td><td>${esc(row.label)}</td>
      <td>${esc(prob(row.confidence))}</td><td>${d.truth?.[i] ? (d.truth[i] === row.label ? '与参考一致' : `<span class="review">参考 ${esc(d.truth[i])}</span>`) : row.review ? '<span class="review">建议复核</span>' : '—'}</td></tr>`).join('')}</tbody></table></div>
      <p class="note" id="mismatch-note" hidden></p>`
    $('only-wrong').onchange = () => {
      const filter = $('only-wrong').checked
      $('batch-body').querySelectorAll('tbody tr').forEach((tr,i) => {
        tr.hidden = filter && (!d.truth?.[i] || d.truth[i] === r.results[i].label)
      })
      $('mismatch-note').hidden = !filter
      $('mismatch-note').textContent = `共 ${labeled - matches} 条错分。导出 CSV 始终包含本批全部新闻。`
    }
    return
  }
  $('result').innerHTML = resultHeader(r) +
    (r.review ? `<div class="review-text">${esc(r.review)}</div>` : '') +
    (r.ranked.length ? `<div class="prob-title"><h3>频道概率</h3><button class="plain" id="all-scores" type="button">全部频道 ${icon('right',14)}</button></div>
      ${bars(r.ranked.slice(0,3))}` : `<p class="reason">${esc(r.reason)}</p>`) +
    `<div class="model-foot"><span>${icon('cpu',16)}${esc(modelName(r.model))}</span><span>${icon('time',16)}推理 ${esc(ms(r.elapsed_ms))}</span></div>`
  if ($('all-scores')) $('all-scores').onclick = () => modal('全部频道概率',
    `<p class="note">${esc(modelName(r.model))} · 概率经验证集温度校准，显示值已四舍五入。</p>${bars(r.ranked)}`)
  $('evidence').innerHTML = describeEvidence(r)
  if (!r.evidence.length) {
    $('evidence').textContent = r.model === 'qwen' ? '本地 Qwen 不执行逐词删除实验。' :
      r.model === 'llm' ? '大模型不提供与分类器可比的置信度。' :
      d.text.length > 160 ? '长文已分类。输入 160 字以内的短讯可查看影响词语。' :
      '未找到能单独影响首选频道的词语。'
  }
  $('evidence').querySelectorAll('button').forEach(b => b.onclick = () => {
    modal('词语如何影响分类', `<p class="note">从规范化后的原文中逐个删除候选词的首次出现，再由相同模型预测。下表显示“${esc(r.label)}”概率的降幅，反映当前句子对该词的敏感程度。</p>
      <div class="table-scroll"><table><thead><tr><th>删除的词</th><th>删除后概率</th><th>降低百分点</th></tr></thead><tbody>
      ${r.evidence.map(x => `<tr><td>${esc(x.word)}</td><td>${pct(r.confidence-x.drop,3)}</td><td>${(100*x.drop).toFixed(3)}</td></tr>`).join('')}</tbody></table></div>
      <p class="note">仅取部分候选词做对照。各次删除相互独立，降幅不能直接相加。</p>`)
  })
  if (d.compare) renderComparison(d.compare, r.model)
}
function renderComparison(rows, active) {
  if (!rows.length) {
    $('comparison-body').innerHTML = '<p class="notice">暂时无法读取其他本地模型。</p>'
    return
  }
  const votes = new Map()
  for (const row of rows) votes.set(row.label, (votes.get(row.label) || 0) + 1)
  const split = Array.from(votes).sort((a,b)=>b[1]-a[1]).map(([label,n])=>`${n} 个选${label}`).join('，')
  const hint = votes.size > 1 ? `<p class="review-text" id="disagreement">轻量模型意见有分歧，${esc(split)}。可补充导语或人工复核。</p>` : ''
  $('comparison-body').innerHTML = `<div class="table-scroll"><table class="compare"><thead><tr>
    <th>分类模型</th><th>预测频道</th><th>置信度</th><th>推理耗时</th><th>操作</th>
    </tr></thead><tbody>${rows.map(r=>`<tr>
    <td><span class="model-name">${esc(modelName(r.model))}</span></td>
    <td>${esc(r.label)}</td><td><div class="confidence"><div class="track"><span style="width:${r.confidence*100}%"></span></div>${esc(prob(r.confidence))}</div></td>
    <td>${esc(ms(r.elapsed_ms))}</td>
    <td>${r.model === active ? `<span class="current">${icon('check',16)}当前模型</span>` :
      `<button type="button" class="plain use-model" data-model="${esc(r.model)}">查看结果 ${icon('right',14)}</button>`}</td>
    </tr>`).join('')}</tbody></table></div>${hint}`
  document.querySelectorAll('.use-model').forEach(button => button.onclick = async () => {
    if (state.busy) return
    draft().model = button.dataset.model
    $('model').value = draft().model
    inputHint()
    await run(true)
    $('result-panel').focus({preventScroll: true})
    $('result-panel').scrollIntoView({block: 'nearest'})
  })
}
function resultText(r, text) {
  return [text, `${modelName(r.model)} · ${r.label}${r.confidence == null ? '' : ' · ' + prob(r.confidence)}`,
    r.reason, r.review].filter(Boolean).join('\n')
}
$('copy').onclick = async () => {
  const d = draft()
  if (!d.result) return
  const value = isBatch() ? d.result.results.map((r,i) => resultText(r, d.rows[i])).join('\n\n') :
    resultText(d.result, d.text)
  try {
    await navigator.clipboard.writeText(value)
    toast('结果已复制')
  } catch {
    modal('复制结果', '<textarea id="copy-text" readonly></textarea>')
    $('copy-text').value = value
    $('copy-text').select()
  }
}
function csvCell(x) {
  let text = String(x ?? '')
  if (/^\s*[=+\-@]/.test(text)) text = "'" + text
  return '"' + text.replaceAll('"','""') + '"'
}
$('export-batch').onclick = () => {
  const d = state.batch
  if (!d.result) return
  const values = [['text','label','confidence','model','elapsed_ms','review','reference'],
    ...d.result.results.map((r,i) => [d.rows[i],r.label,r.confidence,r.model,r.elapsed_ms,r.review,d.truth?.[i]])]
  const blob = new Blob(['\ufeff' + values.map(row => row.map(csvCell).join(',')).join('\r\n')], {type:'text/csv;charset=utf-8'})
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = 'hive-batch.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 3000)
}

const mib = bytes => (bytes/1048576).toFixed(2) + ' MiB'
async function showReport() {
  const root = $('report-body')
  if (state.report) return
  root.innerHTML = empty('正在读取评测报告…', 'bars')
  try {
    const report = await api('/api/report')
    const {dataset, models, compression} = report
    if (report.extension) models.qwen = report.extension.metrics
    const entries = Object.entries(models).sort((a,b) => b[1].macro_f1 - a[1].macro_f1)
    if (!entries.length) throw new Error('尚无评测结果')
    const best = entries[0][0]
    const splits = dataset.splits
    const dataCount = Object.values(splits).reduce((n,s) => n + s.n, 0)
    const raw = Object.values(dataset.cleaning).reduce((n,s) => n + s.raw, 0)
    const compressionNames = {fp32:'原始 FP32', int8:'动态量化 INT8', prune:'注意力头剪枝', svd:'低秩分解'}
    const compressions = Object.entries(compression).flatMap(([key, variants]) => Object.entries(variants).map(([name, row]) =>
      [modelName(key), compressionNames[name] || name, row]))
    root.innerHTML = `<section class="panel wide">
      <div class="section-title"><h2>独立测试集表现</h2><span class="muted">${esc(dataset.name)} · ${count(splits.test.n)} 条</span></div>
      <div class="table-scroll"><table class="metric-table"><thead><tr><th>模型</th><th>准确率</th><th>宏精确率</th>
      <th>宏召回率</th><th>宏 F1</th><th>中位耗时</th><th>模型文件</th></tr></thead><tbody>
      ${entries.map(([key,r])=>`<tr><td><button type="button" class="plain metric-name" data-metric="${esc(key)}">${esc(r.name)}</button></td>
      <td>${pct(r.accuracy,2)}</td><td>${pct(r.precision,2)}</td><td>${pct(r.recall,2)}</td>
      <td><b class="${key === best ? 'best' : ''}">${pct(r.macro_f1,2)}</b></td>
      <td>${esc(ms(r.p50_ms))}</td><td>${mib(r.bytes)}</td></tr>`).join('')}
      </tbody></table></div>
      <p class="note">按宏 F1 从高到低排列。各频道权重相同。耗时按本机 CPU 预热后单条推理统计，未包含服务启动、网络及影响词分析。</p>
      ${report.extension ? `<p class="note">Qwen2.5 使用冻结的 0.5B 主干，分类层使用 ${count(report.extension.fit_count)} 条训练样本。所有模型在相同测试集上评测。</p>` : ''}
    </section>
    <section class="panel wide" id="metrics-panel">
      <div class="section-title"><h2>频道表现</h2>
        <select id="inspect-model" aria-label="选择评测模型">${options(entries.map(([k,r])=>({value:k,label:r.name})), best)}</select>
      </div><div id="metrics-detail"></div>
    </section>
    ${compressions.length ? `<section class="panel wide"><div class="section-title"><h2>模型压缩实验</h2>
      <span class="muted">验证集 · ${count(splits.dev.n)} 条</span></div>
      <div class="table-scroll"><table class="compression"><thead><tr><th>模型</th><th>方案</th><th>准确率</th><th>宏 F1</th><th>中位耗时</th><th>模型文件</th></tr></thead>
      <tbody>${compressions.map(([model,name,r])=>`<tr><td>${esc(model)}</td><td>${esc(name)}</td><td>${pct(r.accuracy,2)}</td>
        <td>${pct(r.macro_f1,2)}</td><td>${esc(ms(r.p50_ms))}</td><td>${mib(r.bytes)}</td></tr>`).join('')}</tbody></table></div>
      <p class="note">BERT Tiny 是用 Mini 教师蒸馏的学生。剪枝与低秩分解直接在教师上实验，未再微调。压缩表使用验证集，独立测试成绩见页首。</p>
    </section>` : ''}
    <section class="panel wide"><div class="section-title"><h2>数据概览</h2><span class="muted">清洗后 ${count(dataCount)} 条</span></div>
      <p class="note">读取 ${count(raw)} 条，最终保留 ${count(dataCount)} 条。移除无效、重复和标签冲突的数据${dataset.limit_per_label ? '，并按类别抽样' : ''}。每个标题在三个集合中只出现一次。</p>
      <div class="table-scroll"><table><thead><tr><th>频道</th><th>训练集</th><th>验证集</th><th>测试集</th><th>合计</th></tr></thead>
        <tbody>${report.labels.map(l=>`<tr><td>${esc(l)}</td>${Object.values(splits).map(s=>`<td>${count(s.by_label[l])}</td>`).join('')}<td>${count(Object.values(splits).reduce((a,s)=>a+s.by_label[l],0))}</td></tr>`).join('')}</tbody>
        <tfoot><tr><th>合计</th><th>${count(splits.train.n)}</th><th>${count(splits.dev.n)}</th><th>${count(splits.test.n)}</th><th>${count(dataCount)}</th></tr></tfoot></table></div>
      <p class="note">训练集标题平均 ${splits.train.mean_chars} 字，中位数 ${splits.train.p50} 字，95% 分位数为 ${splits.train.p95} 字。</p>
    </section>`
    state.report = report
    $('inspect-model').onchange = () => renderMetrics($('inspect-model').value)
    document.querySelectorAll('.metric-name').forEach(b => b.onclick = () => {
      $('inspect-model').value = b.dataset.metric
      renderMetrics(b.dataset.metric)
      $('metrics-panel').scrollIntoView({block:'start'})
      $('inspect-model').focus({preventScroll:true})
    })
    renderMetrics(best)
  } catch(e) { root.innerHTML = empty(e.message, 'bars') }
}
function renderMetrics(key) {
  const {labels, models} = state.report
  const model = models[key]
  const stats = model.review
  const flagged = stats ? `<p class="note" id="flag-stats">共 ${count(model.n)} 条，前三个候选频道的命中率为 ${pct(model.top3,2)}。建议复核的 ${count(stats.flagged)} 条里有 ${count(stats.flagged_wrong)} 条错分，未提示的 ${count(stats.unflagged)} 条里仍有 ${count(stats.unflagged_wrong)} 条错分。</p>` : ''
  const errors = []
  model.confusion.forEach((row,i)=>row.forEach((n,j)=>{
    if (i !== j) errors.push({n,real:labels[i],pred:labels[j]})
  }))
  const worst = errors.sort((a,b)=>b.n-a.n)[0]
  $('metrics-detail').innerHTML = `<div class="metric-grid"><div class="table-scroll"><table class="per-class">
    <thead><tr><th>频道</th><th>精确率</th><th>召回率</th><th>F1</th></tr></thead><tbody>
    ${model.classes.map(r=>`<tr><td>${esc(r.label)}</td><td>${pct(r.precision)}</td><td>${pct(r.recall)}</td><td>${pct(r.f1)}</td></tr>`).join('')}
    </tbody></table></div>
    <div class="table-scroll"><table class="matrix" aria-label="混淆矩阵，行是真实频道，列是预测频道">
      <thead><tr><th></th>${labels.map(l=>`<th>${esc(l)}</th>`).join('')}</tr></thead>
      <tbody>${model.confusion.map((row,i)=>`<tr><th>${esc(labels[i])}</th>${row.map((n,j)=>{
        const scale = Math.min(1,n/Math.max(1,model.classes[i].support))
        const color = i === j ? '255,194,30' : '182,95,46'
        const opacity = i === j ? scale*.85 : Math.min(.48,Math.sqrt(scale))
        return `<td title="真实${esc(labels[i])}，预测${esc(labels[j])}，共 ${n} 条" style="background:rgba(${color},${opacity})">${n}</td>`
      }).join('')}</tr>`).join('')}</tbody></table></div></div>
    <p class="note">混淆矩阵按行读取，行是真实频道，列是预测频道。${worst?.n ? `最常见的误判是将${esc(worst.real)}归为${esc(worst.pred)}，共 ${worst.n} 条。` : ''}</p>${flagged}`
}

function filters() {
  return new URLSearchParams({q: $('query').value, label: $('filter-label').value,
    model: $('filter-model').value, reviewed: $('reviewed').value})
}
const shortDate = iso => new Date(iso).toLocaleString('zh-CN', {
  month:'2-digit', day:'2-digit', hour:'2-digit', minute:'2-digit', hour12:false
})
async function showHistory(page = 0) {
  const token = ++state.historyId, query = filters(), limit = 10
  const root = $('history-body')
  $('history-export').href = '/api/history.csv?' + query
  try {
    const data = await api(`/api/history?${query}&limit=${limit}&offset=${page * limit}`)
    if (token !== state.historyId) return
    if (page && !data.rows.length) return showHistory(Math.max(0,Math.ceil(data.total/limit)-1))
    state.historyPage = page
    const anyFilters = $('query').value || $('filter-label').value || $('filter-model').value || $('reviewed').value !== '0'
    root.innerHTML = data.rows.length ? `<div class="table-scroll"><table class="records"><thead>
      <tr><th>时间</th><th>新闻文本</th><th>模型</th><th>预测频道</th><th>置信度</th><th>复核标签</th></tr></thead>
      <tbody>${data.rows.map(r=>`<tr data-id="${r.id}"><td>${esc(shortDate(r.created))}</td>
      <td><button type="button" class="record-name">${esc(r.text)}</button></td><td>${esc(modelName(r.model))}</td>
      <td>${esc(r.label)}</td><td>${esc(prob(r.confidence))}</td><td>${r.correction ? esc(r.correction) : r.review ? '<span class="review">建议复核</span>' : '—'}</td></tr>`).join('')}
      </tbody></table></div>` : empty(anyFilters ? '没有符合条件的记录，请调整筛选项。' :
        '还没有记录。勾选“保存到历史记录”并开始分类即可。', 'history')
    root.querySelectorAll('[data-id]').forEach(tr => tr.onclick = () => openRecord(tr.dataset.id))
    $('pagination').innerHTML = data.total ? `<span>共 ${count(data.total)} 条</span>
       <button class="outline" id="prev" ${page ? '' : 'disabled'}>上一页</button>
       <span>${page+1} / ${Math.ceil(data.total/limit)}</span>
       <button class="outline" id="next" ${(page+1)*limit>=data.total ? 'disabled' : ''}>下一页</button>` : ''
    if (data.total) {
      $('prev').onclick = () => showHistory(page-1)
      $('next').onclick = () => showHistory(page+1)
    }
  } catch (e) {
    if (token === state.historyId) {
      root.innerHTML = empty(e.message)
      $('pagination').innerHTML = ''
    }
  }
}
async function openRecord(id) {
  const url = '/api/history/' + id
  try {
    const r = await api(url)
    if (state.view !== 'history') return
    modal('记录详情', `<div class="record-text">${esc(r.text)}</div>
      <p class="note">${esc(modelName(r.model))} · ${esc(new Date(r.created).toLocaleString('zh-CN'))} · ${esc(ms(r.elapsed_ms))}</p>
      ${resultHeader(r)}
      ${r.ranked.length ? bars(r.ranked.slice(0,3)) : `<p>${esc(r.reason)}</p>`}
      ${r.review ? `<p class="review-text">${esc(r.review)}</p>` : ''}
      <div class="review-controls"><label for="correction">人工复核</label><select id="correction">
      ${options([{value:'',label:'未复核'},...labels()],r.correction||'')}</select>
      <button class="ts-button" type="button" id="correct">保存复核</button></div>
      <div class="modal-actions"><button type="button" class="plain danger" id="remove">${icon('trash',16)}删除</button>
      <button class="outline" type="button" id="again">重新分类</button></div>`)
    $('correct').onclick = async () => {
      $('correct').disabled = true
      try {
        await api(url, {label:$('correction').value || null}, 'PATCH')
        $('dialog').close()
        toast('复核标签已保存')
        await showHistory(state.historyPage)
      } catch(e) { toast(e.message); if ($('correct')) $('correct').disabled = false }
    }
    $('remove').onclick = () => {
      modal('删除这条记录？', `<p>将删除这条新闻的预测和复核标签，无法恢复。</p>
        <div class="modal-actions"><button type="button" class="outline" id="keep">取消</button>
        <button type="button" class="outline danger" id="confirm-remove">确认删除</button></div>`)
      $('keep').onclick = () => openRecord(id)
      $('confirm-remove').onclick = async () => {
        try {
          await api(url, undefined, 'DELETE')
          $('dialog').close()
          toast('记录已删除')
          await showHistory(state.historyPage)
        } catch (e) { toast(e.message) }
      }
    }
    $('again').onclick = () => {
      if (state.busy) return toast('当前分类仍在处理，请稍后再试')
      $('dialog').close()
      state.single = makeDraft(r.text, false)
      if (state.meta.models.some(x=>x.available && x.id === r.model && x.id !== 'llm')) state.single.model = r.model
      setMode('single')
      location.hash = 'classify'
      requestAnimationFrame(() => $('news').focus())
    }
  } catch(e) { toast(e.message) }
}
$('filters').onsubmit = e => { e.preventDefault(); showHistory() }
$('filters').onreset = () => setTimeout(() => showHistory(), 0)
for (const id of ['filter-model','filter-label','reviewed']) $(id).onchange = () => showHistory()

function route() {
  $('toast').hidden = true
  const name = location.hash.slice(1)
  const view = ['history','report'].includes(name) ? name : 'classify'
  state.view = view
  document.querySelectorAll('.view').forEach(s => { s.hidden = s.id !== view })
  document.querySelectorAll('nav a').forEach(a=>{
    if (a.dataset.view === view) a.setAttribute('aria-current','page')
    else a.removeAttribute('aria-current')
  })
  if ($('dialog').open) $('dialog').close()
  document.title = ({history:'历史记录', report:'模型评测', classify:'新闻分类'})[view] + ' · 蜂窝头条'
  if (view === 'history') showHistory(state.historyPage)
  if (view === 'report') showReport()
  window.scrollTo(0,0)
}

async function boot() {
  try {
    $('submit').disabled = true
    state.meta = await api('/api/meta')
    const meta = state.meta
    if (!meta.default) throw new Error('未找到可用模型，请检查 models 目录')
    $('service').innerHTML = `<span class="dot ready"></span>本地服务在线`
    $('filter-label').innerHTML += options(labels())
    $('filter-model').innerHTML += options(meta.models.map(m => ({value:m.id, label:m.name})))
    setMode('single')
    route()
    window.addEventListener('hashchange', route)
    await run(true)
  } catch (err) {
    $('fatal').hidden = false
    $('fatal').textContent = err.message
    $('service').textContent = '服务未就绪'
    $('submit').disabled = true
  }
}
boot()
