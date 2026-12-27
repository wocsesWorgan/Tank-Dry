import json, math, os, random
from kivy.app import App
from kivy.clock import Clock
from kivy.core.image import Image as CoreImage
from kivy.core.text import Label
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, Ellipse, Line, PushMatrix, PopMatrix, Rotate, Translate, Scale
from kivy.uix.widget import Widget

W, H = 1600, 900
ROT = 90  # если танки едут задом наперёд, поставьте -90
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')
#         HP  скорость урон перезарядка размер цвет     награда
TYPES = {'light':  (60, 150, 10, 1.8, 70, 'sand', 10),
         'medium': (110, 110, 18, 2.5, 85, 'red', 20),
         'heavy':  (220, 70, 30, 3.5, 105, 'dark', 40),
         'boss':   (600, 60, 45, 3.0, 140, 'dark', 150)}
WAVES = [['light']*3, ['light']*4+['medium'], ['medium']*4, ['heavy']*2+['light']*3, ['boss']]
BLOCKS = [(400, 250), (1200, 250), (400, 650), (1200, 650), (800, 450)]
TEX = {}

def tex(name):
    if name not in TEX:
        path = os.path.join(ASSETS, name + '.png')
        TEX[name] = CoreImage(path).texture if os.path.exists(path) else None
    return TEX[name]

def sprite(name, x, y, w, h, fallback):
    t = tex(name)
    Color(1, 1, 1) if t else Color(*fallback)
    Rectangle(pos=(x - w/2, y - h/2), size=(w, h), texture=t)

def text(s, x, y, size=32, center=False):
    l = Label(text=s, font_size=size, halign='center', outline_width=2)
    l.refresh()
    w, h = l.texture.size
    Color(1, 1, 1)
    Rectangle(pos=(x - w/2 if center else x, y - h/2), size=(w, h), texture=l.texture)

def blocked(x, y, r):
    if not (r < x < W - r and r < y < H - r):
        return True
    return any(abs(x - bx) < 60 + r and abs(y - by) < 60 + r for bx, by in BLOCKS)

class Tank:
    def __init__(self, x, y, hp, speed, dmg, reload, size, col, reward=0):
        self.x, self.y, self.size, self.col, self.reward = x, y, size, col, reward
        self.hp = self.max_hp = hp
        self.speed, self.dmg, self.reload, self.cool = speed, dmg, reload, 1.0
        self.body = self.aim = 90
        self.avoid, self.turn = 0, 90

    def move(self, angle, step):
        self.body = angle
        r = self.size * .4
        dx, dy = math.cos(math.radians(angle))*step, math.sin(math.radians(angle))*step
        ok = False
        if not blocked(self.x + dx, self.y, r):
            self.x += dx; ok = abs(dx) > .1
        if not blocked(self.x, self.y + dy, r):
            self.y += dy; ok = ok or abs(dy) > .1
        return ok

    def draw(self):
        s, c = self.size, self.col
        rgb = {'green': (.2, .5, .2), 'sand': (.8, .65, .3), 'red': (.7, .25, .2), 'dark': (.2, .2, .25)}[c]
        PushMatrix(); Rotate(angle=self.body + ROT, origin=(self.x, self.y))
        sprite('tankBody_' + c, self.x, self.y, s, s, rgb)
        PopMatrix()
        PushMatrix(); Rotate(angle=self.aim + ROT, origin=(self.x, self.y))
        sprite('tank%s_barrel1' % c.title(), self.x, self.y - s*.35, s*.2, s*.7, (.1, .1, .1))
        PopMatrix()
        Color(.2, .9, .2)
        Rectangle(pos=(self.x - s/2, self.y + s*.65), size=(s*max(0, self.hp)/self.max_hp, 8))

class Game(Widget):
    def __init__(self, save_path, **kw):
        super().__init__(**kw)
        self.save_path = save_path
        self.data = {'steel': 0, 'best': 0, 'armor': 0, 'gun': 0, 'loader': 0}
        try:
            with open(save_path) as f:
                self.data.update(json.load(f))
        except (OSError, ValueError):
            pass
        self.new_game()
        Clock.schedule_interval(self.update, 1/60)

    def save(self):
        with open(self.save_path, 'w') as f:
            json.dump(self.data, f)

    def new_game(self):
        d = self.data
        self.player = Tank(800, 100, 160 + 30*d['armor'], 170, 30 + 7*d['gun'],
                           1.5 * .9**d['loader'], 85, 'green')
        self.wave, self.repairs = 0, 3
        self.next_wave()

    def next_wave(self):
        self.wave += 1
        self.state, self.shells, self.enemies, self.sticks = 'play', [], [], {}
        power = 1 + .15*max(0, self.wave - 5)
        for kind in WAVES[(self.wave - 1) % 5]:
            hp, speed, dmg, rel, size, col, reward = TYPES[kind]
            for _ in range(200):
                x, y = random.uniform(80, W-80), random.uniform(500, H-80)
                if not blocked(x, y, 60):
                    break
            self.enemies.append(Tank(x, y, hp*power, speed, dmg*power, rel, size, col, reward))

    def fire(self, t):
        if t.cool > 0:
            return
        t.cool = t.reload
        a = math.radians(t.aim)
        self.shells.append([t.x + math.cos(a)*t.size*.7, t.y + math.sin(a)*t.size*.7,
                            t.aim, t.dmg, t is self.player, 2.0])

    def update(self, dt):
        dt = min(dt, .05)
        if self.state == 'play':
            self.step(dt)
        self.draw()

    def step(self, dt):
        p = self.player
        p.cool -= dt
        for s in self.sticks.values():
            dx, dy = s['pos'][0] - s['start'][0], s['pos'][1] - s['start'][1]
            power = min(1, math.hypot(dx, dy) / 100)
            if power < .2:
                continue
            angle = math.degrees(math.atan2(dy, dx))
            if s['side'] == 'move':
                p.move(angle, p.speed*power*dt)
            else:
                p.aim = angle
                if power > .6:
                    self.fire(p)
        for e in self.enemies:
            e.cool -= dt
            e.avoid -= dt
            e.aim = math.degrees(math.atan2(p.y - e.y, p.x - e.x))
            d = math.hypot(p.x - e.x, p.y - e.y)
            if d > 350:
                if not e.move(e.aim + (e.turn if e.avoid > 0 else 0), e.speed*dt) and e.avoid <= 0:
                    e.avoid, e.turn = 1.0, random.choice((-90, 90))
            if d < 700:
                self.fire(e)
        for s in self.shells[:]:
            x, y, angle, dmg, mine, life = s
            x += math.cos(math.radians(angle))*600*dt
            y += math.sin(math.radians(angle))*600*dt
            s[0], s[1], s[5] = x, y, life - dt
            hit = next((t for t in (self.enemies if mine else [p])
                        if math.hypot(t.x - x, t.y - y) < t.size*.5), None)
            if hit:
                # лоб 0.6, борт 1.2, корма 1.6
                dot = math.cos(math.radians(angle - hit.body))
                hit.hp -= dmg * (.6 if dot < -.6 else 1.6 if dot > .6 else 1.2)
                if hit is not p and hit.hp <= 0:
                    self.enemies.remove(hit)
                    self.data['steel'] += hit.reward
            if hit or s[5] <= 0 or blocked(x, y, 0):
                self.shells.remove(s)
        if p.hp <= 0 or not self.enemies:
            self.state = 'over' if p.hp <= 0 else 'shop'
            self.data['best'] = max(self.data['best'], self.wave)
            self.save()

    def view(self):
        k = min(self.width / W, self.height / H)
        return k, (self.width - W*k)/2, (self.height - H*k)/2

    def buttons(self):
        d = self.data
        if self.state == 'shop':
            return [('armor', 50, f"Броня +30 (50) ур.{d['armor']}"), ('gun', 60, f"Орудие +7 (60) ур.{d['gun']}"),
                    ('loader', 60, f"Перезарядка (60) ур.{d['loader']}"), ('repair', 30, f"Ремкомплект (30): {self.repairs}"),
                    ('next', 0, 'Следующая волна')]
        return [('restart', 0, 'Заново')] if self.state == 'over' else []

    def draw(self):
        self.canvas.clear()
        k, ox, oy = self.view()
        with self.canvas:
            PushMatrix(); Translate(ox, oy, 0); Scale(k, k, 1)
            for x in range(0, W, 100):
                for y in range(0, H, 100):
                    sprite('tileGrass1', x+50, y+50, 100, 100, (.33, .47, .25))
            for x, y in BLOCKS:
                sprite('crateMetal', x, y, 120, 120, (.5, .5, .5))
            self.player.draw()
            for e in self.enemies:
                e.draw()
            Color(1, .8, .1)
            for s in self.shells:
                Ellipse(pos=(s[0]-8, s[1]-8), size=(16, 16))
            d = self.data
            text(f"Волна {self.wave} (рекорд {d['best']})   Врагов {len(self.enemies)}   "
                 f"HP {max(0, int(self.player.hp))}   Сталь {d['steel']}", 20, H-30)
            if self.state == 'play':
                Color(0, 0, 0, .5); Ellipse(pos=(W-160, H-190), size=(130, 130))
                text(f'Ремонт\n{self.repairs}', W-95, H-125, 30, True)
                for s in self.sticks.values():
                    Color(1, 1, 1, .5)
                    Line(circle=(*s['start'], 100), width=3)
                    Ellipse(pos=(s['pos'][0]-35, s['pos'][1]-35), size=(70, 70))
            else:
                Color(0, 0, 0, .75); Rectangle(pos=(0, 0), size=(W, H))
                text('Волна пройдена!' if self.state == 'shop' else 'Танк уничтожен!', W/2, 780, 60, True)
                for i, (_, _, label) in enumerate(self.buttons()):
                    Color(.25, .45, .25); Rectangle(pos=(450, 620 - i*120), size=(700, 100))
                    text(label, W/2, 670 - i*120, 40, True)
            PopMatrix()

    def local(self, touch):
        k, ox, oy = self.view()
        return (touch.x - ox)/k, (touch.y - oy)/k

    def on_touch_down(self, touch):
        x, y = self.local(touch)
        p, d = self.player, self.data
        if self.state == 'play':
            if math.hypot(x - (W-95), y - (H-125)) < 80:
                if self.repairs and p.hp < p.max_hp:
                    self.repairs -= 1
                    p.hp = min(p.max_hp, p.hp + p.max_hp*.4)
            else:
                self.sticks[touch.uid] = {'start': (x, y), 'pos': (x, y), 'side': 'move' if x < W/2 else 'aim'}
            return True
        for i, (name, price, _) in enumerate(self.buttons()):
            if not (450 < x < 1150 and 620 - i*120 < y < 720 - i*120):
                continue
            if name == 'next':
                self.next_wave()
            elif name == 'restart':
                self.new_game()
            elif d['steel'] >= price:
                d['steel'] -= price
                if name == 'repair':
                    self.repairs += 1
                else:
                    d[name] += 1
                    if name == 'armor':
                        p.max_hp += 30; p.hp += 30
                    elif name == 'gun':
                        p.dmg += 7
                    else:
                        p.reload *= .9
                self.save()
        return True

    def on_touch_move(self, touch):
        if touch.uid in self.sticks:
            self.sticks[touch.uid]['pos'] = self.local(touch)

    def on_touch_up(self, touch):
        self.sticks.pop(touch.uid, None)

class SteelApp(App):
    title = 'Стальной Рубеж'

    def build(self):
        return Game(os.path.join(self.user_data_dir, 'save.json'), size=Window.size)

SteelApp().run()
