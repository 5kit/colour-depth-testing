import numpy as np
import pygame

w, h = 256, 256

pygame.init()
display = pygame.display.set_mode((w, h))

# 1. Generate grayscale gradient (shape: w, h)
X, Y = np.meshgrid(np.arange(w), np.arange(h), indexing="ij")
brightness_X = X
brightness_Y = Y

# 2. Recursive Bayer matrix generator (n must be a power of 2: 2, 4, 8, 16...)
def generate_bayer(n):
    if n == 1:
        return np.array([[0]], dtype=np.float32)
    half = generate_bayer(n // 2)
    return np.block([
        [4 * half, 4 * half + 2],
        [4 * half + 3, 4 * half + 1]
    ])

n = 4
bayern = generate_bayer(n)

# Normalize dynamically using n**2 total elements and tile using n on both axes
threshold_matrix = ((bayern + 0.5) / (n ** 2)) * 255.0
threshold_map = np.tile(threshold_matrix, (w // n + 1, h // n + 1))[:w, :h]

# 3. Apply threshold and expand to (w, h, 3) RGB
dithered_red = np.where(brightness_X >= threshold_map, 255, 0).astype(np.uint8)
#pixels = np.repeat(dithered_2d[:, :, np.newaxis], 3, axis=2)
pixels_red = np.pad(dithered_red[:, :, np.newaxis], ((0, 0), (0, 0), (0, 2)))

dithered_blue = np.where(brightness_Y >= threshold_map, 255, 0).astype(np.uint8)
pixels_blue = np.pad(dithered_blue[:, :, np.newaxis], ((0, 0), (0, 0), (2, 0)))

surf = pygame.surfarray.make_surface(pixels_red + pixels_blue)

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
    display.blit(surf, (0, 0))
    pygame.display.update()

pygame.quit()
