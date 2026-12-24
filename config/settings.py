from pathlib import Path
import secrets

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = secrets.token_urlsafe(48)
DEBUG = False
ALLOWED_HOSTS = ['127.0.0.1']
ROOT_URLCONF = 'config.urls'
INSTALLED_APPS = ['radar']
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3',
                         'NAME': BASE_DIR / 'radar.sqlite', 'OPTIONS': {'timeout': 10}}}
TEMPLATES = [dict(BACKEND='django.template.backends.django.DjangoTemplates',
                  DIRS=[BASE_DIR / 'templates'])]
LANGUAGE_CODE = 'ru'
TIME_ZONE = 'Europe/Moscow'
DATA_UPLOAD_MAX_MEMORY_SIZE = 32000
SECURE_REFERRER_POLICY = 'no-referrer'
INSTALLED_APPS += ['django.contrib.admin','django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.messages','django.contrib.staticfiles']
MIDDLEWARE[1:1]=['django.contrib.sessions.middleware.SessionMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.contrib.messages.middleware.MessageMiddleware']
TEMPLATES[0]['OPTIONS']={'context_processors':['django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages']}
STATIC_URL='/static/'
SESSION_COOKIE_NAME='radar_session'
CSRF_COOKIE_NAME='radar_csrf'
TEMPLATES[0]['APP_DIRS']=True
TEMPLATES[0]['OPTIONS']['context_processors'].append('django.template.context_processors.request')
LOGGING={'version':1,'disable_existing_loggers':False,'handlers':{'console':{'class':'logging.StreamHandler'}},'loggers':{'django.security.csrf':{'handlers':['console'],'level':'WARNING','propagate':False}}}
SECURE_REFERRER_POLICY='same-origin'
