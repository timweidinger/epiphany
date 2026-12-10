// K01 probe: walk straight at the car from several points and report the closest the eye gets to the car's footprint.
const car = await page.evaluate(() => window.__EPIPHANY__.findObjects("^prop_car$")[0]);
log("car bounds", car.min, car.max);
const shell = await page.evaluate(() => window.__EPIPHANY__.findObjects("shell|wall|garage_door|sectional").filter(o => o.shown).slice(0, 12).map(o => [o.name, o.min, o.max]));
log("shell", shell);
const inside = p => p.x > car.min[0] && p.x < car.max[0] && p.z > car.min[2] && p.z < car.max[2];
const gap = p => Math.max(car.min[0] - p.x, p.x - car.max[0], car.min[2] - p.z, p.z - car.max[2]);
const cx = (car.min[0] + car.max[0]) / 2, cz = (car.min[2] + car.max[2]) / 2;
const starts = [[0.95, 0.35], [-0.2, 2.5], [0.4, -1.0], [2.5, 2.5], [-0.6, 0.3]];
for (const [x, z] of starts) {
  const yaw = Math.atan2(-(cx - x), -(cz - z));
  await page.evaluate(p => window.__qaFP.setPose(p), { x, z, yaw, pitch: -0.2 }); await sleep(400);
  const p0 = await page.evaluate(() => window.__qaFP.getPose());
  await page.keyboard.down("KeyW"); let minGap = 99, anyInside = false;
  for (let i = 0; i < 20; i++) { await sleep(200); const p = await page.evaluate(() => window.__qaFP.getPose()); minGap = Math.min(minGap, gap({ x: p.x, z: p.z })); if (inside(p)) anyInside = true; }
  await page.keyboard.up("KeyW"); const p1 = await page.evaluate(() => window.__qaFP.getPose());
  log("from", [x, z], "set->", [p0.x, p0.z], "end", [+p1.x.toFixed(2), +p1.z.toFixed(2)], "min gap to car bbox (m)", +minGap.toFixed(2), "inside bbox:", anyInside);
  await shot("kc_k01_from_" + x + "_" + z);
}
