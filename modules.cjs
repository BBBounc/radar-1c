const {spawn}=require('node:child_process'),path=require('node:path'),fs=require('node:fs'),readline=require('node:readline')
const py=path.join(path.dirname(process.execPath),'../../python/python.exe')
module.exports=function(db,pw,host){
 db.exec('CREATE TABLE IF NOT EXISTS orders(url TEXT PRIMARY KEY,title,description,posted INTEGER,price,kind,src);CREATE TABLE IF NOT EXISTS feeds(src TEXT PRIMARY KEY,stamp INTEGER,seen INTEGER,error)')
 db.exec("CREATE TABLE IF NOT EXISTS publications(url TEXT PRIMARY KEY,postlink TEXT)")
 let busy=false,last=db.prepare("SELECT until FROM limits WHERE domain='orders-run'").get()?.until||0,issue=''
 function launch(script,args,onLine){
 const p=spawn(py,['-B',script,...args],{windowsHide:true,stdio:['pipe','pipe','ignore']})
 p.stdin.on('error',()=>{})
 readline.createInterface({input:p.stdout}).on('line',line=>{try{onLine(JSON.parse(line))}catch{}})
 p.on('error',()=>{})
 return p
 }
 function scan(){
 if(busy||Date.now()-last<300000)return
 busy=true;last=Date.now();db.prepare('INSERT OR REPLACE INTO limits VALUES(?,?)').run('orders-run',last);issue=''
 db.prepare('DELETE FROM orders WHERE posted<=? OR posted>?').run(last-86400000,last)
 const p=launch('orders.py',[pw,...db.prepare('SELECT domain FROM limits WHERE until>?').all(Date.now()).map(x=>x.domain)],x=>{
 if(x.limited)db.prepare('INSERT OR REPLACE INTO limits VALUES(?,?)').run(x.domain,Date.now()+3600000)
 db.prepare('INSERT OR REPLACE INTO feeds VALUES(?,?,?,?)').run(x.src,Date.now(),x.seen,x.error||'')
 for(const o of x.items){if(o.postlink&&/^https:\/\/t\.me\/\w+\/\d+$/.test(o.postlink))db.prepare("INSERT OR REPLACE INTO publications VALUES(?,?)").run(o.url,o.postlink);if(o.posted>Date.now()-86400000&&o.posted<=Date.now()&&o.url.startsWith('https://'))
 db.prepare('INSERT OR IGNORE INTO orders VALUES(?,?,?,?,?,?,?)').run(o.url,o.title,o.description,o.posted,o.price,o.kind,x.src)}
 })
 p.on('close',code=>{busy=false;if(code)issue='Не удалось запустить сбор. Проверьте Python и папку tg_lib.'})
 }
 
 let proc=null,state={state:'off'},counter=0,lastSent=0
 const pending=new Map()
 function inbound(v){
 if(v.request){pending.get(v.request)?.(v);return}
 if(v.state)state=v
 }
 async function telegram(d){
 let a=d.action
 if(a==='status')return state
 if(a==='login'){
 if(proc||!/^\d{3,12}$/.test(d.apiId)||!/^[a-f0-9]{32}$/i.test(d.hash))return {error:'Проверьте API ID и API Hash или завершите предыдущий вход.'}
 state={state:'connecting'}
 let child=proc=launch('telegram_local.py',[],inbound)
 child.on('close',code=>{if(child===proc){proc=null;state=code?{state:'error',error:'Ошибка клиента Telegram'}:{state:'off'}}})
 proc.stdin.write(JSON.stringify({action:a,apiId:d.apiId,hash:d.hash})+'\n')
 return state
 }
 if(a==='logout'){
 if(proc){state={state:'closing'};proc.stdin.write('{"action":"logout"}\n')}else state={state:'off'}
 return state
 }
 if(!proc)return {error:'Нет подключения'}
 if(a==='password'&&state.state==='password'){
 state={state:'connecting'};proc.stdin.write(JSON.stringify({action:a,password:d.password})+'\n');return state
 }
 if(state.state!=='ready'||!['send','read'].includes(a))return {error:'Требуется вход'}
 const row=db.prepare("SELECT tg,(SELECT stage FROM surveys WHERE lead=leads.id ORDER BY id DESC LIMIT 1) stage FROM leads WHERE id=?").get(d.id)
 if(!row||!/^https:\/\/t.me\/\w+$/i.test(row.tg))return {error:'Контакт недоступен'}
 if(a==='send'){
 if(row.stage==='Не писать')return {error:'Установлен запрет на сообщения'}
 if(!d.text?.trim()||d.text.length>3000)return {error:'Введите до 3000 символов'}
 if(Date.now()-lastSent<5000)return {error:'Подождите несколько секунд'}
 lastSent=Date.now()
 }
 return new Promise(resolve=>{
 const request=++counter
 const timer=setTimeout(()=>{pending.delete(request);resolve({error:'Нет подтверждения. Проверьте чат перед повтором.'})},30000)
 pending.set(request,x=>{pending.delete(request);clearTimeout(timer);resolve(x)})
 proc.stdin.write(JSON.stringify({action:a,username:row.tg.slice(13),text:d.text,request})+'\n')
 })
 }
 return async function(req,send){
 if(req.url==='/telegram'&&req.method==='GET'){send(fs.readFileSync('telegram.html'),'text/html');return true}
 if(req.url==='/style.css'){send(fs.readFileSync('style.css'),'text/css');return true}
 if(req.url==='/jobs'){send(fs.readFileSync('jobs.html'),'text/html');return true}
 if(req.url==='/radar.js'){send(fs.readFileSync('radar.js'),'application/javascript');return true}
 if(req.url==='/orders.csv'){
 const csv=x=>'"'+String(x||'').replace(/^[\s]*[=@+\-]/,"'$&").replaceAll('"','""')+'"'
 const now=Date.now(),items=db.prepare("SELECT orders.*,publications.postlink FROM orders LEFT JOIN publications USING(url) WHERE posted>? AND posted<=? ORDER BY posted DESC").all(now-86400000,now)
 send('\uFEFFДата;Задание;Категория;Бюджет;Площадка;Заказ;Публикация;Описание\r\n'+items.map(x=>[new Date(x.posted).toLocaleString('ru'),x.title,x.kind,x.price,x.src,x.url,x.postlink,x.description].map(csv).join(';')).join('\r\n'),'text/csv');return true}
 if(req.url==='/orders'){
 const now=Date.now()
 send(JSON.stringify({busy,last,issue,now,rows:db.prepare('SELECT orders.*,publications.postlink FROM orders LEFT JOIN publications USING(url) WHERE posted>? AND posted<=? ORDER BY posted DESC').all(now-86400000,now),feeds:db.prepare('SELECT * FROM feeds ORDER BY src').all()}),'application/json');return true}
 if(!['/telegram','/rescan'].includes(req.url))return false
 if(req.method!=='POST'||req.headers.origin!=='http://'+host||req.headers['x-radar']!=='1'){send('403','text/plain',403);return true}
 if(req.url==='/rescan'){scan();send('OK');return true}
 let body='';req.setEncoding('utf8');for await(const s of req){body+=s;if(body.length>14000)throw Error()}
 send(JSON.stringify(await telegram(JSON.parse(body))),'application/json');return true
 }
}
