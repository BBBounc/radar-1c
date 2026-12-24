import sys,asyncio,json,base64,os,io
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'tg_lib'))
from telethon import TelegramClient,errors,types
from telethon.sessions import MemorySession
import qrcode
from qrcode.image.svg import SvgPathImage
def emit(**v): print(json.dumps(v),flush=True)
async def main():
 client=None
 peers={}
 wait=None
 async def ready():
  me=await client.get_me()
  emit(state='ready',user=me.first_name or me.username or 'Telegram')
 async def qr():
  try:
   obj=await client.qr_login()
   buf=io.BytesIO()
   qrcode.make(obj.url,image_factory=SvgPathImage).save(buf)
   emit(state='qr',image=base64.b64encode(buf.getvalue()).decode())
   await obj.wait(timeout=30)
   await ready()
  except errors.SessionPasswordNeededError: emit(state='password')
  except asyncio.TimeoutError: emit(state='expired')
  except Exception as e: emit(state='error',error=type(e).__name__)
 try:
  while True:
   line=await asyncio.to_thread(sys.stdin.buffer.readline)
   if not line: break
   data=json.loads(line)
   action=data['action']
   try:
    if action=='login':
     if client: raise ValueError()
     client=TelegramClient(MemorySession(),int(data['apiId']),data['hash'],device_model='Radar Local',flood_sleep_threshold=0,request_retries=0,connection_retries=1)
     await asyncio.wait_for(client.connect(),20)
     wait=asyncio.create_task(qr())
    elif action=='password':
     await client.sign_in(password=data['password'])
     await ready()
    elif action=='logout':
     if wait and not wait.done(): wait.cancel()
     if client and client.is_connected() and await client.is_user_authorized(): await client.log_out()
     emit(state='off')
     break
    elif action in ['read','send']:
     user=data['username']
     if user not in peers:
      entity=await client.get_entity('@'+user)
      if not isinstance(entity,types.User) or entity.bot or entity.deleted: raise ValueError('peer')
      peers[user]=entity
     peer=peers[user]
     if action=='send':
      await client.send_message(peer,data['text'],parse_mode=None,link_preview=False)
      emit(request=data['request'],sent=True)
     else:
      messages=await client.get_messages(peer,limit=35)
      emit(request=data['request'],messages=[dict(out=m.out,text=m.raw_text or '[Вложение]',time=int(m.date.timestamp()*1000)) for m in reversed(messages)])
   except errors.PasswordHashInvalidError: emit(state='password',error='Неверный облачный пароль')
   except Exception as e:
    err=type(e).__name__
    if isinstance(e,errors.FloodWaitError): err='Лимит Telegram, подождите '+str(e.seconds)+' сек.'
    if action in ('read','send'): emit(request=data['request'],error=err)
    else: emit(state='error',error=err)
 finally:
  if client: await client.disconnect()
asyncio.run(main())
