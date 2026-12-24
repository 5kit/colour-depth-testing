
import pygame
import sys
import numpy as np
from tkinter import Tk, filedialog
from PIL import Image

pygame.init()

# Configuration
DISPLAY_WIDTH = 1200
DISPLAY_HEIGHT = 750
IMAGE_WIDTH = 560
IMAGE_HEIGHT = 620

screen = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT))
pygame.display.set_caption("RGB222 + Magnitude Image Compression Tester")

font = pygame.font.SysFont("consolas", 17)
small_font = pygame.font.SysFont("consolas", 13)

LEVELS = np.array([
    [0, 21, 42, 63],
    [0, 42, 84, 127],
    [0, 63, 127, 191],
    [0, 85, 170, 255]
], dtype=np.float32)


# --------------------------------------------------
# Bayer matrix generation
# --------------------------------------------------

def generate_bayer(n):
    if n == 1:
        return np.array([[0]], dtype=np.float32)

    half = generate_bayer(n // 2)

    return np.block([
        [4 * half,     4 * half + 2],
        [4 * half + 3, 4 * half + 1]
    ])


BAYER_SIZE = 4
BAYER_N = generate_bayer(BAYER_SIZE)

# Normalised thresholds in range [-0.5, 0.5]
BAYER_THRESHOLDS = (
    (BAYER_N + 0.5) / (BAYER_SIZE ** 2)
) - 0.5

DITHER_STRENGTH = 32.0


# --------------------------------------------------
# Vectorised encoder
# --------------------------------------------------

def encode_array(pixels):
    """
    Vectorised RGB222+MAG encoder.

    pixels: (height, width, 3) float32 array
    returns: (height, width) uint8 array
    """

    # Shape: (H, W, 1, 3, 1)
    pixels = pixels[:, :, None, :, None]

    # Compare each channel against all four levels
    # Shape: (H, W, 4 magnitudes, 3 channels, 4 levels)
    differences = (
        pixels -
        LEVELS[None, None, :, None, :]
    )

    squared_errors = differences ** 2

    # Find best level for each channel and magnitude
    # Shape: (H, W, 4, 3)
    best_channels = np.argmin(squared_errors, axis=-1)

    # Recover corresponding channel values
    magnitude_indices = np.arange(4)[None, None, :, None]

    selected_levels = LEVELS[
        magnitude_indices,
        best_channels
    ]

    # Total RGB error for each magnitude
    # Shape: (H, W, 4)
    errors = np.sum(
        (pixels[:, :, 0, :, 0][:, :, None, :] - selected_levels) ** 2,
        axis=-1
    )

    # Select magnitude with lowest total error
    # Shape: (H, W)
    best_magnitude = np.argmin(errors, axis=-1)

    # Select corresponding RGB channel indices
    h, w = best_magnitude.shape

    best_rgb = best_channels[
        np.arange(h)[:, None],
        np.arange(w)[None, :],
        best_magnitude
    ]

    red = best_rgb[:, :, 0].astype(np.uint8)
    green = best_rgb[:, :, 1].astype(np.uint8)
    blue = best_rgb[:, :, 2].astype(np.uint8)

    # Pack into one byte:
    # MM BBBB GG RR -> MM BB GG RR
    encoded = (
        (best_magnitude.astype(np.uint8) << 6) |
        (blue << 4) |
        (green << 2) |
        red
    )

    return encoded


# --------------------------------------------------
# Vectorised decoder
# --------------------------------------------------

def decode_array(encoded):
    """
    Convert packed RGB222+2 bytes back into RGB888.
    """

    red = encoded & 3
    green = (encoded >> 2) & 3
    blue = (encoded >> 4) & 3
    magnitude = encoded >> 6

    rgb = np.empty(
        (*encoded.shape, 3),
        dtype=np.uint8
    )

    rgb[:, :, 0] = LEVELS[magnitude, red]
    rgb[:, :, 1] = LEVELS[magnitude, green]
    rgb[:, :, 2] = LEVELS[magnitude, blue]

    return rgb


# --------------------------------------------------
# Image compression
# --------------------------------------------------

def compress_image(image, dithering=False):

    # PIL -> NumPy
    pixels = np.asarray(
        image.convert("RGB"),
        dtype=np.float32
    ).copy()

    height, width, _ = pixels.shape

    if dithering:

        # Generate tiled Bayer threshold matrix
        thresholds = np.tile(
            BAYER_THRESHOLDS,
            (
                (height + BAYER_SIZE - 1) // BAYER_SIZE,
                (width + BAYER_SIZE - 1) // BAYER_SIZE
            )
        )[:height, :width]

        # Apply identical adjustment to RGB channels
        adjustment = (
            thresholds[:, :, None] * DITHER_STRENGTH
        )

        pixels = np.clip(
            pixels + adjustment,
            0,
            255
        )

    # Vectorised encoding
    encoded = encode_array(pixels)

    # Vectorised decoding
    decoded = decode_array(encoded)

    # Count unique encoded colours
    unique_colours = np.unique(encoded).size

    # NumPy -> Pygame
    compressed = pygame.image.fromstring(
        decoded.tobytes(),
        (width, height),
        "RGB"
    )

    return compressed, unique_colours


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

    return Image.open(path)


def fit_image(image, max_width, max_height):

    width, height = image.get_size()

    scale = min(
        max_width / width,
        max_height / height
    )

    return pygame.transform.scale(
        image,
        (int(width * scale), int(height * scale))
    )


# --------------------------------------------------
# Load image
# --------------------------------------------------

original = load_image()

if original is None:
    pygame.quit()
    sys.exit()

original = original.convert("RGB")

width, height = original.size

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

dithering = False


def update_compression():

    global compressed
    global unique_colours
    global compressed_display

    compressed, unique_colours = compress_image(
        original,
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

pixel_count = width * height

original_bytes = pixel_count * 3
compressed_bytes = pixel_count


# --------------------------------------------------
# Main loop
# --------------------------------------------------

running = True

while running:

    screen.fill((25, 25, 25))

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.KEYDOWN:

            if event.key == pygame.K_d:

                dithering = not dithering
                update_compression()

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
            "COMPRESSED RGB222+2",
            True,
            (255, 255, 255)
        ),
        (620, 15)
    )

    # Images
    screen.blit(original_display, (20, 50))
    screen.blit(compressed_display, (620, 50))

    # Statistics
    stats = [
        f"Resolution: {width} x {height}",
        f"Pixels: {pixel_count:,}",
        f"Original raw size: {original_bytes:,} bytes",
        f"Compressed raw size: {compressed_bytes:,} bytes",
        f"Storage reduction: {(1 - compressed_bytes/original_bytes)*100:.1f}%",
        f"Unique encoded colours: {unique_colours}/256",
        f"Dithering: {'ON' if dithering else 'OFF'}",
        f"Bayer matrix: {BAYER_SIZE}x{BAYER_SIZE}",
        f"Dither strength: {DITHER_STRENGTH}",
        "Press D to toggle dithering"
    ]

    y = 520

    for line in stats:

        colour = (
            (100, 255, 140)
            if line.startswith("Dithering:") and dithering
            else (220, 220, 220)
        )

        screen.blit(
            small_font.render(line, True, colour),
            (20, y)
        )

        y += 19

    pygame.display.flip()


pygame.quit()
sys.exit()
