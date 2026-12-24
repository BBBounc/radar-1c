import base64
import json
import re
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
from django.db import connections,transaction
from .options import angles,topics
from .storage import execute,scalar,rows,now

DAY=86400000
INTERVAL=5000
POWERSHELL=shutil.which('pwsh') or str(__import__('pathlib').Path(sys.executable).parent.parent/'native/powershell/pwsh.exe')
lock=threading.RLock()
children=set()
cancel=threading.Event()
cfg=json.loads(scalar('SELECT json FROM config WHERE id=1',default='null')) or dict(cities=['Казань','Самара','Тула'],topics=[topics[0]],checked=0,i=0)
cfg.update(on=False,manual=True)
state=dict(status='Ручной режим',current='',next=max(cfg.get('until',0),cfg.get('cool',0)),busy=False)
running=False

def save():
    execute('INSERT OR REPLACE INTO config VALUES(1,%s)',[json.dumps(cfg)])

def limits():
    return [r['domain'] for r in rows('SELECT domain FROM limits WHERE until>%s',[now()])]

def block(domain):
    execute('INSERT OR REPLACE INTO limits VALUES(%s,%s)',[domain,now()+3600000])

def call(payload):
    arg=base64.b64encode(json.dumps(payload,ensure_ascii=False).encode()).decode()
    with lock:
        if cancel.is_set():
            return []
        proc=subprocess.Popen([POWERSHELL,'-NoProfile','-File','django_worker.ps1',arg],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        children.add(proc)
    try:
        try:
            output=proc.communicate(timeout=48)[0]
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            return [dict(error='timeout')]
        return [json.loads(line) for line in output.decode('utf-8-sig').splitlines() if line.strip()]
    finally:
        with lock:
            children.discard(proc)

def batch(city,topic):
    blocked=set(limits())
    hosts=set()
    urls=[]
    for row in rows('SELECT url FROM queue WHERE city=%s AND topic=%s AND stamp<%s ORDER BY stamp,rowid',[city,topic,now()-DAY]):
        host=urlparse(row['url']).hostname
        if host in hosts or host in blocked:
            continue
        hosts.add(host)
        urls.append(row['url'])
        if len(urls)==3:
            break
    return urls

def insert_lead(x,city,topic):
    if not re.fullmatch(r'\+7\d{10}',x['phone']) or not re.fullmatch(r'https://t.me/\w+',x['tg']) or not x['source'].startswith('https://'):
        return 0
    return execute('INSERT OR IGNORE INTO leads(name,phone,tg,source,profile,checked,city,topic,host) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)',
        [x['name'],x['phone'],x['tg'],x['source'],x.get('profile',''),x['checked'],city,topic,urlparse(x['source']).hostname.removeprefix('www.')])

def process(events,city,topic):
    errors=0
    with lock,transaction.atomic():
        for item in events:
            if cancel.is_set():
                break
            if item.get('stop'):
                block(item['domain'])
                state['status']='Ограничение на час · '+item['domain']
            if 'error' in item or 'failed' in item:
                errors+=1
            url=item.get('url','')
            if len(url)<1200 and re.match(r'^https://[a-z0-9.-]+\.(ru|xn--p1ai|com|pro|su|site|online|cc|net|org|biz|info|company|expert|moscow|рф)/',url,re.I) and not re.search(r'yandex\.ru/(?!maps)|bing\.com|duckduckgo|youtube|zoon\.|2gis\.ru/(?!.*firm)|hh\.ru|avito|vk\.com|sprav|mail\.ru|wikipedia|otzovik|profi\.ru|\.pdf',url,re.I):
                execute('INSERT OR IGNORE INTO queue(url,city,topic) VALUES(%s,%s,%s)',[url,city,topic])
            if item.get('phone'):
                cfg['gained']+=insert_lead(item,city,topic)
            done=item.get('done') or item.get('failed')
            if done:
                execute('UPDATE queue SET stamp=%s WHERE url=%s',[now(),done])
                cfg['checked']+=1
        save()
    return errors

def run_pairs(pairs):
    global running
    failures=0
    try:
        with ThreadPoolExecutor(3) as pool:
            for index,(city,topic) in enumerate(pairs):
                if cancel.wait(max(0,(state['next']-now())/1000)):
                    return
                with lock:
                    if cancel.is_set():
                        return
                    cfg.update(i=index+1,left=len(pairs)-index-1,cool=now()+INTERVAL)
                    state.update(current=city+' · '+topic,busy=True,next=cfg['cool'],status='Проверяем сайты')
                    save()
                urls=batch(city,topic)
                if not urls:
                    turn=scalar('SELECT n FROM searches WHERE city=%s AND topic=%s',[city,topic])
                    engine=(turn+turn//len(angles))%2
                    hosts=['html.duckduckgo.com','www.bing.com']
                    blocked=limits()
                    if hosts[engine] in blocked:
                        state.update(busy=False,status='Пауза поисковика · '+hosts[engine])
                        continue
                    execute('INSERT INTO searches VALUES(%s,%s,1) ON CONFLICT(city,topic) DO UPDATE SET n=n+1',[city,topic])
                    state['status']='Ищем сайты · '+angles[turn%len(angles)]
                    errors=process(call(dict(query=topic+' '+city+' '+angles[turn%len(angles)],engine=engine)),city,topic)
                    if errors:
                        failures+=1
                    urls=batch(city,topic)
                if urls and not cancel.is_set() and 't.me' not in limits():
                    state['status']='Проверяем сайты'
                    results=pool.map(call,[dict(urls=[u]) for u in urls])
                    errors=sum(process(events,city,topic) for events in results)
                    failures=failures+1 if errors>=len(urls) else 0
                state.update(busy=False,status='Новых контактов · '+str(cfg['gained']))
                if failures>=3:
                    state['status']='Сбор остановлен после трёх ошибок сети'
                    return
        if not cancel.is_set():
            state['status']=f"Готово · новых контактов {cfg['gained']} · проверок {cfg['checked']-cfg['before']}"
    except Exception as exc:
        state['status']='Ошибка сбора · '+type(exc).__name__
    finally:
        with lock:
            cfg['on']=False
            state['busy']=False
            save()
            running=False
        connections.close_all()

def start(data):
    global running
    with lock:
        if not data.get('on'):
            cancel.set()
            for proc in children:
                proc.kill()
            cfg['on']=False
            state['status']='Сбор остановлен'
            save()
            return 'OK'
        if running:
            return 'Сбор уже выполняется'
        for key in ('cities','topics'):
            values=data.get(key)
            if not isinstance(values,list) or not 1<=len(values)<=100 or any(not isinstance(x,str) or not x.strip() or len(x)>70 for x in values):
                return 'Выберите город и сферу'
        pairs=[(c,t) for t in data['topics'] for c in data['cities']]
        cfg.update(cities=data['cities'],topics=data['topics'],on=True,i=0,total=len(pairs),left=len(pairs),before=cfg['checked'],gained=0)
        state.update(status='Один проход в очереди',current='')
        save()
        cancel.clear()
        running=True
        threading.Thread(target=run_pairs,args=(pairs,),daemon=True).start()
        return 'OK'


