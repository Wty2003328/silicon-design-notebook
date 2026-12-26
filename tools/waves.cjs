/* Run from the repository root after npm ci --prefix tools --ignore-scripts. */
const fs = require('node:fs')
const wave = require('wavedrom')
const { stringify } = require('onml')

const ink = '#183449', teal = '#096160'
const children = el => el.filter(Array.isArray)
const byId = (el, id) => children(el).find(c => c[1]?.id === id)
const point = el => el[1].transform.match(/-?[\d.]+/g).map(Number)
const move = (el, x, y) => { el[1].transform = 'translate(' + x + ',' + y + ')' }
const label = (x, y, message, attrs = {}) =>
  ['text', {x, y, fill:ink, ...attrs}, message]

function badge(x, y, id) {
  return ['g', {transform:'translate(' + x + ',' + y + ')'},
    ['circle', {r:8,fill:teal}],
    label(0, 4, id, {'text-anchor':'middle',fill:'white',style:'font-weight:bold;font-size:13px'})]
}

// WaveDrom offers only integer multiples of 40 px. For a long trace, a smaller
// step can preserve label size at reading width. Scale geometry only, leaving
// signal names, bus values, and event tags at their natural sizes.
function fitColumns(svg, config) {
  if (!config?.stepPx) return
  const waves = byId(svg, 'waves_0'), lanes = byId(waves, 'lanes_0')
  const ratio = config.stepPx / (40 * (config.hscale || 1))
  const width = svg[1].width
  const left = point(lanes)[0] - 0.5
  svg[1].width = Math.ceil(left + (width - left - 20) * ratio + 20)
  children(waves).find(c=>c[0]==='rect')[1].width = svg[1].width
  const stretch = node => {
    node[1].transform = 'scale('+ratio+',1)'
    for (const el of children(node)) {
      if (el[0] !== 'text') continue
      const x = Number(el[1].x)
      el[1].transform = 'translate('+x+',0) scale('+(1/ratio)+',1) translate('+(-x)+',0)'
    }
  }
  for (const lane of children(lanes)) {
    if (!/^wavelane_\d+_/.test(lane[1]?.id)) continue
    stretch(children(lane).find(c => c[0]==='g'))
  }
  for (const node of children(byId(lanes,'gmarks_0'))) stretch(node)
  stretch(byId(lanes,'wavegaps_0'))
  for (const mark of children(byId(lanes,'wavearcs_0'))) {
    const [x, y] = point(mark)
    move(mark, x * ratio, y)
  }
}

// Drawing a WaveDrom arc over a bus can hide both its value and the transition.
// Place event tags in a gutter immediately above the signal. Keep the original
// source and destination in an aligned, self-contained key beneath the grid.
function annotate(svg, edges) {
  const waves = byId(svg, 'waves_0'), lanes = byId(waves, 'lanes_0')
  const arcs = byId(lanes, 'wavearcs_0')
  const events = new Map()
  for (const mark of children(arcs)) {
    const name = children(mark).find(c => c[0] === 'text')
    if (name) events.set(children(name)[0][2], point(mark))
  }
  arcs.splice(2)
  const keys = edges.map(edge => {
    const [code, ...words] = edge.split(' ')
    const from = code[0], to = code[code.length - 1]
    if (!events.has(from) || !events.has(to)) throw Error('Missing event in ' + code)
    return {from, to, arrow:code.includes('<->') ? '↔' : '→', description:words.join(' ')}
  })
  const used = new Set(keys.flatMap(k => [k.from,k.to]))
  const rows = [...new Set([...used].map(k => events.get(k)[1]))]
  const shifted = y => y + rows.filter(center => y >= center - 10).length * 18
  const h = Number(svg[1].height) + rows.length * 18
  const top = point(lanes)[1] - 0.5
  for (const row of [...children(lanes), ...children(byId(lanes,'wavegaps_0'))]) {
    if (!/^wave(lane|gap)_\d+_/.test(row[1]?.id)) continue
    const [x,y] = point(row)
    move(row, x, shifted(y))
  }
  for (const [x,y] of events.values()) {
    if (!Number.isFinite(x + y)) throw Error('Invalid event coordinate')
  }
  for (const tag of used) {
    const [x,y] = events.get(tag)
    const cy = shifted(y) - 24
    arcs.push(['path',{d:'M '+x+','+(cy+7)+' v 6',stroke:teal,'stroke-width':1.5}])
    arcs.push(badge(x,cy,tag))
  }
  for (const line of children(children(byId(lanes,'gmarks_0'))[0])) {
    if (line[0] === 'line') line[1].y2 += rows.length * 18
  }
  // A named signal group may include tagged rows. Extend the group brace too.
  for (const group of children(byId(waves,'groups_0'))) {
    for (const elem of children(group)) {
      if (elem[0] === 'path') {
        const [x,y,dy] = elem[1].d.match(/^m ([\d.]+),([\d.]+).*? l 0,([\d.]+)/).slice(1).map(Number)
        const start = shifted(y-top-1) + top + 1
        const end = shifted(y+dy+10-top) + top
        elem[1].d = 'm '+x+','+start+' c -3,0 -5,2 -5,5 l 0,'+(end-start-10)+' c 0,3 2,5 5,5'
      } else if (elem[0] === 'g') {
        const [x,y] = point(elem)
        move(elem,x,shifted(y-top)+top)
      }
    }
  }
  const key = ['g',{id:'event-key'}]
  key.push(['path',{d:'M 0,'+(h+6)+' h '+svg[1].width,stroke:'#b7cccf'}])
  keys.forEach(({from,to,arrow,description}, i) => {
    const y = h + 23 + 22*i
    key.push(badge(10,y,from))
    if (from !== to) {
      key.push(label(31,y+5,arrow,{'text-anchor':'middle',style:'font-size:17px;fill:'+teal}))
      key.push(badge(52,y,to))
    }
    key.push(label(71,y+5,description))
  })
  svg.push(key)
  svg[1].height = h + 16 + 22*keys.length
}

function render(file) {
  const src = JSON.parse(fs.readFileSync(file,'utf8'))
  const title = src.head?.text
  for (const key of ['head','foot']) if (src[key]) delete src[key].text
  const edges = src.edge
  delete src.edge
  const svg = wave.renderAny(0, src, wave.waveSkin)
  if (svg[0] !== 'svg') throw new Error(file)
  fitColumns(svg, src.config)
  if (edges) annotate(svg, edges)
  const attr = svg[1]
  const w = Number(attr.width), h = Number(attr.height)
  if (!(w > 0 && h > 0)) throw new Error(file)
  const pad = 12
  attr.viewBox = [-pad, -pad, w + 2*pad, h + 2*pad].join(' ')
  attr.width = w + 2*pad
  attr.height = h + 2*pad
  svg.splice(2,0,['rect',{x:-pad,y:-pad,width:attr.width,height:attr.height,fill:'#fff'}])
  if (title) svg.splice(2,0,['title',{},title])
  const text = stringify(svg).replaceAll('font-family:Helvetica','font-family:Arial,Helvetica,sans-serif')
    .replaceAll('font-size:11pt','font-size:13px').replaceAll('#0041c4',teal)
    .replaceAll('.muted{fill:#aaa}', '.muted{fill:#4b6276}')
    .replaceAll('stroke:#000;stroke-width:0.5','stroke:#899ba8;stroke-width:0.65')
    .replaceAll('stroke:#000;stroke-width:1;', 'stroke:'+ink+';vector-effect:non-scaling-stroke;stroke-width:1.2;')
    .replaceAll('#ffffb4','#e0f3ee').replaceAll('#ffe0b9','#ffe3c4')
    .replaceAll('#b9e0ff','#d2e8fc').replaceAll('#b9ffff','#d6f1f4')
  fs.writeFileSync(file.replace(/\.json$/, '.svg'), text + '\n')
}
const dir = 'figures/timing/'
for (const file of fs.readdirSync(dir).filter(n => n.endsWith('.json'))) render(dir+file)
