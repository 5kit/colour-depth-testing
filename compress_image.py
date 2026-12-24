
import pygame
import sys
import numpy as np
from tkinter import Tk, filedialog
from PIL import Image

pygame.init()

# --------------------------------------------------
# Configuration
# --------------------------------------------------

DISPLAY_WIDTH = 1200
DISPLAY_HEIGHT = 800

IMAGE_WIDTH = 560
IMAGE_HEIGHT = 600

screen = pygame.display.set_mode(
    (DISPLAY_WIDTH, DISPLAY_HEIGHT)
)

pygame.display.set_caption(
    "Colour Compression Comparison Tester"
)

font = pygame.font.SysFont("consolas", 17)
small_font = pygame.font.SysFont("consolas", 14)
button_font = pygame.font.SysFont("consolas", 16)

# --------------------------------------------------
# Compression modes
# --------------------------------------------------

MODES = [
    "RGB222+2",
    "RGB332",
    "RGB444+4",
    "RGB555+1",
    "RGB565",
    "RGB888"
]

MODE_BITS = {
    "RGB222+2": 8,
    "RGB332": 8,
    "RGB444+4": 16,
    "RGB555+1": 16,
    "RGB565": 16,
    "RGB888": 24
}

mode_index = 0
dithering = True

# --------------------------------------------------
# RGB222+2 palette
# --------------------------------------------------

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


# --------------------------------------------------
# RGB332 palette
# --------------------------------------------------

def mapCol_332(value):

    r = (value >> 5) & 7
    g = (value >> 2) & 7
    b = value & 3

    R = (r << 5) | (r << 2) | (r >> 1)
    G = (g << 5) | (g << 2) | (g >> 1)
    B = (b << 6) | (b << 4) | (b << 2) | b

    return (R, G, B)


# --------------------------------------------------
# Other compression levels
# --------------------------------------------------

def get_levels_444_4():

    vals = set()

    for mag in range(16):
        for c in range(16):

            raw = c * (mag + 1)
            vals.add(round(raw * 255 / 240))

    return np.array(sorted(vals), dtype=np.float32)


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


# --------------------------------------------------
# Generate per-channel quantisation levels
# --------------------------------------------------

palettes_8bit = {
    "RGB222+2": [
        mapCol_222_2(i) for i in range(256)
    ],

    "RGB332": [
        mapCol_332(i) for i in range(256)
    ]
}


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

    "RGB444+4": [
        get_levels_444_4()
    ] * 3,

    "RGB555+1": [
        get_levels_555_1()
    ] * 3,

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


# --------------------------------------------------
# Bayer matrix
# --------------------------------------------------

def generate_bayer(n):

    if n == 1:
        return np.array(
            [[0]],
            dtype=np.float32
        )

    half = generate_bayer(n // 2)

    return np.block([
        [4 * half,     4 * half + 2],
        [4 * half + 3, 4 * half + 1]
    ])


BAYER_SIZE = 4

BAYER = generate_bayer(BAYER_SIZE)


# --------------------------------------------------
# Image loading
# --------------------------------------------------

def load_image():

    root = Tk()
    root.withdraw()

    path = filedialog.askopenfilename(
        filetypes=[
            ("Images", "*.png *.jpg *.jpeg *.bmp"),
            ("All files", "*.*")
        ]
    )

    root.destroy()

    if not path:
        return None

    return Image.open(path).convert("RGB")


# --------------------------------------------------
# Vectorised dithering and quantisation
# --------------------------------------------------

def compress_image(image, mode, dithering=False):

    # PIL -> NumPy
    rgb = np.asarray(
        image,
        dtype=np.float32
    )

    height, width, _ = rgb.shape

    # RGB888 requires no quantisation
    if mode == "RGB888":

        decoded = np.round(rgb).astype(np.uint8)

    else:

        active_levels = channel_levels[mode]

        # Generate tiled Bayer threshold matrix
        threshold = np.tile(
            (BAYER + 0.5) / (BAYER_SIZE ** 2),
            (
                (height + BAYER_SIZE - 1) // BAYER_SIZE,
                (width + BAYER_SIZE - 1) // BAYER_SIZE
            )
        )[:height, :width]

        decoded = np.empty(
            (height, width, 3),
            dtype=np.uint8
        )

        # Process RGB channels independently
        for channel in range(3):

            levels = active_levels[channel]

            values = rgb[:, :, channel]

            # Find adjacent representable levels
            indices = np.searchsorted(
                levels,
                values
            )

            indices = np.clip(
                indices,
                1,
                len(levels) - 1
            )

            lower = levels[indices - 1]
            upper = levels[indices]

            # Relative position between levels
            amount = (
                (values - lower) /
                (upper - lower)
            )

            if dithering:

                # Bayer ordered dithering
                result = np.where(
                    amount > threshold,
                    upper,
                    lower
                )

            else:

                # Standard nearest-level quantisation
                result = np.where(
                    amount >= 0.5,
                    upper,
                    lower
                )

            decoded[:, :, channel] = result.astype(
                np.uint8
            )

    # Count unique output colours
    unique_colours = np.unique(
        decoded.reshape(-1, 3),
        axis=0
    ).shape[0]

    # NumPy -> Pygame
    compressed = pygame.image.fromstring(
        np.ascontiguousarray(decoded).tobytes(),
        (width, height),
        "RGB"
    )

    return compressed, unique_colours


# --------------------------------------------------
# Display helpers
# --------------------------------------------------

def fit_image(image, max_width, max_height):

    width, height = image.get_size()

    scale = min(
        max_width / width,
        max_height / height
    )

    return pygame.transform.scale(
        image,
        (
            int(width * scale),
            int(height * scale)
        )
    )


def draw_button(rect, text, mouse_pos, active=True):

    hovered = rect.collidepoint(mouse_pos) and active

    if not active:
        bg = (45, 45, 45)
        border = (80, 80, 80)
        colour = (120, 120, 120)

    elif hovered:
        bg = (85, 115, 165)
        border = (190, 210, 240)
        colour = (255, 255, 255)

    else:
        bg = (60, 85, 130)
        border = (130, 155, 195)
        colour = (255, 255, 255)

    pygame.draw.rect(
        screen,
        bg,
        rect,
        border_radius=7
    )

    pygame.draw.rect(
        screen,
        border,
        rect,
        width=2,
        border_radius=7
    )

    text_surface = button_font.render(
        text,
        True,
        colour
    )

    screen.blit(
        text_surface,
        text_surface.get_rect(center=rect.center)
    )


# --------------------------------------------------
# Load original image
# --------------------------------------------------

original = load_image()

if original is None:
    pygame.quit()
    sys.exit()

width, height = original.size
pixel_count = width * height

original_surface = pygame.image.fromstring(
    original.tobytes(),
    original.size,
    "RGB"
)

original_display = fit_image(
    original_surface,
    IMAGE_WIDTH,
    IMAGE_HEIGHT
)


# --------------------------------------------------
# Compression state
# --------------------------------------------------

compressed = None
compressed_display = None
unique_colours = 0


def update_compression():

    global compressed
    global compressed_display
    global unique_colours

    mode = MODES[mode_index]

    compressed, unique_colours = compress_image(
        original,
        mode,
        dithering
    )

    compressed_display = fit_image(
        compressed,
        IMAGE_WIDTH,
        IMAGE_HEIGHT
    )


update_compression()


# --------------------------------------------------
# Statistics
# --------------------------------------------------

original_bits = 24


def get_statistics():

    mode = MODES[mode_index]
    compressed_bits = MODE_BITS[mode]

    original_bytes = pixel_count * 3
    compressed_bytes = pixel_count * compressed_bits // 8

    reduction = (
        1 - compressed_bits / original_bits
    ) * 100

    return [
        f"Resolution: {width} x {height}",
        f"Pixels: {pixel_count:,}",
        f"Original RGB888: {original_bytes:,} bytes",
        f"{mode} storage: {compressed_bytes:,} bytes",
        f"Storage reduction: {reduction:.1f}%",
        f"Unique output colours: {unique_colours:,}",
        f"Dithering: {'ON' if dithering else 'OFF'}",
        f"Bayer matrix: {BAYER_SIZE} x {BAYER_SIZE}"
    ]


# --------------------------------------------------
# UI layout
# --------------------------------------------------

mode_button = pygame.Rect(
    620, 730, 250, 42
)

dither_button = pygame.Rect(
    890, 730, 280, 42
)

# --------------------------------------------------
# Main loop
# --------------------------------------------------

running = True

while running:

    mouse_pos = pygame.mouse.get_pos()

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False

        # Mouse controls
        if event.type == pygame.MOUSEBUTTONDOWN:

            if event.button == 1:

                if mode_button.collidepoint(event.pos):

                    mode_index = (
                        mode_index + 1
                    ) % len(MODES)

                    update_compression()

                elif dither_button.collidepoint(event.pos):

                    dithering = not dithering
                    update_compression()

        # Keyboard controls
        if event.type == pygame.KEYDOWN:

            # Select mode directly: 1-6
            if pygame.K_1 <= event.key <= pygame.K_6:

                mode_index = event.key - pygame.K_1
                update_compression()

            # Cycle modes
            elif event.key == pygame.K_m:

                mode_index = (
                    mode_index + 1
                ) % len(MODES)

                update_compression()

            # Toggle dithering
            elif event.key == pygame.K_d:

                dithering = not dithering
                update_compression()

    # --------------------------------------------------
    # Draw background
    # --------------------------------------------------

    screen.fill((25, 25, 25))

    # Titles
    screen.blit(
        font.render(
            "ORIGINAL RGB888",
            True,
            (255, 255, 255)
        ),
        (20, 15)
    )

    screen.blit(
        font.render(
            f"COMPRESSED {MODES[mode_index]}",
            True,
            (255, 255, 255)
        ),
        (620, 15)
    )

    # Images
    screen.blit(
        original_display,
        (20, 50)
    )

    screen.blit(
        compressed_display,
        (620, 50)
    )

    # --------------------------------------------------
    # Statistics
    # --------------------------------------------------

    stats = get_statistics()

    y = 665

    for line in stats:

        colour = (
            (100, 255, 140)
            if line.startswith("Dithering:") and dithering
            else (220, 220, 220)
        )

        screen.blit(
            small_font.render(
                line,
                True,
                colour
            ),
            (20, y)
        )

        y += 17

    # --------------------------------------------------
    # Controls
    # --------------------------------------------------

    draw_button(
        mode_button,
        f"MODE (M): {MODES[mode_index]}",
        mouse_pos
    )

    draw_button(
        dither_button,
        f"DITHER (D): {'ON' if dithering else 'OFF'}",
        mouse_pos
    )

    # Keyboard help
    help_text = small_font.render(
        "1-6: Select compression | M: Next mode | D: Toggle dithering",
        True,
        (150, 150, 150)
    )

    screen.blit(
        help_text,
        (620, 690)
    )

    pygame.display.flip()


pygame.quit()
sys.exit()
