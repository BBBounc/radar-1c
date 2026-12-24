const {DatabaseSync}=require('node:sqlite'),fs=require('fs'),http=require('http'),{spawn,execFileSync}=require('child_process'),path=require('path')
process.chdir(__dirname)
const pw=path.join(path.dirname(process.execPath),'../../native/powershell/pwsh.exe')
const db=new DatabaseSync('radar.sqlite')
db.exec("PRAGMA journal_mode=WAL;CREATE TABLE IF NOT EXISTS leads(id INTEGER PRIMARY KEY,name,phone UNIQUE,tg TEXT COLLATE NOCASE UNIQUE,source,profile,checked,city,topic,host UNIQUE); CREATE TABLE IF NOT EXISTS queue(url TEXT PRIMARY KEY,city,topic,stamp INTEGER DEFAULT 0); CREATE TABLE IF NOT EXISTS config(id INTEGER PRIMARY KEY,json)")
const insert=db.prepare('INSERT OR IGNORE INTO leads(name,phone,tg,source,profile,checked,city,topic,host) VALUES(?,?,?,?,?,?,?,?,?)')
function add(x,city,topic){
 if(!/^\+7\d{10}$/.test(x.phone)||!/^https:\/\/t\.me\/\w+$/i.test(x.tg)||!/^https:\/\//.test(x.source))return 0
 return insert.run(x.name,x.phone,x.tg,x.source,x.profile||'',x.checked,city,topic,new URL(x.source).hostname.replace(/^www\./,'')).changes
}
if(fs.existsSync('leads.csv')&&!db.prepare('SELECT count(*) n FROM leads').get().n){
 const raw=execFileSync(pw,['-NoProfile','-Command',"[Console]::OutputEncoding=[Text.Encoding]::UTF8; ConvertTo-Json -Compress -InputObject @(Import-Csv leads.csv -Delimiter ';')"],{encoding:'utf8'})
 for(const x of JSON.parse(raw))add(x,'','Бухгалтерские услуги')
}
const cities='Москва|Санкт-Петербург|Казань|Самара|Тула|Пермь|Омск|Новосибирск|Екатеринбург|Нижний Новгород|Челябинск|Красноярск|Уфа|Ростов-на-Дону|Краснодар|Воронеж|Волгоград|Саратов|Тюмень|Иркутск|Владивосток|Барнаул|Ярославль|Калининград|Рязань|Тверь|Курск|Пенза|Ижевск|Томск|Хабаровск|Сочи|Киров|Оренбург|Белгород|Астрахань|Ульяновск|Чебоксары|Липецк|Вологда|Подольск|Балашиха|Химки|Набережные Челны|Дзержинск|Ставрополь|Сургут|Курган|Кемерово|Тольятти|Иваново|Тамбов|Брянск|Смоленск|Владимир|Псков|Архангельск|Калуга|Кострома|Саранск|Орёл|Великий Новгород|Новокузнецк|Магнитогорск|Чита|Улан-Удэ|Мурманск|Петрозаводск|Сыктывкар|Волжский|Волжск|Благовещенск|Махачкала|Мытищи|Королёв|Люберцы|Домодедово|Сергиев Посад|Щёлково|Красногорск|Одинцово'.split('|')
const topics='Бухгалтерские услуги|Бухгалтерское сопровождение ИП|Аудиторские фирмы|Оптовая торговля|Магазины стройматериалов|Автозапчасти|Автосервисы|Грузоперевозки|Пекарни|Столовые|Мебельные цеха|Швейное производство|Строительные компании|Складские услуги|Типографии|Клининговые компании|Бухгалтерский аутсорсинг|Расчёт зарплаты|Налоговое консультирование|Кадровый учёт|Восстановление учёта|Бухгалтерия для маркетплейсов|Ведение ООО на ОСНО|Регистрация ИП и ООО|Производство упаковки|Металлообработка|Производство окон|Продажа спецодежды|Оптовые базы продуктов|Поставщики сантехники|Магазины электротоваров|Медицинские центры|Стоматологии|Управляющие компании ЖКХ|Транспортные компании|Курьерские службы|Прокат спецтехники|Поставщики оборудования|Полиграфия|Фермерские хозяйства|Сети кофеен|Кондитерские цеха|Мясопереработка|Зоомагазины|Строительные бригады|Частные детские сады'.split('|')
const angles=['контакты Telegram бухгалтерия','официальный сайт бухгалтер телефон','написать в Telegram отдел бухгалтерии','"1С" бухгалтер контакты','"главный бухгалтер" контакты','"бухгалтерия" реквизиты ООО','"t.me" контакты','документооборот бухгалтер ЭДО','первичные документы бухгалтерия телефон','сверка взаиморасчетов бухгалтерия','бухгалтерия WhatsApp Telegram','контакты ИП бухгалтер','бухгалтерия график работы','"1С:Бухгалтерия" ООО','"отдел бухгалтерии" телефон','связаться с бухгалтером Telegram','аутсорсинг учёта Telegram','карточка предприятия бухгалтерия','контакты бухгалтерия site:2gis.ru','контакты бухгалтерия site:yandex.ru/maps','бухгалтерия контакты site:clients.site','бухгалтерия контакты site:taplink.cc']
const stages=['Не опрошен','Черновик','Написал','Есть задача','Нет задачи','Связаться позже','Не писать']
db.exec("CREATE TABLE IF NOT EXISTS surveys(id INTEGER PRIMARY KEY,lead INTEGER,stage TEXT,draft TEXT,reply TEXT,created TEXT); CREATE INDEX IF NOT EXISTS bylead ON surveys(lead,id); CREATE TABLE IF NOT EXISTS searches(city,topic,n DEFAULT 0,PRIMARY KEY(city,topic))")
let cfg=JSON.parse(db.prepare('SELECT json FROM config WHERE id=1').get()?.json||'null')||{cities:['Казань','Самара','Тула'],topics:[topics[0]],on:false,i:0,checked:0,until:0}
function save(){db.prepare('INSERT OR REPLACE INTO config VALUES(1,?)').run(JSON.stringify(cfg))}
let next=Date.now(),worker=null,status='Выберите города и направления',current='',failures=0
function pause(message){cfg.on=false;status=message;save();worker?.kill()}
db.exec("CREATE TABLE IF NOT EXISTS limits(domain TEXT PRIMARY KEY,until INTEGER)")
cfg.on=false;cfg.manual=true;save();next=Math.max(cfg.until||0,cfg.cool||0)
function finish(){cfg.on=false;status='Готово · новых контактов '+cfg.gained+' · проверок '+(cfg.checked-cfg.before);save()}
function tick(){
 if(cfg.on&&cfg.until>Date.now()){status='Один проход в очереди';next=cfg.until;return}
 if(!cfg.on||worker||Date.now()<next||Date.now()<cfg.until)return
 if(cfg.left<=0){finish();return}
 next=Date.now()+30000;cfg.cool=next;cfg.left--
 const pairs=cfg.topics.flatMap(t=>cfg.cities.map(c=>[c,t]))
 const [city,topic]=pairs[cfg.i%pairs.length]
 const blocked=new Set(db.prepare('SELECT domain FROM limits WHERE until>?').all(Date.now()).map(x=>x.domain))
 const batch=db.prepare('SELECT url FROM queue WHERE city=? AND topic=? AND stamp<? ORDER BY stamp,rowid').all(city,topic,Date.now()-86400000).map(r=>r.url).filter(u=>!blocked.has(new URL(u).hostname)).slice(0,3)
 const turn=db.prepare('SELECT n FROM searches WHERE city=? AND topic=?').get(city,topic)?.n||0
 let engine=(turn+Math.floor(turn/angles.length))%2
 if(!batch.length){
 const hosts=['html.duckduckgo.com','www.bing.com']
 if(blocked.has(hosts[engine]))engine=1-engine
 if(blocked.has(hosts[engine])){cfg.i++;save();status='Ожидаем доступ к поисковикам';return}
 }else if(blocked.has('t.me')){cfg.i++;save();status='Проверка Telegram на паузе';return}
 const angle=angles[turn%angles.length]
 if(!batch.length)db.prepare('INSERT INTO searches VALUES(?,?,1) ON CONFLICT(city,topic) DO UPDATE SET n=n+1').run(city,topic)
 cfg.i++;save()
 current=city+' · '+topic
 status=batch.length?'Проверяем сайты':(engine?'Bing':'DuckDuckGo')+' · '+angle
 const payload=batch.length?{urls:batch}:{query:topic+' '+city+' '+angle,engine}
 let limited="",added=0,found=0,errors=0,buffer=''
 const p=worker=spawn(pw,['-NoProfile','-File','worker.ps1',Buffer.from(JSON.stringify(payload)).toString('base64')],{windowsHide:true})
 p.stdout.setEncoding('utf8')
 p.stdout.on('data',s=>{
 buffer+=s;const lines=buffer.split('\n');buffer=lines.pop()
 for(const line of lines){if(!cfg.on||!line.trim())continue
 try{
 const x=JSON.parse(line)
 if(x.stop){limited=x.domain||'unknown';db.prepare('INSERT OR REPLACE INTO limits VALUES(?,?)').run(limited,Date.now()+3600000);return}
 if(x.error)errors++
 if(x.url&&/^https:\/\/[a-z0-9.-]+\.(ru|xn--p1ai|com|pro|su|site|online|cc|net|org|biz|info|company|expert|moscow|рф)\//i.test(x.url)&&x.url.length<1200&&!/yandex\.ru\/(?!maps)|bing\.com|duckduckgo|youtube|zoon\.|2gis\.ru\/(?!.*firm)|hh\.ru|avito|vk\.com|sprav|mail\.ru|wikipedia|otzovik|profi\.ru|\.pdf/i.test(x.url))
 found+=db.prepare('INSERT OR IGNORE INTO queue(url,city,topic) VALUES(?,?,?)').run(x.url,city,topic).changes
 if(x.phone)added+=add(x,city,topic)
 if(x.done||x.failed){db.prepare('UPDATE queue SET stamp=? WHERE url=?').run(Date.now(),x.done||x.failed);cfg.checked++;if(x.failed)errors++;save()}
 }catch{errors++}
 }
 })
 p.on('error',()=>pause('Не удалось запустить PowerShell'))
 p.on('close',code=>{worker=null;if(!cfg.on)return
 if(!batch.length&&found>0&&!limited&&!cfg.retry){cfg.i--;cfg.left++;cfg.retry=true}else{cfg.retry=false}
 cfg.gained+=added;save()
 if(!cfg.left){finish();if(limited)status+=' · пауза для '+limited;return}
 if(limited){status='На час приостановлен только '+limited;return}
 status=(batch.length?'Новых контактов: '+added:'Новых сайтов в очереди: '+found)+(errors||code?' · ошибки сети или обработки':'')
 failures=code||errors>=Math.max(1,batch.length)?failures+1:0
 if(failures>=3)pause('Три неудачные проверки подряд. Проверьте подключение и запустите снова.')
 })
}
setInterval(tick,1000)
const port=Number(process.env.RADAR_TEST_PORT)||18761,host='127.0.0.1:'+port
const extra=require('./modules.cjs')(db,pw,host)
function cityStats(){return cfg.cities.map(city=>({city,...db.prepare('SELECT count(*) total,count(case when stamp>0 then 1 end) checked FROM queue WHERE city=?').get(city),found:db.prepare('SELECT count(*) n FROM leads WHERE city=?').get(city).n}))}
const server=http.createServer(async(req,res)=>{
 const send=(data,type='text/plain',code=200)=>{res.writeHead(code,{'Content-Type':type+'; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(data)}
 try{
 if(req.headers.host!==host)return send('403','text/plain',403)
 res.setHeader('X-Frame-Options','DENY')
 res.setHeader('Referrer-Policy','no-referrer')
 if(await extra(req,send))return
 if(req.url==='/')return send(fs.readFileSync('index.html'),'text/html')
 if(req.url==='/bootstrap.min.css')return send(fs.readFileSync('bootstrap.min.css'),'text/css')
 if(req.url==='/run'&&req.headers.origin==='http://'+host&&req.method==='POST'&&req.headers['x-radar']==='1'){
 let body='';req.setEncoding('utf8');for await(const s of req){body+=s;if(body.length>8000)throw Error()}
 const v=JSON.parse(body)
 if(!v.on){cfg.manual=true;pause('Сбор остановлен');return send('OK')}
 if(worker||cfg.on)return send('Один проход уже выполняется')

 cfg.manual=true

 for(const k of ['cities','topics'])if(!Array.isArray(v[k])||!v[k].length||v[k].length>100||v[k].some(x=>typeof x!=='string'||!x.trim()||x.length>70))return send('Выберите город и сферу')
 
 Object.assign(cfg,{cities:v.cities,topics:v.topics,on:true,retry:false,left:v.cities.length*v.topics.length,total:v.cities.length*v.topics.length,gained:0,before:cfg.checked,i:0});failures=0;status=Date.now()<next?'Один проход в очереди':'Запускаем сбор';save();tick();return send('OK')
 }
 if(req.url==='/survey'&&req.method==='POST'&&req.headers['x-radar']==='1'){
 let body='';req.setEncoding('utf8');for await(const s of req){body+=s;if(body.length>24000)throw Error()}
 const v=JSON.parse(body)
 if(!Number.isInteger(v.id)||!stages.includes(v.stage)||typeof v.draft!=='string'||typeof v.reply!=='string'||v.draft.length>1200||v.reply.length>3000||!db.prepare('SELECT 1 FROM leads WHERE id=?').get(v.id))return send('Некорректная запись','text/plain',400)
 db.prepare('INSERT INTO surveys(lead,stage,draft,reply,created) VALUES(?,?,?,?,?)').run(v.id,v.stage,v.draft,v.reply,new Date().toISOString())
 return send('OK')
 }
 if(req.url.startsWith('/history/'))return send(JSON.stringify(db.prepare('SELECT * FROM surveys WHERE lead=? ORDER BY id DESC').all(Number(req.url.slice(9)))),'application/json')
 const rows=db.prepare("SELECT l.*,coalesce(s.stage,'Не опрошен') stage,s.draft,s.reply FROM leads l LEFT JOIN surveys s ON s.id=(SELECT max(id) FROM surveys WHERE lead=l.id) ORDER BY l.id DESC").all()
 if(req.url==='/data')return send(JSON.stringify({rows,cfg,cities,topics,stages,angles,byCity:cityStats(),upcoming:cfg.cities[cfg.i%cfg.cities.length],queued:db.prepare("SELECT count(*) n FROM queue WHERE stamp=0").get().n,status,current,next,busy:!!worker,now:Date.now()}),'application/json')
 if(req.url==='/csv'){
 res.setHeader('Content-Disposition','attachment; filename=contacts.csv')
 const quote=x=>'"'+String(x).replace(/^[\s]*[=@+\-]/,"'$&").replaceAll('"','""')+'"'
 return send('\uFEFFОрганизация;Телефон;Telegram;Профиль;Источник;Дата;Город поиска;Сфера поиска;Опрос;Вопрос;Ответ\r\n'+rows.map(x=>[x.name,x.phone,x.tg,x.profile,x.source,x.checked,x.city,x.topic,x.stage,x.draft||'',x.reply||''].map(quote).join(';')).join('\r\n'),'text/csv')
 }
 send('404','text/plain',404)
 }catch(e){console.error(e.message);send('Ошибка обработки','text/plain',500)}
})
server.on('error',e=>{console.error(e.message);process.exit(1)})
server.listen(port,'127.0.0.1',()=>{console.log('http://'+host+'   Для остановки закройте окно.');tick()})

