# VO LAM CAMERA - HAND TRACKING EDITION
# Python 3.11 | pygame | OpenCV | MediaPipe Hands
# Dieu khien chi bang 2 ban tay, khong nhan dien mat/toan than.

from pathlib import Path
import math
import random
import sys
import time

import cv2
import mediapipe as mp
import pygame

# -------------------- CAU HINH --------------------
FPS = 60
CAMERA_INDEX = 0

# Nhan dien cu chi
GESTURE_COOLDOWN = 0.45
MOVE_SMOOTHING = 0.22
HAND_DETECTION_CONFIDENCE = 0.65
HAND_TRACKING_CONFIDENCE = 0.60

pygame.init()
display_info = pygame.display.Info()
screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
WIDTH, HEIGHT = screen.get_size()
GROUND_Y = int(HEIGHT * 0.76)
UI_SCALE = min(WIDTH / 1600, HEIGHT / 900)
pygame.display.set_caption("VO LAM | GIANG HO HD")
clock = pygame.time.Clock()

FONT = pygame.font.SysFont("arial", max(22, int(27 * UI_SCALE)), bold=True)
SMALL = pygame.font.SysFont("arial", max(16, int(19 * UI_SCALE)))
TINY = pygame.font.SysFont("arial", max(14, int(16 * UI_SCALE)))
BIG = pygame.font.SysFont("arial", max(38, int(48 * UI_SCALE)), bold=True)
TITLE = pygame.font.SysFont("arial", max(34, int(43 * UI_SCALE)), bold=True)

# Bang mau
BG_TOP = (8, 17, 34)
BG_BOTTOM = (20, 36, 58)
PANEL = (14, 29, 49)
PANEL_LIGHT = (24, 46, 70)
GOLD = (245, 194, 92)
GOLD_BRIGHT = (255, 222, 145)
CYAN = (77, 213, 224)
RED = (235, 91, 98)
GREEN = (90, 215, 150)
WHITE = (239, 245, 250)
MUTED = (153, 174, 194)
PURPLE = (165, 135, 245)

# -------------------- CAMERA + MEDIAPIPE HANDS --------------------
cap = cv2.VideoCapture(CAMERA_INDEX)
if not cap.isOpened():
    pygame.quit()
    raise SystemExit(
        "Khong mo duoc webcam. Hay dong Zoom/Teams va kiem tra quyen Camera. "
        "Neu co nhieu camera, thu CAMERA_INDEX = 1."
    )

mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils
hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=2,
    model_complexity=1,
    min_detection_confidence=HAND_DETECTION_CONFIDENCE,
    min_tracking_confidence=HAND_TRACKING_CONFIDENCE,
)

# -------------------- HE THONG 3 KHU VUC x 5 MAN --------------------
REGIONS = [
    {"name": "THANH TRUC COC", "desc": "Rung truc, thac nuoc va co lau", "bg": "vo_lam_khu_vuc_1.jpg"},
    {"name": "DAO HOA SON", "desc": "Dao hoa, co tu va kiem tran", "bg": "vo_lam_khu_vuc_2.jpg"},
    {"name": "TUYET SON - MA VUC", "desc": "Tuyet son lanh gia va ma vuc", "bg": "vo_lam_khu_vuc_3.jpg"},
]
LEVEL_NAMES = ["Ngoai vi", "Duong nui", "Bi canh", "Tong dan", "Trum khu vuc"]
selected_region = 0
selected_level = 0
menu_mode = True
level_cleared = False
region_backgrounds = []
for region in REGIONS:
    try:
        im = pygame.image.load(str(Path(__file__).resolve().parent / region["bg"])).convert()
        region_backgrounds.append(pygame.transform.smoothscale(im, (WIDTH, HEIGHT)))
    except (pygame.error, OSError):
        region_backgrounds.append(None)

# -------------------- GAME STATE --------------------
player = pygame.Rect(int(WIDTH * .20), GROUND_Y - int(HEIGHT * .30),
                      int(190 * UI_SCALE), int(285 * UI_SCALE))
player_x = float(player.x)
player_health = 100
score = 0
attack_flash = 0
attack_label = "SAN SANG"
last_gesture_time = 0.0
last_left_fist = False
last_right_fist = False
last_open_both = False
hand_status = "Dua hai ban tay vao khung hinh"
hand_count = 0
camera_surface = None
camera_ok = False
message = "Giu ban tay trong khung camera de bat dau"
message_timer = 3.0
enemy_hit_flash = 0

enemies = [
    {"rect": pygame.Rect(int(WIDTH * .68), GROUND_Y - int(HEIGHT * .19),
                         int(78 * UI_SCALE), int(128 * UI_SCALE)), "hp": 3, "alive": True, "phase": 0.0},
    {"rect": pygame.Rect(int(WIDTH * .84), GROUND_Y - int(HEIGHT * .19),
                         int(78 * UI_SCALE), int(128 * UI_SCALE)), "hp": 3, "alive": True, "phase": 1.5},
]

particles = []
stars = [(random.randrange(WIDTH), random.randrange(40, GROUND_Y - 30),
          random.choice([1, 1, 2])) for _ in range(90)]

BASE_DIR = Path(__file__).resolve().parent
BACKGROUND_PATH = BASE_DIR / "vo_lam_hd_background.png"
background_image = None
try:
    background_image = pygame.image.load(str(BACKGROUND_PATH)).convert()
    background_image = pygame.transform.smoothscale(background_image, (WIDTH, HEIGHT))
except (pygame.error, OSError):
    background_image = None

# Bo sprite nhan vat 4 cot x 2 hang, duoc tao rieng cho game.
SPRITE_PATH = BASE_DIR / "vo_lam_kiem_khach_sheet.png"
hero_idle_frames = []
hero_attack_frames = []
try:
    sheet = pygame.image.load(str(SPRITE_PATH)).convert_alpha()
    cell_w, cell_h = sheet.get_width() // 4, sheet.get_height() // 2
    for row in range(2):
        for col in range(4):
            cell = sheet.subsurface((col * cell_w, row * cell_h, cell_w, cell_h)).copy()
            # Cat phan trong suot xung quanh nhan vat de sprite gon hon.
            bounds = cell.get_bounding_rect(min_alpha=12)
            if bounds.width > 0 and bounds.height > 0:
                cell = cell.subsurface(bounds).copy()
            if row == 0:
                hero_idle_frames.append(cell)
            else:
                hero_attack_frames.append(cell)
except (pygame.error, OSError, ValueError):
    hero_idle_frames = []
    hero_attack_frames = []

active_skill = None
skill_timer = 0.0
skill_duration = 0.9
hero_anim_time = 0.0
move_direction = 0
portal_pulse = 0.0
level_transition_lock = 0.0

petals = [{"x": random.randrange(WIDTH), "y": random.randrange(HEIGHT),
           "speed": random.uniform(18, 55), "drift": random.uniform(-22, 22),
           "size": random.randint(2, 5), "phase": random.random() * math.tau}
          for _ in range(55)]


def draw_text(text, x, y, color=WHITE, font=FONT):
    surface = font.render(str(text), True, color)
    screen.blit(surface, (x, y))
    return surface.get_width()


def rounded_rect(surface, color, rect, radius=14, width=0):
    pygame.draw.rect(surface, color, rect, border_radius=radius, width=width)



def draw_background():
    selected_bg = region_backgrounds[selected_region] if region_backgrounds else None
    if selected_bg is not None:
        screen.blit(selected_bg, (0, 0))
    elif background_image is not None:
        screen.blit(background_image, (0, 0))
    else:
        screen.fill((14, 22, 48))
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((5, 9, 24, 38))
    screen.blit(shade, (0, 0))
    for petal in petals:
        petal["y"] += petal["speed"] / FPS
        petal["x"] += (petal["drift"] + math.sin(petal["phase"] + petal["y"] * .012) * 12) / FPS
        if petal["y"] > HEIGHT + 10:
            petal["y"], petal["x"] = -10, random.randrange(WIDTH)
        if petal["x"] < -10: petal["x"] = WIDTH + 10
        elif petal["x"] > WIDTH + 10: petal["x"] = -10
        pygame.draw.ellipse(screen, (255, 190, 220),
            (int(petal["x"]), int(petal["y"]), petal["size"] * 2, petal["size"]))

def add_burst(x, y, color, amount=14):
    for _ in range(amount):
        angle = random.random() * math.tau
        speed = random.uniform(70, 240)
        particles.append({
            "x": float(x), "y": float(y),
            "vx": math.cos(angle) * speed,
            "vy": math.sin(angle) * speed,
            "life": random.uniform(0.25, 0.55),
            "max_life": 0.55,
            "color": color,
            "radius": random.randint(2, 5),
        })


def draw_particles(dt):
    for p in particles[:]:
        p["life"] -= dt
        p["x"] += p["vx"] * dt
        p["y"] += p["vy"] * dt
        p["vy"] += 220 * dt
        if p["life"] <= 0:
            particles.remove(p)
            continue
        alpha_ratio = max(0, p["life"] / p["max_life"])
        radius = max(1, int(p["radius"] * alpha_ratio))
        pygame.draw.circle(screen, p["color"], (int(p["x"]), int(p["y"])), radius)


def finger_is_up(lm, tip, pip):
    # Trong anh webcam lat guong, y nho hon nghia la dau ngon tay cao hon khop.
    return lm[tip].y < lm[pip].y - 0.035


def classify_hand(hand_landmarks):
    lm = hand_landmarks.landmark
    # Chi can biet nam tay hay mo long ban tay; khong su dung mat/co the.
    index_up = finger_is_up(lm, 8, 6)
    middle_up = finger_is_up(lm, 12, 10)
    ring_up = finger_is_up(lm, 16, 14)
    pinky_up = finger_is_up(lm, 20, 18)
    extended = sum([index_up, middle_up, ring_up, pinky_up])
    fist = extended <= 1
    open_palm = extended >= 3
    return fist, open_palm, extended


def draw_hand_landmarks(frame, results):
    if not results.multi_hand_landmarks:
        return
    for hand_lms in results.multi_hand_landmarks:
        mp_draw.draw_landmarks(
            frame, hand_lms, mp_hands.HAND_CONNECTIONS,
            mp_draw.DrawingSpec(color=(80, 220, 235), thickness=2, circle_radius=3),
            mp_draw.DrawingSpec(color=(255, 205, 110), thickness=2),
        )


def do_attack(kind):
    global score, attack_flash, attack_label, message, message_timer
    global active_skill, skill_timer, skill_duration
    attack_flash = 0.42
    attack_label = kind
    if "PHUONG" in kind or "PHUONG HOANG" in kind:
        active_skill = "phoenix"
    elif "KIEM VU" in kind:
        active_skill = "sword_rain"
    elif "KIEM TRAN" in kind:
        active_skill = "sword_field"
    else:
        active_skill = "blue" if "KIEM" in kind else "fire" if "RONG" in kind else "lightning"
    skill_timer = 1.35 if active_skill in ("phoenix", "sword_rain", "sword_field") else (0.95 if active_skill != "lightning" else 1.15)
    skill_duration = skill_timer
    message_timer = 1.1

    # Sat thuong theo tung ky nang; tuyet ky manh hon.
    damage = {"blue": 1, "fire": 2, "lightning": 3, "phoenix": 4, "sword_rain": 3, "sword_field": 5}[active_skill]
    candidates = [e for e in enemies if e["alive"]]
    if candidates:
        target = min(candidates, key=lambda e: abs(e["rect"].centerx - player.centerx))
        if abs(target["rect"].centerx - player.centerx) < int(520 * UI_SCALE):
            target["hp"] -= damage
            score += 15 * damage
            color = CYAN if active_skill in ("blue", "sword_rain", "sword_field") else (255, 120, 45) if active_skill in ("fire", "phoenix") else (175, 205, 255)
            add_burst(target["rect"].centerx, target["rect"].centery, color, 26 if damage > 1 else 18)
            if target["hp"] <= 0:
                target["alive"] = False
                score += 50
                message = "HA GUC DOI THU! +50"
            else:
                message = f"TRUNG DON! -{damage} HP"
        else:
            message = "Chua o gan doi thu!"
    else:
        message = "Chien truong da sach!"
    message_timer = 1.2


def build_level_enemies():
    # Moi man tang so luong, mau va sat thuong cua quai; man 5 co trum.
    count = 2 + selected_level + (1 if selected_level == 4 else 0)
    if selected_level == 4:
        count = 1 + selected_region
    result = []
    for i in range(count):
        x = int(WIDTH * (0.60 + 0.34 * (i + 1) / (count + 1)))
        hp = 2 + selected_level + selected_region
        if selected_level == 4:
            hp = 12 + selected_region * 4
        size_w = int((90 if selected_level == 4 else 76) * UI_SCALE)
        size_h = int((150 if selected_level == 4 else 126) * UI_SCALE)
        result.append({"rect": pygame.Rect(x, GROUND_Y-size_h, size_w, size_h),
                       "hp": hp, "max_hp": hp, "alive": True, "phase": i*0.7})
    return result


def draw_level_menu():
    draw_background()
    veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    veil.fill((4, 9, 22, 190))
    screen.blit(veil, (0, 0))
    title = BIG.render("VO LAM GIANG HO", True, GOLD_BRIGHT)
    screen.blit(title, (WIDTH//2-title.get_width()//2, int(HEIGHT*.12)))
    sub = FONT.render("CHON KHU VUC VA MAN CHOI", True, WHITE)
    screen.blit(sub, (WIDTH//2-sub.get_width()//2, int(HEIGHT*.22)))
    panel_w, panel_h = int(WIDTH*.72), int(HEIGHT*.47)
    px, py = (WIDTH-panel_w)//2, int(HEIGHT*.31)
    rounded_rect(screen, (12,22,42), (px,py,panel_w,panel_h), 22)
    pygame.draw.rect(screen, GOLD, (px,py,panel_w,panel_h), 3, border_radius=22)
    for i, region in enumerate(REGIONS):
        yy = py + int((i+.5)*panel_h/3)
        color = GOLD_BRIGHT if i == selected_region else MUTED
        draw_text(f"{i+1}. {region['name']}", px+int(panel_w*.06), yy-int(20*UI_SCALE), color, FONT)
        draw_text(region['desc'], px+int(panel_w*.40), yy-int(18*UI_SCALE), WHITE, SMALL)
    ly = py + panel_h + int(25*UI_SCALE)
    draw_text("CHON MAN: F1  F2  F3  F4  F5", px+int(30*UI_SCALE), ly, CYAN, FONT)
    draw_text(f"MAN {selected_level+1}/5 - {LEVEL_NAMES[selected_level]}", px+int(30*UI_SCALE), ly+int(42*UI_SCALE), GOLD_BRIGHT, FONT)
    hint = "1-3: KHU VUC   |   F1-F5: MAN   |   ENTER: BAT DAU"
    hs = SMALL.render(hint, True, WHITE)
    screen.blit(hs, (WIDTH//2-hs.get_width()//2, HEIGHT-int(65*UI_SCALE)))

def reset_game():
    global player_health, score, player_x, message, message_timer, enemies, level_cleared
    player_health = 100
    score = 0
    player_x = float(WIDTH * .20)
    player.x = int(player_x)
    enemies = build_level_enemies()
    level_cleared = False
    message = f"{REGIONS[selected_region]['name']} - MAN {selected_level+1}"
    message_timer = 2.0



def draw_player():
    global hero_anim_time
    x, y, w, h = player
    hero_anim_time += 1 / FPS
    pygame.draw.ellipse(screen, (7, 10, 22),
                        (int(x + w*.12), int(GROUND_Y - 20*UI_SCALE), int(w*.78), int(25*UI_SCALE)))

    # Aura xanh quanh nhan vat, sang manh hon khi tung chieu.
    aura = pygame.Surface((int(w*1.35), int(h*1.18)), pygame.SRCALPHA)
    pulse = 35 + int(18 * (0.5 + 0.5 * math.sin(hero_anim_time * 4)))
    pygame.draw.ellipse(aura, (50, 155, 255, pulse), aura.get_rect().inflate(-18, -12))
    screen.blit(aura, (int(x - w*.16), int(y - h*.05)))

    if hero_idle_frames:
        if attack_flash > 0 and hero_attack_frames:
            frame_index = min(3, int((skill_duration - skill_timer) / max(skill_duration, .01) * 4))
            sprite = hero_attack_frames[frame_index]
        else:
            sprite = hero_idle_frames[int(hero_anim_time * 3) % len(hero_idle_frames)]
        target_h = int(h * 1.12)
        ratio = target_h / max(1, sprite.get_height())
        target_w = int(sprite.get_width() * ratio)
        sprite = pygame.transform.smoothscale(sprite, (target_w, target_h))
        # Dat chan nhan vat dung tren mat dat.
        # Lao nguoi ve truoc khi chem, sau do thu nguoi lai tao cam giac don danh co luc.
        lunge = 0
        if attack_flash > 0 and skill_duration > 0:
            attack_progress = 1 - skill_timer / max(skill_duration, .01)
            lunge = int(math.sin(min(1.0, attack_progress) * math.pi) * 34 * UI_SCALE)
        screen.blit(sprite, (int(x + w*.50 - target_w*.50 + lunge), int(GROUND_Y - target_h + 8*UI_SCALE)))
    else:
        # Phuong an du phong neu khong co file sprite.
        rounded_rect(screen, (20, 39, 65), (int(x+w*.25), int(y+h*.3), int(w*.5), int(h*.5)), 12)
        pygame.draw.circle(screen, (225, 185, 150), (int(x+w*.5), int(y+h*.18)), int(w*.16))
        pygame.draw.line(screen, (70, 150, 240), (int(x+w*.7), int(y+h*.42)), (int(x+w*1.2), int(y+h*.12)), 5)


def draw_skill_effects():
    if not active_skill or skill_timer <= 0:
        return
    progress = 1 - skill_timer / max(skill_duration, .01)
    alpha = max(0, min(255, int(255 * (1 - progress))))
    sx = player.centerx + int(player.width * .35)
    sy = player.y + int(player.height * .48)
    layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)

    if active_skill == "blue":
        reach = int((250 + 260 * progress) * UI_SCALE)
        rect = pygame.Rect(sx - int(30*UI_SCALE), sy - int(130*UI_SCALE), reach, int(220*UI_SCALE))
        pygame.draw.arc(layer, (45, 155, 255, alpha), rect, math.radians(205), math.radians(345), max(8, int(22*UI_SCALE)))
        pygame.draw.arc(layer, (190, 240, 255, alpha), rect.inflate(-18, -18), math.radians(205), math.radians(345), max(3, int(7*UI_SCALE)))
        for _ in range(3):
            px = sx + random.randint(30, max(31, reach))
            py = sy + random.randint(-80, 80)
            pygame.draw.circle(layer, (90, 205, 255, alpha), (px, py), random.randint(2, 5))

    elif active_skill == "fire":
        # Rong lua uon luon theo duong song, dau rong co mieng va mat sang.
        points = []
        length = int((300 + 300 * progress) * UI_SCALE)
        for i in range(34):
            t = i / 33
            px = sx + int(t * length)
            py = sy + int(math.sin(t * 10 + progress * 8) * 48 * UI_SCALE)
            points.append((px, py))
        if len(points) > 1:
            pygame.draw.lines(layer, (255, 75, 20, alpha), False, points, max(18, int(38*UI_SCALE)))
            pygame.draw.lines(layer, (255, 185, 55, alpha), False, points, max(8, int(19*UI_SCALE)))
            pygame.draw.lines(layer, (255, 245, 170, alpha), False, points, max(3, int(6*UI_SCALE)))
        head = points[-1]
        pygame.draw.circle(layer, (255, 90, 20, alpha), head, int(28*UI_SCALE))
        pygame.draw.circle(layer, (255, 220, 100, alpha), head, int(14*UI_SCALE))
        pygame.draw.polygon(layer, (255, 130, 35, alpha), [head, (head[0]+int(42*UI_SCALE), head[1]-int(15*UI_SCALE)), (head[0]+int(35*UI_SCALE), head[1]+int(15*UI_SCALE))])

    elif active_skill == "lightning":
        for bolt in range(4):
            x0 = sx + int(bolt * 55 * UI_SCALE)
            y0 = int(HEIGHT * .12)
            pts = [(x0, y0)]
            for step in range(1, 9):
                pts.append((x0 + random.randint(-55, 55), y0 + int(step * HEIGHT * .075)))
            pygame.draw.lines(layer, (90, 165, 255, alpha), False, pts, max(8, int(13*UI_SCALE)))
            pygame.draw.lines(layer, (235, 250, 255, alpha), False, pts, max(3, int(5*UI_SCALE)))
        pygame.draw.circle(layer, (110, 180, 255, alpha//3), (sx+int(180*UI_SCALE), sy), int(125*UI_SCALE))

    elif active_skill == "phoenix":
        # Phuong hoang lua bay len va lao ve phia truoc.
        t = min(1.0, progress)
        cx = sx + int((120 + 420*t) * UI_SCALE)
        cy = sy - int((80 + 115*math.sin(t*math.pi)) * UI_SCALE)
        pygame.draw.ellipse(layer, (255, 95, 25, alpha), (cx-int(75*UI_SCALE), cy-int(35*UI_SCALE), int(150*UI_SCALE), int(70*UI_SCALE)))
        pygame.draw.polygon(layer, (255, 175, 55, alpha), [(cx-int(65*UI_SCALE),cy),(cx-int(15*UI_SCALE),cy-int(75*UI_SCALE)),(cx+int(5*UI_SCALE),cy-int(25*UI_SCALE)),(cx+int(70*UI_SCALE),cy-int(55*UI_SCALE)),(cx+int(35*UI_SCALE),cy+int(8*UI_SCALE)),(cx-int(35*UI_SCALE),cy+int(25*UI_SCALE))])
        pygame.draw.circle(layer, (255, 240, 170, alpha), (cx,cy), int(13*UI_SCALE))
        for _ in range(12):
            px = cx + random.randint(-65,65); py = cy + random.randint(-40,40)
            pygame.draw.circle(layer, (255, random.randint(90,220), 35, alpha), (px,py), random.randint(2,6))

    elif active_skill == "sword_rain":
        # Nhieu luong kiem quang roi tu tren xuong.
        for i in range(9):
            t = (i/9 + progress*1.7) % 1.0
            px = sx + int((100+i*48)*UI_SCALE)
            y1 = int((HEIGHT*.12) + t*(HEIGHT*.53))
            pygame.draw.line(layer, (105,195,255,alpha), (px,y1-int(75*UI_SCALE)), (px-int(24*UI_SCALE),y1+int(25*UI_SCALE)), max(3,int(7*UI_SCALE)))
            pygame.draw.line(layer, (235,250,255,alpha), (px,y1-int(75*UI_SCALE)), (px-int(24*UI_SCALE),y1+int(25*UI_SCALE)), max(1,int(2*UI_SCALE)))

    elif active_skill == "sword_field":
        # Tran kiem xanh mo rong quanh muc tieu.
        radius = int((45 + progress*210)*UI_SCALE)
        center = (min(WIDTH-int(40*UI_SCALE), sx+int(280*UI_SCALE)), sy)
        pygame.draw.circle(layer, (70,175,255,alpha), center, radius, max(3,int(9*UI_SCALE)))
        pygame.draw.circle(layer, (210,245,255,alpha), center, int(radius*.72), max(2,int(4*UI_SCALE)))
        for i in range(12):
            a = i*math.tau/12 + progress*2
            x2 = center[0] + int(math.cos(a)*radius)
            y2 = center[1] + int(math.sin(a)*radius)
            pygame.draw.line(layer, (150,220,255,alpha), (center[0],center[1]), (x2,y2), max(2,int(4*UI_SCALE)))

    screen.blit(layer, (0, 0))

def draw_portal():
    # Cong sang man chi mo khi da danh bai het quai.
    global portal_pulse
    portal_pulse += 1/FPS
    x = WIDTH - int(125*UI_SCALE)
    y = GROUND_Y - int(210*UI_SCALE)
    glow = pygame.Surface((int(170*UI_SCALE), int(250*UI_SCALE)), pygame.SRCALPHA)
    pulse = int(35 + 25*(.5+.5*math.sin(portal_pulse*4)))
    pygame.draw.ellipse(glow, (60,190,255,pulse), glow.get_rect().inflate(-25,-10))
    screen.blit(glow, (x-int(75*UI_SCALE), y-int(20*UI_SCALE)))
    pygame.draw.ellipse(screen, (35,115,190), (x-int(48*UI_SCALE),y,int(96*UI_SCALE),int(190*UI_SCALE)), max(4,int(9*UI_SCALE)))
    pygame.draw.ellipse(screen, (160,230,255), (x-int(34*UI_SCALE),y+int(12*UI_SCALE),int(68*UI_SCALE),int(165*UI_SCALE)), max(2,int(4*UI_SCALE)))
    draw_text("CONG QUA MAN" if all(not e["alive"] for e in enemies) else "HA GUC QUAI DE MO CONG", x-int(110*UI_SCALE), y-int(35*UI_SCALE), GOLD_BRIGHT, TINY)

def advance_level():
    global selected_region, selected_level, menu_mode, level_transition_lock, player_x
    if selected_level < 4:
        selected_level += 1
    elif selected_region < 2:
        selected_region += 1
        selected_level = 0
    else:
        menu_mode = True
        selected_region = 0
        selected_level = 0
        level_transition_lock = 0
        return
    reset_game()
    level_transition_lock = 1.2
    player.x = int(WIDTH*.12)
    player_x = float(player.x)


def draw_enemy(enemy):
    r=enemy["rect"]; x,y,w,h=r
    P=lambda px,py:(int(px),int(py))
    pygame.draw.ellipse(screen,(8,12,22),(int(x-w*.15),int(GROUND_Y-14),int(w*1.3),20))
    cloak=[P(x+w*.18,y+h*.30),P(x+w*.82,y+h*.30),P(x+w*.96,y+h*.90),P(x+w*.08,y+h*.90)]
    pygame.draw.polygon(screen,(72,34,43),cloak)
    rounded_rect(screen,(104,57,49),(int(x+w*.22),int(y+h*.30),int(w*.56),int(h*.48)),int(10*UI_SCALE))
    pygame.draw.line(screen,(194,145,77),P(x+w*.20,y+h*.55),P(x+w*.80,y+h*.55),3)
    pygame.draw.circle(screen,(205,157,123),P(x+w*.50,y+h*.18),int(w*.22))
    pygame.draw.polygon(screen,(55,42,34),[P(x+w*.05,y+h*.17),P(x+w*.50,y+h*.02),
        P(x+w*.95,y+h*.17),P(x+w*.78,y+h*.23),P(x+w*.20,y+h*.23)])
    pygame.draw.line(screen,(217,176,103),P(x+w*.12,y+h*.18),P(x+w*.88,y+h*.18),3)
    pygame.draw.line(screen,(174,205,220),P(x+w*.78,y+h*.50),P(x+w*1.18,y+h*.24),max(3,int(4*UI_SCALE)))
    bar_w=w*1.2
    rounded_rect(screen,(15,13,22),(int(x-w*.1),int(y-h*.12),int(bar_w),int(10*UI_SCALE)),5)
    rounded_rect(screen,(210,65,76),(int(x-w*.07),int(y-h*.10),int(bar_w*.94*max(0,enemy["hp"])/3),int(6*UI_SCALE)),4)

def draw_hud():
    # Ho so nhan vat
    panel=(10,10,int(500*UI_SCALE),int(142*UI_SCALE))
    rounded_rect(screen,(13,18,36),panel,int(18*UI_SCALE))
    pygame.draw.rect(screen,(218,166,79),panel,max(2,int(3*UI_SCALE)),border_radius=int(18*UI_SCALE))
    pygame.draw.circle(screen,(115,55,48),(int(82*UI_SCALE),int(81*UI_SCALE)),int(55*UI_SCALE))
    pygame.draw.circle(screen,(244,190,95),(int(82*UI_SCALE),int(81*UI_SCALE)),int(51*UI_SCALE),max(2,int(4*UI_SCALE)))
    draw_text("VO HIEP",int(150*UI_SCALE),int(23*UI_SCALE),GOLD_BRIGHT,BIG)
    draw_text("CAP 1  |  KIEM KHACH",int(153*UI_SCALE),int(70*UI_SCALE),WHITE,SMALL)
    bx,by=int(150*UI_SCALE),int(105*UI_SCALE); bw,bh=int(300*UI_SCALE),int(17*UI_SCALE)
    rounded_rect(screen,(52,20,28),(bx,by,bw,bh),8)
    rounded_rect(screen,(205,55,65),(bx,by,bw*max(0,player_health)/100,bh),8)
    pygame.draw.rect(screen,(255,206,119),(bx,by,bw,bh),1,border_radius=8)
    draw_text(f"SINH LUC {int(player_health)}/100",bx+bw+8,by-3,WHITE,TINY)

    title=TITLE.render("VO LAM GIANG HO",True,(255,214,131))
    screen.blit(title,(WIDTH//2-title.get_width()//2,int(22*UI_SCALE)))

    cam_w,cam_h=int(360*UI_SCALE),int(203*UI_SCALE)
    cam_x=WIDTH-cam_w-int(25*UI_SCALE); cam_y=int(22*UI_SCALE)
    panel_cam=(int(cam_x-8*UI_SCALE),int(cam_y-8*UI_SCALE),
               int(cam_w+16*UI_SCALE),int(cam_h+45*UI_SCALE))
    rounded_rect(screen,(13,18,36),panel_cam,14)
    pygame.draw.rect(screen,(220,174,91),panel_cam,3,border_radius=14)
    if camera_surface is not None:
        screen.blit(pygame.transform.smoothscale(camera_surface,(cam_w,cam_h)),(cam_x,cam_y))
    else:
        draw_text("DANG KET NOI CAMERA",cam_x+20,cam_y+70,GOLD,SMALL)
    draw_text("CAMERA - DIEU KHIEN BANG HAI TAY",cam_x,cam_y+cam_h+8,GOLD_BRIGHT,TINY)

    qx,qy=int(25*UI_SCALE),int(180*UI_SCALE); qw,qh=int(350*UI_SCALE),int(145*UI_SCALE)
    rounded_rect(screen,(16,16,29),(qx,qy,qw,qh),14)
    pygame.draw.rect(screen,(212,163,78),(qx,qy,qw,qh),2,border_radius=14)
    draw_text(f"KHU VUC {selected_region+1}: {REGIONS[selected_region]['name']}",qx+18,qy+12,GOLD,FONT)
    defeated=sum(1 for e in enemies if not e["alive"])
    draw_text(f"MAN {selected_level+1}/5: {LEVEL_NAMES[selected_level]}",qx+18,qy+48,WHITE,SMALL)
    draw_text(f"Danh bai ke dich ({defeated}/{len(enemies)})",qx+18,qy+82,WHITE,SMALL)
    draw_text(f"DIEM THUONG: {100+selected_level*50} vang",qx+18,qy+112,GOLD_BRIGHT,TINY)
    draw_text(f"DIEM: {score:06d}",int(WIDTH*.43),int(HEIGHT*.16),GOLD_BRIGHT,FONT)
    if attack_flash>0:
        draw_text("LIEN KICH!",int(WIDTH*.73),int(HEIGHT*.32),GOLD_BRIGHT,BIG)

    strip_h=int(72*UI_SCALE); strip_y=HEIGHT-strip_h-int(14*UI_SCALE)
    strip=(int(20*UI_SCALE),strip_y,WIDTH-int(40*UI_SCALE),strip_h)
    rounded_rect(screen,(10,12,25),strip,14)
    pygame.draw.rect(screen,(196,151,79),strip,2,border_radius=14)
    draw_text("TAY VE PHAI: DI SANG PHAI  |  TAY VE TRAI: DI SANG TRAI  |  NAM TAY: TAN CONG",
              int(45*UI_SCALE),strip_y+int(14*UI_SCALE),GOLD_BRIGHT,SMALL)
    draw_text("J/K/L: 3 CHIEU CO BAN | U: PHUONG HOANG | I: KIEM VU | O: KIEM TRAN", int(45*UI_SCALE),strip_y+int(43*UI_SCALE),MUTED,TINY)

facing_right = True
running = True

try:
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.04)
        now = time.time()

        # -------- DOC CAMERA, CHI NHAN DIEN BAN TAY --------
        ok, frame = cap.read()
        action_to_run = None
        move_direction = 0
        left_fist = False
        right_fist = False
        both_open = False
        hand_count = 0

        if ok:
            camera_ok = True
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = hands.process(rgb)

            if result.multi_hand_landmarks:
                hand_count = len(result.multi_hand_landmarks)
                handedness = result.multi_handedness or []

                centers = []
                for i, hand_lms in enumerate(result.multi_hand_landmarks):
                    draw_hand_landmarks(frame, type("R", (), {"multi_hand_landmarks": [hand_lms]})())
                    fist, open_palm, extended = classify_hand(hand_lms)
                    label = "Unknown"
                    if i < len(handedness):
                        label = handedness[i].classification[0].label

                    lm = hand_lms.landmark
                    centers.append(lm[9].x)

                    # Anh da lat guong, nhan dang handedness cua MediaPipe co the doi theo camera.
                    if label == "Left":
                        left_fist = fist
                    elif label == "Right":
                        right_fist = fist

                    # Danh dau trang thai ngay tren khung camera
                    h, w, _ = frame.shape
                    cx, cy = int(lm[9].x * w), int(lm[9].y * h)
                    cv2.putText(frame, f"{label}: {'FIST' if fist else 'OPEN' if open_palm else 'HAND'}",
                                (max(5, cx - 55), max(22, cy - 18)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.48, (80, 230, 240), 2)

                # Dung vi tri ban tay trai de di chuyen nhan vat.
                # X camera: 0 ben trai, 1 ben phai.
                if centers:
                    avg_x = sum(centers) / len(centers)
                    # Dua tay ve phia phai/trai khung camera de di chuyen nhu game di canh.
                    if avg_x > 0.66:
                        move_direction = 1
                    elif avg_x < 0.34:
                        move_direction = -1
                    else:
                        move_direction = 0

                # Moi phan tu trong result.multi_hand_landmarks da la mot ban tay.
                # Khong truy cap h.multi_hand_landmarks[0] vi thuoc tinh do khong ton tai.
                both_open = hand_count == 2 and all(
                    classify_hand(hand_lms)[1]
                    for hand_lms in result.multi_hand_landmarks
                )
                hand_status = "Da thay 2 ban tay" if hand_count == 2 else "Hay dua them ban tay con lai vao hinh"

            else:
                hand_status = "Chua thay ban tay - dua tay vao camera"

            small_frame = cv2.resize(frame, (308, 173))
            small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
            camera_surface = pygame.surfarray.make_surface(small_frame.swapaxes(0, 1))
        else:
            camera_ok = False
            hand_status = "Khong doc duoc webcam"

        # -------- SU KIEN BAN PHIM --------
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_r:
                    reset_game()
                elif event.key == pygame.K_n and not menu_mode and all(not e["alive"] for e in enemies):
                    if selected_level < 4:
                        selected_level += 1
                    elif selected_region < 2:
                        selected_region += 1
                        selected_level = 0
                    else:
                        selected_region = 0
                        selected_level = 0
                    reset_game()
                elif event.key == pygame.K_F11:
                    pygame.display.toggle_fullscreen()
                elif event.key == pygame.K_j:
                    action_to_run = "KIEM KHI XANH"
                elif event.key == pygame.K_k:
                    action_to_run = "RONG LUA"
                elif event.key == pygame.K_l:
                    action_to_run = "LOI DIEN"
                elif event.key == pygame.K_u:
                    action_to_run = "PHUONG HOANG LUA"
                elif event.key == pygame.K_i:
                    action_to_run = "KIEM VU"
                elif event.key == pygame.K_o:
                    action_to_run = "KIEM TRAN"
                elif menu_mode and event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    selected_region = event.key - pygame.K_1
                elif menu_mode and event.key in (pygame.K_F1, pygame.K_F2, pygame.K_F3, pygame.K_F4, pygame.K_F5):
                    selected_level = event.key - pygame.K_F1
                elif menu_mode and event.key == pygame.K_RETURN:
                    menu_mode = False
                    reset_game()
                elif not menu_mode and event.key == pygame.K_m:
                    menu_mode = True

        if menu_mode:
            draw_level_menu()
            pygame.display.flip()
            continue

        # -------- PHAT HIEN CU CHI MOI (CANH LEN) --------
        if now - last_gesture_time >= GESTURE_COOLDOWN:
            if both_open and not last_open_both:
                action_to_run = "LOI DIEN"
                last_gesture_time = now
            elif left_fist and not last_left_fist:
                action_to_run = "KIEM KHI XANH"
                last_gesture_time = now
            elif right_fist and not last_right_fist:
                action_to_run = "RONG LUA"
                last_gesture_time = now

        if action_to_run:
            do_attack(action_to_run)

        last_left_fist = left_fist
        last_right_fist = right_fist
        last_open_both = both_open

        # -------- DI CHUYEN VA QUA MAN TAI CUOI BAN DO --------
        if level_transition_lock > 0:
            level_transition_lock = max(0, level_transition_lock-dt)
        move_speed = 430 * UI_SCALE
        if move_direction and player_health > 0 and level_transition_lock <= 0:
            player_x += move_direction * move_speed * dt
            player_x = max(20, min(WIDTH-player.width-int(45*UI_SCALE), player_x))
            player.x = int(player_x)
        if all(not e["alive"] for e in enemies) and player.right >= WIDTH-int(180*UI_SCALE) and level_transition_lock <= 0:
            message = "DA DEN CONG - DANG SANG MAN MOI"
            advance_level()

        # -------- DOI THU DI CHUYEN / TAN CONG --------
        for enemy in enemies:
            if enemy["alive"]:
                if enemy["rect"].centerx < player.centerx:
                    enemy["rect"].x += max(1, int(95 * UI_SCALE * dt))
                elif enemy["rect"].centerx > player.centerx:
                    enemy["rect"].x -= max(1, int(95 * UI_SCALE * dt))
                if enemy["rect"].colliderect(player):
                    player_health = max(0, player_health - 7 * dt)

        if attack_flash > 0:
            attack_flash = max(0, attack_flash - dt)
        if skill_timer > 0:
            skill_timer = max(0, skill_timer - dt)
        if message_timer > 0:
            message_timer -= dt
        else:
            message = "Giu tay trong khung hinh | Nam tay de tan cong"

        # -------- VE GAME --------
        draw_background()
        draw_portal()
        for enemy in enemies:
            if enemy["alive"]:
                draw_enemy(enemy)
        draw_player()
        draw_skill_effects()
        draw_particles(dt)
        draw_hud()

        if player_health <= 0:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 175))
            screen.blit(overlay, (0, 0))
            draw_text("BAN DA THAT BAI", WIDTH // 2 - 155, HEIGHT // 2 - 45, RED, BIG)
            draw_text("Nhan R de choi lai", WIDTH // 2 - 95, HEIGHT // 2 + 10, WHITE, FONT)

        if all(not e["alive"] for e in enemies):
            draw_text("CHIEN THANG!", WIDTH // 2 - 170, int(HEIGHT * .43), GOLD_BRIGHT, BIG)
            draw_text("Hay di chuyen sang CUOI BAN DO de vao CONG qua man!", WIDTH//2-int(300*UI_SCALE), int(HEIGHT*.52), WHITE, FONT)

        pygame.display.flip()

finally:
    cap.release()
    hands.close()
    pygame.quit()
    cv2.destroyAllWindows()
    sys.exit()
