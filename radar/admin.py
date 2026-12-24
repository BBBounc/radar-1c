from datetime import datetime
from django.contrib import admin
from .models import Lead, Survey, Order, Queue

admin.site.site_header = 'Радар 1С'
admin.site.site_title = 'Радар'
admin.site.index_title = 'Управление данными'

@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ('name','city','phone','tg','checked')
    search_fields = ('name','phone','tg','profile')
    list_filter = ('city','topic')
    ordering = ('-id',)

@admin.register(Survey)
class SurveyAdmin(admin.ModelAdmin):
    list_display = ('lead','stage','created')
    list_filter = ('stage',)
    search_fields = ('lead__name','draft','reply')
    ordering = ('-id',)
    autocomplete_fields = ('lead',)

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('title','kind','price','src','published')
    ordering = ('-posted',)
    list_filter = ('kind','src')
    search_fields = ('title','description')
    readonly_fields = ('published',)
    exclude = ('posted',)

    def has_add_permission(self,request):
        return False

    @admin.display(description='Публикация',ordering='posted')
    def published(self,obj):
        return datetime.fromtimestamp(obj.posted/1000).strftime('%d.%m.%Y %H:%M')

@admin.register(Queue)
class QueueAdmin(admin.ModelAdmin):
    list_display = ('url','city','topic','checked')
    list_filter = ('city','topic')
    search_fields = ('url','city','topic')
    readonly_fields = ('stamp',)

    @admin.display(description='Проверено',ordering='stamp')
    def checked(self,obj):
        return datetime.fromtimestamp(obj.stamp/1000).strftime('%d.%m.%Y %H:%M') if obj.stamp else 'В очереди'
