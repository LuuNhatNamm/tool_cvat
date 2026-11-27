function json(body, status = 200) {
  return new Response(JSON.stringify(body), {status, headers:{"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store"}});
}
function connection(body) {
  let url;
  try {url=new URL(body.job_url);} catch {throw new Error("Nhập link job CVAT đầy đủ.");}
  const match=url.pathname.match(/^\/tasks\/([1-9]\d*)\/jobs\/([1-9]\d*)\/?$/);
  if (url.protocol!=="https:" || url.username || url.password || !match ||
      !/^[a-z0-9.-]+$/i.test(url.hostname) || !url.hostname.includes(".") ||
      /(^|\.)(localhost|local|internal|test|invalid)$/.test(url.hostname) || /^[0-9.]+$/.test(url.hostname) ||
      (url.port && url.port!=="443")) {
    throw new Error("Bản web kết nối link job HTTPS trên tên miền công khai. CVAT localhost cần mở bằng tool local.");
  }
  if (typeof body.token!=="string" || !body.token || body.token.length>4096 || /[^\x21-\x7e]/.test(body.token)) throw new Error("Nhập access token một dòng hợp lệ.");
  if (!["pat","legacy"].includes(body.auth_type)) throw new Error("Chọn đúng loại token.");
  if (typeof body.organization!=="string" || body.organization.length>100 || !/^[a-zA-Z0-9_-]*$/.test(body.organization)) throw new Error("Organization phải là slug.");
  return {origin:url.origin, host:url.hostname, task:Number(match[1]), job:Number(match[2]), token:body.token,
    authorization:(body.auth_type==="pat"?"Bearer ":"Token ")+body.token, org:body.organization};
}
function publicAddress(address) {
  if (address.includes(":")) return /^2[0-9a-f]{3}:/i.test(address) && !/^200[12]:/i.test(address);
  const a=address.split(".").map(Number);
  return a.length===4 && a.every(n=>Number.isInteger(n)&&n>=0&&n<=255) && a[0]>0 && a[0]<224 &&
    ![10,127].includes(a[0]) && !(a[0]===169&&a[1]===254) && !(a[0]===172&&a[1]>=16&&a[1]<=31) &&
    !(a[0]===192&&[0,168].includes(a[1])) && !(a[0]===100&&a[1]>=64&&a[1]<=127) && !(a[0]===198&&[18,19].includes(a[1]));
}
async function checkHost(host) {
  const answers=await Promise.all(["A","AAAA"].map(async type=>{
    const r=await fetch("https://cloudflare-dns.com/dns-query?name="+encodeURIComponent(host)+"&type="+type,
      {headers:{Accept:"application/dns-json"},signal:AbortSignal.timeout(10000)});
    if (!r.ok) throw new Error("Không xác minh được tên miền CVAT.");
    return (await r.json()).Answer || [];
  }));
  const ips=answers.flat().filter(a=>[1,28].includes(a.type)).map(a=>a.data);
  if (!ips.length || !ips.every(publicAddress)) throw new Error("Tên miền CVAT cần trỏ đến máy chủ Internet công khai.");
}
async function cvat(c,path,method="GET",body, image=false) {
  const url=new URL(c.origin+path); if(c.org) url.searchParams.set("org",c.org);
  const r=await fetch(url,{method,headers:{Authorization:c.authorization,...(body?{"Content-Type":"application/json"}:{})},
    body:body?JSON.stringify(body):undefined,redirect:"manual",signal:AbortSignal.timeout(45000)});
  if (r.status>=300&&r.status<400) throw new Error("CVAT chuyển hướng. Nhập link máy chủ đích trực tiếp.");
  if (!r.ok) throw new Error("CVAT trả HTTP "+r.status+(r.status===401||r.status===403?". Kiểm tra token, loại token, Organization và quyền job.":"."));
  if(image) {
    if(!/^image\/(jpeg|png|webp)(;|$)/.test(r.headers.get("content-type")||"")) throw new Error("Job cần ảnh 2D.");
    return new Response(r.body,{headers:{"Content-Type":r.headers.get("content-type"),"Cache-Control":"no-store"}});
  }
  return r.json();
}
async function labels(c) {
  const all=[];
  for(let page=1;page<=100;page++) {
    const data=await cvat(c,"/api/labels?job_id="+c.job+"&page_size=100&page="+page);
    all.push(...data.results); if(!data.next) return all;
  }
  throw new Error("Quá nhiều nhãn trong job.");
}
async function context(c) {
  const job=await cvat(c,"/api/jobs/"+c.job);
  if(job.task_id!==c.task || job.dimension!=="2d" || job.mode!=="annotation") throw new Error("Cần job ảnh 2D thuộc task trong link.");
  const meta=await cvat(c,"/api/jobs/"+c.job+"/data/meta");
  if(meta.included_frames || meta.frames.length!==job.stop_frame-job.start_frame+1) throw new Error("Cấu trúc frame chưa hỗ trợ. Mở job trong CVAT.");
  const removed=new Set(meta.deleted_frames || []);
  return {job,frames:meta.frames.map((info,i)=>({...info,frame:job.start_frame+i})).filter(f=>!removed.has(f.frame))};
}
function key(s) {return JSON.stringify([s.frame,s.label_id,s.type,s.points]);}
async function cvatAction(body) {
  const c=connection(body); await checkHost(c.host);
  const {job,frames}=await context(c);
  if(body.action==="connect") {
    const [items,annotations]=await Promise.all([labels(c),cvat(c,"/api/jobs/"+c.job+"/annotations/")]);
    return json({job,frames,labels:items,annotations});
  }
  if(body.action==="image") {
    if(!frames.some(f=>f.frame===body.frame)) throw new Error("Frame ngoài job.");
    return cvat(c,"/api/jobs/"+c.job+"/data?type=frame&quality=original&number="+body.frame,"GET",undefined,true);
  }
  if(body.action!=="save") throw new Error("Thao tác không hợp lệ.");
  if(job.state==="completed" || job.stage!=="annotation") throw new Error("Job cần ở stage annotation và chưa completed.");
  const items=await labels(c), byLabel=new Map(items.map(l=>[l.id,l]));
  if(!Array.isArray(body.shapes)||body.shapes.length>300) throw new Error("Mỗi lượt tối đa 300 vùng mới.");
  const shapes=body.shapes.map(s=>{
    const info=frames.find(f=>f.frame===s.frame), label=byLabel.get(s.label_id);
    if(!info||!label||!["polygon","mask","any"].includes(label.type)||label.parent||label.parent_id ||
       !["polygon","mask"].includes(s.type)||(label.type!=="any"&&label.type!==s.type)||!Array.isArray(s.points)) throw new Error("Kiểu nhãn hoặc frame không hợp lệ.");
    if(s.type==="polygon") {
      if(s.points.length<6||s.points.length>4000||s.points.length%2||s.points.some((v,i)=>typeof v!=="number"||!Number.isFinite(v)||v<0||v>(i%2?info.height:info.width))) throw new Error("Polygon có tọa độ không hợp lệ.");
    } else {
      if(s.points.length<5||s.points.length>500000||s.points.some(v=>!Number.isInteger(v)||v<0)) throw new Error("Mask RLE không hợp lệ.");
      const [left,top,right,bottom]=s.points.slice(-4), runs=s.points.slice(0,-4);
      if(left>right||top>bottom||right>=info.width||bottom>=info.height||runs.reduce((a,b)=>a+b,0)!==(right-left+1)*(bottom-top+1)||!runs.some((n,i)=>i%2&&n>0)) throw new Error("Mask không khớp khung ảnh.");
    }
    return {frame:s.frame,label_id:s.label_id,type:s.type,points:s.points,occluded:false,source:s.source==="auto"?"auto":"manual",
      attributes:(label.attributes||[]).map(a=>({spec_id:a.id,value:a.default_value}))};
  });
  const endpoint="/api/jobs/"+c.job+"/annotations/";
  const existing=await cvat(c,endpoint);
  const oldKeys=new Set(existing.shapes.map(key));
  const add=[...new Map(shapes.map(s=>[key(s),s])).values()].filter(s=>!oldKeys.has(key(s)));
  if(add.length) await cvat(c,endpoint+"?action=create","PATCH",{version:existing.version,shapes:add,tags:[],tracks:[]});
  const after=await cvat(c,endpoint), confirmed=new Set(after.shapes.map(key));
  if(shapes.some(s=>!confirmed.has(key(s)))) throw new Error("Chưa xác nhận đủ vùng. Tải lại job trước khi thử lại.");
  return json({count:shapes.length,annotations:after});
}
async function handle(request) {
  const url=new URL(request.url);
  if(request.method==="GET"||request.method==="HEAD") {
    if(url.pathname==="/api/profile") return json({classes:PROFILE});
    if(url.pathname==="/api/guideline") return json({text:GUIDELINE});
    const asset=ASSETS[url.pathname];
    if(asset) return new Response(request.method==="HEAD"?null:asset.body,{headers:{"Content-Type":asset.type,"X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer"}});
    return json({detail:"Không tìm thấy."},404);
  }
  if(request.method!=="POST"||url.pathname!=="/api/cvat") return json({detail:"Không tìm thấy."},404);
  if(request.headers.get("origin")&&request.headers.get("origin")!==url.origin) return json({detail:"Origin không hợp lệ."},403);
  if(Number(request.headers.get("content-length")||0)>2000000) return json({detail:"Yêu cầu quá lớn."},413);
  try {return await cvatAction(await request.json());}
  catch(error) {return json({detail:error instanceof SyntaxError?"Dữ liệu không hợp lệ.":String(error.message).slice(0,300)},400);}
}
export default {fetch:handle};
