/* 线性图标和频道插图。所有几何形状随页面离线提供。 */
const lineIcons = {
  help: '<circle cx="12" cy="12" r="9.25"/><path d="M9.3 9a2.75 2.75 0 0 1 5.4.7c0 2.1-2.7 2.1-2.7 4M12 17h.01"/>',
  note: '<path d="M14 3H5v18h14V8l-5-5Zm0 0v5h5M8.5 12h7m-7 4H14"/>',
  layers: '<path d="m3 7.5 9-4.4 9 4.4-9 4.6L3 7.5Zm0 4.5 9 4.5 9-4.5M3 16.5l9 4.4 9-4.4"/>',
  shuffle: '<path d="M3 7h3c4.5 0 7.5 10 12 10h3m-3-3 3 3-3 3M3 17h3c1.6 0 2.8-1.25 4.1-3m3.8-4C15 8.25 16.5 7 18 7h3m-3-3 3 3-3 3"/>',
  cpu: '<rect x="5" y="5" width="14" height="14" rx="2.2"/><path d="M9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3M19 9h3m-3 6h3"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  right: '<path d="m9 5 7 7-7 7"/>',
  scan: '<path d="M3 9V5q0-2 2-2h4m6 0h4q2 0 2 2v4m0 6v4q0 2-2 2h-4m-6 0H5q-2 0-2-2v-4M3 12h18"/>',
  copy: '<rect x="8" y="8" width="12.5" height="13" rx="2"/><path d="M15.5 5.4V5q0-2-2-2h-8q-2 0-2 2v8q0 2 2 2h.4"/>',
  upload: '<path d="M4 15v4q0 2 2 2h12q2 0 2-2v-4M12 15V3m-5 5 5-5 5 5"/>',
  download: '<path d="M4 16v3q0 2 2 2h12q2 0 2-2v-3M12 3v12m-5-5 5 5 5-5"/>',
  search: '<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
  close: '<path d="M5 5l14 14M5 19 19 5"/>',
  time: '<circle cx="12" cy="13" r="8"/><path d="M12 10v3l2.8 1.5M10 2h4m4.5 5.5L20 6"/>',
  arrow: '<path d="M4 12h16m-7-7 7 7-7 7"/>',
  history: '<path d="M4 6v5h5M4 11a8 8 0 1 1 1 6M12 8v5l3 1.5"/>',
  trash: '<path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/>',
  bars: '<path d="M4 4v16h16M8 15V9m5 6V5m5 10v-3"/>',
  check: '<path d="m5 12 5 5 10-10"/>',
  grid: '<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z"/>',
  finance: '<circle cx="12" cy="12" r="9"/><path d="m8 7 4 5 4-5m-8 5h8m-8 3h8m-4-3v6"/>',
  home: '<path d="m2 11 10-8 10 8M5 9v12h14V9m-10 12v-7h6v7"/>',
  stocks: '<path d="M3 18 9 11l4 4 8-10m-6 0h6v6M4 21h16"/>',
  school: '<path d="m2 9 10-5 10 5-10 5L2 9Zm4 2v6q6 5 12 0v-6m3-1v7"/>',
  people: '<circle cx="10" cy="8" r="4"/><path d="M3 20v-2q0-4 7-4t7 4v2m0-16a4 4 0 0 1 0 8m2 2q3 1 3 5"/>',
  policy: '<path d="m2 8 10-5 10 5H2ZM3 20h18M5 17h14M6 11v6m4-6v6m4-6v6m4-6v6"/>',
  sports: '<circle cx="12" cy="12" r="9.5"/><path d="M3.5 8h2L8 4M8 20l-2.5-5 4-2m10.5-5h-2l-2-4m0 16 2-5-4-2m-6-3 4-3 4 3-1.7 5H9.7L8 10Zm4-3V3M9.7 15l-2 3m6.6-3 2 3"/>',
  game: '<path d="M8 6h8q4 0 5 6l1 5q-1 5-6-1H8q-5 6-6 1l1-5q1-6 5-6Z"/><path d="M6 11h4M8 9v4m7-1h.1m2.8-2h.1"/>',
  film: '<path d="M3 9h18v11H3zM3 9 2 5l18-3 1 4L3 9Zm4-5 4 3m2-4 4 3M10 12l5 2.5-5 2.5z"/>'
}
function icon(name, size = 18) {
  return '<svg class="icon" width="' + size + '" height="' + size + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (lineIcons[name] || lineIcons.grid) + '</svg>'
}
document.querySelectorAll('[data-icon]').forEach(el => { el.outerHTML = icon(el.dataset.icon) })

function illustration(label) {
  const kinds = { 科技: 'cpu', 财经: 'finance', 股票: 'stocks', 体育: 'sports', 房产: 'home',
    教育: 'school', 社会: 'people', 时政: 'policy', 游戏: 'game', 娱乐: 'film' }
  const hex = 'M85 9q4-2 8 0l34 19q4 2 4 7v37q0 5-4 7L93 98q-4 2-8 0L51 79q-4-2-4-7V35q0-5 4-7z'
  return `<svg class="category-art" viewBox="0 0 166 119" fill="none" aria-hidden="true">
    <g stroke="#242521" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
      <g transform="translate(-2 2) rotate(12 90 54)">
        <path d="${hex}" transform="translate(6 7)" fill="#252621"/>
        <path d="${hex}" transform="translate(3 3.5)" fill="#fffefa"/>
        <path d="${hex}" fill="#ffc827"/>
        <path d="M54 39v-4l34-19M124 66v5l-9 5" stroke="#fff2ad" stroke-width="3"/>
        <g transform="translate(62 27) scale(2.25)" stroke-width="1.85">${lineIcons[kinds[label] || 'layers']}</g>
      </g>
      <path d="m137 15 2 7 7 2-7 2-2 7-2-7-7-2 7-2z" fill="#fff" stroke-width="1.9"/>
      <path d="M29 74v10m-5-5h10M33 27l-4-6m-2 12-8-2m20-10v-7M137 88l6 6m-1-13 8 2" stroke-width="2.2"/>
      <circle cx="27" cy="52" r="2" fill="#242521" stroke="none"/>
      <circle cx="145" cy="47" r="3" fill="#ffcc30" stroke-width="1.8"/>
      <path d="m45 94 4 4-4 4-4-4z" fill="#ffcc30" stroke-width="1.6"/>
    </g>
  </svg>`
}
