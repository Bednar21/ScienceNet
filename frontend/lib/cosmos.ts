// Silnik dekoracyjnego tła kosmicznego (bez zależności zewnętrznych).
//
// 1. Mgławice: proceduralne tekstury (fBm z zawinięciem domeny, ciemne pasma pyłu) liczone RAZ
//    w niskiej rozdzielczości, z „wypalonym” rozmyciem Gaussa. Wszystkie warstwy składane są na JEDNYM
//    canvasie w połowie rozdzielczości i odświeżane ~12 razy na sekundę — ruch jest bardzo powolny,
//    a przeglądarka ma do skomponowania jedną warstwę zamiast pięciu (zmierzone: bez GPU pięć warstw CSS
//    kosztowało ok. 50 ms na każde naciśnięcie klawisza).
// 2. Gwiazdy i pył: drugi Canvas 2D w pełnej rozdzielczości (DPR ≤ 1,5), trzy warstwy głębi z różną
//    prędkością dryfu, pulsowaniem i delikatnym parallaksem.
// Pętla: requestAnimationFrame, bez stanu Reacta; pauza przy interakcji, ukrytej karcie i reduced motion;
// samoczynne obniżanie jakości na wolnym sprzęcie.

export type CosmosMode = "hero" | "results" | "subtle";

type Rgb = readonly [number, number, number];
/** [lewo, góra, szerokość, wysokość] jako ułamki obszaru mgławic (ekran powiększony o 6% z każdej strony). */
type Box = readonly [number, number, number, number];

export interface NebulaSpec {
  id: string;
  seed: number;
  /** Rozdzielczość tekstury (px) przy jakości 1 — skalowana płynnie przy rysowaniu. */
  res: readonly [number, number];
  /** Kształt obłoku: suma rozmytych elips [cx, cy, rx, ry, waga] we współrzędnych 0–1. */
  blobs: ReadonlyArray<readonly [number, number, number, number, number]>;
  /** [barwa bazowa, barwa druga, jasne włókna]. */
  colors: readonly [Rgb, Rgb, Rgb];
  alpha: number;
  scale: number;
  warp: number;
  blur: number;
  box: Box;
  /** Układ na wąskim, pionowym ekranie. */
  boxSmall: Box;
  /** Ruch: amplitudy przesunięcia (ułamek rozmiaru), skali, obrotu (°), jasności i okres bazowy (s). */
  motion: { ax: number; ay: number; scale: number; rotate: number; fade: number; period: number };
}

// Kolejność = kolejność rysowania (od najgłębszej warstwy do przedniej).
export const NEBULAE: readonly NebulaSpec[] = [
  {
    id: "deep",
    seed: 11,
    res: [320, 300],
    blobs: [
      [0.46, 0.44, 0.4, 0.38, 1],
      [0.24, 0.72, 0.24, 0.2, 0.6],
      [0.72, 0.24, 0.22, 0.18, 0.5],
    ],
    colors: [[30, 27, 75], [49, 46, 129], [99, 102, 241]],
    alpha: 1,
    scale: 3.2,
    warp: 1.7,
    blur: 3,
    box: [-0.22, -0.2, 0.82, 1.08],
    boxSmall: [-0.6, -0.1, 1.5, 0.8],
    motion: { ax: 0.03, ay: 0.03, scale: 0.06, rotate: 2, fade: 0.15, period: 280 },
  },
  {
    id: "blue",
    seed: 23,
    res: [320, 220],
    blobs: [
      [0.5, 0.56, 0.36, 0.3, 0.9],
      [0.28, 0.42, 0.2, 0.2, 0.45],
    ],
    colors: [[29, 78, 216], [49, 46, 129], [56, 189, 248]],
    alpha: 0.6,
    scale: 2.6,
    warp: 2,
    blur: 3,
    box: [0.14, -0.34, 0.74, 0.78],
    boxSmall: [-0.1, -0.24, 1.2, 0.5],
    motion: { ax: 0.04, ay: 0.04, scale: 0.09, rotate: 2, fade: 0.2, period: 236 },
  },
  {
    id: "drift",
    seed: 37,
    res: [280, 220],
    blobs: [[0.5, 0.5, 0.34, 0.3, 0.8]],
    colors: [[109, 40, 217], [29, 78, 216], [56, 189, 248]],
    alpha: 0.36,
    scale: 2.2,
    warp: 2.4,
    blur: 4,
    box: [0.28, -0.18, 0.58, 0.66],
    boxSmall: [0, -0.1, 1, 0.45],
    motion: { ax: 0.06, ay: 0.04, scale: 0.14, rotate: 6, fade: 0.45, period: 194 },
  },
  {
    id: "purple",
    seed: 53,
    res: [300, 320],
    blobs: [
      [0.56, 0.38, 0.34, 0.34, 1],
      [0.4, 0.76, 0.24, 0.2, 0.55],
    ],
    colors: [[76, 29, 149], [109, 40, 217], [129, 140, 248]],
    alpha: 0.72,
    scale: 3,
    warp: 1.8,
    blur: 3,
    box: [0.58, -0.06, 0.62, 1.04],
    boxSmall: [0.3, 0.3, 1.1, 0.75],
    motion: { ax: 0.04, ay: 0.03, scale: 0.08, rotate: 2, fade: 0.25, period: 262 },
  },
  {
    id: "cyan",
    seed: 71,
    res: [360, 260],
    blobs: [
      [0.86, 0.12, 0.14, 0.11, 0.9],
      [0.08, 0.7, 0.11, 0.14, 0.75],
      [0.93, 0.74, 0.08, 0.12, 0.5],
    ],
    colors: [[14, 116, 144], [34, 211, 238], [165, 243, 252]],
    alpha: 0.5,
    scale: 4.5,
    warp: 1.4,
    blur: 2,
    box: [-0.04, -0.06, 1.08, 1.12],
    boxSmall: [-0.04, -0.06, 1.08, 1.12],
    motion: { ax: 0.015, ay: 0.015, scale: 0.03, rotate: 0, fade: 0.4, period: 166 },
  },
];

/** Deterministyczny generator liczb losowych (mulberry32) — ta sama scena przy każdym wejściu. */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function valueNoise(seed: number): (x: number, y: number) => number {
  const rnd = mulberry32(seed);
  const vals = new Float32Array(256);
  const order: number[] = [];
  for (let i = 0; i < 256; i++) {
    vals[i] = rnd();
    order.push(i);
  }
  for (let i = 255; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    const tmp = order[i] ?? 0;
    order[i] = order[j] ?? 0;
    order[j] = tmp;
  }
  const perm = new Uint8Array(512);
  for (let i = 0; i < 512; i++) perm[i] = order[i & 255] ?? 0;
  const P = (i: number) => perm[i] ?? 0;
  const V = (i: number) => vals[i] ?? 0;
  return (x, y) => {
    const xi = Math.floor(x);
    const yi = Math.floor(y);
    const xf = x - xi;
    const yf = y - yi;
    const X = xi & 255;
    const Y = yi & 255;
    const a = P(Y);
    const b = P(Y + 1);
    const u = xf * xf * (3 - 2 * xf);
    const v = yf * yf * (3 - 2 * yf);
    const top = V(P(X + a)) + (V(P(X + 1 + a)) - V(P(X + a))) * u;
    const bottom = V(P(X + b)) + (V(P(X + 1 + b)) - V(P(X + b))) * u;
    return top + (bottom - top) * v;
  };
}

function fbm(noise: (x: number, y: number) => number, x: number, y: number, octaves: number): number {
  let sum = 0;
  let amp = 0.5;
  let freq = 1;
  let norm = 0;
  for (let o = 0; o < octaves; o++) {
    sum += amp * noise(x * freq + o * 17.3, y * freq - o * 9.1);
    norm += amp;
    amp *= 0.5;
    freq *= 2.02;
  }
  return sum / norm;
}

const smoothstep = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** Liczy teksturę jednej mgławicy (z rozmyciem). Wywoływane raz na warstwę, w czasie bezczynności. */
export function createNebulaTexture(spec: NebulaSpec, quality: number): HTMLCanvasElement | null {
  const w = Math.max(64, Math.round(spec.res[0] * quality));
  const h = Math.max(48, Math.round(spec.res[1] * quality));
  const src = document.createElement("canvas");
  src.width = w;
  src.height = h;
  const sctx = src.getContext("2d");
  if (!sctx) return null;
  const img = sctx.createImageData(w, h);
  const d = img.data;
  const noise = valueNoise(spec.seed);
  const aspect = w / h;
  const [c0, c1, c2] = spec.colors;

  for (let y = 0; y < h; y++) {
    const v = y / h;
    for (let x = 0; x < w; x++) {
      const u = x / w;
      let mask = 0;
      for (const [cx, cy, rx, ry, weight] of spec.blobs) {
        const dx = (u - cx) / rx;
        const dy = (v - cy) / ry;
        mask += weight * Math.exp(-(dx * dx + dy * dy));
      }
      if (mask < 0.004) continue;
      mask = Math.min(1, mask);
      const px = u * spec.scale * aspect;
      const py = v * spec.scale;
      // Zawinięcie domeny: szum przesuwany innym szumem daje smugi i włókna zamiast okrągłych plam.
      const qx = fbm(noise, px + 1.7, py + 9.2, 4);
      const qy = fbm(noise, px + 8.3, py + 2.8, 4);
      const n = fbm(noise, px + spec.warp * qx, py + spec.warp * qy, 5);
      // Ciemne pasma pyłu przecinające obłok (jak na zdjęciach mgławic) — kontrast zamiast jednolitej mgiełki.
      const lane = smoothstep(0.52, 0.72, fbm(noise, px * 1.6 + 31.4, py * 1.6 - 12.7, 4));
      const density = mask * smoothstep(0.32, 0.8, n) * (1 - 0.55 * lane);
      if (density < 0.003) continue;
      const mix = smoothstep(0.3, 0.75, qx);
      const filament = Math.pow(smoothstep(0.55, 0.92, n), 2) * mask * 0.9 * (1 - lane);
      const i = (y * w + x) * 4;
      for (let k = 0; k < 3; k++) {
        const base = (c0[k] ?? 0) + ((c1[k] ?? 0) - (c0[k] ?? 0)) * mix;
        d[i + k] = base + ((c2[k] ?? 0) - base) * filament;
      }
      d[i + 3] = Math.min(255, (density + filament * 0.3) * spec.alpha * 255);
    }
  }
  sctx.putImageData(img, 0, 0);

  const out = document.createElement("canvas");
  out.width = w;
  out.height = h;
  const ctx = out.getContext("2d");
  if (!ctx) return null;
  ctx.filter = `blur(${Math.max(1, spec.blur * quality)}px)`;
  ctx.drawImage(src, 0, 0);
  ctx.filter = "none";
  return out;
}

// ---------------------------------------------------------------- pole gwiazd

interface Star {
  x: number;
  y: number;
  size: number;
  alpha: number;
  /** Amplituda pulsowania 0–1 (0 = stała jasność). */
  tw: number;
  freq: number;
  phase: number;
  spike: boolean;
}

interface Layer {
  kind: "dot" | "soft" | "glow" | "dust";
  speed: number;
  parallax: number;
  /** Gwiazdy pogrupowane według barwy — mniej zmian stanu kontekstu. */
  groups: Star[][];
}

const TINTS: readonly Rgb[] = [
  [255, 255, 255],
  [202, 222, 255],
  [255, 233, 208],
];
const DRIFT = { x: -0.94, y: -0.34 };
const MARGIN = 24;
/** Rozdzielczość canvasu mgławic względem ekranu (tekstury i tak są miękkie i rozmyte). */
const NEBULA_SCALE = 0.5;
/** Odstęp między odświeżeniami mgławic na ekranie startowym (ms). */
const NEBULA_GAP = 80;
const TAU = Math.PI * 2;

function makeSprite(size: number, rgb: Rgb, stops: ReadonlyArray<readonly [number, number]>): HTMLCanvasElement {
  const c = document.createElement("canvas");
  c.width = size;
  c.height = size;
  const ctx = c.getContext("2d");
  if (ctx) {
    const r = size / 2;
    const g = ctx.createRadialGradient(r, r, 0, r, r, r);
    for (const [offset, a] of stops) g.addColorStop(offset, `rgba(${rgb[0]},${rgb[1]},${rgb[2]},${a})`);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
  }
  return c;
}

function makeSpikeSprite(size: number): HTMLCanvasElement {
  const c = document.createElement("canvas");
  c.width = size;
  c.height = size;
  const ctx = c.getContext("2d");
  if (ctx) {
    const r = size / 2;
    for (const horizontal of [true, false]) {
      const g = horizontal ? ctx.createLinearGradient(0, r, size, r) : ctx.createLinearGradient(r, 0, r, size);
      g.addColorStop(0, "rgba(207,232,255,0)");
      g.addColorStop(0.5, "rgba(207,232,255,0.55)");
      g.addColorStop(1, "rgba(207,232,255,0)");
      ctx.fillStyle = g;
      if (horizontal) ctx.fillRect(0, r - 0.5, size, 1);
      else ctx.fillRect(r - 0.5, 0, 1, size);
    }
  }
  return c;
}

export interface CosmosOptions {
  /** Telefon / słabsze urządzenie: mniej gwiazd i pyłu. */
  lowPower: boolean;
  /** Reakcja na kursor (tylko precyzyjny wskaźnik i większy ekran). */
  parallax: boolean;
  /** Wąski ekran: inny układ mgławic. */
  small: boolean;
}

const MODE_SPEED: Record<CosmosMode, number> = { hero: 1, results: 0.6, subtle: 0.4 };
const MODE_PARALLAX: Record<CosmosMode, number> = { hero: 1, results: 0.35, subtle: 0 };

export class CosmosScene {
  /** Przesunięcie parallaksy warstwy mgławic (px). */
  onParallax: ((x: number, y: number) => void) | null = null;
  /** Zmiana poziomu jakości: 0 = pełna, 1 = oszczędna (mgławice zatrzymane, bez pyłu, ~20 kl./s), 2 = statyczna. */
  onQuality: ((level: number) => void) | null = null;

  private readonly ctx: CanvasRenderingContext2D | null;
  private readonly nctx: CanvasRenderingContext2D | null;
  private readonly opts: CosmosOptions;
  private layers: Layer[] = [];
  private readonly textures = new Map<string, HTMLCanvasElement>();
  private w = 0;
  private h = 0;
  private dpr = 1;
  private genArea = 0;
  private raf = 0;
  private running = false;
  private reduced = false;
  private last = 0;
  private time = 0;
  private nebulaTime = 0;
  private lastNebulaDraw = 0;
  private nebulaDirty = true;
  private mode: CosmosMode = "hero";
  private speed = 1;
  private pointer = { x: 0, y: 0 };
  private offset = { x: 0, y: 0 };
  private lastNebulaOffset = { x: 0, y: 0 };
  private holdUntil = 0;
  private quality = 0;
  private startedAt = 0;
  private prevRaf = 0;
  private gaps: number[] = [];
  private readonly dotSprites: HTMLCanvasElement[];
  private readonly glowSprites: HTMLCanvasElement[];
  private readonly dustSprite: HTMLCanvasElement;
  private readonly spikeSprite: HTMLCanvasElement;

  constructor(
    private readonly canvas: HTMLCanvasElement,
    private readonly nebulaCanvas: HTMLCanvasElement,
    opts: CosmosOptions,
  ) {
    this.ctx = canvas.getContext("2d");
    this.nctx = nebulaCanvas.getContext("2d");
    this.opts = opts;
    this.dotSprites = TINTS.map((t) => makeSprite(16, t, [[0, 1], [0.28, 0.75], [0.6, 0.12], [1, 0]]));
    this.glowSprites = TINTS.map((t) => makeSprite(64, t, [[0, 1], [0.07, 0.9], [0.18, 0.28], [0.45, 0.06], [1, 0]]));
    this.dustSprite = makeSprite(64, [125, 211, 252], [[0, 0.5], [0.5, 0.14], [1, 0]]);
    this.spikeSprite = makeSpikeSprite(64);
  }

  addNebula(id: string, texture: HTMLCanvasElement): void {
    this.textures.set(id, texture);
    this.nebulaDirty = true;
    if (!this.running) this.drawNebulae();
  }

  /**
   * Wstrzymuje rysowanie na czas interakcji (pisanie, przewijanie, kliknięcie). Ruch jest tak powolny,
   * że przerwa jest niezauważalna, a przeglądarka obsługuje wtedy wejście bez dodatkowej pracy na klatkę.
   */
  hold(ms: number): void {
    this.holdUntil = Math.max(this.holdUntil, performance.now() + ms);
  }

  setMode(mode: CosmosMode): void {
    this.mode = mode;
    if (!this.running) this.draw();
  }

  setPointer(nx: number, ny: number): void {
    if (!this.opts.parallax || this.reduced) return;
    this.pointer.x = Math.max(-1, Math.min(1, nx));
    this.pointer.y = Math.max(-1, Math.min(1, ny));
  }

  setReducedMotion(reduced: boolean): void {
    this.reduced = reduced;
    if (reduced) {
      this.stop();
      this.pointer = { x: 0, y: 0 };
      this.offset = { x: 0, y: 0 };
      this.onParallax?.(0, 0);
      this.nebulaDirty = true;
      this.draw();
    }
  }

  resize(width: number, height: number): void {
    const w = Math.max(1, Math.round(width));
    const h = Math.max(1, Math.round(height));
    const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    if (w === this.w && h === this.h && dpr === this.dpr) return;
    const area = w * h;
    if (!this.genArea || Math.abs(area - this.genArea) / this.genArea > 0.35) {
      this.generate(w, h);
    } else {
      const sx = (w + 2 * MARGIN) / (this.w + 2 * MARGIN);
      const sy = (h + 2 * MARGIN) / (this.h + 2 * MARGIN);
      for (const layer of this.layers)
        for (const group of layer.groups)
          for (const s of group) {
            s.x = (s.x + MARGIN) * sx - MARGIN;
            s.y = (s.y + MARGIN) * sy - MARGIN;
          }
    }
    this.w = w;
    this.h = h;
    this.dpr = dpr;
    this.canvas.width = Math.round(w * dpr);
    this.canvas.height = Math.round(h * dpr);
    this.nebulaCanvas.width = Math.max(1, Math.round(w * NEBULA_SCALE));
    this.nebulaCanvas.height = Math.max(1, Math.round(h * NEBULA_SCALE));
    this.nebulaDirty = true;
    this.draw();
  }

  start(): void {
    if (this.running || this.reduced || this.quality >= 2) return;
    this.running = true;
    this.last = performance.now();
    this.prevRaf = this.last;
    this.startedAt = this.last;
    this.gaps = [];
    this.raf = requestAnimationFrame(this.loop);
  }

  stop(): void {
    this.running = false;
    cancelAnimationFrame(this.raf);
  }

  destroy(): void {
    this.stop();
    this.onParallax = null;
    this.onQuality = null;
    this.layers = [];
    this.textures.clear();
  }

  private generate(w: number, h: number): void {
    this.genArea = w * h;
    const rnd = mulberry32(20261216);
    const q = this.opts.lowPower ? 0.55 : 1;
    const area = w * h;
    const W = w + 2 * MARGIN;
    const H = h + 2 * MARGIN;
    const gauss = () => (rnd() + rnd() + rnd() + rnd() - 2) / 2;

    // Rozkład nierównomierny: część gwiazd skupiona w łagodnym pasie (jak smuga Drogi Mlecznej).
    const place = (): [number, number] => {
      if (rnd() < 0.42) {
        const t = rnd();
        return [t * W - MARGIN, (0.88 - 0.74 * t) * H - MARGIN + gauss() * H * 0.13];
      }
      return [rnd() * W - MARGIN, rnd() * H - MARGIN];
    };
    const make = (
      count: number,
      cfg: { size: [number, number]; alpha: [number, number]; twShare: number; tw: number; freq: [number, number]; spikeAbove?: number },
    ): Star[][] => {
      const groups: Star[][] = TINTS.map(() => []);
      for (let i = 0; i < count; i++) {
        const [x, y] = place();
        const b = Math.pow(rnd(), 2.2);
        const tintRoll = rnd();
        const tint = tintRoll < 0.72 ? 0 : tintRoll < 0.93 ? 1 : 2;
        const alpha = cfg.alpha[0] + (cfg.alpha[1] - cfg.alpha[0]) * b;
        groups[tint]?.push({
          x,
          y: Math.min(H - MARGIN, Math.max(-MARGIN, y)),
          size: cfg.size[0] + (cfg.size[1] - cfg.size[0]) * Math.pow(rnd(), 1.6),
          alpha,
          tw: rnd() < cfg.twShare ? cfg.tw * (0.4 + 0.6 * rnd()) : 0,
          freq: cfg.freq[0] + (cfg.freq[1] - cfg.freq[0]) * rnd(),
          phase: rnd() * TAU,
          spike: cfg.spikeAbove !== undefined && alpha > cfg.spikeAbove,
        });
      }
      return groups;
    };

    this.layers = [
      // Warstwa 1: liczne, drobne, przyciemnione, najwolniejsze.
      { kind: "dot", speed: 1.6, parallax: 2, groups: make(Math.round((area / 1300) * q), { size: [0.6, 1.4], alpha: [0.18, 0.78], twShare: 0.25, tw: 0.35, freq: [0.25, 0.7] }) },
      // Warstwa 2: średnie, wyraźniejsze, delikatnie pulsują.
      { kind: "soft", speed: 3.2, parallax: 5, groups: make(Math.round((area / 8000) * q), { size: [3.4, 6], alpha: [0.42, 0.95], twShare: 0.7, tw: 0.45, freq: [0.35, 1.1] }) },
      // Warstwa 3: nieliczne jasne punkty z poświatą i bardzo słabymi promieniami dyfrakcyjnymi.
      { kind: "glow", speed: 5, parallax: 9, groups: make(Math.max(4, Math.round((area / 90000) * q)), { size: [14, 30], alpha: [0.55, 1], twShare: 0.8, tw: 0.25, freq: [0.15, 0.4], spikeAbove: 0.86 }) },
      // Kosmiczny pył: duże, prawie niewidoczne obłoczki najbliżej obserwatora.
      { kind: "dust", speed: 7, parallax: 14, groups: [make(Math.min(60, Math.round((area / 45000) * q)), { size: [18, 54], alpha: [0.03, 0.09], twShare: 0, tw: 0, freq: [0.03, 0.08] }).flat()] },
    ];
  }

  private loop = (now: number): void => {
    this.raf = requestAnimationFrame(this.loop);
    if (now < this.holdUntil) {
      this.last = now;
      this.prevRaf = now;
      this.gaps.length = 0;
      return;
    }
    this.monitor(now);
    if (!this.running) return;
    // Ekran startowy ~60 kl./s (także na monitorach 120 Hz), pozostałe widoki ~30 kl./s — ruch jest powolny.
    const minGap = this.quality >= 1 ? 49 : this.mode === "hero" ? 15 : 31;
    const gap = now - this.last;
    if (gap < minGap) return;
    const dt = Math.min(0.1, gap / 1000);
    this.last = now;
    this.step(dt);
    this.drawStars();
    // Mgławice płyną tylko na ekranie startowym i przy pełnej jakości; gdzie indziej stoją w miejscu.
    if (this.nebulaDirty || (this.mode === "hero" && this.quality === 0 && now - this.lastNebulaDraw >= NEBULA_GAP)) {
      this.lastNebulaDraw = now;
      this.drawNebulae();
    }
  };

  /**
   * Adaptacja do urządzenia: mierzy rzeczywisty czas klatki CAŁEJ strony. Gdy mediana z ~1,5 s przekracza
   * 24 ms (poniżej ~40 kl./s, np. brak akceleracji GPU), obniża jakość; nie podnosi jej w trakcie wizyty.
   */
  private monitor(now: number): void {
    const gap = now - this.prevRaf;
    this.prevRaf = now;
    if (now - this.startedAt < 3000) return; // start strony: hydratacja i tekstury mgławic
    if (gap > 300) {
      this.gaps.length = 0; // karta w tle / chwilowe zatrzymanie — pomijamy okno
      return;
    }
    this.gaps.push(gap);
    if (this.gaps.length < 90) return;
    const sorted = [...this.gaps].sort((a, b) => a - b);
    this.gaps.length = 0;
    if ((sorted[45] ?? 0) <= 24) return;
    this.quality += 1;
    this.onQuality?.(this.quality);
    if (this.quality >= 2) {
      this.stop();
      this.draw();
    }
  }

  private step(dt: number): void {
    const ease = 1 - Math.exp(-dt * 1.5);
    this.speed += (MODE_SPEED[this.mode] - this.speed) * ease;
    this.time += dt * this.speed;
    if (this.mode === "hero" && this.quality === 0) this.nebulaTime += dt;
    const W = this.w + 2 * MARGIN;
    const H = this.h + 2 * MARGIN;
    for (const layer of this.layers) {
      const vx = DRIFT.x * layer.speed * this.speed * dt;
      const vy = DRIFT.y * layer.speed * this.speed * dt;
      for (const group of layer.groups)
        for (const s of group) {
          s.x += vx;
          s.y += vy;
          if (s.x < -MARGIN) s.x += W;
          else if (s.x > this.w + MARGIN) s.x -= W;
          if (s.y < -MARGIN) s.y += H;
          else if (s.y > this.h + MARGIN) s.y -= H;
        }
    }
    const strength = this.opts.parallax ? MODE_PARALLAX[this.mode] : 0;
    const pe = 1 - Math.exp(-dt * 1.6);
    this.offset.x += (this.pointer.x * strength - this.offset.x) * pe;
    this.offset.y += (this.pointer.y * strength - this.offset.y) * pe;
    // Warstwa mgławic przesuwana transformacją CSS (kompozytor) — bez przerysowania canvasu.
    const nx = this.offset.x * 6;
    const ny = this.offset.y * 4;
    if (Math.abs(nx - this.lastNebulaOffset.x) > 0.05 || Math.abs(ny - this.lastNebulaOffset.y) > 0.05) {
      this.lastNebulaOffset = { x: nx, y: ny };
      this.onParallax?.(nx, ny);
    }
  }

  private draw(): void {
    this.drawStars();
    this.drawNebulae();
  }

  /** Składa wszystkie mgławice na jednym canvasie; ruch = suma sinusoid o niewspółmiernych okresach (bez pętli). */
  private drawNebulae(): void {
    const ctx = this.nctx;
    if (!ctx || !this.w) return;
    this.nebulaDirty = false;
    const cw = this.nebulaCanvas.width;
    const ch = this.nebulaCanvas.height;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, cw, ch);
    // Obszar mgławic: ekran powiększony o 6% z każdej strony.
    const ax = -0.06 * cw;
    const ay = -0.06 * ch;
    const aw = 1.12 * cw;
    const ah = 1.12 * ch;
    const t = this.nebulaTime;
    NEBULAE.forEach((spec, i) => {
      const tex = this.textures.get(spec.id);
      if (!tex) return;
      const [bl, bt, bw, bh] = this.opts.small ? spec.boxSmall : spec.box;
      const lw = bw * aw;
      const lh = bh * ah;
      const m = spec.motion;
      const ph = i * 1.7;
      const P = m.period;
      const dx = m.ax * lw * (0.6 * Math.sin((t * TAU) / P + ph) + 0.4 * Math.sin((t * TAU) / (P * 0.63) + 2 * ph));
      const dy = m.ay * lh * (0.6 * Math.sin((t * TAU) / (P * 1.17) + 1.3 * ph) + 0.4 * Math.sin((t * TAU) / (P * 0.71) + ph));
      const scale = 1 + m.scale * (0.5 + 0.5 * Math.sin((t * TAU) / (P * 0.89) + ph));
      const rot = ((m.rotate * Math.PI) / 180) * Math.sin((t * TAU) / (P * 1.31) + ph);
      const alpha = 1 - m.fade * (0.5 + 0.5 * Math.sin((t * TAU) / (P * 0.77) + 0.5 * ph));
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.globalAlpha = alpha;
      ctx.translate(ax + bl * aw + lw / 2 + dx, ay + bt * ah + lh / 2 + dy);
      ctx.rotate(rot);
      ctx.scale(scale, scale);
      ctx.drawImage(tex, -lw / 2, -lh / 2, lw, lh);
    });
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1;
  }

  private drawStars(): void {
    const ctx = this.ctx;
    if (!ctx || !this.w) return;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.clearRect(0, 0, this.w, this.h);
    const t = this.time;
    const W = this.w + 2 * MARGIN;
    const H = this.h + 2 * MARGIN;
    const wrap = (v: number, max: number, span: number) => (v < -MARGIN ? v + span : v > max + MARGIN ? v - span : v);

    for (const layer of this.layers) {
      if (layer.kind === "dust" && this.quality >= 1) continue;
      const ox = this.offset.x * layer.parallax;
      const oy = this.offset.y * layer.parallax;
      layer.groups.forEach((group, tint) => {
        if (layer.kind === "dot") ctx.fillStyle = `rgb(${(TINTS[tint] ?? [255, 255, 255]).join(",")})`;
        const sprite = layer.kind === "dust" ? this.dustSprite : layer.kind === "glow" ? this.glowSprites[tint] : this.dotSprites[tint];
        for (const s of group) {
          const a = s.tw ? s.alpha * (1 - s.tw * (0.5 + 0.5 * Math.sin(t * s.freq + s.phase))) : s.alpha;
          if (a < 0.01) continue;
          let x = wrap(s.x + ox, this.w, W);
          const y = wrap(s.y + oy, this.h, H);
          ctx.globalAlpha = a;
          if (layer.kind === "dot") {
            ctx.fillRect(x - s.size / 2, y - s.size / 2, s.size, s.size);
            continue;
          }
          if (layer.kind === "dust") x += Math.sin(t * s.freq * 6 + s.phase) * 10;
          if (sprite) ctx.drawImage(sprite, x - s.size / 2, y - s.size / 2, s.size, s.size);
          if (s.spike) {
            ctx.globalAlpha = a * 0.5;
            const len = s.size * 2.4;
            ctx.drawImage(this.spikeSprite, x - len / 2, y - len / 2, len, len);
          }
        }
      });
    }
    ctx.globalAlpha = 1;
  }
}
