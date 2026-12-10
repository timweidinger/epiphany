// Init-script instrumentation: subtitle events, audio starts, output level, frame gaps, errors. Read with window.__qa.
(() => {
  const qa = window.__qa = { t0: performance.now(), subs: [], audio: [], gaps: [], errs: [], rms: [], keysDown: [] };
  const now = () => Math.round(performance.now() - qa.t0);
  window.addEventListener("error", e => qa.errs.push([now(), String(e.message).slice(0, 200)]));
  window.addEventListener("unhandledrejection", e => qa.errs.push([now(), "rej " + String(e.reason).slice(0, 200)]));
  let last = performance.now(); const f = t => { if (t - last > 120) qa.gaps.push([Math.round(last - qa.t0), Math.round(t - last)]); last = t; requestAnimationFrame(f); }; requestAnimationFrame(f);
  // subtitles
  document.addEventListener("DOMContentLoaded", () => { const bar = document.getElementById("subtitleBar"); if (!bar) return; let shown = false, txt = "";
    const chk = () => { const vis = !bar.classList.contains("hidden"); const t = (document.getElementById("subSpeaker").textContent + ": " + document.getElementById("subText").textContent); if (vis && (!shown || t !== txt)) { qa.subs.push([now(), "show", t.slice(0, 70)]); } else if (!vis && shown) { qa.subs.push([now(), "hide", txt.slice(0, 30)]); } shown = vis; txt = t; };
    new MutationObserver(chk).observe(bar, { attributes: true, subtree: true, childList: true, characterData: true }); });
  // audio: log every buffer source start with duration and gain path; tap destination
  const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
  const origStart = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function (...a) { try { qa.audio.push([now(), "buf", this.buffer ? +this.buffer.duration.toFixed(2) : 0, this.loop ? "loop" : "", this.__name || ""]); } catch (e) {} return origStart.apply(this, a); };
  const origOscStart = OscillatorNode.prototype.start; let oscN = 0;
  OscillatorNode.prototype.start = function (...a) { oscN++; qa.oscCount = oscN; return origOscStart.apply(this, a); };
  const origConnect = AudioNode.prototype.connect; const taps = new WeakMap(); let ctxN = 0;
  AudioNode.prototype.connect = function (dest, ...rest) { try { if (dest instanceof AudioDestinationNode) { const ctx = dest.context; let an = taps.get(ctx); if (!an) { an = ctx.createAnalyser(); an.fftSize = 2048; taps.set(ctx, an); const cid = ++ctxN; qa.ctxState = () => ctx.state; const buf = new Float32Array(an.fftSize); setInterval(() => { an.getFloatTimeDomainData(buf); let s = 0, pk = 0; for (let i = 0; i < buf.length; i++) { s += buf[i] * buf[i]; pk = Math.max(pk, Math.abs(buf[i])); } const db = 10 * Math.log10(s / buf.length + 1e-12); qa.rms.push([now(), Math.round(db), +pk.toFixed(2), cid]); if (qa.rms.length > 6000) qa.rms.shift(); }, 250); } origConnect.call(this, an); } } catch (e) {} return origConnect.call(this, dest, ...rest); };
})();
