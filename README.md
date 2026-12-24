# Colour Encoding Visualiser

An interactive WebGL-based tool for exploring and comparing different RGB colour encoding formats. It visualises how different bit depths and encoding schemes affect colour representation, with optional Bayer dithering.

## Features

- Interactive HSV colour gradient.
- Compare two colour encoding formats side by side.
- Supports:
  - RGB222+2
  - RGB332
  - RGB444+4
  - RGB555+1
  - RGB565
  - RGB888
- Adjustable value (brightness).
- Optional 4×4 Bayer dithering.
- Draggable split-screen comparison.
- Pixel inspector displaying HSV, RGB, HEX, binary and encoded values.
- WebGL rendering with GLSL shaders and a quantisation lookup texture.

## Project Structure

```text
/
├── col_tester_web/
│   ├── index.html
│   ├── style.css
│   ├── main.js
│   └── shaders/
│       ├── vertex.glsl
│       └── fragment.glsl
│
├── compress_img.py
├── colour_tester.py
└── dither.py
```

## Running the Web Version

The web version requires a local HTTP server because the GLSL shader files are loaded using `fetch()`.

1. Navigate to `col_tester_web/`.
2. Start a local server, for example:

   ```bash
   python -m http.server 8000
   ```

3. Open [http://localhost:8000](http://localhost:8000).

A browser with WebGL support is required.

## Additional Python Experiments

The Python files outside `col_tester_web/` are separate experiments and testing tools, rather than dependencies of the web application.

| File | Purpose |
|---|---|
| `colour_tester.py` | Pygame-based version of the colour encoding visualiser. |
| `compress_img.py` | Experiments with applying colour encoding and compression to images. |
| `dither.py` | Standalone experiments with dithering techniques. |

## Implementation

The web application uses JavaScript for UI interactions and pixel inspection, with WebGL and GLSL for GPU-accelerated rendering.

A precomputed quantisation lookup texture stores the lower and upper representable channel values for each encoding mode. This avoids repeatedly searching through quantisation levels for every fragment.

The dithering implementation uses a 4×4 Bayer threshold matrix to distribute quantisation decisions spatially.
