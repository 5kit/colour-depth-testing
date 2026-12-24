
const canvas = document.getElementById("glCanvas");

const gl = canvas.getContext("webgl", {
    antialias: false,
    alpha: false,
    depth: false,
    stencil: false
});

if (!gl) {
    throw new Error("WebGL is not supported by this browser.");
}

// --------------------------------------------------
// Colour modes
// --------------------------------------------------

const modes = [
    "RGB222+2",
    "RGB332",
    "RGB444+4",
    "RGB555+1",
    "RGB565",
    "RGB888"
];

const $ = id => document.getElementById(id);

const leftSelect = $("leftMode");
const rightSelect = $("rightMode");

modes.forEach((mode, index) => {
    for (const select of [leftSelect, rightSelect]) {
        const option = document.createElement("option");
        option.value = index;
        option.textContent = mode;
        select.appendChild(option);
    }
});

leftSelect.value = 0;
rightSelect.value = 4;

// --------------------------------------------------
// Shader loading
// --------------------------------------------------

async function loadShader(path) {
    const response = await fetch(path);

    if (!response.ok) {
        throw new Error(
            `Could not load ${path}: ${response.status}`
        );
    }

    return response.text();
}

function compileShader(type, source) {
    const shader = gl.createShader(type);

    gl.shaderSource(shader, source);
    gl.compileShader(shader);

    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
        const error = gl.getShaderInfoLog(shader);
        gl.deleteShader(shader);

        throw new Error(`Shader compilation failed:\n${error}`);
    }

    return shader;
}

function createProgram(vertexSource, fragmentSource) {
    const program = gl.createProgram();

    const vertexShader = compileShader(
        gl.VERTEX_SHADER,
        vertexSource
    );

    const fragmentShader = compileShader(
        gl.FRAGMENT_SHADER,
        fragmentSource
    );

    gl.attachShader(program, vertexShader);
    gl.attachShader(program, fragmentShader);

    gl.linkProgram(program);

    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
        const error = gl.getProgramInfoLog(program);

        gl.deleteShader(vertexShader);
        gl.deleteShader(fragmentShader);
        gl.deleteProgram(program);

        throw new Error(`Program linking failed:\n${error}`);
    }

    gl.deleteShader(vertexShader);
    gl.deleteShader(fragmentShader);

    return program;
}

// --------------------------------------------------
// WebGL state
// --------------------------------------------------

let program = null;
let uniforms = {};
let quantTexture = null;

// --------------------------------------------------
// Initialise WebGL
// --------------------------------------------------

async function initialise() {
    const [vertexSource, fragmentSource] = await Promise.all([
        loadShader("shaders/vertex.glsl"),
        loadShader("shaders/fragment.glsl")
    ]);

    program = createProgram(
        vertexSource,
        fragmentSource
    );

    gl.useProgram(program);

    // Full-screen quad
    const buffer = gl.createBuffer();

    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);

    gl.bufferData(
        gl.ARRAY_BUFFER,
        new Float32Array([
            -1, -1,
             1, -1,
            -1,  1,
             1,  1
        ]),
        gl.STATIC_DRAW
    );

    const position = gl.getAttribLocation(
        program,
        "position"
    );

    if (position < 0) {
        throw new Error(
            'Could not find shader attribute "position".'
        );
    }

    gl.enableVertexAttribArray(position);

    gl.vertexAttribPointer(
        position,
        2,
        gl.FLOAT,
        false,
        0,
        0
    );

    // Uniform locations
    [
        "resolution",
        "leftMode",
        "rightMode",
        "splitPosition",
        "splitEnabled",
        "dithering",
        "value",
        "quantLUT"
    ].forEach(name => {
        uniforms[name] = gl.getUniformLocation(program, name);

        if (uniforms[name] === null) {
            console.warn(`Shader uniform not found: ${name}`);
        }
    });

    // Quantisation lookup texture
    createQuantisationLUT();

    $("gpuStatus").textContent = "WebGL active";

    draw();
}

// --------------------------------------------------
// Quantisation lookup table
// --------------------------------------------------

function createQuantisationLUT() {
    const width = 256;
    const height = modes.length * 3;

    // RGBA texture:
    // R = lower quantisation level
    // G = upper quantisation level
    const data = new Uint8Array(
        width * height * 4
    );

    for (let mode = 0; mode < modes.length; mode++) {
        for (let channel = 0; channel < 3; channel++) {
            const levels = getLevels(
                modes[mode],
                channel
            );

            const row = mode * 3 + channel;

            for (let input = 0; input < 256; input++) {
                let lower = levels[0];
                let upper = levels[levels.length - 1];

                for (const level of levels) {
                    if (level <= input) {
                        lower = level;
                    }

                    if (level > input) {
                        upper = level;
                        break;
                    }
                }

                const index = (
                    row * width + input
                ) * 4;

                data[index] = lower;
                data[index + 1] = upper;
                data[index + 2] = 0;
                data[index + 3] = 255;
            }
        }
    }

    quantTexture = gl.createTexture();

    gl.activeTexture(gl.TEXTURE0);

    gl.bindTexture(
        gl.TEXTURE_2D,
        quantTexture
    );

    gl.texParameteri(
        gl.TEXTURE_2D,
        gl.TEXTURE_MIN_FILTER,
        gl.NEAREST
    );

    gl.texParameteri(
        gl.TEXTURE_2D,
        gl.TEXTURE_MAG_FILTER,
        gl.NEAREST
    );

    gl.texParameteri(
        gl.TEXTURE_2D,
        gl.TEXTURE_WRAP_S,
        gl.CLAMP_TO_EDGE
    );

    gl.texParameteri(
        gl.TEXTURE_2D,
        gl.TEXTURE_WRAP_T,
        gl.CLAMP_TO_EDGE
    );

    gl.texImage2D(
        gl.TEXTURE_2D,
        0,
        gl.RGBA,
        width,
        height,
        0,
        gl.RGBA,
        gl.UNSIGNED_BYTE,
        data
    );

    gl.uniform1i(uniforms.quantLUT, 0);
}

// --------------------------------------------------
// Rendering
// --------------------------------------------------

function resizeCanvas() {
    const dpr = Math.min(
        window.devicePixelRatio || 1,
        1.5
    );

    const width = Math.max(
        1,
        Math.floor(canvas.clientWidth * dpr)
    );

    const height = Math.max(
        1,
        Math.floor(canvas.clientHeight * dpr)
    );

    if (
        canvas.width !== width ||
        canvas.height !== height
    ) {
        canvas.width = width;
        canvas.height = height;
    }
}

function draw() {
    if (!program || gl.isContextLost()) return;

    resizeCanvas();

    gl.viewport(
        0,
        0,
        canvas.width,
        canvas.height
    );

    gl.useProgram(program);

    // Ensure the LUT remains bound to texture unit 0.
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, quantTexture);

    gl.uniform2f(
        uniforms.resolution,
        canvas.width,
        canvas.height
    );

    gl.uniform1f(
        uniforms.leftMode,
        Number(leftSelect.value)
    );

    gl.uniform1f(
        uniforms.rightMode,
        Number(rightSelect.value)
    );

    gl.uniform1f(
        uniforms.splitPosition,
        Number($("splitSlider").value) / 100
    );

    gl.uniform1f(
        uniforms.splitEnabled,
        $("splitToggle").checked ? 1 : 0
    );

    gl.uniform1f(
        uniforms.dithering,
        $("ditherToggle").checked ? 1 : 0
    );

    gl.uniform1f(
        uniforms.value,
        Number($("valueSlider").value) / 100
    );

    gl.drawArrays(
        gl.TRIANGLE_STRIP,
        0,
        4
    );

    updateLabels();
}

function updateLabels() {
    $("leftLabel").textContent =
        modes[Number(leftSelect.value)];

    $("rightLabel").textContent =
        modes[Number(rightSelect.value)];

    const split = Number($("splitSlider").value);

    $("divider").style.left = split + "%";

    $("valueOutput").textContent =
        $("valueSlider").value + "%";

    $("splitOutput").textContent =
        split + "%";

    $("divider").style.display =
        $("splitToggle").checked ? "block" : "none";

    $("rightLabel").style.display =
        $("splitToggle").checked ? "block" : "none";
}

// --------------------------------------------------
// Bayer 4x4 matrix
// --------------------------------------------------

const BAYER = [
    [0, 8, 2, 10],
    [12, 4, 14, 6],
    [3, 11, 1, 9],
    [15, 7, 13, 5]
];

function getThreshold(x, y) {
    return (
        BAYER[y % 4][x % 4] + 0.5
    ) / 16;
}

// --------------------------------------------------
// HSV -> RGB
// --------------------------------------------------

function hsvToRgb(h, s, v) {
    const i = Math.floor(h * 6);
    const f = h * 6 - i;

    const p = v * (1 - s);
    const q = v * (1 - f * s);
    const t = v * (1 - (1 - f) * s);

    const colours = [
        [v, t, p],
        [q, v, p],
        [p, v, t],
        [p, q, v],
        [t, p, v],
        [v, p, q]
    ];

    return colours[i % 6].map(
        c => Math.round(c * 255)
    );
}

// --------------------------------------------------
// Quantisation levels
// Mirrors the channel-level generation in Python
// --------------------------------------------------

function getLevels(mode, channel) {
    const levels = new Set();

    if (mode === "RGB888") {
        return Array.from(
            { length: 256 },
            (_, i) => i
        );
    }

    if (mode === "RGB565") {
        const count = channel === 1 ? 64 : 32;

        return Array.from(
            { length: count },
            (_, i) => Math.round(
                i * 255 / (count - 1)
            )
        );
    }

    if (mode === "RGB332") {
        const count = channel === 2 ? 4 : 8;

        return Array.from(
            { length: count },
            (_, i) => Math.round(
                i * 255 / (count - 1)
            )
        );
    }

    if (mode === "RGB555+1") {
        for (let luma = 0; luma < 2; luma++) {
            for (let c = 0; c < 32; c++) {
                levels.add(
                    Math.round(
                        (c * 2 + luma) * 255 / 63
                    )
                );
            }
        }
    }

    if (mode === "RGB444+4") {
        for (let mag = 0; mag < 16; mag++) {
            for (let c = 0; c < 16; c++) {
                levels.add(
                    Math.round(
                        c * (mag + 1) * 255 / 240
                    )
                );
            }
        }
    }

    if (mode === "RGB222+2") {
        const table = [
            [0, 21, 42, 63],
            [0, 42, 84, 127],
            [0, 63, 127, 191],
            [0, 85, 170, 255]
        ];

        table.forEach(row => {
            row.forEach(level => levels.add(level));
        });
    }

    return [...levels].sort((a, b) => a - b);
}

// --------------------------------------------------
// CPU quantisation for pixel inspector
// --------------------------------------------------

function quantise(rgb, mode, x, y) {
    if (mode === "RGB888") {
        return rgb.map(Math.round);
    }

    const threshold = $("ditherToggle").checked
        ? getThreshold(x, y)
        : 0.5;

    return rgb.map((component, channel) => {
        const levels = getLevels(mode, channel);

        const upperIndex = levels.findIndex(
            level => level >= component
        );

        if (upperIndex === -1) {
            return levels[levels.length - 1];
        }

        if (upperIndex === 0) {
            return levels[0];
        }

        const lower = levels[upperIndex - 1];
        const upper = levels[upperIndex];

        const amount =
            (component - lower) / (upper - lower);

        return amount > threshold ? upper : lower;
    });
}

// --------------------------------------------------
// Encoding inspection
// --------------------------------------------------

function encodeColour(rgb, mode) {
    const [r, g, b] = rgb;

    if (mode === "RGB888") {
        const packed = (r << 16) | (g << 8) | b;

        return `0x${packed.toString(16)
            .toUpperCase()
            .padStart(6, "0")} (24b)`;
    }

    if (mode === "RGB565") {
        const r5 = Math.round(r * 31 / 255);
        const g6 = Math.round(g * 63 / 255);
        const b5 = Math.round(b * 31 / 255);

        const packed =
            (r5 << 11) |
            (g6 << 5) |
            b5;

        return packed.toString(2).padStart(16, "0")
            + " (16b)";
    }

    if (mode === "RGB332") {
        const r3 = Math.round(r * 7 / 255);
        const g3 = Math.round(g * 7 / 255);
        const b2 = Math.round(b * 3 / 255);

        const packed =
            (r3 << 5) |
            (g3 << 2) |
            b2;

        return packed.toString(2).padStart(8, "0")
            + " (8b)";
    }

    if (mode === "RGB555+1") {
        const r6 = Math.round(r * 63 / 255);
        const g6 = Math.round(g * 63 / 255);
        const b6 = Math.round(b * 63 / 255);

        if (
            (r6 & 1) !== (g6 & 1) ||
            (r6 & 1) !== (b6 & 1)
        ) {
            return "N/A (Shared +1)";
        }

        const luma = r6 & 1;

        const packed =
            (luma << 15) |
            ((r6 >> 1) << 10) |
            ((g6 >> 1) << 5) |
            (b6 >> 1);

        return packed.toString(2).padStart(16, "0")
            + " (16b)";
    }

    if (mode === "RGB222+2") {
        const palette = [];

        const table = [
            [0, 21, 42, 63],
            [0, 42, 84, 127],
            [0, 63, 127, 191],
            [0, 85, 170, 255]
        ];

        for (let i = 0; i < 256; i++) {
            const mag = i >> 6;

            const colour = [
                table[mag][i & 3],
                table[mag][(i >> 2) & 3],
                table[mag][(i >> 4) & 3]
            ];

            palette.push(colour);
        }

        const index = palette.findIndex(
            colour =>
                colour[0] === r &&
                colour[1] === g &&
                colour[2] === b
        );

        return index < 0
            ? "N/A (Shared Mag)"
            : index.toString(2).padStart(8, "0") + " (8b)";
    }

    if (mode === "RGB444+4") {
        const raw = [r, g, b].map(
            c => Math.round(c * 240 / 255)
        );

        for (let mag = 0; mag < 16; mag++) {
            const divisor = mag + 1;

            if (!raw.every(c =>
                c % divisor === 0 &&
                c / divisor < 16
            )) continue;

            const [r4, g4, b4] = raw.map(
                c => c / divisor
            );

            const packed =
                (mag << 12) |
                (b4 << 8) |
                (g4 << 4) |
                r4;

            return packed.toString(2).padStart(16, "0")
                + " (16b)";
        }

        return "N/A (Shared Mag)";
    }

    return "N/A";
}

// --------------------------------------------------
// Pixel inspector
// --------------------------------------------------

function inspect(event) {
    const rect = canvas.getBoundingClientRect();

    const x = Math.max(
        0,
        Math.min(1, (event.clientX - rect.left) / rect.width)
    );

    const y = Math.max(
        0,
        Math.min(1, (event.clientY - rect.top) / rect.height)
    );

    const px = Math.floor(x * canvas.width);
    const py = Math.floor(y * canvas.height);

    const value = Number($("valueSlider").value) / 100;

    const base = hsvToRgb(
        x,
        1 - y,
        value
    );

    const leftMode = modes[Number(leftSelect.value)];
    const rightMode = modes[Number(rightSelect.value)];

    const leftRGB = quantise(base, leftMode, px, py);
    const rightRGB = quantise(base, rightMode, px, py);

    const isRight =
        $("splitToggle").checked &&
        x >= Number($("splitSlider").value) / 100;

    const activeMode = isRight ? rightMode : leftMode;
    const activeRGB = isRight ? rightRGB : leftRGB;

    $("position").textContent =
        `${(x * 100).toFixed(1)}%, ${(y * 100).toFixed(1)}%`;

    $("hsv").textContent =
        `(${(x * 360).toFixed(1)}°, ` +
        `${((1 - y) * 100).toFixed(1)}%, ` +
        `${(value * 100).toFixed(1)}%)`;

    $("format").textContent = activeMode;

    $("rgb").textContent =
        `(${activeRGB.join(", ")})`;

    $("hex").textContent =
        "#" + activeRGB.map(
            c => c.toString(16).padStart(2, "0")
        ).join("").toUpperCase();

    $("bits").textContent =
        activeRGB.map(
            c => c.toString(2).padStart(8, "0")
        ).join(" ");

    $("encoded").textContent =
        encodeColour(activeRGB, activeMode);

    $("leftSwatch").style.background =
        `rgb(${leftRGB.join(",")})`;

    $("rightSwatch").style.background =
        `rgb(${rightRGB.join(",")})`;
}

// --------------------------------------------------
// Pointer interaction
// --------------------------------------------------

let dragging = false;

canvas.addEventListener("pointerdown", event => {
    const rect = canvas.getBoundingClientRect();

    const x =
        (event.clientX - rect.left) / rect.width;

    const split =
        Number($("splitSlider").value) / 100;

    if (
        $("splitToggle").checked &&
        Math.abs(x - split) < 0.025
    ) {
        dragging = true;
        canvas.setPointerCapture(event.pointerId);
    }
});

canvas.addEventListener("pointermove", event => {
    if (dragging) {
        const rect = canvas.getBoundingClientRect();

        const x =
            (event.clientX - rect.left) / rect.width;

        $("splitSlider").value = Math.max(
            2,
            Math.min(98, Math.round(x * 100))
        );

        draw();
    }

    inspect(event);
});

canvas.addEventListener("pointerup", () => {
    dragging = false;
});

canvas.addEventListener("pointercancel", () => {
    dragging = false;
});

canvas.addEventListener("pointerleave", () => {
    if (!dragging) {
        $("position").textContent = "—";
    }
});

// --------------------------------------------------
// Control events
// --------------------------------------------------

[
    "leftMode",
    "rightMode",
    "valueSlider",
    "splitSlider",
    "splitToggle",
    "ditherToggle"
].forEach(id => {
    $(id).addEventListener("input", draw);
    $(id).addEventListener("change", draw);
});

window.addEventListener("resize", draw);

// --------------------------------------------------
// WebGL context handling
// --------------------------------------------------

canvas.addEventListener("webglcontextlost", event => {
    event.preventDefault();

    $("gpuStatus").textContent =
        "GPU context lost — reload required";

    program = null;
});

canvas.addEventListener("webglcontextrestored", () => {
    $("gpuStatus").textContent =
        "WebGL context restored — reinitialising";

    uniforms = {};
    quantTexture = null;

    initialise().catch(error => {
        console.error(error);
        $("gpuStatus").textContent = "Initialisation failed";
    });
});

// --------------------------------------------------
// Start
// --------------------------------------------------

initialise().catch(error => {
    console.error(error);
    $("gpuStatus").textContent = "Initialisation failed";
});
