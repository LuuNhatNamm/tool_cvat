import assert from 'node:assert/strict';
import fs from 'node:fs';
const code=fs.readFileSync(new URL('./dist/server/index.js',import.meta.url),'utf8');
const {default:worker}=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'));
const saved={version:1,shapes:[{id:91,frame:8,label_id:3,type:'polygon',points:[1,1,5,1,5,5]}],tags:[{id:2}],tracks:[]};
const writes=[];
let privateIP=false, failAfterWrite=false;
globalThis.fetch=async(url,options={})=>{
  url=new URL(url);
  if(url.host==='cloudflare-dns.com') return Response.json({Answer:url.searchParams.get('type')==='A'?[{type:1,data:privateIP?'127.0.0.1':'8.8.8.8'}]:[]});
  assert.equal(url.origin,'https://cvat.example.com');
  assert.equal(options.headers.Authorization,'Bearer fake-test-token');
  assert.equal(options.redirect,'manual');
  if(url.pathname==='/api/jobs/19')return Response.json({id:19,task_id:7,mode:'annotation',dimension:'2d',stage:'annotation',state:'in progress',start_frame:8,stop_frame:9});
  if(url.pathname==='/api/jobs/19/data/meta')return Response.json({frames:[{name:'a.png',width:10,height:10},{name:'b.png',width:10,height:10}]});
  if(url.pathname==='/api/labels')return Response.json({results:[{id:3,name:'Car',type:'polygon',attributes:[]},{id:4,name:'Bus',type:'mask',attributes:[]}],next:null});
  if(url.pathname==='/api/jobs/19/annotations/') {
    if(options.method==='PATCH') {
      const body=JSON.parse(options.body);assert.deepEqual(body.tags,[]);assert.deepEqual(body.tracks,[]);
      assert.equal(url.searchParams.get('action'),'create');
      writes.push(body);
      saved.shapes.push(...body.shapes.map((s,i)=>({...s,id:100+i})));saved.version++;
      if(failAfterWrite){failAfterWrite=false;throw Error('Connection interrupted');}
    }
    return Response.json(saved);
  }
  throw Error('Unexpected path '+url);
};
const connection={job_url:'https://cvat.example.com/tasks/7/jobs/19',token:'fake-test-token',auth_type:'pat',organization:''};
async function call(action,extra={}) {
  const response=await worker.fetch(new Request('https://label.test/api/cvat',{method:'POST',body:JSON.stringify({...connection,action,...extra}),headers:{Origin:'https://label.test'}}));
  return {status:response.status,body:await response.json()};
}
assert.equal((await call('connect')).body.frames[0].frame,8);
const shape={frame:9,label_id:3,type:'polygon',points:[2,2,7,2,7,7]};
failAfterWrite=true;
assert.equal((await call('save',{shapes:[shape]})).status,400);
assert.equal((await call('save',{shapes:[shape]})).status,200);
assert.equal(writes.length,1);
assert.equal(saved.shapes[0].id,91);
assert.equal(saved.tags[0].id,2);
assert.equal((await call('save',{shapes:[{frame:9,label_id:4,type:'mask',points:[0,4,0,0,1,1]}]})).status,200);
assert.equal((await call('save',{shapes:[{...shape,frame:100}]})).status,400);
assert.equal((await call('save',{shapes:[{...shape,label_id:99}]})).status,400);
privateIP=true;
assert.equal((await call('connect')).status,400);
const bad=await worker.fetch(new Request('https://label.test/api/cvat',{method:'POST',body:JSON.stringify({...connection,job_url:'http://localhost:8080/tasks/7/jobs/19',action:'connect'})}));
assert.equal(bad.status,400);
assert.equal((await worker.fetch(new Request('https://label.test/api/ask',{method:'POST'}))).status,404);
console.log('PASS CVAT connect, nonzero frame mapping, create-only polygon/mask, retry without duplicates, validation and private-host protection.');
