/*
 * Wayfinding for Act 1's walking scenes (Tim: "Need it to be more obvious on how to get to places.").
 * The current destination gets a restrained 1995 warm amber-brass rim/perimeter highlight with a slow pulse
 * (the tint stays ultra-subtle so doors, vehicles, brackets, and stations keep their real film materials).
 * The micro-marker chevron floats above the destination pointing down, gently bobbing, or sits at the screen edge
 * pointing toward it while off screen. A line under the task word names the place. After 20 s without progress the
 * step's hint shows once, as text. Once the player is within a few meters and looking at it, the outline fades.
 * The runtimes say where to go: act1_prologue.js and act1_discovery.js each return wayTarget() as
 * { key, obj (an object or a list of them), place, hint, rim (optional: a RegExp on material names; only those
 * meshes get the rim and tint) } or null.
 */
(function () {
  "use strict";
  const COLOR = 0xdca852; // refined 1995 film-look warm amber-brass micro-marker tone
  const MARKER_SVG =
    '<svg viewBox="0 0 48 48" width="42" height="42" style="display:block">' +
    '<path d="M13 18.5 L35 24 L13 29.5 L18.5 24 Z" fill="#dfb364" fill-opacity="0.92" stroke="#1a130b" stroke-width="1.8" stroke-linejoin="round"/>' +
    '<circle cx="13" cy="24" r="2.2" fill="#f2d99e" stroke="#1a130b" stroke-width="1.2"/>' +
    "</svg>";
  const XRAY_M = 30, NEAR_M = 3.5, ARRIVE_M = 2.0, LOOK_COS = Math.cos(0.35), HINT_SEC = 20, PROGRESS_M = 1.5;

  // Pure. Selects the visible wayfinding anchor: direct target when unobstructed, else the furthest unobstructed
  // doorway/corridor threshold waypoint along the route, else marks the anchor occluded so the 2D chevron never
  // bleeds through solid walls onto unrelated signs or closed locker doors.
  function pickAnchor(camPos, targetPos, waypoints, isOccludedFn) {
    if (typeof isOccludedFn !== "function") {
      return { pos: targetPos, occluded: false, viaWaypoint: false };
    }
    if (!isOccludedFn(camPos, targetPos)) {
      return { pos: targetPos, occluded: false, viaWaypoint: false };
    }
    if (Array.isArray(waypoints) && waypoints.length > 0) {
      for (let i = waypoints.length - 1; i >= 0; i--) {
        const wp = waypoints[i];
        if (!wp) continue;
        if (!isOccludedFn(camPos, wp)) {
          return { pos: wp, occluded: false, viaWaypoint: true };
        }
      }
    }
    return { pos: targetPos, occluded: true, viaWaypoint: false };
  }

  // Pure. dist: meters to the destination; cos: how squarely the camera faces it. show: the outline, until the player
  // is close and looking; xray: disabled so translucent bounding cubes never slice through vehicles or nearby props;
  // arrow: until the player has reached it (within E reach, ARRIVE_M).
  function decide(dist, cos) {
    return { show: !(dist < NEAR_M && cos > LOOK_COS), xray: false, arrow: !(dist < ARRIVE_M) };
  }
  // Pure. The stall clock for one destination (key): getting PROGRESS_M closer than ever restarts it, and the hint
  // shows once per destination after HINT_SEC.
  function stall(st, key, dist, dt) {
    if (!st || st.key !== key) st = { key: key, best: dist, t: 0, shown: false };
    else st = Object.assign({}, st);
    if (key === null) return { st: st, hint: false };
    if (dist < st.best - PROGRESS_M) { st.best = dist; st.t = 0; }
    st.t += dt;
    const hint = !st.shown && st.t >= HINT_SEC;
    return { st: st, hint: hint };
  }
  // Pure. Where the edge arrow goes for a destination at NDC (x, y), behind the camera or not, on a w x h screen
  // with margin m: null while it is on screen, else { x, y, angle } in pixels (angle 0 points right).
  function edge(x, y, behind, w, h, m) {
    if (behind) { x = -x; y = -y; if (Math.abs(x) < 1e-3 && Math.abs(y) < 1e-3) y = -1; }
    else if (Math.abs(x) <= 0.94 && Math.abs(y) <= 0.94) return null;
    let px = x * w / 2, py = -y * h / 2;
    const k = Math.min((w / 2 - m) / Math.max(1e-6, Math.abs(px)), (h / 2 - m) / Math.max(1e-6, Math.abs(py)));
    px *= k; py *= k;
    return { x: w / 2 + px, y: h / 2 + py, angle: Math.atan2(py, px) };
  }

  // Pure. Selects cue shading mode for a target: vehicles use a FrontSide Fresnel silhouette rim only (no BackSide
  // extrusion that pushes thin sheet-metal undersides through the hood, and zero flat cyan tint over the car paint);
  // doors use a subtle perimeter edge + grazing Fresnel highlight so the steel door, vision glass, and vestibule glow
  // stay cleanly visible instead of turning into a solid glowing cyan slab.
  function rimProfile(target) {
    const rimSrc = target && target.rim ? (target.rim.source || String(target.rim)) : "";
    const key = (target && target.key) || "";
    const place = (target && target.place) || "";
    const isVehicle = !!(target && (
      /car_paint/i.test(rimSrc) ||
      /^to_car(:|$)/i.test(key) ||
      /\bcar\b/i.test(place)
    ));
    if (isVehicle) {
      return { mode: "fresnel", fillOpacity: 0, rimPower: 3.8, edgeMin: 0.28, edgeMax: 0.90, rimBase: 0.24, rimPulse: 0.14 };
    }
    const isDoor = !!(target && (/\bdoor\b/i.test(place) || /\bdoor\b/i.test(key)));
    if (isDoor) {
      return {
        mode: "perimeter",
        fillOpacity: 0,
        rimPower: 4.0,
        edgeMin: 0.34,
        edgeMax: 0.92,
        rimBase: 0.14,
        rimPulse: 0.08,
        lineBase: 0.24,
        linePulse: 0.12
      };
    }
    return { mode: "shell", fillOpacity: 0.04, fillPulse: 0.04, rimBase: 0.22, rimPulse: 0.14 };
  }

  // ctx: { THREE, scene, camera, arrow (element), place (element), notice(text) -> false when it cannot show yet }
  function create(ctx) {
    const THREE = ctx.THREE;
    // Upgrade the DOM wayfinder marker & place subtitle from neon cyan into restrained warm amber-brass micro-markers.
    if (ctx.arrow && typeof ctx.arrow.querySelector === "function") {
      ctx.arrow.innerHTML = MARKER_SVG;
      if (ctx.arrow.style) {
        ctx.arrow.style.opacity = "0.88";
        ctx.arrow.style.filter = "drop-shadow(0 1px 3px rgba(0, 0, 0, 0.78))";
      }
    }
    if (ctx.place && ctx.place.style) {
      ctx.place.style.color = "#e4c07a";
      ctx.place.style.letterSpacing = "0.08em";
      ctx.place.style.fontSize = "14px";
    }
    // The rim: each mesh drawn again from the back, pushed out along its normals by a width that grows with distance,
    // so the outline keeps about the same screen size. Vehicles use a FrontSide Fresnel rim instead so thin sheet-metal
    // panels (hood, fenders, roof) keep their real paint across flat areas and glow only on silhouette edges.
    const VERT = "uniform float width; void main() { vec4 mv = modelViewMatrix * vec4(position, 1.0); vec3 n = normalize(normalMatrix * normal); mv.xyz += n * width * max(0.6, -mv.z); gl_Position = projectionMatrix * mv; }";
    const FRAG = "uniform vec3 color; uniform float opacity; void main() { gl_FragColor = vec4(color, opacity); }";
    const FRESNEL_VERT = "varying vec3 vViewNormal; varying vec3 vViewPos; void main() { vec4 mv = modelViewMatrix * vec4(position, 1.0); vViewPos = mv.xyz; vViewNormal = normalize(normalMatrix * normal); gl_Position = projectionMatrix * mv; }";
    const FRESNEL_FRAG = "uniform vec3 color; uniform float opacity; uniform float rimPower; uniform float edgeMin; uniform float edgeMax; varying vec3 vViewNormal; varying vec3 vViewPos; void main() { vec3 n = normalize(vViewNormal); vec3 v = normalize(-vViewPos); float ndv = clamp(abs(dot(n, v)), 0.0, 1.0); float rim = pow(1.0 - ndv, rimPower); float edge = smoothstep(edgeMin, edgeMax, rim); float a = opacity * edge; if (a < 0.004) discard; gl_FragColor = vec4(color, a); }";
    const shellMat = function (side, width, through) {
      const m = new THREE.ShaderMaterial({
        uniforms: { color: { value: new THREE.Color(COLOR) }, opacity: { value: 0 }, width: { value: width } },
        vertexShader: VERT, fragmentShader: FRAG, side: side, transparent: true, depthWrite: false, toneMapped: false
      });
      if (through) { m.depthFunc = THREE.GreaterDepth; m.polygonOffset = true; m.polygonOffsetFactor = -1; m.polygonOffsetUnits = -4; }
      return m;
    };
    const fresnelRimMat = new THREE.ShaderMaterial({
      uniforms: {
        color: { value: new THREE.Color(COLOR) },
        opacity: { value: 0 },
        rimPower: { value: 3.4 },
        edgeMin: { value: 0.22 },
        edgeMax: { value: 0.86 }
      },
      vertexShader: FRESNEL_VERT, fragmentShader: FRESNEL_FRAG,
      side: THREE.FrontSide, transparent: true, depthWrite: false, toneMapped: false
    });
    fresnelRimMat.polygonOffset = true;
    fresnelRimMat.polygonOffsetFactor = -1;
    fresnelRimMat.polygonOffsetUnits = -2;
    // 0.0055 of the distance: slim restrained filmic rim that stays legible without arcade outline bloat.
    const rimMat = shellMat(THREE.BackSide, 0.0055, false);
    const tintMat = shellMat(THREE.FrontSide, 0, false);
    tintMat.polygonOffset = true; tintMat.polygonOffsetFactor = -1; tintMat.polygonOffsetUnits = -4;
    const ghostMat = shellMat(THREE.FrontSide, 0, true);
    const ghostLineMat = new THREE.LineBasicMaterial({ color: COLOR, transparent: true, opacity: 0, depthWrite: false, toneMapped: false });
    ghostLineMat.depthFunc = THREE.GreaterDepth;
    const perimeterLineMat = new THREE.LineBasicMaterial({ color: COLOR, transparent: true, opacity: 0, depthWrite: false, toneMapped: false });
    const ownedEdgeGeos = [];
    const shells = new THREE.Group();
    shells.name = "act1_wayfind_cue";
    ctx.scene.add(shells);
    const ghost = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), ghostMat);
    ghost.add(new THREE.LineSegments(new THREE.EdgesGeometry(ghost.geometry), ghostLineMat));
    ghost.name = "act1_wayfind_ghost"; ghost.renderOrder = 4; ghost.children[0].renderOrder = 4;
    ghost.visible = false;
    ctx.scene.add(ghost);
    let srcKey = "", key = null, fade = 0, xray = 0, st = null, hintText = null, hintDue = false, boxAt = -1, activeMode = "shell";
    let occAt = -1, lastOccluded = false, lastViaWaypoint = false, arrowAlpha = 1;
    let cachedOccluders = null, occluderSceneKey = "";
    const box = new THREE.Box3(), center = new THREE.Vector3(), size = new THREE.Vector3(), camDir = new THREE.Vector3(), tmp = new THREE.Vector3();
    const ray = new THREE.Ray(), sphere = new THREE.Sphere(), anchorVec = new THREE.Vector3(), occDir = new THREE.Vector3();
    const raycaster = THREE.Raycaster ? new THREE.Raycaster() : null;
    const list = function (obj) { return obj ? (Array.isArray(obj) ? obj : [obj]) : []; };

    function isDescendantOf(obj, roots) {
      for (let p = obj; p; p = p.parent) {
        if (roots.indexOf(p) !== -1) return true;
      }
      return false;
    }

    function collectOccluders(targetObjs) {
      if (!raycaster || !ctx.scene || typeof ctx.scene.traverse !== "function") return [];
      const out = [];
      ctx.scene.traverse(function (o) {
        if (!o.isMesh || !o.visible || o === ghost) return;
        if (isDescendantOf(o, [shells, ghost]) || isDescendantOf(o, targetObjs)) return;
        const m = Array.isArray(o.material) ? o.material[0] : o.material;
        if (!m || m.visible === false || (m.transparent && m.opacity < 0.85)) return;
        const nm = o.name || "";
        if (/wall|locker|partition|column|pillar|door|ceiling|office/i.test(nm)) out.push(o);
      });
      return out;
    }

    function sceneRayOccluded(camPos, dstPos, targetObjs) {
      if (!raycaster || !cachedOccluders || !cachedOccluders.length) return false;
      occDir.set(dstPos.x - camPos.x, dstPos.y - camPos.y, dstPos.z - camPos.z);
      const len = occDir.length();
      if (len < 0.65) return false;
      occDir.multiplyScalar(1 / len);
      raycaster.set(camPos, occDir);
      raycaster.near = 0.15;
      raycaster.far = len - 0.35;
      const hits = raycaster.intersectObjects(cachedOccluders, false);
      return !!(hits && hits.length > 0);
    }

    // Rims on the target's visible meshes, the largest first, leaving out parts too small to read as its outline.
    function setShells(objs, rim, profile) {
      const mode = profile ? profile.mode : "shell";
      const k = objs.map(function (o) { return o.uuid; }).join(",") + (rim ? "|" + rim.source : "") + "|" + mode;
      if (k === srcKey) return;
      srcKey = k;
      activeMode = mode;
      for (let i = shells.children.length - 1; i >= 0; i--) shells.remove(shells.children[i]); // geometry is the target's own
      while (ownedEdgeGeos.length) {
        const g = ownedEdgeGeos.pop();
        if (g && typeof g.dispose === "function") g.dispose();
      }
      const meshes = [], all = new THREE.Box3();
      objs.forEach(function (obj) {
        obj.updateWorldMatrix(true, true);
        all.expandByObject(obj);
        obj.traverse(function (o) {
          if (!o.isMesh || o.isInstancedMesh || o.isSkinnedMesh || !o.geometry || !o.geometry.attributes.normal) return;
          if (!o.visible || (o.material && o.material.visible === false)) return;
          if (rim && !rim.test(([].concat(o.material)[0] || {}).name || "")) return;
          if (!o.geometry.boundingSphere) o.geometry.computeBoundingSphere();
          sphere.copy(o.geometry.boundingSphere).applyMatrix4(o.matrixWorld);
          meshes.push({ o: o, r: sphere.radius });
        });
      });
      const big = all.isEmpty() ? 0 : all.getSize(size).length() / 2;
      meshes.sort(function (a, b) { return b.r - a.r; });
      const mats = (mode === "fresnel" || mode === "perimeter") ? [fresnelRimMat] : [rimMat, tintMat];
      meshes.filter(function (m) { return m.r >= big * 0.03; }).slice(0, 120).forEach(function (m) {
        mats.forEach(function (mat) {
          const s = new THREE.Mesh(m.o.geometry, mat);
          s.matrixAutoUpdate = false; s.frustumCulled = false; s.renderOrder = 3; s.userData.src = m.o;
          shells.add(s);
        });
        if (mode === "perimeter" && THREE.EdgesGeometry && THREE.LineSegments) {
          const eg = new THREE.EdgesGeometry(m.o.geometry, 35);
          ownedEdgeGeos.push(eg);
          const ln = new THREE.LineSegments(eg, perimeterLineMat);
          ln.matrixAutoUpdate = false; ln.frustumCulled = false; ln.renderOrder = 4; ln.userData.src = m.o;
          shells.add(ln);
        }
      });
    }

    // target: { key, obj, place, hint } or null (nothing to cue: a cutscene, a seat, a close-up, no walking step).
    function update(dt, target, elapsed) {
      const cam = ctx.camera;
      if (!target || !target.obj) target = null;
      const k = target ? target.key : null;
      if (k !== key) { key = k; fade = 0; xray = 0; boxAt = -1; occAt = -1; lastOccluded = false; lastViaWaypoint = false; hintDue = false; }
      const objs = target ? list(target.obj) : [];
      const profile = rimProfile(target);
      setShells(objs, target && target.rim, profile);
      ctx.place.textContent = target && target.place ? target.place : "";
      if (!target) { shells.visible = false; ghost.visible = false; ctx.arrow.style.display = "none"; st = stall(st, null, 0, dt).st; return; }

      // Bounds every 0.25 s: people walk, and a big target (the car) is measured to its nearest side.
      if (boxAt < 0 || elapsed - boxAt > 0.25) {
        box.makeEmpty(); objs.forEach(function (o) { box.expandByObject(o); });
        box.getCenter(center); boxAt = elapsed;
        if (!box.isEmpty()) { box.getSize(size); ghost.position.copy(center); ghost.scale.set(Math.max(size.x, 0.05) + 0.06, Math.max(size.y, 0.05) + 0.06, Math.max(size.z, 0.05) + 0.06); }
      }
      const dist = box.isEmpty() ? Infinity : box.distanceToPoint(cam.position);
      cam.getWorldDirection(camDir);
      // Looking at it: the view ray crosses its bounds, or its center is near the middle of the view.
      ray.set(cam.position, camDir);
      const onIt = !box.isEmpty() && ray.intersectsBox(box);
      const cos = onIt ? 1 : tmp.copy(center).sub(cam.position).normalize().dot(camDir);
      const d = decide(dist, cos);
      const ease = function (a, goal, rate) { return a + (goal - a) * (1 - Math.exp(-dt * rate)); };
      fade = ease(fade, d.show ? 1 : 0, d.show ? 3 : 5);
      xray = ease(xray, d.xray ? 1 : 0, 3);
      const pulse = 0.5 + 0.5 * Math.sin(elapsed * Math.PI * 2 / 1.8); // the bench cue's slow breath
      if (profile.mode === "fresnel" || profile.mode === "perimeter") {
        fresnelRimMat.uniforms.rimPower.value = profile.rimPower;
        fresnelRimMat.uniforms.edgeMin.value = profile.edgeMin;
        fresnelRimMat.uniforms.edgeMax.value = profile.edgeMax;
        fresnelRimMat.uniforms.opacity.value = fade * (profile.rimBase + profile.rimPulse * pulse);
        perimeterLineMat.opacity = profile.mode === "perimeter" ? fade * (profile.lineBase + profile.linePulse * pulse) : 0;
        rimMat.uniforms.opacity.value = 0;
        tintMat.uniforms.opacity.value = 0;
      } else {
        fresnelRimMat.uniforms.opacity.value = 0;
        perimeterLineMat.opacity = 0;
        rimMat.uniforms.opacity.value = fade * (profile.rimBase + profile.rimPulse * pulse);
        tintMat.uniforms.opacity.value = fade * (profile.fillOpacity + profile.fillPulse * pulse);
      }
      ghostMat.uniforms.opacity.value = fade * xray * (0.1 + 0.05 * pulse);
      ghostLineMat.opacity = fade * xray * (0.45 + 0.2 * pulse);
      shells.visible = fade > 0.004;
      ghost.visible = fade * xray > 0.004 && !box.isEmpty();
      for (let i = 0; i < shells.children.length; i++) {
        const s = shells.children[i];
        s.userData.src.updateWorldMatrix(true, false);
        s.matrix.copy(s.userData.src.matrixWorld);
      }

      // Wall-occlusion & doorway-threshold clamping: never float a 2D chevron through solid walls onto unrelated
      // wall signs or closed locker doors. Route through the furthest visible doorway threshold, or fade out when occluded.
      const hasCustomOcc = typeof target.isOccluded === "function";
      if (!hasCustomOcc && raycaster) {
        const scKey = srcKey + ":" + (ctx.scene.children ? ctx.scene.children.length : 0);
        if (scKey !== occluderSceneKey || !cachedOccluders) {
          cachedOccluders = collectOccluders(objs);
          occluderSceneKey = scKey;
        }
      }
      if (occAt < 0 || elapsed - occAt > 0.08) {
        occAt = elapsed;
        const occFn = hasCustomOcc
          ? target.isOccluded
          : (cachedOccluders && cachedOccluders.length
              ? function (a, b) { return sceneRayOccluded(a, b, objs); }
              : null);
        const picked = pickAnchor(cam.position, center, target.waypoints, occFn);
        anchorVec.set(picked.pos.x, picked.pos.y, picked.pos.z);
        lastOccluded = !!picked.occluded;
        lastViaWaypoint = !!picked.viaWaypoint;
      }

      // The arrow: at the screen edge toward the visible anchor while off screen, else above it pointing down.
      // When occluded behind a solid wall with no visible threshold, smoothly fade the on-screen chevron out.
      const W = window.innerWidth, Hh = window.innerHeight;
      tmp.copy(anchorVec).project(cam);
      const behind = anchorVec.clone().sub(cam.position).dot(camDir) < 0;
      let ax = null, ay = 0, ang = 0;
      const e = d.arrow ? edge(tmp.x, tmp.y, behind, W, Hh, 30) : null;
      const wantArrowVis = d.arrow && (!lastOccluded || !!e) ? (lastOccluded ? 0.35 : 0.88) : 0;
      arrowAlpha = ease(arrowAlpha, wantArrowVis, wantArrowVis < arrowAlpha ? 12 : 8);
      if (e) { ax = e.x; ay = e.y; ang = e.angle; }
      else if (d.arrow && !lastOccluded) {
        const markerY = lastViaWaypoint ? anchorVec.y : (box.max.y + 0.15);
        tmp.set(anchorVec.x, markerY, anchorVec.z).project(cam);
        const bob = Math.sin(elapsed * Math.PI * 2 / 1.8) * 3;
        ax = (tmp.x + 1) / 2 * W; ay = Math.max(30, (1 - tmp.y) / 2 * Hh - 22 + bob); ang = Math.PI / 2; // subtle micro-marker above it
      }
      if (ax !== null && arrowAlpha > 0.03) {
        ctx.arrow.style.display = "block";
        ctx.arrow.style.opacity = arrowAlpha.toFixed(2);
        ctx.arrow.style.transform = "translate(" + Math.round(ax - 21) + "px," + Math.round(ay - 21) + "px) rotate(" + ang.toFixed(3) + "rad)";
      } else ctx.arrow.style.display = "none";

      // The stall hint, as text, once per destination; held while a line is speaking.
      const r = stall(st, key, dist, dt);
      st = r.st;
      if (r.hint) { hintDue = true; hintText = target.hint; }
      if (hintDue && hintText && ctx.notice(hintText) !== false) { hintDue = false; st.shown = true; }
      else if (hintDue && !hintText) { hintDue = false; st.shown = true; }
    }
    function view() { return { key: key, mode: activeMode, fade: Math.round(fade * 100) / 100, xray: Math.round(xray * 100) / 100, shells: shells.children.length, stallT: st ? Math.round(st.t * 10) / 10 : 0, hintShown: !!(st && st.shown), arrow: ctx.arrow.style.display === "block", occluded: lastOccluded, viaWaypoint: lastViaWaypoint, place: ctx.place.textContent }; }
    return { update: update, view: view };
  }

  const api = { create: create, decide: decide, stall: stall, edge: edge, rimProfile: rimProfile, pickAnchor: pickAnchor, COLOR: COLOR, MARKER_SVG: MARKER_SVG, HINT_SEC: HINT_SEC, NEAR_M: NEAR_M, XRAY_M: XRAY_M };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof window !== "undefined") window.EPIPHANY_WAYFIND = api;
})();
