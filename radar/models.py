from django.db import models
from .options import stages


class Lead(models.Model):
    name = models.TextField('Организация')
    phone = models.CharField('Телефон', max_length=25, unique=True)
    tg = models.URLField('Telegram', unique=True)
    source = models.URLField('Источник', max_length=1200)
    profile = models.TextField('Профиль', blank=True)
    checked = models.TextField('Дата проверки', blank=True)
    city = models.TextField('Город поиска', blank=True)
    topic = models.TextField('Направление', blank=True)
    host = models.TextField('Домен', unique=True)

    def __str__(self):
        return self.name

    class Meta:
        managed = False
        db_table = 'leads'
        verbose_name = 'организация'
        verbose_name_plural = 'Организации'


class Survey(models.Model):
    lead = models.ForeignKey(Lead, db_column='lead', on_delete=models.CASCADE, verbose_name='Организация')
    stage = models.CharField('Статус', choices=[(v,v) for v in stages], max_length=60)
    draft = models.TextField('Вопрос', blank=True)
    reply = models.TextField('Ответ', blank=True)
    created = models.TextField('Дата')

    class Meta:
        managed = False
        db_table = 'surveys'
        verbose_name = 'опрос'
        verbose_name_plural = 'Опросы'


class Order(models.Model):
    url = models.URLField('Ссылка',primary_key=True,max_length=2000)
    title = models.TextField('Название')
    description = models.TextField('Описание',blank=True)
    posted = models.BigIntegerField('Время публикации')
    price = models.TextField('Стоимость',blank=True)
    kind = models.TextField('Категория')
    src = models.TextField('Источник')

    def __str__(self):
        return self.title

    class Meta:
        managed = False
        db_table = 'orders'
        verbose_name = 'заказ'
        verbose_name_plural = 'Заказы 1С'


class Queue(models.Model):
    url = models.URLField('Адрес',primary_key=True,max_length=1200)
    city = models.TextField('Город')
    topic = models.TextField('Направление')
    stamp = models.BigIntegerField('Проверено',default=0)

    class Meta:
        managed = False
        db_table = 'queue'
        verbose_name = 'страница'
        verbose_name_plural = 'Очередь сайтов'
