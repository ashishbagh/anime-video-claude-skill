/* Painted-keyframe scenes (markup written by painted_scenes.py).
   Each .pt-cam is one shot: a painted keyframe, optionally covered by its animated clip (<video class="clip">),
   with a slow camera move and a 1.2 s cross-fade into the next shot. On top, all optional and per scene:
   code-drawn rain (two layers + splashes), drifting mist, flickering lamp glows, lightning, and any other
   SG.fx atmosphere layer (petals, snow, fireflies, stars, hearts, notes). Nothing is on unless asked for.

   const draw = PT.scene("s2", sc, tl, { rain: 0..1 | (t) => 0..1, mist: 0..1, flash: [songSec...], splashY: px,
                                         fx: { petals: {n: 40}, fireflies: {n: 24}, snow: {n: 200}, ... } });
   SG.drive(tl, sc, (t) => draw(t)); */
(function () {
  const $ = (id) => document.getElementById(id);
  const PT = {};

  PT.scene = function (p, sc, tl, o) {
    o = o || {};
    const cams = Array.from($(p + "-paint").querySelectorAll(".pt-cam"));
    const glows = [];
    cams.forEach((el, i) => {
      const a = +el.dataset.from, b = +el.dataset.to;
      const c = JSON.parse(el.dataset.cam);
      tl.fromTo(el, { scale: c[0][0], xPercent: c[0][1], yPercent: c[0][2] },
        { scale: c[1][0], xPercent: c[1][1], yPercent: c[1][2], duration: Math.max(1, b - a), ease: "sine.inOut" }, a);
      if (i > 0) tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: 1.2, ease: "sine.inOut" }, a);
      const box = el.querySelector(".pt-glows");
      JSON.parse(el.dataset.glow || "[]").forEach((g, k) => {
        const d = document.createElement("div");
        d.className = "pt-glow";
        d.style.cssText = `left:${g.x}%;top:${g.y}%;width:${g.r}px;height:${g.r}px;`;
        box.appendChild(d);
        glows.push({ d, ph: k * 1.7 + i });
      });
    });

    const rainAmt = o.rain == null ? () => 0 : (typeof o.rain === "function" ? o.rain : () => o.rain);
    const back = SG.fx($(p + "-rainB"), { rain: { n: 600, amount: rainAmt, angle: 0.12 } });
    const fl = { rain: { n: 140, amount: rainAmt, angle: 0.16 },
      splash: { y: o.splashY == null ? 1010 : o.splashY, n: 60, depth: 70, amount: rainAmt } };
    if (o.flash) fl.flash = o.flash;
    Object.assign(fl, o.fx || {});
    $(p + "-mist").style.opacity = o.mist == null ? 0 : o.mist;
    const front = SG.fx($(p + "-rainF"), fl);
    tl.fromTo("#" + p + "-mist", { xPercent: -8 }, { xPercent: 8, duration: sc.T, ease: "none" }, 0);

    return (t) => {
      back(t); front(t);
      const e = SG.energy(t), b = SG.beat(t);
      glows.forEach(({ d, ph }) => {
        d.style.opacity = (0.8 + 0.1 * Math.sin(t * 7.3 + ph) * Math.sin(t * 2.9 + ph) + 0.14 * b * e).toFixed(3);
      });
    };
  };

  window.PT = PT;
})();
