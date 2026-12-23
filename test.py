
import pygame
import sys
import numpy as np


LEVELS_222_2 = (
    (0, 21, 42, 63),
    (0, 42, 84, 127),
    (0, 63, 127, 191),
    (0, 85, 170, 255)
)


def mapCol_222_2(value):
    r = value & 3
    g = (value >> 2) & 3
    b = (value >> 4) & 3
    mag = value >> 6

    return (
        LEVELS_222_2[mag][r],
        LEVELS_222_2[mag][g],
        LEVELS_222_2[mag][b]
    )


def mapCol_332(value):
    r = (value >> 5) & 7
    g = (value >> 2) & 7
    b = value & 3

    R = (r << 5) | (r << 2) | (r >> 1)
    G = (g << 5) | (g << 2) | (g >> 1)
    B = (b << 6) | (b << 4) | (b << 2) | b

    return (R, G, B)


# RGB444+4: 4 bits per channel (0-15), scaled by 4 magnitude bits (1-16)
# Maximum value: 15 * 16 = 240, scaled to 255.
def get_levels_444_4():
    vals = set()

    for mag in range(16):
        for c in range(16):
            raw = c * (mag + 1)
            vals.add(round(raw * 255 / 240))

    return np.array(sorted(vals), dtype=np.float32)


# RGB555+1: 5 bits per channel (0-31) + 1 shared half-step luma bit.
# Base step is 8 (0..248), +1 adds +4 (4..252), scaled to 0-255.
def get_levels_555_1():
    vals = set()

    for luma in (0, 1):
        for c in range(32):
            raw = c * 2 + luma
            vals.add(round(raw * 255 / 63))

    return np.array(sorted(vals), dtype=np.float32)


def get_bit_levels(bits):
    max_val = (1 << bits) - 1
    return np.round(
        np.linspace(0, 255, max_val + 1)
    ).astype(np.float32)


modes = [
    "RGB222+2",
    "RGB332",
    "RGB444+4",
    "RGB555+1",
    "RGB565",
    "RGB888"
]

left_mode = 0
right_mode = 4
split_mode = True
split_x = 360
dithering = True


def generate_bayer(n):
    if n == 1:
        return np.array([[0]], dtype=np.float32)

    half = generate_bayer(n // 2)

    return np.block([
        [4 * half,     4 * half + 2],
        [4 * half + 3, 4 * half + 1]
    ])


n = 4
BAYER = generate_bayer(n)


# Initialise Pygame
pygame.init()

WIDTH = 720
HEIGHT = 720
PANEL_HEIGHT = 115

screen = pygame.display.set_mode((WIDTH, HEIGHT + PANEL_HEIGHT))
pygame.display.set_caption("Multi-Bit HSV Explorer — Side-by-Side Comparison")

font = pygame.font.SysFont("consolas", 17)
big_font = pygame.font.SysFont("consolas", 20)


# Precompute 8-bit palettes
palettes_8bit = {
    "RGB222+2": [mapCol_222_2(i) for i in range(256)],
    "RGB332": [mapCol_332(i) for i in range(256)]
}


# Precompute channel quantisation levels for all modes
channel_levels = {
    "RGB222+2": [
        np.array(
            sorted(set(c[ch] for c in palettes_8bit["RGB222+2"])),
            dtype=np.float32
        )
        for ch in range(3)
    ],

    "RGB332": [
        np.array(
            sorted(set(c[ch] for c in palettes_8bit["RGB332"])),
            dtype=np.float32
        )
        for ch in range(3)
    ],

    "RGB444+4": [get_levels_444_4()] * 3,
    "RGB555+1": [get_levels_555_1()] * 3,
    "RGB565": [
        get_bit_levels(5),
        get_bit_levels(6),
        get_bit_levels(5)
    ],
    "RGB888": [
        get_bit_levels(8),
        get_bit_levels(8),
        get_bit_levels(8)
    ]
}


def find_encoding(rgb, mode):
    r, g, b = int(rgb[0]), int(rgb[1]), int(rgb[2])

    if mode in palettes_8bit:
        pal = palettes_8bit[mode]

        for i, col in enumerate(pal):
            if col == (r, g, b):
                return f"{i:08b} (8b)"

        return "N/A (Shared Mag)"

    elif mode == "RGB444+4":
        # Find best matching shared magnitude (0..15)
        r_raw = round(r * 240 / 255)
        g_raw = round(g * 240 / 255)
        b_raw = round(b * 240 / 255)

        for mag in range(16):
            div = mag + 1

            if (
                r_raw % div == 0
                and g_raw % div == 0
                and b_raw % div == 0
            ):
                r4 = r_raw // div
                g4 = g_raw // div
                b4 = b_raw // div

                if r4 < 16 and g4 < 16 and b4 < 16:
                    packed = (
                        (mag << 12)
                        | (b4 << 8)
                        | (g4 << 4)
                        | r4
                    )

                    return f"{packed:016b} (16b)"

        return "N/A (Shared Mag)"

    elif mode == "RGB555+1":
        r6 = round(r * 63 / 255)
        g6 = round(g * 63 / 255)
        b6 = round(b * 63 / 255)

        if (r6 & 1) == (g6 & 1) == (b6 & 1):
            luma = r6 & 1

            packed = (
                (luma << 15)
                | ((r6 >> 1) << 10)
                | ((g6 >> 1) << 5)
                | (b6 >> 1)
            )

            return f"{packed:016b} (16b)"

        return "N/A (Shared +1)"

    elif mode == "RGB565":
        r5 = round(r * 31 / 255)
        g6 = round(g * 63 / 255)
        b5 = round(b * 31 / 255)

        packed = (r5 << 11) | (g6 << 5) | b5

        return f"{packed:016b} (16b)"

    elif mode == "RGB888":
        packed = (r << 16) | (g << 8) | b

        return f"0x{packed:06X} (24b)"

    return "N/A"


value = 1.0


# UI control layout
slider_rect = pygame.Rect(20, HEIGHT + 42, 680, 12)
left_btn_rect = pygame.Rect(20, HEIGHT + 65, 210, 38)
split_btn_rect = pygame.Rect(250, HEIGHT + 65, 220, 38)
right_btn_rect = pygame.Rect(490, HEIGHT + 65, 210, 38)

slider_dragging = False
split_dragging = False

clock = pygame.time.Clock()
running = True


# Precompute coordinate grids
X, Y = np.meshgrid(
    np.arange(WIDTH),
    np.arange(HEIGHT)
)

HUE = X / WIDTH
SATURATION = 1.0 - Y / (HEIGHT - 1)


# Precompute Bayer thresholds
BAYER_ARRAY = np.array(BAYER, dtype=np.float32)

THRESHOLD = (
    np.tile(
        BAYER_ARRAY,
        (HEIGHT // n + 1, WIDTH // n + 1)
    )[:HEIGHT, :WIDTH] + 0.5
) / (n * n)


def render_mode_surface(mode):
    h = HUE
    s = SATURATION
    v = value

    i = np.floor(h * 6).astype(int)
    f = h * 6 - i

    p = v * (1 - s)
    q = v * (1 - f * s)
    t = v * (1 - (1 - f) * s)

    i = i % 6

    rgb = np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32)

    rgb[:, :, 0] = np.choose(i, [v, q, p, p, t, v])
    rgb[:, :, 1] = np.choose(i, [t, v, v, q, p, p])
    rgb[:, :, 2] = np.choose(i, [p, p, t, v, v, q])

    rgb *= 255

    if mode == "RGB888" and not dithering:
        rgb = np.round(rgb)

    else:
        active_levels = channel_levels[mode]

        for channel in range(3):
            levels = active_levels[channel]

            indices = np.searchsorted(
                levels,
                rgb[:, :, channel]
            )

            indices = np.clip(indices, 1, len(levels) - 1)

            lower = levels[indices - 1]
            upper = levels[indices]

            amount = (
                (rgb[:, :, channel] - lower)
                / (upper - lower)
            )

            if dithering:
                result = np.where(
                    amount > THRESHOLD,
                    upper,
                    lower
                )
            else:
                result = np.where(
                    amount >= 0.5,
                    upper,
                    lower
                )

            result = np.where(
                rgb[:, :, channel] <= levels[0],
                levels[0],
                result
            )

            rgb[:, :, channel] = result

    surface = pygame.Surface((WIDTH, HEIGHT))

    pygame.surfarray.blit_array(
        surface,
        rgb.transpose(1, 0, 2).astype(np.uint8)
    )

    return surface


def rebuild_surfaces():
    surf_l = render_mode_surface(modes[left_mode])

    surf_r = (
        render_mode_surface(modes[right_mode])
        if split_mode
        else None
    )

    return surf_l, surf_r


def draw_button(rect, text_str, mx, my, active=True):
    hovered = rect.collidepoint((mx, my)) and active

    bg = (
        (85, 115, 165)
        if hovered
        else ((60, 85, 130) if active else (45, 45, 45))
    )

    border = (160, 185, 220) if active else (80, 80, 80)
    txt_col = (255, 255, 255) if active else (120, 120, 120)

    pygame.draw.rect(
        screen,
        bg,
        rect,
        border_radius=8
    )

    pygame.draw.rect(
        screen,
        border,
        rect,
        width=2,
        border_radius=8
    )

    txt = big_font.render(text_str, True, txt_col)

    screen.blit(
        txt,
        txt.get_rect(center=rect.center)
    )


left_surface, right_surface = rebuild_surfaces()


# Main loop
while running:
    mx, my = pygame.mouse.get_pos()

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False

        # Mouse button pressed
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:

            # Grab vertical split divider
            if (
                split_mode
                and 0 <= my < HEIGHT
                and abs(mx - split_x) <= 10
            ):
                split_dragging = True

            # Value slider
            elif slider_rect.inflate(0, 24).collidepoint(event.pos):
                slider_dragging = True

                value = max(
                    0.0,
                    min(
                        1.0,
                        (event.pos[0] - slider_rect.x) / slider_rect.width
                    )
                )

                left_surface, right_surface = rebuild_surfaces()

            # Left mode button
            elif left_btn_rect.collidepoint(event.pos):
                left_mode = (left_mode + 1) % len(modes)
                left_surface = render_mode_surface(modes[left_mode])

            # Right mode button
            elif right_btn_rect.collidepoint(event.pos) and split_mode:
                right_mode = (right_mode + 1) % len(modes)
                right_surface = render_mode_surface(modes[right_mode])

            # Split toggle button
            elif split_btn_rect.collidepoint(event.pos):
                split_mode = not split_mode
                left_surface, right_surface = rebuild_surfaces()

        # Mouse button released
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            slider_dragging = False
            split_dragging = False

        # Mouse movement
        if event.type == pygame.MOUSEMOTION:

            if slider_dragging:
                value = max(
                    0.0,
                    min(
                        1.0,
                        (event.pos[0] - slider_rect.x) / slider_rect.width
                    )
                )

                left_surface, right_surface = rebuild_surfaces()

            elif split_dragging:
                split_x = max(
                    20,
                    min(WIDTH - 20, event.pos[0])
                )

        # Keyboard controls
        if event.type == pygame.KEYDOWN:

            if event.key == pygame.K_d:
                dithering = not dithering
                left_surface, right_surface = rebuild_surfaces()

            elif event.key == pygame.K_s:
                split_mode = not split_mode
                left_surface, right_surface = rebuild_surfaces()

            elif event.key in (pygame.K_1, pygame.K_m):
                left_mode = (left_mode + 1) % len(modes)
                left_surface = render_mode_surface(modes[left_mode])

            elif event.key == pygame.K_2:
                right_mode = (right_mode + 1) % len(modes)

                if split_mode:
                    right_surface = render_mode_surface(modes[right_mode])

    # ---------------------------------------------------------
    # Draw gradient surfaces
    # ---------------------------------------------------------

    screen.blit(left_surface, (0, 0))

    if split_mode and right_surface is not None:

        # Blit only the right portion of the right surface
        screen.blit(
            right_surface,
            (split_x, 0),
            (split_x, 0, WIDTH - split_x, HEIGHT)
        )

        # Draw vertical divider
        line_col = (
            (255, 255, 255)
            if (
                split_dragging
                or (0 <= my < HEIGHT and abs(mx - split_x) <= 10)
            )
            else (200, 200, 200)
        )

        pygame.draw.line(
            screen,
            (0, 0, 0),
            (split_x, 0),
            (split_x, HEIGHT),
            4
        )

        pygame.draw.line(
            screen,
            line_col,
            (split_x, 0),
            (split_x, HEIGHT),
            2
        )

        pygame.draw.circle(
            screen,
            (0, 0, 0),
            (split_x, HEIGHT // 2),
            14
        )

        pygame.draw.circle(
            screen,
            line_col,
            (split_x, HEIGHT // 2),
            12
        )

        # Corner badges showing active sides
        badge_l = font.render(
            f"LEFT: {modes[left_mode]}",
            True,
            (255, 255, 255)
        )

        badge_r = font.render(
            f"RIGHT: {modes[right_mode]}",
            True,
            (255, 255, 255)
        )

        pygame.draw.rect(
            screen,
            (15, 15, 15),
            (10, HEIGHT - 34, badge_l.get_width() + 14, 26),
            border_radius=4
        )

        pygame.draw.rect(
            screen,
            (15, 15, 15),
            (WIDTH - badge_r.get_width() - 24, HEIGHT - 34,
             badge_r.get_width() + 14, 26),
            border_radius=4
        )

        screen.blit(badge_l, (17, HEIGHT - 30))
        screen.blit(badge_r, (WIDTH - badge_r.get_width() - 17, HEIGHT - 30))

    # ---------------------------------------------------------
    # Bottom control panel
    # ---------------------------------------------------------

    screen.fill(
        (25, 25, 25),
        (0, HEIGHT, WIDTH, PANEL_HEIGHT)
    )

    # Value and dithering status
    label = big_font.render(
        f"VALUE: {value * 100:.1f}%   |   "
        f"DITHER (D): {'ON' if dithering else 'OFF'}   |   "
        "DRAG LINE TO COMPARE",
        True,
        (255, 255, 255)
    )

    screen.blit(label, (20, HEIGHT + 10))

    # Value slider
    pygame.draw.rect(
        screen,
        (100, 100, 100),
        slider_rect,
        border_radius=6
    )

    slider_x = slider_rect.x + int(value * slider_rect.width)

    pygame.draw.circle(
        screen,
        (255, 255, 255),
        (slider_x, slider_rect.centery),
        9
    )

    # UI buttons
    draw_button(
        left_btn_rect,
        f"L (1): {modes[left_mode]}",
        mx,
        my
    )

    draw_button(
        split_btn_rect,
        f"SPLIT (S): {'ON' if split_mode else 'OFF'}",
        mx,
        my
    )

    draw_button(
        right_btn_rect,
        f"R (2): {modes[right_mode]}",
        mx,
        my,
        split_mode
    )

    # ---------------------------------------------------------
    # Hover information
    # ---------------------------------------------------------

    if 0 <= mx < WIDTH and 0 <= my < HEIGHT:

        # Automatically detect left or right mode
        active_hover_mode = (
            modes[left_mode]
            if (not split_mode or mx < split_x)
            else modes[right_mode]
        )

        rgb = screen.get_at((mx, my))[:3]
        r, g, b = rgb

        h = mx / WIDTH
        s = 1.0 - my / (HEIGHT - 1)

        encoded_str = find_encoding(rgb, active_hover_mode)

        panel = pygame.Surface((435, 162))
        panel.set_alpha(225)
        panel.fill((15, 15, 15))

        screen.blit(panel, (10, 10))

        lines = [
            f"Inspecting: {active_hover_mode}",
            f"HSV:        ({h * 360:.1f}, {s * 100:.1f}, {value * 100:.1f})",
            f"RGB:        ({r}, {g}, {b})",
            f"HEX:        #{r:02X}{g:02X}{b:02X}",
            f"RGB bits:   {r:08b} {g:08b} {b:08b}",
            f"Encoded:    {encoded_str}"
        ]

        for i, line in enumerate(lines):
            text = font.render(line, True, (255, 255, 255))
            screen.blit(text, (20, 16 + i * 24))

    # Update display
    pygame.display.flip()
    clock.tick(60)


pygame.quit()
sys.exit()
