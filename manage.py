import os
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).parent / 'web_lib'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
from django.core.management import execute_from_command_line

if __name__ == '__main__':
    import django
    django.setup()
    from radar.storage import initialize
    initialize()
    execute_from_command_line(sys.argv)

