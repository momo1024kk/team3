"""評価用の画像（shape_・illust_・object_gen・photo_gen）を、プログラムで作る。

画像と同時に、正解のマスク（eval/gt/）と SAM でクリックする位置（eval/points.json）も出す。
プログラムで描くので、正解は人の手で付けるより正確で、labelme の作業がいらない。

わざと今のやり方（A：大津の二値化）が失敗しやすい条件（明るさのむら・影・ノイズ・
背景と近い色・中が白いイラストなど）を1枚ずつ入れている。

使い方:
    python eval/make_synthetic.py

何度実行しても同じ画像ができる（乱数の種を固定しているため）。
"""
import json
from pathlib import Path

import cv2
import numpy as np

EVAL = Path(__file__).resolve().parent
SCALE = 4  # 4倍の大きさで描いてから縮める（ふちをなめらかにするため）


# ---------------------------------------------------------------- 形（点の並び）
# どの形も、元の大きさの座標で (x, y) の点の並び（NumPy 配列）として表す。

def circle(cx, cy, r, ry=None):
    """円（ry を渡すと楕円）"""
    t = np.linspace(0, 2 * np.pi, 180, endpoint=False)
    return np.stack([cx + r * np.cos(t), cy + (ry or r) * np.sin(t)], axis=1)


def star(cx, cy, r_out, r_in, n=5, rotate=0):
    """n個のとがりがある星"""
    t = np.linspace(0, 2 * np.pi, 2 * n, endpoint=False) - np.pi / 2 + rotate
    r = np.where(np.arange(2 * n) % 2 == 0, r_out, r_in)
    return np.stack([cx + r * np.cos(t), cy + r * np.sin(t)], axis=1)


def heart(cx, cy, size):
    t = np.linspace(0, 2 * np.pi, 200, endpoint=False)
    x = 16 * np.sin(t) ** 3
    y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
    return np.stack([cx + x * size / 16, cy - y * size / 16], axis=1)


def poly(*points):
    """点を直接並べた多角形"""
    return np.array(points, dtype=float)


def rect(x1, y1, x2, y2):
    return poly((x1, y1), (x2, y1), (x2, y2), (x1, y2))


def rrect(x1, y1, x2, y2, r):
    """角の丸い四角"""
    t = np.linspace(0, np.pi / 2, 12)
    corners = [(x2 - r, y2 - r, 0), (x1 + r, y2 - r, np.pi / 2),
               (x1 + r, y1 + r, np.pi), (x2 - r, y1 + r, 3 * np.pi / 2)]
    pts = [np.stack([cx + r * np.cos(t + a), cy + r * np.sin(t + a)], axis=1) for cx, cy, a in corners]
    return np.concatenate(pts)


def rotate(pts, degrees, cx, cy):
    """形を (cx, cy) を中心に回す（時計回りが正）"""
    a = np.deg2rad(degrees)
    rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    return (pts - (cx, cy)) @ rot.T + (cx, cy)


def ring(cx, cy, r_out, r_in, ry_out=None, ry_in=None):
    """輪っか（持ち手など）。ほかの形と組み合わせるときに、穴がこの輪の中だけに開く"""
    return (circle(cx, cy, r_out, ry_out), [circle(cx, cy, r_in, ry_in)])


# ---------------------------------------------------------------- 背景

def _up(img, w, h):
    """元の大きさで作った背景を、描く大きさ（4倍）に広げる"""
    return cv2.resize(img, (w * SCALE, h * SCALE), interpolation=cv2.INTER_LINEAR)


def bg_flat(w, h, color):
    return np.full((h * SCALE, w * SCALE, 3), color, dtype=np.float32)


def bg_gradient(w, h, c1, c2, vertical=True):
    """c1 から c2 へ色が変わる背景（vertical=True なら上から下へ）"""
    t = np.linspace(0, 1, h if vertical else w, dtype=np.float32)
    t = t[:, None, None] if vertical else t[None, :, None]
    img = np.array(c1, np.float32) * (1 - t) + np.array(c2, np.float32) * t
    return _up(np.broadcast_to(img, (h, w, 3)).copy(), w, h)


def bg_stripes(w, h, c1, c2, width):
    """斜めのしま模様"""
    yy, xx = np.mgrid[0:h * SCALE, 0:w * SCALE]
    band = ((xx + yy) // (width * SCALE)) % 2 == 0
    return np.where(band[..., None], np.float32(c1), np.float32(c2)).astype(np.float32)


def bg_checker(w, h, c1, c2, size):
    yy, xx = np.mgrid[0:h * SCALE, 0:w * SCALE]
    cell = ((xx // (size * SCALE)) + (yy // (size * SCALE))) % 2 == 0
    return np.where(cell[..., None], np.float32(c1), np.float32(c2)).astype(np.float32)


def bg_paper(w, h, color, rng, strength=18):
    """紙のような、ゆるやかなむらのある背景"""
    noise = rng.normal(0, 1, (h // 25 + 2, w // 25 + 2)).astype(np.float32)
    noise = cv2.resize(noise, (w, h), interpolation=cv2.INTER_CUBIC)
    img = np.float32(color) + noise[..., None] * strength
    return _up(img, w, h)


def bg_two_tone(w, h, top, bottom, line):
    """上と下で色が分かれた背景（空と地面など）"""
    img = np.empty((h, w, 3), np.float32)
    img[:line] = top
    img[line:] = bottom
    return _up(img, w, h)


def smooth_noise(w, h, rng, cell):
    """ゆるやかに変わるむら（-1〜1 くらい）。cell が大きいほど大きなむらになる"""
    n = rng.normal(0, 1, (h // cell + 2, w // cell + 2)).astype(np.float32)
    return cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC)


def bg_wood(w, h, rng, color=(70, 120, 170)):
    """木の机（木目と板の継ぎ目）"""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    grain = np.sin(2 * np.pi * (yy / 23 + 0.8 * np.sin(xx / 170) + 1.2 * smooth_noise(w, h, rng, 60)))
    tone = 0.88 + 0.08 * grain + 0.04 * smooth_noise(w, h, rng, 8)
    tone[(yy.astype(int) % 190) < 3] = 0.6  # 板の継ぎ目
    return _up(np.float32(color) * tone[..., None], w, h)


def bg_bookshelf(w, h, rng, blur=3):
    """本棚（棚板と、いろいろな色の本の背）。少しぼかして、ピントが物に合っている感じにする"""
    img = np.full((h, w, 3), (45, 55, 65), np.float32)  # 奥の板
    palette = [(60, 60, 150), (140, 90, 40), (60, 120, 60), (40, 150, 200), (130, 130, 130),
               (90, 50, 110), (180, 170, 150), (30, 40, 60)]
    for top in range(0, h, 240):
        img[top + 215:top + 240] = (60, 95, 130)  # 棚板
        x = int(rng.integers(0, 20))
        while x < w:
            bw = int(rng.integers(22, 60))
            bh = int(rng.integers(140, 205))
            c = np.float32(palette[int(rng.integers(len(palette)))]) * rng.uniform(0.8, 1.15)
            img[top + 215 - bh:top + 215, x:x + bw - 2] = c
            x += bw
    img = cv2.GaussianBlur(img, (0, 0), blur)
    return _up(img, w, h)


def bg_tiles(w, h, rng, size=125, color=(205, 210, 212)):
    """タイルの床（目地と、タイルごとの少しの色の違い）"""
    img = np.zeros((h, w, 3), np.float32)
    for y in range(0, h, size):
        for x in range(0, w, size):
            img[y:y + size, x:x + size] = np.float32(color) * rng.uniform(0.9, 1.05)
    yy, xx = np.mgrid[0:h, 0:w]
    img[(yy % size < 4) | (xx % size < 4)] = (150, 150, 150)
    img += smooth_noise(w, h, rng, 30)[..., None] * 8
    return _up(img, w, h)


def bg_carpet(w, h, rng, color=(120, 140, 150)):
    """カーペット（細かいざらざら）"""
    n = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 1.0)
    img = np.float32(color) * (1 + 0.25 * n + 0.06 * smooth_noise(w, h, rng, 50))[..., None]
    return _up(img, w, h)


def bg_fabric(w, h, rng, color=(110, 105, 100)):
    """ソファの布（織り目と、しわのような大きなむら）"""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    weave = np.sin(xx * 1.6) * np.sin(yy * 1.6)
    img = np.float32(color) * (1 + 0.06 * weave + 0.12 * smooth_noise(w, h, rng, 90))[..., None]
    return _up(img, w, h)


def fill_cylinder(w, h, x1, x2, color, dark=0.55, light=1.12):
    """筒の形の物の塗り（左右が暗く、左寄りが明るい）"""
    t = np.clip((np.arange(w, dtype=np.float32) - x1) / (x2 - x1), 0, 1)
    f = dark + (light - dark) * np.exp(-((t - 0.35) / 0.32) ** 2)
    img = np.float32(color) * np.broadcast_to(f[None, :, None], (h, w, 1))
    return _up(np.ascontiguousarray(img), w, h)


def fill_linear(w, h, color, y1, y2, top=1.0, bottom=0.75):
    """上から下へ明るさが変わる塗り"""
    t = np.clip((np.arange(h, dtype=np.float32) - y1) / (y2 - y1), 0, 1)
    f = top * (1 - t) + bottom * t
    img = np.float32(color) * np.broadcast_to(f[:, None, None], (h, w, 1))
    return _up(np.ascontiguousarray(img), w, h)


def fill_parts(w, h, base, parts):
    """部分ごとに色の違う1つの物の塗り（[(形, 色), ...] の順に上から塗る）"""
    img = np.full((h, w, 3), base, np.float32)
    for shape, color in parts:
        cv2.fillPoly(img, [np.round(shape).astype(np.int32)], color)
    return _up(img, w, h)


def grain(fill, rng, strength=10):
    """塗りにざらざらした質感（布や毛）を足す"""
    n = rng.normal(0, strength, fill.shape[:2]).astype(np.float32)
    return fill + cv2.GaussianBlur(n, (0, 0), SCALE * 0.8)[..., None]


def blurred(background, sigma):
    """背景をぼかす（カメラのピントが物に合っている感じ）"""
    return cv2.GaussianBlur(background, (0, 0), sigma * SCALE)


# ---------------------------------------------------------------- 描くための道具

class Scene:
    """1枚の画像。物を足すたびに、画像と正解のマスクを両方描く。"""

    def __init__(self, background):
        self.img = background.astype(np.float32)
        self.h, self.w = self.img.shape[0] // SCALE, self.img.shape[1] // SCALE
        self.objects = []  # 物ごとの「見えている部分」のマスク（正解のマスクを作るのに使う）
        self.plains = []   # 物ごとの、模様やふち線のない「地」の部分（クリック位置を決めるのに使う）
        self.last = None   # 最後に足した物のマスク（模様を物の中だけに描くのに使う）

    def _fill(self, shapes, value=255):
        m = np.zeros(self.img.shape[:2], np.uint8)
        for s in shapes:
            if isinstance(s, tuple):
                # (外の形, [穴の形, ...]) のときは、穴をこの形の中だけに開ける
                outer, inners = s
                part = self._fill([outer])
                for inner in inners:
                    part[self._fill([inner]) > 0] = 0
                m[part > 0] = value
            else:
                cv2.fillPoly(m, [np.round(s * SCALE).astype(np.int32)], value)
        return m

    def add(self, shapes, color, holes=(), outline=None, outline_width=0, shadow=None):
        """物を1つ足す。

        shapes:  物の形のリスト（重なった部分はまとめて1つの物になる）
        color:   塗る色 (B, G, R)、または背景と同じ大きさの画像（模様で塗るとき）
        holes:   くり抜く形のリスト（物の外にはみ出してもよい。三日月などが作れる）
        outline: ふちの線の色。線は物の内側に描くので、正解のマスクは変わらない
        shadow:  (ずらす x, ずらす y, 濃さ0〜1, ぼかしの大きさ)。影は背景あつかい
        """
        m = self._fill(shapes)
        for hole in holes:
            m[self._fill([hole]) > 0] = 0
        inside = m > 0

        if shadow:
            dx, dy, strength, blur = shadow
            shift = np.float32([[1, 0, dx * SCALE], [0, 1, dy * SCALE]])
            s = cv2.warpAffine(m, shift, (m.shape[1], m.shape[0])).astype(np.float32) / 255
            k = blur * SCALE * 2 + 1
            s = cv2.GaussianBlur(s, (k, k), 0)
            self.img *= 1 - strength * s[..., None]

        fill = color if isinstance(color, np.ndarray) else np.float32(color)
        self.img[inside] = fill[inside] if isinstance(color, np.ndarray) else fill

        plain = m.copy()
        if outline is not None and outline_width > 0:
            k = 2 * outline_width * SCALE + 1
            inner = cv2.erode(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
            self.img[inside & (inner == 0)] = outline
            plain = inner

        # 前の物と重なったところは、前の物からは見えなくなる
        for prev in self.objects + self.plains:
            prev[inside] = 0
        self.objects.append(m.copy())
        self.plains.append(plain)
        self.last = m

    def detail(self, shapes, color, thickness=-1):
        """最後に足した物の中だけに、目・窓・文字の線などの模様を描く（正解のマスクは変わらない）"""
        layer = np.zeros(self.img.shape[:2], np.uint8)
        for s in shapes:
            pts = [np.round(s * SCALE).astype(np.int32)]
            if thickness < 0:
                cv2.fillPoly(layer, pts, 255)
            else:
                cv2.polylines(layer, pts, False, 255, thickness * SCALE)
        self.img[(layer > 0) & (self.last > 0)] = color
        # 模様の上はクリック位置にしない（SAM が模様だけを切り抜いてしまうため）
        self.plains[-1][layer > 0] = 0

    def finish(self, rng, noise=0, blur=0, light=None):
        """元の大きさに縮めて (画像, 正解のマスク, クリック位置) を返す。

        noise: ざらざら（数が大きいほど強い）
        blur:  ぼかし（ピントのずれ）
        light: (左上の明るさ, 右下の明るさ) の倍率。明るさのむら（照明のかたより）
        """
        small = (self.w, self.h)
        img = cv2.resize(self.img, small, interpolation=cv2.INTER_AREA)
        if light:
            yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
            t = (xx / self.w + yy / self.h) / 2
            img *= (light[0] * (1 - t) + light[1] * t)[..., None]
        if blur:
            img = cv2.GaussianBlur(img, (0, 0), blur)
        if noise:
            img += rng.normal(0, noise, img.shape).astype(np.float32)
        img = np.clip(img, 0, 255).astype(np.uint8)

        gt = np.zeros((self.h, self.w), np.uint8)
        points = []
        for m, plain in zip(self.objects, self.plains):
            m = cv2.resize(m, small, interpolation=cv2.INTER_AREA)
            m = np.where(m >= 128, 255, 0).astype(np.uint8)
            gt |= m
            plain = cv2.resize(plain, small, interpolation=cv2.INTER_AREA)
            plain = np.where(plain >= 255, 255, 0).astype(np.uint8)
            if plain.any():
                # 地の部分の中で、模様やふちから一番遠い点をクリック位置にする
                dist = cv2.distanceTransform(plain, cv2.DIST_L2, 5)
                y, x = np.unravel_index(int(np.argmax(dist)), dist.shape)
                points.append([int(x), int(y)])
        return img, gt, points


# ---------------------------------------------------------------- 単純図形（shape_）

def shape_01(rng):
    """黒い星・白い背景（一番やさしい。基準になる1枚）"""
    s = Scene(bg_flat(1000, 750, (255, 255, 255)))
    s.add([star(500, 390, 300, 125)], (30, 30, 30))
    return s.finish(rng)


def shape_02(rng):
    """穴のあいた四角・明るさのむらが強い（照明が左上からだけ当たっている）"""
    s = Scene(bg_flat(1000, 750, (215, 215, 215)))
    s.add([rect(300, 170, 700, 570)], (120, 120, 120), holes=[circle(500, 370, 110)])
    return s.finish(rng, light=(1.15, 0.45))


def shape_03(rng):
    """3つの図形（三角・L字・十字）・ざらざらでぼやけている"""
    s = Scene(bg_flat(1000, 750, (240, 240, 240)))
    blue = (150, 70, 40)
    s.add([poly((90, 600), (330, 600), (210, 330))], blue)
    s.add([poly((400, 200), (500, 200), (500, 480), (640, 480), (640, 580), (400, 580))], blue)
    s.add([poly((780, 220), (850, 220), (850, 330), (950, 330), (950, 400), (850, 400),
                (850, 510), (780, 510), (780, 400), (690, 400), (690, 330), (780, 330))], blue)
    return s.finish(rng, noise=22, blur=2.0)


def shape_04(rng):
    """赤いハート・紙の背景・濃い影（影を物とまちがえやすい）"""
    s = Scene(bg_paper(750, 1000, (225, 235, 240), rng))
    s.add([heart(360, 470, 260)], (60, 50, 200), shadow=(45, 40, 0.55, 12))
    return s.finish(rng, noise=6)


def shape_05(rng):
    """うすい黄色の矢印・しま模様の背景（物と背景の明るさが近い）"""
    s = Scene(bg_stripes(1000, 750, (225, 225, 225), (185, 185, 185), 18))
    s.add([poly((150, 300), (560, 300), (560, 170), (860, 375), (560, 580), (560, 450), (150, 450))],
          (150, 225, 235))
    return s.finish(rng, noise=4)


def shape_tune(rng):
    """調整用：オレンジの三日月・市松模様の背景・影・ざらざら"""
    s = Scene(bg_checker(1000, 750, (200, 200, 200), (150, 150, 150), 40))
    s.add([circle(480, 380, 270)], (40, 140, 245), holes=[circle(600, 320, 230)],
          shadow=(25, 25, 0.4, 8))
    return s.finish(rng, noise=12, blur=1.0)


# ---------------------------------------------------------------- イラスト（illust_）

def illust_01(rng):
    """吹き出し：中が白・背景も白・黒いふち線だけ（A はふち線しか取れない）"""
    s = Scene(bg_flat(1000, 750, (255, 255, 255)))
    s.add([circle(520, 320, 360, 210), poly((300, 470), (380, 500), (220, 660))],
          (255, 255, 255), outline=(20, 20, 20), outline_width=7)
    gray = (150, 150, 150)
    for y, x2 in ((240, 760), (300, 800), (360, 700), (420, 620)):
        s.detail([rect(290, y, x2, y + 22)], gray)
    return s.finish(rng)


def illust_02(rng):
    """ねこの顔：耳と頭がつながった形・ふち線・目やひげの模様・うす水色の背景"""
    s = Scene(bg_flat(1000, 750, (240, 225, 200)))
    s.add([circle(500, 410, 250, 220),
           poly((290, 300), (300, 80), (450, 220)),
           poly((710, 300), (700, 80), (550, 220))],
          (80, 160, 240), outline=(40, 60, 90), outline_width=6)
    s.detail([circle(410, 380, 32), circle(590, 380, 32)], (30, 30, 30))
    s.detail([poly((470, 460), (530, 460), (500, 495))], (150, 130, 240))
    for y in (480, 520):
        s.detail([poly((280, y - 15), (430, y))], (40, 60, 90), thickness=3)
        s.detail([poly((570, y), (720, y - 15))], (40, 60, 90), thickness=3)
    return s.finish(rng, noise=3)


def illust_03(rng):
    """自作のロゴ：輪っか（穴あり）と、穴の中の星（穴の中に物がある）"""
    s = Scene(bg_flat(1000, 750, (250, 250, 250)))
    s.add([circle(500, 375, 290)], (140, 130, 20), holes=[circle(500, 375, 200)])
    s.add([star(500, 385, 150, 65, rotate=np.pi / 5 * 0)], (40, 90, 230))
    return s.finish(rng)


def illust_04(rng):
    """太陽と雲：空のグラデーションの背景・白い雲は背景の下のほうと色が近い"""
    s = Scene(bg_gradient(1000, 750, (235, 170, 90), (250, 240, 230)))
    s.add([star(270, 230, 170, 120, n=12)], (40, 200, 250), outline=(30, 150, 240), outline_width=5)
    s.add([circle(560, 520, 130, 95), circle(700, 450, 150, 120), circle(840, 520, 120, 90),
           rect(560, 520, 840, 615)],
          (252, 250, 248), outline=(215, 205, 195), outline_width=4)
    return s.finish(rng, noise=3)


def illust_05(rng):
    """家と木：上下で色が分かれた背景（空と芝生）・緑の木は芝生と色が近い・JPEG で保存"""
    s = Scene(bg_two_tone(1000, 750, (235, 205, 150), (90, 170, 90), 520))
    s.add([poly((150, 380), (330, 220), (510, 380), (510, 640), (150, 640))],
          (70, 90, 170), outline=(40, 50, 90), outline_width=5)
    s.detail([rect(200, 430, 290, 510), rect(370, 430, 460, 510)], (230, 230, 200))
    s.detail([rect(290, 530, 370, 640)], (40, 60, 110))
    s.add([rect(720, 430, 770, 660), circle(745, 330, 150, 140)],
          (70, 150, 70), outline=(40, 100, 40), outline_width=5)
    s.detail([rect(720, 460, 770, 660)], (50, 80, 120))
    return s.finish(rng, noise=4)


def illust_tune(rng):
    """調整用：顔のある星のキャラ・太いふち線・うすいピンクの背景"""
    s = Scene(bg_flat(1000, 750, (225, 215, 250)))
    s.add([star(500, 400, 320, 150)], (90, 220, 250), outline=(30, 60, 90), outline_width=9)
    s.detail([circle(450, 400, 22, 30), circle(550, 400, 22, 30)], (30, 30, 30))
    s.detail([poly((455, 470), (500, 500), (545, 470))], (30, 30, 30), thickness=4)
    return s.finish(rng, noise=5)


# ---------------------------------------------------------------- 白背景の物（object_gen）
# 本物の写真がそろうまでの仮のデータ。名前に gen を付けて、撮った写真と区別する。

def _white_desk(w, h, rng):
    return bg_paper(w, h, (243, 244, 245), rng, strength=5)


def object_gen_01(rng):
    """青いマグカップ：持ち手の輪（穴）・筒の陰影・やわらかい影"""
    w, h = 1000, 750
    s = Scene(_white_desk(w, h, rng))
    body = [rect(360, 250, 610, 590), circle(485, 250, 125, 24), circle(485, 590, 125, 24)]
    s.add(body + [ring(625, 420, 100, 58, 115, 72)], fill_cylinder(w, h, 360, 610, (170, 110, 50)),
          shadow=(22, 14, 0.35, 16))
    s.detail([circle(485, 252, 112, 18)], (110, 70, 35))  # 口の内側
    return s.finish(rng, noise=4, light=(1.04, 0.9))


def object_gen_02(rng):
    """はさみ：2つの持ち手の輪（穴）・細い刃・持ち手と刃で色が違う"""
    w, h = 1000, 750
    s = Scene(_white_desk(w, h, rng))
    handles = [ring(300, 520, 85, 50, 70, 38), ring(430, 610, 85, 50, 70, 38)]
    # 刃先が閉じたはさみ（2枚の刃の間に、細いすき間ができる）
    blade1 = poly((360, 470), (860, 200), (872, 216), (420, 540))
    blade2 = poly((410, 560), (858, 206), (876, 222), (470, 600))
    red, metal = (50, 40, 190), (185, 185, 180)
    fill = fill_parts(w, h, red, [(blade1, metal), (blade2, metal)])
    s.add(handles + [blade1, blade2], fill, shadow=(16, 12, 0.35, 10))
    s.detail([circle(432, 548, 10)], (90, 90, 90))  # ねじ
    return s.finish(rng, noise=4, light=(1.04, 0.92))


def object_gen_03(rng):
    """白いお椀：白い机の上の白い物（背景との違いが陰影だけ）"""
    w, h = 1000, 750
    s = Scene(_white_desk(w, h, rng))
    t = np.linspace(0, np.pi, 90)
    bowl = np.concatenate([np.stack([500 + 260 * np.cos(t), 330 + 250 * np.sin(t)], axis=1)])
    s.add([bowl, circle(500, 330, 260, 45)], fill_linear(w, h, (238, 238, 236), 300, 580, 1.02, 0.8),
          shadow=(0, 25, 0.25, 22))
    s.detail([circle(500, 332, 245, 36)], (215, 215, 212))  # お椀の内側
    return s.finish(rng, noise=4)


def object_gen_04(rng):
    """鍵とコイン：2つの物・鍵の頭の穴・金属の陰影"""
    w, h = 1000, 750
    s = Scene(_white_desk(w, h, rng))
    key = [ring(280, 330, 110, 38), rect(380, 310, 770, 352),
           poly((640, 352), (660, 352), (660, 400), (640, 400)),
           poly((690, 352), (715, 352), (715, 385), (690, 385)),
           poly((735, 352), (770, 352), (770, 410), (735, 410))]
    s.add(key, fill_linear(w, h, (60, 170, 210), 220, 440, 1.1, 0.75), shadow=(12, 12, 0.35, 8))
    s.add([circle(690, 560, 95)], fill_cylinder(w, h, 595, 785, (190, 190, 185), 0.7, 1.08),
          shadow=(12, 12, 0.35, 8))
    s.detail([circle(690, 560, 75)], (150, 150, 145), thickness=3)
    return s.finish(rng, noise=4, light=(1.03, 0.9))


def object_gen_05(rng):
    """しま模様の筆箱：白いしまが背景と同じ色・照明のむら・濃い影"""
    w, h = 1000, 750
    s = Scene(_white_desk(w, h, rng))
    stripes = bg_stripes(w, h, (245, 245, 245), (120, 60, 30), 22)
    s.add([rrect(200, 260, 800, 520, 60)], stripes, shadow=(25, 25, 0.45, 14))
    s.detail([poly((260, 285), (740, 285))], (80, 80, 80), thickness=4)  # ファスナー
    return s.finish(rng, noise=5, light=(1.1, 0.7))


def object_gen_tune(rng):
    """調整用：緑のガラスびん（細い口・筒の陰影・光の反射）"""
    w, h = 750, 1000
    s = Scene(_white_desk(w, h, rng))
    bottle = [rect(325, 120, 425, 330), poly((325, 330), (425, 330), (500, 430), (250, 430)),
              rrect(250, 420, 500, 860, 30)]
    s.add(bottle, fill_cylinder(w, h, 250, 500, (60, 130, 50), 0.5, 1.2), shadow=(18, 10, 0.3, 14))
    s.detail([rect(300, 470, 318, 820)], (170, 220, 160))  # 光の反射
    s.detail([rect(320, 110, 430, 160)], (40, 40, 40))     # ふた
    return s.finish(rng, noise=4)


# ---------------------------------------------------------------- 背景ありの写真（photo_gen）
# 本物の写真がそろうまでの仮のデータ。背景はぼかし・ざらざら・明るさのむらをつけて写真らしくする。

def photo_gen_01(rng):
    """本棚の前のくまのぬいぐるみ：毛の質感・背景がごちゃごちゃ"""
    w, h = 1000, 750
    s = Scene(bg_bookshelf(w, h, rng))
    bear = [circle(500, 270, 120), circle(405, 175, 45), circle(595, 175, 45),
            circle(500, 520, 160, 175), circle(345, 450, 50, 95), circle(655, 450, 50, 95),
            circle(420, 680, 65, 50), circle(580, 680, 65, 50)]
    s.add(bear, grain(fill_linear(w, h, (60, 105, 160), 100, 720, 1.1, 0.8), rng, 14),
          shadow=(10, 10, 0.3, 10))
    s.detail([circle(500, 310, 50, 38)], (130, 170, 210))  # 口のまわり
    s.detail([circle(455, 250, 11), circle(545, 250, 11), circle(500, 295, 14, 10)], (20, 20, 25))
    return s.finish(rng, noise=7, light=(1.05, 0.85))


def photo_gen_02(rng):
    """木の机の上の水のボトル：ラベルなし・すこし透けた色・光の反射"""
    w, h = 750, 1000
    s = Scene(bg_wood(w, h, rng))
    bottle = [rect(320, 110, 430, 230), poly((320, 230), (430, 230), (500, 330), (250, 330)),
              rrect(250, 320, 500, 880, 40)]
    s.add(bottle, fill_cylinder(w, h, 250, 500, (215, 200, 170), 0.62, 1.1), shadow=(25, 15, 0.35, 16))
    s.detail([rect(310, 100, 440, 165)], (160, 90, 40))     # ふた
    s.detail([rect(295, 380, 312, 840)], (250, 250, 245))   # 光の反射
    for y in (480, 600, 720):
        s.detail([poly((250, y), (500, y))], (175, 160, 135), thickness=3)  # ボトルの段
    return s.finish(rng, noise=6, light=(1.08, 0.82))


def photo_gen_03(rng):
    """タイルの床の植木鉢：細い葉がたくさん（ふちが細かい）"""
    w, h = 750, 1000
    s = Scene(bg_tiles(w, h, rng))
    leaves = []
    for angle, length in ((-70, 260), (-45, 300), (-20, 330), (0, 340), (20, 320), (45, 290), (70, 250)):
        leaf = circle(375, 470 - length / 2, 38, length / 2)
        leaves.append(rotate(leaf, angle, 375, 470))
    pot = poly((250, 460), (500, 460), (460, 800), (290, 800))
    green, clay = (60, 140, 60), (60, 100, 185)
    fill = fill_parts(w, h, green, [(pot, clay), (rect(240, 450, 510, 490), (50, 85, 165))])
    s.add(leaves + [pot, rect(240, 450, 510, 490)], grain(fill, rng, 8), shadow=(20, 12, 0.35, 14))
    return s.finish(rng, noise=6, light=(1.05, 0.85))


def photo_gen_04(rng):
    """カーペットの上の本とマグカップ：2つの物・本の紙の部分"""
    w, h = 1000, 750
    s = Scene(bg_carpet(w, h, rng))
    book = rotate(rect(150, 220, 520, 600), -8, 335, 410)
    pages = rotate(rect(500, 230, 520, 590), -8, 335, 410)
    s.add([book], fill_parts(w, h, (50, 50, 140), [(pages, (200, 225, 235))]), shadow=(14, 14, 0.4, 10))
    s.add([rect(620, 300, 820, 580), circle(720, 300, 100, 20), circle(720, 580, 100, 20),
           ring(835, 440, 80, 45, 90, 55)],
          fill_cylinder(w, h, 620, 820, (70, 70, 200)), shadow=(14, 14, 0.4, 10))
    s.detail([circle(720, 302, 88, 14)], (40, 40, 120))
    return s.finish(rng, noise=7, light=(1.0, 0.8))


def photo_gen_05(rng):
    """木の机の上の段ボール箱：箱と机の色が近い・面ごとに明るさが違う"""
    w, h = 1000, 750
    s = Scene(bg_wood(w, h, rng, (80, 130, 180)))
    front = poly((280, 330), (620, 330), (620, 620), (280, 620))
    top = poly((280, 330), (620, 330), (740, 240), (400, 240))
    side = poly((620, 330), (740, 240), (740, 520), (620, 620))
    fill = fill_parts(w, h, (95, 150, 200), [(top, (125, 180, 225)), (side, (70, 115, 160))])
    s.add([front, top, side], grain(fill, rng, 5), shadow=(30, 10, 0.4, 18))
    s.detail([poly((450, 330), (450, 620))], (60, 105, 150), thickness=3)  # テープの線
    return s.finish(rng, noise=6, light=(1.08, 0.8))


def photo_gen_tune(rng):
    """調整用：ソファの上のリュック：持ち手の輪（穴）・布の上の布（色が近い）"""
    w, h = 750, 1000
    s = Scene(bg_fabric(w, h, rng))
    body = rrect(200, 260, 550, 820, 90)
    s.add([body, ring(375, 250, 70, 42, 55, 30)],
          grain(fill_linear(w, h, (90, 60, 50), 200, 820, 1.15, 0.8), rng, 6), shadow=(15, 15, 0.35, 12))
    s.detail([rrect(250, 560, 500, 780, 40)], (70, 48, 40))          # ポケット
    s.detail([poly((260, 560), (490, 560))], (150, 150, 150), thickness=3)  # ファスナー
    return s.finish(rng, noise=7, light=(1.05, 0.85))


# (作る関数, 保存先のフォルダ, 拡張子)。名前が _tune で終わるものは調整用（eval/tune/）
RECIPES = [
    (shape_01, "images", ".png"), (shape_02, "images", ".png"), (shape_03, "images", ".png"),
    (shape_04, "images", ".png"), (shape_05, "images", ".png"), (shape_tune, "tune", ".png"),
    (illust_01, "images", ".png"), (illust_02, "images", ".png"), (illust_03, "images", ".png"),
    (illust_04, "images", ".png"), (illust_05, "images", ".jpg"), (illust_tune, "tune", ".png"),
    # 写真の代わり（本物の写真がそろうまでの仮のデータ）。写真らしく JPEG で保存する
    (object_gen_01, "images", ".jpg"), (object_gen_02, "images", ".jpg"),
    (object_gen_03, "images", ".jpg"), (object_gen_04, "images", ".jpg"),
    (object_gen_05, "images", ".jpg"), (object_gen_tune, "tune", ".jpg"),
    (photo_gen_01, "images", ".jpg"), (photo_gen_02, "images", ".jpg"),
    (photo_gen_03, "images", ".jpg"), (photo_gen_04, "images", ".jpg"),
    (photo_gen_05, "images", ".jpg"), (photo_gen_tune, "tune", ".jpg"),
]


def main():
    points_path = EVAL / "points.json"
    points = json.loads(points_path.read_text(encoding="utf-8")) if points_path.exists() else {}
    (EVAL / "gt").mkdir(exist_ok=True)

    for make, folder, ext in RECIPES:
        # 乱数の種は並び順で決める（あとから足しても、前の画像は変わらない）
        rng = np.random.default_rng(12 + RECIPES.index((make, folder, ext)))
        img, gt, pts = make(rng)
        name = make.__name__ + ext
        (EVAL / folder).mkdir(exist_ok=True)
        if ext == ".jpg":
            cv2.imwrite(str(EVAL / folder / name), img, [cv2.IMWRITE_JPEG_QUALITY, 75])
        else:
            cv2.imwrite(str(EVAL / folder / name), img)
        cv2.imwrite(str(EVAL / "gt" / (make.__name__ + ".png")), gt)
        points[name] = pts
        print(f"{folder}/{name}: 物 {len(pts)}個 クリック位置 {pts}")

    # points.json は、ほかの人が足した写真の分を消さないように、まとめて書き直す
    lines = [f'  "{k}": {json.dumps(v)}' for k, v in sorted(points.items())]
    points_path.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")
    print(f"正解のマスクを {EVAL / 'gt'} に、クリック位置を {points_path} に保存しました")


if __name__ == "__main__":
    main()
