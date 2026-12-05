from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap, QImage
from collections import deque
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QLineEdit,QProgressBar,QListWidget,QMessageBox,QInputDialog
from .pet import Pet
from .pets_catalog import CATALOG,FRUITS
from .paths import asset_path

def transparent_sprite(pixmap):
 # Remove only light pixels connected to the outside of the sprite.
 # Enclosed white fur, eyes and highlights remain opaque.
 image = pixmap.toImage().convertToFormat(QImage.Format_ARGB32)
 width, height = image.width(), image.height()
 queue = deque([(x, y) for x in range(width) for y in (0, height-1)] +
               [(x, y) for y in range(height) for x in (0, width-1)])
 visited = set()
 while queue:
  x, y = queue.popleft()
  if (x, y) in visited or not (0 <= x < width and 0 <= y < height): continue
  visited.add((x, y))
  color = image.pixelColor(x, y)
  if min(color.red(), color.green(), color.blue()) < 180 or max(color.red(), color.green(), color.blue()) - min(color.red(), color.green(), color.blue()) > 25: continue
  color.setAlpha(0); image.setPixelColor(x, y, color)
  queue.extend(((x-1,y),(x+1,y),(x,y-1),(x,y+1)))
 return QPixmap.fromImage(image)

class PetTab(QWidget):
 def __init__(self,parent=None):
  super().__init__(parent);self.pet=Pet();self.transient=None;self.sprites={}
  layout=QVBoxLayout(self);title=QLabel('Питомец');title.setObjectName('h1');layout.addWidget(title)
  layout.addWidget(QLabel('Игровой уход за питомцем · Демо-детектор выдаёт условные фрукты'))
  self.choice=QWidget();row=QHBoxLayout(self.choice);self.kind=QComboBox()
  for key,c in CATALOG.items(): self.kind.addItem(c['name']+' — '+c['description'],key)
  self.name=QLineEdit();self.name.setMaxLength(40);row.addWidget(self.kind);row.addWidget(self.name)
  choose=QPushButton('Выбрать питомца');choose.clicked.connect(self.choose);row.addWidget(choose);layout.addWidget(self.choice)
  self.picture=QLabel();self.picture.setAlignment(Qt.AlignCenter);self.picture.setMinimumHeight(260);layout.addWidget(self.picture)
  self.info=QLabel();self.info.setAlignment(Qt.AlignCenter);layout.addWidget(self.info)
  self.bars={}
  for key,title in [('health','Здоровье'),('hunger','Сытость'),('xp','Опыт')]:
   bar=QProgressBar();bar.setStyleSheet('QProgressBar { min-height: 24px; max-height: 24px; text-align: center; color: black; background: #ddd; } QProgressBar::chunk { background: #aaa; }');bar.setFormat(title+' · %v / %m');layout.addWidget(bar);self.bars[key]=bar
  food=QHBoxLayout();self.food=QComboBox()
  for f,(title,_) in FRUITS.items(): self.food.addItem(title,f)
  food.addWidget(self.food);self.feed_btn=QPushButton('Покормить');self.feed_btn.clicked.connect(self.feed);food.addWidget(self.feed_btn);layout.addLayout(food)
  actions=QHBoxLayout()
  for title,callback in [('Переименовать',self.rename),('Сменить питомца',self.change),('Спать / проснуться',self.sleep)]:
   b=QPushButton(title);b.clicked.connect(callback);actions.addWidget(b)
  layout.addLayout(actions);self.log=QListWidget();self.log.setMaximumHeight(130);layout.addWidget(self.log)
  self.kind.currentIndexChanged.connect(self.preview);self.food.currentIndexChanged.connect(self.refresh)
  self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(10000)
  self.eating=QTimer(self);self.eating.setSingleShot(True);self.eating.timeout.connect(self.finish_eating)
  self.choice.setVisible(not self.pet.data['pet_type_id']);self.preview();self.refresh()
 def preview(self):
  self.name.setText(CATALOG[self.kind.currentData()]['name']);self.refresh()
 def refresh(self,*args):
  d=self.pet.data;kind=self.kind.currentData() if not d['pet_type_id'] or self.choice.isVisible() else d['pet_type_id']
  state=self.transient or self.pet.state
  if not d['pet_type_id']: state='idle'
  # Render a single cell from the supplied six-state sheet without changing the original artwork.
  index=['idle','eating','happy','sad','crying','sleeping'].index(state)
  if (kind,state) not in self.sprites:
   pix=QPixmap(str(asset_path(kind+'.webp')))
   x=[25,355,685][index%3];y=65 if index<3 else 570
   self.sprites[kind,state]=transparent_sprite(pix.copy(x,y,330,355 if index<3 else 340)) if not pix.isNull() else QPixmap()
  self.picture.setPixmap(self.sprites[kind,state].scaled(300,300,Qt.KeepAspectRatio,Qt.FastTransformation))
  labels=dict(idle='Спокоен',eating='Ест',happy='Радуется',sad='Грустит: пора поесть',crying='Лежит и плачет от голода',sleeping='Спит')
  c=CATALOG[kind]
  self.info.setText((d.get('name','')+' · Уровень '+str(d.get('level',1))+' · '+labels[state]) if d['pet_type_id'] else f"{c['name']} · Здоровье {c['health']} · Сытость {c['hunger']}")
  for key,bar in self.bars.items(): bar.setMaximum(self.pet.needed if key=='xp' and d['pet_type_id'] else 100);bar.setValue(int(d.get(key,0)))
  for i,f in enumerate(FRUITS): self.food.setItemText(i,FRUITS[f][0]+' × '+str(d['inventory'][f]));self.food.model().item(i).setEnabled(d['inventory'][f]>0)
  self.feed_btn.setEnabled(bool(d['pet_type_id']) and d['inventory'][self.food.currentData()]>0)
  self.log.clear();self.log.addItems(d['events'])
 def choose(self):
  self.pet.choose(self.kind.currentData(),self.name.text());self.transient=None;self.choice.hide();self.refresh()
 def change(self):
  if QMessageBox.question(self,'Сменить питомца','Уровень, опыт, здоровье и сытость будут сброшены. Инвентарь фруктов сохранится. Продолжить?')==QMessageBox.Yes: self.choice.show();self.refresh()
 def rename(self):
  if not self.pet.data['pet_type_id']: return
  name,ok=QInputDialog.getText(self,'Имя питомца','Новое имя:',text=self.pet.data['name'])
  if ok and name.strip(): self.pet.data['name']=name.strip()[:40];self.pet.save();self.refresh()
 def feed(self):
  if self.pet.feed(self.food.currentData()): self.transient='eating';self.eating.start(2500);self.refresh()
 def finish_eating(self): self.transient=None;self.refresh()
 def sleep(self):
  if self.pet.data['pet_type_id'] and self.pet.state!='crying': self.transient=None if self.transient=='sleeping' else 'sleeping';self.refresh()
 def tick(self):
  self.pet.tick()
  if self.pet.state=='crying': self.transient=None
  self.refresh()
 def collect(self,result):
  try: self.pet.collect(result)
  except OSError as exc: QMessageBox.warning(self,'Не удалось сохранить инвентарь',str(exc));return
  self.refresh()



