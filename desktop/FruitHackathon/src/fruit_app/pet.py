import json
import time
from .pets_catalog import CATALOG, FRUITS
from .paths import app_data_dir

class Pet:
 def __init__(self, path=None):
  self.path = path or app_data_dir() / 'pet.json'
  self.data = dict(pet_type_id=None, inventory={f:0 for f in FRUITS}, events=[], last_tick=time.time())
  if self.path.exists():
   try:
    d=json.loads(self.path.read_text(encoding='utf-8'))
    if d.get('pet_type_id') not in [None,*CATALOG]: raise ValueError('Неизвестный питомец')
    if any(not isinstance(d.get('inventory',{}).get(f),int) or d['inventory'][f]<0 for f in FRUITS): raise ValueError('Инвентарь повреждён')
    if d.get('pet_type_id'):
     for key in ['health','hunger','level','xp','last_tick']: float(d[key])
    self.data.update(d)
   except (ValueError,TypeError,KeyError):
    self.data['events']=['Не удалось прочитать питомца; сохранена резервная копия.']
    self.path.replace(self.path.with_suffix('.broken-'+str(time.time_ns())+'.json'))
  self.tick()
 def save(self):
  self.path.parent.mkdir(parents=True,exist_ok=True)
  tmp=self.path.with_suffix('.tmp');tmp.write_text(json.dumps(self.data,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(self.path)
 def event(self,text):
  self.data['events']=(self.data['events']+[text])[-10:]
 def choose(self,kind,name):
  c=CATALOG[kind]
  self.data.update(pet_type_id=kind,name=name.strip()[:40] or c['name'],health=c['health'],hunger=c['hunger'],level=1,xp=0,last_fed_at=None,last_tick=time.time())
  self.event('Выбран питомец: '+self.data['name']);self.save()
 @property
 def state(self):
  d=self.data
  if not d['pet_type_id']: return 'idle'
  if d['hunger']<=0: return 'crying'
  if d['hunger']<30: return 'sad'
  return 'happy' if d['hunger']>70 and d['health']>70 else 'idle'
 @property
 def needed(self): return int(100*self.data['level']*CATALOG[self.data['pet_type_id']]['xp'])
 def tick(self):
  d=self.data
  if not d['pet_type_id']: return
  now=time.time();minutes=int(max(0,now-d['last_tick'])/60)
  if minutes:
   old=self.state;d['hunger']=max(0,d['hunger']-minutes*CATALOG[d['pet_type_id']]['speed']);d['last_tick']+=minutes*60
   if self.state=='crying' and old!='crying': self.event('Питомец голоден: лежит и плачет. Покормите его.')
   self.save()
 def collect(self,result):
  counts={f:0 for f in FRUITS}
  for item in result.detections:
   if item.class_name in counts: counts[item.class_name]+=1
  for f,n in counts.items(): self.data['inventory'][f]+=n
  text=('ДЕМО · ' if result.is_demo else '')+'Собрано: '+', '.join(FRUITS[f][0]+' × '+str(n) for f,n in counts.items() if n)
  if not any(counts.values()): return 'Фрукты не обнаружены.'
  self.event(text);self.save();return text
 def feed(self,fruit):
  self.tick();d=self.data
  if not d['pet_type_id'] or d['inventory'].get(fruit,0)<=0: return False
  d['inventory'][fruit]-=1;d['hunger']=min(100,d['hunger']+FRUITS[fruit][1]);d['health']=min(100,d['health']+5);d['xp']+=10*CATALOG[d['pet_type_id']]['xp'];d['last_fed_at']=time.time()
  self.event('Питомец съел: '+FRUITS[fruit][0])
  while d['xp']>=self.needed:
   d['xp']-=self.needed;d['level']+=1;self.event('Новый уровень: '+str(d['level']))
  self.save();return True
