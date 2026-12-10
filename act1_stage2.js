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
    rag: [-0.83, 0.903, -2.22] // folded on the clear patch between the vise and the dyno rig, in the vise view
  };

  // Q was measured on the old room and car; re-anchor it once to the bench group, the shelving and epi-garage's car.
  let anchored = false;
  function anchorQ(a) {
    if (anchored || !a) return;
    anchored = true;
    const shift = function (list, d) { list.forEach(function (p) { p[0] += d[0]; p[1] += d[1]; p[2] += d[2]; }); };
    shift([Q.manualBench, Q.stool, Q.sit.pos, Q.sit.look, Q.vise, Q.viseView.pos, Q.viseView.look, Q.saw, Q.rag], a.bench);
    shift([Q.manualShelf], a.shelf);
    // The drain: the pan goes under epi-garage's radiator drain cock, and the crouch view follows the cock.
    shift([Q.cock, Q.panUnder, Q.panStart], a.cock);
    // Lying on the floor 0.95 m in front of the cock, under the nose: the cock, the pan sliding under it, the cardboard.
    Q.drain.pos = [Q.cock[0] + 0.05, 0.22, Q.cock[2] - 0.95]; Q.drain.look = [Q.cock[0], Q.cock[1] - 0.05, Q.cock[2]];
    // Over the vise at arm's length, with the bench to its right where the halves, the spring and the rag go.
    Q.viseView.pos = [Q.vise[0] + 0.32, Q.vise[1] + 0.42, Q.vise[2] + 0.3]; Q.viseView.look = [Q.vise[0] + 0.02, Q.vise[1] + 0.1, Q.vise[2]];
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
    const panFluidMat = K.own(window.EPIPHANY_ACT1_MATERIALS.createCoolantMaterial(THREE, { thickness: 0.02 }));
    const panFluid = mesh(new THREE.CircleGeometry(0.21, 32), panFluidMat, pan); panFluid.rotation.x = -Math.PI / 2; panFluid.scale.set(0.95, 0.7, 1); panFluid.position.y = 0.004; panFluid.visible = false;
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
    const drainStreamMat = K.own(window.EPIPHANY_ACT1_MATERIALS.createCoolantMaterial(THREE, { thickness: 0.006 }));
    const drainStream = mesh(new THREE.CylinderGeometry(0.003, 0.0026, 1, 8), drainStreamMat); drainStream.visible = false; drainStream.castShadow = false;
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
    // Where the stream lands, rings spread across the coolant and fade.
    const ripples = [];
    const rippleMat = mat({ color: 0xd8efe0, roughness: 0.1, transparent: true, opacity: 0, depthWrite: false });
    function spawnRipple(x, y, z) {
      const r = mesh(new THREE.RingGeometry(0.9, 1, 32), rippleMat.clone(), K.group); r.castShadow = false; r.receiveShadow = false;
      r.rotation.x = -Math.PI / 2; r.position.set(x, y + 0.0008, z); r.scale.setScalar(0.004);
      ripples.push({ m: r, t: 0 });
    }
    K.onTick(function (dt) {
      for (let i = ripples.length - 1; i >= 0; i--) {
        const q = ripples[i]; q.t += dt; const k = q.t / 1.1;
        q.m.scale.setScalar(0.004 + 0.05 * k); q.m.material.opacity = 0.35 * (1 - k);
        if (k >= 1) { K.group.remove(q.m); q.m.geometry.dispose(); q.m.material.dispose(); ripples.splice(i, 1); }
      }
    });
    let rippleClock = 0;
    function startDrain() {
      draining = true;
      panFluid.visible = true;
      const r0 = K.reservoirLevel();
      tween(5.5, function (k) {
        const edge = Math.min(1, k * 6, (1 - k) * 5 + 0.15);
        tmpV.copy(cock.position); tmpV.y -= 0.024;
        const surf = pan.position.y + 0.004 + panFill * 0.05;
        const len = Math.max(0.01, tmpV.y - surf);
        drainStream.visible = true;
        drainStream.position.set(tmpV.x, tmpV.y - len / 2, tmpV.z);
        drainStream.scale.set(edge, len, edge);
        rippleClock += 1; if (edge > 0.3 && rippleClock % 9 === 0) spawnRipple(tmpV.x, surf, tmpV.z);
        panFill = k;
        panFluid.position.y = 0.004 + panFill * 0.05;
        const sc = 0.6 + 0.4 * panFill; panFluid.scale.set(0.95 * sc, 0.7 * sc, 1);
        K.setReservoirLevel(r0 * (1 - 0.85 * k));
        K.setLoop("drain", 0.14 * edge, { type: "bandpass", freq: 1100, q: 1.2, am: [6, 0.05] });
      }, function () {
        drainStream.visible = false; K.setLoop("drain", 0);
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
    const glbVise = K.ctx.root.getObjectByName("bench_vise");
    if (glbVise) glbVise.visible = false; // replaced by a vise whose jaw moves, until epi-garage's has a jaw node
    const vise = new THREE.Group(); K.group.add(vise);
    const iron = mat({ color: 0x3b4a58, metalness: 0.55, roughness: 0.55 });
    const steel = mat({ color: 0xb7bcc2, metalness: 1, roughness: 0.3 });
    const serr = K.canvasTex(128, 64, function (g, w, h) { g.fillStyle = "#9da3a9"; g.fillRect(0, 0, w, h); g.strokeStyle = "#5a5f64"; g.lineWidth = 2; for (let i = -h; i < w; i += 6) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i + h, h); g.moveTo(i + h, 0); g.lineTo(i, h); g.stroke(); } });
    const jawMat = mat({ map: serr, metalness: 0.9, roughness: 0.4 });
    const vx = Q.vise[0], vz = Q.vise[2];
    const base = mesh(new THREE.CylinderGeometry(0.085, 0.095, 0.025, 28), iron, vise); base.position.set(vx, 0.9125, vz - 0.05);
    const bodyV = mesh(new THREE.BoxGeometry(0.12, 0.085, 0.13), iron, vise); bodyV.position.set(vx, 0.967, vz - 0.07);
    const anvil = mesh(new THREE.BoxGeometry(0.1, 0.02, 0.06), iron, vise); anvil.position.set(vx, 1.02, vz - 0.12);
    const fixedJaw = mesh(new THREE.BoxGeometry(0.115, 0.05, 0.03), iron, vise); fixedJaw.position.set(vx, Q.jawTop - 0.025, Q.jawFace - 0.015);
    const fixedPad = mesh(new THREE.BoxGeometry(0.11, 0.032, 0.004), jawMat, vise); fixedPad.position.set(vx, Q.jawTop - 0.017, Q.jawFace - 0.002);
    const slide = new THREE.Group(); vise.add(slide);
    const beam = mesh(new THREE.BoxGeometry(0.06, 0.045, 0.2), iron, slide); beam.position.set(vx, 0.965, Q.jawFace + 0.1);
    const moveJaw = mesh(new THREE.BoxGeometry(0.115, 0.05, 0.03), iron, slide); moveJaw.position.set(vx, Q.jawTop - 0.025, Q.jawFace + 0.015);
    const movePad = mesh(new THREE.BoxGeometry(0.11, 0.032, 0.004), jawMat, slide); movePad.position.set(vx, Q.jawTop - 0.017, Q.jawFace + 0.002);
    const nose = mesh(new THREE.BoxGeometry(0.07, 0.06, 0.03), iron, slide); nose.position.set(vx, 0.965, Q.jawFace + 0.2);
    const screwRod = mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.26, 12), steel, slide); screwRod.rotation.x = Math.PI / 2; screwRod.position.set(vx, 0.965, Q.jawFace + 0.12);
    const handle = new THREE.Group(); slide.add(handle); handle.position.set(vx, 0.965, Q.jawFace + 0.225);
    const bar = mesh(new THREE.CylinderGeometry(0.0055, 0.0055, 0.2, 10), steel, handle); bar.rotation.z = Math.PI / 2;
    [-1, 1].forEach(function (s) { const b = mesh(new THREE.SphereGeometry(0.011, 12, 10), steel, handle); b.position.x = s * 0.1; });
    let jawK = 0; // 0 open (jawOpen), 1 shut on the barb (jawShut)
    function setJaw(k) { jawK = k; slide.position.z = Q.jawOpen + (Q.jawShut - Q.jawOpen) * k; handle.rotation.z = k * Math.PI * 7; }
    setJaw(0);
    const viseHit = invisibleBox(0.16, 0.12, 0.22, [vx, 1.0, Q.jawFace + 0.05]);
    const VISE = { pos: Q.viseView.pos, look: Q.viseView.look };
    // Gripped by port b's barb, the body beside the jaws, the seam just above them.
    const gripPos = new THREE.Vector3(vx + 0.09, Q.jawTop - 0.0115 + 0.016, Q.jawFace + Q.jawShut / 2);
    const gripQuat = new THREE.Quaternion();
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
        saw.position.set(tmpV.x + sawOff, tmpV.y - 0.001, tmpV.z + depth);
        saw.quaternion.identity(); saw.rotateX(Math.PI / 2 - 0.12); // teeth into the seam (-z), frame toward the player, tipped up a little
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
    const rag = mesh(new THREE.PlaneGeometry(0.2, 0.16, 12, 12), K.storyMat(MATS.createShopRagMaterial(THREE, { widthM: 0.2, heightM: 0.16 })));
    // Soft folds 1 to 2 cm high, so it reads as cloth and not paper.
    (function () {
      const a = rag.geometry.attributes.position; const r = K.rnd(43);
      for (let i = 0; i < a.count; i++) { const x = a.getX(i), y = a.getY(i); a.setZ(i, Math.max(0, Math.sin(x * 38 + 1.3) * 0.011 + Math.sin(y * 29 + x * 11) * 0.007) + r() * 0.002); }
      a.needsUpdate = true; rag.geometry.computeVertexNormals();
    })();
    rag.rotation.x = -Math.PI / 2; rag.position.copy(V(Q.rag)); rag.position.y += 0.002; rag.castShadow = false;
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
            // Set the top half on the rag, bore up.
            K.group.attach(topHalf);
            const p0 = topHalf.position.clone(), q0 = topHalf.quaternion.clone();
            const p1 = V(Q.rag).add(new THREE.Vector3(-0.06, 0.035, 0.02)), q1 = new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.PI, 0, 0.3));
            tween(0.7, function (q) { const e = ease(q); topHalf.position.lerpVectors(p0, p1, e); topHalf.position.y += Math.sin(e * Math.PI) * 0.05; topHalf.quaternion.slerpQuaternions(q0, q1, e); }, function () {
              K.burst(0.05, 0.05, "lowpass", 500, 0.7);
              // A few shavings came along on the half and dropped onto the rag.
              for (let i = 0; i < 7; i++) { const d = shaving(); K.group.add(d); d.position.copy(p1).add(new THREE.Vector3((Math.random() - 0.5) * 0.07, -0.033, (Math.random() - 0.5) * 0.05)); }
              K.setRest("top_half", topHalf.position, topHalf.quaternion);
              K.doStep("halves_apart");
            });
          }
        }
      });
    } });
    // Each part comes up to the light to be looked at, then goes onto the rag.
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
            K.setRest(id, V(Q.rag).add(new THREE.Vector3(restAt[0], restAt[1], restAt[2])), new THREE.Quaternion().setFromEuler(new THREE.Euler(restAt[3] || 0, 0, restAt[4] || 0)));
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
    inspectable("spring", spring, "Spring", { pos: [0.0, -0.02, -0.2], rot: [0.5, 0, 0.3], read: true }, "spring_seen", "p_rusted", [0.07, 0.004, -0.05, Math.PI / 2, 0]);
    inspectable("top_half", topHalf, "Valve half", { pos: [0.0, -0.01, -0.2], rot: [-0.8, 0.45, 0.2], read: true }, "bore_seen", "p_chewed", [-0.06, 0.035, 0.02, Math.PI, 0.3]);
    inspectable("core", core, "Brass core", { pos: [0.0, -0.01, -0.17], rot: [0.35, 0, 0.25], read: true }, "core_seen", "p_huh", [0.02, 0.012, 0.04, 0, Math.PI / 2]);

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
      sawAtVise: function () { K.valve.getWorldPosition(tmpV); saw.position.set(tmpV.x, tmpV.y - 0.001, tmpV.z); saw.quaternion.identity(); saw.rotateX(Math.PI / 2 - 0.12); return "ok"; },
      boreTurn: function (y) { bore.rotation.y = y; return "ok"; },
      lookInLamp: function (i) { lookInLamp.intensity = i; return "ok"; },
      stage2: function () { return { manual: manualState, pan: panK, cock: cockK, clamp: clampK, hose: hoseK, bolt: boltK, jaw: jawK, saw: sawK, apart: apartK, heat: heat }; }
    });
  });
})();
