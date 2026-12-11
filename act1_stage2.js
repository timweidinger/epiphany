/* Epiphany Act 1, "The Discovery", stage 2 (beats 7 to 10): the service manual, the cool-down and drain,
 * the removal of the valve, and sawing it open in the vise. Builds on the kit from act1_discovery.js.
 * Every part here is a stand-in until epi-garage's named nodes land (see ACT1_STORY.md section 11a).
 */
(function () {
  "use strict";
  if (!window.EPIPHANY_ACT1) return;

  // World positions, measured by raycasting the garage model.
  const Q = {
    manualShelf: [2.32, 1.411, -2.6], manualBench: [1.06, 0.903, -2.27],
    stool: [0.3, 0, -1.62],
    sit: { pos: [0.3, 0.98, -1.58], look: [0.55, 1.75, -3.1] },
    manifold: [-1.5, 0.93, -1.02],
    panStart: [-0.95, 0.006, -2.0], panUnder: [-1.2, 0.006, -1.72],
    cock: [-1.2, 0.205, -1.655],
    drain: { pos: [-0.66, 0.3, -2.05], look: [-1.2, 0.1, -1.74] },
    bay: { pos: [-1.27, 1.13, -1.0], look: [-1.645, 0.822, -1.24] },
    // Tools and bolts lie on the passenger fender, next to the engine bay; heights come from the model.
    driver: [-0.77, 0, -0.6], ratchet: [-0.77, 0, -0.45],
    boltRest: [[-0.78, 0, -0.74], [-0.76, 0, -0.78]],
    vise: [-1.05, 0.9, -2.235], jawFace: -2.17, jawOpen: 0.08, jawShut: 0.019, jawTop: 1.05,
    viseView: { pos: [-0.62, 1.42, -1.74], look: [-1.0, 1.02, -2.16] },
    saw: [-0.62, 1.82, -3.085],
    rag: [-0.892, 0.9004, -2.215] // folded on the clear oak patch between the vise, dyno rig, and calipers
  };

  // Q was measured on the old room and car; re-anchor it once to the bench group, the shelving and epi-garage's car.
  let anchored = false;
  function anchorQ(a) {
    if (anchored || !a) return;
    anchored = true;
    const shift = function (list, d) { list.forEach(function (p) { p[0] += d[0]; p[1] += d[1]; p[2] += d[2]; }); };
    shift([Q.manualBench, Q.stool, Q.sit.pos, Q.sit.look, Q.vise, Q.viseView.pos, Q.viseView.look, Q.saw, Q.rag], a.bench);
    shift([Q.manualShelf], a.shelf);
    // The drain: center the pan directly under epi-garage's radiator drain cock so the stream pours into the middle of the pool.
    shift([Q.cock, Q.panUnder, Q.panStart], a.cock);
    Q.panUnder[0] = Q.cock[0] - 0.004;
    Q.panUnder[2] = Q.cock[2] - 0.008;
    // Lying on the floor 0.95 m in front of the cock, under the nose: the cock, the pan sliding under it, the cardboard.
    Q.drain.pos = [Q.cock[0] + 0.05, 0.22, Q.cock[2] - 0.95]; Q.drain.look = [Q.cock[0], Q.cock[1] - 0.05, Q.cock[2]];
    // Over the vise at arm's length, framing the cast-iron vise, clamped valve, shop rag, calipers, and dyno rig.
    Q.viseView.pos = [Q.vise[0] + 0.34, Q.vise[1] + 0.48, Q.vise[2] + 0.34]; Q.viseView.look = [Q.vise[0] + 0.06, Q.vise[1] + 0.11, Q.vise[2] + 0.03];
    // The valve's removal view leans in from the left aisle; the tools and bolts lie on the left fender beside it.
    const v = a.valve;
    Q.bay.pos = [v[0] - 0.45, v[1] + 0.4, v[2] + 0.2]; Q.bay.look = [v[0] + 0.02, v[1] + 0.01, v[2] - 0.02];
    Q.manifold = [v[0] + 0.35, v[1] + 0.12, v[2] + 0.2];
    const fx = a.car ? a.car.min[0] + 0.17 : v[0] - 0.45;
    Q.driver = [fx, 0, v[2] + 0.17]; Q.ratchet = [fx, 0, v[2] + 0.32];
    Q.boltRest = [[fx - 0.01, 0, v[2] + 0.02], [fx + 0.01, 0, v[2] - 0.03]];
  }

  window.EPIPHANY_ACT1.addStage(function (K) {
    const THREE = K.THREE;
    const V = K.V, mesh = K.mesh, mat = K.mat, tween = K.tween, after = K.after, ease = K.ease;
    const S = K.S;
    const tmpV = new THREE.Vector3(), tmpV2 = new THREE.Vector3(), tmpQ = new THREE.Quaternion();
    anchorQ(K.anchor);
    [Q.driver, Q.ratchet].concat(Q.boltRest).forEach(function (p) { p[1] = K.surfaceY(p[0], p[2], 1.4); });
    const UP = new THREE.Vector3(0, 1, 0), FWD = new THREE.Vector3(0, 0, 1);

    function invisibleBox(w, h, d, pos) {
      const m = new THREE.Mesh(K.own(new THREE.BoxGeometry(w, h, d)), K.own(new THREE.MeshBasicMaterial({ visible: false })));
      m.position.copy(V(pos)); K.group.add(m);
      return m;
    }
    function invisibleBall(r, parent, pos) {
      const m = new THREE.Mesh(K.own(new THREE.SphereGeometry(r, 10, 8)), K.own(new THREE.MeshBasicMaterial({ visible: false })));
      if (pos) m.position.copy(pos);
      parent.add(m);
      return m;
    }
    // A shop manual that has lived on a garage shelf: yellowed stock toned darker at the edges, a greasy thumbprint
    // where the page gets turned (side "L" or "R" is the outer edge), and optionally a dog-eared top corner.
    function textPage(w, h, draw, side, dogEar) {
      return K.canvasTex(w, h, function (g) {
        g.fillStyle = "#e8dcbc"; g.fillRect(0, 0, w, h);
        const r = K.rnd(w + h + (side === "L" ? 7 : 0));
        for (let i = 0; i < 1400; i++) { g.fillStyle = "rgba(110,95,70," + (r() * 0.06) + ")"; g.fillRect(r() * w, r() * h, 2, 2); }
        const tone = g.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.35, w / 2, h / 2, Math.max(w, h) * 0.72);
        tone.addColorStop(0, "rgba(120,90,40,0)"); tone.addColorStop(1, "rgba(120,90,40,0.22)");
        g.fillStyle = tone; g.fillRect(0, 0, w, h);
        g.fillStyle = "#1c1c1c"; g.textBaseline = "top";
        draw(g, w, h);
        // Thumbprint near the outer bottom corner: faint whorl ridges in a gray-brown grease film.
        const tx = side === "L" ? w * 0.12 : w * 0.86, ty = h * 0.86;
        g.save(); g.translate(tx, ty); g.rotate((side === "L" ? -0.5 : 0.5) + r() * 0.3);
        const film = g.createRadialGradient(0, 0, 4, 0, 0, 46); film.addColorStop(0, "rgba(70,60,45,0.20)"); film.addColorStop(1, "rgba(70,60,45,0)");
        g.fillStyle = film; g.beginPath(); g.ellipse(0, 0, 34, 46, 0, 0, Math.PI * 2); g.fill();
        g.strokeStyle = "rgba(55,46,34,0.16)"; g.lineWidth = 1.6;
        for (let k = 4; k < 40; k += 3.2) { g.beginPath(); g.ellipse(r() * 2, r() * 2, k * 0.74, k, 0, 0.2 + r() * 0.5, Math.PI * 2 - r() * 0.6); g.stroke(); }
        g.restore();
        if (dogEar) {
          // The top outer corner folded over: the flap's back lies on the page, with a soft shadow along the crease.
          const c = 96, x0 = side === "L" ? 0 : w, sx = side === "L" ? 1 : -1;
          g.fillStyle = "#c4b48c"; g.beginPath(); g.moveTo(x0, 0); g.lineTo(x0 + sx * c, 0); g.lineTo(x0, c); g.closePath(); g.fill();
          g.fillStyle = "#e2d5b2"; g.beginPath(); g.moveTo(x0 + sx * c, 0); g.lineTo(x0, c); g.lineTo(x0 + sx * c, c); g.closePath(); g.fill();
          g.strokeStyle = "rgba(60,48,30,0.55)"; g.lineWidth = 3; g.beginPath(); g.moveTo(x0 + sx * c, 0); g.lineTo(x0, c); g.stroke();
          const sh = g.createLinearGradient(x0 + sx * c * 0.5, c * 0.5, x0 + sx * c, c); sh.addColorStop(0, "rgba(0,0,0,0.32)"); sh.addColorStop(1, "rgba(0,0,0,0)");
          g.fillStyle = sh; g.beginPath(); g.moveTo(x0 + sx * c, 0); g.lineTo(x0, c); g.lineTo(x0 + sx * c * 1.25, c * 1.25); g.closePath(); g.fill();
        }
      });
    }
    function lines(g, x, y, size, rows, gap) {
      g.font = "400 " + size + "px Georgia, serif";
      rows.forEach(function (t, i) {
        if (t && t.charAt(0) === "*") { g.font = "700 " + size + "px Arial, sans-serif"; g.fillText(t.slice(1), x, y + i * gap); g.font = "400 " + size + "px Georgia, serif"; }
        else g.fillText(t, x, y + i * gap);
      });
    }

    // =====================================================================
    // Beat 7: the service manual
    // =====================================================================
    const BW = 0.205, BH = 0.272;
    const coverMat = mat({ color: 0x1d3150, roughness: 0.7 });
    const frontTex = K.canvasTex(512, 680, function (g, w, h) {
      g.fillStyle = "#1d3150"; g.fillRect(0, 0, w, h);
      const r = K.rnd(17);
      for (let i = 0; i < 2600; i++) { g.fillStyle = "rgba(255,255,255," + r() * 0.05 + ")"; g.fillRect(r() * w, r() * h, 2, 2); }
      g.fillStyle = "#e8e2d0"; g.fillRect(0, 70, w, 6); g.fillRect(0, 300, w, 3);
      g.font = "700 46px Arial"; g.fillText("MERIDIAN", 40, 140);
      g.font = "400 30px Arial"; g.fillText("ALDER", 40, 186); g.fillText("SERVICE MANUAL", 40, 230);
      g.font = "700 34px Arial"; g.fillText("VOLUME 2", 40, 360);
      g.font = "400 26px Arial"; g.fillText("ENGINE COOLING", 40, 404); g.fillText("FUEL AND EMISSIONS", 40, 440);
      for (let i = 0; i < 40; i++) { g.fillStyle = "rgba(30,20,10," + r() * 0.25 + ")"; g.beginPath(); g.arc(r() * w, r() * h, 2 + r() * 14, 0, 7); g.fill(); }
    });
    const backTex = K.canvasTex(512, 680, function (g, w, h) {
      g.fillStyle = "#1d3150"; g.fillRect(0, 0, w, h);
      const r = K.rnd(19);
      for (let i = 0; i < 2600; i++) { g.fillStyle = "rgba(255,255,255," + r() * 0.05 + ")"; g.fillRect(r() * w, r() * h, 2, 2); }
      // The dealer's parts-counter stamp: the number he will call in beat 12.
      g.save(); g.translate(256, 420); g.rotate(-0.08);
      g.fillStyle = "rgba(236,232,220,0.92)"; g.fillRect(-190, -92, 380, 184);
      g.strokeStyle = "#8a1d1d"; g.lineWidth = 6; g.strokeRect(-176, -78, 352, 156);
      g.fillStyle = "#8a1d1d"; g.textAlign = "center";
      g.font = "700 34px Arial"; g.fillText("LAKESHORE MERIDIAN", 0, -30);
      g.font = "400 24px Arial"; g.fillText("PARTS DEPARTMENT", 0, 6);
      g.font = "700 34px 'Courier New', monospace"; g.fillText("(586) 555-0143", 0, 52);
      g.restore();
    });
    const leftA = textPage(768, 1020, function (g) {
      g.font = "700 30px Arial"; g.fillText("COOLANT THERMAL BYPASS VALVE", 50, 60);
      g.fillRect(50, 104, 668, 3);
      lines(g, 50, 140, 26, ["*REMOVAL", "1. Allow the engine to cool completely.", "2. Drain coolant below the level", "    of the valve.", "3. Loosen the three hose clamps and", "    slide them back.", "4. Disconnect the three hoses.", "5. Remove the two mounting bolts", "    (10 mm).", "6. Remove the valve.", "", "*INSTALLATION", "Installation is the reverse of removal.", "Refill and bleed the cooling system.", "Tighten bolts to 9 N·m."], 40);
      g.font = "400 22px Arial"; g.fillText("19-42", 50, 960);
    }, "L");
    const rightA = textPage(768, 1020, function (g, w) {
      g.strokeStyle = "#222"; g.lineWidth = 3;
      // A line drawing of the valve with its three ports.
      g.beginPath(); g.ellipse(384, 300, 120, 34, 0, 0, 7); g.stroke();
      g.beginPath(); g.moveTo(264, 300); g.lineTo(264, 420); g.moveTo(504, 300); g.lineTo(504, 420); g.stroke();
      g.beginPath(); g.ellipse(384, 420, 120, 34, 0, 0, Math.PI); g.stroke();
      g.setLineDash([10, 8]); g.beginPath(); g.moveTo(264, 360); g.lineTo(504, 360); g.stroke(); g.setLineDash([]);
      [[504, 330, 640, 330], [264, 400, 128, 400], [384, 454, 384, 560]].forEach(function (p) { g.beginPath(); g.moveTo(p[0], p[1] - 18); g.lineTo(p[2], p[3] - 18); g.moveTo(p[0], p[1] + 18); g.lineTo(p[2], p[3] + 18); g.stroke(); });
      g.font = "400 22px Arial"; g.fillText("TO RADIATOR", 560, 280); g.fillText("FROM ENGINE", 70, 360); g.fillText("BYPASS", 400, 580);
      g.fillText("Fig. 19-14  Thermal bypass valve", 200, 640);
      g.fillStyle = "#1c1c1c";
      g.fillRect(50, 700, w - 100, 150);
      g.fillStyle = "#f3efe3";
      g.font = "700 30px Arial"; g.fillText("NOTE", 80, 718);
      g.font = "700 28px Arial"; g.fillText("Valve is not serviceable.", 80, 760); g.fillText("Replace as assembly.", 80, 800);
      g.fillStyle = "#1c1c1c"; g.font = "400 22px Arial"; g.fillText("19-43", 670, 960);
    }, "R");
    const leftB = textPage(768, 1020, function (g) {
      g.strokeStyle = "#222"; g.lineWidth = 3;
      // The factory test: element hung in a beaker on a burner, thermometer beside it.
      g.strokeRect(250, 260, 260, 320);
      g.beginPath(); g.moveTo(250, 330); g.lineTo(510, 330); g.stroke();
      g.beginPath(); g.moveTo(360, 160); g.lineTo(360, 420); g.stroke(); g.strokeRect(340, 420, 40, 60);
      g.beginPath(); g.moveTo(360, 480); g.lineTo(360, 520); g.stroke();
      g.beginPath(); g.moveTo(460, 150); g.lineTo(460, 520); g.stroke(); g.beginPath(); g.arc(460, 530, 14, 0, 7); g.stroke();
      g.strokeRect(220, 600, 320, 30);
      g.font = "400 22px Arial"; g.fillText("THERMOMETER", 480, 170); g.fillText("ELEMENT", 160, 440); g.fillText("Do not let the element", 120, 680); g.fillText("touch the container.", 120, 710);
      g.fillText("Fig. 19-15  Thermal element test", 200, 790);
      g.fillText("19-44", 50, 960);
    }, "L");
    const rightB = textPage(768, 1020, function (g) {
      g.font = "700 30px Arial"; g.fillText("INSPECTION", 50, 60);
      g.fillRect(50, 104, 668, 3);
      lines(g, 50, 140, 26, ["*THERMAL ELEMENT", "1. Suspend the element in water.", "2. Heat the water gradually.", "3. Check the temperature at which the", "    pin starts to move, and the pin's", "    travel at full open.", "", "*SPECIFICATION", "Starts to open        80 to 84 °C", "Full open                95 °C", "Pin travel at", "    full open              8.0 mm min.", "", "If not as specified, replace the", "valve assembly."], 40);
      g.font = "400 22px Arial"; g.fillText("19-45", 670, 960);
    }, "R", true);

    // An open page arches a few millimeters off its block, highest mid-page, so it reads as paper and not a card.
    function bowedPage() {
      const w = BW - 0.008, g = new THREE.PlaneGeometry(w, BH - 0.01, 14, 1), a = g.attributes.position;
      for (let i = 0; i < a.count; i++) a.setZ(i, Math.sin((a.getX(i) / w + 0.5) * Math.PI) * 0.005);
      g.computeVertexNormals();
      return g;
    }
    const book = new THREE.Group(); K.group.add(book);
    // Right half: back cover and the right page block; the left half pivots on the spine (x = 0).
    const rightHalf = new THREE.Group(); book.add(rightHalf);
    const backCover = mesh(new THREE.BoxGeometry(BW, BH, 0.003), [coverMat, coverMat, coverMat, coverMat, coverMat, mat({ map: backTex, roughness: 0.7 })], rightHalf);
    backCover.position.set(BW / 2, 0, -0.0135);
    const pageEdge = mat({ color: 0xe9e3d2, roughness: 0.95 });
    const blockR = mesh(new THREE.BoxGeometry(BW - 0.006, BH - 0.008, 0.012), pageEdge, rightHalf); blockR.position.set(BW / 2 - 0.002, 0, -0.006);
    const pageR = mesh(bowedPage(), mat({ map: rightB, roughness: 0.9 }), rightHalf); pageR.position.set(BW / 2 - 0.002, 0, 0.0002); pageR.castShadow = false;
    const leftHalf = new THREE.Group(); book.add(leftHalf);
    const frontCover = mesh(new THREE.BoxGeometry(BW, BH, 0.003), [coverMat, coverMat, coverMat, coverMat, mat({ map: frontTex, roughness: 0.7 }), coverMat], leftHalf);
    frontCover.position.set(BW / 2, 0, 0.0135);
    const blockL = mesh(new THREE.BoxGeometry(BW - 0.006, BH - 0.008, 0.012), pageEdge, leftHalf); blockL.position.set(BW / 2 - 0.002, 0, 0.006);
    const pageL = mesh(bowedPage(), mat({ map: leftA, roughness: 0.9 }), leftHalf); pageL.position.set(BW / 2 - 0.002, 0, -0.0002); pageL.rotation.y = Math.PI; pageL.castShadow = false;
    // The leaf that turns: its front is page 19-43, its back is page 19-44. Bent along x while it turns.
    const leafGeo = new THREE.PlaneGeometry(BW - 0.008, BH - 0.01, 16, 1);
    leafGeo.translate((BW - 0.008) / 2, 0, 0);
    const leafBase = leafGeo.attributes.position.array.slice();
    const leaf = new THREE.Group(); book.add(leaf); leaf.position.set(0.002, 0, 0.0005);
    const leafFront = mesh(leafGeo, mat({ map: rightA, roughness: 0.9 }), leaf); leafFront.castShadow = false;
    const leafBack = mesh(leafGeo, mat({ map: leftB, roughness: 0.9, side: THREE.BackSide }), leaf); leafBack.castShadow = false;
    leafBack.material.map.wrapS = THREE.RepeatWrapping; leafBack.material.map.repeat.x = -1; leafBack.material.map.offset.x = 1;
    leaf.visible = false;
    function bendLeaf(k) {
      const a = leafGeo.attributes.position;
      const lift = Math.sin(k * Math.PI) * 0.035;
      for (let i = 0; i < a.count; i++) { const x = leafBase[i * 3]; a.setZ(i, Math.sin(x / (BW - 0.008) * Math.PI * 0.5) * lift); }
      a.needsUpdate = true; leafGeo.computeVertexNormals();
      leaf.rotation.y = -Math.PI * ease(k);
    }
    const spine = mesh(new THREE.BoxGeometry(0.006, BH, 0.03), mat({ map: K.canvasTex(64, 512, function (g, w, h) { g.fillStyle = "#1d3150"; g.fillRect(0, 0, w, h); g.save(); g.translate(40, 30); g.rotate(Math.PI / 2); g.fillStyle = "#e8e2d0"; g.font = "700 26px Arial"; g.fillText("ALDER  SERVICE  2", 0, 0); g.restore(); }), roughness: 0.7 }), book);
    spine.position.set(-0.003, 0, 0);
    const tab = mesh(new THREE.PlaneGeometry(0.018, 0.024), mat({ color: 0xf2d43a, roughness: 0.8, side: THREE.DoubleSide }), book);
    tab.position.set(0.12, BH / 2 + 0.009, 0.0004); tab.castShadow = false;
    let bookOpen = 0;
    function setBookOpen(k) { bookOpen = k; leftHalf.rotation.y = -Math.PI * ease(k); leftHalf.position.z = 0; }
    // On the shelf: standing, spine out toward the room.
    book.position.copy(V(Q.manualShelf)); book.position.y += BH / 2 + 0.001;
    book.rotation.set(0, Math.PI / 2, 0);
    const shelfQuat = book.quaternion.clone();
    K.setRest("manual", book.position, shelfQuat);
    // Held low and tipped back, the way you read a book in your hands: perspective and the room light show it is paper.
    const READ_CLOSED = { pos: [-0.02, -0.1, -0.42], rot: [-0.42, -0.3, 0.03], read: true };
    const READ_OPEN = { pos: [0.0, -0.09, -0.44], rot: [-0.45, 0.06, -0.02], read: true };
    let manualState = "shelf"; // shelf | opening | open | turning | turned | closing | bench
    let pageSince = -1;
    const bookHit = book; // the crosshair hits any part of the book

    K.addItem({ id: "manual", label: function () { return manualState === "shelf" ? "Service manual" : manualState === "turned" ? "Put it down" : "Turn the page"; }, mesh: bookHit,
      when: function () { return S().done.uv_crack && S().flags.lightOn && (manualState === "shelf" || manualState === "open" || manualState === "turned"); },
      action: function () {
        if (manualState === "shelf") {
          manualState = "opening";
          K.take("manual", book, READ_CLOSED);
          K.burst(0.18, 0.05, "lowpass", 900, 0.6);
          after(0.75, function () {
            K.setHeldPose(READ_OPEN, 0.5);
            K.burst(0.22, 0.06, "bandpass", 1500, 0.5);
            tween(0.6, setBookOpen, function () { leaf.visible = true; manualState = "open"; pageSince = K.now(); K.doStep("manual_open"); });
          });
        } else if (manualState === "open") {
          manualState = "turning";
          K.burst(0.3, 0.05, "highpass", 2600, 0.5);
          tween(0.9, bendLeaf, function () { manualState = "turned"; K.doStep("manual_page"); });
        } else if (manualState === "turned") {
          manualState = "closing";
          // Closed again and laid down on the bench by the phone, back cover up, the dealer stamp showing.
          leaf.visible = false;
          tween(0.5, function (k) { setBookOpen(1 - k); }, function () {
            K.burst(0.12, 0.08, "lowpass", 500, 0.8);
            const flat = new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.PI / 2, 0, 0.25));
            K.setRest("manual", V(Q.manualBench).add(new THREE.Vector3(0, 0.017, 0)), flat);
            K.putDown(function () { manualState = "bench"; });
          });
        }
      } });
    K.onTick(function () {
      if (manualState === "open" && pageSince >= 0 && K.now() - pageSince > 2) { pageSince = -1; K.say("p_sure_it_isnt"); }
    });

    // =====================================================================
    // Beat 8: the exhaust is too hot to reach past; sit while it cools; drain into the pan
    // =====================================================================
    // Ticking of the cooling exhaust, slowing until it stops, and a faint heat shimmer over the manifold.
    let heat = 0; // 1 just after the engine stops, 0 when cool
    let tickAcc = 0;
    const shimmerTex = K.canvasTex(64, 128, function (g, w, h) {
      for (let y = 0; y < h; y++) { const a = Math.sin(y / h * Math.PI) * 0.18; g.fillStyle = "rgba(255,255,255," + a.toFixed(3) + ")"; g.fillRect(16 + Math.sin(y * 0.35) * 8, y, 32, 1); }
    });
    const shimmer = [];
    for (let i = 0; i < 6; i++) {
      const s = new THREE.Sprite(K.own(new THREE.SpriteMaterial({ map: shimmerTex, transparent: true, depthWrite: false, opacity: 0 })));
      s.material.userData.act1NoDim = false;
      s.scale.set(0.14, 0.28, 1); K.group.add(s); shimmer.push({ s: s, t: i / 6 });
    }
    K.onTick(function (dt, elapsed) {
      const st = S();
      const target = st.done.engine_off && !st.done.cooled ? 1 : 0;
      if (target && heat === 0 && !st.done.cooled) heat = 1;
      if (!target) heat = Math.max(0, heat - dt / 3);
      for (let i = 0; i < shimmer.length; i++) {
        const sh = shimmer[i];
        sh.t = (sh.t + dt * 0.35) % 1;
        sh.s.position.set(Q.manifold[0] + Math.sin(elapsed * 1.7 + i) * 0.05, Q.manifold[1] + sh.t * 0.3, Q.manifold[2] + Math.cos(elapsed * 1.3 + i * 2) * 0.05);
        sh.s.material.opacity = heat * Math.sin(sh.t * Math.PI) * 0.22;
        sh.s.material.rotation = Math.sin(elapsed * 2 + i) * 0.2;
      }
      if (heat > 0.02) {
        tickAcc += dt * (0.4 + heat * 1.6);
        if (tickAcc > 1) {
          tickAcc = Math.random() * 0.4;
          const g = K.distGain(V(Q.manifold), 1, 7);
          if (g > 0.01) { K.blip(3200 + Math.random() * 900, 2400, 0.012, 0.05 * g * (0.3 + heat), "square"); }
        }
      }
    });

    // The stool by the car's front.
    const stool = new THREE.Group(); K.group.add(stool);
    (function () {
      const metal = mat({ color: 0x2a2d31, metalness: 0.8, roughness: 0.45 });
      const seat = mesh(new THREE.CylinderGeometry(0.17, 0.17, 0.05, 28), mat({ color: 0x6e1f1a, roughness: 0.55 }), stool); seat.position.y = 0.6;
      for (let i = 0; i < 3; i++) {
        const a = i / 3 * Math.PI * 2;
        const leg = mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.62, 10), metal, stool);
        leg.position.set(Math.cos(a) * 0.12, 0.3, Math.sin(a) * 0.12);
        leg.rotation.set(Math.sin(a) * 0.14, 0, -Math.cos(a) * 0.14);
      }
      const ring = mesh(new THREE.TorusGeometry(0.135, 0.008, 8, 32), metal, stool); ring.rotation.x = Math.PI / 2; ring.position.y = 0.2;
    })();
    stool.position.copy(V(Q.stool));
    const SIT = { pos: Q.sit.pos, look: Q.sit.look };
    K.addItem({ id: "stool", label: "Stool", mesh: stool, when: function () { const st = S(); return st.done.manual_page && !st.done.cooled; }, action: function () {
      K.enterStation(SIT);
      K.burst(0.2, 0.05, "lowpass", 260, 0.6);
      after(1.0, function () {
        K.say("n_wait");
        K.timeLapse(60, 16, function () { K.doStep("cooled"); after(1.2, K.leaveStation); });
      });
    } });

    // Reaching past the hot manifold: the hand goes in and comes straight back.
    const BAY = { pos: Q.bay.pos, look: Q.bay.look };
    const valveHit = invisibleBall(0.07, K.group, V([-1.645, 0.822, -1.24]));
    K.addItem({ id: "valve_reach", label: "Valve", mesh: valveHit, when: function () { const st = S(); return st.done.uv_crack && !st.done.cooled; }, action: function () {
      K.enterStation(BAY);
      after(0.45, function () { K.burst(0.08, 0.06, "highpass", 2000, 0.7); K.leaveStation(); after(0.3, function () { K.sayAlternate("p_too_hot"); }); });
    } });

    // Drain pan and the radiator's drain cock.
    const pan = new THREE.Group(); K.group.add(pan);
    const panMat = mat({ color: 0x151517, roughness: 0.55 });
    (function () {
      const pts = [[0, 0], [0.2, 0], [0.215, 0.01], [0.235, 0.07], [0.245, 0.075]].map(function (p) { return new THREE.Vector2(p[0], p[1]); });
      const body = mesh(new THREE.LatheGeometry(pts, 36), panMat, pan); body.scale.set(1, 1, 0.7);
      panMat.side = THREE.DoubleSide;
      const floor = mesh(new THREE.CircleGeometry(0.2, 36), panMat, pan); floor.rotation.x = -Math.PI / 2; floor.scale.set(1, 0.7, 1); floor.position.y = 0.002;
    })();
    // Dark wet amber/olive-green coolant pool with subtle radial depth gradient so it reads cleanly under the car.
    const panFluidTex = K.canvasTex(256, 256, function (g, w, h) {
      const cx = w / 2, cy = h / 2;
      const gr = g.createRadialGradient(cx, cy, w * 0.04, cx, cy, w * 0.5);
      gr.addColorStop(0, "#3a4c18");
      gr.addColorStop(0.65, "#283610");
      gr.addColorStop(0.92, "#3f501a");
      gr.addColorStop(1, "#1c250b");
      g.fillStyle = gr; g.fillRect(0, 0, w, h);
    });
    const panFluidMat = K.own(new THREE.MeshPhysicalMaterial({
      name: "act1_drain_pool", color: 0xffffff, map: panFluidTex,
      roughness: 0.04, metalness: 0.02, clearcoat: 1.0, clearcoatRoughness: 0.03,
      ior: 1.38, specularIntensity: 1.0, envMapIntensity: 0.85,
      transparent: true, opacity: 0.94, emissive: 0x101805, emissiveIntensity: 0.08
    }));
    const panFluid = mesh(new THREE.CircleGeometry(0.21, 36), panFluidMat, pan); panFluid.rotation.x = -Math.PI / 2; panFluid.scale.set(0.95, 0.7, 1); panFluid.position.y = 0.004; panFluid.visible = false; panFluid.castShadow = false;
    // Seated on whatever is under it (the cardboard): the pan's base sits on that surface, with a soft contact shadow.
    const panContact = new THREE.Mesh(K.own(new THREE.CircleGeometry(0.27, 32)), K.own(new THREE.MeshBasicMaterial({
      map: K.canvasTex(128, 128, function (g, w, h) { const gr = g.createRadialGradient(w / 2, h / 2, w * 0.3, w / 2, h / 2, w / 2); gr.addColorStop(0, "rgba(0,0,0,0.55)"); gr.addColorStop(1, "rgba(0,0,0,0)"); g.fillStyle = gr; g.fillRect(0, 0, w, h); }),
      transparent: true, depthWrite: false, color: 0x000000, polygonOffset: true, polygonOffsetFactor: -2 })));
    panContact.rotation.x = -Math.PI / 2; panContact.scale.set(1, 0.75, 1); panContact.position.y = 0.0006; panContact.castShadow = false; panContact.receiveShadow = false; pan.add(panContact);
    const seatRay = new THREE.Raycaster();
    function seatPan() {
      seatRay.set(new THREE.Vector3(pan.position.x, 0.2, pan.position.z), new THREE.Vector3(0, -1, 0));
      const hit = seatRay.intersectObject(K.cardboard, true)[0];
      pan.position.y = (hit ? hit.point.y : K.surfaceY(pan.position.x, pan.position.z, 0.05)) + 0.0004;
    }
    pan.position.copy(V(Q.panStart)); pan.rotation.y = 0.2; seatPan();
    let panK = 0, panFill = 0;
    const cock = new THREE.Group(); K.group.add(cock);
    const cockMat = mat({ color: 0xd9d2b0, roughness: 0.5 });
    mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.022, 12), cockMat, cock);
    const wing = mesh(new THREE.BoxGeometry(0.032, 0.012, 0.004), cockMat, cock); wing.position.y = 0.006;
    const spout = mesh(new THREE.CylinderGeometry(0.0035, 0.0035, 0.016, 10), cockMat, cock); spout.position.y = -0.016;
    cock.position.copy(V(Q.cock));
    const cockHit = invisibleBall(0.03, cock);
    // Natural translucent amber/olive-green liquid column (zero bloom) with laminar flow ripples and flared meniscus.
    const drainStreamMat = K.own(new THREE.MeshPhysicalMaterial({
      name: "act1_drain_stream", color: 0x566a22, roughness: 0.14, metalness: 0.0,
      clearcoat: 0.45, clearcoatRoughness: 0.14, ior: 1.38, specularIntensity: 0.6,
      envMapIntensity: 0.35, transparent: true, opacity: 0.82,
      emissive: 0x161d06, emissiveIntensity: 0.0, depthWrite: false
    }));
    const drainStreamGeo = new THREE.CylinderGeometry(0.0036, 0.0024, 1, 16, 20, false);
    const drainStreamBase = drainStreamGeo.attributes.position.array.slice();
    const drainStream = mesh(drainStreamGeo, drainStreamMat); drainStream.visible = false; drainStream.castShadow = false; drainStream.receiveShadow = false;
    const flarePts = [[0.0022, 0.010], [0.0028, 0.005], [0.0050, 0.0018], [0.011, 0.0004]].map(function (p) { return new THREE.Vector2(p[0], p[1]); });
    const drainFlare = mesh(new THREE.LatheGeometry(flarePts, 20), drainStreamMat); drainFlare.visible = false; drainFlare.castShadow = false; drainFlare.receiveShadow = false;
    const drainBeads = [];
    for (let bi = 0; bi < 4; bi++) {
      const bm = mesh(new THREE.SphereGeometry(0.0014, 8, 6), drainStreamMat); bm.visible = false; bm.castShadow = false; bm.receiveShadow = false;
      drainBeads.push({ m: bm, phase: bi / 4, ang: bi * 1.57 + 0.4 });
    }
    const DRAIN = {
      pos: Q.drain.pos, look: Q.drain.look,
      drag: {
        axis: "x", sign: -1, pixels: 420, holdSec: 1.6,
        when: function () { return !S().done.pan_under; },
        get: function () { return panK; },
        set: function (k) {
          panK = k;
          pan.position.lerpVectors(V(Q.panStart), V(Q.panUnder), ease(k)); seatPan();
          K.setLoop("panscrape", 0.12, { type: "bandpass", freq: 700, q: 0.7 });
          if (k >= 1) { K.setLoop("panscrape", 0); K.burst(0.08, 0.05, "lowpass", 400, 0.8); K.doStep("pan_under"); }
        },
        idle: function () { K.setLoop("panscrape", 0); }
      }
    };
    K.addItem({ id: "pan", label: "Drain pan", mesh: pan, when: function () { const st = S(); return st.done.manual_page && !st.done.pan_under; }, action: function () { K.enterStation(DRAIN); } });
    K.addItem({ id: "cock_free", label: "Drain cock", mesh: cockHit, when: function () { const st = S(); return st.done.manual_page && st.done.pan_under && !st.done.drained; }, action: function () { K.enterStation(DRAIN); } });
    let cockK = 0, draining = false;
    K.addItem({ id: "cock", label: "Drain cock", mesh: cockHit, station: DRAIN,
      when: function () { const st = S(); return st.done.pan_under && st.done.cooled && !st.done.drained && !draining; },
      action: function () {
        K.setDrag({
          axis: "x", sign: 1, pixels: 380, holdSec: 1.4,
          get: function () { return cockK; },
          set: function (k) {
            cockK = k; wing.rotation.y = k * Math.PI / 2; cock.rotation.y = 0;
            if (Math.floor(k * 6) !== Math.floor((k - 0.02) * 6)) K.burst(0.03, 0.04, "bandpass", 1800, 3);
            if (k >= 1 && !draining) { K.clearDrag(); startDrain(); }
          }
        });
      } });
    // Subtle concentric olive-tinted surface ripples spread across the coolant pool where the stream lands.
    const ripples = [];
    const rippleMat = mat({ color: 0x8ba252, roughness: 0.18, metalness: 0.0, envMapIntensity: 0.28, transparent: true, opacity: 0, depthWrite: false, emissive: 0x161f08, emissiveIntensity: 0.04 });
    function spawnRipple(x, y, z) {
      const r = mesh(new THREE.RingGeometry(0.86, 1.0, 36), rippleMat.clone(), K.group); r.castShadow = false; r.receiveShadow = false;
      r.rotation.x = -Math.PI / 2; r.position.set(x, y + 0.0014, z); r.scale.setScalar(0.009);
      ripples.push({ m: r, t: 0 });
    }
    K.onTick(function (dt) {
      for (let i = ripples.length - 1; i >= 0; i--) {
        const q = ripples[i]; q.t += dt; const k = q.t / 1.25;
        q.m.scale.setScalar(0.009 + 0.105 * k);
        q.m.material.opacity = 0.42 * Math.sin(Math.min(1, k) * Math.PI) * (1 - k * 0.38);
        if (k >= 1) { K.group.remove(q.m); q.m.geometry.dispose(); q.m.material.dispose(); ripples.splice(i, 1); }
      }
    });
    let lastRippleAt = -1;
    function updateDrainStreamGeo(t) {
      const a = drainStreamGeo.attributes.position;
      for (let i = 0; i < a.count; i++) {
        const bx = drainStreamBase[i * 3], by = drainStreamBase[i * 3 + 1], bz = drainStreamBase[i * 3 + 2];
        const pinch = 1 + 0.16 * Math.sin(by * 16 + t * 24) + 0.07 * Math.cos(by * 29 + t * 37);
        const swayX = Math.sin(by * 7 + t * 13) * 0.00055 * (0.5 - by);
        const swayZ = Math.cos(by * 6 + t * 11) * 0.00045 * (0.5 - by);
        a.setXYZ(i, bx * pinch + swayX, by, bz * pinch + swayZ);
      }
      a.needsUpdate = true;
    }
    function startDrain() {
      draining = true;
      panFluid.visible = true;
      lastRippleAt = -1;
      const r0 = K.reservoirLevel();
      tween(5.5, function (k) {
        const tNow = K.now();
        const edge = Math.min(1, k * 6, (1 - k) * 5 + 0.15);
        tmpV.copy(cock.position); tmpV.y -= 0.023;
        const surf = pan.position.y + 0.004 + panFill * 0.05;
        const len = Math.max(0.01, tmpV.y - surf);
        drainStream.visible = true;
        drainStream.position.set(tmpV.x, tmpV.y - len / 2, tmpV.z);
        drainStream.scale.set(edge, len, edge);
        updateDrainStreamGeo(tNow);
        drainFlare.visible = edge > 0.2;
        drainFlare.position.set(tmpV.x, surf, tmpV.z);
        drainFlare.scale.set(edge * (0.9 + 0.15 * Math.sin(tNow * 19)), edge, edge * (0.9 + 0.15 * Math.cos(tNow * 17)));
        for (let bi = 0; bi < drainBeads.length; bi++) {
          const b = drainBeads[bi];
          const p = (tNow * 2.3 + b.phase) % 1;
          b.m.visible = edge > 0.35;
          const rSpread = 0.005 + p * 0.018;
          b.m.position.set(tmpV.x + Math.cos(b.ang + tNow * 0.8) * rSpread, surf + Math.sin(p * Math.PI) * 0.014 * edge, tmpV.z + Math.sin(b.ang + tNow * 0.8) * rSpread);
        }
        if (edge > 0.3 && (lastRippleAt < 0 || tNow - lastRippleAt >= 0.24)) {
          lastRippleAt = tNow;
          spawnRipple(tmpV.x, surf, tmpV.z);
        }
        panFill = k;
        panFluid.position.y = 0.004 + panFill * 0.05;
        const sc = 0.65 + 0.35 * panFill; panFluid.scale.set(0.95 * sc, 0.7 * sc, 1);
        K.setReservoirLevel(r0 * (1 - 0.85 * k));
        K.setLoop("drain", 0.14 * edge, { type: "bandpass", freq: 1100, q: 1.2, am: [6, 0.05] });
      }, function () {
        drainStream.visible = false; drainFlare.visible = false;
        drainBeads.forEach(function (b) { b.m.visible = false; });
        K.setLoop("drain", 0);
        K.doStep("drained");
        after(0.8, K.leaveStation);
      });
    }

    // =====================================================================
    // Beat 9: three clamps, three hoses, two bolts, and the valve lifts out
    // =====================================================================
    const VP = K.valveParts;
    function tool(build, rest, restQuat) {
      const g = new THREE.Group(); K.group.add(g);
      build(g);
      g.position.copy(V(rest)); g.quaternion.copy(restQuat);
      return g;
    }
    // Nut driver: built along +z, tip at the origin.
    const driver = tool(function (g) {
      const h = mesh(new THREE.CylinderGeometry(0.013, 0.011, 0.1, 16), mat({ color: 0xd8a018, roughness: 0.5 }), g); h.rotation.x = Math.PI / 2; h.position.z = 0.17;
      const band = mesh(new THREE.CylinderGeometry(0.0132, 0.0132, 0.02, 16), mat({ color: 0x151515, roughness: 0.6 }), g); band.rotation.x = Math.PI / 2; band.position.z = 0.13;
      const sh = mesh(new THREE.CylinderGeometry(0.0032, 0.0032, 0.11, 10), mat({ color: 0xbfc3c8, metalness: 1, roughness: 0.25 }), g); sh.rotation.x = Math.PI / 2; sh.position.z = 0.065;
      const tip = mesh(new THREE.CylinderGeometry(0.0055, 0.0055, 0.018, 6), sh.material, g); tip.rotation.x = Math.PI / 2; tip.position.z = 0.009;
    }, Q.driver, new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.PI / 2, 0, 1.2)));
    driver.position.y += 0.014;
    K.setRest("driver", driver.position, driver.quaternion);
    // 10 mm ratchet: socket axis along +y with the socket's open end at the origin; handle along +x.
    const ratchet = tool(function (g) {
      const steel = mat({ color: 0xc5c9ce, metalness: 1, roughness: 0.22 });
      const sock = mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.024, 12), steel, g); sock.position.y = 0.012;
      const head = mesh(new THREE.CylinderGeometry(0.016, 0.016, 0.012, 20), steel, g); head.position.y = 0.03;
      const arm = mesh(new THREE.BoxGeometry(0.15, 0.009, 0.014), steel, g); arm.position.set(0.082, 0.03, 0);
      const grip = mesh(new THREE.BoxGeometry(0.07, 0.013, 0.018), mat({ color: 0x1a1a1a, roughness: 0.7 }), g); grip.position.set(0.13, 0.03, 0);
    }, Q.ratchet, new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.PI / 2, 0, 0.3)));
    ratchet.position.y += 0.016;
    K.setRest("ratchet", ratchet.position, ratchet.quaternion);
    const TOOL_HOLD = { pos: [0.16, -0.14, -0.36], rot: [0.5, 0.3, 0.2] };
    K.addItem({ id: "driver", label: "Nut driver", mesh: driver, station: "any", when: function () { const h = K.held(); return S().done.uv_crack && !S().done.valve_out && !(h && h.id === "driver") && !busyTool; }, action: function () { K.take("driver", driver, TOOL_HOLD); } });
    K.addItem({ id: "ratchet", label: "Ratchet", mesh: ratchet, station: "any", when: function () { const h = K.held(); return S().done.uv_crack && !S().done.valve_out && !(h && h.id === "ratchet") && !busyTool; }, action: function () { K.take("ratchet", ratchet, TOOL_HOLD); } });

    K.addItem({ id: "valve_bay", label: "Valve", mesh: valveHit, when: function () { const st = S(); return st.done.drained && !st.done.valve_out; }, action: function () { K.enterStation(BAY); } });

    let busyTool = null; // { obj, place(k) } while a tool works a fastener
    K.onTick(function () {
      if (!busyTool) return;
      const st = K.station();
      if (!st || st.dir < 0) { busyTool = null; sawing = false; return; } // left mid-motion: the tool goes back to the hand
      busyTool.place();
    });
    const clampK = { a: 0, b: 0, c: 0 }, hoseK = { a: 0, b: 0, c: 0 }, boltK = { a: 0, b: 0 };
    let hoseResisted = false, hoseResistShown = false;
    ["a", "b", "c"].forEach(function (id) {
      const pt = VP.ports[id];
      const screwHit = invisibleBall(0.016, pt.clamp, pt.screw.position);
      K.addItem({ id: "clamp_" + id, label: "Hose clamp", mesh: screwHit, station: BAY,
        when: function () { const h = K.held(); return S().done.drained && !S().done["clamp_" + id] && h && h.id === "driver"; },
        action: function () {
          const start = clampK[id];
          busyTool = { obj: driver, place: function () {
            pt.screw.getWorldPosition(tmpV);
            tmpV2.set(1, 0, 0).applyQuaternion(pt.clamp.getWorldQuaternion(tmpQ)).normalize();
            driver.position.copy(tmpV).addScaledVector(tmpV2, 0.007);
            driver.quaternion.setFromUnitVectors(FWD, tmpV2);
            driver.rotateZ(clampK[id] * Math.PI * 12);
          } };
          void start;
          K.setDrag({
            axis: "x", sign: 1, pixels: 700, holdSec: 2.4,
            get: function () { return clampK[id]; },
            set: function (k, dk) {
              clampK[id] = k;
              pt.screw.rotation.x = k * Math.PI * 12;
              const loose = 1 + 0.16 * ease(Math.max(0, (k - 0.3) / 0.5));
              pt.band.scale.set(loose, 1, loose);
              if (Math.floor(k * 24) !== Math.floor((k - dk) * 24)) K.burst(0.02, 0.03, "bandpass", 3400, 4);
              if (k >= 1) {
                K.clearDrag(); busyTool = null;
                // Slide the loose clamp back along the hose, off the barb.
                const c0 = pt.clamp.position.clone(), c1 = pt.clampHome.clone().addScaledVector(pt.axis, 0.028);
                tween(0.4, function (q) { pt.clamp.position.lerpVectors(c0, c1, ease(q)); }, function () { K.doStep("clamp_" + id); });
              }
            },
            idle: function () {}
          });
        } });
      const hoseHit = invisibleBall(0.022, pt.hose);
      K.addItem({ id: "hose_" + id, label: "Hose", mesh: hoseHit, station: BAY,
        when: function () { const st = S(); return st.done["clamp_" + id] && !st.done["hose_" + id]; },
        action: function () {
          const resists = id === "b" && !hoseResisted;
          K.setDrag({
            axis: "x", sign: id === "b" ? -1 : 1, pixels: 360, holdSec: 1.6,
            max: function () { return resists && !hoseResistShown ? 0.28 : 1; },
            get: function () { return hoseK[id]; },
            set: function (k) {
              hoseK[id] = k;
              pt.hose.position.copy(pt.hoseHome).addScaledVector(pt.axis, 0.04 * ease(k));
              pt.hose.rotation.x = Math.sin(k * 18) * 0.12 * (1 - k);
              K.setLoop("rubber", 0.09, { type: "bandpass", freq: 520, q: 2.2, am: [7, 0.06] });
              if (resists && !hoseResistShown && k >= 0.28) {
                hoseResistShown = true; hoseResisted = true;
                K.setLoop("rubber", 0); K.clearDrag();
                tween(0.35, function (q) { hoseK[id] = 0.28 * (1 - ease(q)); pt.hose.position.copy(pt.hoseHome).addScaledVector(pt.axis, 0.04 * ease(hoseK[id])); });
                K.say("p_stuck_a");
              }
              if (k >= 1) {
                K.setLoop("rubber", 0); K.clearDrag();
                K.burst(0.12, 0.06, "lowpass", 600, 0.9);
                // The hose stays with the car: it hangs off, still dribbling, with its clamp on it.
                K.group.attach(pt.hose); pt.hose.attach(pt.clamp);
                const r0 = pt.hose.rotation.z;
                tween(0.5, function (q) { pt.hose.rotation.z = r0 + 0.25 * ease(q); pt.hose.position.y -= 0.0006; });
                dribble(pt.barb, 4);
                K.doStep("hose_" + id);
                if (id === "b" && hoseResisted) K.say("p_stuck_c", { pair: true });
              }
            },
            idle: function () { K.setLoop("rubber", 0); }
          });
        } });
    });
    ["a", "b"].forEach(function (id, i) {
      const bt = VP.bolts[id];
      const boltHit = invisibleBall(0.016, bt.bolt);
      K.addItem({ id: "bolt_" + id, label: "Bolt", mesh: boltHit, station: BAY,
        when: function () { const h = K.held(); return S().done.drained && !S().done["bolt_" + id] && h && h.id === "ratchet"; },
        action: function () {
          busyTool = { obj: ratchet, place: function () {
            bt.bolt.getWorldPosition(tmpV);
            ratchet.position.copy(tmpV).add(tmpV2.set(0, 0.002, 0));
            ratchet.quaternion.copy(K.valve.getWorldQuaternion(tmpQ));
            ratchet.rotateY(0.6 + Math.sin(boltK[id] * Math.PI * 16) * 0.45);
          } };
          K.setDrag({
            axis: "x", sign: 1, pixels: 760, holdSec: 2.6,
            get: function () { return boltK[id]; },
            set: function (k, dk) {
              boltK[id] = k;
              bt.bolt.rotation.y = k * Math.PI * 16;
              bt.bolt.position.y = bt.home.y + 0.014 * k;
              if (Math.floor(k * 32) !== Math.floor((k - dk) * 32)) K.blip(2600, 2200, 0.015, 0.035, "square");
              if (k >= 1) {
                K.clearDrag(); busyTool = null;
                K.group.attach(bt.bolt);
                const p0 = bt.bolt.position.clone(), p1 = V(Q.boltRest[i]);
                tween(0.6, function (q) { const e = ease(q); bt.bolt.position.lerpVectors(p0, p1, e); bt.bolt.position.y += Math.sin(e * Math.PI) * 0.06; bt.bolt.rotation.x = e * Math.PI / 2; }, function () {
                  K.blip(1700, 1500, 0.03, 0.05, "triangle"); K.doStep("bolt_" + id);
                });
              }
            }
          });
        } });
    });
    // Drips: from a hose barb, or from the valve while it is carried.
    const drips = [];
    function dribble(obj, n) {
      for (let i = 0; i < n; i++) after(i * 0.28, function () {
        const d = mesh(new THREE.SphereGeometry(0.0028, 8, 6), K.coolantMat); d.castShadow = false;
        obj.getWorldPosition(d.position); d.position.y -= 0.01;
        drips.push({ m: d, vy: 0 });
      });
    }
    K.onTick(function (dt) {
      for (let i = drips.length - 1; i >= 0; i--) {
        const d = drips[i]; d.vy -= 9.81 * dt; d.m.position.y += d.vy * dt;
        if (d.m.position.y < 0.01) { K.group.remove(d.m); d.m.geometry.dispose(); drips.splice(i, 1); }
      }
    });
    const VALVE_CARRY = { pos: [0.12, -0.15, -0.36], rot: [0.2, 0.4, 0], read: true };
    K.setRest("valve", K.valve.position, K.valve.quaternion);
    let valveDripAcc = 0;
    K.addItem({ id: "valve_lift", label: "Valve", mesh: valveHit, station: BAY,
      when: function () { const st = S(); return ["hose_a", "hose_b", "hose_c", "bolt_a", "bolt_b"].every(function (x) { return st.done[x]; }) && !st.done.valve_out; },
      action: function () {
        const h = K.held(); if (h) K.putDown();
        K.take("valve", K.valve, VALVE_CARRY);
        K.burst(0.15, 0.05, "lowpass", 700, 0.8);
        dribble(K.valve, 3);
        K.doStep("valve_out");
        after(0.9, K.leaveStation);
      } });
    K.onTick(function (dt) {
      const h = K.held();
      if (h && h.id === "valve" && !S().done.valve_in_vise) { valveDripAcc += dt; if (valveDripAcc > 2.2) { valveDripAcc = 0; dribble(K.valve, 1); } }
      valveHit.position.copy(K.valve.position);
    });

    // =====================================================================
    // Beat 10: the vise, the hacksaw, the halves, the parts
    // =====================================================================
    // Keep the garage's detailed laser-scanned cast-iron bench_vise visible and clamp the valve cleanly inside its jaws.
    const glbVise = K.ctx.root.getObjectByName("bench_vise");
    const viseCenter = new THREE.Vector3(Q.vise[0], Q.vise[1], Q.vise[2]);
    const viseQuat = new THREE.Quaternion();
    if (glbVise) {
      glbVise.visible = true;
      glbVise.updateWorldMatrix(true, true);
      glbVise.getWorldPosition(viseCenter);
      glbVise.getWorldQuaternion(viseQuat);
    }
    function viseToWorld(lx, ly, lz) {
      return new THREE.Vector3(lx, ly, lz).applyQuaternion(viseQuat).add(viseCenter);
    }
    const viseClamp = new THREE.Group();
    viseClamp.position.copy(viseCenter);
    viseClamp.quaternion.copy(viseQuat);
    K.group.add(viseClamp);
    // Dark pitted cast-iron finish matching the weathered bench_vise scan for the soft-jaw clamping inserts.
    const ironTex = K.canvasTex(128, 128, function (g, w, h) {
      g.fillStyle = "#2d2a26"; g.fillRect(0, 0, w, h);
      const r = K.rnd(83);
      for (let i = 0; i < 2400; i++) {
        const v = 26 + Math.floor(r() * 34);
        g.fillStyle = "rgb(" + (v + 4) + "," + (v + 1) + "," + (v - 2) + ")";
        g.fillRect(r() * w, r() * h, 1 + r() * 2, 1 + r() * 2);
      }
      for (let i = 0; i < 90; i++) {
        g.fillStyle = "rgba(86,58,34," + (0.08 + r() * 0.14) + ")";
        g.beginPath(); g.arc(r() * w, r() * h, 2 + r() * 7, 0, Math.PI * 2); g.fill();
      }
    });
    const castIronMat = mat({ color: 0xffffff, map: ironTex, metalness: 0.62, roughness: 0.66, envMapIntensity: 0.55 });
    const serr = K.canvasTex(128, 64, function (g, w, h) {
      g.fillStyle = "#484541"; g.fillRect(0, 0, w, h);
      g.strokeStyle = "#22201e"; g.lineWidth = 2;
      for (let i = -h; i < w; i += 6) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i + h, h); g.moveTo(i + h, 0); g.lineTo(i, h); g.stroke(); }
    });
    const jawPadMat = mat({ color: 0xffffff, map: serr, metalness: 0.78, roughness: 0.48, envMapIntensity: 0.55 });
    function beveledPlate(w, h, d, b) {
      const s = new THREE.Shape();
      s.moveTo(-w / 2, -h / 2); s.lineTo(w / 2, -h / 2); s.lineTo(w / 2, h / 2); s.lineTo(-w / 2, h / 2); s.closePath();
      const g = new THREE.ExtrudeGeometry(s, { depth: d, bevelEnabled: true, bevelThickness: b, bevelSize: b, bevelSegments: 2 });
      g.translate(0, 0, -d / 2);
      return g;
    }
    // Beveled soft-jaw clamping inserts nested inside bench_vise's 18.1 mm steel jaw gap (local z: 0.0984..0.1165, top y: 0.215).
    const fixedSoftJaw = mesh(beveledPlate(0.136, 0.021, 0.0022, 0.0008), jawPadMat, viseClamp);
    fixedSoftJaw.position.set(0, 0.203, 0.0988);
    const moveSlide = new THREE.Group(); viseClamp.add(moveSlide);
    const moveSoftJaw = mesh(beveledPlate(0.136, 0.021, 0.0022, 0.0008), jawPadMat, moveSlide);
    moveSoftJaw.position.set(0, 0.203, 0.1162);
    // Subtle dark cast-iron top lip cap on the moving jaw insert so clamping motion reads clearly during the vise-crank drag.
    const moveJawLip = mesh(beveledPlate(0.138, 0.0026, 0.006, 0.0008), castIronMat, moveSlide);
    moveJawLip.position.set(0, 0.2148, 0.1182);
    let jawK = 0; // 0 open, 1 clamped tight on port b's barb
    function setJaw(k) {
      jawK = k;
      moveSlide.position.z = -0.0042 * ease(k);
    }
    setJaw(0);
    const viseHit = invisibleBox(0.18, 0.14, 0.16, [0, 0, 0]);
    viseHit.position.copy(viseToWorld(0.05, 0.205, 0.1075));
    viseHit.quaternion.copy(viseQuat);
    const VISE = { pos: Q.viseView.pos, look: Q.viseView.look };
    // Gripped by port b's barb squarely inside bench_vise's real jaws, body clear on the right, cut seam above jaw top.
    const gripPos = viseToWorld(0.094, 0.224, 0.1075);
    const gripQuat = viseQuat.clone();
    K.addItem({ id: "vise_place", label: "Vise", mesh: viseHit, when: function () { const h = K.held(); return h && h.id === "valve" && !S().done.valve_in_vise; }, action: function () {
      K.enterStation(VISE);
      const p0 = K.valve.position.clone(), q0 = K.valve.quaternion.clone();
      const hld = K.held();
      K.setRest("valve", gripPos, gripQuat);
      if (hld) K.putDown(function () { viseCloseDrag(); });
      void p0; void q0;
    } });
    function viseCloseDrag() {
      K.setDrag({
        axis: "x", sign: 1, pixels: 520, holdSec: 2.2,
        get: function () { return jawK; },
        set: function (k, dk) {
          setJaw(k);
          if (Math.floor(k * 14) !== Math.floor((k - dk) * 14)) K.burst(0.03, 0.04, "bandpass", 900, 2);
          if (k >= 1) { K.clearDrag(); K.burst(0.1, 0.09, "lowpass", 300, 0.9); K.doStep("valve_in_vise"); }
        }
      });
    }
    K.addItem({ id: "vise_crank", label: "Vise handle", mesh: viseHit, station: VISE, when: function () { const st = S(); return st.done.valve_out && !st.done.valve_in_vise && !K.held() && jawK < 1; }, action: viseCloseDrag });

    // Hacksaw on the pegboard: built along +x (blade), teeth down, origin at the blade's middle.
    const saw = new THREE.Group(); K.group.add(saw);
    (function () {
      // A 12-inch hacksaw: bent tubular steel frame, pistol grip, wing nut, and a bimetal blade with 18 teeth per inch.
      const frameM = mat({ color: 0x8e1b17, metalness: 0.35, roughness: 0.38 });
      const steel = mat({ color: 0xc9ccd0, metalness: 1, roughness: 0.22 });
      const bend = function (x, y) { return new THREE.Vector3(x, y, 0); };
      const framePath = new THREE.CurvePath();
      [[bend(-0.158, 0.004), bend(-0.158, 0.072)], [bend(-0.158, 0.072), bend(-0.146, 0.086)], [bend(-0.146, 0.086), bend(0.146, 0.086)],
       [bend(0.146, 0.086), bend(0.158, 0.072)], [bend(0.158, 0.072), bend(0.158, 0.004)]].forEach(function (seg) { framePath.add(new THREE.LineCurve3(seg[0], seg[1])); });
      mesh(new THREE.TubeGeometry(framePath, 64, 0.0055, 10, false), frameM, saw);
      // Blade: thin blue body, a bright toothed edge below it, a pin through each end.
      const blade = mesh(new THREE.BoxGeometry(0.3, 0.0105, 0.0006), mat({ color: 0x2f4f86, metalness: 0.6, roughness: 0.35 }), saw); blade.position.y = 0.0075;
      const pitch = 0.0254 / 18, teeth = Math.floor(0.296 / pitch);
      const ts = new THREE.Shape(); ts.moveTo(-0.148, 0.0025);
      for (let i = 0; i < teeth; i++) { const x = -0.148 + i * pitch; ts.lineTo(x + pitch * 0.25, 0); ts.lineTo(x + pitch, 0.0018); }
      ts.lineTo(0.148, 0.0025); ts.closePath();
      const toothGeo = new THREE.ExtrudeGeometry(ts, { depth: 0.0008, bevelEnabled: false }); toothGeo.translate(0, 0, -0.0004);
      mesh(toothGeo, steel, saw);
      [-0.152, 0.152].forEach(function (x) { const pinM = mesh(new THREE.CylinderGeometry(0.0022, 0.0022, 0.009, 10), steel, saw); pinM.rotation.x = Math.PI / 2; pinM.position.set(x, 0.0075, 0); });
      // Wing nut on the front post tensions the blade.
      const nut = new THREE.Group(); saw.add(nut); nut.position.set(0.168, 0.0075, 0);
      const boss = mesh(new THREE.CylinderGeometry(0.004, 0.004, 0.008, 12), steel, nut); boss.rotation.z = Math.PI / 2;
      [-1, 1].forEach(function (sgn) { const w = mesh(new THREE.BoxGeometry(0.004, 0.011, 0.002), steel, nut); w.position.set(0.002, sgn * 0.007, 0); });
      // Pistol grip behind the rear post, molded black plastic.
      const gs = new THREE.Shape();
      gs.moveTo(0, 0); gs.bezierCurveTo(-0.012, 0.004, -0.03, -0.01, -0.036, -0.05); gs.bezierCurveTo(-0.04, -0.08, -0.03, -0.1, -0.012, -0.102);
      gs.bezierCurveTo(0.004, -0.1, 0.008, -0.085, 0.004, -0.06); gs.bezierCurveTo(0.002, -0.04, 0.012, -0.02, 0.016, 0.012); gs.lineTo(0, 0.02); gs.closePath();
      const gripGeo = new THREE.ExtrudeGeometry(gs, { depth: 0.022, bevelEnabled: true, bevelThickness: 0.003, bevelSize: 0.003, bevelSegments: 3, curveSegments: 10 });
      gripGeo.translate(0, 0, -0.011);
      const grip = mesh(gripGeo, mat({ color: 0x141414, roughness: 0.6 }), saw); grip.position.set(-0.16, 0.06, 0); grip.rotation.z = 0.35;
    })();
    saw.position.copy(V(Q.saw)); saw.rotation.set(0, 0, 0);
    K.setRest("saw", saw.position, saw.quaternion);
    const SAW_HOLD = { pos: [0.14, -0.13, -0.38], rot: [0.1, 0.5, -0.2] };
    K.addItem({ id: "saw", label: "Hacksaw", mesh: saw, station: "any", when: function () { const h = K.held(); return S().done.valve_out && !S().done.sawn && !(h && h.id === "saw") && !sawing; }, action: function () { K.take("saw", saw, SAW_HOLD); } });

    // The kerf: dark notches around the seam, cut from the front (+z) back.
    const kerf = [];
    const kerfMat = mat({ color: 0x0a0a0a, roughness: 0.9 });
    for (let i = 0; i < 36; i++) {
      const a = i / 36 * Math.PI * 2;
      const n = mesh(new THREE.BoxGeometry(0.006, 0.0016, 0.0016), kerfMat, K.valve);
      n.position.set(Math.cos(a) * 0.0336, 0.001, Math.sin(a) * 0.0336); n.rotation.y = Math.PI / 2 - a; n.visible = false; n.castShadow = false;
      kerf.push({ m: n, z: Math.sin(a) });
    }
    const dust = [];
    const dustMat = mat({ color: 0x2c2c2e, roughness: 0.9 });
    let sawK = 0, sawOff = 0, sawing = false, lastDir = 0;
    K.addItem({ id: "valve_saw", label: "Valve", mesh: viseHit, station: VISE, when: function () { const h = K.held(); return S().done.valve_in_vise && !S().done.sawn && h && h.id === "saw"; }, action: function () {
      sawing = true;
      busyTool = { obj: saw, place: function () {
        K.valve.getWorldPosition(tmpV);
        const depth = 0.034 - sawK * 0.068;
        tmpV2.set(sawOff, -0.001, depth).applyQuaternion(gripQuat);
        saw.position.copy(tmpV).add(tmpV2);
        saw.quaternion.copy(gripQuat); saw.rotateX(Math.PI / 2 - 0.12); // teeth into the seam, frame toward the player
      } };
      K.setDrag({
        axis: "x", stroke: true, pixels: 2600, holdSec: 1e9, holdDir: function () { return 0; },
        get: function () { return sawK; },
        set: function (k, dk, dt, dir) {
          const next = sawOff + dir * dk * 1.3; // about half a millimeter of blade travel per pixel
          const lim = 0.07;
          const effective = Math.abs(next) < lim ? dk : 0;
          sawOff = Math.max(-lim, Math.min(lim, next));
          sawK = Math.min(1, k - dk + effective); // k already includes dk; only strokes inside the blade travel count
          if (dir && dir !== lastDir) { lastDir = dir; K.burst(0.16, 0.1, "bandpass", 3000 + Math.random() * 800, 1.1); if (effective > 0) spawnDust(); }
          for (let i = 0; i < kerf.length; i++) kerf[i].m.visible = kerf[i].z > 1 - sawK * 2.05;
          if (sawK >= 1) {
            K.clearDrag(); busyTool = null; sawing = false;
            K.setRest("saw", V(Q.saw), new THREE.Quaternion());
            K.putDown();
            K.doStep("sawn");
          }
        }
      });
    } });
    // Sawn glass-filled nylon comes off as short curled black shavings, not dust.
    function shaving() {
      const d = mesh(new THREE.TorusGeometry(0.0012 + Math.random() * 0.0012, 0.00028, 4, 8, 2.5 + Math.random() * 2), dustMat);
      d.castShadow = false; d.rotation.set(Math.random() * 6, Math.random() * 6, Math.random() * 6);
      return d;
    }
    function spawnDust() {
      for (let i = 0; i < 4; i++) {
        const d = shaving(); K.group.add(d);
        K.valve.getWorldPosition(d.position); d.position.z += 0.03; d.position.x += (Math.random() - 0.5) * 0.02;
        dust.push({ m: d, v: new THREE.Vector3((Math.random() - 0.5) * 0.08, 0.02, 0.04 + Math.random() * 0.04), t: 0 });
      }
    }
    K.onTick(function (dt) {
      for (let i = dust.length - 1; i >= 0; i--) {
        const d = dust[i]; d.t += dt; d.v.y -= 9.81 * dt; d.m.position.addScaledVector(d.v, dt);
        const onBench = d.m.position.z < -2.125 && d.m.position.y < 0.906;
        if (onBench || d.m.position.y < 0.006) d.v.set(0, 0, 0);
        if (d.t > 8) { K.group.remove(d.m); d.m.geometry.dispose(); dust.splice(i, 1); }
      }
    });

    // Inside: a flattened seal on the seam face, the brass core with its pin, the spool and a rusted spring.
    const topHalf = new THREE.Group(); K.valve.add(topHalf);
    VP.top.concat([VP.ports.a.barb]).forEach(function (m) { topHalf.attach(m); });
    const MATS = window.EPIPHANY_ACT1_MATERIALS;
    const cutMat = K.storyMat(MATS.createNylonMaterial(THREE, { cut: true }));
    const cutBottom = mesh(new THREE.RingGeometry(0.0125, 0.0299, 36), cutMat, K.valve); cutBottom.rotation.x = -Math.PI / 2; cutBottom.position.y = 0.0004;
    const cutTop = mesh(new THREE.RingGeometry(0.0125, 0.0299, 36), cutMat, topHalf); cutTop.rotation.x = Math.PI / 2; cutTop.position.y = -0.0004;
    // The saw smears a thin lip of stress-whitened plastic along both edges of each cut face.
    const burrMat = mat({ color: 0x4d4a46, roughness: 0.85 });
    const burrs = [];
    [[K.valve, 0.0004], [topHalf, -0.0004]].forEach(function (b) {
      [0.0299, 0.0127].forEach(function (r) { const t = mesh(new THREE.TorusGeometry(r, 0.0005, 4, 48), burrMat, b[0]); t.rotation.x = Math.PI / 2; t.position.y = b[1]; t.scale.z = 0.6; t.visible = false; burrs.push(t); });
    });
    const bore = mesh(new THREE.CylinderGeometry(0.0125, 0.0125, 0.03, 24, 1, true), K.storyMat(MATS.createScoredBoreMaterial(THREE)), topHalf); bore.position.y = 0.016;
    bore.material.side = THREE.BackSide; bore.receiveShadow = false; // the wall is seen from inside the tube; the body's shadow would black it out
    bore.rotation.y = Math.PI; // the scored band faces the cut opening
    // Held up to look in, the half is tipped toward the bench lamp; a small warm light by the player's head stands in for that.
    const lookInLamp = new THREE.PointLight(0xffd9a8, 0, 0.7, 2); K.group.add(lookInLamp);
    K.onTick(function () {
      const h = K.held(), on = h && h.id === "top_half";
      lookInLamp.intensity += ((on ? 0.6 : 0) - lookInLamp.intensity) * 0.15;
      if (lookInLamp.intensity > 0.001) lookInLamp.position.copy(K.camera.position).add(new THREE.Vector3(0.12, 0.1, 0).applyQuaternion(K.camera.quaternion));
    });
    const boreHole = mesh(new THREE.CircleGeometry(0.0125, 24), mat({ color: 0x050505, roughness: 1 }), K.valve); boreHole.rotation.x = -Math.PI / 2; boreHole.position.y = 0.0003;
    const seal = mesh(new THREE.TorusGeometry(0.022, 0.0019, 8, 36), mat({ color: 0x121212, roughness: 0.8 }), K.valve); seal.rotation.x = Math.PI / 2; seal.scale.z = 0.45; seal.position.y = 0.0008;
    const core = new THREE.Group(); K.valve.add(core);
    const brass = K.storyMat(MATS.createCrustedBrassMaterial(THREE));
    const cup = mesh(new THREE.CylinderGeometry(0.0095, 0.0095, 0.022, 24), brass, core); cup.position.y = -0.011;
    const flange = mesh(new THREE.CylinderGeometry(0.0135, 0.0135, 0.0025, 24), brass, core); flange.position.y = 0.0;
    const boot = mesh(new THREE.CylinderGeometry(0.004, 0.0055, 0.006, 16), mat({ color: 0x1a1a1a, roughness: 0.8 }), core); boot.position.y = 0.004;
    const pin = mesh(new THREE.CylinderGeometry(0.0021, 0.0021, 0.016, 12), mat({ color: 0xc9cdd2, metalness: 1, roughness: 0.25 }), core); pin.position.y = 0.006;
    core.position.y = 0.0012; // the flange sits on the seam face; the cup hangs in the bottom half
    const spool = mesh(new THREE.CylinderGeometry(0.0112, 0.0112, 0.014, 24), mat({ color: 0x8a8578, roughness: 0.55 }), K.valve); spool.position.y = 0.022;
    class Helix extends THREE.Curve {
      getPoint(t, target) { const a = t * Math.PI * 2 * 6; return (target || new THREE.Vector3()).set(Math.cos(a) * 0.0128, t * 0.028, Math.sin(a) * 0.0128); }
    }
    const spring = mesh(new THREE.TubeGeometry(new Helix(), 160, 0.0012, 6, false), K.storyMat(MATS.createRustMaterial(THREE)), K.valve); spring.position.y = 0.0024;
    [seal, core, spool, spring, cutBottom, boreHole].forEach(function (m) { m.visible = false; });
    [cutTop, bore].forEach(function (m) { m.visible = false; });

    let apartK = 0;
    // Thick folded cotton shop rag with subtle draped folds and rolled edge hem, positioned clear of the dyno rig and calipers.
    const RAG_W = 0.114, RAG_D = 0.132, RAG_THICK = 0.0052, RAG_YAW = 0.06;
    function ragFoldAt(lx, lz) {
      const ex = Math.max(0, 1 - Math.pow(Math.abs(lx) / (RAG_W * 0.5), 4));
      const ez = Math.max(0, 1 - Math.pow(Math.abs(lz) / (RAG_D * 0.5), 4));
      const edgeTaper = ex * ez;
      const wave = Math.max(0, Math.sin(lx * 58 + lz * 24 + 0.9) * 0.0052 + Math.cos(lz * 48 - lx * 26) * 0.0038);
      const lift = wave * (0.25 + 0.75 * edgeTaper);
      const hemThick = RAG_THICK * (0.50 + 0.50 * Math.sqrt(edgeTaper));
      return { base: 0.0003 + lift * 0.35, top: 0.0003 + lift + hemThick };
    }
    const ragGeo = new THREE.BoxGeometry(RAG_W, RAG_THICK, RAG_D, 24, 2, 24);
    (function () {
      const a = ragGeo.attributes.position; const r = K.rnd(43);
      for (let i = 0; i < a.count; i++) {
        const lx = a.getX(i), ly = a.getY(i), lz = a.getZ(i);
        const f = ragFoldAt(lx, lz);
        const t = (ly / RAG_THICK) + 0.5; // 0 bottom, 0.5 mid, 1 top
        const jitter = (r() - 0.5) * 0.0005 * t;
        // Softly tuck outer perimeter edges inward slightly for a natural stitched hem contour.
        const edgeX = Math.abs(lx) / (RAG_W * 0.5), edgeZ = Math.abs(lz) / (RAG_D * 0.5);
        const pinch = (edgeX > 0.92 || edgeZ > 0.92) ? (1 - 0.015 * Math.abs(t - 0.5) * 2) : 1;
        a.setXYZ(i, lx * pinch, f.base + (f.top - f.base) * t + jitter, lz * pinch);
      }
      a.needsUpdate = true; ragGeo.computeVertexNormals();
    })();
    const ragMat = K.storyMat(MATS.createShopRagMaterial(THREE, { widthM: RAG_W, heightM: RAG_D }));
    const rag = mesh(ragGeo, ragMat);
    rag.position.copy(V(Q.rag));
    rag.rotation.y = RAG_YAW;
    rag.castShadow = true; rag.receiveShadow = true;
    const ragQuat = new THREE.Quaternion().setFromAxisAngle(UP, RAG_YAW);
    function ragWorldPoint(lx, lz, extraY) {
      const f = ragFoldAt(lx, lz);
      return new THREE.Vector3(lx, f.top + (extraY || 0), lz).applyQuaternion(ragQuat).add(rag.position);
    }

    // Digital caliper continuity: show 0.00 during Discovery until Roger performs the measurement / design step, then show 82.00.
    const calControl = (function () {
      const calRoot = K.ctx.root.getObjectByName("bench_calipers");
      let lcdMat = null, origMap = null, zeroMap = null, showingMeasured = null, forced = null;
      if (calRoot) {
        calRoot.traverse(function (c) {
          if (c.isMesh && c.material && c.material.name === "Mat_Caliper_LCD") {
            lcdMat = c.material;
            origMap = c.material.map;
          }
        });
      }
      const SEG = { "0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg", "5": "acdfg", "6": "acdefg", "7": "abc", "8": "abcdefg", "9": "abcdfg", " ": "" };
      function drawSeg7(ctx, str, x, y, h, on, ghost) {
        const w = h * 0.52, t = h * 0.105, gap = h * 0.018, adv = w + h * 0.20, skew = -0.09;
        function bar(px, py, len, horiz, color) {
          ctx.fillStyle = color; ctx.beginPath(); const half = t / 2;
          if (horiz) {
            ctx.moveTo(px + gap, py); ctx.lineTo(px + gap + half, py - half); ctx.lineTo(px + len - gap - half, py - half);
            ctx.lineTo(px + len - gap, py); ctx.lineTo(px + len - gap - half, py + half); ctx.lineTo(px + gap + half, py + half);
          } else {
            ctx.moveTo(px, py + gap); ctx.lineTo(px + half, py + gap + half); ctx.lineTo(px + half, py + len - gap - half);
            ctx.lineTo(px, py + len - gap); ctx.lineTo(px - half, py + len - gap - half); ctx.lineTo(px - half, py + gap + half);
          }
          ctx.closePath(); ctx.fill();
        }
        let cx = x;
        for (let i = 0; i < str.length; i++) {
          const ch = str[i];
          if (ch === ".") {
            ctx.fillStyle = on; ctx.save(); ctx.transform(1, 0, skew, 1, -skew * (y + h), 0);
            ctx.fillRect(cx - h * 0.115, y + h - t * 1.05, t * 1.1, t * 1.1); ctx.restore(); continue;
          }
          const lit = SEG[ch] || "";
          ctx.save(); ctx.transform(1, 0, skew, 1, -skew * (y + h), 0);
          const x0 = cx + t / 2, x1 = cx + w - t / 2, y0 = y + t / 2, y1 = y + h / 2, y2 = y + h - t / 2;
          const segs = { a: [x0, y0, w - t, true], g: [x0, y1, w - t, true], d: [x0, y2, w - t, true], f: [x0, y0, h / 2 - t / 2, false], b: [x1, y0, h / 2 - t / 2, false], e: [x0, y1, h / 2 - t / 2, false], c: [x1, y1, h / 2 - t / 2, false] };
          Object.keys(segs).forEach(function (k) {
            const s = segs[k], isOn = lit.indexOf(k) !== -1;
            if (!isOn && !ghost) return;
            bar(s[0], s[1], s[2], s[3], isOn ? on : ghost);
          });
          ctx.restore();
          cx += adv;
        }
      }
      function ensureZeroMap() {
        if (zeroMap || !origMap || !origMap.image) return zeroMap;
        const img = origMap.image;
        const W = img.width || 2048, H = img.height || 1024;
        const c = document.createElement("canvas"); c.width = W; c.height = H;
        const g = c.getContext("2d");
        g.drawImage(img, 0, 0, W, H);
        // Repaint only the 7-segment numeric field on the top-half LCD faceplate from 82.00 to 0.00.
        g.save();
        g.scale(W / 61, (H * 0.5) / 26);
        g.fillStyle = "#6b785f";
        g.fillRect(8.8, 3.9, 41.0, 13.7);
        const DARK = "#111611", GHOST = "rgba(34,44,30,0.13)";
        drawSeg7(g, " 0.00", 9.2, 4.6, 11.4, DARK, GHOST);
        g.globalAlpha = 0.16;
        drawSeg7(g, " 0.00", 9.55, 4.95, 11.4, "#20281c", null);
        g.globalAlpha = 1;
        g.restore();
        zeroMap = K.own(new THREE.CanvasTexture(c));
        zeroMap.flipY = origMap.flipY;
        zeroMap.colorSpace = origMap.colorSpace;
        zeroMap.anisotropy = origMap.anisotropy;
        zeroMap.needsUpdate = true;
        return zeroMap;
      }
      function apply(measured) {
        if (!lcdMat || !origMap) return;
        const want = !!measured;
        if (showingMeasured === want) return;
        const target = want ? origMap : ensureZeroMap();
        if (!target) return;
        lcdMat.map = target;
        lcdMat.needsUpdate = true;
        showingMeasured = want;
      }
      function sync() {
        if (forced !== null) { apply(forced); return; }
        const st = S();
        const measured = !!(st && st.done && (st.done.measured || st.done.sketch_done || st.done.walt_order || st.done.box_opened));
        apply(measured);
      }
      sync();
      K.onTick(sync);
      if (K.onDispose) K.onDispose(function () { if (lcdMat && origMap) { lcdMat.map = origMap; lcdMat.needsUpdate = true; } });
      return { set: function (val) { forced = val == null ? null : !!val; sync(); return showingMeasured ? "82.00" : "0.00"; }, reading: function () { return showingMeasured ? "82.00" : "0.00"; } };
    })();

    K.addItem({ id: "valve_open", label: "Valve", mesh: viseHit, station: VISE, when: function () { const st = S(); return st.done.sawn && !st.done.halves_apart && !K.held(); }, action: function () {
      [seal, core, spool, spring, cutBottom, boreHole, cutTop, bore].concat(burrs).forEach(function (m) { m.visible = true; });
      kerf.forEach(function (n) { n.m.visible = false; });
      K.setDrag({
        axis: "y", sign: 1, pixels: 320, holdSec: 1.5,
        get: function () { return apartK; },
        set: function (k) {
          apartK = k;
          topHalf.position.y = 0.05 * ease(k);
          topHalf.rotation.z = 0.2 * ease(k);
          K.setLoop("crack", 0.08 * (k < 0.2 ? 1 : 0), { type: "highpass", freq: 2400 });
          if (k >= 1) {
            K.setLoop("crack", 0); K.clearDrag();
            K.burst(0.06, 0.1, "highpass", 2800, 1.2);
            dribble(K.valve, 3);
            // Set the top half cleanly on top of the rag, bore up (dome height 0.0495 m sits flush on the cloth).
            K.group.attach(topHalf);
            const p0 = topHalf.position.clone(), q0 = topHalf.quaternion.clone();
            const p1 = ragWorldPoint(-0.022, 0.016, 0.0485), q1 = new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.PI, 1.25, 0.15));
            tween(0.7, function (q) { const e = ease(q); topHalf.position.lerpVectors(p0, p1, e); topHalf.position.y += Math.sin(e * Math.PI) * 0.05; topHalf.quaternion.slerpQuaternions(q0, q1, e); }, function () {
              K.burst(0.05, 0.05, "lowpass", 500, 0.7);
              // A few shavings came along on the half and dropped onto the rag surface.
              for (let i = 0; i < 7; i++) {
                const d = shaving(); K.group.add(d);
                d.position.copy(ragWorldPoint(-0.02 + (Math.random() - 0.5) * 0.06, 0.02 + (Math.random() - 0.5) * 0.05, 0.0012));
              }
              K.setRest("top_half", topHalf.position, topHalf.quaternion);
              K.doStep("halves_apart");
            });
          }
        }
      });
    } });
    // Each part comes up to the light to be looked at, then seats cleanly on top of the rag.
    const inspectables = {};
    function inspectable(id, obj, label, pose, step, line, restAt) {
      let picked = false;
      inspectables[id] = { obj: obj, pose: pose };
      K.addItem({ id: id, label: function () { const h = K.held(); return h && h.id === id ? "Put it down" : label; }, mesh: obj, station: "any",
        when: function () { return S().done.halves_apart; }, // taking one part puts the one in hand down
        action: function () {
          const h = K.held();
          if (h && h.id === id) { K.putDown(); return; }
          if (!picked) {
            picked = true;
            K.group.attach(obj);
            K.setRest(id, ragWorldPoint(restAt[0], restAt[2], restAt[1]), new THREE.Quaternion().setFromEuler(new THREE.Euler(restAt[3] || 0, restAt[5] || 0, restAt[4] || 0)));
          }
          K.take(id, obj, pose);
          after(0.9, function () { if (!S().done[step]) { K.doStep(step); K.say(line); } });
        } });
    }
    // Bridge to the assembly (until beats 11 to 30 exist): once the spring, the bore and the core have been looked at,
    // the narrator covers the days, the parts are ordered and delivered, and the box is opened onto the bench.
    let bridged = false;
    K.onTick(function () {
      const st = S();
      if (bridged || !st.done.spring_seen || !st.done.bore_seen || !st.done.core_seen || st.done.box_opened) return;
      bridged = true;
      after(4, function () {
        K.say("n_bridge");
        after(7, function () {
          if (!S().done.walt_order) K.doStep("walt_order");
          const r = K.SIM.sleepAndWake(K.ctx.getState(), { until: "parts_delivered" });
          if (r.ok) K.ctx.setState(r.state);
          const o = K.doStep("box_opened");
          if (!o || !o.ok) console.error("[act1] bridge to the assembly failed: " + (o && o.reason));
        });
      });
    });
    // Spring outer coil radius is 0.014 m (0.0128 + 0.0012 tube), top_half inverted dome height is 0.049 m, core flange radius is 0.0135 m.
    inspectable("spring", spring, "Spring", { pos: [0.0, -0.02, -0.2], rot: [0.5, 0, 0.3], read: true }, "spring_seen", "p_rusted", [0.026, 0.0144, -0.036, Math.PI / 2, 0]);
    inspectable("top_half", topHalf, "Valve half", { pos: [0.0, -0.01, -0.2], rot: [-0.8, 0.45, 0.2], read: true }, "bore_seen", "p_chewed", [-0.022, 0.0485, 0.016, Math.PI, 0.15, 1.25]);
    inspectable("core", core, "Brass core", { pos: [0.0, -0.01, -0.17], rot: [0.35, 0, 0.25], read: true }, "core_seen", "p_huh", [0.026, 0.0140, 0.032, 0, Math.PI / 2]);

    // ---------- Debug for proof scripts ----------
    Object.assign(K.debug, {
      Q: Q,
      // Lookdev only: puts an opened-valve part straight into its held inspection pose, whatever the story state.
      inspect: function (id) {
        [seal, core, spool, spring, cutBottom, boreHole, cutTop, bore].concat(burrs).forEach(function (m) { m.visible = true; });
        const it = inspectables[id]; if (!it) return "no such part";
        K.group.attach(it.obj); K.take(id, it.obj, it.pose); return "ok";
      },
      inspectPose: function (id, rot) { inspectables[id].pose.rot = rot; return "ok"; },
      readManual: function (page) { K.take("manual", book, READ_OPEN); setBookOpen(1); if (page) bendLeaf(1); leaf.visible = !!page; return "ok"; },
      sawAtVise: function () { K.valve.getWorldPosition(tmpV); saw.position.copy(tmpV).add(new THREE.Vector3(0, -0.001, 0).applyQuaternion(gripQuat)); saw.quaternion.copy(gripQuat); saw.rotateX(Math.PI / 2 - 0.12); return "ok"; },
      boreTurn: function (y) { bore.rotation.y = y; return "ok"; },
      lookInLamp: function (i) { lookInLamp.intensity = i; return "ok"; },
      caliperReading: function (measured) { return arguments.length ? calControl.set(measured) : calControl.reading(); },
      stage2: function () { return { manual: manualState, pan: panK, cock: cockK, clamp: clampK, hose: hoseK, bolt: boltK, jaw: jawK, saw: sawK, apart: apartK, heat: heat, caliper: calControl.reading() }; }
    });
  });
})();
