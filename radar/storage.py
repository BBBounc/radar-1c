import time
from django.db import connection

def now():
    return int(time.time()*1000)

def execute(sql, params=()):
    with connection.cursor() as cursor:
        cursor.execute(sql,params)
        return cursor.rowcount

def rows(sql, params=()):
    with connection.cursor() as cursor:
        cursor.execute(sql,params)
        columns=[x[0] for x in cursor.description]
        return [dict(zip(columns,row)) for row in cursor.fetchall()]

def scalar(sql, params=(), default=0):
    with connection.cursor() as cursor:
        cursor.execute(sql,params)
        row=cursor.fetchone()
        return row[0] if row else default

def initialize():
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.executescript(open('schema.sql',encoding='utf8').read())
