/* Epiphany: Garage Crew Work Loop, 3D view.
 * Draws what crew_work.js says is happening at the current game minute: where each worker is,
 * what their hands hold, how far the unit on their bench is assembled, and how many boxes are on the rack.
 * It owns no counts. Every pose is a function of (state, now), so leaving and re-entering the garage,
 * sleeping or reloading shows the same scene.
 */
(function (root) {
  "use strict";

  const MAX_SLOTS = 6;
  const FG_CAPACITY = 36;
  const KIT_CAPACITY = 20;
  const TRAY = { w: 0.30, h: 0.045, d: 0.22 };
  const BOX = { w: 0.20, h: 0.14, d: 0.16 };

  function create(opts) {
    const THREE = opts.THREE;
    const CW = root.EPIPHANY_CREW_WORK;
    const SIM = root.EPIPHANY_SIM;
    const L = CW.LAYOUT;
    const H = CW.hash01;
    const K = 1 / (opts.partScale || 1.8);
    const TY = L.tableY;

    const group = new THREE.Group();
    group.name = "crew_work_dynamic";
    group.userData.dynamic = true;
    group.userData.noStaticMerge = true;
    opts.scene.add(group);

    const ownedGeo = [];
    const ownedMat = [];
    function mat(color, rough, metal) {
      const m = new THREE.MeshStandardMaterial({ color: color, roughness: rough, metalness: metal || 0, envMapIntensity: 0.35 });
      ownedMat.push(m);
      return m;
    }
    // Concatenate boxes [w, h, d, x, y, z] into one geometry.
    function boxes(list) {
      const pos = [], nor = [], uv = [], idx = [];
      for (let i = 0; i < list.length; i++) {
        const b = list[i];
        const g = new THREE.BoxGeometry(b[0], b[1], b[2]);
        const base = pos.length / 3;
        const p = g.attributes.position.array, n = g.attributes.normal.array, t = g.attributes.uv.array, ix = g.index.array;
        for (let k = 0; k < p.length; k += 3) pos.push(p[k] + b[3], p[k + 1] + b[4], p[k + 2] + b[5]);
        for (let k = 0; k < n.length; k++) nor.push(n[k]);
        for (let k = 0; k < t.length; k++) uv.push(t[k]);
        for (let k = 0; k < ix.length; k++) idx.push(ix[k] + base);
        g.dispose();
      }
      const out = new THREE.BufferGeometry();
      out.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      out.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
      out.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
      out.setIndex(idx);
      ownedGeo.push(out);
      return out;
    }
    function instanced(geo, material, count, shadow) {
      const im = new THREE.InstancedMesh(geo, material, count);
      im.frustumCulled = false;
      im.castShadow = !!shadow;
      im.receiveShadow = true;
      im.userData.dynamic = true;
      for (let i = 0; i < count; i++) im.setMatrixAt(i, ZERO);
      group.add(im);
      return im;
    }

    // ---- Scratch objects (no per-frame allocation) ----
    const ZERO = new THREE.Matrix4().makeScale(0, 0, 0);
    const v0 = new THREE.Vector3(), v1 = new THREE.Vector3(), v2 = new THREE.Vector3(), v3 = new THREE.Vector3();
    const v4 = new THREE.Vector3(), v5 = new THREE.Vector3(), v6 = new THREE.Vector3(), v7 = new THREE.Vector3();
    const q0 = new THREE.Quaternion(), q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), q3 = new THREE.Quaternion();
    const m0 = new THREE.Matrix4(), m1 = new THREE.Matrix4();
    const e0 = new THREE.Euler();
    const ONE = new THREE.Vector3(1, 1, 1);
    const UP = new THREE.Vector3(0, 1, 0);
    const XAXIS = new THREE.Vector3(1, 0, 0);
    const sK = new THREE.Vector3(K, K, K);

    function clamp01(x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }
    function ease(x) { x = clamp01(x); return x * x * x * (x * (x * 6 - 15) + 10); }
    function seg(u, a, b) { return ease((u - a) / (b - a)); }
    function lerp(a, b, t) { return a + (b - a) * t; }

    // ---- Static props owned by this view ----
    const steel = mat(0x6d747c, 0.42, 0.85);
    const wire = mat(0x8a9199, 0.38, 0.9);
    const toteMat = mat(0x24303c, 0.62, 0.05);
    const trayMat = mat(0x16191d, 0.7, 0.05);
    const kraft = mat(0x9a7448, 0.92, 0.0);
    const tapeMat = mat(0xcbb68a, 0.5, 0.0);
    const fixtureMat = mat(0x2b2f35, 0.5, 0.6);
    const tapeGunMat = mat(0xa32a22, 0.55, 0.1);
    const bottleMat = mat(0x9aa4ad, 0.32, 0.85);

    function rackGeo() {
      const b = [];
      const w = 0.72, d = 0.42, h = 1.7;
      [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(function (c) { b.push([0.025, h, 0.025, c[0] * w / 2, h / 2, c[1] * d / 2]); });
      [0.3, 0.75, 1.05, 1.35, 1.68].forEach(function (y) {
        b.push([w, 0.012, d, 0, y - 0.006, 0]);
        b.push([w, 0.03, 0.012, 0, y, d / 2]);
        b.push([w, 0.03, 0.012, 0, y, -d / 2]);
      });
      return boxes(b);
    }
    const rackG = rackGeo();
    function placeRack(def) {
      const m = new THREE.Mesh(rackG, steel);
      m.position.set(def.x, 0, def.z);
      m.rotation.y = def.rotY;
      m.castShadow = true; m.receiveShadow = true;
      group.add(m);
      return m;
    }
    placeRack(L.rack);
    placeRack(L.fgRack);

    const toteG = boxes([[TRAY.w, TRAY.h, TRAY.d, 0, TRAY.h / 2, 0], [TRAY.w + 0.012, 0.008, TRAY.d + 0.012, 0, TRAY.h + 0.004, 0]]);
    const trayG = boxes([
      [TRAY.w, 0.006, TRAY.d, 0, 0.003, 0],
      [TRAY.w, TRAY.h, 0.006, 0, TRAY.h / 2, TRAY.d / 2], [TRAY.w, TRAY.h, 0.006, 0, TRAY.h / 2, -TRAY.d / 2],
      [0.006, TRAY.h, TRAY.d, TRAY.w / 2, TRAY.h / 2, 0], [0.006, TRAY.h, TRAY.d, -TRAY.w / 2, TRAY.h / 2, 0]
    ]);
    const lidG = boxes([[TRAY.w + 0.012, 0.008, TRAY.d + 0.012, 0, 0.004, 0]]);
    const boxG = boxes([
      [BOX.w, 0.004, BOX.d, 0, 0.002, 0],
      [BOX.w, BOX.h, 0.004, 0, BOX.h / 2, BOX.d / 2], [BOX.w, BOX.h, 0.004, 0, BOX.h / 2, -BOX.d / 2],
      [0.004, BOX.h, BOX.d, BOX.w / 2, BOX.h / 2, 0], [0.004, BOX.h, BOX.d, -BOX.w / 2, BOX.h / 2, 0]
    ]);
    // Flap hinged on its long edge at the origin, lying toward +z when closed.
    const flapG = boxes([[BOX.w, 0.004, BOX.d / 2, 0, 0, BOX.d / 4]]);
    const tapeG = boxes([[BOX.w + 0.004, 0.002, 0.048, 0, 0, 0], [0.002, 0.05, 0.048, BOX.w / 2 + 0.002, -0.025, 0], [0.002, 0.05, 0.048, -BOX.w / 2 - 0.002, -0.025, 0]]);
    const fixtureG = boxes([[0.11, 0.02, 0.075, 0, 0.01, 0], [0.11, 0.012, 0.012, 0, 0.026, 0.03], [0.11, 0.012, 0.012, 0, 0.026, -0.03]]);
    const tapeGunG = boxes([[0.05, 0.06, 0.055, 0, 0.03, 0], [0.11, 0.03, 0.03, -0.06, 0.07, 0]]);
    const bottleG = new THREE.CylinderGeometry(0.03, 0.031, 0.19, 14);
    bottleG.translate(0, 0.095, 0);
    ownedGeo.push(bottleG);

    const rackTotes = instanced(toteG, toteMat, KIT_CAPACITY, true);
    const rackEmpties = instanced(trayG, trayMat, 8, true);
    // Kits beyond what the rack holds stay in sealed supplier cartons beside it, five kits to a carton.
    const cartonG = boxes([[0.36, 0.3, 0.27, 0, 0.15, 0]]);
    const kitCartons = instanced(cartonG, kraft, 8, true);
    const openTrays = instanced(trayG, trayMat, MAX_SLOTS, true);
    const trayLids = instanced(lidG, toteMat, MAX_SLOTS, false);
    const fgBoxes = instanced(boxG, kraft, FG_CAPACITY + MAX_SLOTS, true);
    const fgFlapA = instanced(flapG, kraft, FG_CAPACITY + MAX_SLOTS, false);
    const fgFlapB = instanced(flapG, kraft, FG_CAPACITY + MAX_SLOTS, false);
    const fgTape = instanced(tapeG, tapeMat, FG_CAPACITY + MAX_SLOTS, false);
    const fixtures = instanced(fixtureG, fixtureMat, 4, true);
    const supplyBoxes = instanced(boxG, kraft, 8, true);
    const tapeGuns = instanced(tapeGunG, tapeGunMat, 4, true);
    const bottles = instanced(bottleG, bottleMat, 4, true);

    // ---- Station frames ----
    const stationIds = Object.keys(L.stations);
    const stations = {};
    stationIds.forEach(function (id, i) {
      const s = L.stations[id];
      stations[id] = { id: id, index: i, x: s.x, z: s.z, rotY: s.rotY, sin: Math.sin(s.rotY), cos: Math.cos(s.rotY) };
    });
    function stToWorld(st, lx, ly, lz, out) {
      return out.set(st.x + lx * st.cos + lz * st.sin, ly, st.z - lx * st.sin + lz * st.cos);
    }
    const P_TRAY = [0.33, TY + 0.008, -0.07];
    const P_FIX = [0.02, TY, -0.11];
    const P_TOOL = [0.165, TY + 0.016, -0.2];
    const P_GUN = [0.12, TY, 0.1];
    const P_PACK = [-0.24, TY, -0.1];
    const P_SUPPLY = [0.36, TY, 0.17];
    const P_BOTTLE = [-0.44, TY, 0.2];
    const N_R = [-0.13, TY + 0.11, -0.2];
    const N_L = [0.15, TY + 0.11, -0.2];
    function slotLocal(idx, out) {
      const i = idx - 1;
      out[0] = -0.14 - (i % 5) * 0.06;
      out[2] = -0.21 + Math.floor(i / 5) * 0.066;
      out[1] = TY;
      return out;
    }
    function pocketLocal(idx, out) {
      const i = idx - 1;
      out[0] = ((i % 5) - 2) * 0.054;
      out[2] = (Math.floor(i / 5) - 1.5) * 0.048;
      out[1] = 0.008;
      return out;
    }
    const a3 = [0, 0, 0], b3 = [0, 0, 0];

    // Bench props exist only at stations that have a worker (and so a table).
    let stationSig = "";
    function setStaticStationProps(state) {
      const cw = state.crewWork;
      let sig = "";
      const used = {};
      if (cw) for (let i = 0; i < cw.order.length; i++) { used[cw.workers[cw.order[i]].station] = true; sig += cw.workers[cw.order[i]].station + "|"; }
      if (sig === stationSig) return;
      stationSig = sig;
      stationIds.forEach(function (id) {
        const st = stations[id];
        st.used = !!used[id];
        if (!st.used) {
          fixtures.setMatrixAt(st.index, ZERO); supplyBoxes.setMatrixAt(st.index * 2, ZERO); supplyBoxes.setMatrixAt(st.index * 2 + 1, ZERO);
          tapeGuns.setMatrixAt(st.index, ZERO); bottles.setMatrixAt(st.index, ZERO);
          return;
        }
        q0.setFromAxisAngle(UP, st.rotY);
        m0.compose(stToWorld(st, P_FIX[0], P_FIX[1], P_FIX[2], v0), q0, ONE);
        fixtures.setMatrixAt(st.index, m0);
        for (let k = 0; k < 2; k++) {
          q1.setFromAxisAngle(UP, st.rotY + 0.05 - k * 0.09);
          m0.compose(stToWorld(st, P_SUPPLY[0], P_SUPPLY[1] + k * 0.012, P_SUPPLY[2], v0), q1, ONE);
          supplyBoxes.setMatrixAt(st.index * 2 + k, k === 0 ? m0 : ZERO);
        }
        q1.setFromAxisAngle(UP, st.rotY + 0.4);
        m0.compose(stToWorld(st, P_GUN[0], P_GUN[1], P_GUN[2], v0), q1, ONE);
        tapeGuns.setMatrixAt(st.index, m0);
        m0.compose(stToWorld(st, P_BOTTLE[0], P_BOTTLE[1], P_BOTTLE[2], v0), q0, ONE);
        bottles.setMatrixAt(st.index, m0);
      });
      fixtures.instanceMatrix.needsUpdate = true;
      supplyBoxes.instanceMatrix.needsUpdate = true;
    }

    // ---- Rack slots ----
    function rackSlot(def, lx, ly, lz, out) {
      const s = Math.sin(def.rotY), c = Math.cos(def.rotY);
      return out.set(def.x + lx * c + lz * s, ly, def.z - lx * s + lz * c);
    }
    const KIT_SHELVES = [1.05, 0.75];
    function kitSlotPos(i, out) {
      const shelf = Math.floor(i / 10) % 2, col = Math.floor((i % 10) / 5), level = i % 5;
      return rackSlot(L.rack, (col - 0.5) * 0.34, KIT_SHELVES[shelf] + level * (TRAY.h + 0.01), 0, out);
    }
    function emptySlotPos(i, out) {
      const n = i % 4;
      return rackSlot(L.rack, (Math.floor(n / 2) - 0.5) * 0.34, 1.35 + (n % 2) * (TRAY.h + 0.01), 0.05, out);
    }
    // Empty trays returned to the bottom shelf: kits used minus trays still out on benches or in hands.
    function emptiesOnRack(state) {
      const cw = state.crewWork;
      if (!cw) return 0;
      let out = 0;
      for (let i = 0; i < cw.order.length; i++) {
        const w = cw.workers[cw.order[i]];
        if (w.trayOut || w.carryEmpty || (w.unit && w.step >= 2 && !w.trayOut && w.task === "carry_kit")) out++;
      }
      return Math.max(0, cw.kitsConsumed - out) % 4;
    }
    const FG_SHELVES = [1.05, 0.75, 1.35];
    function fgSlot(i, outPos, outQuat) {
      const shelf = Math.floor(i / 12) % 3, r = i % 12;
      const deep = r < 6 ? -1 : 1, col = r % 3, level = Math.floor((r % 6) / 3);
      const jx = (H("fg", i, "x") - 0.5) * 0.012, jr = (H("fg", i, "r") - 0.5) * 0.09;
      rackSlot(L.fgRack, (col - 1) * 0.225 + jx, FG_SHELVES[shelf] + level * (BOX.h + 0.006), deep * 0.1, outPos);
      outQuat.setFromAxisAngle(UP, L.fgRack.rotY + jr);
    }
    // Draw one shipping box. open: 0 closed .. 1 flaps upright; tape: 0..1 strip length.
    function drawBox(i, pos, quat, open, tape) {
      m0.compose(pos, quat, ONE);
      fgBoxes.setMatrixAt(i, m0);
      const ang = open * 1.9;
      v7.set(0, BOX.h + 0.002, -BOX.d / 2).applyQuaternion(quat).add(pos);
      q3.setFromAxisAngle(XAXIS, -ang); q3.premultiply(quat);
      m0.compose(v7, q3, ONE);
      fgFlapA.setMatrixAt(i, m0);
      v7.set(0, BOX.h + 0.004, BOX.d / 2).applyQuaternion(quat).add(pos);
      q3.setFromAxisAngle(UP, Math.PI); q2.setFromAxisAngle(XAXIS, -ang); q3.multiply(q2); q3.premultiply(quat);
      m0.compose(v7, q3, ONE);
      fgFlapB.setMatrixAt(i, m0);
      if (tape > 0.001) {
        v7.set(-BOX.w / 2 * (1 - tape), BOX.h + 0.007, 0).applyQuaternion(quat).add(pos);
        v6.set(tape, 1, 1);
        m0.compose(v7, quat, v6);
        fgTape.setMatrixAt(i, m0);
      } else fgTape.setMatrixAt(i, ZERO);
    }
    function hideBox(i) {
      fgBoxes.setMatrixAt(i, ZERO); fgFlapA.setMatrixAt(i, ZERO); fgFlapB.setMatrixAt(i, ZERO); fgTape.setMatrixAt(i, ZERO);
    }
    function flagBoxes() {
      fgBoxes.instanceMatrix.needsUpdate = true; fgFlapA.instanceMatrix.needsUpdate = true;
      fgFlapB.instanceMatrix.needsUpdate = true; fgTape.instanceMatrix.needsUpdate = true;
    }

    // ---- Part instancing (same models the player assembles, at true size) ----
    let parts = null;
    const partInfo = [];
    function buildParts() {
      const templates = opts.getPartTemplates ? opts.getPartTemplates() : null;
      const spec = opts.getPartSpec ? opts.getPartSpec() : null;
      if (!templates || !spec || !templates[1]) return false;
      parts = [];
      for (let idx = 1; idx <= 20; idx++) {
        const t = templates[idx];
        const subs = [];
        t.updateMatrixWorld(true);
        m1.copy(t.matrixWorld).invert();
        t.traverse(function (o) {
          if (!o.isMesh) return;
          const im = instanced(o.geometry, o.material, MAX_SLOTS, idx === 1 || idx === 16);
          subs.push({ mesh: im, local: new THREE.Matrix4().multiplyMatrices(m1, o.matrixWorld) });
        });
        parts[idx] = subs;
        const bom = SIM.BOM_PARTS[idx - 1];
        const ex = spec.exploded[idx] || [0, 0, 0];
        const axis = new THREE.Vector3(ex[0], ex[1], ex[2]);
        if (axis.lengthSq() < 1e-8) axis.set(0, 1, 0); else axis.normalize();
        const ins = spec.installed[idx] || [0, 0, 0];
        const ir = spec.installedRot[idx] || [0, 0, 0];
        const tr = spec.trayRot[idx] || [0, 0, 0];
        partInfo[idx] = {
          seat: new THREE.Vector3(ins[0] * K, ins[1] * K, ins[2] * K),
          seatQ: new THREE.Quaternion().setFromEuler(new THREE.Euler(ir[0], ir[1], ir[2])),
          restQ: new THREE.Quaternion().setFromEuler(new THREE.Euler(tr[0], tr[1], tr[2])),
          restY: Math.max(0.004, (spec.restY[idx] || 0.02) * K),
          axis: axis,
          threaded: !!bom.needsTorque || /wrench|thread|plug|hex/i.test(bom.tool || ""),
          turns: bom.needsTorque ? 3 : 1.5
        };
      }
      return true;
    }
    const partDirty = [];
    function putPart(slot, idx, pos, quat) {
      const subs = parts[idx];
      m0.compose(pos, quat, sK);
      for (let i = 0; i < subs.length; i++) {
        m1.multiplyMatrices(m0, subs[i].local);
        subs[i].mesh.setMatrixAt(slot, m1);
      }
      partDirty[idx] = true;
    }
    function hidePart(slot, idx) {
      const subs = parts[idx];
      for (let i = 0; i < subs.length; i++) subs[i].mesh.setMatrixAt(slot, ZERO);
      partDirty[idx] = true;
    }
    function flushParts() {
      for (let idx = 1; idx <= 20; idx++) {
        if (!partDirty[idx]) continue;
        partDirty[idx] = false;
        const subs = parts[idx];
        for (let i = 0; i < subs.length; i++) subs[i].mesh.instanceMatrix.needsUpdate = true;
      }
    }

    // ---- Worker figures and rig ----
    const figures = {};
    let slotCursor = 0;
    function findBone(rootObj, prefix) {
      let found = null;
      rootObj.traverse(function (o) {
        if (found || !o.name) return;
        if (o.name === prefix || o.name.indexOf(prefix + ".") === 0 || (o.name.indexOf(prefix) === 0 && /^_?\d+$/.test(o.name.slice(prefix.length)))) found = o;
      });
      return found;
    }
    // Distance from the forearm joint to the fingertips, measured from the skinned vertices.
    function measureForearm(fig, bone) {
      let best = 0;
      fig.traverse(function (o) {
        if (!o.isSkinnedMesh || !o.skeleton) return;
        const bi = o.skeleton.bones.indexOf(bone);
        if (bi < 0) return;
        const pos = o.geometry.attributes.position, si = o.geometry.attributes.skinIndex, sw = o.geometry.attributes.skinWeight;
        if (!pos || !si || !sw) return;
        bone.getWorldPosition(v0);
        for (let i = 0; i < pos.count; i++) {
          let wgt = 0;
          for (let k = 0; k < 4; k++) if (si.getComponent(i, k) === bi) wgt = Math.max(wgt, sw.getComponent(i, k));
          if (wgt < 0.9) continue;
          v1.fromBufferAttribute(pos, i).applyMatrix4(o.matrixWorld);
          const d = v1.distanceTo(v0);
          if (d > best) best = d;
        }
      });
      return best;
    }
    function makeArm(fig, upper, lower, side) {
      if (!upper || !lower) return null;
      fig.updateMatrixWorld(true);
      const scale = fig.getWorldScale(v2).y;
      const tip = measureForearm(fig, lower) || 0.42 * scale;
      return {
        upper: upper, lower: lower, side: side,
        upperRest: upper.quaternion.clone(), lowerRest: lower.quaternion.clone(),
        upperDir: lower.position.clone().normalize(),
        lowerDir: new THREE.Vector3(0, -1, 0),
        a: lower.position.length() * scale,
        b: tip * 0.80,
        grip: new THREE.Vector3(), active: false
      };
    }
    function ensureFigure(c) {
      let f = figures[c.id];
      if (f) return f;
      const fig = opts.buildFigure(c);
      if (!fig) return null;
      fig.userData.dynamic = true;
      group.add(fig);
      fig.updateMatrixWorld(true);
      const torso = findBone(fig, "torso"), head = findBone(fig, "head");
      f = {
        id: c.id, fig: fig, slot: slotCursor++ % MAX_SLOTS,
        torso: torso, head: head,
        torsoRest: torso ? torso.quaternion.clone() : null,
        headRest: head ? head.quaternion.clone() : null,
        armL: makeArm(fig, findBone(fig, "arm_l"), findBone(fig, "forearm_l"), 1),
        armR: makeArm(fig, findBone(fig, "arm_r"), findBone(fig, "forearm_r"), -1),
        tool: null,
        seed: H(c.id, "seed") * 100,
        tL: new THREE.Vector3(), tR: new THREE.Vector3(), look: new THREE.Vector3(),
        useL: false, useR: false, lean: 0, twist: 0, headNod: 0, headShake: 0,
        pos: new THREE.Vector3(), yaw: 0, visible: false, walkPhase: 0, walking: 0,
        kitPos: new THREE.Vector3(), boxPos: new THREE.Vector3(), boxQ: new THREE.Quaternion(), gunPos: new THREE.Vector3(),
        boxQSet: false, hasBox: false,
        lookQ: new THREE.Quaternion(), lookInit: false
      };
      const toolSrc = opts.getToolTemplate ? opts.getToolTemplate() : null;
      if (toolSrc) {
        f.tool = toolSrc.clone(true);
        f.tool.userData.dynamic = true;
        group.add(f.tool);
      }
      figures[c.id] = f;
      return f;
    }
    function dropFigure(id) {
      const f = figures[id];
      if (!f) return;
      group.remove(f.fig);
      if (f.tool) group.remove(f.tool);
      if (opts.disposeFigure) opts.disposeFigure(f.fig);
      delete figures[id];
    }

    // Two-bone IK. Leaves the actual grip point in arm.grip (it can fall short of the target).
    function solveArm(f, arm, target) {
      const parent = arm.upper.parent;
      parent.getWorldQuaternion(q0);
      arm.upper.getWorldPosition(v0);
      v1.subVectors(target, v0);
      let d = v1.length();
      const maxD = (arm.a + arm.b) * 0.995, minD = Math.abs(arm.a - arm.b) + 0.02;
      const dc = Math.min(maxD, Math.max(minD, d));
      v1.multiplyScalar(1 / Math.max(1e-5, d));
      const cosA = (arm.a * arm.a + dc * dc - arm.b * arm.b) / (2 * arm.a * dc);
      const sinA = Math.sqrt(Math.max(0, 1 - cosA * cosA));
      // Elbow pole: down, back and out to the side, in body space.
      v2.set(arm.side * 0.55, -0.6, -0.6).applyAxisAngle(UP, f.yaw).normalize();
      v3.copy(v2).addScaledVector(v1, -v2.dot(v1)).normalize();
      v4.copy(v0).addScaledVector(v1, arm.a * cosA).addScaledVector(v3, arm.a * sinA);
      // Upper arm
      v5.subVectors(v4, v0).normalize();
      q1.copy(q0).invert();
      v5.applyQuaternion(q1);
      v6.copy(arm.upperDir).applyQuaternion(arm.upperRest);
      q2.setFromUnitVectors(v6, v5);
      arm.upper.quaternion.copy(q2).multiply(arm.upperRest);
      // Forearm
      v5.copy(v0).addScaledVector(v1, dc).sub(v4).normalize();
      q1.copy(q0).multiply(arm.upper.quaternion).invert();
      v5.applyQuaternion(q1);
      v6.copy(arm.lowerDir).applyQuaternion(arm.lowerRest);
      q2.setFromUnitVectors(v6, v5);
      arm.lower.quaternion.copy(q2).multiply(arm.lowerRest);
      arm.grip.copy(v0).addScaledVector(v1, dc);
      return d - dc;
    }
    function relaxArm(arm, swing) {
      arm.upper.quaternion.copy(arm.upperRest);
      if (swing) { q2.setFromAxisAngle(XAXIS, swing); arm.upper.quaternion.multiply(q2); }
      q2.setFromAxisAngle(XAXIS, -0.12 - Math.max(0, -swing) * 0.5);
      arm.lower.quaternion.copy(arm.lowerRest).multiply(q2);
    }

    function applyBody(f, extraLean) {
      f.fig.position.copy(f.pos);
      f.fig.rotation.set(0, f.yaw, 0);
      if (f.torso) {
        e0.set(f.lean + extraLean, f.twist, f.sway || 0, "YXZ");
        q2.setFromEuler(e0);
        f.torso.quaternion.copy(f.torsoRest).multiply(q2);
      }
      f.fig.updateMatrixWorld(true);
    }

    function poseFigure(f, dt) {
      f.fig.visible = f.visible;
      if (f.tool) f.tool.visible = f.visible && f.toolVisible;
      if (!f.visible) return;
      let extra = 0;
      applyBody(f, 0);
      // Lean further when a hand target is out of reach, so the hand lands on the part instead of short of it.
      for (let it = 0; it < 7; it++) {
        let miss = 0;
        if (f.useL && f.armL) miss = Math.max(miss, solveArm(f, f.armL, f.tL));
        if (f.useR && f.armR) miss = Math.max(miss, solveArm(f, f.armR, f.tR));
        if (miss < 0.004 || extra > 0.75) break;
        extra += Math.min(0.3, miss * 1.7 + 0.015);
        applyBody(f, extra);
      }
      const swing = f.walking * Math.sin(f.walkPhase) * 0.42;
      if (f.armL && !f.useL) relaxArm(f.armL, swing);
      if (f.armR && !f.useR) relaxArm(f.armR, -swing);
      if (f.head) {
        f.head.parent.getWorldQuaternion(q0);
        f.head.getWorldPosition(v0);
        v1.subVectors(f.look, v0).normalize();
        q1.copy(q0).invert();
        v1.applyQuaternion(q1);
        const yaw = Math.max(-1.0, Math.min(1.0, Math.atan2(v1.x, v1.z)));
        const pitch = Math.max(-0.5, Math.min(0.85, -Math.asin(Math.max(-1, Math.min(1, v1.y)))));
        e0.set(pitch + f.headNod, yaw + f.headShake, 0, "YXZ");
        q2.setFromEuler(e0);
        if (!f.lookInit) { f.lookQ.copy(q2); f.lookInit = true; }
        else f.lookQ.slerp(q2, 1 - Math.exp(-dt * 9));
        f.head.quaternion.copy(f.headRest).multiply(f.lookQ);
      }
      f.fig.updateMatrixWorld(true);
    }

    // ---- Walking along the lane graph ----
    const playerPos = new THREE.Vector3();
    function pathPoint(r, s, out) {
      const pts = r.pts;
      if (pts.length === 1) return out.set(pts[0][0], 0, pts[0][1]);
      let acc = 0;
      for (let i = 0; i < pts.length - 1; i++) {
        const dx = pts[i + 1][0] - pts[i][0], dz = pts[i + 1][1] - pts[i][1];
        const len = Math.hypot(dx, dz);
        if (s <= acc + len || i === pts.length - 2) {
          const t = clamp01((s - acc) / Math.max(1e-6, len));
          return out.set(pts[i][0] + dx * t, 0, pts[i][1] + dz * t);
        }
        acc += len;
      }
      return out;
    }
    // Returns true while the worker is still walking. endYaw: facing to settle into on arrival.
    function turnToward(yaw, target, t) {
      let dy = target - yaw;
      while (dy > Math.PI) dy -= Math.PI * 2;
      while (dy < -Math.PI) dy += Math.PI * 2;
      return yaw + dy * t;
    }
    function walk(f, from, to, u, endYaw, carrying) {
      const r = CW.route(from, to);
      if (r.len < 0.05) { pathPoint(r, 0, f.pos); f.yaw = endYaw; f.walking = 0; return false; }
      const startYaw = facingOf(from);
      const uu = clamp01(u);
      const s = r.len * (0.72 * uu + 0.28 * ease(uu));
      pathPoint(r, s, f.pos);
      pathPoint(r, Math.max(0, s - 0.22), v0);
      pathPoint(r, Math.min(r.len, s + 0.22), v1);
      let yaw = Math.atan2(v1.x - v0.x, v1.z - v0.z);
      // Keep to the right of the lane so two workers can pass each other.
      const edge = Math.min(1, s / 0.5, (r.len - s) / 0.5);
      const off = 0.16 * ease(edge);
      f.pos.x += -Math.cos(yaw) * off; f.pos.z += Math.sin(yaw) * off;
      // Step around the player.
      const pdx = f.pos.x - playerPos.x, pdz = f.pos.z - playerPos.z, pd = Math.hypot(pdx, pdz);
      if (pd < 0.75 && pd > 1e-4) { const push = (0.75 - pd) * 0.9; f.pos.x += pdx / pd * push; f.pos.z += pdz / pd * push; }
      const settle = ease(clamp01((s - (r.len - 0.45)) / 0.45));
      if (settle > 0) yaw = turnToward(yaw, endYaw, settle);
      const depart = 1 - ease(clamp01(s / 0.4));
      if (depart > 0) yaw = turnToward(yaw, startYaw, depart);
      f.yaw = yaw;
      f.walkPhase = s / 0.68 * Math.PI;
      f.walking = Math.min(1, s / 0.3, (r.len - s) / 0.3);
      f.pos.y = Math.abs(Math.sin(f.walkPhase)) * 0.018 * f.walking;
      f.lean = 0.04 + (carrying ? 0.03 : 0);
      f.twist = Math.sin(f.walkPhase) * 0.05 * f.walking * (carrying ? 0.3 : 1);
      f.look.set(f.pos.x + Math.sin(yaw) * 3, 1.35, f.pos.z + Math.cos(yaw) * 3);
      return uu < 1;
    }
    function facingOf(loc, w) {
      if (loc.indexOf("st:") === 0) return stations[loc.slice(3)].rotY;
      if (loc === "rack" || loc === "fg" || loc === "door") return Math.PI / 2;
      if (loc === "dyno") return Math.PI;
      if (loc === "outside") return Math.PI / 2;
      return 0;
    }
    // Body-space point (x left, y up, z forward) to world.
    function bodyPoint(f, x, y, z, out) {
      const s = Math.sin(f.yaw), c = Math.cos(f.yaw);
      return out.set(f.pos.x + x * c + z * s, f.pos.y + y, f.pos.z - x * s + z * c);
    }
    function arc(from, to, t, lift, out) {
      out.lerpVectors(from, to, t);
      out.y += Math.sin(Math.PI * t) * lift;
      return out;
    }
    function standAt(f, loc, w) {
      const p = L.points[loc];
      f.pos.set(p[0], 0, p[1]);
      f.yaw = facingOf(loc, w);
      f.walking = 0;
    }
    function carryHands(f, y, z, half) {
      bodyPoint(f, half, y, z, f.tL);
      bodyPoint(f, -half, y, z, f.tR);
      f.useL = true; f.useR = true;
    }
    function idleMotion(f, now, amount) {
      const t = now * 0.9 + f.seed;
      f.sway = Math.sin(t * 0.61) * 0.018 * amount + Math.sin(t * 0.23 + 1.3) * 0.012 * amount;
      f.twist += Math.sin(t * 0.37 + 0.7) * 0.03 * amount;
    }

    // ---- Unit drawing ----
    const unitPos = new THREE.Vector3(), unitQ = new THREE.Quaternion();
    const trayPos = new THREE.Vector3(), trayQ = new THREE.Quaternion();
    function partSeatWorld(idx, outPos, outQ) {
      const pi = partInfo[idx];
      outPos.copy(pi.seat).applyQuaternion(unitQ).add(unitPos);
      outQ.copy(unitQ).multiply(pi.seatQ);
    }
    function partSlotWorld(st, idx, outPos, outQ) {
      slotLocal(idx, a3);
      stToWorld(st, a3[0], a3[1] + partInfo[idx].restY, a3[2], outPos);
      outQ.setFromAxisAngle(UP, st.rotY + (H("slot", idx) - 0.5) * 0.5).multiply(partInfo[idx].restQ);
    }
    function partPocketWorld(idx, outPos, outQ) {
      pocketLocal(idx, a3);
      outPos.set(a3[0], a3[1] + partInfo[idx].restY, a3[2]).applyQuaternion(trayQ).add(trayPos);
      outQ.copy(trayQ).multiply(partInfo[idx].restQ);
    }
    function fixtureFrame(st) {
      stToWorld(st, P_FIX[0], P_FIX[1] + 0.02 + partInfo[1].restY, P_FIX[2], unitPos);
      unitQ.setFromAxisAngle(UP, st.rotY + Math.PI);
    }
    function drawWholeUnit(slot) {
      for (let idx = 1; idx <= 20; idx++) { partSeatWorld(idx, v4, q1); putPart(slot, idx, v4, q1); }
    }
    function hideUnit(slot) { for (let idx = 1; idx <= 20; idx++) hidePart(slot, idx); }
    function drawBenchUnit(slot, st, fitted, skipIdx) {
      fixtureFrame(st);
      for (let idx = 1; idx <= 20; idx++) {
        if (idx === skipIdx) continue;
        if (idx <= fitted) partSeatWorld(idx, v4, q1); else partSlotWorld(st, idx, v4, q1);
        putPart(slot, idx, v4, q1);
      }
    }
    function drawTray(slot, lidUnder, lidOn) {
      m0.compose(trayPos, trayQ, ONE);
      openTrays.setMatrixAt(slot, m0);
      if (lidOn) { v7.set(0, TRAY.h, 0).applyQuaternion(trayQ).add(trayPos); m0.compose(v7, trayQ, ONE); trayLids.setMatrixAt(slot, m0); }
      else if (lidUnder) { v7.set(0, -0.008, 0).applyQuaternion(trayQ).add(trayPos); m0.compose(v7, trayQ, ONE); trayLids.setMatrixAt(slot, m0); }
      else trayLids.setMatrixAt(slot, ZERO);
    }
    function tableTray(st) {
      stToWorld(st, P_TRAY[0], P_TRAY[1], P_TRAY[2], trayPos);
      trayQ.setFromAxisAngle(UP, st.rotY);
    }
    function placeTool(f, st, inHand, tipTarget, axisWorld, spin) {
      if (!f.tool) return;
      f.toolVisible = true;
      if (!inHand) {
        stToWorld(st, P_TOOL[0], P_TOOL[1], P_TOOL[2], f.tool.position);
        f.tool.rotation.set(0, st.rotY - 0.65, Math.PI * 0.5);
        return;
      }
      // Driver axis runs from the grip to the bolt head.
      f.tool.position.copy(tipTarget);
      q1.setFromUnitVectors(UP, v7.copy(axisWorld).negate());
      q2.setFromAxisAngle(UP, spin);
      f.tool.quaternion.copy(q1).multiply(q2);
    }

    // Per-task choreography. Sets the body, hand targets, look target and everything the worker handles.
    function animateWorker(state, w, f, now, dt) {
      const c = CW.findCrew(state, w.id);
      const st = stations[w.station] || stations.manual_assembly;
      const slot = f.slot;
      const span = w.t1 - w.t0;
      const u = span > 0 ? clamp01((now - w.t0) / span) : 1;
      const task = w.task;
      const unit = w.unit;
      const stLoc = "st:" + st.id;
      f.useL = false; f.useR = false; f.lean = 0.05; f.twist = 0; f.sway = 0; f.headNod = 0; f.headShake = 0;
      f.visible = task !== "off";
      f.toolVisible = false;
      f.boxOpen = -1; f.hasBox = false; f.boxQSet = false;
      let trayOnTable = !!w.trayOut;
      f.kitInHand = false; f.emptyInHand = false;
      let unitMode = "none";
      let fitted = unit ? unit.fitted : 0;
      let movingIdx = 0;
      if (!f.visible) { if (parts) hideUnit(slot); openTrays.setMatrixAt(slot, ZERO); trayLids.setMatrixAt(slot, ZERO); hideBox(FG_CAPACITY + slot); return; }

      const stand = L.points[stLoc];
      const walkMin = function (from, to) { return CW.route(from, to).len / CW.WALK_M_PER_GAME_MIN; };

      if (task === "arrive" || task === "leave") {
        walk(f, w.from, w.loc, u, facingOf(w.loc, w), false);
        if (unit) unitMode = "bench";
      } else if (task === "lunch" || task === "break" || task === "wait_kits") {
        // Walk to the station first if the task started somewhere else.
        const wm = walkMin(w.from, stLoc);
        const t = now - w.t0;
        if (unit) unitMode = "bench";
        if (t < wm) {
          walk(f, w.from, stLoc, t / wm, st.rotY, false);
        } else if (task === "lunch") {
          const out = walkMin(stLoc, "outside");
          const left = w.t1 - now;
          if (t - wm < out) walk(f, stLoc, "outside", (t - wm) / out, Math.PI / 2, false);
          else if (left < out) walk(f, "outside", stLoc, 1 - left / out, st.rotY, false);
          else f.visible = false;
        } else {
          standAt(f, stLoc, w);
          idleMotion(f, now, 1.6);
          if (task === "break") {
            // Step back half a pace and drink.
            const cyc = ((now - w.t0 - wm) / 3.2 + f.seed) % 1;
            const sip = seg(cyc, 0.1, 0.3) * (1 - seg(cyc, 0.5, 0.7));
            stToWorld(st, P_BOTTLE[0], P_BOTTLE[1] + 0.12, P_BOTTLE[2], v0);
            bodyPoint(f, -0.1, 1.5, 0.16, v1);
            const held = seg(u, 0.03, 0.09) * (1 - seg(u, 0.9, 0.97));
            bodyPoint(f, -0.2, 1.02, 0.22, v2);
            v3.lerpVectors(v2, v1, sip);
            arc(v0, v3, held, 0.05, f.tR);
            f.useR = true;
            f.bottleHeld = held > 0.5;
            f.headNod = -0.25 * sip;
            f.lean = 0.0;
            if (playerPos.distanceTo(f.pos) < 2.4) f.look.copy(playerPos); else bodyPoint(f, Math.sin(now * 0.5 + f.seed) * 1.5, 1.4, 2.5, f.look);
          } else {
            bodyPoint(f, 0.16, TY + 0.03, 0.2, f.tL); f.useL = true;
            bodyPoint(f, Math.sin(now * 0.31 + f.seed) * 2, 1.2, 2.5, f.look);
            if (playerPos.distanceTo(f.pos) < 2.2) f.look.copy(playerPos);
          }
        }
      } else if (task === "fetch_tray") {
        // Back to the bench for the empty tray.
        const lift = seg(u, 0.88, 1.0);
        walk(f, w.from, stLoc, u / 0.86, st.rotY, false);
        if (unit) unitMode = "bench";
        tableTray(st);
        if (u > 0.8) {
          v1.copy(trayPos);
          bodyPoint(f, 0, 1.0, 0.3, v0);
          arc(v1, v0, lift, 0.03, trayPos);
          v4.set(TRAY.w / 2 - 0.01, TRAY.h * 0.5, 0).applyQuaternion(trayQ);
          f.tL.copy(trayPos).add(v4); v4.x = -v4.x; v4.z = -v4.z; f.tR.copy(trayPos).add(v4);
          f.useL = true; f.useR = true;
          f.look.copy(v1);
        }
        drawTray(slot, true, false);
        trayOnTable = false; f.emptyInHand = true;
      } else if (task === "to_rack") {
        walk(f, w.from, "rack", u, facingOf("rack"), !!w.carryEmpty);
        if (w.carryEmpty) {
          bodyPoint(f, 0, 1.0, 0.3, trayPos);
          trayQ.setFromAxisAngle(UP, f.yaw);
          v4.set(TRAY.w / 2 - 0.01, TRAY.h * 0.5, 0).applyQuaternion(trayQ);
          f.tL.copy(trayPos).add(v4); v4.x = -v4.x; v4.z = -v4.z; f.tR.copy(trayPos).add(v4);
          f.useL = true; f.useR = true;
          drawTray(slot, true, false);
          f.emptyInHand = true;
        }
      } else if (task === "pick_kit") {
        standAt(f, "rack", w);
        kitSlotPos(Math.max(0, (state.rawKits || 1) - 1), v0);
        v0.y += TRAY.h * 0.5;
        // With an empty tray in hand, set it on the bottom shelf first.
        const e = w.carryEmpty ? 0.34 : 0;
        const uk = clamp01((u - e) / (1 - e));
        const reach = seg(uk, 0.05, 0.5), pull = seg(uk, 0.6, 1.0);
        if (!(w.carryEmpty && u < e)) f.pos.z += (v0.z - f.pos.z) * seg(uk, 0.0, 0.3) * (1 - seg(uk, 0.75, 1.0));
        if (w.carryEmpty && u < e) {
          const put = seg(u, 0.02, 0.26), rel = seg(u, 0.27, 0.34);
          emptySlotPos(emptiesOnRack(state), v2);
          // Side step to square up with the shelf column.
          f.pos.z += (v2.z - f.pos.z) * put * (1 - rel);
          bodyPoint(f, 0, 1.0, 0.3, v1);
          arc(v1, v2, put, 0.02, trayPos);
          trayQ.setFromAxisAngle(UP, lerp(f.yaw, L.rack.rotY, put));
          v4.set(TRAY.w / 2 - 0.01, TRAY.h * 0.5, 0).applyQuaternion(trayQ);
          f.tL.copy(trayPos).add(v4); v4.x = -v4.x; v4.z = -v4.z; f.tR.copy(trayPos).add(v4);
          if (rel > 0) { bodyPoint(f, 0.15, 1.1, 0.16, v3); f.tL.lerp(v3, rel); bodyPoint(f, -0.15, 1.1, 0.16, v3); f.tR.lerp(v3, rel); }
          f.useL = true; f.useR = true;
          f.look.copy(v2);
          drawTray(slot, true, false);
          f.emptyInHand = true;
        } else {
        bodyPoint(f, 0, 1.02, 0.3, v1);
        bodyPoint(f, 0, 1.1, 0.16, v2);
        v3.lerpVectors(v2, v0, reach);
        if (pull > 0) arc(v0, v1, pull, 0.04, v3);
        q0.setFromAxisAngle(UP, pull > 0 ? lerp(L.rack.rotY, f.yaw, pull) : L.rack.rotY);
        v4.set(TRAY.w / 2 - 0.01, 0, 0).applyQuaternion(q0);
        f.tL.copy(v3).add(v4); f.tR.copy(v3).sub(v4);
        f.useL = true; f.useR = true;
        f.look.copy(v0);
        f.kitInHand = pull > 0;
        if (f.kitInHand) { f.kitPos.copy(v3); f.kitPos.y -= TRAY.h * 0.5; f.kitYaw = lerp(L.rack.rotY, f.yaw, pull); }
        }
      } else if (task === "carry_kit") {
        const setDown = seg(u, 0.86, 1.0);
        walk(f, "rack", stLoc, u / 0.86, st.rotY, true);
        bodyPoint(f, 0, 1.0, 0.3, v0);
        tableTray(st);
        v1.copy(trayPos);
        arc(v0, v1, setDown, 0.03, trayPos);
        trayQ.setFromAxisAngle(UP, lerp(f.yaw, st.rotY, setDown));
        v4.set(TRAY.w / 2 - 0.01, TRAY.h * 0.5, 0).applyQuaternion(trayQ);
        f.tL.copy(trayPos).add(v4);
        v4.x = -v4.x; v4.z = -v4.z;
        f.tR.copy(trayPos).add(v4);
        f.useL = true; f.useR = true;
        if (setDown > 0) f.look.copy(v1);
        drawTray(slot, false, true);
        trayOnTable = false;
        unitMode = "hidden";
      } else if (task === "layout") {
        standAt(f, stLoc, w);
        tableTray(st);
        const lidOff = seg(u, 0.02, 0.12);
        // Lid comes off and goes under the tray, then four handfuls of five parts move to the mat.
        const g = Math.min(3, Math.floor(Math.max(0, u - 0.14) / 0.215));
        const gu = clamp01((u - 0.14 - g * 0.215) / 0.215);
        unitMode = "layout";
        f.layoutG = u < 0.14 ? -1 : g; f.layoutU = gu; f.lidOff = lidOff;
        stToWorld(st, N_L[0], N_L[1], N_L[2], v5);
        stToWorld(st, P_TRAY[0] + 0.1, P_TRAY[1] + TRAY.h, P_TRAY[2], v6);
        if (u < 0.14) {
          arc(v5, v6, seg(u, 0.0, 0.05) * (1 - seg(u, 0.11, 0.14)), 0.03, f.tL); f.useL = true;
          f.look.copy(trayPos);
        } else {
          f.tL.copy(v6); f.tL.y -= 0.01; f.useL = true;
          stToWorld(st, P_TRAY[0], P_TRAY[1] + 0.05, P_TRAY[2] - 0.07 + g * 0.048, v0);
          stToWorld(st, -0.15 - 2 * 0.074, TY + 0.06, -0.21 + g * 0.074, v1);
          const a = seg(gu, 0.0, 0.3), b = seg(gu, 0.36, 0.78), cdone = seg(gu, 0.84, 1.0);
          stToWorld(st, N_R[0], N_R[1], N_R[2], v2);
          if (gu < 0.33) arc(g === 0 ? v2 : v1, v0, a, 0.05, f.tR);
          else if (gu < 0.82) arc(v0, v1, b, 0.07, f.tR);
          else f.tR.copy(v1), f.tR.y += cdone * 0.04;
          f.useR = true;
          f.look.copy(f.tR);
          f.handful = gu >= 0.3 && gu < 0.8 ? b : -1;
        }
        f.twist = 0.1 * (f.useR ? (f.tR.x - f.pos.x) * st.cos - (f.tR.z - f.pos.z) * st.sin : 0);
      } else if (task === "fit" || task === "torque" || task === "rework" || task === "pack") {
        standAt(f, stLoc, w);
        fixtureFrame(st);
        stToWorld(st, N_R[0], N_R[1], N_R[2], v5);
        stToWorld(st, N_L[0], N_L[1], N_L[2], v6);
        f.tR.copy(v5); f.tL.copy(v6); f.useL = true; f.useR = true;
        f.look.copy(unitPos);
        unitMode = "bench";
        idleMotion(f, now, 0.5);
        if (task === "fit") {
          const idx = w.part, pi = partInfo[idx];
          movingIdx = idx;
          partSlotWorld(st, idx, v0, q1);
          partSeatWorld(idx, v1, q2);
          v2.copy(pi.axis).applyQuaternion(unitQ);
          v3.copy(v1).addScaledVector(v2, 0.055);
          if (v3.y < v1.y) v3.y = v1.y;
          let ins;
          if (w.fumble) {
            // First try binds; back off and seat it again.
            const first = seg(u, 0.42, 0.56) * 0.55, back = seg(u, 0.58, 0.68) * 0.5, second = seg(u, 0.72, 0.9);
            ins = first - back + second * (1 - first + back);
          } else ins = seg(u, 0.5, 0.84);
          const reach = seg(u, 0.0, 0.2), carry = seg(u, w.fumble ? 0.22 : 0.25, w.fumble ? 0.4 : 0.48);
          const jx = (H(w.id, w.variant, "jx") - 0.5) * 0.02;
          const lift = 0.05 + (w.variant % 7) * 0.004;
          const grabbed = u > 0.2, released = u > (w.fumble ? 0.92 : 0.87);
          if (!grabbed) { v4.copy(v0); v4.y += 0.012; arc(v5, v4, reach, 0.05, f.tR); f.partPos = v0; q3.copy(q1); }
          else {
            // Part pose: rest -> approach point -> seat along the insertion axis.
            const turn = pi.threaded ? (1 - ins) * pi.turns * Math.PI * 2 : 0;
            if (carry < 1) { arc(v0, v3, carry, lift, v4); v4.x += jx * Math.sin(Math.PI * carry); q3.copy(q1).slerp(q2, carry); }
            else { v4.lerpVectors(v3, v1, ins); q3.copy(q2); }
            if (turn) { q0.setFromAxisAngle(v2, turn); q3.premultiply(q0); }
            if (released) { v4.copy(v1); q3.copy(q2); }
            f.partPos = v4;
            if (!released) { f.tR.copy(v4).addScaledVector(v2, 0.022); f.tR.y += 0.008; }
            else { v7.copy(v1).addScaledVector(v2, 0.03); arc(v7, v5, seg(u, w.fumble ? 0.92 : 0.87, 1.0), 0.03, f.tR); }
          }
          putPart(slot, idx, f.partPos, q3);
          // The left hand steadies the housing, or helps carry it when the housing itself is the part.
          if (idx === 1) {
            v7.set(st.cos * 0.07, 0.01, -st.sin * 0.07);
            f.tL.copy(f.partPos).add(v7); f.tR.copy(f.partPos).sub(v7);
            if (released) { v7.copy(f.tL); arc(v7, v6, seg(u, 0.87, 1.0), 0.03, f.tL); }
          } else {
            v7.copy(unitPos); v7.x += st.cos * 0.062; v7.z += -st.sin * 0.062; v7.y += 0.022;
            const hold = seg(u, 0.05, 0.2) * (1 - seg(u, 0.9, 1.0));
            f.tL.lerpVectors(v6, v7, Math.max(hold, 0.75));
          }
          f.look.copy(f.partPos);
          if (playerPos.distanceTo(f.pos) < 1.3 && (w.variant % 5) === 0 && u > 0.9) f.look.copy(playerPos);
        } else if (task === "torque") {
          const idx = w.part, pi = partInfo[idx];
          partSeatWorld(idx, v1, q2);
          v2.copy(pi.axis).applyQuaternion(unitQ);
          stToWorld(st, P_TOOL[0], P_TOOL[1] + 0.02, P_TOOL[2], v0);
          v3.copy(v1).addScaledVector(v2, 0.016);
          const take = seg(u, 0.0, 0.14), toBolt = seg(u, 0.16, 0.34), back = seg(u, 0.8, 0.94), away = seg(u, 0.94, 1.0);
          const strokes = w.fumble ? 5 : 3 + (w.variant % 2);
          const su = clamp01((u - 0.36) / 0.42);
          const click = Math.sin(su * strokes * Math.PI);
          const inHand = u > 0.14 && u < 0.94;
          if (u < 0.16) arc(v5, v0, take, 0.04, f.tR);
          else if (u < 0.8) { arc(v0, v3, toBolt, 0.06, v4); f.tR.copy(v4).addScaledVector(v2, 0.105); f.tR.y += 0.012 * Math.abs(click); }
          else if (u < 0.94) { arc(v3, v0, back, 0.06, v4); f.tR.copy(v4).addScaledVector(v2, 0.105 * (1 - back)); }
          else arc(v0, v5, away, 0.04, f.tR);
          placeTool(f, st, inHand, u < 0.8 ? v4 : v4, v2, su * strokes * 1.4);
          if (!inHand) placeTool(f, st, false);
          v7.copy(unitPos); v7.x += st.cos * 0.062; v7.z += -st.sin * 0.062; v7.y += 0.022;
          f.tL.copy(v7);
          f.look.copy(v1);
          f.lean += 0.03 * Math.abs(click);
        } else if (task === "rework") {
          // Pull the cover parts, reseat the O-ring, refit. Parts 15..19 come off in reverse and go back on.
          const seq = [19, 18, 17, 16, 15];
          const phase = u < 0.38 ? 0 : (u < 0.56 ? 1 : 2);
          f.reworkPhase = phase;
          let k, ku, idx, off;
          if (phase === 0) { k = Math.min(4, Math.floor(u / 0.076)); ku = clamp01((u - k * 0.076) / 0.076); idx = seq[k]; off = true; }
          else if (phase === 2) { k = Math.min(4, Math.floor((u - 0.56) / 0.088)); ku = clamp01((u - 0.56 - k * 0.088) / 0.088); idx = seq[4 - k]; off = false; }
          f.reworkK = k; f.reworkOff = off;
          if (phase === 1) {
            partSeatWorld(15, v1, q2);
            const wig = Math.sin((u - 0.38) / 0.18 * Math.PI * 4) * 0.006;
            f.tR.copy(v1); f.tR.y += 0.02 + wig; f.tR.x += wig;
            f.look.copy(v1);
            movingIdx = -1;
          } else {
            const pi = partInfo[idx];
            partSlotWorld(st, idx, v0, q1);
            partSeatWorld(idx, v1, q2);
            v2.copy(pi.axis).applyQuaternion(unitQ);
            v3.copy(v1).addScaledVector(v2, 0.055);
            const tt = off ? 1 - ku : ku;
            const carry = seg(tt, 0.15, 0.55), ins = seg(tt, 0.6, 0.95);
            if (carry < 1) { arc(v0, v3, carry, 0.05, v4); q3.copy(q1).slerp(q2, carry); } else { v4.lerpVectors(v3, v1, ins); q3.copy(q2); }
            putPart(slot, idx, v4, q3);
            f.tR.copy(v4).addScaledVector(v2, 0.022);
            f.look.copy(v4);
            movingIdx = idx;
          }
          v7.copy(unitPos); v7.x += st.cos * 0.062; v7.z += -st.sin * 0.062; v7.y += 0.022;
          f.tL.copy(v7);
        } else if (task === "pack") {
          // Box from the supply stack, valve into the foam, flaps closed, taped.
          stToWorld(st, P_SUPPLY[0], P_SUPPLY[1] + 0.012, P_SUPPLY[2], v0);
          stToWorld(st, P_PACK[0], P_PACK[1], P_PACK[2], v1);
          const fetch = seg(u, 0.0, 0.1), bring = seg(u, 0.12, 0.3);
          arc(v0, v1, bring, 0.1, v2);
          f.boxPos.copy(v2); f.hasBox = true;
          f.boxYaw = st.rotY + lerp(0.05, 0, bring);
          f.boxOpen = 1 - seg(u, 0.56, 0.74);
          f.boxTape = seg(u, 0.82, 0.92);
          if (u < 0.32) {
            v3.copy(v2); v3.y += BOX.h; v3.x += st.cos * 0.1; v3.z -= st.sin * 0.1;
            arc(v6, v3, fetch, 0.06, f.tL);
          } else f.tL.copy(v1), f.tL.y += BOX.h * 0.6, f.tL.x += st.cos * 0.11, f.tL.z -= st.sin * 0.11;
          // Valve travels from the fixture into the box.
          const lift = seg(u, 0.32, 0.54);
          v3.copy(v1); v3.y += 0.02 + partInfo[1].restY + 0.01;
          v4.copy(unitPos);
          if (u >= 0.3) { arc(v4, v3, lift, 0.2, unitPos); }
          if (u < 0.3) { arc(v5, v4, seg(u, 0.2, 0.3), 0.04, f.tR); f.tR.y += 0.03; }
          else if (u < 0.56) { f.tR.copy(unitPos); f.tR.y += 0.035; }
          else if (u < 0.76) {
            const fl = seg(u, 0.56, 0.74);
            f.tR.copy(v1); f.tR.y += BOX.h + 0.08 * (1 - fl) + 0.01; f.tR.x -= st.sin * 0.06 * (1 - fl); f.tR.z -= st.cos * 0.06 * (1 - fl);
            f.tL.copy(v1); f.tL.y += BOX.h + 0.08 * (1 - fl) + 0.01; f.tL.x += st.sin * 0.06 * (1 - fl); f.tL.z += st.cos * 0.06 * (1 - fl);
          } else {
            stToWorld(st, P_GUN[0], P_GUN[1] + 0.07, P_GUN[2], v3);
            const gs = seg(u, 0.76, 0.82), sw = seg(u, 0.82, 0.92), gb = seg(u, 0.93, 1.0);
            v4.copy(v1); v4.y += BOX.h + 0.07; v4.x += st.cos * (BOX.w / 2) * (1 - 2 * sw); v4.z -= st.sin * (BOX.w / 2) * (1 - 2 * sw);
            if (u < 0.82) arc(f.tR.copy(v1).setY(v1.y + BOX.h + 0.02), v3, gs, 0.05, f.tR);
            else if (u < 0.93) f.tR.copy(v4);
            else arc(v4, v3, gb, 0.05, f.tR);
            f.gunHeld = u > 0.81 && u < 0.985;
            if (f.gunHeld) { f.gunPos.copy(f.tR); f.gunPos.y -= 0.07; }
          }
          unitMode = u < 0.62 ? "whole" : "hidden";
          f.look.copy(u < 0.3 ? v2 : (u < 0.56 ? unitPos : v1));
        }
      } else if (task === "to_dyno" || task === "to_pack" || task === "to_bench" || task === "stage") {
        const dest = w.loc;
        const isBox = task === "stage";
        const pickEnd = 0.1, placeStart = isBox ? 0.84 : 0.88;
        walk(f, w.from, dest, (u - pickEnd) / (placeStart - pickEnd), facingOf(dest, w), true);
        // Where the load starts and ends.
        if (w.from === "dyno") v0.set(L.dynoMount[0], L.dynoMount[1], L.dynoMount[2]);
        else if (isBox) stToWorld(st, P_PACK[0], P_PACK[1], P_PACK[2], v0);
        else { fixtureFrame(st); v0.copy(unitPos); }
        if (dest === "dyno") v1.set(L.dynoMount[0], L.dynoMount[1], L.dynoMount[2]);
        else if (isBox) fgSlot(Math.min(FG_CAPACITY - 1, state.finishedUnits || 0), v1, q3);
        else { fixtureFrame(st); v1.copy(unitPos); }
        const up = seg(u, 0.02, pickEnd), down = seg(u, placeStart, 0.97);
        if (isBox) f.pos.z += (v1.z - f.pos.z) * seg(u, placeStart - 0.08, placeStart + 0.04);
        bodyPoint(f, 0, isBox ? 0.98 : 1.04, isBox ? 0.3 : 0.27, v2);
        if (u < pickEnd) arc(v0, v2, up, 0.05, v3);
        else if (u < placeStart) v3.copy(v2);
        else arc(v2, v1, down, 0.05, v3);
        const half = isBox ? BOX.w / 2 + 0.005 : 0.04;
        const yawLoad = u < pickEnd ? lerp(isBox ? st.rotY : facingOf(w.from, w), f.yaw, up) : (u < placeStart ? f.yaw : lerp(f.yaw, isBox ? L.fgRack.rotY : facingOf(dest, w), down));
        v4.set(Math.cos(yawLoad) * half, isBox ? BOX.h * 0.45 : 0, -Math.sin(yawLoad) * half);
        f.tL.copy(v3).add(v4); f.tR.copy(v3).sub(v4);
        f.useL = true; f.useR = true;
        if (u > 0.985) { bodyPoint(f, 0.16, 1.0, 0.2, f.tL); bodyPoint(f, -0.16, 1.0, 0.2, f.tR); }
        if (u < pickEnd) f.look.copy(v0); else if (u > placeStart) f.look.copy(v1);
        if (isBox) {
          f.boxPos.copy(v3); f.hasBox = true; f.boxYaw = yawLoad; f.boxOpen = 0; f.boxTape = 1;
          if (u >= placeStart) { q0.setFromAxisAngle(UP, yawLoad); q0.slerp(q3, down); f.boxQ.copy(q0); f.boxQSet = true; }
          unitMode = "hidden";
        } else {
          unitPos.copy(v3);
          const targetYaw = dest === "dyno" ? 0 : st.rotY + Math.PI;
          const fromYaw = w.from === "dyno" ? 0 : st.rotY + Math.PI;
          unitQ.setFromAxisAngle(UP, u < pickEnd ? lerp(fromYaw, f.yaw + Math.PI / 2, up) : (u < placeStart ? f.yaw + Math.PI / 2 : lerp(f.yaw + Math.PI / 2, targetYaw, down)));
          unitMode = "whole";
        }
      } else if (task === "dyno_mount" || task === "dyno_run" || task === "dyno_read") {
        standAt(f, "dyno", w);
        unitPos.set(L.dynoMount[0], L.dynoMount[1], L.dynoMount[2]);
        unitQ.identity();
        unitMode = "whole";
        const gauge = opts.dynoGauge || [-0.698, 1.068, -2.3265];
        v0.set(gauge[0], gauge[1], gauge[2]);
        bodyPoint(f, 0.2, 0.95, 0.24, v5);
        bodyPoint(f, -0.2, 0.95, 0.24, v6);
        if (task === "dyno_mount") {
          const clampOn = seg(u, 0.05, 0.3), hose = seg(u, 0.42, 0.62), knob = seg(u, 0.72, 0.88), rel = seg(u, 0.92, 1.0);
          v1.copy(unitPos); v1.x += 0.05; v1.y += 0.03;
          v2.copy(unitPos); v2.x -= 0.07; v2.y += 0.01;
          v3.copy(v0); v3.y -= 0.07; v3.z += 0.05;
          f.tL.lerpVectors(v5, v1, clampOn * (1 - rel)); f.useL = true;
          if (u < 0.66) f.tR.lerpVectors(v6, v2, hose); else arc(v2, v3, knob, 0.04, f.tR);
          if (rel > 0) f.tR.lerp(v6, rel);
          f.useR = true;
          f.look.copy(u < 0.66 ? unitPos : v0);
        } else if (task === "dyno_run") {
          idleMotion(f, now, 1.4);
          f.tL.copy(v5); f.tL.y = 0.93; f.useL = true;
          const glance = Math.sin(now * 0.8 + f.seed) > 0.55;
          f.look.copy(glance ? unitPos : v0);
          if (playerPos.distanceTo(f.pos) < 1.6 && Math.sin(now * 0.33 + f.seed) > 0.8) f.look.copy(playerPos);
          f.lean = 0.08;
        } else {
          const fail = !!c && CW.dynoWillFail(w, c);
          f.lean = 0.08 + 0.14 * seg(u, 0.0, 0.3) * (1 - seg(u, 0.8, 1.0));
          f.look.copy(v0);
          f.tL.copy(v5); f.tL.y = 0.93; f.useL = true;
          const r = clamp01((u - 0.5) / 0.4);
          if (fail) f.headShake = Math.sin(r * Math.PI * 4) * 0.22 * Math.sin(r * Math.PI);
          else f.headNod = Math.sin(r * Math.PI * 2) * 0.1 * Math.sin(r * Math.PI);
        }
      }

      // ---- Things on and around the station ----
      if (parts) {
        if (unitMode === "whole") drawWholeUnit(slot);
        else if (unitMode === "bench" && unit) drawBenchUnit(slot, st, fitted, movingIdx > 0 ? movingIdx : 0);
        else if (unitMode === "layout") {
          for (let idx = 1; idx <= 20; idx++) {
            const row = Math.floor((idx - 1) / 5);
            if (f.lidOff < 0.5 && f.layoutG < 0) { hidePart(slot, idx); continue; }
            if (row < f.layoutG) { partSlotWorld(st, idx, v4, q1); }
            else if (row === f.layoutG && f.layoutU >= 0.3) {
              partPocketWorld(idx, v0, q2);
              partSlotWorld(st, idx, v1, q1);
              const b = seg(f.layoutU, 0.36, 0.78);
              if (f.layoutU < 0.8) { arc(v0, v1, b, 0.075, v4); q1.copy(q2).slerp(q1, b); }
              else v4.copy(v1);
            } else partPocketWorld(idx, v4, q1);
            putPart(slot, idx, v4, q1);
          }
        } else if (unitMode !== "bench" || !unit) hideUnit(slot);
      }
      if (f.emptyInHand) {
        // Drawn where the hands carry it.
      } else if (task === "pick_kit") {
        // The top tote leaves the rack with the hands; drawn as this worker's tray with its lid on.
        if (f.kitInHand) { trayPos.copy(f.kitPos); trayQ.setFromAxisAngle(UP, f.kitYaw); drawTray(slot, false, true); }
        else { openTrays.setMatrixAt(slot, ZERO); trayLids.setMatrixAt(slot, ZERO); }
      } else if (task === "layout") {
        tableTray(st);
        if (f.lidOff < 1 && f.lidOff > 0) {
          drawTray(slot, false, false);
          v7.set(0, TRAY.h + 0.06 * Math.sin(Math.PI * f.lidOff), 0.26 * f.lidOff).applyQuaternion(trayQ).add(trayPos);
          m0.compose(v7, trayQ, ONE); trayLids.setMatrixAt(slot, m0);
        } else drawTray(slot, f.lidOff >= 1, f.lidOff <= 0);
      } else if (task !== "carry_kit") {
        if (trayOnTable) { tableTray(st); drawTray(slot, true, false); }
        else { openTrays.setMatrixAt(slot, ZERO); trayLids.setMatrixAt(slot, ZERO); }
      }
      // Shipping box in progress
      const bi = FG_CAPACITY + slot;
      if ((task === "pack" || task === "stage") && f.hasBox) {
        if (task === "stage" && f.boxQSet) q0.copy(f.boxQ); else q0.setFromAxisAngle(UP, f.boxYaw);
        drawBox(bi, f.boxPos, q0, f.boxOpen, f.boxTape);
      } else if (unit && w.step === CW.PLAN.length - 1 && task !== "stage") {
        // Packed and waiting on the bench (shift ended or break between pack and stage).
        stToWorld(st, P_PACK[0], P_PACK[1], P_PACK[2], v0);
        q0.setFromAxisAngle(UP, st.rotY);
        drawBox(bi, v0, q0, 0, 1);
        if (parts) hideUnit(slot);
      } else hideBox(bi);
      // Tool and tape gun rest on the table unless held
      if (f.tool && task !== "torque") placeTool(f, st, false);
      q0.setFromAxisAngle(UP, st.rotY + 0.4);
      if (task === "pack" && f.gunHeld) m0.compose(f.gunPos, q0.setFromAxisAngle(UP, st.rotY + Math.PI / 2), ONE);
      else m0.compose(stToWorld(st, P_GUN[0], P_GUN[1], P_GUN[2], v0), q0, ONE);
      tapeGuns.setMatrixAt(st.index, m0);
      q0.setFromAxisAngle(UP, st.rotY);
      if (task === "break" && f.bottleHeld) { v0.copy(f.tR); v0.y -= 0.12; m0.compose(v0, q0, ONE); }
      else m0.compose(stToWorld(st, P_BOTTLE[0], P_BOTTLE[1], P_BOTTLE[2], v0), q0, ONE);
      bottles.setMatrixAt(st.index, m0);
      f.gunHeld = false; f.bottleHeld = false;
      void dt;
    }

    // ---- House door swings open for anyone walking through it ----
    let door = null, doorRestY = 0, doorOpen = 0;
    function updateDoor(dt) {
      if (door === null) {
        // The procedural fallback garage and the GLB garage both name their door; use the one that is shown.
        door = false;
        opts.scene.traverse(function (o) {
          if (o.name !== L.houseDoor) return;
          let shown = true;
          for (let p = o; p; p = p.parent) if (!p.visible) shown = false;
          if (shown) door = o;
        });
        if (door) { doorRestY = door.rotation.y; door.userData.dynamic = true; door.userData.noStaticMerge = true; }
      }
      if (!door) return;
      let want = 0;
      const dp = L.points.door;
      for (const id in figures) {
        const f = figures[id];
        if (f.visible && Math.hypot(f.pos.x - (dp[0] + 0.35), f.pos.z - dp[1]) < 0.85) want = 1;
      }
      doorOpen += (want - doorOpen) * (1 - Math.exp(-dt * 6));
      door.rotation.y = doorRestY + doorOpen * (opts.doorSwing || -1.45);
    }

    let lastKits = -1, lastFinished = -1, lastEmpties = -1, lastCartons = -1;
    function syncStock(state) {
      const cw = state.crewWork;
      let kits = Math.min(KIT_CAPACITY, state.rawKits || 0);
      // A tote being pulled is drawn with the worker, not on the rack.
      let pulling = 0;
      if (cw) for (let i = 0; i < cw.order.length; i++) { const f = figures[cw.order[i]]; if (f && f.kitInHand && cw.workers[cw.order[i]].task === "pick_kit") pulling++; }
      const shown = Math.max(0, kits - pulling);
      const cartons = Math.min(8, Math.ceil(Math.max(0, (state.rawKits || 0) - KIT_CAPACITY) / 5));
      if (cartons !== lastCartons) {
        lastCartons = cartons;
        for (let i = 0; i < 8; i++) {
          if (i < cartons) {
            rackSlot(L.rack, -0.58 - (H("carton", i) - 0.5) * 0.03, Math.floor(i / 2) * 0.3, (i % 2) * 0.3 - 0.06, v0);
            q0.setFromAxisAngle(UP, L.rack.rotY + Math.PI / 2 + (H("carton", i, "r") - 0.5) * 0.12);
            m0.compose(v0, q0, ONE); kitCartons.setMatrixAt(i, m0);
          } else kitCartons.setMatrixAt(i, ZERO);
        }
        kitCartons.instanceMatrix.needsUpdate = true;
      }
      if (shown !== lastKits) {
        lastKits = shown;
        for (let i = 0; i < KIT_CAPACITY; i++) {
          if (i < shown) { kitSlotPos(i, v0); q0.setFromAxisAngle(UP, L.rack.rotY + (H("kit", i) - 0.5) * 0.05); m0.compose(v0, q0, ONE); rackTotes.setMatrixAt(i, m0); }
          else rackTotes.setMatrixAt(i, ZERO);
        }
        rackTotes.instanceMatrix.needsUpdate = true;
      }
      const empties = emptiesOnRack(state);
      if (empties !== lastEmpties) {
        lastEmpties = empties;
        q0.setFromAxisAngle(UP, L.rack.rotY);
        for (let i = 0; i < 8; i++) {
          if (i < empties) { emptySlotPos(i, v0); m0.compose(v0, q0, ONE); rackEmpties.setMatrixAt(i, m0); } else rackEmpties.setMatrixAt(i, ZERO);
        }
        rackEmpties.instanceMatrix.needsUpdate = true;
      }
      const fin = Math.min(FG_CAPACITY, Math.max(0, state.finishedUnits || 0));
      if (fin !== lastFinished) {
        lastFinished = fin;
        for (let i = 0; i < FG_CAPACITY; i++) {
          if (i < fin) { fgSlot(i, v0, q0); drawBox(i, v0, q0, 0, 1); } else hideBox(i);
        }
      }
    }

    function tick(dt, state, now, camera) {
      if (!state) return;
      if (!parts) buildParts();
      setStaticStationProps(state);
      if (camera) playerPos.set(camera.position.x, 0, camera.position.z);
      const cw = state.crewWork;
      const active = !!cw && cw.order.length > 0;
      group.visible = active || (state.finishedUnits || 0) > 0 || (state.rawKits || 0) > 0;
      if (cw) {
        for (const id in figures) if (!cw.workers[id]) dropFigure(id);
        for (let i = 0; i < cw.order.length; i++) {
          const w = cw.workers[cw.order[i]];
          const c = CW.findCrew(state, w.id);
          if (!c) continue;
          const f = ensureFigure(c);
          if (!f) continue;
          animateWorker(state, w, f, now, dt);
          poseFigure(f, dt);
        }
      } else {
        for (const id in figures) dropFigure(id);
      }
      syncStock(state);
      updateDoor(dt);
      if (parts) flushParts();
      openTrays.instanceMatrix.needsUpdate = true;
      trayLids.instanceMatrix.needsUpdate = true;
      tapeGuns.instanceMatrix.needsUpdate = true;
      bottles.instanceMatrix.needsUpdate = true;
      flagBoxes();
    }

    function getVisible() {
      let boxes = 0;
      const arr = fgBoxes.instanceMatrix.array;
      for (let i = 0; i < FG_CAPACITY; i++) if (arr[i * 16] !== 0 || arr[i * 16 + 5] !== 0 || arr[i * 16 + 10] !== 0) boxes++;
      let totes = 0;
      const ta = rackTotes.instanceMatrix.array;
      for (let i = 0; i < KIT_CAPACITY; i++) if (ta[i * 16] !== 0 || ta[i * 16 + 5] !== 0 || ta[i * 16 + 10] !== 0) totes++;
      const workers = {};
      for (const id in figures) {
        const f = figures[id];
        workers[id] = {
          visible: f.visible, x: Number(f.pos.x.toFixed(3)), z: Number(f.pos.z.toFixed(3)), yaw: Number(f.yaw.toFixed(3)),
          gripL: f.armL ? f.armL.grip.toArray() : null, gripR: f.armR ? f.armR.grip.toArray() : null,
          targetL: f.tL.toArray(), targetR: f.tR.toArray(), useL: f.useL, useR: f.useR,
          armReach: f.armR ? Number((f.armR.a + f.armR.b).toFixed(3)) : 0
        };
      }
      const doorInfo = door ? { found: true, open: Number(doorOpen.toFixed(3)), name: door.name, type: door.type, pos: door.position.toArray(), parent: door.parent ? door.parent.name : "" } : { found: false };
      return { finishedBoxes: boxes, rackTotes: totes, partsReady: !!parts, door: doorInfo, workers: workers };
    }

    function dispose() {
      for (const id in figures) dropFigure(id);
      if (door) door.rotation.y = doorRestY;
      group.traverse(function (o) { if (o.isInstancedMesh) o.dispose(); });
      opts.scene.remove(group);
      ownedGeo.forEach(function (g) { g.dispose(); });
      ownedMat.forEach(function (m) { m.dispose(); });
    }

    return { group: group, tick: tick, getVisible: getVisible, dispose: dispose };
  }

  root.EPIPHANY_CREW_WORK_3D = { create: create };
})(typeof window !== "undefined" ? window : globalThis);
