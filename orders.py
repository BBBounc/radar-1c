import os,sys,subprocess,re,json,time,concurrent.futures,xml.etree.ElementTree as ET
from datetime import datetime,timezone,timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin,urlparse
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'tg_lib'))
from bs4 import BeautifulSoup
MSK=timezone(timedelta(hours=3))
sources={'FL.ru RSS':'https://www.fl.ru/rss/projects.xml','FL.ru · 1С':'https://www.fl.ru/projects/category/programmirovanie/1c-programmist/','Freelance.ru':'https://freelance.ru/projects/','Freelance.ru · 2':'https://freelance.ru/task?page=2','1Clancer':'https://1clancer.ru/'}
feeds={'1Clancer · канал':'freelance_1c_updates','Инфостарт · канал':'distantwork_ru'}
for label,ch in feeds.items():sources[label]='https://t.me/s/'+ch
sources['Kadrof.ru']='https://www.kadrof.ru/work'
for page in range(3,6):sources['Freelance.ru · '+str(page)]='https://freelance.ru/task?page='+str(page)
for channel in ['freelancehuntprojects','fa_sites','job_developer','FreeVacanciesIT','vakansii_1s_programmist','joboneC','freelancetaverna','digitaltender','esres_1Coutstaff']:
 sources['@'+channel]='https://t.me/s/'+channel
def txt(el):return el.get_text(' ',strip=True) if el else ''
def category(text,special=False):
 t=text.lower().replace('ё','е')
 if not special and not re.search(r'(?<!\w)1[сc](?![а-яa-z0-9])|\bскд\b',t):return
 if re.search('битрикс|bitrix|ваканси|резюме|в штат|полная занятость|full.?time|middle|senior|за месяц|в месяц|предлагаю услуги|закрыт прием|исполнитель выбран|заказ закрыт|проект завершен',t):return
 for kind,rule in [('Печатные формы',r'печатн\w* форм|внешн\w* печат|печат\w* накладн'),('СКД',r'\bскд\b|компоновк\w* данн'),('Отчёты',r'отчет(?!ност)'),('Расширения',r'расширени'),('Обработки',r'обработк|выгрузк|загрузк'),('Доработки',r'доработ|исправ|добавить|поправ|настро|изменить|перенос|обмен|интеграц|ошибк|передел|допис')]:
  if re.search(rule,t):return kind
postlinks={}
def parse(src,h):
 if src=='FL.ru RSS':
  for x in ET.fromstring(h).findall('.//item'):
   try:dt=parsedate_to_datetime(x.findtext('pubDate'))
   except Exception:continue
   yield x.findtext('title'),txt(BeautifulSoup(x.findtext('description') or '','html.parser')),x.findtext('link'),dt,''
  return
 soup=BeautifulSoup(h,'html.parser')
 if src=='Kadrof.ru':
  for x in soup.select('.project-list'):
   a=x.select_one('.project-title a[href]')
   if not a:continue
   try:dt=datetime.strptime(txt(x.select_one('.date')),'%d.%m.%Y в %H:%M').replace(tzinfo=MSK)
   except ValueError:continue
   yield txt(a),txt(x)[:550],urljoin(sources[src],a['href']),dt,txt(x.select_one('.budget'))
 elif src in feeds:
  for x in soup.select('[data-post]'):
   m=x.select_one('.tgme_widget_message_text')
   if not m or not x.select_one('time[datetime]') or x.select_one('.tgme_widget_message_forwarded_from'):continue
   link=next((a['href'] for a in m.select('a[href]') if re.fullmatch(r'https://(?:1clancer\.ru/task/|infostart\.ru/project/#/orders/)\d+/?',a['href'])),None)
   if not link:continue
   parts=[p.strip() for p in m.get_text('\n',strip=True).splitlines() if p.strip() and p.strip()!=link]
   if not parts:continue
   title=parts.pop(0)
   postlinks[link]='https://t.me/'+x['data-post']
   if len(parts)>1 and parts[0].lower().startswith('бюджет') and re.match(r'^\d',parts[1]):parts[:2]=[' '.join(parts[:2])]
   budget=next((p for p in parts if re.match('Бюджет|Оценка стоимости',p,re.I)),'')
   price=re.sub(r'^Бюджет( заказа)?:\s*','',budget)
   if price.startswith('Оценка'):price='По договорённости'
   if price and price[-1].isdigit():price+=' ₽'
   desc=' '.join(p for p in parts if p!=budget)
   yield title,desc,link,datetime.fromisoformat(x.time['datetime']),price
 elif src.startswith('@'):
  for x in soup.select('[data-post]'):
   if x.select_one('.tgme_widget_message_forwarded_from'):continue
   m=x.select_one('.tgme_widget_message_text')
   if not m or not x.select_one('time[datetime]'):continue
   body=m.get_text('\n',strip=True)
   if src not in ('@freelancehuntprojects','@fa_sites') and not re.search('нуж|требу|заказ|задач|ищу|ищем|необходимо|надо|бюджет',body,re.I):continue
   if re.search(r'(?:fl\.ru|1clancer.ru|freelance.ru)/',str(m)):continue
   yield body.splitlines()[0][:130],body,'https://t.me/'+x['data-post'],datetime.fromisoformat(x.time['datetime']),''
 elif src.startswith('Freelance'):
  for x in soup.select('article.task-card'):
   a=x.select_one('a.task-card__title-link')
   d=x.select_one('.task-card__foot-item[title]')
   if not a or not d:continue
   try:dt=datetime.strptime(d['title'],'%d.%m.%Y %H:%M').replace(tzinfo=MSK)
   except ValueError:continue
   yield txt(a),txt(x.select_one('.task-card__desc')),urljoin(sources[src],a['href']),dt,txt(x.select_one('.task-card__budget'))
 elif src=='FL.ru · 1С':
  for x in soup.select('div[id^=project-item]'):
   a=x.select_one('a[id^=prj_name_]')
   if not a:continue
   d=next((txt(e) for e in x.select('span.text-gray-opacity-4') if re.fullmatch(r'(\d+ [а-я]+|сегодня|вчера), \d\d?:\d\d',txt(e),re.I)),None)
   if not d:continue
   date,clock=d.lower().split(', ');now=datetime.now(MSK)
   if date in ('сегодня','вчера'):date=now-timedelta(days=int(date=='вчера'))
   else:
    day,month=date.split()
    month='января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split().index(month)+1
    date=now.replace(year=now.year-int(month>now.month),month=month,day=int(day))
   hr,mi=map(int,clock.split(':'))
   yield txt(a),txt(x)[:950],urljoin(sources[src],a['href']),date.replace(hour=hr,minute=mi,second=0,microsecond=0),''
 elif src=='1Clancer':
  for x in soup.select('a[href*="/task/"]'):
   parent=x.find_parent(['article','tr','li'])
   if not parent:continue
   m=re.search(r'(?:опубликован\w*|создан\w*|размещен\w*)\s*:?\s*(\d\d\.\d\d\.\d{4})\s+(?:в )?(\d\d:\d\d)',txt(parent),re.I)
   if m:yield txt(x),txt(parent),urljoin(sources[src],x['href']),datetime.strptime(' '.join(m.groups()),'%d.%m.%Y %H:%M').replace(tzinfo=MSK),''
def collect(src):
 result=dict(src=src,items=[],seen=0)
 try:
  ps="[Console]::OutputEncoding=[Text.Encoding]::UTF8;$ErrorActionPreference='Stop';[Console]::Write([string](Invoke-WebRequest -TimeoutSec 14 -Uri '"+sources[src]+"').Content)"
  p=subprocess.run([sys.argv[1],'-NoProfile','-Command',ps],capture_output=True,timeout=22,creationflags=subprocess.CREATE_NO_WINDOW)
  if p.returncode:
   if re.search(rb'\b(403|429)\b',p.stderr):result.update(error='Сервис ограничил запросы',limited=True);return result
   raise OSError()
  h=p.stdout.decode('utf-8-sig')
  if re.search(r'<title>[^<]*(?:captcha|just a moment|проверка браузера)|anomaly-modal__title',h,re.I):result.update(error='Проверка доступа',limited=True);return result
  for title,desc,url,dt,price in parse(src,h):
   if not dt.tzinfo or not title or not url or urlparse(url).hostname not in ['www.fl.ru','fl.ru','freelance.ru','www.freelance.ru','1clancer.ru','www.1clancer.ru','t.me','infostart.ru','www.kadrof.ru'] or not url.startswith('https://'):continue
   result['seen']+=1
   age=time.time()-dt.timestamp()
   kind=category(title+' '+desc,src in feeds or src in ('FL.ru · 1С','1Clancer'))
   if src in feeds and not kind and re.search('эмисси|перенс|перевести|разработать|создать|реализовать|сделать',title,re.I) and not re.search('ваканси|битрикс|резюме|в штат',title,re.I):kind='Доработки'
   if src=='@vakansii_1s_programmist' and not re.search('разов|проектн|сдельн',desc,re.I):continue
   if re.search(r'обучени[еяю]|обучить|провести курс|поиск работы',title,re.I):continue
   if re.search(r'задача закрыта|исполнитель найден|уже не актуально|набор закрыт|заказ выполнен|заявки не принимаются',title+' '+desc,re.I):continue
   if 0<=age<86400 and kind:result['items'].append(dict(title=title[:250],description=desc[:1100],url=url,posted=int(dt.timestamp()*1000),price=price[:100],kind=kind,postlink=postlinks.get(url,"")))
  if not result['seen']:result['error']='Нет проверяемых дат'
 except Exception:result['error']='Нет прямого соединения' if src=='1Clancer' else 'Источник недоступен или формат изменился'
 return result
def group(names):
 for idx,src in enumerate(names):
  if idx:time.sleep(4)
  result=collect(src)
  result['domain']=urlparse(sources[src]).hostname
  print(json.dumps(result),flush=True)
  if result.get('limited'):break
if __name__=='__main__':
 groups={}
 blocked=sys.argv[2:]
 for src in sorted(sources,key=lambda x:x not in feeds):
  domain=urlparse(sources[src]).hostname
  if domain not in blocked:groups.setdefault(domain,[]).append(src)
 with concurrent.futures.ThreadPoolExecutor(3) as pool:
  list(pool.map(group,groups.values()))


