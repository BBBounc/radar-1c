import json
import re
import sys
import time
import subprocess
import threading
import queue
from django.db import connections,transaction
from .search import block,limits,POWERSHELL
from .storage import execute,scalar,now

scan_lock=threading.Lock()
scan_state=dict(busy=False,issue='')

def collect_orders():
    try:
        args=[sys.executable,'-B','orders.py',POWERSHELL,*limits()]
        with subprocess.Popen(args,stdout=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW) as child:
            for line in child.stdout:
                feed=json.loads(line)
                with transaction.atomic():
                    if feed.get('limited'):
                        block(feed['domain'])
                    execute('INSERT OR REPLACE INTO feeds VALUES(%s,%s,%s,%s)',[feed['src'],now(),feed['seen'],feed.get('error','')])
                    for item in feed['items']:
                        if not now()-86400000<item['posted']<=now() or not item['url'].startswith('https://'):
                            continue
                        if re.fullmatch(r'https://t.me/\w+/\d+',item.get('postlink','')):
                            execute('INSERT OR REPLACE INTO publications VALUES(%s,%s)',[item['url'],item['postlink']])
                        execute('INSERT OR IGNORE INTO orders VALUES(%s,%s,%s,%s,%s,%s,%s)',
                            [item['url'],item['title'],item['description'],item['posted'],item['price'],item['kind'],feed['src']])
            if child.wait():
                raise RuntimeError()
    except Exception as exc:
        scan_state['issue']='Ошибка поиска заказов · '+type(exc).__name__
    finally:
        scan_state['busy']=False
        connections.close_all()

def rescan():
    with scan_lock:
        stamp=now()
        if scan_state['busy'] or stamp-scalar("SELECT until FROM limits WHERE domain='orders-run'")<300000:
            return
        execute("INSERT OR REPLACE INTO limits VALUES('orders-run',%s)",[stamp])
        execute('DELETE FROM orders WHERE posted<=%s OR posted>%s',[stamp-86400000,stamp])
        scan_state.update(busy=True,issue='')
        threading.Thread(target=collect_orders,daemon=True).start()

class Telegram:
    def __init__(self):
        self.lock=threading.Lock()
        self.process=None
        self.state={'state':'off'}
        self.pending={}
        self.counter=0
        self.last_sent=0

    def listen(self,child):
        try:
            for line in child.stdout:
                value=json.loads(line)
                with self.lock:
                    if 'request' in value:
                        dst=self.pending.get(value['request'])
                        if dst:
                            dst.put(value)
                    elif 'state' in value:
                        self.state=value
        finally:
            code=child.wait()
            with self.lock:
                self.process=None
                self.state={'state':'error','error':'Ошибка клиента Telegram'} if code else {'state':'off'}
                for dst in self.pending.values():
                    dst.put({'error':'Подключение завершено'})

    def handle(self,d):
        action=d.get('action')
        with self.lock:
            if action=='status':
                return self.state
            if action=='login':
                if self.process or not re.fullmatch(r'\d{3,12}',str(d.get('apiId'))) or not re.fullmatch('[a-fA-F0-9]{32}',str(d.get('hash'))):
                    return {'error':'Проверьте API ID и API Hash или завершите предыдущий вход'}
                self.process=subprocess.Popen([sys.executable,'-B','telegram_local.py'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
                threading.Thread(target=self.listen,args=(self.process,),daemon=True).start()
                self.state={'state':'connecting'}
                payload=dict(action=action,apiId=d['apiId'],hash=d['hash'])
            elif not self.process:
                return {'state':'off'} if action=='logout' else {'error':'Нет подключения'}
            elif action=='logout':
                self.state={'state':'closing'}
                payload=dict(action=action)
            elif action=='password' and self.state['state']=='password':
                self.state={'state':'connecting'}
                payload=dict(action=action,password=d.get('password',''))
            elif action in ('read','send') and self.state['state']=='ready':
                lead=d.get('id')
                tg=scalar('SELECT tg FROM leads WHERE id=%s',[lead],'')
                if not re.fullmatch(r'https://t\.me/\w+',tg,re.I):
                    return {'error':'Контакт недоступен'}
                if action=='send':
                    if scalar('SELECT stage FROM surveys WHERE lead=%s ORDER BY id DESC LIMIT 1',[lead])=='Не писать':
                        return {'error':'Установлен запрет на сообщения'}
                    if not d.get('text','').strip() or len(d['text'])>3000:
                        return {'error':'Введите до 3000 символов'}
                    if time.monotonic()-self.last_sent<5:
                        return {'error':'Подождите несколько секунд'}
                    self.last_sent=time.monotonic()
                self.counter+=1
                request_id=self.counter
                dst=self.pending[request_id]=queue.Queue()
                payload=dict(action=action,username=tg.split('/')[-1],text=d.get('text'),request=request_id)
            else:
                return {'error':'Требуется вход'}
            self.process.stdin.write((json.dumps(payload)+'\n').encode())
            self.process.stdin.flush()
            if action not in ('read','send'):
                return self.state
        try:
            return dst.get(timeout=30)
        except queue.Empty:
            return {'error':'Проверьте чат перед повтором'}
        finally:
            with self.lock:
                self.pending.pop(request_id,None)

telegram=Telegram()
