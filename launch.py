import os
import sys
import socket
import webbrowser
import threading
from pathlib import Path

root=Path(__file__).resolve().parent
os.chdir(root)
sys.path.insert(0,str(root/'web_lib'))
os.environ['DJANGO_SETTINGS_MODULE']='config.settings'

from django.core.wsgi import get_wsgi_application
from waitress import create_server
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.management import call_command

def main():
    port=int(os.environ.get('RADAR_TEST_PORT','18761'))
    address=f'http://127.0.0.1:{port}/'
    with socket.socket() as sock:
        if sock.connect_ex(('127.0.0.1',port))==0:
            print('Порт занят. Проверьте уже открытое окно Радара.')
            webbrowser.open(address)
            return
    application=get_wsgi_application()
    from radar.storage import initialize
    initialize()
    call_command('migrate',interactive=False,verbosity=0)
    from radar import search,services
    server=create_server(StaticFilesHandler(application),host='127.0.0.1',port=port,threads=8)
    print('Радар 1С · Django',address,flush=True)
    print('Для остановки нажмите Ctrl+C',flush=True)
    if not os.environ.get('RADAR_TEST_PORT'):
        threading.Timer(.4,webbrowser.open,args=[address]).start()
    try:
        server.run()
    finally:
        if search.running:
            search.start({'on':False})
        if services.telegram.process:
            services.telegram.process.terminate()
        server.close()

if __name__=='__main__':
    main()
