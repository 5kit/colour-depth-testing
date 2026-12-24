
precision highp float;

// --------------------------------------------------
// Uniforms
// --------------------------------------------------

uniform vec2 resolution;

uniform float leftMode;
uniform float rightMode;

uniform float splitPosition;
uniform float splitEnabled;

uniform float dithering;
uniform float value;

uniform sampler2D quantLUT;

// --------------------------------------------------
// HSV -> RGB
// --------------------------------------------------

vec3 hsvToRgb(vec3 hsv) {
    float h = hsv.x * 6.0;
    float s = hsv.y;
    float v = hsv.z;

    float c = v * s;
    float x = c * (1.0 - abs(mod(h, 2.0) - 1.0));
    float m = v - c;

    vec3 rgb;

    if (h < 1.0) {
        rgb = vec3(c, x, 0.0);
    }
    else if (h < 2.0) {
        rgb = vec3(x, c, 0.0);
    }
    else if (h < 3.0) {
        rgb = vec3(0.0, c, x);
    }
    else if (h < 4.0) {
        rgb = vec3(0.0, x, c);
    }
    else if (h < 5.0) {
        rgb = vec3(x, 0.0, c);
    }
    else {
        rgb = vec3(c, 0.0, x);
    }

    return (rgb + m) * 255.0;
}

// --------------------------------------------------
// Bayer 4x4 dithering
// --------------------------------------------------

float bayer4x4(float x, float y) {
    float value = 0.0;

    if (y < 1.0) {
        if (x < 1.0) value = 0.0;
        else if (x < 2.0) value = 8.0;
        else if (x < 3.0) value = 2.0;
        else value = 10.0;
    }
    else if (y < 2.0) {
        if (x < 1.0) value = 12.0;
        else if (x < 2.0) value = 4.0;
        else if (x < 3.0) value = 14.0;
        else value = 6.0;
    }
    else if (y < 3.0) {
        if (x < 1.0) value = 3.0;
        else if (x < 2.0) value = 11.0;
        else if (x < 3.0) value = 1.0;
        else value = 9.0;
    }
    else {
        if (x < 1.0) value = 15.0;
        else if (x < 2.0) value = 7.0;
        else if (x < 3.0) value = 13.0;
        else value = 5.0;
    }

    return (value + 0.5) / 16.0;
}

// --------------------------------------------------
// Quantisation using lookup texture
// --------------------------------------------------

float quantiseChannel(
    float component,
    float mode,
    float channel,
    float threshold
) {
    // RGB888: no colour reduction
    if (mode > 4.5) {
        return floor(component + 0.5);
    }

    // Input channel value: 0-255
    float inputValue = clamp(
        floor(component),
        0.0,
        255.0
    );

    // LUT layout:
    // 256 columns
    // 18 rows = 6 modes * 3 channels
    //
    // Row = mode * 3 + channel

    float row = mode * 3.0 + channel;

    vec2 lookupUV = vec2(
        (inputValue + 0.5) / 256.0,
        (row + 0.5) / 18.0
    );

    // R = lower level
    // G = upper level
    vec2 bounds = texture2D(
        quantLUT,
        lookupUV
    ).rg * 255.0;

    float lower = bounds.r;
    float upper = bounds.g;

    float range = max(
        upper - lower,
        0.0001
    );

    // Position between the two quantisation levels
    float amount = clamp(
        (component - lower) / range,
        0.0,
        1.0
    );

    // Choose lower or upper level
    return amount > threshold
        ? upper
        : lower;
}

// --------------------------------------------------
// RGB quantisation
// --------------------------------------------------

vec3 quantiseRgb(
    vec3 rgb,
    float mode,
    float threshold
) {
    return vec3(
        quantiseChannel(rgb.r, mode, 0.0, threshold),
        quantiseChannel(rgb.g, mode, 1.0, threshold),
        quantiseChannel(rgb.b, mode, 2.0, threshold)
    );
}

// --------------------------------------------------
// Main
// --------------------------------------------------

void main() {
    // Normalised pixel coordinates
    vec2 uv = gl_FragCoord.xy / resolution;

    // Match the CPU inspector's top-down Y coordinates
    float pixelY = resolution.y - 1.0 - floor(gl_FragCoord.y);

    // HSV gradient:
    // Horizontal = Hue
    // Vertical   = Saturation
    // Slider     = Value

    vec3 hsv = vec3(
        uv.x,
        1.0 - uv.y,
        value
    );

    // Original full-colour RGB
    vec3 baseRGB = hsvToRgb(hsv);

    // Pixel coordinates for Bayer matrix
    float bx = mod(floor(gl_FragCoord.x), 4.0);
    float by = mod(pixelY, 4.0);

    float threshold = 0.5;

    if (dithering > 0.5) {
        threshold = bayer4x4(bx, by);
    }

    // Determine which mode is active
    bool useRight = (
        splitEnabled > 0.5 &&
        uv.x >= splitPosition
    );

    float selectedMode = useRight
        ? rightMode
        : leftMode;

    // Quantise colour
    vec3 result = quantiseRgb(
        baseRGB,
        selectedMode,
        threshold
    );

    // Convert RGB 0-255 to RGB 0-1
    gl_FragColor = vec4(
        result / 255.0,
        1.0
    );
}
