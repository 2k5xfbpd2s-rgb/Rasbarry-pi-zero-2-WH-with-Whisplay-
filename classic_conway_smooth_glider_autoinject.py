from time import sleep, time
import random
import sys
import os
import subprocess
import math

sys.path.append(os.path.abspath("../Driver"))
from WhisPlay import WhisPlayBoard

# --------------------------------------------------
# Hardware init
# --------------------------------------------------
board = WhisPlayBoard()
board.set_backlight(50)

WIDTH = board.LCD_WIDTH
HEIGHT = board.LCD_HEIGHT

# --------------------------------------------------
# Conway instellingen
# --------------------------------------------------
CELL = 2
GRID_W = WIDTH // CELL
GRID_H = HEIGHT // CELL

GENERATION_TIME = 0.30
FADE_STEPS = 3
START_DENSITY = 0.15
LONG_PRESS_TIME = 1.0
STALL_LIMIT = 10

# --------------------------------------------------
# Leeftijd → kleur (JOUW KEUZE)
# --------------------------------------------------
COLORS = [
    0x0000,  # 0 dood

    0x07E0,  # 1 groen
    0x07FF,  # 2 cyaan
    0x001F,  # 3 blauw
    0xF81F,  # 4 rood
    0xFFE0,  # 5 wit
]
MAX_AGE = len(COLORS) - 1

WHITE = 0xFFFF
BLACK = 0x0000

FRAMEBUFFER = bytearray(WIDTH * HEIGHT * 2)

# --------------------------------------------------
# Toon-generator (ALSA)
# --------------------------------------------------
def tick(freq=1200, dur=0.03):
    p = subprocess.Popen(
        ["speaker-test", "-t", "sine", "-f", str(freq)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    sleep(dur)
    p.terminate()

# --------------------------------------------------
# Mini font (3x5)
# --------------------------------------------------
FONT = {
    "0":["111","101","101","101","111"],
    "1":["010","110","010","010","111"],
    "2":["111","001","111","100","111"],
    "3":["111","001","111","001","111"],
    "4":["101","101","111","001","001"],
    "5":["111","100","111","001","111"],
    "6":["111","100","111","101","111"],
    "7":["111","001","001","001","001"],
    "8":["111","101","111","101","111"],
    "9":["111","101","111","001","111"],
}

# --------------------------------------------------
# Helpers
# --------------------------------------------------
def random_grid():
    return [
        [
            1 if random.random() < START_DENSITY else 0
            for _ in range(GRID_W)
        ]
        for _ in range(GRID_H)
    ]

# --------------------------------------------------
# Conway + leeftijd (VERVAGEN)
# --------------------------------------------------
def step(grid):
    new = [[0]*GRID_W for _ in range(GRID_H)]
    changed = False

    for y in range(GRID_H):
        for x in range(GRID_W):
            n = 0
            for dy in (-1,0,1):
                for dx in (-1,0,1):
                    if dx==0 and dy==0:
                        continue
                    ny, nx = y+dy, x+dx
                    if 0<=ny<GRID_H and 0<=nx<GRID_W:
                        n += grid[ny][nx] > 0

            if grid[y][x] > 0:
                if n in (2,3):
                    new[y][x] = max(grid[y][x]-1, 1)
                else:
                    new[y][x] = 0
            else:
                if n == 3:
                    new[y][x] = MAX_AGE

            if new[y][x] != grid[y][x]:
                changed = True

    return new, changed

# --------------------------------------------------
# Glider injector
# --------------------------------------------------
GLIDERS = [
    [(0,1),(1,2),(2,0),(2,1),(2,2)],
    [(0,1),(1,0),(2,0),(2,1),(2,2)],
    [(0,0),(0,1),(0,2),(1,0),(2,1)],
    [(0,1),(1,2),(1,0),(2,1),(2,0)],
]

def inject_glider(grid):
    gx = random.randint(1, GRID_W-4)
    gy = random.randint(1, GRID_H-4)
    for dx,dy in random.choice(GLIDERS):
        grid[gy+dy][gx+dx] = MAX_AGE

# --------------------------------------------------
# Digit tekenen
# --------------------------------------------------
def draw_number(n, x, y):
    for i,ch in enumerate(str(n)):
        for gy,row in enumerate(FONT[ch]):
            for gx,p in enumerate(row):
                if p=="1":
                    board.draw_pixel(x+i*4+gx, y+gy, WHITE)

# --------------------------------------------------
# Render met adem-puls
# --------------------------------------------------
def render_transition(old, new, phase, generation):
    pulse = (math.sin(generation*0.2)+1)/2

    for gy in range(GRID_H):
        py = gy*CELL
        for gx in range(GRID_W):
            a,b = old[gy][gx], new[gy][gx]

            if a==0 and b==0:
                age = 0
            elif a>0 and b>0:
                age = b
            elif a>0 and b==0:
                age = 1 if phase<0.5 else 0
            else:
                age = 1 if phase<0.5 else b

            if age>0 and pulse>0.5:
                age = min(age+1, MAX_AGE)

            color = COLORS[age]
            hi,lo = (color>>8)&0xFF, color&0xFF

            px = gx*CELL
            for dy in range(CELL):
                row = (py+dy)*WIDTH*2 + px*2
                for _ in range(CELL):
                    FRAMEBUFFER[row]=hi
                    FRAMEBUFFER[row+1]=lo
                    row+=2

    board.set_window(0,0,WIDTH,HEIGHT)
    board.draw_image(0,0,WIDTH,HEIGHT,FRAMEBUFFER)

    draw_number(generation, WIDTH-40, 4)

# --------------------------------------------------
# Main loop
# --------------------------------------------------
print("Conway – ademend kleurverloop + auto-gliders")

grid = random_grid()
generation = 0
stall_counter = 0
press_start = None

render_transition(grid, grid, 1.0, generation)

while True:
    # knop
    if board.button_pressed:
        if press_start is None:
            press_start = time()
    else:
        if press_start:
            d = time()-press_start
            press_start = None
            if d >= LONG_PRESS_TIME:
                inject_glider(grid)
                stall_counter = 0
                tick(2000,0.05)
            else:
                grid = random_grid()
                generation = 0
                stall_counter = 0
                tick(800,0.05)

    next_grid, changed = step(grid)

    stall_counter = stall_counter+1 if not changed else 0
    if stall_counter >= STALL_LIMIT:
        inject_glider(next_grid)
        stall_counter = 0
        tick(1800,0.05)

    generation += 1
    tick(1200,0.025)

    for i in range(FADE_STEPS):
        phase = i/(FADE_STEPS-1)
        render_transition(grid, next_grid, phase, generation)
        sleep(GENERATION_TIME/FADE_STEPS)

    grid = next_grid
