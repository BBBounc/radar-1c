from django.urls import path
from django.contrib import admin
from radar import views

urlpatterns=[
    path('admin/',admin.site.urls),
    path('',views.page,{'template':'index.html'}),
    path('jobs',views.page,{'template':'jobs.html'}),
    path('telegram',views.page,{'template':'telegram.html'}),
    path('history/<int:lead>',views.history),
    path('data',views.data),
    path('orders',views.orders),
    path('csv',views.export),
    path('orders.csv',views.export,{'jobs':True}),
]
urlpatterns += [path(name,views.action,{'operation':name}) for name in ['run','survey','rescan']]
urlpatterns += [path(name,views.asset,{'file':name}) for name in ['bootstrap.min.css','style.css','radar.js','design.css']]
