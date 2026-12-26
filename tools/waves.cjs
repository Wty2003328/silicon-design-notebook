/* Run from the repository root after npm ci --prefix tools --ignore-scripts. */
const fs = require('node:fs')
const wave = require('wavedrom')
const { stringify } = require('onml')

function render(file) {
  const src = JSON.parse(fs.readFileSync(file, 'utf8'))
  // The Markdown caption carries the text. Keep ticks and event markers on the plot.
  for (const key of ['head','foot']) if (src[key]) delete src[key].text
  if (src.edge) src.edge = src.edge.map(e => e.split(' ')[0]).filter(e => e.length > 2)
  const svg = wave.renderAny(0, src, wave.waveSkin)
  if (svg[0] !== 'svg') throw new Error(file)
  const attr = svg[1]
  const w = Number(attr.width), h = Number(attr.height)
  if (!(w > 0 && h > 0)) throw new Error(file)
  const pad = 12
  attr.viewBox = [-pad, -pad, w + 2*pad, h + 2*pad].join(' ')
  attr.width = w + 2*pad
  attr.height = h + 2*pad
  svg.splice(2,0,['rect',{x:-pad,y:-pad,width:attr.width,height:attr.height,fill:'#fff'}])
  const text = stringify(svg).replaceAll('font-family:Helvetica','font-family:Arial,Helvetica,sans-serif')
    .replaceAll('font-size:11pt','font-size:13px').replaceAll('#0041c4','#10566b')
  fs.writeFileSync(file.replace(/\.json$/, '.svg'), text + '\n')
}
const dir = 'figures/timing/'
for (const file of fs.readdirSync(dir).filter(n => n.endsWith('.json'))) render(dir+file)
