import pygame
import sys
import math
import numpy as np
import colorsys

pygame.init()

# Display configuration
WHEEL_AREA = 640
WHEEL_RADIUS = 280
CENTER = (WHEEL_AREA // 2, WHEEL_AREA // 2)
PIXEL_STEP = 4  # Block size for fast rendering (set to 2 for sharper wheel)

WIDTH = WHEEL_AREA
HEIGHT = WHEEL_AREA + 95

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("8-bit HSV Colour Wheel Tester")

font = pygame.font.SysFont("consolas", 16)

LEVELS = (
    (0, 21, 42, 63),
    (0, 42, 84, 127),
    (0, 63, 127, 191),
    (0, 85, 170, 255)
)


def mapCol(value):
    R = value & 3
    G = (value >> 2) & 3
    B = (value >> 4) & 3
    mag = value >> 6
    return (
        LEVELS[mag][R],
        LEVELS[mag][G],
        LEVELS[mag][B]
    )

LEVELS_3 = (0, 36, 73, 109, 146, 182, 219, 255)
LEVELS_2 = (0, 85, 170, 255)

def mapCol2(value):
    R = (value >> 5) & 7
    G = (value >> 2) & 7
    B = value & 3
    return (
        LEVELS_3[R],
        LEVELS_3[G],
        LEVELS_2[B]
    )

# Precompute all 256 RGB values for each mode for fast nearest-colour quantization
PALETTES = {
    "RGBI (222+2)": [mapCol(i) for i in range(256)],
    "RGB332": [mapCol2(i) for i in range(256)],
}

# Precompute 0..255 -> nearest index (0..3) for each of the 4 mag rows
MAG_SNAP = [
    tuple(min(range(4), key=lambda idx: abs(c - row[idx])) for c in range(256))
    for row in LEVELS
]

def quantize_to_byte(rgb, mode_name):
    r = int(rgb[0])
    g = int(rgb[1])
    b = int(rgb[2])

    if mode_name == "RGB332":
        r3 = (r * 7 + 127) // 255
        g3 = (g * 7 + 127) // 255
        b2 = (b * 3 + 127) // 255
        return (r3 << 5) | (g3 << 2) | b2

    # Pick the lowest mag whose max level >= max(r, g, b), plus check 1 step higher
    peak = r if r >= g else g
    if b > peak:
        peak = b

    if peak <= 63:
        candidates = (0, 1)
    elif peak <= 127:
        candidates = (1, 2)
    elif peak <= 191:
        candidates = (2, 3)
    else:
        candidates = (3,)

    best_byte = 0
    best_dist = 10**9

    for mag in candidates:
        row = LEVELS[mag]
        snap = MAG_SNAP[mag]
        ri = snap[r]
        gi = snap[g]
        bi = snap[b]
        dr = r - row[ri]
        dg = g - row[gi]
        db = b - row[bi]
        dist = dr * dr + dg * dg + db * db
        if dist < best_dist:
            best_dist = dist
            best_byte = (mag << 6) | (bi << 4) | (gi << 2) | ri

    return best_byte


# Dithering

M = [[0, 2],
     [3, 1]]
n = 2

def T(x, y):
  val = M[y%n][x%n]   


def render_wheel(mode_name, val_v):
    surf = pygame.Surface((WHEEL_AREA, WHEEL_AREA))
    surf.fill((25, 25, 25))
    palette = PALETTES[mode_name]
    cx, cy = CENTER
    r_sq_max = WHEEL_RADIUS ** 2

    for y in range(cy - WHEEL_RADIUS, cy + WHEEL_RADIUS, PIXEL_STEP):
        dy = y - cy
        for x in range(cx - WHEEL_RADIUS, cx + WHEEL_RADIUS, PIXEL_STEP):
            dx = x - cx
            dist_sq = dx * dx + dy * dy
            if dist_sq <= r_sq_max:
                sat = math.sqrt(dist_sq) / WHEEL_RADIUS
                hue = (math.atan2(dy, dx) / (2 * math.pi)) % 1.0
                rf, gf, bf = colorsys.hsv_to_rgb(hue, sat, val_v)
                byte_val = quantize_to_byte((rf * 255, gf * 255, bf * 255), mode_name)
                pygame.draw.rect(surf, palette[byte_val], (x, y, PIXEL_STEP, PIXEL_STEP))

    pygame.draw.circle(surf, (90, 90, 90), CENTER, WHEEL_RADIUS, 2)
    return surf

MODES = [
    ("RGBI (222+2)", mapCol),
    ("RGB332", mapCol2),
]
mode_idx = 0

# UI controls
slider_rect = pygame.Rect(110, WHEEL_AREA + 16, WIDTH - 200, 14)
btn_rect = pygame.Rect(WIDTH - 158, WHEEL_AREA + 50, 150, 34)

value_v = 1.0
dragging_slider = False
selected_byte = -1
selected_pos = None

wheel_surface = render_wheel(MODES[mode_idx][0], value_v)

clock = pygame.time.Clock()
running = True

while running:
    screen.fill((25, 25, 25))
    mode_name, current_mapper = MODES[mode_idx]
    needs_rerender = False

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            if btn_rect.collidepoint(mx, my):
                mode_idx = (mode_idx + 1) % len(MODES)
                mode_name, current_mapper = MODES[mode_idx]
                needs_rerender = True
            elif slider_rect.inflate(16, 20).collidepoint(mx, my):
                dragging_slider = True
                t = (mx - slider_rect.left) / slider_rect.width
                value_v = max(0.0, min(1.0, t))
                needs_rerender = True
            else:
                dx = mx - CENTER[0]
                dy = my - CENTER[1]
                dist = math.hypot(dx, dy)
                if dist <= WHEEL_RADIUS:
                    sat = dist / WHEEL_RADIUS
                    hue = (math.atan2(dy, dx) / (2 * math.pi)) % 1.0
                    rf, gf, bf = colorsys.hsv_to_rgb(hue, sat, value_v)
                    selected_byte = quantize_to_byte((rf * 255, gf * 255, bf * 255), mode_name)
                    selected_pos = (mx, my)

        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            dragging_slider = False

        elif event.type == pygame.MOUSEMOTION and dragging_slider:
            mx, _ = event.pos
            t = (mx - slider_rect.left) / slider_rect.width
            new_v = max(0.0, min(1.0, t))
            if abs(new_v - value_v) > 0.005:
                value_v = new_v
                needs_rerender = True

    if needs_rerender:
        wheel_surface = render_wheel(mode_name, value_v)
        # Keep selected marker synced with the updated mode/value
        if selected_pos is not None:
            dx = selected_pos[0] - CENTER[0]
            dy = selected_pos[1] - CENTER[1]
            sat = min(1.0, math.hypot(dx, dy) / WHEEL_RADIUS)
            hue = (math.atan2(dy, dx) / (2 * math.pi)) % 1.0
            rf, gf, bf = colorsys.hsv_to_rgb(hue, sat, value_v)
            selected_byte = quantize_to_byte((rf * 255, gf * 255, bf * 255), mode_name)

    # Draw cached HSV wheel
    screen.blit(wheel_surface, (0, 0))

    # Draw selection reticle on wheel
    if selected_pos is not None:
        pygame.draw.circle(screen, (255, 255, 255), selected_pos, 7, 2)
        pygame.draw.circle(screen, (0, 0, 0), selected_pos, 5, 1)

    # Draw Value slider
    val_label = font.render(f"Value: {int(value_v * 100):3d}%", True, (220, 220, 220))
    screen.blit(val_label, (8, slider_rect.centery - 8))

    pygame.draw.rect(screen, (60, 60, 60), slider_rect, border_radius=7)
    fill_w = int(slider_rect.width * value_v)
    if fill_w > 0:
        pygame.draw.rect(screen, (110, 160, 230), (slider_rect.x, slider_rect.y, fill_w, slider_rect.height), border_radius=7)
    knob_x = slider_rect.x + fill_w
    pygame.draw.circle(screen, (255, 255, 255), (knob_x, slider_rect.centery), 9)

    # Selected colour information
    if selected_byte != -1:
        rgb = current_mapper(selected_byte)
        info = f"BIN: {selected_byte:08b} | RGB: {rgb}"
    else:
        info = "Click inside the wheel to inspect a colour"

    text = font.render(info, True, (255, 255, 255))
    screen.blit(text, (8, WHEEL_AREA + 58))

    # Draw toggle button
    btn_colour = (70, 110, 180) if btn_rect.collidepoint(pygame.mouse.get_pos()) else (50, 80, 140)
    pygame.draw.rect(screen, btn_colour, btn_rect, border_radius=5)
    pygame.draw.rect(screen, (180, 200, 230), btn_rect, 1, border_radius=5)

    btn_label = font.render(mode_name, True, (255, 255, 255))
    screen.blit(btn_label, btn_label.get_rect(center=btn_rect.center))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
sys.exit()
