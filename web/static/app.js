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
  $('run').disabled = value || current < 0;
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
    dot.style.background = colors[annotation.category_id];
    const select = element('select');
    select.setAttribute('aria-label', 'Lớp của instance ' + (index + 1));
    profile.forEach(c => { const option = new Option(c.name, c.id); select.add(option); });
    select.value = annotation.category_id;
    select.onchange = () => {
      annotation.category_id = Number(select.value);
      paint(); renderInstances();
    };
    select.disabled = busy;
    const remove = element('button', '×');
    remove.setAttribute('aria-label', 'Xóa instance ' + (index + 1));
    remove.disabled = busy;
    remove.onclick = () => { image.annotations.splice(index, 1); render(); };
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
    const color = colors[annotation.category_id];
    ctx.globalAlpha = Number($('opacity').value);
    if (annotation.bitmap) {
      const buffer = document.createElement('canvas');
      buffer.width = ctx.canvas.width; buffer.height = ctx.canvas.height;
      const temp = buffer.getContext('2d');
      temp.drawImage(annotation.bitmap, 0, 0);
      temp.globalCompositeOperation = 'source-in';
      temp.fillStyle = color; temp.fillRect(0, 0, buffer.width, buffer.height);
      ctx.drawImage(buffer, 0, 0);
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
$('run').onclick = async () => {
  const image = selectedImage();
  const classes = [...document.querySelectorAll('#classes input:checked')].map(n => Number(n.value));
  if (!classes.length) return status('Chọn ít nhất một lớp.');
  if (image.annotations.length && !confirm('Tạo lại đề xuất sẽ thay các instance đang có trên ảnh này?')) return;
  cancelDraw(); setBusy(true); renderInstances(); status('Đang tạo mask trên máy chủ…');
  try {
    const data = new FormData();
    data.append('image', image.file); data.append('classes', JSON.stringify(classes)); data.append('threshold', $('score').value);
    const result = await api('/api/segment', {method:'POST', body:data});
    const annotations = await Promise.all(result.annotations.map(async annotation => {
      const blob = await (await fetch('data:image/png;base64,' + annotation.overlay)).blob();
      const bitmap = await createImageBitmap(blob);
      const {overlay, ...rest} = annotation;
      return {...rest, bitmap};
    }));
    image.annotations.forEach(a => a.bitmap?.close());
    image.annotations = annotations;
    const removed = result.removed_bus_passengers || 0;
    status('Đã tạo ' + annotations.length + ' đề xuất.' +
      (removed ? ' Đã lọc ' + removed + ' đề xuất người trong xe buýt.' : '') +
      ' Rà lớp và vùng chồng lấn trước khi xuất.');
  } catch (error) { status(error.message); }
  finally { setBusy(false); render(); }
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
$('score').oninput = () => $('score-label').value = Number($('score').value).toFixed(2);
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
      const {bitmap, ...fields} = annotation;
      dataset.annotations.push({...fields,id:id++,image_id:i+1});
    }
  });
  const url = URL.createObjectURL(new Blob([JSON.stringify(dataset)],{type:'application/json'}));
  const a = element('a'); a.href=url; a.download='traffic-annotations.coco.json'; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  status('Đã xuất COCO JSON cho ' + images.length + ' ảnh.');
};
$('question-form').onsubmit = async event => {
  event.preventDefault(); $('ask').disabled = true; $('answer').textContent = 'Đang hỏi Gemini…';
  try {
    const result = await api('/api/ask', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:$('question').value})});
    $('answer').textContent = result.answer;
  } catch (error) {$('answer').textContent = error.message;}
  finally {$('ask').disabled = false;}
};
$('guide').onclick = async () => {
  try { const result = await api('/api/guideline'); $('guide-text').textContent=result.text; $('guideline').showModal(); }
  catch(error) { status(error.message); }
};
$('close-guide').onclick = () => $('guideline').close();
$('access').onclick = () => {
  const value = prompt('Nhập mã truy cập do người quản trị cấp.');
  if (value !== null) {token = value; initialize();}
};
async function initialize() {
  try {
    const result = await api('/api/profile'); profile = result.classes;
    $('classes').replaceChildren();
    profile.forEach(c => {
      const label = element('label', '', 'class');
      const check = element('input'); check.type='checkbox'; check.value=c.id; check.checked=true;
      const dot = element('span','','dot'); dot.style.background=colors[c.id];
      label.append(check,dot,document.createTextNode(c.name)); $('classes').append(label);
    });
    $('model-state').textContent = result.sam3 ? 'SAM 3 · checkpoint đã có trên máy chủ' : 'SAM 3 · cần cài checkpoint trên máy chủ';
    $('ask').title = result.gemini ? 'Hỏi quy tắc qua Gemini' : 'Cần cấu hình Google API trên máy chủ';
    render();
  } catch (error) { status(error.message); }
}
initialize(); setBusy(false);
