let cvatConnection = null;
let sam3Token = '';
let hackathonProfile = [];
const sam3Origin = 'http://127.0.0.1:8766';
const $ = id => document.getElementById(id);
const colors = ['#47bf8a','#399de2','#f0a24b','#b288e2','#e5bc3d','#ed729a','#58c4ce','#a7bd58','#ed885b','#7994ec','#c98f6d'];
let profile = [], images = [], current = -1, busy = false, drawing = false, points = [], token = '';
const ctx = $('canvas').getContext('2d');
function status(message) { $('status').textContent = message; }
async function api(path, options = {}) {
  const response = await fetch(path, {...options, headers: {'X-Access-Token': token, ...options.headers}});
  const body = await response.json();
  if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Dữ liệu không hợp lệ.');
  return body;
}
function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function selectedImage() { return images[current]; }
function setBusy(value) {
  busy = value;
  $('cvat-save').disabled = value || !cvatConnection || !images.some(im=>im.frame!==undefined && im.annotations.some(a=>!a.existing));
  $('cvat-open').disabled = value;
  $('sam3-open').disabled = value;
  $('sam3-run').disabled = value || current < 0 || !sam3Token;
  $('files').disabled = value;
  $('draw').disabled = value || current < 0;
  $('export').disabled = value || !images.length;
}
function renderFiles() {
  $('images').replaceChildren();
  images.forEach((image, index) => {
    const button = element('button', image.file.name, index === current ? 'active' : '');
    button.onclick = () => { if (!busy) { current = index; cancelDraw(); render(); } };
    $('images').append(button);
  });
  $('image-count').textContent = images.length + ' ảnh';
}
function renderInstances() {
  $('instances').replaceChildren();
  const image = selectedImage();
  (image?.annotations || []).forEach((annotation, index) => {
    const row = element('div', '', 'instance');
    const dot = element('span', '', 'dot');
    dot.style.background = colors[annotation.category_id % colors.length];
    const select = element('select');
    select.setAttribute('aria-label', 'Lớp của instance ' + (index + 1));
    profile.filter(c => !annotation.cvatPoints || selectedImage().frame === undefined || c.type !== 'polygon')
      .forEach(c => select.add(new Option(c.name, c.id)));
    select.value = annotation.category_id;
    select.onchange = () => {
      annotation.category_id = Number(select.value);
      paint(); renderInstances();
    };
    select.disabled = busy || annotation.existing;
    const remove = element('button', annotation.existing ? 'CVAT' : '×');
    remove.setAttribute('aria-label', 'Xóa instance ' + (index + 1));
    remove.disabled = busy || annotation.existing;
    remove.onclick = () => { annotation.bitmap?.close(); image.annotations.splice(index, 1); render(); };
    row.append(dot, select, remove);
    $('instances').append(row);
  });
  $('annotation-count').textContent = (image?.annotations.length || 0) + ' instance';
}
function paint() {
  const image = selectedImage();
  if (!image) return;
  ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
  ctx.drawImage(image.bitmap, 0, 0);
  for (const annotation of image.annotations) {
    const color = colors[annotation.category_id % colors.length];
    ctx.globalAlpha = Number($('opacity').value);
    if (annotation.bitmap) {
      const buffer = document.createElement('canvas');
      buffer.width = annotation.bitmap.width; buffer.height = annotation.bitmap.height;
      const temp = buffer.getContext('2d');
      temp.drawImage(annotation.bitmap, 0, 0);
      temp.globalCompositeOperation = 'source-in';
      temp.fillStyle = color; temp.fillRect(0, 0, buffer.width, buffer.height);
      const [left, top] = annotation.cvatPoints ? annotation.bbox : [0, 0];
      ctx.drawImage(buffer, left, top);
    } else {
      ctx.beginPath();
      annotation.segmentation[0].forEach((value, i, polygon) => {
        if (i % 2 === 0) ctx[i === 0 ? 'moveTo' : 'lineTo'](value, polygon[i + 1]);
      });
      ctx.closePath(); ctx.fillStyle = color; ctx.fill();
      ctx.globalAlpha = 1; ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }
  if (points.length) {
    ctx.beginPath(); points.forEach(([x,y], i) => ctx[i ? 'lineTo' : 'moveTo'](x,y));
    ctx.strokeStyle = '#fff'; ctx.lineWidth = 3; ctx.stroke();
    points.forEach(([x,y]) => {ctx.beginPath();ctx.arc(x,y,4,0,Math.PI*2);ctx.fillStyle='#126b4f';ctx.fill();});
  }
}
function render() {
  renderFiles(); renderInstances();
  const image = selectedImage();
  $('empty').hidden = !!image; $('canvas').hidden = !image;
  if (image) {
    ctx.canvas.width = image.bitmap.width; ctx.canvas.height = image.bitmap.height;
    $('filename').textContent = image.file.name;
    $('dimensions').textContent = image.bitmap.width + ' × ' + image.bitmap.height + ' px';
    paint();
  }
  setBusy(busy);
}
function cancelDraw() {
  drawing = false; points = [];
  $('finish').hidden = $('cancel').hidden = true;
  $('canvas').classList.remove('drawing');
  if (selectedImage()) paint();
}
$('files').onchange = async event => {
  for (const file of event.target.files) {
    try {
      if (file.size > 12 * 1024 * 1024) throw new Error(file.name + ' vượt 12 MB.');
      const bitmap = await createImageBitmap(file, {imageOrientation:'none'});
      if (bitmap.width * bitmap.height > 16000000) {bitmap.close(); throw new Error('Ảnh vượt 16 triệu pixel.');}
      images.push({file, bitmap, annotations: []});
    } catch (error) { status(error.message); }
  }
  if (current < 0 && images.length) current = 0;
  render(); event.target.value = '';
};
$('draw').onclick = () => {
  if (!selectedImage()) return;
  drawing = true; points = [];
  $('finish').hidden = $('cancel').hidden = false;
  $('canvas').classList.add('drawing');
  status('Bấm quanh biên vật thể, chọn Hoàn tất để thêm polygon.');
};
$('canvas').onclick = event => {
  if (!drawing) return;
  const rect = ctx.canvas.getBoundingClientRect();
  points.push([(event.clientX - rect.left) * ctx.canvas.width / rect.width,
               (event.clientY - rect.top) * ctx.canvas.height / rect.height]);
  paint();
};
$('finish').onclick = () => {
  if (points.length < 3) return status('Cần ít nhất ba đỉnh.');
  const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
  const area = Math.abs(points.reduce((sum, p, i) => {
    const next = points[(i + 1) % points.length]; return sum + p[0]*next[1] - next[0]*p[1];
  }, 0)) / 2;
  if (area < 1) return status('Polygon cần có diện tích lớn hơn 0.');
  selectedImage().annotations.push({category_id: Number(document.querySelector('#classes input:checked')?.value || 0),
    segmentation:[points.flat()], area, bbox:[Math.min(...xs),Math.min(...ys),Math.max(...xs)-Math.min(...xs),Math.max(...ys)-Math.min(...ys)],iscrowd:0});
  cancelDraw(); render(); status('Đã thêm polygon. Chọn lớp trong danh sách Instances.');
};
$('cancel').onclick = cancelDraw;
$('opacity').oninput = paint;
$('all').onclick = () => {
  const nodes = [...document.querySelectorAll('#classes input')];
  const value = !nodes.every(n => n.checked); nodes.forEach(n => n.checked = value);
};
$('export').onclick = () => {
  if (!images.length) return status('Thêm ít nhất một ảnh.');
  let id = 1;
  const dataset = {info:{description:'Traffic 11 classes · reviewed locally'}, images:[], annotations:[],
    categories:profile.map(c => ({id:c.id, name:c.name, supercategory:'traffic'}))};
  images.forEach((image, i) => {
    dataset.images.push({id:i+1,file_name:image.file.name,width:image.bitmap.width,height:image.bitmap.height});
    for (const annotation of image.annotations) {
      const {bitmap, existing, cvatPoints, modelDraft, ...fields} = annotation;
      dataset.annotations.push({...fields,id:id++,image_id:i+1});
    }
  });
  const url = URL.createObjectURL(new Blob([JSON.stringify(dataset)],{type:'application/json'}));
  const a = element('a'); a.href=url; a.download='traffic-annotations.coco.json'; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  status('Đã xuất COCO JSON cho ' + images.length + ' ảnh.');
};
$('guide').onclick = async () => {
  try { const result = await api('/api/guideline'); $('guide-text').textContent=result.text; $('guideline').showModal(); }
  catch(error) { status(error.message); }
};
$('close-guide').onclick = () => $('guideline').close();
function renderClasses() {
  $('classes').replaceChildren();
  profile.forEach(c=>{
    const label=element('label','','class'), check=element('input'), dot=element('span','','dot');
    check.type='checkbox';check.value=c.id;check.checked=true;dot.style.background=colors[c.id%colors.length];
    label.append(check,dot,document.createTextNode(c.name));$('classes').append(label);
  });
}
async function initialize() {
  try {hackathonProfile=(await api('/api/profile')).classes;profile=hackathonProfile;renderClasses();render();}
  catch(error){status(error.message);}
}
async function cvatRequest(connection, action, extra={}, image=false) {
  const response=await fetch('/api/cvat',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({...connection,action,...extra})});
  if(!response.ok) {const error=await response.json();throw new Error(error.detail || 'Kết nối CVAT thất bại.');}
  return image?response.blob():response.json();
}
function unsaved() {return images.some(im=>im.annotations.some(a=>!a.existing));}
$('cvat-open').onclick=()=>$('cvat-dialog').showModal();
$('cvat-close').onclick=()=>$('cvat-dialog').close();
$('cvat-disconnect').onclick=()=>{
  if(busy) return;
  cvatConnection=null;$('cvat-token').value='';$('cvat-message').textContent='Đã xóa token khỏi phiên kết nối.';setBusy(false);
};
$('cvat-form').onsubmit=async event=>{
  event.preventDefault();
  if(unsaved()&&!confirm('Tải job sẽ thay nhóm ảnh hiện tại. Bạn đã xuất hoặc lưu các vùng vừa vẽ chưa?')) return;
  const first=Number($('cvat-first').value),last=Number($('cvat-last').value);
  if(!Number.isInteger(first)||!Number.isInteger(last)||first<1||last<first||last-first>=10) return $('cvat-message').textContent='Chọn từ 1 đến 10 ảnh mỗi lượt.';
  const connection={job_url:$('cvat-url').value.trim(),token:$('cvat-token').value.trim(),auth_type:$('cvat-auth').value,organization:$('cvat-org').value.trim()};
  $('cvat-connect').disabled=true;$('cvat-close').disabled=true;setBusy(true);$('cvat-message').textContent='Đang tải thông tin và ảnh CVAT…';
  try {
    const data=await cvatRequest(connection,'connect');
    if(last>data.frames.length) throw new Error('Job có '+data.frames.length+' ảnh.');
    const available=data.labels.filter(l=>!l.parent&&!l.parent_id&&['any','polygon','mask'].includes(l.type));
    if(!available.length) throw new Error('Job cần nhãn Polygon, Mask hoặc Any cho công cụ vẽ vùng này.');
    const classes=available.map((l,i)=>({id:i,name:l.name,label_id:l.id,type:l.type}));
    const loaded=[];
    for(const info of data.frames.slice(first-1,last)) {
      const blob=await cvatRequest(connection,'image',{frame:info.frame},true);
      const bitmap=await createImageBitmap(blob,{imageOrientation:'none'});
      const annotations=[];
      for(const shape of data.annotations.shapes.filter(s=>s.frame===info.frame)) {
        const category=classes.find(c=>c.label_id===shape.label_id);
        if(!category) continue;
        if(shape.type==='polygon') {
          const xs=shape.points.filter((_,i)=>i%2===0),ys=shape.points.filter((_,i)=>i%2);
          annotations.push({category_id:category.id,segmentation:[shape.points],bbox:[Math.min(...xs),Math.min(...ys),Math.max(...xs)-Math.min(...xs),Math.max(...ys)-Math.min(...ys)],area:polygonArea(shape.points),iscrowd:0,existing:true});
        } else if(shape.type==='mask') annotations.push(await loadMask(shape,category.id,bitmap.width,bitmap.height));
      }
      loaded.push({file:{name:info.name},blob,frame:info.frame,bitmap,annotations});
    }
    images.forEach(im=>{im.bitmap.close();im.annotations.forEach(a=>a.bitmap?.close());});
    images=loaded;current=0;profile=classes;cvatConnection=connection;cancelDraw();renderClasses();render();
    $('cvat-dialog').close();status('Đã tải job '+data.job.id+'. Nhãn có sẵn hiển thị để đối chiếu. Vẽ vùng mới rồi bấm Lưu lên CVAT.');
  } catch(error) {$('cvat-message').textContent=error.message;}
  finally {$('cvat-connect').disabled=false;$('cvat-close').disabled=false;setBusy(false);}
};
function polygonArea(points) {
  let sum=0;for(let i=0;i<points.length;i+=2){const next=(i+2)%points.length;sum+=points[i]*points[next+1]-points[next]*points[i+1];}return Math.abs(sum)/2;
}
async function loadMask(shape, category, width, height) {
  const points=shape.points, [left,top,right,bottom]=points.slice(-4),cw=right-left+1,ch=bottom-top+1;
  if(cw<1||ch<1||left<0||top<0||right>=width||bottom>=height) throw new Error('Mask CVAT có khung không hợp lệ.');
  const layer=document.createElement('canvas');layer.width=width;layer.height=height;
  const gc=layer.getContext('2d'),pixels=gc.createImageData(width,height);let offset=0,area=0;
  for(let i=0;i<points.length-4;i++) {
    const count=points[i];if(!Number.isInteger(count)||count<0||offset+count>cw*ch) throw new Error('Mask CVAT sai RLE.');
    if(i%2) for(let p=offset;p<offset+count;p++) {const index=((top+Math.floor(p/cw))*width+left+p%cw)*4;pixels.data.set([255,255,255,255],index);area++;}
    offset+=count;
  }
  if(offset!==cw*ch) throw new Error('Mask CVAT sai kích thước.');
  gc.putImageData(pixels,0,0);const counts=[];let previous=0,run=0;
  for(let x=0;x<width;x++)for(let y=0;y<height;y++){const v=pixels.data[(y*width+x)*4+3]?1:0;if(v===previous)run++;else{counts.push(run);run=1;previous=v;}}
  counts.push(run);
  return {category_id:category,segmentation:{size:[height,width],counts},bbox:[left,top,cw,ch],area,iscrowd:0,existing:true,bitmap:await createImageBitmap(layer)};
}
function newShape(image,annotation) {
  const label=profile.find(c=>c.id===annotation.category_id);
  if(!label?.label_id) throw new Error('Nhãn chưa được ánh xạ tới job CVAT.');
  if (annotation.cvatPoints) {
    if (!['mask', 'any'].includes(label.type)) throw new Error('Đề xuất SAM 3 cần nhãn kiểu Mask hoặc Any.');
    return {frame:image.frame,label_id:label.label_id,type:'mask',points:annotation.cvatPoints,source:'auto'};
  }
  const shape={frame:image.frame,label_id:label.label_id,type:'polygon',points:annotation.segmentation[0]};
  if(label.type==='mask') {
    const layer=document.createElement('canvas');layer.width=image.bitmap.width;layer.height=image.bitmap.height;
    const gc=layer.getContext('2d'),p=shape.points;gc.beginPath();for(let i=0;i<p.length;i+=2)gc[i?'lineTo':'moveTo'](p[i],p[i+1]);gc.closePath();gc.fill();
    const left=Math.max(0,Math.floor(annotation.bbox[0])),top=Math.max(0,Math.floor(annotation.bbox[1]));
    const right=Math.min(layer.width-1,Math.ceil(annotation.bbox[0]+annotation.bbox[2])),bottom=Math.min(layer.height-1,Math.ceil(annotation.bbox[1]+annotation.bbox[3]));
    const pixels=gc.getImageData(left,top,right-left+1,bottom-top+1).data,runs=[];let last=0,count=0;
    for(let i=3;i<pixels.length;i+=4){const v=pixels[i]>=128?1:0;if(v===last)count++;else{runs.push(count);last=v;count=1;}}runs.push(count);
    shape.type='mask';shape.points=[...runs,left,top,right,bottom];
  }
  return shape;
}
$('cvat-save').onclick=async()=>{
  if(!cvatConnection||busy) return;
  const pending=images.flatMap(image=>image.frame===undefined?[]:image.annotations.filter(a=>!a.existing).map(annotation=>({image,annotation})));
  if(!pending.length)return status('Chưa có vùng mới để lưu.');
  if(!confirm('Lưu '+pending.length+' vùng mới lên job CVAT đã kết nối?'))return;
  setBusy(true);renderInstances();status('Đang lưu và đọc lại annotation từ CVAT…');
  try {
    const shapes=pending.map(({image,annotation})=>newShape(image,annotation));
    await cvatRequest(cvatConnection,'save',{shapes});pending.forEach(p=>p.annotation.existing=true);
    status('CVAT đã xác nhận '+pending.length+' vùng.');
  } catch(error){status(error.message);}
  finally{setBusy(false);render();}
};

async function modelRequest(path, accessToken, options = {}) {
  let response;
  try {
    response = await fetch(sam3Origin + path, {
      ...options,
      headers: {'X-Access-Token': accessToken},
      targetAddressSpace: 'loopback',
      credentials: 'omit',
      signal: AbortSignal.timeout(path === '/api/profile' ? 8000 : 600000),
    });
  } catch {
    throw new Error(path === '/api/profile'
      ? 'Không kết nối được SAM 3. Kiểm tra cửa sổ chạy model và quyền truy cập mạng local của trình duyệt.'
      : 'Không nhận được kết quả SAM 3. Kiểm tra cửa sổ chạy model rồi thử lại.');
  }
  const body = await response.json();
  if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Yêu cầu SAM 3 không hợp lệ.');
  return body;
}

$('sam3-open').onclick = () => $('sam3-dialog').showModal();
$('sam3-close').onclick = () => $('sam3-dialog').close();
$('sam3-disconnect').onclick = () => {
  sam3Token = '';
  $('sam3-token').value = '';
  $('sam3-message').textContent = 'Đã ngắt kết nối model.';
  $('sam3-state').textContent = 'Chưa kết nối model trên máy này';
  setBusy(busy);
};
$('sam3-form').onsubmit = async event => {
  event.preventDefault();
  const accessToken = $('sam3-token').value.trim();
  $('sam3-connect').disabled = true;
  $('sam3-disconnect').disabled = true;
  $('sam3-message').textContent = 'Đang kiểm tra model…';
  try {
    const local = await modelRequest('/api/profile', accessToken);
    if (!local.sam3 || hackathonProfile.some(c => !local.classes.some(item => item.id === c.id && item.name === c.name))) {
      throw new Error('Máy local cần checkpoint SAM 3 và đúng taxonomy Hackathon 11 lớp.');
    }
    sam3Token = accessToken;
    $('sam3-token').value = '';
    $('sam3-message').textContent = '';
    $('sam3-state').textContent = 'Đã kết nối SAM 3 trên máy này';
    $('sam3-dialog').close();
    setBusy(busy);
  } catch (error) {
    $('sam3-message').textContent = error.message;
  } finally {
    $('sam3-connect').disabled = false;
    $('sam3-disconnect').disabled = false;
  }
};

function nearDuplicate(draft, existing) {
  if (draft.category_id !== existing.category_id) return false;
  const [x, y, w, h] = draft.bbox;
  const [a, b, c, d] = existing.bbox;
  const shared = Math.max(0, Math.min(x + w, a + c) - Math.max(x, a)) *
                 Math.max(0, Math.min(y + h, b + d) - Math.max(y, b));
  return shared / (w * h + c * d - shared) >= .85;
}

$('sam3-run').onclick = async () => {
  const selected = selectedImage();
  if (!selected || !sam3Token || busy) return;
  const checked = new Set([...document.querySelectorAll('#classes input:checked')].map(node => Number(node.value)));
  const byName = new Map(profile.filter(c => checked.has(c.id) &&
    (selected.frame === undefined || ['mask', 'any'].includes(c.type))).map(c => [c.name, c.id]));
  const categoryMap = new Map(hackathonProfile.filter(c => byName.has(c.name)).map(c => [c.id, byName.get(c.name)]));
  if (!categoryMap.size) return status('Chọn lớp Hackathon. Trong job CVAT, lớp cần kiểu Mask hoặc Any.');
  if (!$('sam3-score').reportValidity() || !$('sam3-score').value) return;
  if (selected.annotations.some(a => a.modelDraft && !a.existing) &&
      !confirm('Thay các đề xuất SAM 3 chưa lưu trên ảnh này?')) return;
  cancelDraw();
  setBusy(true);
  renderInstances();
  status('Đang chạy SAM 3 Hackathon trên máy này…');
  const drafts = [];
  try {
    const form = new FormData();
    form.append('image', selected.blob || selected.file, selected.file.name);
    form.append('classes', JSON.stringify([...categoryMap.keys()]));
    form.append('threshold', $('sam3-score').value);
    const result = await modelRequest('/api/segment', sam3Token, {method: 'POST', body: form});
    if (result.width !== selected.bitmap.width || result.height !== selected.bitmap.height) {
      throw new Error('Kích thước mask không khớp ảnh đang xem.');
    }
    const kept = selected.annotations.filter(a => !a.modelDraft || a.existing);
    for (const {overlay, ...annotation} of result.annotations) {
      annotation.category_id = categoryMap.get(annotation.category_id);
      if (kept.some(a => nearDuplicate(annotation, a))) continue;
      annotation.bitmap = await createImageBitmap(await (await fetch('data:image/png;base64,' + overlay)).blob());
      drafts.push({...annotation, modelDraft: true});
    }
    selected.annotations.filter(a => a.modelDraft && !a.existing).forEach(a => a.bitmap.close());
    selected.annotations = [...kept, ...drafts];
    const removed = result.removed_bus_passengers || 0;
    status(`Đã tạo ${drafts.length} đề xuất.` +
      (removed ? ` Đã lọc ${removed} đề xuất người trong xe buýt.` : '') + ' Rà các vùng trước khi lưu.');
  } catch (error) {
    drafts.forEach(a => a.bitmap.close());
    status(error.message);
  } finally {
    setBusy(false);
    render();
  }
};
initialize();setBusy(false);
