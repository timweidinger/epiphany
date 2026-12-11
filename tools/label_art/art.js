/*
 * Epiphany readable-surface art: dials, instrument faces, charts, drawings and product labels.
 * Every piece is drawn as vectors on a 2D canvas, so text and tick marks stay sharp at any size.
 * render_labels.mjs loads this file in headless Chromium and writes one WebP per entry of ART into
 * tools/label_art/out/. tools/blender/garage.py loads those files as base-color maps and embeds the
 * same bytes in assets/garage.glb. All brands are invented.
 *
 * Each draw function works in the coordinate space the Blender UV layout was built for (the
 * "legacy" size), and the canvas is scaled up from it, so art lands on the same UVs at higher
 * resolution.
 */
(function (root) {
  "use strict";

  const SANS = "'Heros', 'TeX Gyre Heros', 'Liberation Sans', Arial, sans-serif";
  const COND = "'HerosCn', 'TeX Gyre Heros Cn', 'Liberation Sans Narrow', Arial, sans-serif";
  const MONO = "'DejaVu Sans Mono', 'Liberation Mono', monospace";

  function rng(seed) {
    let s = seed >>> 0;
    return function () {
      s = (s + 0x6d2b79f5) >>> 0;
      let t = Math.imul(s ^ (s >>> 15), 1 | s);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function font(ctx, px, opts) {
    const o = opts || {};
    ctx.font = (o.italic ? "italic " : "") + (o.weight || 400) + " " + px + "px " + (o.family || SANS);
  }

  // Draws one line of text. `track` adds letter spacing in px. Returns the drawn width.
  function text(ctx, str, x, y, px, opts) {
    const o = opts || {};
    font(ctx, px, o);
    ctx.fillStyle = o.color || "#111";
    ctx.textBaseline = o.baseline || "alphabetic";
    const track = o.track || 0;
    if (!track) {
      ctx.textAlign = o.align || "left";
      ctx.fillText(str, x, y);
      return ctx.measureText(str).width;
    }
    let total = 0;
    const widths = [];
    for (const ch of str) {
      const w = ctx.measureText(ch).width;
      widths.push(w);
      total += w + track;
    }
    total -= track;
    let cx = x;
    if (o.align === "center") cx = x - total / 2;
    else if (o.align === "right") cx = x - total;
    ctx.textAlign = "left";
    let i = 0;
    for (const ch of str) {
      ctx.fillText(ch, cx, y);
      cx += widths[i++] + track;
    }
    return total;
  }

  // Text set on a circle. `mid` is the angle of the middle of the string, clockwise from 12 o'clock.
  // `inside` true reads from the center (bottom-of-dial legends), false reads from outside (top).
  function arcText(ctx, str, cx, cy, r, mid, px, opts) {
    const o = opts || {};
    font(ctx, px, o);
    ctx.fillStyle = o.color || "#111";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    const track = o.track || 0;
    const chars = Array.from(str);
    const widths = chars.map(function (ch) { return ctx.measureText(ch).width + track; });
    const total = widths.reduce(function (a, b) { return a + b; }, 0) - track;
    const dir = o.inside ? -1 : 1;
    let a = mid - dir * (total / 2) / r;
    for (let i = 0; i < chars.length; i++) {
      const w = widths[i] - track;
      a += dir * (w / 2) / r;
      ctx.save();
      ctx.translate(cx + Math.sin(a) * r, cy - Math.cos(a) * r);
      ctx.rotate(a + (o.inside ? Math.PI : 0));
      ctx.fillText(chars[i], 0, 0);
      ctx.restore();
      a += dir * (w / 2 + track) / r;
    }
  }

  function line(ctx, x0, y0, x1, y1, w, color) {
    ctx.strokeStyle = color;
    ctx.lineWidth = w;
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x1, y1);
    ctx.stroke();
  }

  function rect(ctx, x, y, w, h, color) {
    ctx.fillStyle = color;
    ctx.fillRect(x, y, w, h);
  }

  function strokeRect(ctx, x, y, w, h, lw, color) {
    ctx.strokeStyle = color;
    ctx.lineWidth = lw;
    ctx.strokeRect(x, y, w, h);
  }

  function arrow(ctx, x0, y0, x1, y1, w, color, head) {
    const a = Math.atan2(y1 - y0, x1 - x0);
    const h = head || w * 4;
    line(ctx, x0, y0, x1 - Math.cos(a) * h * 0.8, y1 - Math.sin(a) * h * 0.8, w, color);
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x1 - Math.cos(a - 0.36) * h, y1 - Math.sin(a - 0.36) * h);
    ctx.lineTo(x1 - Math.cos(a + 0.36) * h, y1 - Math.sin(a + 0.36) * h);
    ctx.closePath();
    ctx.fill();
  }

  // Seven-segment digits with the faint unlit "ghost" segments a reflective LCD shows.
  const SEG = { "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abfgcd", "-": "g", " ": "" };
  function seg7(ctx, str, x, y, h, on, ghost) {
    const w = h * 0.52, t = h * 0.105, gap = h * 0.018, adv = w + h * 0.20, skew = -0.09;
    function bar(px, py, len, horiz, color) {
      ctx.fillStyle = color;
      ctx.beginPath();
      const half = t / 2;
      if (horiz) {
        ctx.moveTo(px + gap, py); ctx.lineTo(px + gap + half, py - half); ctx.lineTo(px + len - gap - half, py - half);
        ctx.lineTo(px + len - gap, py); ctx.lineTo(px + len - gap - half, py + half); ctx.lineTo(px + gap + half, py + half);
      } else {
        ctx.moveTo(px, py + gap); ctx.lineTo(px + half, py + gap + half); ctx.lineTo(px + half, py + len - gap - half);
        ctx.lineTo(px, py + len - gap); ctx.lineTo(px - half, py + len - gap - half); ctx.lineTo(px - half, py + gap + half);
      }
      ctx.closePath();
      ctx.fill();
    }
    let cx = x;
    for (const ch of str) {
      if (ch === ".") {
        ctx.fillStyle = on;
        ctx.save();
        ctx.transform(1, 0, skew, 1, -skew * (y + h), 0);
        ctx.fillRect(cx - h * 0.115, y + h - t * 1.05, t * 1.1, t * 1.1);
        ctx.restore();
        continue;
      }
      const lit = SEG[ch] || "";
      ctx.save();
      ctx.transform(1, 0, skew, 1, -skew * (y + h), 0);
      const x0 = cx + t / 2, x1 = cx + w - t / 2, y0 = y + t / 2, y1 = y + h / 2, y2 = y + h - t / 2;
      const segs = { a: [x0, y0, w - t, true], g: [x0, y1, w - t, true], d: [x0, y2, w - t, true], f: [x0, y0, h / 2 - t / 2, false], b: [x1, y0, h / 2 - t / 2, false], e: [x0, y1, h / 2 - t / 2, false], c: [x1, y1, h / 2 - t / 2, false] };
      for (const k of Object.keys(segs)) {
        const s = segs[k];
        const isOn = lit.indexOf(k) !== -1;
        if (!isOn && !ghost) continue;
        bar(s[0], s[1], s[2], s[3], isOn ? on : ghost);
      }
      ctx.restore();
      cx += adv;
    }
    return cx - x;
  }

  // Code-128-looking bar pattern (decorative, not a scannable code).
  function barcode(ctx, x, y, w, h, seed, color) {
    const r = rng(seed);
    ctx.fillStyle = color || "#111";
    let cx = x;
    const unit = w / 96;
    while (cx < x + w - unit) {
      const bw = unit * (1 + Math.floor(r() * 3));
      ctx.fillRect(cx, y, Math.min(bw, x + w - cx), h);
      cx += bw + unit * (1 + Math.floor(r() * 3));
    }
  }

  // Low-frequency value noise canvas used for stains, toner mottling and paper tone.
  function noiseCanvas(w, h, cells, seed) {
    const r = rng(seed);
    const small = document.createElement("canvas");
    small.width = cells;
    small.height = Math.max(2, Math.round(cells * h / w));
    const sg = small.getContext("2d");
    const id = sg.createImageData(small.width, small.height);
    for (let i = 0; i < id.data.length; i += 4) {
      const v = Math.floor(r() * 255);
      id.data[i] = id.data[i + 1] = id.data[i + 2] = v;
      id.data[i + 3] = 255;
    }
    sg.putImageData(id, 0, 0);
    const out = document.createElement("canvas");
    out.width = w;
    out.height = h;
    const og = out.getContext("2d");
    og.imageSmoothingEnabled = true;
    og.imageSmoothingQuality = "high";
    og.drawImage(small, 0, 0, w, h);
    return out;
  }

  // Multiplies soft tonal variation into the canvas: blotchy aging, edge darkening and stains.
  function weather(ctx, W, H, o) {
    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    if (o.mottle) {
      ctx.globalCompositeOperation = "multiply";
      ctx.globalAlpha = o.mottle;
      ctx.drawImage(noiseCanvas(W, H, 9, o.seed || 1), 0, 0);
      ctx.globalAlpha = o.mottle * 0.6;
      ctx.drawImage(noiseCanvas(W, H, 37, (o.seed || 1) + 7), 0, 0);
      ctx.globalAlpha = 1;
    }
    if (o.edge) {
      ctx.globalCompositeOperation = "multiply";
      const m = Math.min(W, H) * (o.edgeWidth || 0.10);
      const sides = [[0, 0, 0, m], [0, H, 0, H - m], [0, 0, m, 0], [W, 0, W - m, 0]];
      for (const s of sides) {
        const g = ctx.createLinearGradient(s[0], s[1], s[2], s[3]);
        g.addColorStop(0, "rgba(" + o.edgeColor + "," + o.edge + ")");
        g.addColorStop(1, "rgba(" + o.edgeColor + ",0)");
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, W, H);
      }
    }
    for (const s of (o.stains || [])) {
      ctx.globalCompositeOperation = "multiply";
      const g = ctx.createRadialGradient(s.x * W, s.y * H, 0, s.x * W, s.y * H, s.r * W);
      g.addColorStop(0, "rgba(" + s.color + "," + s.a + ")");
      g.addColorStop(0.6, "rgba(" + s.color + "," + s.a * 0.55 + ")");
      g.addColorStop(1, "rgba(" + s.color + ",0)");
      ctx.fillStyle = g;
      ctx.save();
      ctx.translate(s.x * W, s.y * H);
      ctx.scale(1, s.squash || 1);
      ctx.translate(-s.x * W, -s.y * H);
      ctx.fillRect(0, 0, W, H / (s.squash || 1) + H);
      ctx.restore();
    }
    for (const c of (o.rings || [])) {
      ctx.globalCompositeOperation = "multiply";
      ctx.strokeStyle = "rgba(" + c.color + "," + c.a + ")";
      ctx.lineWidth = c.w * W;
      ctx.beginPath();
      ctx.arc(c.x * W, c.y * H, c.r * W, 0, Math.PI * 2);
      ctx.stroke();
      ctx.strokeStyle = "rgba(" + c.color + "," + c.a * 0.35 + ")";
      ctx.lineWidth = c.w * W * 3.2;
      ctx.stroke();
    }
    ctx.restore();
  }

  // ------------------------------------------------------------------------------------------
  // 1. Dyno pressure gauge dial. 88.4 mm printed face; 1 unit = dial radius.
  // ------------------------------------------------------------------------------------------
  function drawDynoDial(ctx, W) {
    const R = W / 2;
    const INK = "#0d0d0f", RED = "#b01f1a";
    const ang = function (frac) { return (-135 + frac * 270) * Math.PI / 180; };
    ctx.fillStyle = "#f3efe4";
    ctx.fillRect(0, 0, W, W);
    ctx.translate(R, R);

    function tick(frac, r0, r1, w, color) {
      const a = ang(frac);
      ctx.save();
      ctx.rotate(a);
      ctx.fillStyle = color;
      ctx.fillRect(-w * R / 2, -r1 * R, w * R, (r1 - r0) * R);
      ctx.restore();
    }
    function arcBand(f0, f1, r0, r1, color) {
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(0, 0, r1 * R, ang(f0) - Math.PI / 2, ang(f1) - Math.PI / 2);
      ctx.arc(0, 0, r0 * R, ang(f1) - Math.PI / 2, ang(f0) - Math.PI / 2, true);
      ctx.closePath();
      ctx.fill();
    }

    // Laid out like a real industrial test gauge: hairline psi graduations every 0.2 psi on one thin arc line,
    // light figures every 5, a fine kPa scale outside the arc, and the maker's block printed under the hub.
    // The needle's rotation is the negative of this scale angle: 2.3562 - 0.15708 * psi radians.
    const PSI_MAX = 30, ARC = 0.872;
    arcBand(25 / PSI_MAX, 1.0, ARC, ARC + 0.016, RED);
    arcBand(-0.002, 1.002, ARC - 0.0035, ARC + 0.0035, INK);
    for (let k = 0; k <= PSI_MAX * 5; k++) {
      const f = k / (PSI_MAX * 5);
      if (k % 25 === 0) tick(f, ARC - 0.125, ARC, 0.0125, INK);
      else if (k % 5 === 0) tick(f, ARC - 0.078, ARC, 0.0080, INK);
      else tick(f, ARC - 0.046, ARC, 0.0052, INK);
    }
    for (let p = 0; p <= PSI_MAX; p += 5) {
      const a = ang(p / PSI_MAX);
      text(ctx, String(p), Math.sin(a) * 0.655 * R, -Math.cos(a) * 0.655 * R, 0.122 * R, { family: SANS, weight: 700, color: INK, align: "center", baseline: "middle" });
    }

    // Outer kPa scale at its true conversion (1 psi = 6.89476 kPa): ticks every 5 kPa, figures every 20.
    const kpaFrac = function (k) { return k / 6.89476 / PSI_MAX; };
    for (let k = 0; k <= 205; k += 5) {
      const f = kpaFrac(k);
      tick(f, ARC + 0.022, ARC + (k % 20 === 0 ? 0.052 : 0.038), k % 20 === 0 ? 0.0060 : 0.0042, INK);
    }
    for (let k = 0; k <= 200; k += 20) {
      const a = ang(kpaFrac(k));
      ctx.save();
      ctx.rotate(a);
      text(ctx, String(k), 0, -0.950 * R, 0.038 * R, { family: COND, weight: 700, color: INK, align: "center", baseline: "middle" });
      ctx.restore();
    }

    // Maker's block under the hub, then the unit legend and the brand wordmark low on the face.
    ctx.save();
    ctx.translate(0, 0.150 * R);
    ctx.fillStyle = INK;
    for (let i = 0; i < 3; i++) {
      ctx.save();
      ctx.rotate(i * 2 * Math.PI / 3);
      ctx.beginPath();
      ctx.moveTo(0, -0.003 * R);
      ctx.quadraticCurveTo(0.022 * R, -0.030 * R, 0.003 * R, -0.043 * R);
      ctx.quadraticCurveTo(0.008 * R, -0.022 * R, 0, -0.003 * R);
      ctx.fill();
      ctx.restore();
    }
    ctx.restore();
    text(ctx, "TORVANE INSTRUMENT CO.", 0, 0.232 * R, 0.034 * R, { family: COND, weight: 700, color: INK, align: "center", track: 0.003 * R });
    text(ctx, "Detroit, Mich.", 0, 0.268 * R, 0.026 * R, { family: SANS, weight: 400, color: INK, align: "center" });
    text(ctx, "SOLD & SERVICED BY MERIDIAN TOOL SUPPLY", 0, 0.300 * R, 0.019 * R, { family: COND, weight: 400, color: INK, align: "center", track: 0.002 * R });
    text(ctx, "0.2 LB. SUB-DIV.", 0, 0.372 * R, 0.027 * R, { family: COND, weight: 400, color: INK, align: "center", track: 0.003 * R });
    text(ctx, "LB'S. PER SQ. IN.", 0, 0.410 * R, 0.036 * R, { family: COND, weight: 700, color: INK, align: "center", track: 0.003 * R });
    text(ctx, "TORVANE", 0, 0.505 * R, 0.088 * R, { family: SANS, weight: 700, color: INK, align: "center", track: 0.012 * R });
    text(ctx, "kPa", 0.430 * R, 0.585 * R, 0.030 * R, { family: COND, weight: 400, color: INK, align: "center" });
    text(ctx, "S/N 82-104417   MODEL 450-LM   1/4 NPT LM", 0, 0.585 * R, 0.020 * R, { family: COND, weight: 400, color: INK, align: "center", track: 0.002 * R });
    text(ctx, "ASME B40.100 GRADE A   316 SS TUBE & SOCKET", 0, 0.618 * R, 0.020 * R, { family: COND, weight: 400, color: INK, align: "center", track: 0.002 * R });
    // Accuracy-class symbol: a circled figure, as printed on industrial gauges.
    ctx.strokeStyle = INK;
    ctx.lineWidth = 0.0035 * R;
    ctx.beginPath();
    ctx.arc(-0.430 * R, 0.575 * R, 0.026 * R, 0, Math.PI * 2);
    ctx.stroke();
    text(ctx, "1.6", -0.430 * R, 0.576 * R, 0.025 * R, { family: COND, weight: 700, color: INK, align: "center", baseline: "middle" });
    // Above the hub: what this gauge is plumbed into, printed small like a service label.
    text(ctx, "82 °C DYNO LOOP", 0, -0.270 * R, 0.030 * R, { family: COND, weight: 700, color: INK, align: "center", track: 0.004 * R });

    // Years on a shop bench: the paper face yellows toward the rim, and fine dust settles in the lower half.
    const age = ctx.createRadialGradient(0, 0, 0.55 * R, 0, 0, 1.0 * R);
    age.addColorStop(0, "rgba(150, 120, 60, 0)");
    age.addColorStop(1, "rgba(150, 120, 60, 0.16)");
    ctx.fillStyle = age;
    ctx.fillRect(-R, -R, W, W);
    const rr = rng(450);
    for (let i = 0; i < 1400; i++) {
      const t = rr() * Math.PI * 2, d = Math.sqrt(rr()) * 0.95 * R;
      const x = Math.cos(t) * d, y = Math.sin(t) * d;
      if (y < -0.1 * R && rr() < 0.7) continue;
      ctx.fillStyle = `rgba(95, 85, 70, ${0.10 + rr() * 0.22})`;
      ctx.fillRect(x, y, 0.002 * R + rr() * 0.004 * R, 0.002 * R + rr() * 0.004 * R);
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
  }

  // ------------------------------------------------------------------------------------------
  // 2. Digital caliper atlas. Top half: LCD faceplate (61 x 26 mm). Bottom half: beam (236 x 16.8 mm).
  // ------------------------------------------------------------------------------------------
  function drawCaliper(ctx, W, H) {
    const sx = W / 512, sy = H / 512;
    // Faceplate: authored in mm with the origin at the top-left of the top half.
    ctx.save();
    ctx.scale(W / 61, (H * 0.5) / 26);
    rect(ctx, 0, 0, 61, 26, "#101216");
    rect(ctx, 1.6, 1.4, 57.8, 18.2, "#07080a");
    // Reflective LCD glass.
    rect(ctx, 3.4, 2.8, 54.2, 15.4, "#6b785f");
    // Shadow the bezel casts on the top and left of the recessed glass.
    rect(ctx, 3.4, 2.8, 54.2, 0.9, "#56624d");
    rect(ctx, 3.4, 2.8, 0.7, 15.4, "#5b6751");
    const DARK = "#111611", GHOST = "rgba(34,44,30,0.13)";
    seg7(ctx, "82.00", 9.2, 4.6, 11.4, DARK, GHOST);
    // Digit drop shadow from the reflector behind the glass.
    ctx.globalAlpha = 0.16;
    seg7(ctx, "82.00", 9.55, 4.95, 11.4, "#20281c", null);
    ctx.globalAlpha = 1;
    text(ctx, "mm", 50.2, 15.9, 3.4, { weight: 700, color: DARK });
    text(ctx, "ABS", 4.6, 6.3, 1.9, { family: COND, weight: 700, color: DARK });
    text(ctx, "HOLD", 4.6, 16.9, 1.7, { family: COND, weight: 700, color: GHOST });
    text(ctx, "in", 50.4, 6.4, 2.4, { weight: 700, color: GHOST });
    // Battery outline with two bars.
    strokeRect(ctx, 4.7, 9.7, 3.4, 1.8, 0.22, DARK);
    rect(ctx, 8.1, 10.15, 0.35, 0.9, DARK);
    rect(ctx, 5.05, 10.05, 0.9, 1.1, DARK);
    rect(ctx, 6.15, 10.05, 0.9, 1.1, DARK);
    // Printed legends under the glass, above the three buttons.
    const LEG = "#b9bec4";
    text(ctx, "in/mm", 10.4, 22.4, 1.75, { family: COND, weight: 700, color: LEG, align: "center" });
    text(ctx, "OFF/ON", 30.5, 22.4, 1.75, { family: COND, weight: 700, color: LEG, align: "center" });
    text(ctx, "ZERO", 50.6, 22.4, 1.75, { family: COND, weight: 700, color: "#e0a53a", align: "center" });
    text(ctx, "HADLOW", 30.5, 24.9, 1.55, { weight: 700, color: "#d9dde2", align: "center", track: 0.5 });
    text(ctx, "0-150 mm / 0-6 in", 4.2, 24.9, 1.15, { family: COND, color: "#8b9199" });
    text(ctx, "RES 0.01 mm   IP54", 56.8, 24.9, 1.15, { family: COND, color: "#8b9199", align: "right" });
    ctx.restore();

    // Beam: authored in mm. x runs along the beam from its left end; y across its 16.8 mm width.
    ctx.save();
    // The beam UV runs v toward the viewer, so the art is drawn upside down in the atlas to read upright.
    ctx.translate(0, H);
    ctx.scale(W / 236, -(H * 0.5) / 17.5);
    rect(ctx, 0, 0, 236, 17.5, "#8b9298");
    const ETCH = "#0c0d10";
    rect(ctx, 0, 0, 236, 0.28, "#3b3f44");
    rect(ctx, 0, 17.22, 236, 0.28, "#3b3f44");
    const X0 = 18.0; // zero line sits at the fixed jaw face
    // Metric scale along the lower edge: 0 to 150 mm, true to size.
    for (let mm = 0; mm <= 150; mm++) {
      const x = X0 + mm;
      const len = mm % 10 === 0 ? 5.4 : (mm % 5 === 0 ? 4.0 : 2.7);
      const tw = mm % 10 === 0 ? 0.20 : 0.15;
      rect(ctx, x - tw / 2, 17.2 - len, tw, len, ETCH);
      if (mm % 10 === 0) text(ctx, String(mm / 10), x + 0.35, 10.9, 2.5, { family: COND, weight: 700, color: ETCH });
    }
    text(ctx, "mm", X0 + 152.5, 16.6, 1.9, { family: COND, weight: 700, color: ETCH });
    // Inch scale along the upper edge: 0 to 6 in, sixteenths.
    for (let i = 0; i <= 96; i++) {
      const x = X0 + i * 25.4 / 16;
      const len = i % 16 === 0 ? 5.0 : (i % 8 === 0 ? 3.8 : (i % 4 === 0 ? 3.0 : (i % 2 === 0 ? 2.3 : 1.7)));
      const tw = i % 16 === 0 ? 0.20 : 0.14;
      rect(ctx, x - tw / 2, 0.3, tw, len, ETCH);
      if (i % 16 === 0) text(ctx, String(i / 16), x + 0.4, 7.4, 2.3, { family: COND, weight: 700, color: ETCH });
    }
    text(ctx, "in", X0 + 154.5, 2.6, 1.9, { family: COND, weight: 700, color: ETCH });
    // Laser-etched markings on the plain tail of the beam.
    text(ctx, "HADLOW", 181, 7.3, 3.1, { weight: 700, color: ETCH, track: 0.9 });
    text(ctx, "STAINLESS HARDENED", 181, 10.5, 1.7, { family: COND, weight: 700, color: ETCH, track: 0.25 });
    text(ctx, "±0.03 mm   No. H15-0482617", 181, 13.4, 1.45, { family: COND, color: ETCH });
    ctx.restore();
    void sx; void sy;
  }

  // ------------------------------------------------------------------------------------------
  // 3. Wall charts atlas. Left half: metric torque chart. Right half: flow schematic blueprint.
  //    Authored in the legacy 1024 x 512 space.
  // ------------------------------------------------------------------------------------------
  function drawWallCharts(ctx, W, H) {
    ctx.scale(W / 1024, H / 512);
    // ---- Left: torque chart on yellowed card stock ----
    rect(ctx, 0, 0, 512, 512, "#cbbd9b");
    rect(ctx, 14, 14, 484, 484, "#d6c9a8");
    strokeRect(ctx, 14, 14, 484, 484, 1.2, "#3a342a");
    rect(ctx, 24, 24, 464, 66, "#22262b");
    text(ctx, "METRIC FASTENER TORQUE", 256, 56, 30, { family: COND, weight: 700, color: "#e3bb62", align: "center", track: 1.2 });
    text(ctx, "COARSE THREAD  ·  PROPERTY CLASS 8.8 / 10.9  ·  DRY, ZINC PLATED", 256, 78, 11.5, { family: COND, weight: 700, color: "#cfd2d0", align: "center", track: 0.5 });
    const INK = "#221f1a", RED = "#8e1f17";
    const cols = [40, 110, 180, 256, 334, 410];
    const heads = ["THREAD", "PITCH", "8.8  N·m", "8.8  lb·ft", "10.9  N·m", "WRENCH"];
    rect(ctx, 24, 98, 464, 24, "#b9ab88");
    for (let i = 0; i < heads.length; i++) text(ctx, heads[i], cols[i], 115, 12.5, { family: COND, weight: 700, color: INK, track: 0.4 });
    const rows = [
      ["M4", "0.70", "3.0", "2.2", "4.4", "7 mm"],
      ["M5", "0.80", "6.0", "4.4", "8.7", "8 mm"],
      ["M6", "1.00", "12.0", "8.9", "15.0", "10 mm"],
      ["M8", "1.25", "25.0", "18.4", "36.0", "13 mm"],
      ["M10", "1.50", "49.0", "36.1", "72.0", "16 mm"],
      ["M12", "1.75", "85.0", "62.7", "125", "18 mm"],
      ["M14", "2.00", "135", "99.6", "200", "21 mm"],
      ["M16", "2.00", "210", "155", "310", "24 mm"],
    ];
    for (let r = 0; r < rows.length; r++) {
      const y = 126 + r * 38;
      if (r % 2 === 0) rect(ctx, 24, y, 464, 38, "rgba(96,80,48,0.13)");
      const isSpec = rows[r][0] === "M6";
      if (isSpec) {
        rect(ctx, 24, y, 464, 38, "rgba(214,160,40,0.30)");
        strokeRect(ctx, 25, y + 1, 462, 36, 1.6, RED);
      }
      for (let c = 0; c < rows[r].length; c++) {
        text(ctx, rows[r][c], cols[c], y + 27, c === 0 ? 24 : 20.5, { family: c === 0 ? COND : SANS, weight: c === 0 || c === 2 ? 700 : 400, color: isSpec && c === 2 ? RED : INK });
      }
      line(ctx, 24, y + 38, 488, y + 38, 0.6, "rgba(34,31,26,0.45)");
    }
    for (let c = 1; c < cols.length; c++) line(ctx, cols[c] - 9, 98, cols[c] - 9, 430, 0.6, "rgba(34,31,26,0.45)");
    strokeRect(ctx, 24, 98, 464, 332, 1.2, INK);
    rect(ctx, 24, 438, 464, 26, "#22262b");
    text(ctx, "THERMOLOCK-82 FLANGE:  3 x M6  =  12.0 N·m, STAR PATTERN, TWO PASSES", 256, 456, 12.5, { family: COND, weight: 700, color: "#f0d089", align: "center", track: 0.4 });
    text(ctx, "Values for clean threads at 20 °C. Reduce 20 % when lubricated. Re-torque after first heat cycle.", 26, 478, 8.6, { color: INK });
    text(ctx, "FORM T-104  REV C", 486, 478, 8.6, { family: MONO, color: INK, align: "right" });
    text(ctx, "GRAYLING SHOP SUPPLY  ·  WALL CHART No. 7", 26, 490, 8.6, { family: COND, weight: 700, color: INK, track: 0.5 });
    text(ctx, "1 N·m = 0.7376 lb·ft", 486, 490, 8.6, { family: COND, color: INK, align: "right" });

    // ---- Right: cyanotype flow schematic ----
    ctx.save();
    ctx.translate(512, 0);
    rect(ctx, 0, 0, 512, 512, "#1a2f55");
    const LN = "#d9e6f2", DIM = "#9fbadb", GRN = "#7fe0ac", AMB = "#f0c56a";
    // Drafting grid.
    for (let g = 16; g < 512; g += 16) {
      line(ctx, g, 16, g, 496, g % 80 === 16 ? 0.5 : 0.25, "rgba(160,190,225,0.20)");
      line(ctx, 16, g, 496, g, g % 80 === 16 ? 0.5 : 0.25, "rgba(160,190,225,0.20)");
    }
    strokeRect(ctx, 16, 16, 480, 480, 1.6, LN);
    strokeRect(ctx, 21, 21, 470, 470, 0.6, LN);
    text(ctx, "THERMOLOCK-82  COOLANT FLOW SCHEMATIC", 34, 48, 19, { family: COND, weight: 700, color: LN, track: 0.8 });
    line(ctx, 34, 56, 478, 56, 0.8, LN);
    text(ctx, "COLD: BYPASS OPEN, RADIATOR CLOSED          HOT (82 °C+): WAX STROKE 8.0 mm, BYPASS LOCKED", 34, 70, 8.4, { family: COND, color: DIM, track: 0.3 });
    // Valve body section.
    ctx.strokeStyle = LN;
    ctx.lineWidth = 1.8;
    ctx.strokeRect(178, 150, 156, 122);
    ctx.lineWidth = 1.0;
    ctx.strokeRect(186, 158, 140, 106);
    // Hatching of the cast body walls.
    ctx.save();
    ctx.beginPath();
    ctx.rect(178, 150, 156, 122);
    ctx.rect(186, 158, 140, 106);
    ctx.clip("evenodd");
    for (let hx = 120; hx < 360; hx += 5) line(ctx, hx, 290, hx + 150, 140, 0.45, DIM);
    ctx.restore();
    // Wax pellet capsule and piston.
    ctx.fillStyle = "#c79a3c";
    ctx.fillRect(232, 186, 48, 50);
    strokeRect(ctx, 232, 186, 48, 50, 1.2, LN);
    strokeRect(ctx, 249, 164, 14, 22, 1.0, LN);
    text(ctx, "WAX", 256, 216, 11, { family: COND, weight: 700, color: "#1a2f55", align: "center" });
    // Ports and flow arrows.
    strokeRect(ctx, 96, 196, 82, 30, 1.2, LN);
    strokeRect(ctx, 334, 196, 82, 30, 1.2, LN);
    strokeRect(ctx, 241, 272, 30, 62, 1.2, LN);
    arrow(ctx, 104, 211, 170, 211, 2.2, LN, 9);
    arrow(ctx, 342, 211, 408, 211, 2.2, GRN, 9);
    arrow(ctx, 256, 280, 256, 326, 2.2, AMB, 9);
    text(ctx, "FROM ENGINE", 137, 242, 9.5, { family: COND, weight: 700, color: LN, align: "center", track: 0.4 });
    text(ctx, "TO RADIATOR", 375, 242, 9.5, { family: COND, weight: 700, color: GRN, align: "center", track: 0.4 });
    text(ctx, "BYPASS TO PUMP", 256, 348, 9.5, { family: COND, weight: 700, color: AMB, align: "center", track: 0.4 });
    // Dimension lines.
    line(ctx, 178, 128, 334, 128, 0.6, DIM);
    arrow(ctx, 250, 128, 178, 128, 0.6, DIM, 6);
    arrow(ctx, 262, 128, 334, 128, 0.6, DIM, 6);
    line(ctx, 178, 122, 178, 148, 0.5, DIM);
    line(ctx, 334, 122, 334, 148, 0.5, DIM);
    text(ctx, "Ø 52.0", 256, 124, 9, { family: MONO, color: DIM, align: "center" });
    line(ctx, 352, 164, 352, 186, 0.6, DIM);
    text(ctx, "8.0 STROKE", 358, 179, 8.5, { family: MONO, color: DIM });
    // Leader callouts.
    const call = [[1, 222, 172, 150, 98, "BILLET 6061 BODY", 0], [2, 266, 172, 362, 98, "STAINLESS PISTON", 0], [3, 280, 228, 430, 262, "82 °C WAX PELLET", 1], [4, 190, 264, 80, 290, "FKM O-RING x2", 1]];
    for (const c of call) {
      line(ctx, c[1], c[2], c[3], c[4], 0.6, LN);
      ctx.beginPath();
      ctx.arc(c[3], c[4], 8, 0, Math.PI * 2);
      ctx.fillStyle = "#1a2f55";
      ctx.fill();
      ctx.strokeStyle = LN;
      ctx.lineWidth = 0.9;
      ctx.stroke();
      text(ctx, String(c[0]), c[3], c[4] + 0.5, 10, { weight: 700, color: LN, align: "center", baseline: "middle" });
      if (c[6]) text(ctx, c[5], c[3] + (c[3] > 256 ? -12 : 12), c[4] + 18, 8.4, { family: COND, weight: 700, color: DIM, align: c[3] > 256 ? "right" : "left", track: 0.3 });
      else text(ctx, c[5], c[3] + (c[3] > 256 ? 13 : -13), c[4] + 3, 8.4, { family: COND, weight: 700, color: DIM, align: c[3] > 256 ? "left" : "right", track: 0.3 });
    }
    // Spec notes (kept from the original chart).
    text(ctx, "BYPASS LOCK:  82 °C WAX", 34, 384, 17, { family: COND, weight: 700, color: LN, track: 0.6 });
    text(ctx, "STROKE:  8.0 mm     LEAK:  0.0 sccm", 34, 408, 17, { family: COND, weight: 700, color: GRN, track: 0.6 });
    text(ctx, "WARM-UP GAIN vs. STOCK THERMOSTAT:  +18 %", 34, 428, 11, { family: COND, color: DIM, track: 0.4 });
    // Title block.
    strokeRect(ctx, 286, 436, 205, 55, 1.0, LN);
    line(ctx, 286, 454, 491, 454, 0.6, LN);
    line(ctx, 286, 472, 491, 472, 0.6, LN);
    line(ctx, 388, 454, 388, 491, 0.6, LN);
    text(ctx, "EPIPHANY PRECISION HARDWARE", 290, 449, 9.6, { family: COND, weight: 700, color: LN, track: 0.5 });
    text(ctx, "DWG  TL82-FS-001", 290, 467, 8, { family: MONO, color: LN });
    text(ctx, "REV  A", 392, 467, 8, { family: MONO, color: AMB });
    text(ctx, "DETROIT LAB", 290, 485, 8, { family: MONO, color: LN });
    text(ctx, "SCALE 2:1  SHT 1/1", 392, 485, 8, { family: MONO, color: LN });
    ctx.restore();

    weather(ctx, W, H, {
      seed: 206, mottle: 0.16, edge: 0.30, edgeColor: "92,70,34", edgeWidth: 0.07,
      stains: [
        { x: 0.215, y: 0.19, r: 0.030, squash: 1.5, color: "70,52,28", a: 0.42 },
        { x: 0.040, y: 0.42, r: 0.026, squash: 1.6, color: "70,52,28", a: 0.34 },
        { x: 0.170, y: 0.78, r: 0.036, squash: 1.4, color: "78,60,34", a: 0.28 },
      ],
    });
    // Fold crease across the torque chart.
    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalCompositeOperation = "multiply";
    const cg = ctx.createLinearGradient(0, H * 0.505, 0, H * 0.52);
    cg.addColorStop(0, "rgba(70,56,34,0)");
    cg.addColorStop(0.5, "rgba(70,56,34,0.30)");
    cg.addColorStop(1, "rgba(70,56,34,0)");
    ctx.fillStyle = cg;
    ctx.fillRect(0, H * 0.49, W * 0.5, H * 0.04);
    ctx.restore();
  }

  // ------------------------------------------------------------------------------------------
  // 4. Bench drawing: ThermoLock-82 cross-section on drafting paper. Legacy 512 x 512 space.
  // ------------------------------------------------------------------------------------------
  function drawBlueprint(ctx, W, H) {
    ctx.scale(W / 512, H / 512);
    rect(ctx, 0, 0, 512, 512, "#d8cfb6");
    // Printed drafting grid.
    for (let g = 0; g <= 512; g += 512 / 56) line(ctx, g, 0, g, 512, 0.25, "rgba(110,140,150,0.28)");
    for (let g = 0; g <= 512; g += 512 / 56) line(ctx, 0, g, 512, g, 0.25, "rgba(110,140,150,0.28)");
    const INK = "#1e1c1a", RED = "#8a231b", GRN = "#1f5a36";
    strokeRect(ctx, 20, 20, 472, 472, 1.8, INK);
    strokeRect(ctx, 25, 25, 462, 462, 0.5, INK);
    text(ctx, "THERMOLOCK-82  CROSS-SECTION  A-A", 34, 50, 17, { family: COND, weight: 700, color: INK, track: 0.6 });
    line(ctx, 34, 57, 330, 57, 0.7, INK);
    text(ctx, "SPLIT-COOLING THERMAL BYPASS VALVE  ·  20 PARTS  ·  THIRD-ANGLE PROJECTION", 34, 68, 7.2, { family: COND, color: INK, track: 0.25 });

    // Section view of the valve body.
    ctx.save();
    ctx.beginPath();
    ctx.rect(70, 130, 210, 184);
    ctx.rect(92, 150, 166, 144);
    ctx.clip("evenodd");
    for (let hx = -120; hx < 300; hx += 4.6) line(ctx, hx, 320, hx + 200, 120, 0.4, INK);
    ctx.restore();
    strokeRect(ctx, 70, 130, 210, 184, 1.6, INK);
    strokeRect(ctx, 92, 150, 166, 144, 0.9, INK);
    for (let fx = 105; fx < 250; fx += 24) {
      strokeRect(ctx, fx, 116, 6, 14, 0.8, INK);
      strokeRect(ctx, fx, 314, 6, 14, 0.8, INK);
    }
    // Wax capsule.
    rect(ctx, 135, 178, 80, 87, "rgba(138,35,27,0.82)");
    rect(ctx, 141, 184, 68, 75, "#d2c49c");
    strokeRect(ctx, 135, 178, 80, 87, 1.0, INK);
    text(ctx, "WAX 82 °C", 175, 226, 10.5, { family: COND, weight: 700, color: RED, align: "center" });
    strokeRect(ctx, 166, 150, 18, 28, 0.9, INK);
    // Spring.
    ctx.strokeStyle = INK;
    ctx.lineWidth = 0.8;
    ctx.beginPath();
    for (let i = 0; i <= 10; i++) ctx.lineTo(i % 2 === 0 ? 146 : 204, 265 + i * 2.9);
    ctx.stroke();
    // Center line and dimensions.
    ctx.setLineDash([9, 2.5, 2, 2.5]);
    line(ctx, 175, 104, 175, 340, 0.5, INK);
    ctx.setLineDash([]);
    line(ctx, 70, 104, 280, 104, 0.5, INK);
    arrow(ctx, 160, 104, 70, 104, 0.5, INK, 6);
    arrow(ctx, 190, 104, 280, 104, 0.5, INK, 6);
    rect(ctx, 139, 97, 72, 13, "#d8cfb6");
    text(ctx, "Ø 52.00 ±0.02", 175, 107, 7.6, { family: MONO, color: INK, align: "center" });
    line(ctx, 296, 150, 296, 178, 0.5, INK);
    arrow(ctx, 296, 160, 296, 150, 0.5, INK, 5);
    arrow(ctx, 296, 168, 296, 178, 0.5, INK, 5);
    text(ctx, "8.0", 301, 167, 7.6, { family: MONO, color: INK });

    // End view with bolt circle.
    const cx = 394, cy = 282;
    ctx.strokeStyle = INK;
    for (const rr of [[66, 1.4], [44, 0.9], [20, 0.9]]) {
      ctx.lineWidth = rr[1];
      ctx.beginPath();
      ctx.arc(cx, cy, rr[0], 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.setLineDash([6, 2, 1.5, 2]);
    ctx.lineWidth = 0.5;
    ctx.beginPath();
    ctx.arc(cx, cy, 55, 0, Math.PI * 2);
    ctx.stroke();
    line(ctx, cx - 76, cy, cx + 76, cy, 0.5, INK);
    line(ctx, cx, cy - 76, cx, cy + 76, 0.5, INK);
    ctx.setLineDash([]);
    for (let i = 0; i < 3; i++) {
      const a = -Math.PI / 2 + i * 2 * Math.PI / 3;
      ctx.lineWidth = 0.9;
      ctx.beginPath();
      ctx.arc(cx + Math.cos(a) * 55, cy + Math.sin(a) * 55, 5, 0, Math.PI * 2);
      ctx.stroke();
    }
    text(ctx, "3x M6 x 1.0  EQ SP ON Ø 44 B.C.", cx, cy + 90, 7.4, { family: MONO, color: INK, align: "center" });

    // Notes (kept from the original sheet).
    text(ctx, "NOTES", 34, 362, 9.5, { family: COND, weight: 700, color: INK, track: 0.6 });
    text(ctx, "1.  STROKE:  8.0 mm (82-92 °C)", 34, 380, 13, { family: COND, weight: 700, color: INK, track: 0.3 });
    text(ctx, "2.  TORQUE:  3x M6 @ 12 N·m", 34, 398, 13, { family: COND, weight: 700, color: INK, track: 0.3 });
    text(ctx, "3.  LEAK SPEC:  0.0 sccm @ 16 psi", 34, 416, 13, { family: COND, weight: 700, color: GRN, track: 0.3 });
    text(ctx, "4.  BREAK ALL EDGES 0.2 MAX.  ANODIZE CLEAR, TYPE II.", 34, 431, 8, { family: COND, color: INK, track: 0.2 });
    text(ctx, "5.  DO NOT SCALE DRAWING.  DIMENSIONS IN MILLIMETERS.", 34, 442, 8, { family: COND, color: INK, track: 0.2 });

    // Title block.
    strokeRect(ctx, 300, 418, 187, 69, 1.1, INK);
    line(ctx, 300, 438, 487, 438, 0.6, INK);
    line(ctx, 300, 454, 487, 454, 0.6, INK);
    line(ctx, 300, 470, 487, 470, 0.6, INK);
    line(ctx, 392, 438, 392, 487, 0.6, INK);
    text(ctx, "EPIPHANY PRECISION HARDWARE", 305, 432, 9.4, { family: COND, weight: 700, color: INK, track: 0.5 });
    const tb = [["DWG NO", "TL82-XS-002", "REV", "B"], ["SCALE", "2 : 1", "SHEET", "1 OF 3"], ["DRAWN", "T.W.", "DATE", "03 MAR"]];
    for (let i = 0; i < tb.length; i++) {
      const y = 450 + i * 16;
      text(ctx, tb[i][0], 304, y - 5, 4.6, { family: COND, color: INK, track: 0.3 });
      text(ctx, tb[i][1], 330, y, 7.6, { family: MONO, color: INK });
      text(ctx, tb[i][2], 396, y - 5, 4.6, { family: COND, color: INK, track: 0.3 });
      text(ctx, tb[i][3], 422, y, 7.6, { family: MONO, color: i === 0 ? RED : INK });
    }
    // Pencil check mark and red-pen revision note.
    ctx.strokeStyle = "rgba(138,35,27,0.85)";
    ctx.lineWidth = 1.1;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.ellipse(132, 395, 108, 11, -0.012, 0, Math.PI * 2);
    ctx.stroke();
    ctx.lineCap = "butt";

    weather(ctx, W, H, {
      seed: 101, mottle: 0.13, edge: 0.20, edgeColor: "110,90,50", edgeWidth: 0.06,
      rings: [{ x: 0.80, y: 0.18, r: 0.105, w: 0.006, color: "96,62,28", a: 0.34 }],
      stains: [{ x: 0.80, y: 0.18, r: 0.10, color: "150,120,70", a: 0.12 }],
    });
  }

  // ------------------------------------------------------------------------------------------
  // 5-7. Shelf product labels. Each wraps a cylinder or jug face; legacy 192 x 192 space.
  // ------------------------------------------------------------------------------------------
  function labelFinePrint(ctx, x, y, w, lines, px, color) {
    for (let i = 0; i < lines.length; i++) text(ctx, lines[i], x, y + i * px * 1.22, px, { family: COND, color: color });
    void w;
  }

  // Wall phone keypad atlas, 768 x 512. Left 384 px: twelve 128 px key caps (3 columns x 4 rows, 1 2 3 at the
  // top). Right top 384 x 256: the typed number card above the keypad.
  // Fire extinguisher (10 lb ABC) wrap label, 512 x 768. Top 640 px: the label that wraps the front of the
  // cylinder. Bottom-left 128 px cell: the valve's pressure gauge face (charged band in green).
  function drawExtinguisherLabel(ctx, W, H) {
    const RED = "#b3241d", INK = "#141414", GREEN = "#2f8a3a", BLUE = "#1f4f9a";
    rect(ctx, 0, 0, W, H, "#b3241d");
    rect(ctx, 14, 10, W - 28, 620, "#f2efe6");
    rect(ctx, 14, 10, W - 28, 74, RED);
    text(ctx, "FIRE EXTINGUISHER", W / 2, 60, 38, { family: COND, weight: 700, color: "#ffffff", align: "center", track: 2 });
    text(ctx, "ABC", W / 2, 168, 92, { family: SANS, weight: 700, color: INK, align: "center" });
    text(ctx, "MULTI-PURPOSE DRY CHEMICAL", W / 2, 204, 24, { family: COND, weight: 700, color: INK, align: "center", track: 1 });
    // Class pictograms: green triangle A, red square B, blue circle C
    const cy = 262;
    ctx.fillStyle = GREEN; ctx.beginPath(); ctx.moveTo(110, cy - 30); ctx.lineTo(142, cy + 26); ctx.lineTo(78, cy + 26); ctx.closePath(); ctx.fill();
    rect(ctx, 226, cy - 28, 56, 56, RED);
    ctx.fillStyle = BLUE; ctx.beginPath(); ctx.arc(398, cy, 29, 0, Math.PI * 2); ctx.fill();
    [[110, cy + 14, "A"], [254, cy + 12, "B"], [398, cy + 12, "C"]].forEach(function (k) {
      text(ctx, k[2], k[0], k[1], 34, { family: SANS, weight: 700, color: "#ffffff", align: "center" });
    });
    text(ctx, "ORDINARY", 110, cy + 52, 14, { family: COND, weight: 700, color: INK, align: "center" });
    text(ctx, "COMBUSTIBLES", 110, cy + 68, 14, { family: COND, weight: 700, color: INK, align: "center" });
    text(ctx, "FLAMMABLE", 254, cy + 52, 14, { family: COND, weight: 700, color: INK, align: "center" });
    text(ctx, "LIQUIDS", 254, cy + 68, 14, { family: COND, weight: 700, color: INK, align: "center" });
    text(ctx, "ELECTRICAL", 398, cy + 52, 14, { family: COND, weight: 700, color: INK, align: "center" });
    text(ctx, "EQUIPMENT", 398, cy + 68, 14, { family: COND, weight: 700, color: INK, align: "center" });
    rect(ctx, 40, 352, W - 80, 3, INK);
    text(ctx, "TO OPERATE", W / 2, 386, 24, { family: COND, weight: 700, color: RED, align: "center", track: 1 });
    ["1  PULL PIN", "2  AIM AT BASE OF FIRE", "3  SQUEEZE LEVER", "4  SWEEP SIDE TO SIDE"].forEach(function (line, i) {
      text(ctx, line, 70, 424 + i * 32, 23, { family: COND, weight: 700, color: INK });
    });
    rect(ctx, 40, 548, W - 80, 2, INK);
    text(ctx, "UL RATED 4-A:60-B:C   10 LB", W / 2, 574, 17, { family: COND, weight: 400, color: INK, align: "center", track: 1 });
    text(ctx, "RECHARGE IMMEDIATELY AFTER ANY USE  ·  INSPECT MONTHLY", W / 2, 596, 13, { family: COND, weight: 400, color: INK, align: "center" });
    text(ctx, "HALCOR SAFETY PRODUCTS  ·  MODEL HC-10ABC", W / 2, 616, 13, { family: COND, weight: 700, color: INK, align: "center" });
    // Years in a garage: the paper yellows and picks up grime toward the edges
    const age = ctx.createRadialGradient(W / 2, 320, 80, W / 2, 320, 380);
    age.addColorStop(0, "rgba(150, 120, 60, 0)");
    age.addColorStop(1, "rgba(150, 120, 60, 0.22)");
    ctx.fillStyle = age;
    ctx.fillRect(14, 10, W - 28, 620);
    // Gauge face cell (0..128, 640..768)
    const gx = 64, gy = 704, gr = 56;
    rect(ctx, 0, 640, 128, 128, "#222222");
    ctx.fillStyle = "#f4f2ea"; ctx.beginPath(); ctx.arc(gx, gy, gr, 0, Math.PI * 2); ctx.fill();
    const band = function (a0, a1, color) {
      ctx.strokeStyle = color; ctx.lineWidth = 12; ctx.beginPath(); ctx.arc(gx, gy + 10, 38, a0, a1); ctx.stroke();
    };
    band(Math.PI * 1.10, Math.PI * 1.38, RED);
    band(Math.PI * 1.38, Math.PI * 1.62, GREEN);
    band(Math.PI * 1.62, Math.PI * 1.90, RED);
    text(ctx, "RECHARGE", gx - 30, gy + 30, 9, { family: COND, weight: 700, color: INK, align: "center" });
    text(ctx, "OVER", gx + 32, gy + 30, 9, { family: COND, weight: 700, color: INK, align: "center" });
    ctx.strokeStyle = INK; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(gx, gy + 10); ctx.lineTo(gx + 3, gy - 30); ctx.stroke();
    ctx.fillStyle = INK; ctx.beginPath(); ctx.arc(gx, gy + 10, 5, 0, Math.PI * 2); ctx.fill();
  }

  function drawPhoneKeypad(ctx, W, H) {
    ctx.fillStyle = "#1a1a1a";
    ctx.fillRect(0, 0, W, H);
    const keys = [["1", ""], ["2", "ABC"], ["3", "DEF"], ["4", "GHI"], ["5", "JKL"], ["6", "MNO"],
      ["7", "PQRS"], ["8", "TUV"], ["9", "WXYZ"], ["*", ""], ["0", "OPER"], ["#", ""]];
    const rr = rng(1977);
    keys.forEach(function (k, i) {
      const x0 = (i % 3) * 128, y0 = Math.floor(i / 3) * 128;
      // Molded cream cap: lighter crown, darker rim where fingers never reach, a little grime
      const g = ctx.createRadialGradient(x0 + 60, y0 + 56, 10, x0 + 64, y0 + 64, 78);
      g.addColorStop(0, "#efe7d3");
      g.addColorStop(0.78, "#e2d8c0");
      g.addColorStop(1, "#b9ad92");
      ctx.fillStyle = g;
      ctx.fillRect(x0, y0, 128, 128);
      for (let d = 0; d < 40; d++) {
        ctx.fillStyle = `rgba(90, 78, 60, ${0.05 + rr() * 0.10})`;
        ctx.fillRect(x0 + 6 + rr() * 116, y0 + 6 + rr() * 116, 2 + rr() * 3, 2 + rr() * 3);
      }
      const big = k[0] === "*" || k[0] === "#" ? 78 : 66;
      text(ctx, k[0], x0 + 64, y0 + (k[1] ? 74 : 86), big, { weight: 700, color: "#151515", align: "center" });
      if (k[1]) text(ctx, k[1], x0 + 64, y0 + 108, 22, { family: COND, weight: 700, color: "#151515", align: "center", track: 2 });
    });
    // Number card: off-white stock, red rule, typed line number and a penciled extension
    const cx = 384, cy = 0;
    ctx.fillStyle = "#f1ecdf";
    ctx.fillRect(cx, cy, 384, 256);
    ctx.fillStyle = "#b8322a";
    ctx.fillRect(cx + 18, cy + 74, 348, 4);
    text(ctx, "YOUR NUMBER", cx + 192, cy + 58, 34, { family: COND, weight: 700, color: "#b8322a", align: "center", track: 3 });
    text(ctx, "555-0147", cx + 192, cy + 156, 62, { family: MONO, weight: 700, color: "#202020", align: "center" });
    text(ctx, "shop line / Meridian x212", cx + 192, cy + 220, 21, { family: MONO, color: "#4a4a5a", align: "center" });
    const age = ctx.createLinearGradient(cx, cy, cx, cy + 256);
    age.addColorStop(0, "rgba(160, 130, 70, 0.10)");
    age.addColorStop(1, "rgba(160, 130, 70, 0.22)");
    ctx.fillStyle = age;
    ctx.fillRect(cx, cy, 384, 256);
  }

  function drawLabelMotorOil(ctx, W, H) {
    ctx.scale(W / 192, H / 192);
    rect(ctx, 0, 0, 192, 192, "#2a2522");
    // Label panel.
    rect(ctx, 14, 20, 164, 150, "#17181a");
    rect(ctx, 14, 20, 164, 30, "#c9a23f");
    rect(ctx, 14, 50, 164, 2.2, "#f1e3b0");
    text(ctx, "VANTREX", 96, 42, 22, { weight: 700, color: "#17181a", align: "center", track: 1.6 });
    text(ctx, "5W-30", 96, 96, 44, { family: COND, weight: 700, color: "#e0b23f", align: "center", track: 0.5 });
    text(ctx, "FULL SYNTHETIC MOTOR OIL", 96, 111, 9.6, { family: COND, weight: 700, color: "#e9e6dc", align: "center", track: 0.6 });
    line(ctx, 30, 117, 162, 117, 0.6, "#c9a23f");
    text(ctx, "API SP  ·  ILSAC GF-6A  ·  HIGH MILEAGE", 96, 126, 6.2, { family: COND, weight: 700, color: "#b8b5aa", align: "center", track: 0.3 });
    // Certification starburst.
    ctx.save();
    ctx.translate(40, 148);
    ctx.fillStyle = "#c9a23f";
    ctx.beginPath();
    for (let i = 0; i < 28; i++) {
      const a = i * Math.PI / 14, r = i % 2 === 0 ? 13 : 10.6;
      ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r);
    }
    ctx.closePath();
    ctx.fill();
    ctx.beginPath();
    ctx.arc(0, 0, 8.6, 0, Math.PI * 2);
    ctx.fillStyle = "#17181a";
    ctx.fill();
    text(ctx, "SP", 0, 0.6, 8, { weight: 700, color: "#e0b23f", align: "center", baseline: "middle" });
    ctx.restore();
    text(ctx, "1 U.S. QUART", 62, 143, 8.2, { family: COND, weight: 700, color: "#e9e6dc" });
    text(ctx, "946 mL", 62, 153, 8.2, { family: COND, weight: 700, color: "#e9e6dc" });
    labelFinePrint(ctx, 62, 160, 60, ["Protects turbocharged and direct-injection engines.", "VANTREX LUBRICANTS, TOLEDO, OHIO 43604"], 3.5, "#9a978c");
    rect(ctx, 138, 134, 34, 22, "#e9e6dc");
    barcode(ctx, 140, 136, 30, 15, 471, "#17181a");
    text(ctx, "0 82104 53017 6", 155, 154.6, 3.2, { family: MONO, color: "#17181a", align: "center" });
    weather(ctx, W, H, { seed: 202, mottle: 0.22, edge: 0.34, edgeColor: "40,30,20", edgeWidth: 0.16, stains: [{ x: 0.74, y: 0.36, r: 0.10, squash: 1.8, color: "30,22,14", a: 0.34 }] });
  }

  function drawLabelBrakeCleaner(ctx, W, H) {
    ctx.scale(W / 192, H / 192);
    rect(ctx, 0, 0, 192, 192, "#b3211c");
    rect(ctx, 0, 0, 192, 40, "#1b1c1f");
    text(ctx, "SHOP PRO", 96, 20, 18, { weight: 700, color: "#ece6d6", align: "center", track: 2.2 });
    text(ctx, "PROFESSIONAL GRADE", 96, 32, 6.2, { family: COND, weight: 700, color: "#d0a93c", align: "center", track: 1.4 });
    rect(ctx, 0, 40, 192, 3, "#e3c04a");
    rect(ctx, 0, 52, 192, 72, "#ede8dc");
    text(ctx, "BRAKE", 96, 84, 34, { family: COND, weight: 700, color: "#b3211c", align: "center", track: 1.4 });
    text(ctx, "CLEANER", 96, 113, 30, { family: COND, weight: 700, color: "#17181a", align: "center", track: 1.0 });
    text(ctx, "NON-CHLORINATED  ·  FAST DRY  ·  NO RESIDUE", 96, 134, 6.4, { family: COND, weight: 700, color: "#f4e9d8", align: "center", track: 0.4 });
    // Flammable diamond.
    ctx.save();
    ctx.translate(30, 160);
    ctx.rotate(Math.PI / 4);
    rect(ctx, -11, -11, 22, 22, "#e3c04a");
    strokeRect(ctx, -11, -11, 22, 22, 1.1, "#17181a");
    ctx.restore();
    ctx.fillStyle = "#17181a";
    ctx.beginPath();
    ctx.moveTo(30, 151);
    ctx.bezierCurveTo(38, 158, 36, 168, 30, 169);
    ctx.bezierCurveTo(24, 168, 22, 160, 27, 156);
    ctx.bezierCurveTo(28, 160, 31, 158, 30, 151);
    ctx.fill();
    text(ctx, "DANGER", 52, 150, 9.5, { family: COND, weight: 700, color: "#f4e9d8", track: 0.6 });
    labelFinePrint(ctx, 52, 157, 80, ["EXTREMELY FLAMMABLE. CONTENTS UNDER", "PRESSURE. VAPOR HARMFUL. Read back panel.", "NET WT 14 OZ (397 g)"], 4.6, "#f4e9d8");
    rect(ctx, 150, 144, 36, 26, "#ede8dc");
    barcode(ctx, 152, 146, 32, 18, 993, "#17181a");
    text(ctx, "0 82104 22914 3", 168, 168.4, 3.2, { family: MONO, color: "#17181a", align: "center" });
    text(ctx, "LOT 24B0719  SHOP PRO CHEMICAL, AKRON, OH", 96, 186, 3.8, { family: MONO, color: "#f1c9c0", align: "center" });
    weather(ctx, W, H, { seed: 203, mottle: 0.20, edge: 0.30, edgeColor: "50,20,14", edgeWidth: 0.14, stains: [{ x: 0.30, y: 0.62, r: 0.11, squash: 2.0, color: "40,24,16", a: 0.30 }] });
  }

  function drawLabelPenetrant(ctx, W, H) {
    ctx.scale(W / 192, H / 192);
    rect(ctx, 0, 0, 192, 192, "#17325e");
    rect(ctx, 0, 0, 192, 44, "#e7c33b");
    text(ctx, "SLIPSTREAM", 96, 22, 17, { weight: 700, color: "#17325e", align: "center", track: 1.3 });
    text(ctx, "MULTI-USE PENETRATING LUBRICANT", 96, 36, 6.4, { family: COND, weight: 700, color: "#17325e", align: "center", track: 0.6 });
    rect(ctx, 0, 44, 192, 3, "#b3211c");
    // Shield badge with the product code.
    ctx.fillStyle = "#e9ecef";
    ctx.beginPath();
    ctx.moveTo(40, 58);
    ctx.lineTo(152, 58);
    ctx.lineTo(152, 98);
    ctx.quadraticCurveTo(152, 124, 96, 134);
    ctx.quadraticCurveTo(40, 124, 40, 98);
    ctx.closePath();
    ctx.fill();
    text(ctx, "LS-82", 96, 104, 40, { family: COND, weight: 700, color: "#17325e", align: "center", track: 0.6 });
    text(ctx, "FORMULA", 96, 70, 7, { family: COND, weight: 700, color: "#b3211c", align: "center", track: 2.2 });
    text(ctx, "LOOSENS RUSTED PARTS  ·  DISPLACES MOISTURE", 96, 146, 6.3, { family: COND, weight: 700, color: "#e7c33b", align: "center", track: 0.4 });
    text(ctx, "STOPS SQUEAKS  ·  PROTECTS METAL", 96, 154.5, 6.3, { family: COND, weight: 700, color: "#e7c33b", align: "center", track: 0.4 });
    labelFinePrint(ctx, 12, 164, 120, ["DANGER: Flammable aerosol. Harmful or fatal if swallowed.", "Keep away from heat and open flame. See back panel.", "NET WT 11 OZ (311 g)   SLIPSTREAM PRODUCTS, FLINT, MICH."], 4.2, "#d7deea");
    rect(ctx, 150, 160, 36, 24, "#e9ecef");
    barcode(ctx, 152, 162, 32, 16, 177, "#17181a");
    text(ctx, "0 82104 60082 4", 168, 182.4, 3.2, { family: MONO, color: "#17181a", align: "center" });
    weather(ctx, W, H, { seed: 204, mottle: 0.20, edge: 0.30, edgeColor: "20,26,44", edgeWidth: 0.14, stains: [{ x: 0.66, y: 0.30, r: 0.10, squash: 1.7, color: "30,26,22", a: 0.30 }] });
  }

  // ------------------------------------------------------------------------------------------
  // 8-10. Engine bay stamp masks: white lettering on black. garage.py embosses these into the
  //       procedural cap and belt materials. Legacy sizes 128 x 128 (caps) and 256 x 64 (belt).
  // ------------------------------------------------------------------------------------------
  function drawRadCapMask(ctx, W) {
    ctx.scale(W / 128, W / 128);
    rect(ctx, 0, 0, 128, 128, "#000");
    const C = "#fff";
    arcText(ctx, "NEVER OPEN HOT", 64, 64, 41, 0, 9.4, { family: COND, weight: 700, color: C, track: 1.5 });
    arcText(ctx, "PUSH DOWN  ·  TURN", 64, 64, 41, Math.PI, 8.0, { family: COND, weight: 700, color: C, inside: true, track: 1.1 });
    text(ctx, "16 PSI", 64, 60, 15, { family: COND, weight: 700, color: C, align: "center", track: 0.6 });
    text(ctx, "1.1 BAR  ·  110 kPa", 64, 75, 7.6, { family: COND, weight: 700, color: C, align: "center", track: 0.4 });
  }

  function drawOilCapMask(ctx, W) {
    ctx.scale(W / 128, W / 128);
    rect(ctx, 0, 0, 128, 128, "#000");
    const C = "#fff";
    arcText(ctx, "ENGINE OIL", 64, 64, 43, 0, 10.5, { family: COND, weight: 700, color: C, track: 1.8 });
    arcText(ctx, "SAE 5W-30", 64, 64, 43, Math.PI, 10.5, { family: COND, weight: 700, color: C, inside: true, track: 1.8 });
    // Oil can pictogram.
    ctx.fillStyle = C;
    ctx.beginPath();
    ctx.moveTo(44, 62);
    ctx.lineTo(74, 62);
    ctx.lineTo(74, 56);
    ctx.lineTo(80, 56);
    ctx.lineTo(80, 62);
    ctx.lineTo(96, 54);
    ctx.lineTo(98, 57);
    ctx.lineTo(82, 70);
    ctx.lineTo(82, 76);
    ctx.lineTo(44, 76);
    ctx.closePath();
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(100, 62);
    ctx.quadraticCurveTo(105, 70, 100, 72);
    ctx.quadraticCurveTo(95, 70, 100, 62);
    ctx.fill();
    ctx.strokeStyle = C;
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.moveTo(44, 66);
    ctx.lineTo(34, 60);
    ctx.lineTo(34, 68);
    ctx.stroke();
  }

  function drawBeltMask(ctx, W, H) {
    ctx.scale(W / 256, H / 64);
    rect(ctx, 0, 0, 256, 64, "#000");
    text(ctx, "6PK1145    EPDM    DRIVELINE    5060450", 128, 37, 13, { family: COND, weight: 700, color: "#fff", align: "center", track: 1.2 });
  }

  // 8. American flag on the back wall: a canvas heading (left) and the field to Executive Order 10834
  //    proportions (hoist 1.0, fly 1.9). The field spans x = FLAG_HEADER_PX..W, so the flag mesh's UVs map the
  //    heading and field to the same split. Colors are Old Glory Red and Blue, slightly sun-faded.
  const FLAG_HEADER_FRAC = 0.035 / 0.985;

  function flagLayout(W, H) {
    const x0 = Math.round(W * FLAG_HEADER_FRAC);
    const A = H;
    const L = A / 13;
    const cantonW = 0.76 * A;
    const cantonH = 7 * L;
    const stars = [];
    for (let row = 1; row <= 9; row++) {
      const odd = row % 2 === 1;
      for (let k = 0; k < (odd ? 6 : 5); k++) {
        stars.push([x0 + (odd ? 1 + 2 * k : 2 + 2 * k) * 0.063 * A, row * 0.054 * A]);
      }
    }
    return { x0, A, L, cantonW, cantonH, stars, starR: 0.0616 * A * 0.5, mm: (W - x0) / 950 };
  }

  function starPath(ctx, cx, cy, r) {
    ctx.beginPath();
    for (let i = 0; i < 10; i++) {
      const a = -Math.PI / 2 + i * Math.PI / 5;
      const rr = i % 2 === 0 ? r : r * 0.381966;
      ctx.lineTo(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr);
    }
    ctx.closePath();
  }

  function stitchLine(ctx, x1, y1, x2, y2, mm, color) {
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = Math.max(1, 0.45 * mm);
    ctx.setLineDash([2.2 * mm, 0.9 * mm]);
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
    ctx.restore();
  }

  function drawUsFlag(ctx, W, H) {
    const F = flagLayout(W, H);
    const mm = F.mm;
    const r = rng(1776);
    // Canvas heading: natural cotton duck with a coarse weave
    rect(ctx, 0, 0, F.x0, H, "#ddd5c2");
    ctx.globalAlpha = 0.16;
    for (let y = 0; y < H; y += 2.4) rect(ctx, 0, y, F.x0, 0.8, "#8f8670");
    for (let x = 0; x < F.x0; x += 2.4) rect(ctx, x, 0, 0.8, H, "#a79e86");
    ctx.globalAlpha = 1;
    // Thirteen stripes, red at top and bottom; each stripe's dye lot differs very slightly
    for (let i = 0; i < 13; i++) {
      const red = i % 2 === 0;
      const j = (r() - 0.5) * 6;
      ctx.fillStyle = red ? `rgb(${158 + j},${38 + j * 0.3},${50 + j * 0.3})` : `rgb(${234 + j * 0.4},${228 + j * 0.4},${214 + j * 0.4})`;
      ctx.fillRect(F.x0, i * F.L - 0.5, W - F.x0, F.L + 1);
    }
    // Canton over the top seven stripes
    rect(ctx, F.x0, 0, F.cantonW, F.cantonH, "#3d3c6b");
    // Embroidered stars: white thread, satin stitches running across each arm, a faint shadow under the raised edge
    for (const [sx, sy] of F.stars) {
      ctx.save();
      ctx.translate(1.1, 1.4);
      starPath(ctx, sx, sy, F.starR);
      ctx.fillStyle = "rgba(10, 10, 30, 0.35)";
      ctx.fill();
      ctx.restore();
      starPath(ctx, sx, sy, F.starR);
      ctx.fillStyle = "#efece4";
      ctx.fill();
      ctx.save();
      starPath(ctx, sx, sy, F.starR);
      ctx.clip();
      ctx.strokeStyle = "rgba(150, 146, 140, 0.35)";
      ctx.lineWidth = 0.6;
      const ang = r() * Math.PI;
      for (let t = -F.starR; t <= F.starR; t += 1.6) {
        ctx.beginPath();
        ctx.moveTo(sx + Math.cos(ang) * -F.starR + Math.cos(ang + Math.PI / 2) * t, sy + Math.sin(ang) * -F.starR + Math.sin(ang + Math.PI / 2) * t);
        ctx.lineTo(sx + Math.cos(ang) * F.starR + Math.cos(ang + Math.PI / 2) * t, sy + Math.sin(ang) * F.starR + Math.sin(ang + Math.PI / 2) * t);
        ctx.stroke();
      }
      ctx.restore();
    }
    // Lock-stitch seams: along each stripe join, around the canton, the top and bottom hems,
    // four rows across the fly hem and the heading join
    const thread = "rgba(60, 40, 40, 0.30)";
    for (let i = 1; i < 13; i++) {
      const x1 = i < 7 ? F.x0 + F.cantonW : F.x0;
      stitchLine(ctx, x1, i * F.L + 1.8 * mm, W, i * F.L + 1.8 * mm, mm, thread);
    }
    stitchLine(ctx, F.x0 + F.cantonW + 1.8 * mm, 0, F.x0 + F.cantonW + 1.8 * mm, F.cantonH, mm, thread);
    stitchLine(ctx, F.x0, 5 * mm, W, 5 * mm, mm, thread);
    stitchLine(ctx, F.x0, H - 5 * mm, W, H - 5 * mm, mm, thread);
    for (const d of [4, 9, 14, 19]) stitchLine(ctx, W - d * mm, 0, W - d * mm, H, mm, thread);
    for (const d of [2.5, 6]) stitchLine(ctx, F.x0 + d * mm, 0, F.x0 + d * mm, H, mm, "rgba(70, 60, 40, 0.4)");
    stitchLine(ctx, F.x0 - 3 * mm, 0, F.x0 - 3 * mm, H, mm, "rgba(70, 60, 40, 0.35)");
    // Grommet presses in the heading: a compressed, slightly darker ring around each hole
    for (const gy of [H * 0.028, H * 0.972]) {
      const gr = ctx.createRadialGradient(F.x0 * 0.5, gy, 4 * mm, F.x0 * 0.5, gy, 13 * mm);
      gr.addColorStop(0, "rgba(60, 50, 30, 0.35)");
      gr.addColorStop(1, "rgba(60, 50, 30, 0)");
      ctx.fillStyle = gr;
      ctx.fillRect(0, gy - 14 * mm, F.x0, 28 * mm);
    }
    // Sun fade: the upper fly corner faced the window for years
    const fade = ctx.createLinearGradient(W * 0.25, H, W, 0);
    fade.addColorStop(0, "rgba(232, 222, 205, 0)");
    fade.addColorStop(1, "rgba(232, 222, 205, 0.16)");
    ctx.fillStyle = fade;
    ctx.fillRect(F.x0, 0, W - F.x0, H);
    // Dust: fine, sparse and gray, heavier along the top edge where it settles
    for (let i = 0; i < 9000; i++) {
      const x = r() * W;
      const y = Math.pow(r(), 1.8) * H;
      ctx.fillStyle = `rgba(120, 112, 100, ${0.05 + r() * 0.10})`;
      ctx.fillRect(x, y, 0.8 + r() * 1.4, 0.8 + r() * 1.4);
    }
  }

  // Relief masks for the flag's normal map: R = embroidered stars, G = seam ridges, B = hems and heading.
  function drawFlagRelief(ctx, W, H) {
    const F = flagLayout(W, H);
    const mm = F.mm;
    rect(ctx, 0, 0, W, H, "#000");
    ctx.globalCompositeOperation = "lighter";
    for (const [sx, sy] of F.stars) {
      starPath(ctx, sx, sy, F.starR);
      ctx.fillStyle = "#f00";
      ctx.fill();
    }
    ctx.fillStyle = "#0f0";
    for (let i = 1; i < 13; i++) {
      const x1 = i < 7 ? F.x0 + F.cantonW : F.x0;
      ctx.fillRect(x1, i * F.L - 1.2 * mm, W - x1, 2.4 * mm);
    }
    ctx.fillRect(F.x0 + F.cantonW - 1.2 * mm, 0, 2.4 * mm, F.cantonH);
    ctx.fillStyle = "#00f";
    ctx.fillRect(0, 0, F.x0 + 8 * mm, H);
    ctx.fillRect(W - 21 * mm, 0, 21 * mm, H);
    ctx.fillRect(F.x0, 0, W - F.x0, 7 * mm);
    ctx.fillRect(F.x0, H - 7 * mm, W - F.x0, 7 * mm);
    ctx.globalCompositeOperation = "source-over";
  }

  // name -> { w, h, quality (lossy WebP, 0 to 1) or lossless, draw }. Chromium's lossless WebP is
  // larger than its PNG for this art, so shipped pieces use high-quality lossy; masks stay lossless.

  // Corrugated box print, black ink on white (the shader keeps only the ink): the box maker's certificate circle
  // on a long wall, the maker's line, an up arrow pair and the box's size code. Laid out for a 12 x 6 in panel.
  function drawBoxPrint(ctx, W, H) {
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, W, H);
    const ink = "#161310";
    const cx = W * 0.79, cy = H * 0.52, R = H * 0.33;
    ctx.strokeStyle = ink;
    ctx.lineWidth = 5;
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();
    ctx.lineWidth = 2.5;
    ctx.beginPath(); ctx.arc(cx, cy, R * 0.80, 0, Math.PI * 2); ctx.stroke();
    // Ring lettering between the two circles
    function ring(str, startDeg, px) {
      font(ctx, px, { family: COND, weight: 700 });
      ctx.fillStyle = ink;
      const step = 360 / 54;
      for (let i = 0; i < str.length; i++) {
        const a = (startDeg + i * step) * Math.PI / 180;
        ctx.save();
        ctx.translate(cx + Math.cos(a) * R * 0.90, cy + Math.sin(a) * R * 0.90);
        ctx.rotate(a + Math.PI / 2);
        ctx.textAlign = "center";
        ctx.fillText(str[i], 0, px * 0.35);
        ctx.restore();
      }
    }
    ring("BOX CERTIFICATE  *  MIDLAND CORRUGATED CO.  *  ", 182, 19);
    const lines = [["THIS SINGLE WALL BOX MEETS ALL", 15], ["CONSTRUCTION REQUIREMENTS", 15], ["OF APPLICABLE FREIGHT CLASSIFICATION", 12],
      ["BURSTING TEST", 15], ["200 LBS PER SQ INCH", 20], ["MIN COMB WT FACINGS", 13], ["75 LBS PER M SQ FT", 15],
      ["SIZE LIMIT 75 INCHES", 13], ["GROSS WT LT 65 LBS", 13]];
    let y = cy - R * 0.60;
    lines.forEach(function (l) {
      text(ctx, l[0], cx, y, l[1], { family: COND, weight: 700, color: ink, align: "center" });
      y += l[1] * 1.28;
    });
    // Maker's line and size code along the bottom left, and the up arrows top left
    text(ctx, "MIDLAND CORRUGATED CO.  DAYTON OH", W * 0.05, H * 0.90, 24, { family: COND, weight: 700, color: ink, track: 2 });
    text(ctx, "12 x 10 x 6   RSC   32 ECT", W * 0.05, H * 0.79, 30, { family: COND, weight: 700, color: ink, track: 2 });
    for (let k = 0; k < 2; k++) {
      const ax = W * 0.09 + k * 52, ay = H * 0.12;
      ctx.fillStyle = ink;
      ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(ax + 22, ay + 30); ctx.lineTo(ax + 8, ay + 30); ctx.lineTo(ax + 8, ay + 78);
      ctx.lineTo(ax - 8, ay + 78); ctx.lineTo(ax - 8, ay + 30); ctx.lineTo(ax - 22, ay + 30); ctx.closePath(); ctx.fill();
    }
    ctx.fillRect(W * 0.09 - 28, H * 0.12 + 90, 108, 6);
    text(ctx, "THIS SIDE UP", W * 0.09 + 132, H * 0.12 + 56, 26, { family: COND, weight: 700, color: ink, track: 2 });
    // Worn print: speckle the ink away where the plate printed thin
    const rr = rng(4411);
    for (let d = 0; d < 2600; d++) {
      ctx.fillStyle = `rgba(255, 255, 255, ${0.25 + rr() * 0.5})`;
      ctx.fillRect(rr() * W, rr() * H, 1 + rr() * 2, 1 + rr() * 2);
    }
  }

  // 4 x 6 in direct thermal shipping label, addressed as game.html's packing station says: overnight air to Meridian
  // Auto's powertrain lab, Arthur Vance. Sender block, ship-to block, routing code, a barcode and a tracking number.
  function drawShipLabel(ctx, W, H) {
    ctx.fillStyle = "#f7f6f1";
    ctx.fillRect(0, 0, W, H);
    const k = "#121212";
    ctx.fillStyle = k;
    ctx.fillRect(0, 0, W, 6);
    text(ctx, "FROM:", 20, 40, 18, { weight: 700, color: k });
    ["PROTOTYPE SAMPLE", "2214 W. ELM ST", "YPSILANTI MI 48197"].forEach(function (s, i) { text(ctx, s, 20, 64 + i * 22, 18, { color: k }); });
    text(ctx, "1 LB 7 OZ", W - 20, 40, 20, { weight: 700, color: k, align: "right" });
    text(ctx, "PRIORITY OVERNIGHT", W - 20, 66, 20, { weight: 700, color: k, align: "right" });
    text(ctx, "AIR", W - 20, 92, 20, { weight: 700, color: k, align: "right" });
    ctx.fillRect(0, 140, W, 4);
    text(ctx, "SHIP TO:", 20, 180, 22, { weight: 700, color: k });
    ["MERIDIAN AUTO POWERTRAIN LAB", "ATTN: ARTHUR VANCE", "4800 OAKMAN BLVD", "DETROIT MI 48207"].forEach(function (s, i) {
      text(ctx, s, 34, 220 + i * 38, i === 0 ? 29 : 30, { weight: 700, color: k });
    });
    ctx.fillRect(0, 392, W, 4);
    text(ctx, "MI 482 9-07", 20, 470, 64, { weight: 700, color: k });
    ctx.fillRect(W - 150, 410, 130, 100);
    text(ctx, "A1", W - 85, 492, 72, { weight: 700, color: "#f7f6f1", align: "center" });
    ctx.fillStyle = k;
    ctx.fillRect(0, 528, W, 4);
    // Barcode: bars of 1 to 4 modules from a fixed pattern, with quiet zones
    const rr = rng(48207);
    let x = 40;
    const mod = 3;
    while (x < W - 40) {
      const bw = (1 + Math.floor(rr() * 4)) * mod, gap = (1 + Math.floor(rr() * 3)) * mod;
      if (x + bw > W - 40) break;
      ctx.fillRect(x, 560, bw, 190);
      x += bw + gap;
    }
    text(ctx, "TRACKING #: 7741 0392 5518 2046", W / 2, 790, 24, { weight: 700, color: k, align: "center" });
    ctx.fillStyle = k;
    ctx.fillRect(0, 820, W, 4);
    text(ctx, "REF: TL-82 PROTOTYPE   PKG 1 OF 1", 20, 866, 20, { color: k });
  }

  // The bench dyno verification slip that goes in the box with the sample, with game.html's packing station results.
  function drawShipCard(ctx, W, H) {
    ctx.fillStyle = "#f2efe6";
    ctx.fillRect(0, 0, W, H);
    const k = "#1d1d1d";
    text(ctx, "BENCH DYNO VERIFICATION", W / 2, 70, 40, { family: COND, weight: 700, color: k, align: "center", track: 3 });
    ctx.fillStyle = "#8a1f1a";
    ctx.fillRect(40, 92, W - 80, 4);
    const rows = [["PART", "ThermoLock-82 Rev A (20-pc billet)"], ["SERIAL", "0001"], ["CYCLE", "22 C to 95 C thermal cycle"],
      ["OPENED", "82.0 C"], ["STROKE", "8.0 mm at 95 C"], ["LEAK", "0.0 sccm"]];
    rows.forEach(function (r, i) {
      const y = 148 + i * 52;
      text(ctx, r[0], 50, y, 22, { family: COND, weight: 700, color: "#555" });
      text(ctx, r[1], 230, y, 26, { color: k });
      ctx.fillStyle = "#c9c3b4";
      ctx.fillRect(50, y + 14, W - 100, 2);
    });
    text(ctx, "Handle with care. Valve body is not a lifting point.", W / 2, H - 22, 18, { color: "#444", align: "center" });
  }


  // Three unopened utility bills from invented companies, one envelope per third of the image (top: power with the
  // PAST DUE stamp, then phone, then gas). Window envelopes addressed to the garage's house.
  function drawBills(ctx, W, H) {
    const EH = H / 3;
    const bills = [
      { co: "HURON VALLEY POWER", sub: "Electric Service", mark: "#1d4f8c", stamp: true },
      { co: "LAKESHORE TELEPHONE", sub: "Customer Billing", mark: "#2f6b3a", stamp: false },
      { co: "TRI-COUNTY GAS CO.", sub: "Natural Gas Service", mark: "#9a5a12", stamp: false },
    ];
    bills.forEach(function (b, i) {
      const y0 = i * EH;
      ctx.fillStyle = i === 1 ? "#f2efe6" : "#f6f4ee";
      ctx.fillRect(0, y0, W, EH);
      const rr = rng(311 + i);
      for (let d = 0; d < 300; d++) {
        ctx.fillStyle = `rgba(120, 110, 90, ${0.02 + rr() * 0.04})`;
        ctx.fillRect(rr() * W, y0 + rr() * EH, 2 + rr() * 6, 1 + rr() * 2);
      }
      // Logo block and return address
      ctx.fillStyle = b.mark;
      ctx.fillRect(36, y0 + 34, 54, 54);
      text(ctx, b.co.split(" ")[0][0], 63, y0 + 77, 40, { weight: 700, color: "#ffffff", align: "center" });
      text(ctx, b.co, 104, y0 + 58, 26, { weight: 700, color: b.mark });
      text(ctx, b.sub + "  P.O. BOX 4410  ANN ARBOR MI 48106", 104, y0 + 84, 16, { color: "#444" });
      // Postage: a printed permit indicia
      ctx.strokeStyle = "#333"; ctx.lineWidth = 2;
      ctx.strokeRect(W - 170, y0 + 28, 134, 72);
      ["PRESORTED", "FIRST-CLASS MAIL", "U.S. POSTAGE PAID"].forEach(function (t, k) {
        text(ctx, t, W - 103, y0 + 50 + k * 18, 13, { family: COND, weight: 700, color: "#333", align: "center" });
      });
      // Window with the address showing through
      ctx.fillStyle = "rgba(225, 228, 230, 1)";
      ctx.fillRect(150, y0 + 200, 520, 150);
      ctx.strokeStyle = "rgba(150, 150, 150, 0.6)"; ctx.lineWidth = 2;
      ctx.strokeRect(150, y0 + 200, 520, 150);
      ["RESIDENT", "2214 W ELM ST", "YPSILANTI MI 48197-3021"].forEach(function (t, k) {
        text(ctx, t, 176, y0 + 244 + k * 34, 26, { family: MONO, color: "#1c1c1c" });
      });
      // Barcode strip under the window
      const br = rng(77 + i);
      for (let x = 176; x < 600; x += 9) ctx.fillRect(x, y0 + 362, 3, br() < 0.5 ? 10 : 18);
      if (b.stamp) {
        ctx.save();
        ctx.translate(W - 230, y0 + 250);
        ctx.rotate(-0.16);
        ctx.strokeStyle = "rgba(196, 24, 28, 0.88)"; ctx.lineWidth = 7;
        ctx.strokeRect(-150, -52, 300, 104);
        ctx.lineWidth = 2.5;
        ctx.strokeRect(-140, -42, 280, 84);
        text(ctx, "PAST DUE", 0, 22, 64, { family: COND, weight: 700, color: "rgba(196, 24, 28, 0.88)", align: "center", track: 4 });
        // Rubber-stamp ink skips
        const sr = rng(19);
        ctx.globalCompositeOperation = "destination-out";
        for (let d = 0; d < 700; d++) {
          ctx.fillStyle = `rgba(0, 0, 0, ${0.3 + sr() * 0.6})`;
          ctx.fillRect(-160 + sr() * 320, -60 + sr() * 120, 1 + sr() * 4, 1 + sr() * 3);
        }
        ctx.globalCompositeOperation = "source-over";
        ctx.restore();
        // the destination-out cut through to transparent paper: repaint the paper under it
        ctx.save();
        ctx.globalCompositeOperation = "destination-over";
        ctx.fillStyle = "#f6f4ee";
        ctx.fillRect(0, y0, W, EH);
        ctx.restore();
      }
    });
  }

  // A parts-store promotional wall calendar, October page: a scenic print over the store's name, then the month grid
  // (October 1 on a Wednesday, so the 17th is a Friday). No year printed.
  function drawCalendar(ctx, W, H) {
    ctx.fillStyle = "#f4f1e8";
    ctx.fillRect(0, 0, W, H);
    const ph = H * 0.42;
    // Scenic print: an autumn country road, soft as a printed photo
    ctx.save();
    ctx.filter = "blur(2.5px)";
    let g = ctx.createLinearGradient(0, 0, 0, ph);
    g.addColorStop(0, "#7fa3c4"); g.addColorStop(0.55, "#d9c9a3"); g.addColorStop(1, "#c79a54");
    ctx.fillStyle = g; ctx.fillRect(20, 20, W - 40, ph - 20);
    const hr = rng(1010);
    for (let k = 0; k < 3; k++) {
      ctx.fillStyle = ["#6f7f55", "#a8662a", "#c4892f"][k];
      ctx.beginPath(); ctx.moveTo(20, ph * (0.50 + 0.1 * k));
      for (let x = 20; x <= W - 20; x += 20) ctx.lineTo(x, ph * (0.50 + 0.1 * k) - 18 * Math.sin(x / (60 + 30 * k) + k) - hr() * 6);
      ctx.lineTo(W - 20, ph); ctx.lineTo(20, ph); ctx.closePath(); ctx.fill();
    }
    for (let d = 0; d < 260; d++) {  // foliage dabs
      ctx.fillStyle = ["#b5541e", "#d18b2c", "#8c3a1a", "#e0b04a", "#5f6b3a"][Math.floor(hr() * 5)];
      ctx.beginPath(); ctx.arc(20 + hr() * (W - 40), ph * (0.42 + hr() * 0.35), 3 + hr() * 7, 0, Math.PI * 2); ctx.fill();
    }
    ctx.fillStyle = "#5a5148";
    ctx.beginPath(); ctx.moveTo(W * 0.46, ph * 0.62); ctx.lineTo(W * 0.54, ph * 0.62); ctx.lineTo(W * 0.80, ph); ctx.lineTo(W * 0.20, ph); ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#e8d9a0"; ctx.fillRect(W * 0.497, ph * 0.66, 3, ph * 0.33);
    ctx.restore();
    ctx.strokeStyle = "#f4f1e8"; ctx.lineWidth = 8; ctx.strokeRect(16, 16, W - 32, ph - 12);
    // Hanging hole
    ctx.fillStyle = "#3a3632"; ctx.beginPath(); ctx.arc(W / 2, 10, 6, 0, Math.PI * 2); ctx.fill();
    text(ctx, "FENWICK AUTO PARTS", W / 2, ph + 40, 34, { family: COND, weight: 700, color: "#9b1c1c", align: "center", track: 2 });
    text(ctx, "Parts  -  Paint  -  Machine Shop     Ypsilanti  482-6650", W / 2, ph + 64, 15, { color: "#333", align: "center" });
    ctx.fillStyle = "#9b1c1c"; ctx.fillRect(20, ph + 76, W - 40, 3);
    text(ctx, "OCTOBER", W / 2, ph + 124, 44, { family: COND, weight: 700, color: "#1b1b1b", align: "center", track: 6 });
    const days = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];
    const gx = 24, gw = (W - 48) / 7, gy = ph + 140, gh = (H - gy - 30) / 6;
    days.forEach(function (d, i) {
      text(ctx, d, gx + gw * (i + 0.5), gy + 20, 15, { family: COND, weight: 700, color: i === 0 ? "#9b1c1c" : "#333", align: "center" });
    });
    ctx.strokeStyle = "#b9b2a2"; ctx.lineWidth = 1.5;
    const top = gy + 30;
    for (let r = 0; r <= 5; r++) { ctx.beginPath(); ctx.moveTo(gx, top + r * gh); ctx.lineTo(W - gx, top + r * gh); ctx.stroke(); }
    for (let c = 0; c <= 7; c++) { ctx.beginPath(); ctx.moveTo(gx + c * gw, top); ctx.lineTo(gx + c * gw, top + 5 * gh); ctx.stroke(); }
    for (let d = 1; d <= 31; d++) {
      const cell = d + 2, r = Math.floor(cell / 7), c = cell % 7;  // the 1st is a Wednesday
      text(ctx, String(d), gx + c * gw + 8, top + r * gh + 26, 22, { weight: 700, color: c === 0 ? "#9b1c1c" : "#222" });
    }
  }

  // A family snapshot in a 5 x 7 frame: a couple and their kid on a sunlit clapboard porch, soft and slightly faded
  // like a mid-1990s 35mm drugstore print. Generic soft-focus figures, no real people.
  function drawFamilyPhoto(ctx, W, H) {
    const rr = rng(57);
    ctx.save();

    // 1. Softly out-of-focus sunlit porch background (shallow 35mm depth of field)
    ctx.save();
    ctx.filter = "blur(4.5px)";

    // Warm golden-hour sky & autumn maple trees peeking past the left porch edge
    let g = ctx.createLinearGradient(0, 0, W * 0.24, H * 0.65);
    g.addColorStop(0, "#f2ddb2");
    g.addColorStop(0.55, "#d8c7a3");
    g.addColorStop(1, "#9aa592");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W * 0.22, H * 0.72);
    for (let k = 0; k < 42; k++) {
      const lx = rr() * W * 0.21;
      const ly = rr() * H * 0.56;
      const lr = 10 + rr() * 26;
      const palette = ["rgba(182,116,44,0.45)", "rgba(136,120,62,0.42)", "rgba(218,162,72,0.38)", "rgba(88,96,64,0.38)"];
      ctx.fillStyle = palette[Math.floor(rr() * palette.length)];
      ctx.beginPath();
      ctx.arc(lx, ly, lr, 0, Math.PI * 2);
      ctx.fill();
    }

    // Sunlit clapboard house wall behind the porch (warm weathered blue-gray siding, lit from upper-left)
    g = ctx.createLinearGradient(W * 0.14, 0, W, H * 0.45);
    g.addColorStop(0, "#cfc8b6");
    g.addColorStop(0.45, "#a3afb0");
    g.addColorStop(1, "#6c7b82");
    ctx.fillStyle = g;
    ctx.fillRect(W * 0.14, 0, W * 0.86, H * 0.74);

    // Subtle horizontal clapboard courses with soft shadow undersides and sunlit top edges
    for (let y = 14; y < H * 0.73; y += 22) {
      ctx.fillStyle = "rgba(44, 50, 56, 0.22)";
      ctx.fillRect(W * 0.14, y, W * 0.86, 3.5);
      ctx.fillStyle = "rgba(248, 236, 206, 0.14)";
      ctx.fillRect(W * 0.14, y + 3.5, W * 0.86, 2.5);
    }

    // Porch eaves shadow falling gently across the top of the siding
    g = ctx.createLinearGradient(0, 0, 0, H * 0.26);
    g.addColorStop(0, "rgba(38, 34, 30, 0.48)");
    g.addColorStop(1, "rgba(38, 34, 30, 0)");
    ctx.fillStyle = g;
    ctx.fillRect(W * 0.14, 0, W * 0.86, H * 0.26);

    // Front door with white casing, warm glazed upper pane, and recessed lower panels
    ctx.fillStyle = "#dbd5c6";
    ctx.fillRect(W * 0.625, H * 0.08, W * 0.20, H * 0.65);
    g = ctx.createLinearGradient(W * 0.64, H * 0.10, W * 0.81, H * 0.72);
    g.addColorStop(0, "#7a533c");
    g.addColorStop(1, "#4a3022");
    ctx.fillStyle = g;
    ctx.fillRect(W * 0.64, H * 0.10, W * 0.17, H * 0.62);
    // Warm sunlit glass pane in upper door
    g = ctx.createLinearGradient(W * 0.66, H * 0.14, W * 0.79, H * 0.36);
    g.addColorStop(0, "#ead6a8");
    g.addColorStop(0.5, "#9c8d74");
    g.addColorStop(1, "#4e463b");
    ctx.fillStyle = g;
    ctx.fillRect(W * 0.66, H * 0.14, W * 0.13, H * 0.22);
    ctx.strokeStyle = "rgba(235, 226, 208, 0.55)";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(W * 0.725, H * 0.14); ctx.lineTo(W * 0.725, H * 0.36);
    ctx.moveTo(W * 0.66, H * 0.25); ctx.lineTo(W * 0.79, H * 0.25);
    ctx.stroke();

    // Porch posts and railings in warm sunlit cream paint
    const drawPost = function (px, pw) {
      const pg = ctx.createLinearGradient(px, 0, px + pw, 0);
      pg.addColorStop(0, "#f2e8d2");
      pg.addColorStop(0.65, "#d8d0be");
      pg.addColorStop(1, "#9a968b");
      ctx.fillStyle = pg;
      ctx.fillRect(px, 0, pw, H * 0.76);
    };
    drawPost(W * 0.13, 24);
    drawPost(W * 0.91, 26);

    // Railings and balusters on left and right sides
    ctx.fillStyle = "#e3dac6";
    ctx.fillRect(0, H * 0.47, W * 0.22, 10);
    ctx.fillRect(0, H * 0.69, W * 0.22, 8);
    ctx.fillRect(W * 0.82, H * 0.47, W * 0.18, 10);
    ctx.fillRect(W * 0.82, H * 0.69, W * 0.18, 8);
    for (let x = 10; x < W * 0.21; x += 20) ctx.fillRect(x, H * 0.48, 6, H * 0.21);
    for (let x = W * 0.835; x < W * 0.99; x += 20) ctx.fillRect(x, H * 0.48, 6, H * 0.21);

    // Weathered porch decking with warm sunlight falling from left across the boards
    g = ctx.createLinearGradient(0, H * 0.72, W * 0.8, H);
    g.addColorStop(0, "#b89970");
    g.addColorStop(0.45, "#8b7256");
    g.addColorStop(1, "#534334");
    ctx.fillStyle = g;
    ctx.fillRect(0, H * 0.72, W, H * 0.28);
    ctx.strokeStyle = "rgba(42, 30, 20, 0.24)";
    ctx.lineWidth = 2;
    for (let k = -4; k <= 12; k++) {
      ctx.beginPath();
      ctx.moveTo(W * (0.08 + k * 0.085), H * 0.72);
      ctx.lineTo(W * (-0.08 + k * 0.115), H);
      ctx.stroke();
    }

    // Potted autumn chrysanthemum on right side of porch
    g = ctx.createLinearGradient(W * 0.80, H * 0.63, W * 0.88, H * 0.77);
    g.addColorStop(0, "#a85c34");
    g.addColorStop(1, "#62321c");
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.moveTo(W * 0.805, H * 0.635);
    ctx.lineTo(W * 0.875, H * 0.635);
    ctx.lineTo(W * 0.865, H * 0.775);
    ctx.lineTo(W * 0.815, H * 0.775);
    ctx.closePath();
    ctx.fill();
    for (let k = 0; k < 48; k++) {
      const ang = rr() * Math.PI * 2;
      const rad = Math.sqrt(rr());
      const bx = W * 0.84 + Math.cos(ang) * 34 * rad;
      const by = H * 0.61 - Math.sin(ang) * 20 * rad + 6;
      const cPick = rr();
      ctx.fillStyle = cPick < 0.22 ? "#465830" : cPick < 0.62 ? "#d48d2a" : "#b25224";
      ctx.beginPath();
      ctx.arc(bx, by, 5 + rr() * 6, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();

    // 2. Candid mid-thigh-up 1990s porch portrait (natural proportions, warm golden-hour rim light, soft 35mm focus)
    ctx.save();
    ctx.filter = "blur(3.0px)";

    function paintPortraitFigure(opts) {
      const cx = opts.cx, shY = opts.shY, sc = opts.scale;
      const headRx = 26 * sc, headRy = 33 * sc;
      const headY = shY - 54 * sc;
      const shW = 68 * sc * (opts.broad ? 1.16 : 0.94);

      // Back hair behind neck/shoulders (only for longer hair, falls softly behind shoulders, never over throat)
      if (opts.longHair) {
        const bhg = ctx.createLinearGradient(cx - headRx * 1.8, headY, cx + headRx * 1.8, shY + 55 * sc);
        bhg.addColorStop(0, opts.hairLight);
        bhg.addColorStop(0.55, opts.hair);
        bhg.addColorStop(1, opts.hairDark);
        ctx.fillStyle = bhg;
        ctx.beginPath();
        ctx.moveTo(cx - headRx * 1.15, headY - headRy * 0.2);
        ctx.bezierCurveTo(cx - headRx * 1.7, headY + headRy * 0.8, cx - headRx * 1.9, shY + 12 * sc, cx - headRx * 1.45, shY + 46 * sc);
        ctx.quadraticCurveTo(cx - headRx * 0.5, shY + 34 * sc, cx, shY + 26 * sc);
        ctx.quadraticCurveTo(cx + headRx * 0.5, shY + 34 * sc, cx + headRx * 1.5, shY + 46 * sc);
        ctx.bezierCurveTo(cx + headRx * 1.9, shY + 12 * sc, cx + headRx * 1.7, headY + headRy * 0.8, cx + headRx * 1.15, headY - headRy * 0.2);
        ctx.closePath();
        ctx.fill();
      }

      // Outer jacket / sweater torso curving naturally down past the bottom of the snapshot
      const tg = ctx.createLinearGradient(cx - shW * 1.2, shY - 10 * sc, cx + shW * 1.2, H);
      tg.addColorStop(0, opts.shirtLight);
      tg.addColorStop(0.45, opts.shirt);
      tg.addColorStop(1, opts.shirtDark);
      ctx.fillStyle = tg;
      ctx.beginPath();
      ctx.moveTo(cx - shW * 0.42, shY - 14 * sc);
      ctx.bezierCurveTo(cx - shW * 0.95, shY - 8 * sc, cx - shW * 1.12, shY + 18 * sc, cx - shW * 1.15, shY + 95 * sc);
      ctx.lineTo(cx - shW * 1.06, H + 20);
      ctx.lineTo(cx + shW * 1.06, H + 20);
      ctx.lineTo(cx + shW * 1.15, shY + 95 * sc);
      ctx.bezierCurveTo(cx + shW * 1.12, shY + 18 * sc, cx + shW * 0.95, shY - 8 * sc, cx + shW * 0.42, shY - 14 * sc);
      ctx.closePath();
      ctx.fill();

      // Soft fabric folds & warm left-side sunlight grazing the shoulder and sleeve
      ctx.strokeStyle = "rgba(255, 232, 186, 0.24)";
      ctx.lineWidth = 10 * sc;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.moveTo(cx - shW * 0.78, shY + 4 * sc);
      ctx.quadraticCurveTo(cx - shW * 1.04, shY + 55 * sc, cx - shW * 0.96, shY + 135 * sc);
      ctx.stroke();

      ctx.strokeStyle = "rgba(20, 16, 14, 0.20)";
      ctx.lineWidth = 7 * sc;
      ctx.beginPath();
      ctx.moveTo(cx - shW * 0.62, shY + 38 * sc);
      ctx.quadraticCurveTo(cx - shW * 0.56, shY + 100 * sc, cx - shW * 0.64, shY + 170 * sc);
      ctx.moveTo(cx + shW * 0.62, shY + 38 * sc);
      ctx.quadraticCurveTo(cx + shW * 0.56, shY + 100 * sc, cx + shW * 0.64, shY + 170 * sc);
      ctx.stroke();

      // Subtle flannel plaid or knit texture lines on clothing
      if (opts.plaid) {
        ctx.save();
        ctx.globalAlpha = 0.14;
        ctx.strokeStyle = "#182430";
        ctx.lineWidth = 4 * sc;
        for (let dx = -shW * 0.9; dx <= shW * 0.9; dx += 22 * sc) {
          ctx.beginPath(); ctx.moveTo(cx + dx, shY + 6 * sc); ctx.lineTo(cx + dx, H); ctx.stroke();
        }
        for (let dy = 24 * sc; dy < 240 * sc; dy += 24 * sc) {
          ctx.beginPath(); ctx.moveTo(cx - shW, shY + dy); ctx.lineTo(cx + shW, shY + dy); ctx.stroke();
        }
        ctx.restore();
      }

      // Inner collar / tee neckline
      ctx.fillStyle = opts.collar || "#e8dfd0";
      ctx.beginPath();
      ctx.moveTo(cx - shW * 0.34, shY - 12 * sc);
      ctx.quadraticCurveTo(cx, shY + 24 * sc, cx + shW * 0.34, shY - 12 * sc);
      ctx.quadraticCurveTo(cx, shY - 22 * sc, cx - shW * 0.34, shY - 12 * sc);
      ctx.closePath();
      ctx.fill();

      // Neck with chin cast shadow
      const ng = ctx.createLinearGradient(cx - 14 * sc, 0, cx + 14 * sc, 0);
      ng.addColorStop(0, opts.skinLight);
      ng.addColorStop(0.55, opts.skin);
      ng.addColorStop(1, opts.skinDark);
      ctx.fillStyle = ng;
      ctx.beginPath();
      ctx.moveTo(cx - 13 * sc, headY + headRy * 0.65);
      ctx.lineTo(cx + 13 * sc, headY + headRy * 0.65);
      ctx.lineTo(cx + 17 * sc, shY + 2 * sc);
      ctx.quadraticCurveTo(cx, shY + 10 * sc, cx - 17 * sc, shY + 2 * sc);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = "rgba(86, 48, 34, 0.28)";
      ctx.beginPath();
      ctx.ellipse(cx + 2 * sc, headY + headRy * 0.88, 13 * sc, 6 * sc, 0, 0, Math.PI * 2);
      ctx.fill();

      // Head & jawline (subtle oval-tapered silhouette, natural sunlit side vs warm shadow side)
      const hg = ctx.createRadialGradient(cx - headRx * 0.42, headY - headRy * 0.16, 4 * sc, cx + headRx * 0.2, headY + headRy * 0.12, headRy * 1.45);
      hg.addColorStop(0, opts.skinLight);
      hg.addColorStop(0.58, opts.skin);
      hg.addColorStop(1, opts.skinDark);
      ctx.fillStyle = hg;
      ctx.beginPath();
      ctx.ellipse(cx, headY, headRx, headRy, opts.headTilt || 0, 0, Math.PI * 2);
      ctx.fill();

      // Soft warm photographic facial shading (gentle brow/eye shadows, sunlit nose bridge, warm cheek glow, smile)
      ctx.fillStyle = "rgba(82, 48, 36, 0.24)";
      ctx.beginPath();
      ctx.ellipse(cx - headRx * 0.36, headY - headRy * 0.05, headRx * 0.18, headRy * 0.08, -0.06, 0, Math.PI * 2);
      ctx.ellipse(cx + headRx * 0.36, headY - headRy * 0.05, headRx * 0.18, headRy * 0.08, 0.06, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "rgba(255, 232, 206, 0.25)";
      ctx.beginPath();
      ctx.ellipse(cx - headRx * 0.06, headY + headRy * 0.06, headRx * 0.11, headRy * 0.20, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "rgba(186, 98, 78, 0.20)";
      ctx.beginPath();
      ctx.ellipse(cx - headRx * 0.44, headY + headRy * 0.20, headRx * 0.22, headRy * 0.12, 0, 0, Math.PI * 2);
      ctx.ellipse(cx + headRx * 0.44, headY + headRy * 0.20, headRx * 0.22, headRy * 0.12, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "rgba(118, 58, 48, 0.34)";
      ctx.lineWidth = Math.max(2, 3.2 * sc);
      ctx.beginPath();
      ctx.arc(cx, headY + headRy * 0.24, headRx * 0.34, 0.20 * Math.PI, 0.80 * Math.PI);
      ctx.stroke();

      // Natural layered hair crown + side framing strands + warm sunlit edge highlight
      const hcg = ctx.createLinearGradient(cx - headRx * 1.2, headY - headRy * 1.2, cx + headRx * 1.2, headY + headRy * 0.2);
      hcg.addColorStop(0, opts.hairLight);
      hcg.addColorStop(0.5, opts.hair);
      hcg.addColorStop(1, opts.hairDark);
      ctx.fillStyle = hcg;
      ctx.beginPath();
      ctx.ellipse(cx, headY - headRy * 0.34, headRx * 1.15, headRy * 0.82, opts.headTilt || 0, Math.PI * 0.90, Math.PI * 2.10);
      ctx.quadraticCurveTo(cx + headRx * 0.55, headY - headRy * 0.48, cx - headRx * 0.18, headY - headRy * 0.44);
      ctx.quadraticCurveTo(cx - headRx * 0.88, headY - headRy * 0.32, cx - headRx * 1.12, headY - headRy * 0.10);
      ctx.closePath();
      ctx.fill();
      if (opts.longHair) {
        // Soft framing locks down the cheeks/shoulders outside the face
        ctx.fillStyle = opts.hair;
        ctx.beginPath();
        ctx.moveTo(cx - headRx * 1.12, headY - headRy * 0.18);
        ctx.quadraticCurveTo(cx - headRx * 1.25, headY + headRy * 0.72, cx - headRx * 1.05, shY + 12 * sc);
        ctx.lineTo(cx - headRx * 0.82, headY + headRy * 0.65);
        ctx.closePath();
        ctx.fill();
        ctx.beginPath();
        ctx.moveTo(cx + headRx * 1.12, headY - headRy * 0.18);
        ctx.quadraticCurveTo(cx + headRx * 1.25, headY + headRy * 0.72, cx + headRx * 1.05, shY + 12 * sc);
        ctx.lineTo(cx + headRx * 0.82, headY + headRy * 0.65);
        ctx.closePath();
        ctx.fill();
      }
      // Golden sunlit hair rim on left side
      ctx.strokeStyle = "rgba(255, 224, 166, 0.36)";
      ctx.lineWidth = 4.5 * sc;
      ctx.beginPath();
      ctx.arc(cx, headY - headRy * 0.25, headRx * 1.08, Math.PI * 1.02, Math.PI * 1.52);
      ctx.stroke();
    }

    // Father (left, faded denim flannel overshirt, warm late-afternoon sun on his left shoulder)
    paintPortraitFigure({
      cx: W * 0.33, shY: H * 0.60, scale: 1.16, broad: true, headTilt: 0.05, plaid: true,
      shirtLight: "#7695ad", shirt: "#4c6c84", shirtDark: "#2d4456", collar: "#e7decb",
      skinLight: "#f1c7a6", skin: "#d8a482", skinDark: "#9b6b50",
      hairLight: "#5c4432", hair: "#3d2c20", hairDark: "#241912", longHair: false,
    });
    // Mother (right, leaning slightly inward, warm brick-rose knit sweater, shoulder-length chestnut hair)
    paintPortraitFigure({
      cx: W * 0.61, shY: H * 0.65, scale: 1.08, broad: false, headTilt: -0.07, plaid: false,
      shirtLight: "#cc6c64", shirt: "#9d4646", shirtDark: "#66282c", collar: "#ece2d2",
      skinLight: "#f5d0b4", skin: "#dfb090", skinDark: "#a47458",
      hairLight: "#8a5a38", hair: "#5e3b24", hairDark: "#382214", longHair: true,
    });
    // Child (center foreground, golden-ochre crewneck sweatshirt, standing close in front of parents)
    paintPortraitFigure({
      cx: W * 0.47, shY: H * 0.79, scale: 0.88, broad: false, headTilt: 0.04, plaid: false,
      shirtLight: "#f2d272", shirt: "#d6ad46", shirtDark: "#9a7624", collar: "#f0e7d6",
      skinLight: "#f8d6ba", skin: "#e6b896", skinDark: "#ae7e60",
      hairLight: "#a27b48", hair: "#765530", hairDark: "#4c351c", longHair: false,
    });
    ctx.restore();

    // 3. Authentic 1990s drugstore print color grade: warm golden sunlight bloom, faded shadows, film grain, vignette
    // Warm sunlit lens flare from upper-left porch opening
    g = ctx.createRadialGradient(W * 0.08, H * 0.10, 12, W * 0.14, H * 0.18, W * 0.62);
    g.addColorStop(0, "rgba(255, 228, 168, 0.30)");
    g.addColorStop(0.45, "rgba(255, 206, 138, 0.11)");
    g.addColorStop(1, "rgba(255, 200, 130, 0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);

    // Subtle warm-amber print aging + lifted matte shadow floor
    ctx.fillStyle = "rgba(248, 206, 152, 0.10)";
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = "rgba(42, 34, 46, 0.07)";
    ctx.fillRect(0, 0, W, H);

    // Organic 35mm ISO 400 film grain (fine luminance + subtle color speckles)
    for (let d = 0; d < 9000; d++) {
      const gx = rr() * W;
      const gy = rr() * H;
      const bright = rr() < 0.5;
      const a = 0.025 + rr() * 0.045;
      ctx.fillStyle = bright
        ? `rgba(255, ${242 + Math.floor(rr() * 13)}, ${228 + Math.floor(rr() * 20)}, ${a})`
        : `rgba(${28 + Math.floor(rr() * 18)}, ${22 + Math.floor(rr() * 14)}, ${26 + Math.floor(rr() * 16)}, ${a})`;
      ctx.fillRect(gx, gy, 1.4, 1.4);
    }

    // Soft optical lens vignette
    g = ctx.createRadialGradient(W * 0.48, H * 0.48, H * 0.32, W * 0.5, H * 0.5, W * 0.64);
    g.addColorStop(0, "rgba(0,0,0,0)");
    g.addColorStop(0.72, "rgba(28,20,16,0.12)");
    g.addColorStop(1, "rgba(22,16,12,0.44)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);

    // Faint inner aged-photo edge fade
    ctx.strokeStyle = "rgba(238, 226, 204, 0.22)";
    ctx.lineWidth = 6;
    ctx.strokeRect(3, 3, W - 6, H - 6);
    ctx.restore();
  }

  const ART = {
    dyno_dial: { w: 2048, h: 2048, quality: 0.95, draw: function (ctx, W) { drawDynoDial(ctx, W); } },
    caliper_lcd: { w: 2048, h: 1024, quality: 0.95, draw: drawCaliper },
    wall_charts: { w: 2048, h: 1024, quality: 0.88, draw: drawWallCharts },
    blueprint_paper: { w: 1536, h: 1536, quality: 0.88, draw: drawBlueprint },
    phone_keypad: { w: 768, h: 512, quality: 0.92, draw: drawPhoneKeypad },
    bench_bills: { w: 1024, h: 1344, quality: 0.90, draw: drawBills },
    wall_calendar: { w: 600, h: 960, quality: 0.90, draw: drawCalendar },
    family_photo: { w: 700, h: 500, quality: 0.92, draw: drawFamilyPhoto },
    box_print: { w: 1536, h: 768, lossless: true, draw: drawBoxPrint },
    ship_label: { w: 600, h: 900, quality: 0.92, draw: drawShipLabel },
    ship_card: { w: 700, h: 500, quality: 0.92, draw: drawShipCard },
    extinguisher_label: { w: 512, h: 768, quality: 0.92, draw: drawExtinguisherLabel },
    label_motor_oil: { w: 768, h: 768, quality: 0.90, draw: drawLabelMotorOil },
    label_brake_cleaner: { w: 768, h: 768, quality: 0.90, draw: drawLabelBrakeCleaner },
    label_wd_lube: { w: 768, h: 768, quality: 0.90, draw: drawLabelPenetrant },
    mask_rad_cap: { w: 512, h: 512, lossless: true, draw: function (ctx, W) { drawRadCapMask(ctx, W); } },
    mask_oil_cap: { w: 512, h: 512, lossless: true, draw: function (ctx, W) { drawOilCapMask(ctx, W); } },
    mask_belt: { w: 1024, h: 256, lossless: true, draw: drawBeltMask },
    us_flag: { w: 2048, h: 1040, quality: 0.92, draw: drawUsFlag },
    mask_flag_relief: { w: 2048, h: 1040, lossless: true, draw: drawFlagRelief },
  };

  root.EPIPHANY_LABEL_ART = { ART: ART };
})(typeof globalThis !== "undefined" ? globalThis : window);
