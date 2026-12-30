// Four Stars · 2D drawing routines for Qt Quick. Eight-digit colors use #AARRGGBB.

'use strict';
const PI = Math.PI,
  TAU = 2 * PI,
  H = 900;
const { sin, cos, sqrt, min, max, pow, abs, exp, floor, round } = Math;
const mod = (v, m) => ((v % m) + m) % m,
  clamp = (v, lo = 0, hi = 1) => min(hi, max(lo, v)),
  mix = (a, b, t) => a + (b - a) * t;
function rng(seed) {
  return () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
}
function stops(g, items) {
  for (const [pos, color] of items) g.addColorStop(pos, color);
  return g;
}
function linear(c, x, y, u, v, items) {
  return stops(c.createLinearGradient(x, y, u, v), items);
}
function radial(c, x, y, r, items) {
  return stops(c.createRadialGradient(x, y, 0, x, y, r), items);
}
function box(c, x, y, w, h, color) {
  c.fillStyle = color;
  c.fillRect(x, y, w, h);
}
function arc(c, x, y, r, start, end, color, width = 1) {
  c.strokeStyle = color;
  c.lineWidth = width;
  c.beginPath();
  c.arc(x, y, r, start, end);
  c.stroke();
}
function ring(c, x, y, r, color, w = 1) {
  arc(c, x, y, r, 0, TAU, color, w);
}
function dot(c, x, y, r, color) {
  c.fillStyle = color;
  c.beginPath();
  c.arc(x, y, r, 0, TAU);
  c.fill();
}
function oval(c, x, y, rx, ry, color, angle = 0) {
  c.beginPath();
  c.ellipse(x - rx, y - ry, 2 * rx, 2 * ry);
  c.fillStyle = color;
  c.fill();
}
function line(c, x, y, xx, yy, color, width = 1) {
  c.beginPath();
  c.moveTo(x, y);
  c.lineTo(xx, yy);
  c.strokeStyle = color;
  c.lineWidth = width;
  c.stroke();
}
function poly(c, pts, color) {
  c.beginPath();
  c.moveTo(...pts[0]);
  for (let k = 1; k < pts.length; k++) c.lineTo(...pts[k]);
  c.closePath();
  c.fillStyle = color;
  c.fill();
}
function haze(c, x, y, r, color) {
  box(
    c,
    x - r,
    y - r,
    2 * r,
    2 * r,
    radial(c, x, y, r, [
      [0, color],
      [1, '#00' + color.slice(-6)]
    ])
  );
}
function glint(c, x, y, r, color, a = 0) {
  c.save();
  c.translate(x, y);
  c.rotate(a);
  poly(
    c,
    [
      [0, -r],
      [-0.11 * r, -0.09 * r],
      [-0.72 * r, 0],
      [-0.11 * r, 0.09 * r],
      [0, r],
      [0.11 * r, 0.09 * r],
      [0.72 * r, 0],
      [0.11 * r, -0.09 * r]
    ],
    color
  );
  c.restore();
}
function dust(c, w, h, n, seed, colors) {
  const rnd = rng(seed);
  for (let i = 0; i < n; i++) {
    const x = rnd() * w,
      y = rnd() * h,
      r = 0.32 + 1.3 * rnd() ** 5;
    dot(c, x, y, r, colors[floor(rnd() * colors.length)]);
  }
}
function paintLayer(c, L, w, h = H) {
  c.drawImage(L, 0, 0, w, h);
}
function create(ctx, index, width, height, dpr) {
  const scale = height / H;
  const W = width / scale;
  const draw = [sphere, radar, island][index](ctx, W, scale, dpr);
  return function (t) {
    ctx.save();
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    draw(ctx, t);
    ctx.restore();
  };
}

// Paint each static layer once at the output resolution. A Qt Canvas can
// use its own ImageData as a texture, without a file or network round trip.
function layer(c, w, h, scale, dpr, draw) {
  const width = round(w * scale),
    height = round(h * scale);
  c.save();
  c.setTransform(1, 0, 0, 1, 0, 0);
  c.clearRect(0, 0, width, height);
  c.setTransform(width / w, 0, 0, height / h, 0, 0);
  draw(c);
  c.restore();
  // Context2D draws in logical units. Its ImageData addresses physical
  // pixels, so a Retina screen needs the full backing image here.
  return c.getImageData(0, 0, round(width * dpr), round(height * dpr));
}
function paintPath(c, d, fill, stroke, width = 1) {
  c.beginPath();
  c.path = d;
  if (fill) {
    c.fillStyle = fill;
    c.fill();
  }
  if (stroke) {
    c.lineWidth = width;
    c.strokeStyle = stroke;
    c.stroke();
  }
}
function conic(c, a, colors) {
  const g = c.createConicalGradient(0, 0, -a);
  for (const [pos, color] of colors) g.addColorStop(1 - pos, color);
  return g;
}

// The lit face, its four inlaid stars and the moving line of light use
// one fixed-pitch character grid. Pre-render the unchanging characters.
function sphere(ctx, W, scale, dpr) {
  const cx = W / 2,
    R = 259,
    rand = rng(101),
    cells = [],
    shimmers = [];
  const bg = layer(ctx, W, H, scale, dpr, (c) => {
    box(
      c,
      0,
      0,
      W,
      H,
      radial(c, cx, 433, 850, [
        [0, '#302126'],
        [0.34, '#13131d'],
        [0.68, '#080e19'],
        [1, '#030611']
      ])
    );
    dust(c, W, H, 850, 102, ['#75f7dcaa', '#44f69b55', '#5b8095be', '#44ffc094', '#20afa9b8']);
    // Fine engraved cloud banks frame the floating sphere.
    for (const side of [-1, 1]) {
      c.save();
      c.translate(side === 1 ? 0 : W, H);
      c.scale((side * W) / 1600, 1);
      for (let i = 0; i < 10; i++) {
        const d = i * 8;
        c.strokeStyle = 'rgba(183,105,64,' + (0.06 + 0.012 * i) + ')';
        c.lineWidth = 1.2;
        c.beginPath();
        c.moveTo(-5, -250 + d * 1.8);
        c.bezierCurveTo(15, -264 + d * 1.9, 107, -269 + d * 1.65, 145, -205 + d * 1.5);
        c.bezierCurveTo(198, -237 + d * 1.3, 265, -212 + d, 278, -177 + d);
        c.bezierCurveTo(331, -240 + d, 436, -211 + d, 442, -156 + d);
        c.bezierCurveTo(505, -192 + d, 575, -141 + d, 578, -111 + d);
        c.bezierCurveTo(665, -133 + d, 657, -98 + d, 800, -92 + d);
        c.stroke();
      }
      c.restore();
    }
    haze(c, cx, 460, 490, '#28e65310');
  });
  const pos = [
    [0, -121],
    [-121, 0],
    [121, 0],
    [0, 121]
  ];
  const stars = pos.map(([x, y]) =>
    Array.from({ length: 10 }, (_, i) => {
      const a = (i * PI) / 5 - PI / 2,
        l = i % 2 ? 29.6 : 70;
      return [x + cos(a) * l, y + sin(a) * l];
    })
  );
  const inStar = (x, y) =>
    stars.some((p) => {
      let inside = false;
      for (let i = 0, l = 9; i < 10; l = i++) {
        const [a, b] = p[i],
          [d, e] = p[l];
        if (b > y != e > y && x < ((d - a) * (y - b)) / (e - b) + a) inside = !inside;
      }
      return inside;
    });
  const slots = '.:~-=+*xO0#%@';
  for (let row = -22; row <= 22; row++)
    for (let col = -33; col <= 33; col++) {
      const x = col * 8.2,
        y = row * 12.2;
      const u = x / R,
        v = y / R,
        rr = u * u + v * v;
      if (rr > 0.992) continue;
      const z = sqrt(1 - rr),
        inside = inStar(x, y);
      const intensity = clamp(
        0.39 + z * 0.28 - u * 0.21 - v * 0.31 + sin(v * 9 + u * 7) * 0.038 + rand() * 0.17
      );
      let glyph = slots[round(intensity * (slots.length - 1))];
      if (rand() < 0.18) glyph = '*/=+%:XO'[floor(8 * rand())];
      if (inside) glyph = rand() > 0.6 ? 'x' : '·';
      cells.push({ x, y, z, inside, intensity, glyph, offset: rand() * TAU });
    }
  for (let i = 0; i < 118; i++)
    shimmers.push({
      d: rand() > 0.5 ? 1 : -1,
      dx: rand() ** 1.45 * 520,
      y: rand() * 1040,
      q: rand() * TAU,
      v: 6 + 14 * rand(),
      r: 0.65 + rand() ** 3 * 2.3
    });
  const S = 680,
    A = S / 2;
  const ball = layer(ctx, S, S, scale, dpr, (c) => {
    c.translate(A, A);
    haze(c, 0, 0, 340, '#e6ff791d');
    ring(c, 0, 0, R + 3, '#40ff9015', 8);
    dot(c, 0, 0, R + 1, '#d56711');
    c.save();
    c.beginPath();
    c.arc(0, 0, R, 0, TAU);
    c.clip();
    const glass = stops(c.createRadialGradient(-105, -119, 2, 5, 10, 261), [
      [0, '#ffda73'],
      [0.17, '#f9a32a'],
      [0.49, '#f57912'],
      [0.74, '#d44a08'],
      [0.91, '#982807'],
      [1, '#f98b12']
    ]);
    dot(c, 0, 0, R, glass);
    haze(c, -9, 187, 237, '#99ff9e1f');
    c.strokeStyle = '#77ffa44b';
    c.lineWidth = 1;
    for (let i = -256; i < 258; i += 4) line(c, -260, i, 260, i, '#281c0005', 1);
    for (const points of stars) {
      c.save();
      poly(
        c,
        points,
        linear(c, 0, -178, 0, 165, [
          [0, '#9c130d'],
          [0.58, '#6f090b'],
          [1, '#8a100d']
        ])
      );
      c.strokeStyle = '#680a04';
      c.lineWidth = 2;
      c.stroke();
      c.restore();
    }
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    c.font = 'bold 13px JetBrains Mono';
    for (const { x, y, glyph, inside, intensity: v } of cells) {
      c.fillStyle = inside
        ? '#9e35020a'
        : v > 0.87
          ? '#fff1a9'
          : v > 0.71
            ? '#ffd767'
            : v > 0.59
              ? '#ffb030'
              : v > 0.43
                ? '#ff9724'
                : '#fe8326';
      c.fillText(glyph, x, y);
    }
    c.translate(-122, -145);
    c.rotate(-0.7);
    c.scale(1, 0.27);
    haze(c, 0, 0, 111, '#e8fffbd8');
    c.restore();
    arc(c, 0, 0, R - 6, 3.33, 4.91, '#dcffe474', 2.6);
    arc(c, 0, 0, R - 6, 0.49, 1.26, '#9bffeb75', 2.0);
    arc(c, 0, 0, R + 1, 3.65, 5.1, '#fff6bf', 1.9);
    arc(c, 0, 0, R + 1, -0.5, 1.97, '#77ffbd42', 1.4);
    arc(c, 0, 0, R - 15, 2.55, 3.05, '#ff9548', 1.5);
  });
  return (c, t) => {
    paintLayer(c, bg, W);
    const x0 = cx + sin(t * 0.259) * 17,
      y0 = 436 + sin(0.82 * t + 0.5) * 10 + sin(t * 0.319) * 6;
    const cast = sin(0.82 * t + 0.5);
    c.save();
    c.translate(x0, 800);
    c.scale(1, 0.091);
    haze(c, 0, 0, 222 + cast * 9, '#49eb6d0b');
    haze(c, 0, 0, 112, '#52ff9d31');
    c.restore();
    for (const p of shimmers) {
      const y = mod(p.y - p.v * t, 1040) - 65,
        f = sin(p.q + t * 1.15);
      const x = x0 + p.d * (225 + p.dx + 29 * sin(y * 0.007 + p.q));
      c.globalAlpha = (0.72 + 0.26 * f) * clamp((820 - y) / 96) * clamp(y / 119);
      if (p.r > 1.82) {
        haze(c, x, y, p.r * 5.5, '#53ff9426');
        glint(c, x, y, (2.7 + f) * p.r, '#ffd789', 0.16);
      } else dot(c, x, y, p.r, '#ffbd5e');
    }
    c.globalAlpha = 1;
    c.translate(x0, y0);
    c.drawImage(ball, -A, -A, S, S);
    const scan = mod(t * 0.131 + 0.155, 1.0),
      sx = mix(-489, 495, scan),
      g = clamp(sin(scan * PI) * 2);
    c.save();
    c.beginPath();
    c.arc(0, 0, R - 1, 0, TAU);
    c.clip();
    box(
      c,
      -R,
      -R,
      2 * R,
      2 * R,
      linear(c, sx - 78, -42, sx + 78, 42, [
        [0, '#00fff9ce'],
        [0.39, '#1afff3b4'],
        [0.57, '#49fffce5'],
        [1, '#00fff0a0']
      ])
    );
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    c.font = 'bold 13px JetBrains Mono';
    c.fillStyle = '#fffbdb';
    for (const q of cells) {
      const e = abs(q.x + 0.54 * q.y - sx - 30 * (1 - q.z));
      if (e > 48 || q.inside) continue;
      c.globalAlpha = clamp((48 - e) / 23) * (0.81 + 0.17 * sin(t * 2 + q.offset)) * g;
      c.fillText(q.glyph, q.x, q.y);
    }
    c.restore();
    c.globalAlpha = 1;
    let aa = 4.033 + 0.255 * sin(t * 0.39);
    let xx = cos(aa) * (R - 19),
      yy = sin(aa) * (R - 19);
    haze(c, xx, yy, 54, '#88fff2a6');
    glint(c, xx, yy, 26 + 7 * cos(3.61 * t), '#fff6c6', 0.19);
    c.globalAlpha = 0.65 + 0.3 * sin(2 * t);
    glint(c, 189, 150, 8, '#fff8b4', 0.36);
  };
}

function radar(ctx, W, scale, dpr) {
  const R = 278,
    centerY = 479,
    cx = W / 2,
    rand = rng(19);
  const metal = [
    [0, '#9cbab4'],
    [0.05, '#e5faf1'],
    [0.12, '#425f64'],
    [0.26, '#213539'],
    [0.46, '#617d7b'],
    [0.52, '#ddede0'],
    [0.72, '#435a5a'],
    [0.89, '#213937'],
    [1, '#91b3ab']
  ];
  const background = layer(ctx, W, H, scale, dpr, (c) => {
    box(
      c,
      0,
      0,
      W,
      H,
      radial(c, cx, 400, 800, [
        [0, '#0b302a'],
        [0.5, '#051916'],
        [1, '#020908']
      ])
    );
    // Contours suggest a survey map without competing with the display.
    for (let j = 0; j < 4; j++) {
      const [x, y, w, h] = [
        [-52, 160, 433, 264],
        [W + 132, 652, 540, 345],
        [166, 940, 277, 190],
        [W - 110, -126, 334, 236]
      ][j];
      for (let k = 0; k < 32; k++) {
        const factor = 0.06 + k * 0.047;
        c.beginPath();
        for (let p = 0; p <= 128; p++) {
          const a = (TAU * p) / 128,
            n =
              1 +
              0.135 * sin(a * 3 + j + factor) +
              0.069 * cos(6 * a - j * 3.5 + factor * 3) +
              0.037 * sin(8 * a + cos(3 * a) * 2 - factor) +
              0.024 * sin(17 * a - j * 4 + factor * 4);
          c.lineTo(
            x + (w * cos(a) + h * 0.22 * sin(a)) * n * factor,
            y + (h * sin(a) - w * 0.105 * cos(a)) * n * factor
          );
        }
        c.closePath();
        c.lineWidth = k % 4 ? 1.1 : 1.8;
        c.strokeStyle = k % 4 ? '#25449783' : '#2d55ae87';
        c.stroke();
      }
    }
    for (let x = cx % 140; x < W; x += 140)
      for (let y = 60; y < H; y += 140) {
        line(c, x - 5, y, x + 5, y, '#87598987', 1.5);
        line(c, x, y - 5, x, y + 5, '#87598987', 1.5);
      }
    dust(c, W, H, 850, 846, ['#2740c498', '#319fc2b0', '#1a487a7e', '#2b429683']);
    haze(c, cx, centerY, 454, '#3356f783');
    c.translate(cx, centerY);
    c.save();
    dot(
      c,
      0,
      18,
      368,
      radial(c, 0, 18, 368, [
        [0, '#010605'],
        [0.84, '#c5010605'],
        [1, '#00010605']
      ])
    );
    c.restore();
    // The crown is set into the upper shoulder of the housing.
    function bezel(x, y, w, h, fill, rad, edge) {
      c.beginPath();
      c.roundedRect(x, y, w, h, rad, rad);
      c.fillStyle = fill;
      c.fill();
      if (edge) {
        c.lineWidth = 2.8;
        c.strokeStyle = edge;
        c.stroke();
      }
    }
    const steel = linear(c, -39, 0, 39, 0, [
      [0, '#334e4b'],
      [0.1, '#70877d'],
      [0.24, '#f0f9d6'],
      [0.38, '#82a397'],
      [0.79, '#375754'],
      [0.96, '#94b7a5'],
      [1, '#34443e']
    ]);
    bezel(-36, -398, 72, 81, steel, 10, '#0a1716');
    bezel(-42, -401, 84, 30, steel, 7, '#001517');
    line(c, -36, -397, 36, -397, '#99fdffee', 2);
    for (let x = -33; x <= 34; x += 4.4) line(c, x, -392, x, -373, '#8f162c2c', 1.4);
    bezel(-45, -361, 90, 40, steel, 9, '#0a1716');
    line(c, -37, -357, 37, -357, '#bbe6ffe4', 2);
    dot(c, 0, 0, 339, '#040e10');
    dot(c, 0, 0, 335, conic(c, -2.47, metal));
    ring(c, 0, 0, 332, '#5cc7e2d3', 2);
    const side = linear(c, 0, -325, 0, 330, [
      [0, '#e4f3d7'],
      [0.12, '#8da497'],
      [0.3, '#476461'],
      [0.64, '#263e3e'],
      [0.94, '#142728'],
      [1, '#45615b']
    ]);
    dot(c, 0, 0, 324, side);
    ring(c, 0, 0, 319, '#f2061d1a', 3);
    dot(c, 0, 0, 314, '#0b1c1b');
    ring(c, 0, 0, 314, '#81a7cbc0', 1.5);
    for (let j = 0; j < 120; j++) {
      const a = ((j - 30) * TAU) / 120;
      let n = j % 15 === 0 ? 12 : j % 5 === 0 ? 9 : 4;
      const cs = cos(a),
        sn = sin(a);
      line(
        c,
        cs * 309,
        sn * 309,
        cs * (309 - n),
        sn * (309 - n),
        j % 15 === 0 ? '#d0f4b9' : j % 5 === 0 ? '#87bdb1' : '#54736b',
        j % 5 === 0 ? 2.6 : 1.4
      );
    }
    for (let i = 0; i < 4; i++) {
      let a = -PI / 2 + PI / 4 + (i * PI) / 2,
        x = 302 * cos(a),
        y = 302 * sin(a);
      dot(c, x, y, 8, '#0c2222');
      dot(
        c,
        x,
        y,
        5.3,
        linear(c, x - 3, y - 3, x + 5, y + 4, [
          [0, '#b7cab1'],
          [1, '#41675b']
        ])
      );
      line(c, x - 3.6, y - 2.3, x + 3.6, y + 2.3, '#233533', 2);
    }
    poly(
      c,
      [
        [0, -292],
        [8, -307],
        [-8, -307]
      ],
      '#ff924e'
    );
    ring(c, 0, 0, 288, '#688e7c', 4);
    ring(c, 0, 0, 284, '#001611', 4);
    dot(
      c,
      0,
      0,
      R,
      radial(c, -21, 1, R + 30, [
        [0, '#06532f'],
        [0.56, '#063521'],
        [0.85, '#032417'],
        [1, '#03120f']
      ])
    );
    c.save();
    c.beginPath();
    c.arc(0, 0, R, 0, TAU);
    c.clip();
    for (let i = -8; i <= 8; i++) {
      let p = i * 37;
      const cl = i === 0 ? '#c986fe8f' : i % 2 ? '#585cf582' : '#735cf582';
      line(c, p, -290, p, 290, cl, i === 0 ? 1.8 : 1.2);
      line(c, -290, p, 290, p, cl, i === 0 ? 1.8 : 1.2);
    }
    for (let x = -7; x <= 7; x++) for (let y = -7; y <= 7; y++) dot(c, x * 37, y * 37, 1.15, '#8d98f8a4');
    for (let i = 1; i <= 3; i++) ring(c, 0, 0, (R * i) / 4, '#6b90f491', 1.5);
    c.setLineDash([3, 6]);
    ring(c, 0, 0, R - 14, '#6baeefac', 2);
    c.setLineDash([]);
    for (let y = -280; y <= 280; y += 4.5) line(c, -300, y, 300, y, '#420b140d', 1.35);
    for (let k = 0; k < 1250; k++) dot(c, rand() * 563 - 280, rand() * 563 - 280, 0.85, '#1ec8ffc6');
    c.restore();
    ring(c, 0, 0, R - 2, '#8c68fa6e', 2.5);
    arc(c, 0, 0, 328, -2.77, -1.93, '#a3d5f0dc', 2);
  });
  const signals = [
    [-156, -126],
    [-37, -178],
    [128, -94],
    [189, 37],
    [-110, 153],
    [-69, 58],
    [94, 126]
  ];
  return (c, t) => {
    paintLayer(c, background, W);
    c.translate(cx, centerY);
    c.save();
    c.beginPath();
    c.arc(0, 0, R - 1, 0, TAU);
    c.clip();
    const a = t * (TAU / 7.2) - 0.69;
    c.save();
    c.rotate(a);
    const sweep = conic(c, -PI, [
      [0, '#0000f36b'],
      [0.16, '#0000f36b'],
      [0.32, '#1424f76e'],
      [0.455, '#5646fa68'],
      [0.498, '#8f85ff77'],
      [0.5, '#c9a1ff68'],
      [0.501, '#0000f36b'],
      [1, '#0000f36b']
    ]);
    dot(c, 0, 0, R, sweep);
    line(c, 0, 0, R, 0, '#276eff70', 13);
    line(c, 0, 0, R, 0, '#406eff70', 6);
    line(c, 0, 0, R, 0, '#9bff80', 2.8);
    line(c, 0, 0, R, 0, '#efffc8', 1.05);
    c.restore();
    for (const [i, p] of signals.entries()) {
      const x = p[0] + 4.4 * sin(t * 0.22 + i * 6.4),
        y = p[1] + 4 * cos(t * 0.25 + i * 0.63);
      const since = mod(a - Math.atan2(y, x), TAU),
        pulse = exp(-2.55 * since);
      const intensity = 0.79 + 0.15 * cos(t * 2.35 + i * 2.5) + pulse * 0.38;
      const r = 9.5 + intensity * 1.8 + 2.1 * pulse;
      if (since < 1.06) {
        c.globalAlpha = (1 - since / 1.06) ** 2;
        ring(c, x, y, 16 + 55 * since, '#fbfa6d', 2.2);
      }
      c.globalAlpha = min(1, intensity);
      haze(c, x, y, r * 3.3, '#87e3ef37');
      haze(c, x, y, r * 1.56, '#a6fff722');
      dot(c, x, y, r, '#ec9413');
      dot(c, x, y, r - 1.25, '#fff36b');
      dot(c, x - 1, y - 1, r * 0.64, '#fffab3');
      c.globalAlpha = 1;
    }
    c.lineWidth = 2.2;
    ring(c, 0, 0, 12, '#bafc9a', 1.9);
    for (let d of [-1, 1]) {
      line(c, 0, 8 * d, 0, 22 * d, '#cefea3', 2);
      line(c, 8 * d, 0, 22 * d, 0, '#cefea3', 2);
    }
    dot(c, 0, 0, 3, '#fcffbd');
    // Glancing reflection on the polished glass.
    c.beginPath();
    c.moveTo(-276, -25);
    c.bezierCurveTo(-193, -165, 18, -210, 181, -215);
    c.lineTo(191, -293);
    c.lineTo(-286, -322);
    c.closePath();
    c.fillStyle = linear(c, -86, -257, -36, -105, [
      [0, '#22d9ffd5'],
      [1, '#02fbfada']
    ]);
    c.fill();
    arc(c, 0, 0, 270, -2.83, -2.52, '#5aedfdd1', 3);
    arc(c, 0, 0, 270, -2.49, -2.44, '#46edfdd1', 3);
    c.restore();
  };
}

function island(ctx, W, scale, dpr) {
  const sea = 592,
    center = W * 0.356,
    moon = W * 0.765,
    my = 166,
    rand = rng(437);
  const lights = [],
    waves = [],
    glimmers = [];
  for (let i = 0; i < 164; i++)
    lights.push([W * rand(), rand() ** 1.23 * 524, rand() * TAU, 0.46 + rand() ** 3 * 2.6]);
  for (let i = 0; i < 540; i++)
    waves.push([W * rand(), rand() ** 1.45 * 307, rand() * TAU, rand(), rand(), rand()]);
  for (let i = 0; i < 127; i++) glimmers.push([rand() + rand() - 1, rand(), rand() * TAU, rand()]);
  function skyCloud(c, x, y, sz, color, edge, seed, mirror = 1) {
    let rr = rng(seed);
    c.save();
    c.translate(x, y);
    c.scale(mirror * sz, sz);
    c.beginPath();
    const path = c;
    path.moveTo(-90, 7);
    for (let j = 0; j < 12; j++) {
      const px = -89 + j * 30,
        l = 10 + rr() * 10,
        hh = (3 + rr() * 25) * sin((j + 0.4) * 0.265);
      path.bezierCurveTo(px - 3, -hh * 1.28, px + l + 10, -hh * 1.43, px + 30, -hh * 0.32 - rr() * 4);
    }
    path.lineTo(292, 2);
    path.quadraticCurveTo(134, 6, -90, 7);
    path.closePath();
    c.fillStyle = linear(c, 0, -31, 0, 9, [
      [0, color],
      [0.64, '#d1' + color.slice(1)],
      [1, '#59' + edge.slice(1)]
    ]);
    c.fill();
    for (let i = 0; i < 11; i++) {
      const xx = -186 + rr() * 455,
        yy = 3 + rr() * 22;
      oval(c, xx, yy, 6 + rr() ** 2 * 71, 0.55 + rr() * 1.35, i % 4 ? color : edge);
    }
    c.restore();
  }
  const bg = layer(ctx, W, H, scale, dpr, (c) => {
    box(
      c,
      0,
      0,
      W,
      H,
      linear(c, 0, 0, 0, sea, [
        [0, '#030c22'],
        [0.29, '#102153'],
        [0.54, '#223d80'],
        [0.74, '#665894'],
        [0.9, '#cc7699'],
        [1, '#ffb381']
      ])
    );
    haze(c, W * 0.71, 622, 516, '#55ffa29b');
    const skyRng = rng(676);
    for (let i = 0; i < 2100; i++) {
      const x = skyRng() * W,
        y = skyRng() ** 1.62 * 531;
      c.globalAlpha = (1 - y / 520) * skyRng() * 0.83;
      dot(c, x, y, skyRng() ** 3 * 1.14 + 0.36, i % 4 ? '#ecf9ff' : '#98adf9');
    }
    c.globalAlpha = 1;
    for (let i = 0; i < 680; i++) {
      const x = skyRng() * W,
        y = 643 - 0.54 * x + (skyRng() + skyRng() + skyRng() - 1.5) * 207;
      if (y < 0 || y > 420) continue;
      oval(c, x, y, 1.26, 0.65, '#4ddef9ff');
    }
    haze(c, moon, my, 302, '#556590e2');
    haze(c, moon, my, 156, '#609dcaff');
    c.save();
    c.translate(moon, my);
    c.rotate(-0.32);
    paintPath(c, 'M-14 -65 A66 66 0 1 1 -55 37 A62 62 0 0 0 -14 -65Z', '#f3f8e8');
    c.shadowBlur = 18 * scale;
    c.shadowColor = '#eff9ff';
    paintPath(c, 'M-14 -65 A66 66 0 1 1 -55 37 A62 62 0 0 0 -14 -65Z', '#f0fcff');
    c.restore();
    skyCloud(c, 43, 286, 1.82, '#202c63', '#5862a1', 62);
    skyCloud(c, 249, 362, 0.82, '#464781', '#9f729f', 24);
    skyCloud(c, W - 130, 330, 1.1, '#373e7d', '#6d5890', 44, -1);
    skyCloud(c, W - 52, 427, 1.48, '#57528b', '#c682a4', 48, -1);
    skyCloud(c, W * 0.625, 485, 0.6, '#ac6f9e', '#ffb5bf', 4);
    skyCloud(c, W - 43, 550, 0.71, '#b56f96', '#eeacbd', 20, -1);
    skyCloud(c, 188, 505, 1.04, '#996597', '#eea087', 62);
    for (let n = 0; n < 39; n++) {
      let x = rand() * W,
        y = 407 + rand() * 181;
      oval(c, x, y, 10 + rand() ** 2 * 140, 0.52 + rand() * 1.6, n % 3 ? '#27ffe7b4' : '#4af0b4c7');
    }
    // Distant headlands taper into the horizon.
    for (let j = 0; j < 2; j++) {
      const pts = [[0, sea + 8]];
      for (let k = 0; k <= W; k += 4) {
        const x = k / W,
          y = sin(k * 0.012 + j ** 2) + 0.3 * sin(k * 0.04 + j) + 0.106 * sin(0.117 * k) + 0.035 * sin(k);
        const z = max(0, 1 - x * 8.9, x * 8.6 - 7.38);
        pts.push([k, sea + 3 - z * (66 + 13 * y - 23 * j) - z ** 0.4 * (9 + 9 * sin(k * 0.024))]);
      }
      poly(c, [...pts, [W, sea + 12]], j ? '#222f5b' : '#684f84');
    }
    box(
      c,
      0,
      sea,
      W,
      H - sea,
      linear(c, 0, sea, 0, H, [
        [0, '#715f96'],
        [0.065, '#45528f'],
        [0.2, '#263d78'],
        [0.5, '#112c57'],
        [0.79, '#091d40'],
        [1, '#041129']
      ])
    );
    line(c, 0, sea, W, sea, '#89e2adc5', 1.8);
    c.save();
    c.translate(moon, sea + 27);
    c.scale(1, 1.3);
    haze(c, 0, 0, 191, '#45aad7ea');
    c.restore();
    for (let k = 0; k < 930; k++) {
      let d = rand() ** 1.7 * 305;
      oval(
        c,
        rand() * W,
        sea + d,
        3 + rand() ** 2 * (23 + 0.17 * d),
        0.5 + d * 0.003,
        k % 4 ? '#4d061338' : '#4a53afde'
      );
    }
  });

  function palms(c, x, y, dx, dy, k, seed, t) {
    // Tapered, bowed trunk with individual leaflets on curved fronds.
    const leaf = rng(seed),
      rx = x + dx,
      ry = y - dy,
      sign = dx >= 0 ? 1 : -1;
    const bend = sign * (-64 * k),
      nodes = [];
    for (let i = 0; i <= 30; i++) {
      const v = i / 30;
      nodes.push({
        x: x + dx * v + bend * sin(v * PI) + sin(v * 7) * 3,
        y: y - dy * v,
        w: (16 - 10 * v) * k
      });
    }
    poly(
      c,
      [
        ...nodes.map((u) => [u.x - u.w, u.y]),
        ...nodes
          .slice()
          .reverse()
          .map((u) => [u.x + u.w, u.y])
      ],
      '#080f26'
    );
    for (let i = 0; i < 30; i++) {
      const a = nodes[i],
        b = nodes[i + 1];
      line(c, a.x + a.w * 0.78, a.y - 1, b.x + b.w * 0.79, b.y + 2, '#493250', a.w * 0.35);
      line(c, a.x - a.w * 0.3, a.y, a.x + a.w, a.y - 3, '#2f2441', 2 * k);
    }
    c.save();
    c.translate(rx, ry);
    c.scale(k, k);
    c.rotate(0.014 * sin(t * 1.3 + seed));
    for (let [j, [ax, ay, peak]] of [
      [-95, 127, 88],
      [149, 72, 79],
      [-176, 36, 104],
      [56, 150, 53],
      [-75, -83, 85],
      [121, -54, 102],
      [-48, 112, 14],
      [175, -5, 104],
      [12, -115, 35]
    ].entries()) {
      const sg = Math.sign(ax),
        sway = sin(t * 1.12 + j * 1.94 + seed);
      const size = 0.92 + 0.15 * leaf();
      ax = ax * size + sway * 5;
      ay = ay * size + sway * 4;
      const fn = (v) => [ax * v, ay * v - peak * 3.0 * v * (1 - v)];
      const green = j % 2 ? '#071429' : '#0b1a34',
        rim = j % 3 ? '#194263' : '#2a4168';
      const [X, Y] = fn(1);
      for (let f = 0; f < 2; f++) {
        for (let i = 0; i < 15; i++) {
          const v = 0.96 - i * 0.06;
          const [a, b] = fn(v),
            [e, g] = fn(max(0, v - 0.105));
          const L = (19 + sin(PI * v) * 30) * (0.81 + leaf() * 0.55),
            u = sg * (9 + v * 16 + L * 0.32) * (f ? 1 : 0.33);
          const h = L * (1 - 0.49 * v) * (f ? 0.88 : 1.23),
            xx = a + u + sway * 3,
            yy = b + h;
          c.beginPath();
          c.moveTo(e, g);
          c.quadraticCurveTo(a + sg * 11, b + h * 0.36, xx, yy);
          c.quadraticCurveTo(a + sg * 3, b + h * 0.37, a, b - 2);
          c.fillStyle = f ? green : '#061025';
          c.fill();
          if (i % 2 === 0 && f) line(c, a, b + 1, a + (xx - a) * 0.7, b + h * 0.59, rim, 0.95);
        }
      }
      c.beginPath();
      c.moveTo(0, 0);
      c.quadraticCurveTo(ax * 0.5, ay * 0.5 - peak * 1.5, X, Y);
      c.strokeStyle = green;
      c.lineWidth = 6;
      c.stroke();
      c.strokeStyle = rim;
      c.lineWidth = 1.8;
      c.stroke();
    }
    dot(c, -3, 7, 10, '#0a1529');
    dot(c, 9, 8, 8, '#11203a');
    c.restore();
  }
  const islandArt = layer(ctx, 1050, 540, scale, dpr, (c) => {
    c.translate(525, -203);
    c.lineJoin = 'round';
    const ink = '#0b112b',
      blue = '#516787',
      shadow = '#172039',
      coral = '#e78471';
    const foliage = (x, y, w, h, seed) => {
      const r = rng(seed);
      for (let i = 0; i < 34; i++) {
        const f = r() * 2 - 1,
          ry = sqrt(1 - f * f),
          px = x + f * w,
          py = y - ry * h * r();
        const radius = 6 + r() * 15;
        dot(c, px, py - 2, radius, i % 3 ? '#274761' : '#235171');
        dot(c, px - 1.5, py, radius, i % 3 ? '#08172d' : '#102340');
      }
    };
    // Grass, sand and the narrow rim of foam.
    paintPath(
      c,
      'M-425 705 Q-357 656 -259 655 Q20 615 324 661 Q423 663 469 698 Q397 726 -130 725 Q-360 722 -425 705Z',
      '#1d8598'
    );
    paintPath(
      c,
      'M-414 703 Q-316 647 -240 657 L-138 646 L208 643 L309 659 Q429 663 464 697 Q315 723 -220 720 Q-379 718 -414 703Z',
      '#3f4e72'
    );
    paintPath(
      c,
      'M-398 691 Q-245 621 -166 645 Q207 589 422 686 Q306 657 180 683 Q26 698 -155 667 Q-305 680 -398 691Z',
      '#0b2338'
    );
    paintPath(
      c,
      'M66 653 L122 649 Q107 663 166 679 Q192 691 140 713 L66 717 Q145 688 100 678 Q49 673 66 653Z',
      '#b07778'
    );
    for (let i = 0; i < 182; i++) {
      const sx = rand() * 657 - 329,
        sy = rand() * 24 + 684;
      oval(c, sx, sy, rand() * 7 + 0.6, rand() * 1.6 + 0.2, i % 3 ? '#778c8297' : '#5e131b34');
    }
    foliage(-262, 650, 81, 53, 56);
    foliage(282, 651, 92, 45, 13);
    // Side and front weatherboards.
    const facade = 'M-65 506 L52 350 L174 498 L174 650 L-65 657Z';
    paintPath(c, 'M-21 537 L-207 539 L-207 647 L-61 658Z', '#572d4c', ink, 5);
    for (let y = 538; y < 649; y += 11) line(c, -205, y, -61, y, '#281b39', 2);
    paintPath(
      c,
      facade,
      linear(c, -62, 500, 163, 507, [
        [0, '#88435f'],
        [0.73, '#b7556a'],
        [1, '#bd6172']
      ]),
      ink,
      6
    );
    c.save();
    c.beginPath();
    c.path = facade;
    c.clip();
    for (let y = 358; y < 657; y += 10.5) {
      line(c, -70, y, 183, y - 7, '#a8351830', 1.75);
      line(c, -70, y + 2, 183, y - 5, '#3df87c81', 1);
    }
    paintPath(c, 'M-72 494L53 339L188 485L180 520L57 369L-75 541Z', '#8c201d3b');
    c.restore();
    line(c, -60, 510, -60, 657, '#50203a', 6);
    line(c, -56, 512, -56, 657, coral, 1.5);
    line(c, 169, 507, 169, 646, '#76ffe3c4', 3.2);
    // Chimney and roof tiles.
    paintPath(c, 'M-113 392L-113 333L-85 330L-85 382Z', '#30304a', ink, 4);
    paintPath(c, 'M-91 334L-85 330L-85 368L-91 379Z', '#79739a');
    paintPath(c, 'M-118 337L-118 326L-84 323L-79 332Z', '#575778', ink, 3);
    const roof = 'M-231 537L-116 368L55 336L-64 516Z';
    paintPath(
      c,
      roof,
      linear(c, -52, 348, -42, 514, [
        [0, '#a54354'],
        [1, '#53203a']
      ]),
      ink,
      5
    );
    c.save();
    c.beginPath();
    c.path = roof;
    c.clip();
    for (let k = 0; k < 13; k++) {
      const y = 355 + k * 15;
      line(c, -252, y + 30, 96, y - 32, '#350e24', 2.6);
      line(c, -252, y + 32, 96, y - 30, '#44e16a70', 1.8);
      for (let j = -4; j < 9; j++) {
        let x = j * 26 - 129 - k * 9.2;
        line(c, x, y - 15 - (x + 15) * 0.177, x - 9, y - 1 - (x + 6) * 0.177, '#361527', 1.55);
      }
    }
    c.restore();
    line(c, -116, 368, 57, 336, '#ffd6aa', 3.6);
    line(c, -231, 539, -64, 518, ink, 11);
    line(c, -231, 535, -65, 513, blue, 3.5);
    paintPath(c, 'M-75 517L53 331L192 502L179 505L53 353L-59 514Z', '#511830', ink, 4.6);
    paintPath(c, 'M-75 517L53 330L192 502', null, '#e88179', 4);
    line(c, 53, 332, 192, 502, '#ffc7a2', 2.5);
    // Attic dormer.
    paintPath(c, 'M-175 477L-175 419L-146 373L-111 407L-111 466Z', '#873f52', ink, 4);
    paintPath(c, 'M-116 410L-76 397L-108 366L-147 371Z', '#63273d', ink, 3);
    paintPath(c, 'M-183 431L-146 371L-106 415', null, ink, 7);
    paintPath(c, 'M-183 426L-146 368L-106 409', null, '#cf786f', 3);
    // Small framed windows and shutters.
    function windowAt(x, y, w, h, on, shutters) {
      if (on) haze(c, x + w / 2, y + h / 2, w * 1.85, '#84ff9934');
      for (const d of shutters ? [-1, 1] : []) {
        const k = x + (d < 0 ? -19 : w + 5);
        box(c, k, y, 14, h, '#11213a');
        line(c, k + 2, y, k + 2, y + h, blue, 1.5);
        for (let j = 6; j < h; j += 5) line(c, k + 3, y + j, k + 11, y + j, '#40516a', 1);
      }
      box(c, x - 5, y - 5, w + 10, h + 10, '#141a2a');
      box(c, x - 2, y - 2, w + 4, h + 4, on ? '#f09245' : '#5b5264');
      box(
        c,
        x,
        y,
        w,
        h,
        on
          ? linear(c, x, y, x, y + h, [
              [0, '#ffe599'],
              [0.77, '#ffbd51'],
              [1, '#ff8835']
            ])
          : '#101f3c'
      );
      line(c, x + w / 2, y - 2, x + w / 2, y + h + 3, '#341e31', 3.6);
      line(c, x - 2, y + h * 0.46, x + w + 2, y + h * 0.46, '#302134', 3.2);
      line(c, x - 6, y + h + 4, x + w + 6, y + h + 4, ink, 6);
    }
    windowAt(-159, 416, 29, 43, true, false);
    windowAt(-167, 561, 60, 58, false, true);
    windowAt(-23, 548, 54, 68, true, true);
    // Painted name under the roof.
    c.save();
    c.translate(52, 449);
    c.rotate(-0.037);
    c.scale(0.82, 1);
    c.fillStyle = '#36102a';
    c.font = 'bold 37px DejaVu Sans';
    c.textAlign = 'center';
    c.fillText('KAME', 0, -4);
    c.fillText('HOUSE', 0, 33);
    c.restore();
    // Porch, steps, columns and lamps.
    box(c, 56, 516, 115, 136, '#dc23162d');
    box(c, 79, 541, 57, 107, '#401d31');
    box(c, 86, 546, 43, 90, '#552b3b');
    box(c, 91, 551, 33, 35, '#ee8b48');
    box(c, 96, 555, 23, 28, '#ffcb6a');
    dot(c, 122, 603, 2.4, '#ffecc5');
    haze(c, 110, 566, 52, '#38ff8429');
    for (let x of [58, 147, 181]) {
      box(c, x, 533, 6, 122, ink);
      box(c, x + 5, 534, 2, 118, '#697399');
    }
    for (let i = 0; i < 3; i++) {
      box(c, 47 - i * 4, 645 + i * 7, 157 + i * 8, 7, ink);
      line(c, 49 - i * 4, 645 + i * 7, 203 + i * 4, 645 + i * 7, blue, 2.2);
    }
    paintPath(c, 'M39 535L64 501L160 499L212 535L209 543L44 544Z', '#662039', ink, 4);
    for (let i = 0; i < 8; i++) line(c, 66 + 13 * i, 502, 47 + 21 * i, 533, '#431933', 2);
    line(c, 66, 501, 161, 500, '#f79983', 2);
    line(c, 42, 535, 210, 535, '#bf745f', 3);
    // Tiny weather vane.
    line(c, 53, 334, 53, 277, ink, 4.1);
    line(c, 26, 302, 85, 302, ink, 3.5);
    poly(
      c,
      [
        [83, 296],
        [98, 302],
        [83, 307]
      ],
      ink
    );
    poly(
      c,
      [
        [25, 295],
        [37, 297],
        [37, 306],
        [25, 308]
      ],
      ink
    );
    paintPath(
      c,
      'M53 297L51 289Q36 287 40 271Q35 264 31 269Q32 256 42 262Q47 251 49 262L55 267Q42 264 47 274Q51 279 59 278Q69 262 75 278Q65 271 66 282Q64 289 57 289L57 298Z',
      ink
    );
    foliage(-199, 654, 75, 34, 37);
    foliage(-78, 661, 60, 25, 129);
    foliage(235, 660, 54, 39, 75);
    for (let j = 0; j < 37; j++) {
      let x = -355 + rand() * 695;
      if (x > 40 && x < 179) continue;
      const y = 672 + rand() * 8,
        k = 4 + 8 * rand();
      poly(
        c,
        [
          [x, y],
          [x - k, y - k * 1.53],
          [x, y - 4],
          [x + 4, y - k * 1.2],
          [x + 4, y]
        ],
        '#0d263c'
      );
    }
    for (const [x, y, k] of [
      [-340, 703, 28],
      [-291, 715, 50],
      [-255, 715, 21],
      [361, 704, 35],
      [416, 701, 18],
      [269, 710, 14]
    ]) {
      paintPath(
        c,
        'M' +
          (x - k) +
          ' ' +
          y +
          'q' +
          0.72 * k +
          ' ' +
          -1.76 * k +
          ' ' +
          1.65 * k +
          ' ' +
          -0.5 * k +
          'l' +
          0.36 * k +
          ' ' +
          0.58 * k +
          'Z',
        '#0a1632',
        '#081328',
        2
      );
      line(c, x - k * 0.6, y - k * 0.63, x, y - k * 0.9, '#426382', 2.4);
    }
  });

  return (c, t) => {
    paintLayer(c, bg, W);
    for (const [x, y, p, r] of lights) {
      c.globalAlpha = (0.59 + 0.37 * sin(t * 1.69 + p * 2.4)) * (1 - y / 585);
      if (r > 2.34) {
        glint(c, x, y, 3.3 * r, '#fffbd8', p * 0.11);
        haze(c, x, y, 4.9 * r, '#81b7e0ff');
      } else dot(c, x, y, r * 0.72, '#e6edfe');
    }
    c.globalAlpha = 1;
    for (let k = 0; k < 2; k++) {
      const q = mod(t + (0.82 + k * 6.5), 15.6) / 2.4;
      if (q >= 1) continue;
      const x = W * (k ? 0.7 : 0.461) - q * 540,
        y = (k ? 105 : 45) + 215 * q,
        len = 172 * clamp(q * 4),
        ux = x + len,
        uy = y - len * 0.398;
      c.globalAlpha = sin(q * PI);
      line(
        c,
        x,
        y,
        ux,
        uy,
        linear(c, x, y, ux, uy, [
          [0, '#fffdec'],
          [0.1, '#c5edff'],
          [1, '#0095baff']
        ]),
        2.5
      );
      haze(c, x, y, 19, '#aad4efff');
      glint(c, x, y, 12, '#fff', 0.37);
    }
    c.globalAlpha = 1;
    for (const [x, d, p, e, h, k] of waves) {
      const q = d / 310,
        del = 0.12 + 0.88 * q,
        wave = sin(p + t * (0.75 + k * 0.65));
      const xx = mod(x + t * 9 * (e - 0.5) + wave * 4 + 70, W + 140) - 70;
      c.globalAlpha = 0.19 + 0.33 * (0.5 + 0.5 * sin(t * 1.3 + p + x * 0.1));
      oval(
        c,
        xx,
        sea + d + wave * del * 2.5,
        (4 + e * e * 55) * (0.28 + q),
        0.6 + 1.32 * h * q,
        k < 0.13 ? '#b3e9ff' : k < 0.65 ? '#5790c8' : '#08122e'
      );
    }
    function shine(x, top, width, shade, base) {
      const ht = H - top;
      for (const [s, d, p, wd] of glimmers) {
        const m = sin(t * 1.7 + p + base + d * 8),
          k = sin(t * 0.85 + 4 * d + p);
        c.globalAlpha = (0.16 + 0.68 * pow(1 - d, 0.81)) * (0.73 + m * 0.27) * clamp(1.32 - abs(s));
        if (s < -0.7 && base) continue;
        const w = wd ** 2 * (14 + 17 * d);
        const xx = x + s * (width + 0.38 * width * d) + (2.3 + 5 * d) * k;
        oval(c, xx, top + d * ht + 1.55 * m, w + 2, 0.82 + d * 0.97, wd < 0.55 ? shade[0] : shade[1]);
        if (wd > 0.94 && m > 0.78) glint(c, xx, top + d * ht + 1.55 * m, (m - 0.78) * 37, shade[1], 0);
      }
    }
    shine(moon, sea + 3, 75, ['#75d3fc', '#dcf2ff'], 0);
    c.globalAlpha = 1;
    c.save();
    c.translate(center, 0);
    palms(c, -254, 649, -24, 364, 1.14, 1, t);
    palms(c, 246, 658, 48, 322, 0.9, 31, t);
    // Strips of reflected silhouette narrow with perspective.
    c.globalAlpha = 0.39;
    for (let y = 0; y < 150; y += 3) {
      const v = y / 150,
        drift = sin(t * 2 + y * 0.19) * 7 + sin(t + y * 0.8) * 3;
      c.globalAlpha = 0.53 * (1 - v) ** 1.35;
      c.drawImage(
        islandArt,
        0,
        round(((507 - y * 1.62) * islandArt.height) / 540),
        islandArt.width,
        5,
        -525 + drift,
        711 + y,
        1050,
        2 + sin(4 * y + t)
      );
    }
    c.globalAlpha = 1;
    c.drawImage(islandArt, -525, 203, 1050, 540);
    c.globalAlpha = 0.42 + 0.2 * sin(t * 1.9) + 0.09 * sin(t * 3.24);
    haze(c, 1, 581, 91, '#9dffc354');
    c.globalAlpha = 0.58 + 0.08 * cos(t);
    haze(c, -146, 434, 55, '#c4ffad5d');
    c.globalAlpha = 1;
    for (let i = 0; i < 48; i++) {
      const x = -430 + mod(865 * (i * 0.618), 866);
      const y = 722 - 22 * pow(abs(x) / 445, 3);
      c.globalAlpha = 0.41 + 0.2 * sin(i + t * 1.4);
      oval(c, x, y + sin(i * 14 + t * 1.42) * 2.2 + 6 * (i % 2), 7 + ((i * 23) % 41), 1.34, '#90cced');
    }
    shine(4, 719, 39, ['#f77c47', '#ffd880'], 2);
    c.restore();
  };
}
