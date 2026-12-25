// Preview and export use the same full-resolution canvas. Guides and handles
// stay in the DOM so they cannot appear in a downloaded ad.
const faces = {
  sans: '"PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif',
  serif: '"Songti SC","STSong","SimSun","Noto Serif CJK SC",serif',
  round: '"Yuanti SC","YouYuan","Hiragino Maru Gothic ProN",ui-rounded,sans-serif'
}
export const clamp = (n, low=0, high=1) => Math.min(high, Math.max(low, n))
export const layouts = {
  top: ['顶部', .5, .075, 'center'],
  bottom: ['底部', .5, .925, 'center'],
  left: ['左侧', .06, .5, 'left'],
  center: ['居中', .5, .5, 'center'],
  right: ['右侧', .94, .5, 'right']
}

function wrap(ctx, value, limit) {
  const lines = []
  for (const paragraph of value.trim().split('\n')) {
    let line = ''
    for (const part of paragraph.match(/[a-zA-Z0-9]+|./gu) || []) {
      const tokens = ctx.measureText(part).width > limit ? Array.from(part) : [part]
      for (const token of tokens) {
        if (line && ctx.measureText(line + token).width > limit) {
          lines.push(line.trim())
          line = ''
        }
        line += token
      }
    }
    lines.push(line.trim())
  }
  return lines
}

function typeset(ctx, state, w, h) {
  const narrow = ['left', 'right'].includes(state.layout)
  const width = w * (narrow ? .53 : .90)
  const size = Math.min(w, h * 1.22) * state.scale / 100
  function measure(k) {
    const blocks = []
    let height = 0
    let widest = 0
    for (const [key, factor, weight, gap] of [
      ['headline', .099, 900, 0], ['subhead', .038, 500, .019], ['cta', .034, 650, .037]
    ]) {
      if (!state[key].trim()) continue
      const button = key === 'cta'
      let px = size * k * factor
      ctx.font = weight + ' ' + px + 'px ' + faces[state.font]
      const xPad = button ? size * k * .045 : 0
      if (button) {
        px *= Math.min(1, (width - 2 * xPad) / ctx.measureText(state[key]).width)
        ctx.font = weight + ' ' + px + 'px ' + faces[state.font]
      }
      const lines = wrap(ctx, state[key], width - 2*xPad)
      const span = Math.max(...lines.map(text => ctx.measureText(text).width)) + 2*xPad
      const lineHeight = px * (button ? 2.12 : key === 'headline' ? 1.17 : 1.45)
      if (height) height += gap * size * k
      blocks.push({button, lines, span, offset: height, lineHeight, font: ctx.font})
      widest = Math.max(widest, span)
      height += lines.length * lineHeight
    }
    return {blocks, height, width: widest}
  }
  let result = measure(1)
  if (result.height > h * .88) result = measure(h * .88 / result.height)
  return result
}

function drawText(ctx, s, w, h) {
  const block = typeset(ctx, s, w, h)
  if (!block.blocks.length) return null
  const left = (w - block.width) * s.x
  const top = (h - block.height) * s.y
  const align = {left:0, center:.5, right:1}[s.align]
  ctx.textAlign = s.align
  ctx.textBaseline = 'middle'
  for (const part of block.blocks) {
    ctx.font = part.font
    ctx.fillStyle = s.color
    let x = left + block.width * align
    const y = top + part.offset
    if (part.button) {
      const start = x - part.span * align
      ctx.beginPath()
      ctx.roundRect(start, y, part.span, part.lineHeight, part.lineHeight / 2)
      ctx.fill()
      const [r,g,b] = s.color.slice(1).match(/../g).map(v => parseInt(v,16))
      ctx.fillStyle = r*.299 + g*.587 + b*.114 > 155 ? '#111827' : '#ffffff'
      x = start + part.span/2
      ctx.textAlign = 'center'
    }
    part.lines.forEach((text,i) => ctx.fillText(text, x, y + part.lineHeight * (i + .53)))
  }
  return {left, top, width:block.width, height:block.height}
}

export function paint(canvas, s, image, [w,h]) {
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w
    canvas.height = h
  }
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = s.background
  ctx.fillRect(0,0,w,h)
  let dx = 0, dy = 0
  if (image) {
    const ratio = (s.fit === 'cover' ? Math.max : Math.min)(w/image.width, h/image.height) * s.zoom/100
    dx = w - image.width * ratio
    dy = h - image.height * ratio
    ctx.imageSmoothingQuality = 'high'
    ctx.drawImage(image, dx*s.panX, dy*s.panY, w-dx, h-dy)
    ctx.fillStyle = 'rgba(0,0,0,' + s.shade/100 + ')'
    ctx.fillRect(0,0,w,h)
  }
  return {text:drawText(ctx,s,w,h), dx, dy}
}

export function dragOnCanvas(canvas, current, apply) {
  let drag
  const hit = (e, box) => {
    if (!box) return false
    const r = canvas.getBoundingClientRect()
    const x = (e.clientX-r.left) * canvas.width/r.width
    const y = (e.clientY-r.top) * canvas.height/r.height
    return x >= box.left-18 && x <= box.left+box.width+18 && y >= box.top-18 && y <= box.top+box.height+18
  }
  canvas.addEventListener('pointerdown', e => {
    if (e.button !== 0 || drag) return
    const {state, bounds} = current()
    const text = hit(e,bounds.text)
    const r = canvas.getBoundingClientRect()
    const dx = text ? canvas.width - bounds.text.width : bounds.dx
    const dy = text ? canvas.height - bounds.text.height : bounds.dy
    drag = {
      id:e.pointerId, left:e.clientX, top:e.clientY, state, text,
      width:dx*r.width/canvas.width, height:dy*r.height/canvas.height
    }
    canvas.setPointerCapture(e.pointerId)
  })
  canvas.addEventListener('pointermove', e => {
    if (!drag) {
      canvas.style.cursor = hit(e,current().bounds.text) ? 'move' : 'grab'
      return
    }
    if (drag.id !== e.pointerId) return
    const {state, text, width, height} = drag
    const [x,y] = text ? ['x','y'] : ['panX','panY']
    const move = (start, delta, span) => Math.abs(span)<1 ? start : clamp(start+delta/span)
    apply({[x]:move(state[x],e.clientX-drag.left,width),[y]:move(state[y],e.clientY-drag.top,height)},'drag')
  })
  canvas.addEventListener('lostpointercapture', () => {drag=null})
  canvas.addEventListener('keydown', e => {
    if (!e.key.startsWith('Arrow')) return
    e.preventDefault()
    const {state} = current()
    const key = ['ArrowUp','ArrowDown'].includes(e.key) ? 'y' : 'x'
    const dir = ['ArrowUp','ArrowLeft'].includes(e.key) ? -1 : 1
    apply({[key]:clamp(state[key]+dir*(e.shiftKey ? .05 : .01))}, 'move')
  })
}
