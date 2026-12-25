import { $, all, action, close, confirmAction, element, icon, modal, notify, request, stamp } from './ui.js'
import { clamp, dragOnCanvas, layouts, paint } from './poster.js'

const canvas = $('canvas')
const fields = all('[data-bind]')
const undo = [], redo = []
const resetCrop = {panX:.5, panY:.5, zoom:100, fit:'cover'}
let config, project, state, saved, timer, saving, group, groupTime, conflict=false
let bitmap, loadingId, bounds = {}, zoomFactor=1, uploading=false, writing=false, generating=false
const path = () => 'projects/'+project.id
const assetUrl = id => '/api/'+path()+'/assets/'+id
const format = () => config.formats[state.ratio]
const serialize = () => JSON.stringify([project.name,state])
const dirty = () => project && saved !== serialize()

function saveLabel(label, error=false) {
  $('saveText').textContent = label
  $('save').classList.toggle('error',error)
}
function queue() {
  clearTimeout(timer)
  if (conflict) return
  saveLabel('待保存')
  timer = setTimeout(() => flush().catch(e => notify(e.message,true)),550)
}
async function flush() {
  clearTimeout(timer)
  while (saving) await saving
  if (!dirty()) return
  const snapshot = serialize()
  const {revision,name} = project
  saveLabel('保存中…')
  saving = request(path(),'PUT',{name,state,revision}).then(result => {
    saved = snapshot
    Object.assign(project,result)
    saveLabel(dirty() ? '待保存' : '已保存')
  }).catch(error => {
    conflict = error.status === 409
    saveLabel(conflict ? '另存副本' : '保存失败',true)
    throw error
  }).finally(() => { saving=null })
  await saving
  if (dirty()) await flush()
}
function edit(patch, key='') {
  if (!Object.keys(patch).some(k => patch[k] !== state[k])) return
  const time = Date.now()
  if (!key || key !== group || time-groupTime > 700) {
    undo.push(state)
    if (undo.length > 80) undo.shift()
  }
  group = key
  groupTime = time
  redo.length = 0
  state = {...state,...patch}
  sync()
  queue()
}
function travel(from,to) {
  if (!from.length) return
  to.push(state)
  state = from.pop()
  group = null
  sync()
  queue()
}
$('save').onclick = async () => {
  if (conflict) return nameForm('duplicate')
  await flush()
  notify('已保存到本机')
}
$('undo').onclick = () => travel(undo,redo)
$('redo').onclick = () => travel(redo,undo)
window.addEventListener('beforeunload', e => {
  if (dirty() || uploading) { e.preventDefault(); e.returnValue = true }
})
document.addEventListener('visibilitychange', () => {
  if (document.hidden && dirty()) flush().catch(e => notify(e.message,true))
})
document.addEventListener('keydown', e => {
  if (!project || $('modal').open || !(e.metaKey || e.ctrlKey)) return
  const key = e.key.toLowerCase()
  if (key === 's') { e.preventDefault(); $('save').click() }
  if (key !== 'z' || e.target.matches('input,textarea')) return
  e.preventDefault()
  $(e.shiftKey ? 'redo' : 'undo').click()
})

function fitCanvas() {
  if (!state) return
  const area = $('viewport')
  const [w,h] = format()
  const factor = Math.min((area.clientWidth-40)/w,(area.clientHeight-24)/h) * zoomFactor
  $('artboard').style.width = Math.max(1,Math.floor(w*factor))+'px'
  $('zoom').textContent = Math.round(100*factor)+'%'
  $('less').disabled = zoomFactor <= .5
  $('moreZoom').disabled = zoomFactor >= 3
}
new ResizeObserver(fitCanvas).observe($('viewport'))
function zoom(value) {
  zoomFactor = clamp(value,.5,3)
  fitCanvas()
}
$('zoom').onclick = $('fit').onclick = () => zoom(1)
$('less').onclick = () => zoom(zoomFactor-.25)
$('moreZoom').onclick = () => zoom(zoomFactor+.25)
$('guides').onclick = () => {
  $('lines').hidden = !$('lines').hidden
  $('guides').setAttribute('aria-pressed',!$('lines').hidden)
}
function draw() {
  if (loadingId !== state.image) {
    bitmap = null
    loadingId = state.image
    if (loadingId) {
      const id = loadingId
      const image = new Image()
      image.onload = () => { if (state.image === id) { bitmap=image; draw() } }
      image.onerror = () => { if (state.image === id) notify('底图加载失败，请重新选择素材。',true) }
      image.src = assetUrl(id)
    }
  }
  bounds = paint(canvas,state,bitmap,format())
  const blank = !state.image && !bounds.text && state.background === '#ffffff'
  $('start').hidden = !blank || generating
  $('export').disabled = $('preview').disabled = blank || Boolean(state.image && !bitmap)
  canvas.setAttribute('aria-label',[state.product,state.headline,state.subhead,state.cta].filter(Boolean).join('，') || '空白画布')
}
dragOnCanvas(canvas,() => ({state,bounds}),edit)

function panel(id) {
  if (id === 'assets') return library()
  $('editor').dataset.panel = id
  $('imagePanel').hidden = id !== 'image'
  $('copyPanel').hidden = id === 'image'
  all('button[data-panel]').forEach(b => b.setAttribute('aria-pressed',
    b.dataset.panel === id || (id === 'generate' && b.closest('.tabs') && b.dataset.panel === 'copy')))
}
all('button[data-panel]').forEach(b => b.onclick = () => panel(b.dataset.panel))
function controls() {
  for (const [ratio,[w,h,label]] of Object.entries(config.formats)) {
    $('ratio').add(new Option(label+'  '+ratio+'  ·  '+w+' × '+h,ratio))
  }
  for (const name of config.models) {
    $('model').add(new Option('千问图像 2.1 '+(name.endsWith('pro')?'Pro':'Turbo'),name))
  }
  fields.forEach(field => {
    const k = field.dataset.bind
    field.oninput = () => {
      if (k === 'ratio') zoom(1)
      edit({[k]:field.type==='range' ? Number(field.value) : field.value},k)
    }
  })
  for (const [value,[label,x,y,align]] of Object.entries(layouts)) {
    const btn = action('','layout '+value,() => edit({layout:value,x,y,align}))
    btn.dataset.layout = value
    btn.title = label
    btn.setAttribute('aria-label', label)
    btn.append(element('span'))
    $('layouts').append(btn)
  }
  for (const [name,label] of Object.entries({left:'左对齐',center:'居中对齐',right:'右对齐'})) {
    const btn = action('','',() => edit({align:name}),name)
    btn.dataset.align = name
    btn.title = label
    btn.setAttribute('aria-label',label)
    $('align').append(btn)
  }
  for (const [color,label] of Object.entries({'#ffffff':'白色','#16233f':'墨蓝','#121212':'黑色','#ffbe37':'金黄','#cf3838':'朱红'})) {
    const btn = action('','swatch',() => edit({color}))
    btn.setAttribute('aria-label',label)
    btn.style.backgroundColor = color
    btn.dataset.color = color
    $('swatches').append(btn)
  }
  $('offline').hidden = config.configured
  if (!config.configured) $('copyNote').textContent = '未配置百炼密钥，可手动填写文案。'
  panel('generate')
}
function sync() {
  $('projectName').textContent = project.name
  document.title = project.name+' · Advertisement'
  $('undo').disabled = !undo.length
  $('redo').disabled = !redo.length
  for (const field of fields) {
    const val = String(state[field.dataset.bind])
    if (field.value !== val) field.value = val
    if (field.type === 'range') field.nextElementSibling.textContent = val+'%'
  }
  for (const key of ['layout','color','align']) {
    all('[data-'+key+']').forEach(btn => btn.setAttribute('aria-pressed', btn.dataset[key] === state[key]))
  }
  $('chars').textContent = state.prompt.length+' / 1200'
  const [w,h] = format()
  $('ratioLabel').textContent = state.ratio+'  ·  '+w+' × '+h
  const ref = project.assets.find(asset => asset.id === state.reference)
  $('reference').hidden = $('clearRef').hidden = !ref
  $('upload').hidden = Boolean(ref)
  if (ref) {
    if ($('refThumb').firstChild?.getAttribute('src') !== assetUrl(ref.id)) $('refThumb').replaceChildren(assetImage(ref))
    $('refSize').textContent = ref.meta.width+' × '+ref.meta.height+' px'
  }
  all('#thumbs [data-id]').forEach(item => item.setAttribute('aria-pressed',item.dataset.id === state.image))
  $('write').disabled = writing || !config.configured || conflict
  $('generate').disabled = generating || uploading || !config.configured || conflict
  $('clearImage').disabled = !state.image
  $('providerNote').textContent = !config.configured ? '配置百炼密钥后可生成' :
    (ref ? '资料和参考图发送至百炼，消耗 1 张额度' : '商品资料发送至百炼，消耗 1 张额度')
  $('progress').hidden = !generating
  $('generate').querySelector('span').textContent = generating ? '正在生成…' : '生成底图'
  $('write').querySelector('span').textContent = writing ? '撰写中…' : 'AI 写文案'
  fitCanvas()
  draw()
}

function assetImage(asset) {
  const image = element('img')
  image.alt = asset.kind === 'upload' ? '上传图片' : '生成底图'
  image.loading = 'lazy'
  image.src = assetUrl(asset.id)
  return image
}
function useImage(image) {
  edit({image,...resetCrop})
}
function thumbs() {
  const add = action('','add',choose,'plus')
  add.title = '添加素材'
  add.setAttribute('aria-label','添加素材')
  $('total').textContent = project.assets.length
  $('thumbs').replaceChildren(add)
  for (const asset of project.assets) {
    const btn = action('','thumb',() => useImage(asset.id))
    btn.dataset.id = asset.id
    btn.append(assetImage(asset))
    btn.title = (asset.meta.model || '上传图片')+' · '+stamp(asset.created_at)
    btn.setAttribute('aria-pressed',asset.id === state.image)
    $('thumbs').append(btn)
  }
  if (!project.assets.length) $('thumbs').append(element('small','','上传的图片和生成的底图会保存在这里'))
}

function choose() { if (!uploading) $('file').click() }
$('start').onclick = $('upload').onclick = $('replace').onclick = choose
$('refThumb').onclick = () => useImage(state.reference)
$('clearRef').onclick = () => edit({reference:null})
$('clearImage').onclick = () => useImage(null)
$('resetImage').onclick = () => edit({...resetCrop,shade:0,background:'#ffffff'})
$('file').onchange = e => {
  const file = e.target.files[0]
  e.target.value = ''
  if (file) upload(file)
}
document.addEventListener('dragover', e => {
  if (e.dataTransfer.types.includes('Files')) {e.preventDefault(); $('editor').classList.add('over')}
})
document.addEventListener('dragleave', e => {
  if (!e.relatedTarget) $('editor').classList.remove('over')
})
document.addEventListener('drop', e => {
  e.preventDefault()
  $('editor').classList.remove('over')
  if (!project || $('modal').open) return
  if (e.dataTransfer.files.length !== 1) return notify('请一次拖入一张商品图。',true)
  upload(e.dataTransfer.files[0])
})
async function upload(file) {
  if (uploading) return
  if (file.size > 10*1024*1024) return notify('图片超过 10 MB，请压缩后上传。',true)
  uploading = true
  sync()
  notify('正在导入图片…')
  try {
    const asset = await request(path()+'/assets','POST',file)
    project.assets.unshift(asset)
    thumbs()
    edit({reference:asset.id,image:asset.id,...resetCrop,fit:'contain'})
    await flush()
    notify('已设为参考图和底图，原素材保留在项目中')
  } finally { uploading=false; sync() }
}

function library() {
  const body = modal('项目素材')
  body.append(action('添加图片','secondary wide',() => {close(); choose()},'plus'))
  for (const asset of project.assets) {
    const row = element('div','list-item')
    const main = element('div','grow')
    const {model,width,height} = asset.meta
    main.append(element('strong','',model || '上传图片'),element('small','',width+' × '+height+' · '+stamp(asset.created_at)))
    const buttons = element('div','buttons')
    const bg = action(state.image === asset.id ? '当前底图' : '用作底图','link',() => {useImage(asset.id); close()})
    const ref = action(state.reference === asset.id ? '当前参考' : '用作参考','link',() => {edit({reference:asset.id}); close()})
    bg.disabled = state.image === asset.id
    ref.disabled = state.reference === asset.id
    const original = element('a','link','下载原图')
    original.download = asset.id+'.png'
    original.href = assetUrl(asset.id)
    buttons.append(bg,ref,original)
    main.append(buttons)
    const remove = action('','icon-btn',() => confirmAction('删除这张图片？','删除后无法恢复。','删除图片',async () => {
      await flush()
      const result = await request(path()+'/assets/'+asset.id+'?revision='+project.revision,'DELETE')
      openProject(result)
      library()
    }),'trash')
    remove.disabled = bg.disabled || ref.disabled || generating
    remove.title = remove.disabled ? '请先移除图片引用或等待生成结束' : '删除图片'
    remove.setAttribute('aria-label',remove.title)
    row.append(assetImage(asset),main,remove)
    body.append(row)
  }
}
$('library').onclick = library

function ready() {
  if (state.product.trim()) return true
  panel('generate')
  document.querySelector('[data-bind="product"]').focus()
  notify('请先填写商品名称。',true)
  return false
}
$('write').onclick = async () => {
  if (!ready() || writing) return
  writing = true
  sync()
  try {
    await flush()
    const draft = await request(path()+'/copy','POST',{revision:project.revision})
    const body = modal('文案建议')
    body.append(element('p','muted','请核对商品信息。采用后仍可修改或撤销。'))
    for (const [key,label] of Object.entries({headline:'主标题',subhead:'副标题',cta:'行动按钮',prompt:'画面描述'})) {
      body.append(element('h3','',label),element('p','',draft[key]))
    }
    const row = element('div','actions')
    const {headline,subhead,cta} = draft
    const use = patch => {edit(patch); panel('copy'); close()}
    row.append(action('仅用画面描述','secondary',() => use({prompt:draft.prompt})),
      action('仅用文案','secondary',() => use({headline,subhead,cta})),
      action('全部采用','primary',() => use(draft)))
    body.append(row)
  } finally {writing=false; sync()}
}

let watch = 0
async function follow(job, original) {
  const session = ++watch
  const url = path()
  let failures = 0
  while (job.status === 'running') {
    await new Promise(resolve => setTimeout(resolve,2000))
    if (session !== watch) return
    try {
      job = await request(url+'/jobs/'+job.id)
      failures = 0
    } catch (error) {
      if (++failures < 3) continue
      if (session === watch) notify('连接中断，请稍后从生成记录查看结果。',true)
      return
    }
  }
  if (session !== watch) return
  const updated = await request(url)
  if (session !== watch) return
  project.jobs = updated.jobs
  project.assets = updated.assets
  generating = false
  thumbs()
  if (job.status === 'succeeded' && job.asset_id) {
    if (state.image === original && !uploading) edit({image:job.asset_id,...resetCrop})
    notify('底图已生成，已保存到项目素材')
  } else notify(job.error || '底图生成失败。',true)
  sync()
}
$('generate').onclick = async () => {
  if (!ready() || generating) return
  generating = true
  sync()
  const original = state.image
  const id = project.id
  try {
    await flush()
    const token = crypto.randomUUID()
    const job = await request(path()+'/jobs','POST',{token,revision:project.revision})
    if (project.id !== id) return
    project.jobs.unshift(job)
    await follow(job,original)
  } catch (error) {
    if (project.id === id) { generating=false; sync() }
    throw error
  }
}
$('history').onclick = async () => {
  const id = project.id
  const updated = await request(path())
  if (project.id !== id) return
  project.jobs = updated.jobs
  project.assets = updated.assets
  thumbs()
  const running = updated.jobs.find(job => job.status === 'running')
  generating = Boolean(running)
  if (running) follow(running,state.image)
  sync()
  const body = modal('生成记录')
  if (!project.jobs.length) body.append(element('p','muted','尚未生成底图。生成后可在这里查看参数并再次使用。'))
  for (const job of project.jobs) {
    const p = job.params
    const row = element('div','list-item')
    const asset = project.assets.find(asset => asset.id === job.asset_id)
    if (asset) row.append(assetImage(asset))
    const main = element('div','grow')
    main.append(element('strong','',p.product+' · '+p.ratio),
      element('small','',p.model+' · '+stamp(job.created_at)),
      element('p','',p.prompt || p.style))
    if (!asset) main.append(element('p',job.error?'error':'muted',job.error ||
      (job.status === 'running' ? '生成中…' : '图片已移除')))
    const buttons = element('div','buttons')
    if (asset) buttons.append(action('用作底图','link',() => {useImage(asset.id);close()}))
    buttons.append(action('复用生成参数','link',() => {
      const params = {...p}
      delete params.placement
      if (!project.assets.some(asset => asset.id === p.reference)) params.reference = null
      const [,x,y,align] = layouts[p.layout]
      edit({...params,x,y,align})
      close()
      panel('generate')
      notify('已恢复参数，未发起生图')
    }))
    main.append(buttons)
    row.append(main)
    body.append(row)
  }
}

function nameForm(create) {
  const fork = create === 'duplicate'
  const body = modal(fork ? '另存副本' : create ? '新建项目' : '重命名项目')
  if (fork) body.append(element('p','muted', (conflict ? '原项目已在其他窗口修改。' : '')+
    '副本包含当前设计、底图和参考图。其他素材和生成记录保留在原项目。'))
  const form = element('form')
  const label = element('label','','项目名称')
  const input = element('input')
  input.maxLength = 80
  input.value = fork ? project.name.slice(0,74)+' · 副本' : create ? '未命名海报' : project.name
  input.required = true
  label.append(input)
  const submit = element('button','primary',fork ? '保存副本' : create ? '创建项目' : '保存')
  const row = element('div','actions')
  row.append(submit)
  form.append(label,row)
  body.append(form)
  input.select()
  form.onsubmit = async e => {
    e.preventDefault()
    const name = input.value.trim()
    if (!name) return notify('项目名称不能为空。',true)
    submit.disabled = true
    try {
      if (!conflict) await flush()
      if (fork) openProject(await request(path()+'/duplicate','POST',{name,state}))
      else if (create) openProject(await request('projects','POST',{name}))
      else { project.name = name; sync(); await flush() }
      close()
    } finally {submit.disabled=false}
  }
}
$('rename').onclick = () => nameForm(false)
$('projects').onclick = async () => {
  if (uploading || writing) return notify('请等待当前操作完成。')
  if (conflict) return nameForm('duplicate')
  await flush()
  const items = await request('projects')
  const body = modal('我的项目')
  const tools = element('div','pair')
  tools.append(action('新建项目','primary wide',() => nameForm(true),'plus'),
    action('另存当前副本','secondary wide',() => nameForm('duplicate')))
  body.append(tools)
  for (const p of items) {
    const row = element('div','list-item')
    const open = action('','project grow',async () => {
      await flush()
      openProject(await request('projects/'+p.id))
      close()
    })
    open.append(element('strong','',p.name),element('small','',stamp(p.updated_at)))
    if (p.id === project.id) open.classList.add('current')
    const remove = action('','icon-btn',() => confirmAction('删除“'+p.name+'”？','项目及其全部素材和生成记录将从本机移除，此操作无法撤销。','删除项目',async () => {
      await request('projects/'+p.id+'?revision='+p.revision,'DELETE')
      if (p.id === project.id) await latest()
      close()
      notify('项目已删除')
    }),'trash')
    remove.setAttribute('aria-label','删除项目 '+p.name)
    row.append(open,remove)
    body.append(row)
  }
}

function download(type, multiplier, button) {
  const out = document.createElement('canvas')
  const [w,h] = format()
  const {name} = project
  paint(out,state,bitmap,[w*multiplier,h*multiplier])
  button.disabled = true
  out.toBlob(blob => {
    button.disabled = false
    if (!blob) return notify('导出失败，请使用原尺寸再试。',true)
    const link = element('a')
    link.download = name.replace(/[^\p{L}\p{N} ._-]/gu,'_')+'_'+out.width+'x'+out.height+(type === 'png'?'.png':'.jpg')
    link.href = URL.createObjectURL(blob)
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href),60000)
    close()
  },'image/'+type,.95)
}
$('export').onclick = () => {
  const body = modal('导出海报')
  const type = element('select')
  type.add(new Option('PNG · 无损','png'))
  type.add(new Option('JPG · 高质量','jpeg'))
  const size = element('select')
  const [w,h] = format()
  for (const n of [1,2]) size.add(new Option(w*n+' × '+h*n+' px  ·  '+(n === 1?'原尺寸':'2 倍画布'),n))
  const a = element('label','','文件格式')
  const b = element('label','','输出尺寸')
  a.append(type)
  b.append(size)
  const btn = action('下载图片','primary wide',() => download(type.value,Number(size.value),btn),'download')
  body.append(a,b,element('p','fine','仅导出画布内容。放大画布不会增加原图细节。'),btn)
}
$('preview').onclick = () => {
  const body = modal('成图预览','preview')
  const toggle = $('actualSize')
  toggle.textContent = '查看原尺寸'
  toggle.onclick = () => {
    const full = $('modal').classList.toggle('full')
    toggle.textContent = full ? '适应窗口' : '查看原尺寸'
    body.scrollTo(0,0)
  }
  const copy = element('canvas')
  copy.width = canvas.width
  copy.height = canvas.height
  copy.getContext('2d').drawImage(canvas,0,0)
  body.append(copy)
}
function openProject(data) {
  watch++
  clearTimeout(timer)
  conflict = false
  project = data
  state = data.state
  saved = serialize()
  group = null
  redo.length = undo.length = 0
  const running = data.jobs.find(job => job.status === 'running')
  generating = Boolean(running)
  zoomFactor = 1
  saveLabel('已保存')
  thumbs()
  sync()
  if (running) follow(running,state.image)
  $('editor').setAttribute('aria-busy','false')
  $('more').open = false
  for (const region of all('.scroll')) region.scrollTop = 0
}
async function latest() {
  const [first] = await request('projects')
  openProject(first ? await request('projects/'+first.id) : await request('projects','POST',{}))
}
async function init() {
  config = await request('config')
  controls()
  await latest()
}
init().catch(error => {
  const body = modal('无法打开工作台')
  body.append(element('p','error',error.message),action('重新连接','primary wide',() => location.reload()))
})
