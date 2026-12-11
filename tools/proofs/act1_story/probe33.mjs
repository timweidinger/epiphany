// The player's car in the lot: its meshes, largest first, with their material names (to pick the body shell).
import { open } from "./lib.mjs";
const g = await open({ ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
for (let i = 0; i < 300; i++) { const v = await g.page.evaluate(() => window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view()); if (v && v.phase === "lot" && v.space) break; await g.wait(300); }
await g.wait(3000);
console.log(JSON.stringify(await g.page.evaluate(() => {
  const s = window.__EPIPHANY__.getView().scene; let car = s.getObjectByName("car_door_fl");
  while (car.parent && car.parent.parent && !/^plant_lot$/.test(car.parent.name) && car.parent.type !== "Scene") { if (car.parent.name && /root|plant_lot/.test(car.parent.name)) break; car = car.parent; }
  const out = []; let n = 0;
  car.traverse((o) => { if (!o.isMesh) return; n++; o.geometry.computeBoundingSphere(); const sp = o.geometry.boundingSphere.clone().applyMatrix4(o.matrixWorld); const m = [].concat(o.material)[0]; out.push([Math.round(sp.radius * 100) / 100, o.name, m && m.name, o.parent && o.parent.name]); });
  out.sort((a, b) => b[0] - a[0]);
  return { car: car.name, parent: car.parent && car.parent.name, meshes: n, top: out.slice(0, 40) };
}), null, 0));
await g.browser.close();
