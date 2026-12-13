/* Runtime helpers for song-video scenes (classic script, loaded once by index.html, after song-data.js).
   Everything is a pure function of time – no Math.random / Date.now / timers (HyperFrames seeks frames).
   Song time = seconds into the ORIGINAL song; every scene gets S0 = song time at its local t = 0 and
   T = its length, so the same scene code works in the full video and in a Reel excerpt. */
(function () {
  const SG = {};
  const SONG = () => window.SONG || { lines: [], bpm: 100, beat0: 0, energy10: [], vocal10: [] };

  const dim = (k, d) => { const r = document.querySelector('[data-composition-id="main"]'); return +(r && r.dataset[k]) || d; };
  Object.defineProperty(SG, "W", { get: () => dim("width", 1920) });
  Object.defineProperty(SG, "H", { get: () => dim("height", 1080) });
  Object.defineProperty(SG, "portrait", { get: () => SG.H > SG.W });
  SG.pv = (land, port) => (SG.portrait ? port : land);

  SG.clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  SG.smooth = (x) => { x = SG.clamp(x); return x * x * (3 - 2 * x); };
  SG.prog = (t, start, dur) => (dur > 0 ? SG.smooth((t - start) / dur) : t >= start ? 1 : 0);
  SG.lerp = (a, b, k) => a + (b - a) * k;
  /** Deterministic PRNG (mulberry32): const r = SG.rng(7); r() -> [0,1). */
  SG.rng = function (seed) {
    let a = seed >>> 0;
    return function () { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  };

  /* ---------- song data ---------- */
  const sample = (arr, t) => {
    if (!arr || !arr.length) return 0;
    const x = SG.clamp(t * 10, 0, arr.length - 1), i = Math.floor(x), f = x - i;
    return arr[i] * (1 - f) + (arr[Math.min(i + 1, arr.length - 1)] || 0) * f;
  };
  SG.energy = (t) => sample(SONG().energy10, t);                 // 0..1 loudness
  SG.vocal = (t) => sample(SONG().vocal10, t);                   // 0..1 someone is singing
  SG.period = () => 60 / (SONG().bpm || 100);
  SG.phase = (t) => { const p = SG.period(); return (((t - SONG().beat0) % p) + p) % p / p; };
  SG.beat = (t, sharp = 6) => Math.exp(-SG.phase(t) * sharp);    // 1 on each beat, decays
  SG.line = (id) => SONG().lines.find((l) => l.id === id);
  SG.lineAt = (t) => SONG().lines.find((l) => t >= l.t0 && t <= l.t1 + 0.15) || null;

  /** Scene context. const sc = SG.scene(window.__hyperframes.getVariables());  (call getVariables in the
      scene's own script – HyperFrames scopes it to the calling composition, so the library cannot).
      sc.at(songSec) -> local sec; sc.line("L6", 0.5) -> local sec halfway through line L6;
      sc.lines = lines sung in this scene. */
  SG.scene = function (v) {
    if (!v || v.T == null) throw new Error("SG.scene(vars): pass window.__hyperframes.getVariables() from the scene script");
    const T = v.T, S0 = v.S0 || 0;
    const at = (x) => SG.clamp(x - S0, 0, Math.max(0, T - 0.02));
    const lines = SONG().lines.filter((l) => l.t0 != null && l.t1 > S0 && l.t0 < S0 + T);
    return { T, S0, at, lines, song: SONG(),
      line: (id, frac = 0) => { const l = SG.line(id); return l ? at(l.t0 + frac * (l.t1 - l.t0)) : 0; } };
  };

  /** Call draw(songTime, localTime) on every frame (canvas FX, puppets). */
  SG.drive = function (tl, sc, draw) {
    const p = { t: 0 };
    tl.fromTo(p, { t: 0 }, { t: sc.T, duration: sc.T, ease: "none", onUpdate: () => draw(sc.S0 + p.t, p.t) }, 0);
    draw(sc.S0, 0);
  };

  /* ---------- karaoke ---------- */
  /** Build and time the lyric lines of this scene inside `sel` (a .sg-lyrics div). Each word fills in
      when it is sung. opts.lines: override which lines (ids). */
  SG.karaoke = function (tl, sc, sel, opts = {}) {
    const box = document.querySelector(sel);
    if (!box) return;
    const all = SONG().lines;
    const lines = opts.lines ? opts.lines.map(SG.line) : sc.lines;
    lines.forEach((l) => {
      const div = document.createElement("div");
      div.className = "sg-line";
      div.id = `${box.id}-${l.id}`;
      const words = l.words && l.words.length ? l.words : [{ w: l.text, t0: l.t0, t1: l.t1 }];
      words.forEach((w, k) => {
        const s = document.createElement("span"); s.className = "sg-w"; s.id = `${div.id}-w${k}`;
        s.textContent = w.w;
        const f = document.createElement("span"); f.className = "sg-f"; f.textContent = w.w; s.appendChild(f);
        div.appendChild(s); div.appendChild(document.createTextNode(" "));
      });
      box.appendChild(div);
      const chars = l.text.length, fit = SG.portrait ? 26 : 44;   // long lines shrink to stay on one row
      if (chars > fit) div.style.fontSize = `${Math.round(parseFloat(getComputedStyle(div).fontSize) * Math.max(0.62, fit / chars))}px`;
      const idx = all.indexOf(l), next = all[idx + 1];
      const inAt = sc.at(l.t0 - 0.45);
      let outAt = l.t1 + 0.7;
      if (next && next.t0 != null) outAt = Math.min(outAt, next.t0 - 0.3);
      outAt = sc.at(Math.max(outAt, l.t1 - 0.1));
      tl.fromTo(div, { opacity: 0, y: 34 }, { opacity: 1, y: 0, duration: 0.35, ease: "power2.out" }, inAt);
      if (outAt < sc.T - 0.3) tl.to(div, { opacity: 0, y: -26, duration: 0.3, ease: "power1.in" }, outAt);
      words.forEach((w, k) => {
        tl.fromTo(`#${div.id}-w${k} .sg-f`, { width: "0%" },
          { width: "100%", duration: Math.max(0.08, w.t1 - w.t0), ease: "none" }, sc.at(w.t0));
      });
    });
  };

  /** Title card (intro): ids <p>-t-title / -t-sub / -t-small inside .sg-title; out = local sec to leave. */
  SG.titleCard = function (tl, p, at, out) {
    tl.fromTo(`#${p}-t-title`, { opacity: 0, y: 40, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: 1.1, ease: "power3.out" }, at);
    tl.fromTo(`#${p}-t-sub`, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.8, ease: "power2.out" }, at + 0.7);
    tl.fromTo(`#${p}-t-small`, { opacity: 0 }, { opacity: 1, duration: 0.8 }, at + 1.2);
    if (out != null) tl.to([`#${p}-t-title`, `#${p}-t-sub`, `#${p}-t-small`], { opacity: 0, y: -30, duration: 0.6, ease: "power2.in" }, out);
  };

  /* ---------- canvas FX ---------- */
  /** const fx = SG.fx(canvas, { rain: {n: 420}, splash: {y: 900}, stars: {n: 120}, fireflies: {n: 24},
      hearts: {n: 14}, notes: {n: 10}, petals: {n: 30}, snow: {n: 200}, flash: [songSec, ...] });
      then fx(t) inside SG.drive. Every layer takes {color, alpha, seed}; amounts can be functions of t
      (e.g. rain: {n: 500, amount: (t) => SG.prog(t, 30, 4)} fades rain in from 0:30). */
  SG.fx = function (canvas, layers) {
    const W = SG.W, H = SG.H;
    canvas.width = W; canvas.height = H;
    const g = canvas.getContext("2d");
    const amt = (L, t) => (L.amount == null ? 1 : typeof L.amount === "function" ? SG.clamp(L.amount(t)) : L.amount);
    const pre = {};
    const seeds = (name, n, seed, k) => {
      const key = name + n + seed;
      if (!pre[key]) { const r = SG.rng(seed); pre[key] = Array.from({ length: n }, () => Array.from({ length: k }, r)); }
      return pre[key];
    };
    return function (t) {
      g.clearRect(0, 0, W, H);
      const L = layers;
      if (L.stars) {
        const s = L.stars, a = amt(s, t);
        seeds("st", s.n || 120, s.seed || 3, 4).forEach(([x, y, z, ph]) => {
          const tw = 0.55 + 0.45 * Math.sin(t * (1.5 + z * 2) + ph * 6.28);
          g.globalAlpha = a * tw * (s.alpha || 0.9); g.fillStyle = s.color || "#fff";
          g.beginPath(); g.arc(x * W, y * H * (s.top || 0.6), 0.8 + z * 2.2, 0, 6.283); g.fill();
        });
      }
      if (L.fireflies) {
        const s = L.fireflies, a = amt(s, t);
        seeds("ff", s.n || 24, s.seed || 5, 5).forEach(([x, y, z, ph, sp]) => {
          const px = (x + 0.05 * Math.sin(t * (0.3 + sp) + ph * 9)) * W, py = (0.45 + y * 0.5 + 0.04 * Math.cos(t * (0.4 + z) + ph * 7)) * H;
          const tw = 0.5 + 0.5 * Math.sin(t * 2.2 + ph * 20);
          const gr = g.createRadialGradient(px, py, 0, px, py, 18);
          gr.addColorStop(0, s.color || "rgba(255,240,150,1)"); gr.addColorStop(1, "rgba(255,240,150,0)");
          g.globalAlpha = a * tw; g.fillStyle = gr; g.beginPath(); g.arc(px, py, 18, 0, 6.283); g.fill();
        });
      }
      const floaters = (name, s, glyph, rise) => {
        const a = amt(s, t);
        seeds(name, s.n || 12, s.seed || 9, 5).forEach(([x, y, z, ph, sp]) => {
          const speed = (s.speed || 60) * (0.6 + sp);
          const yy = rise ? H + 60 - ((y * H * 1.3 + t * speed) % (H * 1.3)) : ((y * H * 1.3 + t * speed) % (H * 1.3)) - 60;
          const xx = x * W + 30 * Math.sin(t * 0.8 + ph * 6);
          g.save(); g.translate(xx, yy); g.rotate(0.4 * Math.sin(t + ph * 5));
          g.globalAlpha = a * (s.alpha || 0.85) * (0.5 + 0.5 * z);
          g.fillStyle = s.color || "#ff7aa8"; g.font = `${Math.round((s.size || 46) * (0.6 + z * 0.6))}px "Noto Color Emoji", "DejaVu Sans", sans-serif`;
          g.textAlign = "center"; g.fillText(typeof glyph === "function" ? glyph(ph) : glyph, 0, 0); g.restore();
        });
      };
      if (L.hearts) floaters("he", L.hearts, L.hearts.glyph || "♥", true);
      if (L.notes) floaters("no", L.notes, (ph) => (ph < 0.5 ? "♪" : "♫"), true);
      if (L.petals) {
        const s = L.petals, a = amt(s, t);
        seeds("pe", s.n || 30, s.seed || 11, 5).forEach(([x, y, z, ph, sp]) => {
          const yy = ((y * H * 1.2 + t * (50 + sp * 60)) % (H * 1.2)) - 40, xx = (x * W + t * 25 + 60 * Math.sin(t * 0.9 + ph * 6)) % W;
          g.save(); g.translate(xx, yy); g.rotate(t * (0.6 + z) + ph * 6); g.scale(1, 0.55 + 0.45 * Math.sin(t * 2 + ph * 9));
          g.globalAlpha = a * 0.85; g.fillStyle = s.color || "#ff9ec2";
          g.beginPath(); g.ellipse(0, 0, 9 + z * 8, 5 + z * 4, 0, 0, 6.283); g.fill(); g.restore();
        });
      }
      if (L.snow) {
        const s = L.snow, a = amt(s, t);
        seeds("sn", s.n || 200, s.seed || 13, 4).forEach(([x, y, z, ph]) => {
          const yy = ((y * H + t * (40 + z * 70)) % H), xx = x * W + 20 * Math.sin(t * 0.7 + ph * 6);
          g.globalAlpha = a * (0.4 + z * 0.6); g.fillStyle = s.color || "#fff";
          g.beginPath(); g.arc(xx, yy, 1.5 + z * 3, 0, 6.283); g.fill();
        });
      }
      if (L.rain) {
        const s = L.rain, a = amt(s, t), ang = s.angle == null ? 0.18 : s.angle;
        const n = Math.round((s.n || 420) * a);
        g.strokeStyle = s.color || "rgba(190,215,255,1)"; g.lineCap = "round";
        seeds("ra", s.n || 420, s.seed || 17, 4).slice(0, n).forEach(([x, y, z, ph]) => {
          const sp = (s.speed || 1500) * (0.6 + z * 0.6), len = (s.len || 46) * (0.5 + z);
          const travel = H + 200;
          const yy = ((y * travel + t * sp) % travel) - 100;
          const xx = ((x * (W + 400) - 200 + yy * Math.tan(ang)) % (W + 400));
          g.globalAlpha = (s.alpha || 0.45) * (0.35 + z * 0.65); g.lineWidth = 1 + z * 1.6;
          g.beginPath(); g.moveTo(xx, yy); g.lineTo(xx - len * Math.sin(ang), yy - len * Math.cos(ang)); g.stroke();
        });
      }
      if (L.splash) {
        const s = L.splash, a = amt(s, t), gy = s.y == null ? H * 0.86 : s.y;
        g.strokeStyle = s.color || "rgba(200,225,255,1)"; g.lineWidth = 1.6;
        seeds("sp", s.n || 40, s.seed || 19, 4).forEach(([x, y, z, ph]) => {
          const per = 0.7 + z * 0.8, k = ((t + ph * per) % per) / per;
          g.globalAlpha = a * (1 - k) * 0.7;
          g.beginPath(); g.ellipse(x * W, gy + y * (s.depth || 120), 4 + k * (20 + z * 16), 1.5 + k * (5 + z * 4), 0, 0, 6.283); g.stroke();
        });
      }
      if (L.flash) {
        let f = 0;
        L.flash.forEach((ft) => { const d = t - ft; if (d >= 0 && d < 0.6) f = Math.max(f, (d < 0.08 ? 1 : 0.6 * Math.exp(-(d - 0.08) * 7))); });
        if (f > 0) { g.globalAlpha = f * 0.85; g.fillStyle = "#e6efff"; g.fillRect(0, 0, W, H); }
      }
      g.globalAlpha = 1;
    };
  };

  /* ---------- cartoon characters ---------- */
  /** SVG markup for a flat cartoon person, feet at (0,0), ~420 units tall; place the returned <svg> with
      CSS (left/top/height). opts: { skin, hair: "short"|"long"|"bun"|"puff", hairColor, top, bottom,
      dress: "pants"|"saree"|"skirt"|"kurta", accent, umbrella: color|null (held in the right hand: pass arms: () => [l, 170] to SG.puppet), bindi, flip }.
      Animatable groups (ids): <id>-body, <id>-head, <id>-eyes, <id>-mouth, <id>-armL, <id>-armR, <id>-umb. */
  SG.character = function (id, o = {}) {
    const skin = o.skin || "#f2c29b", hc = o.hairColor || "#2b1a14", top = o.top || "#e2546f", bot = o.bottom || "#2f3b6b";
    const acc = o.accent || "#ffd36e", dress = o.dress || "pants", hair = o.hair || "short";
    const legs = dress === "pants"
      ? `<rect x="-38" y="-175" width="32" height="170" rx="14" fill="${bot}"/><rect x="6" y="-175" width="32" height="170" rx="14" fill="${bot}"/>
         <ellipse cx="-24" cy="-4" rx="24" ry="10" fill="#1c1c24"/><ellipse cx="24" cy="-4" rx="24" ry="10" fill="#1c1c24"/>`
      : dress === "kurta"
      ? `<rect x="-34" y="-120" width="28" height="116" rx="12" fill="${bot}"/><rect x="6" y="-120" width="28" height="116" rx="12" fill="${bot}"/>
         <path d="M-60 -260 Q0 -272 60 -260 L70 -95 Q0 -84 -70 -95 Z" fill="${top}"/>
         <ellipse cx="-22" cy="-4" rx="22" ry="9" fill="#3a2418"/><ellipse cx="22" cy="-4" rx="22" ry="9" fill="#3a2418"/>`
      : dress === "skirt"
      ? `<rect x="-28" y="-90" width="20" height="86" rx="9" fill="${skin}"/><rect x="8" y="-90" width="20" height="86" rx="9" fill="${skin}"/>
         <path d="M-46 -190 L46 -190 L82 -78 Q0 -66 -82 -78 Z" fill="${bot}"/>
         <ellipse cx="-18" cy="-4" rx="20" ry="8" fill="#5a1f33"/><ellipse cx="18" cy="-4" rx="20" ry="8" fill="#5a1f33"/>`
      : `<path d="M-50 -195 L50 -195 L74 -8 Q0 4 -74 -8 Z" fill="${bot}"/>
         <path d="M-74 -8 Q0 4 74 -8 L72 -26 Q0 -14 -72 -26 Z" fill="${acc}"/>
         <path d="M38 -262 Q66 -200 52 -120 L30 -120 Q42 -200 18 -258 Z" fill="${bot}" opacity="0.9"/>`;
    const hairBack = hair === "long" ? `<path d="M-64 -350 Q-74 -250 -56 -205 L56 -205 Q74 -250 64 -350 Z" fill="${hc}"/>` : "";
    const hairTop = {
      short: `<path d="M-60 -345 Q-62 -408 0 -410 Q62 -408 60 -345 Q40 -378 0 -376 Q-30 -376 -60 -345 Z" fill="${hc}"/>`,
      long: `<path d="M-62 -335 Q-66 -410 0 -412 Q66 -410 62 -335 Q30 -385 -10 -372 Q-40 -366 -62 -335 Z" fill="${hc}"/>`,
      bun: `<circle cx="0" cy="-414" r="26" fill="${hc}"/><path d="M-62 -335 Q-66 -406 0 -408 Q66 -406 62 -335 Q30 -380 0 -376 Q-36 -376 -62 -335 Z" fill="${hc}"/>`,
      puff: `<path d="M-64 -340 Q-80 -420 -10 -418 Q20 -440 50 -410 Q78 -390 62 -340 Q30 -386 -4 -374 Q-40 -380 -64 -340 Z" fill="${hc}"/>`,
    }[hair];
    const bindi = o.bindi ? `<circle cx="0" cy="-366" r="4" fill="#d6234a"/>` : "";
    const umb = o.umbrella
      ? `<g id="${id}-umb" transform="translate(32 -30)"><path d="M40 -330 L40 -560" stroke="#3a2a22" stroke-width="6"/>
         <path d="M-130 -540 Q40 -700 210 -540 Q168 -560 125 -540 Q82 -560 40 -540 Q-3 -560 -45 -540 Q-88 -560 -130 -540 Z" fill="${o.umbrella}"/>
         <path d="M40 -652 L40 -545 M-45 -540 Q0 -640 40 -652 Q80 -640 125 -540" stroke="rgba(0,0,0,0.18)" stroke-width="4" fill="none"/></g>` : "";
    const arm = (side) => {
      const x = side === "L" ? -58 : 58;
      return `<g id="${id}-arm${side}" transform="translate(${x} -255)"><rect x="-13" y="0" width="26" height="118" rx="13" fill="${dress === "saree" || dress === "skirt" ? skin : top}"/>
              <circle cx="0" cy="118" r="15" fill="${skin}"/></g>`;
    };
    return `<svg class="sg-svg" id="${id}" viewBox="-220 -720 440 730" ${o.flip ? 'style="transform:scaleX(-1)"' : ""}>
      <ellipse cx="0" cy="0" rx="90" ry="14" fill="rgba(0,0,0,0.28)"/>
      <g id="${id}-body">
        ${umb}
        ${hairBack}
        ${legs}
        ${arm("L")}
        <path d="M-58 -265 Q0 -282 58 -265 L50 -170 Q0 -160 -50 -170 Z" fill="${top}"/>
        <rect x="-14" y="-290" width="28" height="30" fill="${skin}"/>
        ${arm("R")}
        <g id="${id}-head">
          <circle cx="0" cy="-342" r="60" fill="${skin}"/>
          ${hairTop}${bindi}
          <g id="${id}-eyes"><ellipse cx="-21" cy="-342" rx="7" ry="9" fill="#24181a"/><ellipse cx="21" cy="-342" rx="7" ry="9" fill="#24181a"/>
            <circle cx="-18" cy="-345" r="2.4" fill="#fff"/><circle cx="24" cy="-345" r="2.4" fill="#fff"/></g>
          <circle cx="-36" cy="-318" r="9" fill="#ff8a9a" opacity="0.55"/><circle cx="36" cy="-318" r="9" fill="#ff8a9a" opacity="0.55"/>
          <path d="M-12 -312 Q0 -304 12 -312" stroke="#6b2a2a" stroke-width="4" fill="none" stroke-linecap="round"/>
          <ellipse id="${id}-mouth" cx="0" cy="-308" rx="9" ry="0.1" fill="#6b2a2a"/>
        </g>
      </g></svg>`;
  };

  /** Animate a character from song time. opts: { sings: [lineIds] | true | false, sway: deg, bob: px,
      arms: (t) => [leftDeg, rightDeg] (0 = hanging; + swings forward/out), head: (t) => deg, seed }.
      Returns update(t) – call it inside SG.drive. */
  SG.puppet = function (id, o = {}) {
    const $ = (s) => document.getElementById(`${id}-${s}`);
    const body = $("body"), head = $("head"), eyes = $("eyes"), mouth = $("mouth"), aL = $("armL"), aR = $("armR");
    const seed = o.seed || id.length * 0.37;
    const sings = o.sings == null ? false : o.sings;
    return function (t) {
      const ph = SG.phase(t), swing = Math.sin((t - (SONG().beat0 || 0)) / SG.period() * Math.PI);  // one sway per 2 beats
      const sway = (o.sway == null ? 3 : o.sway) * swing, bob = (o.bob == null ? 4 : o.bob) * SG.beat(t, 5);
      body && body.setAttribute("transform", `translate(0 ${bob.toFixed(2)}) rotate(${sway.toFixed(2)} 0 0)`);
      const hd = (o.head ? o.head(t) : 0) + 2.5 * Math.sin(t * 0.9 + seed);
      head && head.setAttribute("transform", `rotate(${hd.toFixed(2)} 0 -290)`);
      const bl = ((t + seed * 3.1) % 3.7) < 0.12 ? 0.12 : 1;
      eyes && eyes.setAttribute("transform", `translate(0 -342) scale(1 ${bl}) translate(0 342)`);
      const [l, r] = o.arms ? o.arms(t) : [6 + 4 * swing, -6 + 4 * swing];
      aL && aL.setAttribute("transform", `translate(-58 -255) rotate(${l})`);
      aR && aR.setAttribute("transform", `translate(58 -255) rotate(${-r})`);
      let open = 0;
      const cur = SG.lineAt(t);
      if (cur && (sings === true || (Array.isArray(sings) && sings.includes(cur.id))))
        open = SG.vocal(t) * (0.35 + 0.65 * Math.abs(Math.sin(t * 10.5 + seed))) * (0.5 + 0.5 * SG.energy(t));
      mouth && mouth.setAttribute("ry", (0.1 + open * 11).toFixed(2));
    };
  };

  /** Tiny DOM helpers for timeline-driven props (SVG/CSS): set an attribute every frame. */
  SG.attr = (el, k, v) => { if (typeof el === "string") el = document.querySelector(el); el && el.setAttribute(k, v); };

  window.SG = SG;
})();
