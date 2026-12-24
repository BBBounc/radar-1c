import csv
import json
from datetime import datetime,timezone
from django.http import HttpResponse,JsonResponse,FileResponse
from django.conf import settings
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST,require_GET
from . import search,services
from .options import cities,topics,stages,angles
from .models import Lead,Survey
from .storage import rows,scalar,now

@ensure_csrf_cookie
def page(request,template):
    if request.method=='POST' and template=='telegram.html':
        return action(request,'telegram')
    return render(request,template)

def asset(request,file):
    return FileResponse((settings.BASE_DIR/'static'/file).open('rb'))

def contacts():
    return rows("""SELECT l.*,coalesce(s.stage,'Не опрошен') stage,s.draft,s.reply FROM leads l
        LEFT JOIN surveys s ON s.id=(SELECT max(id) FROM surveys WHERE lead=l.id) ORDER BY l.id DESC""")

@require_GET
def data(request):
    with search.lock:
        cfg=search.cfg.copy()
        state=search.state.copy()
    stats={x['city']:x for x in rows('SELECT city,count(*) total,sum(stamp>0) checked FROM queue GROUP BY city')}
    leads=contacts()
    counts={}
    for lead in leads:
        city=lead['city']
        counts[city]=counts.get(city,0)+1
    summary=[dict(stats.get(city,dict(city=city,checked=0,total=0)),found=counts.get(city,0)) for city in cfg['cities']]
    return JsonResponse(dict(rows=leads,cfg=cfg,cities=cities,topics=topics,stages=stages,angles=angles,byCity=summary,
        upcoming=cfg['cities'][cfg['i']%len(cfg['cities'])],queued=scalar('SELECT count(*) FROM queue WHERE stamp=0'),now=now(),**state))

def history(request,lead):
    return JsonResponse(rows('SELECT * FROM surveys WHERE lead=%s ORDER BY id DESC',[lead]),safe=False)

@require_POST
def action(request,operation):
    if request.headers.get('X-Radar')!='1' or request.headers.get('Origin')!='http://'+request.get_host():
        return HttpResponse(status=403)
    if operation=='rescan':
        services.rescan()
        return HttpResponse('OK')
    try:
        body=json.loads(request.body)
        if not isinstance(body,dict):
            raise ValueError()
        if operation=='run' and isinstance(body.get('on'),bool):
            return HttpResponse(search.start(body))
        if operation=='telegram':
            return JsonResponse(services.telegram.handle(body))
        if operation=='survey':
            lead=body['id']
            if isinstance(lead,int) and body['stage'] in stages and all(isinstance(body[k],str) and len(body[k])<=n for k,n in [('draft',1200),('reply',3000)]) and Lead.objects.filter(pk=lead).exists():
                Survey.objects.create(lead_id=lead,stage=body['stage'],draft=body['draft'],reply=body['reply'],created=datetime.now(timezone.utc).isoformat())
                return HttpResponse('OK')
    except (ValueError,TypeError,KeyError,AttributeError):
        pass
    return HttpResponse('Некорректные данные',status=400)

def latest():
    stamp=now()
    return rows('SELECT orders.*,publications.postlink FROM orders LEFT JOIN publications USING(url) WHERE posted>%s AND posted<=%s ORDER BY posted DESC',[stamp-86400000,stamp])

def orders(request):
    return JsonResponse(dict(services.scan_state,last=scalar("SELECT until FROM limits WHERE domain='orders-run'"),now=now(),rows=latest(),feeds=rows('SELECT * FROM feeds ORDER BY src')))

def export(request,jobs=False):
    if jobs:
        names='Дата;Задание;Категория;Бюджет;Площадка;Заказ;Публикация;Описание'
        keys='date title kind price src url postlink description'.split()
        items=latest()
        for x in items:
            x['date']=datetime.fromtimestamp(x['posted']/1000).strftime('%d.%m.%Y %H:%M')
    else:
        items=contacts()
        names='Организация;Телефон;Telegram;Профиль;Источник;Дата;Город поиска;Сфера поиска;Опрос;Вопрос;Ответ'
        keys='name phone tg profile source checked city topic stage draft reply'.split()
    response=HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition']='attachment; filename="'+('orders' if jobs else 'contacts')+'.csv"'
    response.write('\ufeff')
    writer=csv.writer(response,delimiter=';',quoting=csv.QUOTE_ALL)
    writer.writerow(names.split(';'))
    for item in items:
        values=[str(item.get(key) or '') for key in keys]
        writer.writerow(["'"+v if v.lstrip().startswith(('=','+','-','@')) else v for v in values])
    return response
