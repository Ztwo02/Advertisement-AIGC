export const $ = id => document.getElementById(id)
export const all = selector => [...document.querySelectorAll(selector)]
export function element(tag, className = '', text = '') {
  const el = document.createElement(tag)
  el.className = className
  el.textContent = text
  return el
}

const drawings = {
  folder:'M3 6q0-2 2-2h5l2 3h7q2 0 2 2v9q0 2-2 2H5q-2 0-2-2ZM3 10h18',
  down:'m6 9 6 6 6-6', arrow:'m9 6 6 6-6 6',
  pen:'m4 16 12-12q1-1 2 0l2 2q1 1 0 2L8 20l-5 1Zm10-10 4 4',
  cloud:'M7 19a5 5 0 0 1-2-9.6 7 7 0 0 1 13.5 1.1A4.3 4.3 0 0 1 18 19m-9-4 2.5 2.5L16 13',
  undo:'M4 5v6h6M4 11l4-4a8 8 0 1 1 0 12',
  redo:'M20 5v6h-6m6 0-4-4a8 8 0 1 0 0 12',
  eye:'M2 12q10-16 20 0Q12 28 2 12Zm13 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v4q0 1 1 1h14q1 0 1-1v-4',
  upload:'M12 15V3m-5 5 5-5 5 5M4 14v5q0 1 1 1h14q1 0 1-1v-5',
  clock:'M3 5v5h5m-5 0a9 9 0 1 1 1 7m8-10v6l4 2',
  spark:'M10 4c1.1 6.3 2.7 8 9 9-6.3 1-8 2.7-9 9-1-6.3-2.7-8-9-9 6.3-1 8-2.7 9-9ZM19 2v6m-3-3h6',
  size:'M3 7V4h4m10 0h4v3m0 10v3h-4M7 20H3v-3M7 8h10v8H7z',
  grid:'M3 3h18v18H3zm6 0v18m6-18v18M3 9h18M3 15h18',
  minus:'M5 12h14',plus:'M5 12h14M12 5v14',
  fit:'M4 9V4h5m6 0h5v5m0 6v5h-5M9 20H4v-5',
  image:'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2ZM3 16l6-6 5 5 3-3 4 4M16 8h.5',
  close:'m6 6 12 12M6 18 18 6',
  move:'M12 2v20M2 12h20M9 5l3-3 3 3M9 19l3 3 3-3M5 9l-3 3 3 3m14-6 3 3-3 3',
  left:'M3 5h18M3 10h12M3 15h16M3 20h9',
  center:'M3 5h18M6 10h12M4 15h16M7 20h10',
  right:'M3 5h18M9 10h12M5 15h16M12 20h9',
  check:'M4 12l5 5L20 6',trash:'M3 6h18M9 6V3h6v3m-10 0 1 15h12l1-15M10 10v7m4-7v7'
}
export function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  svg.setAttribute('viewBox','0 0 24 24')
  svg.setAttribute('aria-hidden','true')
  const path = document.createElementNS(svg.namespaceURI,'path')
  path.setAttribute('d',drawings[name])
  svg.append(path)
  return svg
}
all('[data-icon]').forEach(i => i.replaceWith(icon(i.dataset.icon)))

export function action(label, className, handler, symbol) {
  const b = element('button',className,label)
  if (symbol) b.prepend(icon(symbol))
  b.onclick = handler
  return b
}

let timeout
export function notify(message, error=false) {
  const node = $('modal').open ? $('body').querySelector('.feedback') : $('toast')
  clearTimeout(timeout)
  node.hidden = false
  node.classList.toggle('error', error)
  node.textContent = message
  timeout = setTimeout(() => {node.hidden = true}, error ? 8500 : 3000)
}
export function modal(title, className='') {
  const body = $('body')
  const feedback = element('div','feedback')
  feedback.hidden = true
  feedback.setAttribute('role','status')
  $('toast').hidden = true
  body.replaceChildren(feedback)
  $('actualSize').hidden = className !== 'preview'
  $('modalTitle').textContent = title
  $('modal').className = className
  if (!$('modal').open) $('modal').showModal()
  body.scrollTop = 0
  return body
}
export const close = () => $('modal').close()
$('close').onclick = close
$('modal').onclick = e => {
  if (e.target !== $('modal')) return
  const r = $('modal').getBoundingClientRect()
  if (e.clientX<r.left || e.clientX>r.right || e.clientY<r.top || e.clientY>r.bottom) close()
}
export function confirmAction(title, note, label, handler) {
  const body = modal(title)
  const button = action(label,'danger',async () => {
    button.disabled = true
    try { await handler() } finally { button.disabled = false }
  })
  const row = element('div','actions')
  row.append(action('取消','secondary',close),button)
  body.append(element('p','',note),row)
}
export const stamp = iso => new Date(iso).toLocaleString('zh-CN',{dateStyle:'medium',timeStyle:'short'})
window.addEventListener('unhandledrejection', event => {
  notify(event.reason?.message || '操作未完成，请重试。',true)
})

export async function request(path, method='GET', data) {
  const upload = data instanceof File
  let response
  try {
    response = await fetch('/api/'+path,{
      method,
      headers: data ? {'Content-Type':upload ? data.type : 'application/json'} : {},
      body:upload ? data : JSON.stringify(data)
    })
  } catch {
    throw new Error('未能连接工作台，请检查本地服务。若已提交生图，请先查看生成记录。')
  }
  if (response.status === 204) return
  const result = await response.json().catch(() => null)
  if (!response.ok) {
    const error = new Error(result?.detail || '服务异常，请检查本地服务和磁盘空间。')
    error.status = response.status
    throw error
  }
  return result
}
