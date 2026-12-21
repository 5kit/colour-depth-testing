
import pygame
import sys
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

LEVELS = (
    (0, 21, 42, 63),
    (0, 42, 84, 127),
    (0, 63, 127, 191),
    (0, 85, 170, 255)
)



def mapCol1(value):
    R = value & 3
    G = (value >> 2) & 3
    B = (value >> 4) & 3
    mag = (value >> 6) & 3

    scale = 63 + (64 * mag)

    return (
        (R * scale) // 3,
        (G * scale) // 3,
        (B * scale) // 3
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

def encode(r, g, b):
    best_error = float("inf")
    best_value = 0

    for mag in range(4):
        error = 0
        channels = (r, g, b)

        for i, channel in enumerate(channels):
            best_channel = min(
                range(4),
                key=lambda c: (channel - LEVELS[mag][c]) ** 2
            )

            difference = channel - LEVELS[mag][best_channel]
            error += difference * difference

            best_value |= 0  # No operation; encoding assembled below

            if i == 0:
                red = best_channel
            elif i == 1:
                green = best_channel
            else:
                blue = best_channel

        if error < best_error:
            best_error = error
            best_value = (
                (mag << 6) |
                (blue << 4) |
                (green << 2) |
                red
            )

    return best_value

def compress_image(image):
    image = image.convert("RGB")
    width, height = image.size

    original_pixels = image.load()

    compressed = pygame.Surface((width, height))
    encoded_values = set()

    for y in range(height):
        for x in range(width):
            r, g, b = original_pixels[x, y]

            value = encode(r, g, b)
            encoded_values.add(value)

            compressed.set_at((x, y), mapCol(value))

    return compressed, len(encoded_values)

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

# Load image
original = load_image()

if original is None:
    pygame.quit()
    sys.exit()

# Compress
compressed, unique_colours = compress_image(original)

original_surface = pygame.image.frombytes(
    original.convert("RGB").tobytes(),
    original.size,
    "RGB"
)

# Fit both images
original_display = fit_image(
    original_surface, IMAGE_WIDTH, IMAGE_HEIGHT
)

compressed_display = fit_image(
    compressed, IMAGE_WIDTH, IMAGE_HEIGHT
)

# Statistics
width, height = original.size
pixel_count = width * height

original_bytes = pixel_count * 3
compressed_bytes = pixel_count

running = True

while running:
    screen.fill((25, 25, 25))

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # Titles
    screen.blit(
        font.render("ORIGINAL RGB888", True, (255, 255, 255)),
        (20, 15)
    )

    screen.blit(
        font.render("COMPRESSED RGB222+MAG", True, (255, 255, 255)),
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
    ]

    y = 520

    for line in stats:
        screen.blit(
            small_font.render(line, True, (220, 220, 220)),
            (20, y)
        )
        y += 16

    pygame.display.flip()

pygame.quit()
sys.exit()
