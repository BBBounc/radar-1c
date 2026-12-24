function showCities(d){
 $('upcoming').textContent=d.cfg.on?'Следующий город · '+d.upcoming:'На паузе'
 $('byCity').replaceChildren()
 for(const x of d.byCity){const a=document.createElement('div');a.className='p-2 border rounded-3 flex-grow-1';if(d.current.startsWith(x.city+' ·')&&d.cfg.on)a.style.background='#f0efff'
 const t=document.createElement('b'),m=document.createElement('small');t.textContent=x.city;m.textContent=x.checked+' / '+x.total+' · контактов '+x.found;m.className='d-block';a.append(t,m);$('byCity').append(a)}
}
document.body.insertAdjacentHTML('beforeend',`<dialog class="box p-4" style="width:min(550px,96vw);max-height:92vh" id="tg">
<div class="d-flex justify-content-between align-items-center mb-3"><h2 id="tgtitle">Telegram</h2><button class="btn-close" aria-label="Закрыть" onclick="$('tg').close()"></button></div>
<div id="tgstatus" class="mb-2"></div>
<section id="login"><p>Получите свои ключи в <a href="https://my.telegram.org/apps" target="_blank" rel="noreferrer">API development tools</a>. Вход действует до остановки сервера. Не передавайте ключи другим людям.</p>
<input autocomplete="off" class="form-control mb-2" placeholder="API ID" id="api"><input autocomplete="off" type="password" class="form-control mb-2" placeholder="API Hash" id="hash">
<button id="connect" class="btn btn-primary">Показать QR-код</button></section>
<section id="qrzone" hidden>В Telegram на телефоне откройте «Настройки → Устройства → Подключить устройство».<img id="qrimg" class="d-block mx-auto" width="246" height="246"></section>
<section id="twofa" hidden><input type="password" autocomplete="off" class="form-control" id="cloud" placeholder="Облачный пароль Telegram"><button class="btn btn-primary mt-2" id="unlock">Подтвердить</button></section>
<section id="chatpane" hidden><div id="thread" class="p-2 rounded bg-light mb-2" style="max-height:41vh;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere"></div>
<textarea maxlength="3000" rows="3" class="form-control" id="out" placeholder="Ваше сообщение"></textarea>
<div class="my-2"><button class="btn btn-primary" id="deliver">Отправить</button> <button class="btn btn-light" id="poll">Обновить</button></div><small>Последние 35 сообщений · автоматическое обновление каждые 15 секунд</small></section>
<div id="tgerror" role="alert" class="text-danger my-2"></div><button hidden id="disconnect" class="btn btn-light">Выйти из Telegram</button></dialog>`)
const standalone=location.pathname==='/telegram'
if(standalone){
 const root=$('mount')
 for(const id of ['tgstatus','login','qrzone','twofa','tgerror','disconnect'])root.append($(id))
 $('login').prepend($('intro'))
 $('login').querySelector('p:not(#intro)')?.remove()
 $('api').before(Object.assign(document.createElement('label'),{textContent:'API ID',htmlFor:'api'}))
 $('hash').before(Object.assign(document.createElement('label'),{textContent:'API Hash',htmlFor:'hash'}))
 $('api').placeholder='Числовой идентификатор'
 $('hash').placeholder='Секретный ключ приложения'
 $('tgstatus').className='mb-3 fw-semibold'
}
let person=null,session='',reading=false,writing=false,prev='',busyAuth=false
async function rpc(action,fields={}){
 const r=await fetch('/telegram',{method:'POST',headers:{'X-Radar':'1'},body:JSON.stringify({action,...fields})})
 if(!r.ok)throw Error('Нет связи с локальным сервером')
 return r.json()
}
async function auth(action='status',fields={}){
 if(busyAuth)return
 busyAuth=true
 try{
 const v=await rpc(action,fields)
 if(!v.state){$('tgerror').textContent=v.error;return}
 const s=v.state
 $('tgstatus').textContent=({off:'Вход по QR-коду',connecting:'Подключение…',ready:'Вы вошли · '+v.user,expired:'QR-код устарел. Завершите вход и получите новый код.',qr:'Подтвердите вход',password:'Двухэтапная проверка',error:'Не удалось войти',closing:'Выход…'})[s]
 if(standalone){$('done').hidden=s!=='ready';$('tgerror').textContent=v.error||''}else if(s!=='ready'){$('tg').close();location.href='/telegram';return}
 $('login').hidden=s!=='off';$('qrzone').hidden=s!=='qr';$('twofa').hidden=s!=='password'
 $('disconnect').hidden=['off','closing'].includes(s)
 $('disconnect').textContent=s==='ready'?'Выйти из Telegram':'Завершить вход'
 if(s==='qr')$('qrimg').src='data:image/svg+xml;base64,'+v.image;else $('qrimg').removeAttribute('src')
 $('chatpane').hidden=s!=='ready'||!person
 if(v.error)$('tgerror').textContent=v.error
 if(s==='ready'&&person&&session!=='ready')readDm()
 session=s
 }catch(e){$('tgerror').textContent=e.message}finally{busyAuth=false}
}
function openDm(x){
 person=x;prev='';session='';$('thread').replaceChildren();$('out').value='';$('tgerror').textContent='';$('chatpane').hidden=true
 $('tgtitle').textContent=x?'@'+x.tg.split('/').pop():'Telegram'
 $('login').hidden=true;$('deliver').disabled=x?.stage==='Не писать'||writing
 $('tg').showModal();auth()
}
async function readDm(){
 if(!person||reading||!$('tg').open)return
 const x=person;reading=true
 try{
 const v=await rpc('read',{id:x.id})
 if(person!==x)return
 if(v.error){$('tgerror').textContent=v.error;return}
 const k=JSON.stringify(v.messages);if(k===prev)return;prev=k
 const box=$('thread');box.textContent=v.messages.length?'':'История пока пуста'
 for(const m of v.messages){const el=document.createElement('div');el.className='p-2 rounded-3 mb-2 '+(m.out?'ms-4 bg-primary-subtle':'me-4 bg-white');const t=document.createElement('small');t.textContent=(m.out?'Вы':'Ответ')+' · '+new Date(m.time).toLocaleString('ru');t.className='d-block';el.append(t,m.text);box.append(el)}
 box.scrollTop=box.scrollHeight
 }catch(e){$('tgerror').textContent=e.message}finally{reading=false}
}
if(standalone)auth()
$('connect').onclick=()=>{auth('login',{apiId:$('api').value.trim(),hash:$('hash').value.trim()});$('hash').value=''}
$('unlock').onclick=()=>{auth('password',{password:$('cloud').value});$('cloud').value=''}
$('disconnect').onclick=()=>{auth('logout');$('thread').replaceChildren();$('out').value='';$('tgerror').textContent=''}
$('poll').onclick=readDm
$('deliver').onclick=async()=>{
 const x=person,text=$('out').value.trim();if(!x||!text||writing||!confirm('Отправить сообщение '+x.tg+'?'))return
 writing=true;$('deliver').disabled=true
 try{const v=await rpc('send',{id:x.id,text});if(x!==person)return
 if(!v.sent){$('tgerror').textContent=v.error;return}
 $('tgerror').textContent='';$('out').value='';await readDm()
 }catch{$('tgerror').textContent='Проверьте историю перед повтором'}finally{writing=false;$('deliver').disabled=person?.stage==='Не писать'}
}
$('tg').onclose=()=>{person=null;prev='';$('thread').replaceChildren();for(const id of ['out','cloud','hash','api'])$(id).value='';$('qrimg').removeAttribute('src')}
setInterval(()=>{if(standalone&&session!=='ready'&&session!=='off'&&!document.hidden)auth()},1700)
setInterval(()=>{if(session==='ready'&&!document.hidden&&$('tg').open&&!$('tgerror').textContent)readDm()},15000)
