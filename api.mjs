// Cloudflare Worker for the community leaderboards. Bind only scibenchmark.io/api/*.
const origin='https://scibenchmark.io', callback=origin+'/api/callback'
const problems=new Set(["heat", "spd", "ode", "box", "quad", "poisson", "least", "pendulum", "simplex", "oscillatory", "advection", "eigen", "logistic", "lasso", "rational"])
const day=86400, daily=3, shared=20, monthly=200
const json=(body,status=200)=>Response.json(body,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}})
const fail=(message,status=400)=>json({message},status)
const random=()=>crypto.randomUUID().replaceAll('-','')+crypto.randomUUID().replaceAll('-','')
const digest=async text=>{
  const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text))
  return btoa(String.fromCharCode(...new Uint8Array(hash))).replaceAll('+','-').replaceAll('/','_').replaceAll('=','')
}
const cookie=(name,value,ttl)=>'__Host-'+name+'='+value+'; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age='+ttl
function redirect(url,...cookies){
  const headers=new Headers({Location:url,'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
  for(const c of cookies)headers.append('Set-Cookie',c)
  return new Response(null,{status:303,headers})
}
async function handle(req,env){
  const url=new URL(req.url), path=url.pathname, post=req.method==='POST'
  if(url.origin!==origin||!env.DB)return fail('Unavailable',503)
  if(!post&&req.method!=='GET')return fail('Unsupported method',405)
  const now=Math.floor(Date.now()/1000)
  const sql=(query,...params)=>env.DB.prepare(query).bind(...params)
  const read=name=>(req.headers.get('Cookie')||'').split(/;\s*/).find(x=>x.startsWith('__Host-'+name+'='))?.split('=')[1]||''
  const selected=url.searchParams.get('problem')||'poisson'
  const page=Math.max(0,Math.min(100000,parseInt(url.searchParams.get('page'),10)||0))
  const enabled=env.SUBMISSIONS==='on'&&env.RUNNER_KEY?.length>=40
  const configured=Boolean(env.GITHUB_ID&&env.GITHUB_SECRET)
  if(!post&&path==='/api/login'&&configured){
    const state=random(), verifier=random()
    const params=new URLSearchParams({client_id:env.GITHUB_ID,redirect_uri:callback,state,
      code_challenge:await digest(verifier),code_challenge_method:'S256',scope:''})
    return redirect('https://github.com/login/oauth/authorize?'+params,cookie('flow',state+'.'+verifier+'.'+(problems.has(selected)?selected:'poisson'),600))
  }
  if(!post&&path==='/api/callback'&&configured){
    const [state,verifier,destination]=read('flow').split('.'), code=url.searchParams.get('code')
    const clear=cookie('flow','',0)
    if(!state||!verifier||!code||url.searchParams.get('state')!==state)return fail('Sign-in expired. Start again.',403)
    const auth=await fetch('https://github.com/login/oauth/access_token',{method:'POST',
      headers:{Accept:'application/json','Content-Type':'application/json'},
      body:JSON.stringify({client_id:env.GITHUB_ID,client_secret:env.GITHUB_SECRET,redirect_uri:callback,code,code_verifier:verifier})})
    const token=(await auth.json()).access_token
    if(!auth.ok||!token)return fail('GitHub sign-in failed.',403)
    const profile=await fetch('https://api.github.com/user',{headers:{'User-Agent':'SciBenchmark',Authorization:'Bearer '+token}})
    const user=await profile.json()
    if(!profile.ok||!Number.isSafeInteger(user.id)||!user.login)return fail('Could not verify account.',403)
    const session=random()
    await env.DB.batch([sql('DELETE FROM sessions WHERE expires<=?',now),
      sql('INSERT INTO sessions VALUES(?,?,?,?)',await digest(session),user.id,user.login,now+day)])
    return redirect(origin+'/#'+(problems.has(destination)?destination:'poisson'),clear,cookie('session',session,day))
  }
  if(!post&&path==='/api/board'){
    if(!problems.has(selected))return fail('Unknown problem')
    const rows=await sql("SELECT uid AS profile,author,problem,method,ms,reference_ms,reference_ms/ms speedup,error,created FROM submissions WHERE state='accepted' AND problem=? ORDER BY speedup DESC,error,created LIMIT 100",selected).all()
    return json(rows.results)
  }
  if(!post&&path==='/api/profile'){
    const id=Number(url.searchParams.get('id'))
    if(!Number.isSafeInteger(id)||id<=0)return fail('Invalid profile')
    const stats=await sql("SELECT count(*) accepted,count(DISTINCT problem) solved FROM submissions WHERE uid=? AND state='accepted'",id).first()
    if(!stats.accepted)return fail('No public results',404)
    const rows=await sql("SELECT author,problem,method,created,ms,reference_ms,reference_ms/ms speedup,error FROM submissions WHERE state='accepted' AND uid=? ORDER BY created DESC,rowid DESC LIMIT 20 OFFSET ?",id,20*page).all()
    return json({...stats,results:rows.results})
  }
  const runner=path==='/api/claim'||path==='/api/finish'
  if(post&&!runner&&req.headers.get('Origin')!==origin)return fail('Wrong origin',403)
  let input={}
  if(post){
    if(!req.headers.get('Content-Type')?.startsWith('application/json')||!(Number(req.headers.get('Content-Length')||Infinity)<=65536))return fail('Send JSON under 64 KiB',413)
    try{input=await req.json()}catch{return fail('Malformed JSON')}
    if(!input||typeof input!=='object')return fail('Invalid input')
  }
  if(runner){
    if(!post||!env.RUNNER_KEY||env.RUNNER_KEY.length<40||req.headers.get('Authorization')!=='Bearer '+env.RUNNER_KEY)return fail('Forbidden',403)
    if(path==='/api/claim'){
      if(!enabled)return json(null)
      const lease=random()
      const batch=await env.DB.batch([
        sql('INSERT OR REPLACE INTO coordinator VALUES(1,?)',now),
        sql("UPDATE submissions SET state='expired',code=NULL,lease=NULL WHERE (state='queued' AND created<?) OR (state='running' AND started<?)",now-600,now-300),
        sql("UPDATE submissions SET state='running',lease=?,started=? WHERE id=(SELECT id FROM submissions WHERE state='queued' AND (?=2 OR problem='poisson') ORDER BY created,rowid LIMIT 1) AND NOT EXISTS(SELECT 1 FROM submissions WHERE state='running') RETURNING id,lease,code,problem",lease,now,input.suite===2?2:1)])
      return json(batch[2].results[0]||null)
    }
    const {id,lease,ms,error,reference_ms:ref}=input
    const ok=input.state==='accepted'
    if(!id||!lease||(!ok&&input.state!=='failed'))return fail('Invalid completion')
    if(ok&&(![ms,ref].every(x=>Number.isFinite(x)&&x>=1e-6&&x<10000)||!Number.isFinite(error)||error<0||error>.05))return fail('Invalid score')
    const r=await sql("UPDATE submissions SET state=?,ms=?,reference_ms=?,error=?,code=NULL,lease=NULL WHERE id=? AND lease=? AND state='running' AND started>=?",
      input.state,ok?ms:null,ok?ref:null,ok?error:null,id,lease,now-300).run()
    return r.meta.changes===1?json({saved:true}):fail('Expired or finished',409)
  }
  const hash=await digest(read('session'))
  const user=await sql('SELECT uid,login FROM sessions WHERE digest=? AND expires>?',hash,now).first()
  if(post&&path==='/api/logout'){
    await sql('DELETE FROM sessions WHERE digest=?',hash).run()
    const response=json({ok:true})
    response.headers.set('Set-Cookie',cookie('session','',0))
    return response
  }
  if(!post&&path==='/api/me'){
    const stats=await sql("SELECT count(*) total,count(CASE WHEN created>? THEN 1 END) today,count(CASE WHEN uid=? AND created>? THEN 1 END) used FROM submissions WHERE created>?",now-day,user?.uid||0,now-day,now-30*day).first()
    const online=enabled&&!!await sql('SELECT 1 FROM coordinator WHERE id=1 AND seen>?',now-90).first()
    return json({configured,profile:user?.uid||null,login:user?.login||null,remaining:daily-stats.used,limit:daily,online:!!online,full:stats.total>=monthly||stats.today>=shared})
  }
  if(!user)return fail('Sign in with GitHub',401)
  if(!post&&path==='/api/jobs'){
    return json((await sql("SELECT id,problem,method,created,state,ms,reference_ms,reference_ms/ms speedup,error FROM submissions WHERE uid=? ORDER BY created DESC,rowid DESC LIMIT 20 OFFSET ?",user.uid,20*page).all()).results)
  }
  if(post&&path==='/api/jobs'){
    if(!enabled)return fail('Submissions paused',503)
    const {method,code}=input
    if(!problems.has(input.key)||input.publish!==true||typeof method!=='string'||!/^[A-Za-z0-9][A-Za-z0-9 ._()+-]{0,49}$/.test(method)||typeof code!=='string'||!code.trim()||code.length>16000)return fail('Check method name, code and publication consent.')
    const id=crypto.randomUUID()
    // Reservation and all limits share one SQLite write statement, including across isolates.
    const r=await sql("INSERT INTO submissions(id,uid,author,problem,method,code,created,state) SELECT ?,?,?,?,?,?,?,'queued' "+
      "WHERE EXISTS(SELECT 1 FROM coordinator WHERE id=1 AND seen>?) "+
      "AND NOT EXISTS(SELECT 1 FROM submissions WHERE uid=? AND state IN ('queued','running')) "+
      "AND (SELECT count(*) FROM submissions WHERE state IN ('queued','running'))<4 "+
      "AND (SELECT count(*) FROM submissions WHERE uid=? AND created>?)<? "+
      "AND (SELECT count(*) FROM submissions WHERE created>?)<? "+
      "AND (SELECT count(*) FROM submissions WHERE created>?)<?",
      id,user.uid,user.login,input.key,method,code,now,now-90,user.uid,user.uid,now-day,daily,now-day,shared,now-30*day,monthly).run()
    return r.meta.changes===1?json({id,state:'queued'},202):fail('Queue busy, runner offline or attempt limit reached. No new attempt charged.',429)
  }
  return fail('Unknown endpoint',404)
}
export default {async fetch(req,env){
  try{return await handle(req,env)}catch{return fail('Service temporarily unavailable',503)}
}}
