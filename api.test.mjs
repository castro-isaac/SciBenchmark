import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import test from 'node:test'
import worker from './api.mjs'
const base='https://scibenchmark.io'
const db=new DatabaseSync(':memory:')
db.exec(readFileSync(new URL('./schema.sql',import.meta.url),'utf8'))
const env={GITHUB_ID:'demo',GITHUB_SECRET:'fake',SUBMISSIONS:'on',RUNNER_KEY:'x'.repeat(48),DB:{
 prepare(q){return {bind(...args){
  const stmt=db.prepare(q)
  return {first:()=>stmt.get(...args),all:()=>({results:stmt.all(...args)}),run:()=>({meta:stmt.run(...args)})}
 }}},batch(stmts){return stmts.map(s=>s.all())}
}}
const request=(route,cookie='',data=null,auth='',origin=base)=>{
 const body=data===null?null:JSON.stringify(data)
 return worker.fetch(new Request(base+'/api/'+route,{method:body?'POST':'GET',body,
  headers:{Cookie:cookie,Authorization:auth,Origin:origin,'Content-Type':'application/json','Content-Length':String(body?.length||0)}}),env)
}
const job={key:'poisson',publish:true,method:'My FFT',code:'demo private source',author:'forged'}
const runner=(path,data={})=>request(path,'',data,'Bearer '+env.RUNNER_KEY)
async function login(id){
 const start=await request('login')
 const flow=start.headers.get('set-cookie').split(';')[0]
 const auth=new URL(start.headers.get('location'))
 assert.equal(auth.searchParams.get('code_challenge_method'),'S256')
 assert.equal((await request('callback?code=a&state=bad',flow)).status,403)
 const original=globalThis.fetch
 try{
  globalThis.fetch=async url=>Response.json(url.endsWith('/user')?{id,login:'user'+id}:{access_token:'mock'})
  const ok=await request('callback?code=a&state='+auth.searchParams.get('state'),flow)
  return ok.headers.getSetCookie()[1].split(';')[0]
 }finally{globalThis.fetch=original}
}
test('OAuth, origin, job ownership, admission, result validation and one-use leases',async()=>{
 const a=await login(1), b=await login(2)
 assert.equal((await request('jobs','',job)).status,401)
 assert.equal((await request('jobs',a,job,'','https://elsewhere.example')).status,403)
 assert.equal((await request('jobs',a,job)).status,429)
 assert.equal((await request('claim',a,{})).status,403)
 await runner('claim')
 for(const change of [{publish:false},{code:''},{key:'unknown'},{method:'<img>'}]){
  assert.equal((await request('jobs',a,{...job,...change})).status,400)
 }
 const pair=await Promise.all([request('jobs',a,job),request('jobs',a,job)])
 assert.deepEqual(pair.map(x=>x.status).sort(),[202,429])
 assert.deepEqual(await (await request('jobs',b)).json(),[])
 const claimed=await (await runner('claim')).json()
 assert.equal(claimed.code,job.code)
 assert.equal(await (await runner('claim')).json(),null)
 const result={...claimed,state:'accepted',ms:.025,reference_ms:.05,error:1e-9}
 assert.equal((await request('finish',a,result)).status,403)
 assert.equal((await runner('finish',{...result,error:.1})).status,400)
 assert.equal((await runner('finish',{...result,lease:'wrong'})).status,409)
 assert.equal((await runner('finish',result)).status,200)
 assert.equal((await runner('finish',result)).status,409)
 const rows=await (await request('board')).json()
 assert.equal(rows[0].author,'user1')
 assert.equal(rows[0].speedup,2)
 assert.ok(!('code' in rows[0])&&!('uid' in rows[0]))
 assert.equal(db.prepare('select code from submissions').get().code,null)
 for(let n=0;n<2;n++){
  assert.equal((await request('jobs',a,job)).status,202)
  const r=await (await runner('claim')).json()
  await runner('finish',{...r,state:'failed'})
 }
 assert.equal((await request('jobs',a,job)).status,429)
 assert.equal((await (await request('me',a)).json()).remaining,0)
 await request('logout',a,{})
 assert.equal((await request('jobs',a)).status,401)
})
test('global limits, expiry and kill switch',async()=>{
 const b=await login(5)
 const now=Math.floor(Date.now()/1000)
 env.SUBMISSIONS='off'
 assert.equal((await request('jobs',b,job)).status,503)
 env.SUBMISSIONS='on'
 const row=db.prepare("INSERT INTO submissions(id,uid,author,method,created,state) VALUES(?,42,'test','m',?,'failed')")
 db.exec('DELETE FROM submissions')
 for(let i=0;i<20;i++)row.run(String(i),now)
 assert.equal((await request('jobs',b,job)).status,429)
 db.exec('UPDATE submissions SET created=created-90000')
 for(let i=20;i<200;i++)row.run(String(i),now-90000)
 assert.equal((await request('jobs',b,job)).status,429)
 db.exec('UPDATE submissions SET created=created-2592001')
 assert.equal((await request('jobs',b,job)).status,202)
 await runner('claim')
 db.exec("UPDATE submissions SET started=0 WHERE state='running'")
 await runner('claim')
 assert.equal(db.prepare("SELECT state FROM submissions WHERE uid=5").get().state,'expired')
})
test('all challenges share limits, isolate rankings and expose only accepted profiles',async()=>{
 db.exec('DELETE FROM submissions')
 const keys=Object.keys(JSON.parse(readFileSync('index.html','utf8').split('const snapshot=')[1].split('\n')[0]).problems)
 const a=await login(51), b=await login(52)
 await runner('claim',{suite:2})
 for(const key of keys){
  db.exec('DELETE FROM submissions')
  assert.equal((await request('jobs',a,{...job,key})).status,202)
  if(key!=='poisson')assert.equal(await (await runner('claim')).json(),null)
  const claimed=await (await runner('claim',{suite:2})).json()
  assert.equal(claimed.problem,key)
  assert.equal((await request('profile?id=51')).status,404)
  assert.equal((await runner('finish',{...claimed,state:'accepted',ms:1,reference_ms:2,error:0})).status,200)
  assert.equal((await (await request('board?problem='+key)).json())[0].profile,51)
  if(key!=='poisson')assert.deepEqual(await (await request('board')).json(),[])
 }
 for(const key of ['heat','spd']){
  assert.equal((await request('jobs',a,{...job,key})).status,202)
  const claimed=await (await runner('claim',{suite:2})).json()
  await runner('finish',{...claimed,state:'failed'})
 }
 assert.equal((await request('jobs',a,job)).status,429)
 const profile=await (await request('profile?id=51')).json()
 assert.equal(profile.results.length,1)
 assert.equal(profile.solved,1)
 assert.ok(!('code' in profile.results[0]))
 assert.equal((await (await request('jobs',a)).json()).length,3)
 assert.deepEqual(await (await request('jobs',b)).json(),[])
 assert.deepEqual(await (await request('jobs?page=1',a)).json(),[])
})
