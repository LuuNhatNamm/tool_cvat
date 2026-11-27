(() => {
  'use strict';
  const demoName = 'PointPillars KITTI · thử cuboid 3D';
  function element(tag, text, parent) {
    const el = document.createElement(tag);
    if (text) el.textContent = text;
    if (parent) parent.append(el);
    return el;
  }
  function register() {
    window.cvatUI.registerComponent(({ core, store, dispatch, actionCreators }) => {
      const launcher = element('button', '', document.body);
      launcher.id = 'pp-local-launch';
      launcher.hidden = true;
      const displayStyle = element('style', '', document.head);
      const display = element('label', 'Tương phản 3D ', document.body);
      display.id = 'pp-local-contrast';
      display.hidden = true;
      display.title = 'Tương phản toàn khung 3D, gồm điểm và cuboid.';
      const contrast = element('input', '', display);
      Object.assign(contrast, {type:'range', min:'0.5', max:'3', step:'0.1', value:'1'});
      contrast.setAttribute('aria-label', 'Tương phản khung 3D');
      const contrastValue = element('output', '1.0×', display);
      const reset = element('button', 'Đặt lại', display);
      function updateContrast() {
        const value = Number(contrast.value);
        contrastValue.textContent = value.toFixed(1) + '×';
        displayStyle.textContent = '.cvat-canvas3d-perspective canvas, .cvat-canvas3d-orthographic-view canvas {filter:contrast(' + value + ');}';
      }
      contrast.oninput = updateContrast;
      reset.onclick = () => { contrast.value = '1'; updateContrast(); };
      const colorPanel = element('div', '', document.body);
      colorPanel.id = 'pp-local-distance';
      colorPanel.hidden = true;
      const colorLabel = element('label', 'Màu điểm ', colorPanel);
      const colorMode = element('select', '', colorLabel);
      for (const [value, title] of [['height', 'Độ cao · cầu vồng'], ['distance', 'Khoảng cách'], ['original', 'Màu gốc / đen trắng']]) {
        const option = element('option', title, colorMode);
        option.value = value;
      }
      const scaleLabel = element('label', 'Thang màu (m) ', colorPanel);
      const colorRange = element('input', '', scaleLabel);
      Object.assign(colorRange, {type:'number', min:'1', max:'200', step:'1', value:'50'});
      const heightLabel = element('label', 'Dải cao (m) ', colorPanel);
      const heightRange = element('input', '', heightLabel);
      Object.assign(heightRange, {type:'number', min:'0.5', max:'50', step:'0.5', value:'5'});
      heightRange.title = 'Chiều cao từ nền ước lượng tới màu đỏ.';
      let groundHeight = 0;
      const legend = element('div', '', colorPanel);
      legend.className = 'pp-distance-legend';
      const legendText = element('span', '', colorPanel);
      let cloud = null;
      let originalColors = null;
      function paintDistance() {
        const maxDistance = Number(colorRange.value);
        if (!colorRange.checkValidity() || !colorRange.value) return;
        const heightMode = colorMode.value === 'height';
        const heightSpan = Number(heightRange.value);
        if (heightMode && (!heightRange.checkValidity() || !heightRange.value)) return;
        scaleLabel.hidden = colorMode.value !== 'distance';
        heightLabel.hidden = !heightMode;
        const enabled = colorMode.value !== 'original';
        legend.hidden = legendText.hidden = !enabled;
        legendText.textContent = '0 m · gần → ' + maxDistance + ' m · xa';
        if (heightMode) legendText.textContent = 'Thấp · xanh → cao · đỏ (nền ước lượng + ' + heightSpan + ' m)';
        if (!cloud) return;
        const geometry = cloud.geometry;
        const position = geometry.getAttribute('position');
        const colors = geometry.getAttribute('color');
        if (!enabled) {
          colors.array.set(originalColors);
        } else {
          // Use the native LiDAR Z axis for elevation coloring.
          const stops = [[0.1,0.3,1], [0,0.9,1], [0.1,1,0.2], [1,0.9,0], [1,0.1,0.05]];
          for (let i = 0; i < position.count; i++) {
            const distance = Math.hypot(position.getX(i), position.getY(i));
            const normalized = heightMode ? (position.getZ(i) - groundHeight) / heightSpan : distance / maxDistance;
            const value = Math.max(0, Math.min(1, normalized)) * (stops.length - 1);
            const index = Math.min(stops.length - 2, Math.floor(value));
            const weight = value - index;
            for (let channel = 0; channel < 3; channel++) {
              colors.array[i * 3 + channel] = stops[index][channel] * (1-weight) + stops[index+1][channel] * weight;
            }
          }
        }
        colors.needsUpdate = true;
      }
      window.ppDistanceCloud = (points) => {
        cloud = points;
        const geometry = points.geometry;
        const position = geometry.getAttribute('position');
        let colors = geometry.getAttribute('color');
        if (!colors) {
          colors = new position.constructor(new Float32Array(position.count * 3).fill(1), 3);
          geometry.setAttribute('color', colors);
        }
        const heights = [];
        for (let i = 0; i < position.count; i++) {
          const z = position.getZ(i);
          if (Number.isFinite(z) && Math.hypot(position.getX(i), position.getY(i)) <= 30) heights.push(z);
        }
        heights.sort((a,b) => a-b);
        groundHeight = heights.length ? heights[Math.floor(heights.length * 0.1)] : 0;
        originalColors = colors.array.slice();
        points.material.vertexColors = true;
        points.material.needsUpdate = true;
        paintDistance();
      };
      colorMode.onchange = paintDistance;
      colorRange.oninput = heightRange.oninput = paintDistance;
      paintDistance();
      const scopePanel = element('div', '', document.body);
      scopePanel.id = 'pp-local-scope';
      const scopeLabel = element('label', 'Giới hạn phạm vi ', scopePanel);
      const scopeEnabled = element('input', '', scopeLabel);
      scopeEnabled.type = 'checkbox';
      const scopeRange = element('input', '', scopeLabel);
      Object.assign(scopeRange, {type:'number', min:'1', max:'80', step:'1', value:'50'});
      scopeRange.setAttribute('aria-label', 'Bán kính phạm vi mét');
      scopeLabel.append(document.createTextNode(' m'));
      const distanceLabel = element('label', 'Khoảng cách tâm cuboid ', scopePanel);
      const showDistances = element('input', '', distanceLabel);
      showDistances.type = 'checkbox';
      showDistances.checked = true;
      element('small', 'Khoảng cách ngang từ tâm LiDAR (0, 0), đơn vị mét.', scopePanel);
      const overlays = new Map();
      const hiddenByScope = new Map();
      let originalIndex = null;
      function validScope() {
        return scopeRange.value && scopeRange.checkValidity();
      }
      function applyScope() {
        if (!validScope() || !cloud) return;
        const geometry = cloud.geometry;
        if (!scopeEnabled.checked) {
          geometry.setIndex(originalIndex);
          return;
        }
        const position = geometry.getAttribute('position');
        const indices = [];
        const radius = Number(scopeRange.value);
        const source = originalIndex ? originalIndex.array : null;
        const count = source ? source.length : position.count;
        for (let i = 0; i < count; i++) {
          const index = source ? source[i] : i;
          if (Math.hypot(position.getX(index), position.getY(index)) <= radius) indices.push(index);
        }
        geometry.setIndex(indices);
      }
      scopeEnabled.onchange = scopeRange.oninput = applyScope;
      const loadColors = window.ppDistanceCloud;
      window.ppDistanceCloud = (points) => {
        loadColors(points);
        originalIndex = points.geometry.getIndex();
        applyScope();
      };
      window.ppScopeBefore = (view) => {
        const limited = scopeEnabled.checked && validScope();
        const radius = Number(scopeRange.value);
        const restored = [];
        if (limited) {
          for (const object of view.scene.children) {
            if (!/^\d+$/.test(String(object.name)) || !object.visible) continue;
            const center = object.getWorldPosition(view.camera.position.clone());
            if (Math.hypot(center.x, center.y) > radius) {
              restored.push(object);
              object.visible = false;
            }
          }
        }
        hiddenByScope.set(view, restored);
        const canvas = view.renderer.domElement;
        if (!canvas.closest('.cvat-canvas3d-perspective')) return;
        let overlay = overlays.get(canvas);
        if (!overlay) {
          overlay = element('canvas', '', canvas.parentElement);
          overlay.className = 'pp-scope-overlay';
          overlays.set(canvas, overlay);
        }
        const width = canvas.clientWidth, height = canvas.clientHeight;
        if (overlay.width !== width || overlay.height !== height) {
          overlay.width = width; overlay.height = height;
        }
        const g = overlay.getContext('2d');
        g.clearRect(0, 0, width, height);
        const project = (x,y,z) => {
          const point = view.camera.position.clone().set(x,y,z).project(view.camera);
          if (point.z < -1 || point.z > 1) return null;
          return [(point.x+1)*width/2, (1-point.y)*height/2];
        };
        if (limited) {
          g.strokeStyle = '#ffd54f'; g.lineWidth = 2; g.beginPath();
          let connected = false;
          for (let i=0; i<=120; i++) {
            const angle=i*Math.PI/60;
            const point=project(radius*Math.cos(angle),radius*Math.sin(angle),groundHeight);
            if (!point) {connected=false; continue;}
            if (connected) g.lineTo(...point); else g.moveTo(...point);
            connected=true;
          }
          g.stroke();
          g.fillStyle='#ffd54f';g.font='bold 13px system-ui';
          g.fillText('Phạm vi ' + radius + ' m', 12, 22);
        }
        if (!showDistances.checked) return;
        g.font='12px system-ui';
        for (const object of view.scene.children) {
          if (!/^\d+$/.test(String(object.name)) || !object.visible) continue;
          const center=object.getWorldPosition(view.camera.position.clone());
          const point=project(center.x,center.y,center.z);
          if (!point || point[0]<0 || point[0]>width || point[1]<0 || point[1]>height) continue;
          const text='#' + object.name + ' · ' + Math.hypot(center.x,center.y).toFixed(1) + ' m';
          const labelWidth=g.measureText(text).width+10;
          const x=Math.max(0,Math.min(width-labelWidth,point[0]+6));
          const y=Math.max(18,Math.min(height-4,point[1]-8));
          g.fillStyle='rgba(0,0,0,0.78)';g.fillRect(x,y-15,labelWidth,19);
          g.fillStyle='#fff';g.fillText(text,x+5,y);
        }
      };
      window.ppScopeAfter = (view) => {
        for (const object of hiddenByScope.get(view) || []) object.visible = true;
        hiddenByScope.delete(view);
      };
      const toolsMenu = element('details', '', document.body);
      toolsMenu.id = 'pp-local-tools';
      toolsMenu.hidden = true;
      const toolsToggle = element('summary', 'Công cụ 3D', toolsMenu);
      const toolsBody = element('div', '', toolsMenu);
      toolsBody.className = 'pp-tools-body';
      toolsBody.append(scopePanel, colorPanel, display, launcher);
      const closeTools = (event) => {
        if (!toolsMenu.contains(event.target)) toolsMenu.open = false;
      };
      const escapeTools = (event) => {
        if (event.key === 'Escape' && toolsMenu.open) {
          toolsMenu.open = false;
          toolsToggle.focus();
        }
      };
      document.addEventListener('pointerdown', closeTools);
      document.addEventListener('keydown', escapeTools);
      const current = () => store.getState().annotation;
      const context = () => {
        const match = location.pathname.match(/^\/tasks\/(\d+)\/jobs\/(\d+)\/?$/);
        const state = current();
        const job = state?.job?.instance;
        if (match && job?.id === Number(match[2]) && job.dimension === '3d') {
          return { job, taskID: Number(match[1]), frame: state.player.frame.number };
        }
        return null;
      };
      const same = (ctx) => {
        const now = context();
        return now && now.job.id === ctx.job.id && now.frame === ctx.frame;
      };
      let pendingDemo = false;
      function refresh() {
        const job = context();
        const tasksPage = /^\/tasks\/?$/.test(location.pathname);
        display.hidden = colorPanel.hidden = scopePanel.hidden = !job;
        if (!job) { cloud = null; originalColors = null; originalIndex = null; for (const overlay of overlays.values()) overlay.remove(); overlays.clear(); }
        launcher.hidden = !store.getState().auth.user || (!job && !tasksPage);
        toolsMenu.hidden = launcher.hidden;
        if (toolsMenu.hidden) toolsMenu.open = false;
        launcher.textContent = job ? 'PointPillars 3D' : 'Mở demo PointPillars 3D';
      }
      function modal(title) {
        const dialog = element('dialog', '', document.body);
        dialog.className = 'pp-local-dialog';
        const header = element('header', '', dialog);
        element('strong', title, header);
        const close = element('button', 'Đóng', header);
        close.onclick = () => dialog.close();
        const message = element('p', '', dialog);
        message.setAttribute('role', 'status');
        const body = element('div', '', dialog);
        dialog.addEventListener('close', () => dialog.remove(), { once: true });
        dialog.showModal();
        return { dialog, message, body };
      }
      async function openDemo() {
        if (pendingDemo) return;
        pendingDemo = true;
        const m = modal('Task thử PointPillars KITTI');
        try {
          m.message.textContent = 'Đang tìm task mẫu trong workspace hiện tại…';
          const tasks = await core.tasks.get({ search: demoName });
          let task = tasks.find(t => t.name === demoName);
          if (task) [task] = await core.tasks.get({ id:task.id });
          if (!task) {
            m.message.textContent = 'Đang tạo task local từ hai frame KITTI công khai…';
            const response = await fetch('/pointpillars-demo.zip');
            if (!response.ok) throw Error('Không tải được gói KITTI mẫu.');
            const file = new File([await response.blob()], 'pointpillars-kitti.zip', {type:'application/zip'});
            const labels = ['Car', 'Pedestrian', 'Cyclist'].map(name => ({ name, type:'cuboid', attributes:[] }));
            const fresh = new core.classes.Task({ name: demoName, labels, image_quality: 95 });
            task = await fresh.save({ clientFiles: [file], serverFiles: [], remoteFiles: [] }, {
              updateStatusCallback(status) {
                if (m.dialog.open) m.message.textContent = status.message || 'CVAT đang xử lý hai frame KITTI…';
              },
            });
          }
          if (!task.jobs.length) throw Error('CVAT chưa có job sẵn sàng. Mở lại demo từ trang Tasks.');
          const link = element('a', 'Mở job KITTI', m.body);
          link.href = '/tasks/' + task.id + '/jobs/' + task.jobs[0].id;
          if (m.dialog.open) location.assign(link.href);
        } catch (error) {
          m.message.textContent = String(error);
        } finally { pendingDemo = false; }
      }
      async function review(ctx) {
        const {dialog, body, message} = modal('PointPillars 3D · frame ' + ctx.frame);
        try {
          const [task] = await core.tasks.get({ id:ctx.taskID });
          if (!task) throw Error('Không đọc được task trong phiên đăng nhập này.');
          message.textContent = 'Model CPU · Car, Cyclist, Pedestrian · vùng phía trước, phạm vi theo khoảng cách ngang từ LiDAR tới tâm hộp.';
          if (/^D13[-_]/i.test(task.name)) {
            element('p', 'Quy định Day 13 yêu cầu tự vẽ cuboid. Bạn đang mở công cụ đề xuất bằng model.', body);
          }
          const controls = element('section', '', body);
          const axesLabel = element('label', 'Hệ trục PCD ', controls);
          const axes = element('select', '', axesLabel);
          for (const [value, title] of [['kitti','KITTI · x tiến, y trái'],['vf','VF · x trái, y sau']]) {
            const opt = element('option', title, axes); opt.value = value;
          }
          if (/^D13[-_]/i.test(task.name)) axes.value = 'vf';
          const scoreLabel = element('label', 'Ngưỡng ', controls);
          const score = element('input', '', scoreLabel);
          Object.assign(score, {type:'number', min:'0.1', max:'1', step:'0.05', value:'0.50'});
          const rangeLabel = element('label', 'Phạm vi (m) ', controls);
          const range = element('input', '', rangeLabel);
          Object.assign(range, {type:'number', min:'1', max:'80', step:'1', value:scopeRange.value});
          range.onchange = () => { if (range.checkValidity() && range.value) { scopeRange.value = range.value; applyScope(); } };
          range.title = 'Lọc theo tâm cuboid. Model vẫn chỉ quan sát vùng phía trước cố định.';
          const run = element('button', 'Chạy frame này', controls);
          const results = element('div', '', body);
          axes.onchange = score.oninput = range.oninput = () => results.replaceChildren();
          run.onclick = async () => {
            if (!same(ctx)) { message.textContent = 'Frame đã đổi. Mở lại PointPillars cho frame hiện tại.'; return; }
            if (!score.checkValidity() || !score.value) { score.reportValidity(); return; }
            if (!range.checkValidity() || !range.value) { range.reportValidity(); return; }
            run.disabled = axes.disabled = score.disabled = range.disabled = true;
            results.replaceChildren();
            try {
              message.textContent = 'Đang lấy point cloud và chạy model local…';
              const endpoint = '/api/jobs/' + ctx.job.id + '/data';
              const data = await core.server.request(endpoint, {method:'get', responseType:'blob',
                params:{ type:'frame', quality:'original', number:ctx.frame }});
              const reply = await fetch('/pointpillars-local/infer?axes=' + axes.value + '&score=' + Number(score.value) + '&range_m=' + Number(range.value) + '&scope=' + (scopeEnabled.checked ? '1' : '0'), {
                method:'POST', headers:{'Content-Type':'application/octet-stream'}, body:data.data,
              });
              const result = await reply.json();
              if (!reply.ok) throw Error(result.error || 'Lỗi dịch vụ model.');
              if (!same(ctx) || !dialog.open) return;
              message.textContent = result.boxes.length + ' hộp đề xuất. ' + result.note;
              const canvas = element('canvas', '', results);
              canvas.width = 520; canvas.height = 360;
              const listing = element('div', '', results); listing.className = 'pp-list';
              const chosen = [];
              const image = new Image();
              const labels = ctx.job.labels;
              for (const [index, box] of result.boxes.entries()) {
                const line = element('label', '', listing);
                const input = element('input', '', line); input.type = 'checkbox';
                const label = labels.find(l => l.name.toLowerCase() === box.label.toLowerCase() && ['cuboid','any'].includes(l.type));
                input.checked = Boolean(label); input.disabled = !label;
                line.append(document.createTextNode(' #' + (index+1) + ' ' + box.label + ' · ' + box.score.toFixed(2) + (label ? '' : ' · thiếu nhãn')));
                chosen.push({ input, box, label });
              }
              function paint() {
                const g = canvas.getContext('2d');
                g.drawImage(image, 0, 0);
                g.lineWidth = 2;
                chosen.forEach(({input,box}, i) => {
                  if (!input.checked) return;
                  const [x, y, l, w, a] = box.bev;
                  g.save(); g.translate(260-y*6.5, 345-x*6.5); g.rotate(-a-Math.PI/2);
                  g.strokeStyle = {Car:'#68ec9c', Cyclist:'#ff86d9', Pedestrian:'#ffb646'}[box.label];
                  g.strokeRect(-l*3.25,-w*3.25,l*6.5,w*6.5);
                  g.beginPath(); g.moveTo(0,0);g.lineTo(l*3.25,0);g.stroke();g.restore();
                  g.fillStyle = '#fff'; g.fillText(String(i+1), 263-y*6.5, 342-x*6.5);
                });
              }
              image.onload = paint; image.src = 'data:image/png;base64,' + result.top;
              const add = element('button', 'Thêm hộp đã chọn vào frame', results);
              const update = () => { add.disabled = !chosen.some(i=>i.input.checked); if (image.complete && image.naturalWidth) paint(); };
              listing.onchange = update; update();
              add.onclick = async () => {
                add.disabled = true; run.disabled = true;
                try {
                  if (!same(ctx)) throw Error('Frame đã đổi. Mở lại PointPillars.');
                  const old = await ctx.job.annotations.get(ctx.frame, false, []);
                  if (!same(ctx) || !dialog.open) return;
                  const states = chosen.filter(({input,box,label}) => input.checked &&
                    !old.some(s => s.label.id === label.id && s.shapeType === 'cuboid' &&
                      s.points.slice(0,9).every((v,i)=>Math.abs(v-box.points[i]) < 0.001)))
                    .map(({box,label}) => new core.classes.ObjectState({label, objectType:'shape', shapeType:'cuboid',
                      points:box.points, score:box.score, source:'auto', frame:ctx.frame, occluded:false,
                      attributes:{}, rotation:0, zOrder:0}));
                  if (states.length) {
                    await ctx.job.annotations.put(states);
                    await dispatch(actionCreators.changeFrameAsync(ctx.frame, false, 1, true));
                  }
                  results.replaceChildren();
                  message.textContent = states.length ? 'Đã thêm ' + states.length + ' cuboid. Đóng bảng để chỉnh hộp, rồi bấm Save trong CVAT.' : 'Các hộp đã chọn đã có trong frame.';
                } catch (e) {message.textContent = String(e); add.disabled = false;}
                finally {run.disabled = false;}
              };
            } catch (error) { message.textContent = String(error); }
            finally {run.disabled = axes.disabled = score.disabled = range.disabled = false;}
          };
        } catch (error) {message.textContent = String(error);}
      }
      launcher.onclick = () => { toolsMenu.open = false; const ctx = context(); if (ctx) review(ctx); else openDemo(); };
      const timer = setInterval(refresh, 600);
      refresh();
      return {name:'local-pointpillars-3d', destructor() {clearInterval(timer); document.removeEventListener('pointerdown', closeTools); document.removeEventListener('keydown', escapeTools); toolsMenu.remove(); launcher.remove(); display.remove(); displayStyle.remove(); colorPanel.remove(); delete window.ppDistanceCloud; delete window.ppScopeBefore; delete window.ppScopeAfter; for (const overlay of overlays.values()) overlay.remove(); overlays.clear(); hiddenByScope.clear();}};
    });
  }
  if (window.cvatUI) register();
  else document.addEventListener('plugins.ready', register, { once:true });
})();
