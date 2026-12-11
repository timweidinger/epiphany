# Act 1: The Discovery

Status: revision 3. Tim approved the design on 2026-12-10: candidate A ("Hold music") and every option, (a) to (h). Build is in progress in five stages.
Branch: `wt/epiphany-act1-story-r17`. Date: 2026-12-10.

Revision 2 applies four requirements from Tim: every beat is played by hand in the 3D garage; every event is animated, nothing appears or switches state; the player has a short inner voice; and the screen is empty unless something is needed to progress.

## 1. Summary

Today Act 1 hands the player the idea and 20 finished parts. This design makes the player find the idea first.

The new Act 1 in one paragraph: he was laid off on Friday. On Saturday morning his 15-year-old sedan is dripping coolant onto a sheet of cardboard on the garage floor. He traces the leak with UV dye and a flashlight to a cracked plastic valve, unbolts it, and saws it open in the vise. He drops its crusty brass core into a pot on the hot plate to clean it, and calls the dealer from the wall phone. While the parts counter quotes $389 and a six-week backorder, the pot ticks. The pin on the old core has pushed out by itself. "Wait a second..." The wax still works; everything around it failed. He measures it on purpose, reading the thermometer and the steel rule: 82 C, 8 mm. The laptop and a coffee can on the shelf show that every unit cracks on the same seam. He sketches a metal body with real seals, builds two prototypes from fittings in his own parts bin that fail in specific ways (one leaks, one sticks), and then builds the 20-part version that works. He proves it on the dyno, fits one to the car, and ships the other to an engineer who told him on the phone that it would never pass.

Everything happens in the existing garage. No new scene, no trips, no shop menu, no text panels.

Projected first playthrough: 47.5 minutes without the lathe beat, 50.0 with it, after the trims listed in section 4. These are estimates from beat counts, not measurements.

Decisions for Tim:

1. The "Wait a second..." moment: three candidates in section 5. Recommended: **A, "Hold music"**.
2. The player: a man of about 38 (section 3). The hands, the story and the voice must agree, so this needs a yes.
3. Options (a) to (e) plus three extras in section 8. Recommended: yes to all five, with two of them narrowed.
4. Four realism problems in the existing Act 1 that this design exposes (section 10).
5. The narrator and inner-voice split (section 9) retires or rewrites eight existing narrator lines.

## 2. The engineering (Part 1 research)

### 2.1 What the part is

A wax thermostatic element is a small metal cup filled with wax, closed by a rubber sleeve or diaphragm around a steel pin. When the wax melts it expands (5 to 20 percent by volume) and squeezes the pin out. When it cools, a return spring pushes the pin back. No electronics. Sergius Vernet patented it in the 1930s (US 2,115,501, filed 1934). Strokes run from 1.5 to 16 mm depending on the element. [S1, S2]

Cars use the same element in several valves:

- **The engine thermostat.** It keeps coolant circulating inside the engine (the bypass loop) until the engine is warm, then opens the path to the radiator. A real service-manual spec: starts to open at 80 to 84 C, fully open at 95 C, lift at least 8.5 mm. [S3]
- **Transmission thermal bypass valves.** Same element, routes cold transmission fluid around the cooler. Opening temperatures vary by model, from 61 to 90 C. [S7, S8]
- **Engine oil cooler thermostats.** Sandwich plates that open at about 71 to 93 C. [S11]

So the game's two headline numbers are real. An "82" thermostat (180 F) is a standard rating, and 8 mm is a standard full lift. [S3, S12]

### 2.2 What the game's valve is

The existing parts list already describes a remote-mounted, 3-port engine thermostat valve: a coolant inlet from the engine, a bypass port back to the water pump, a radiator outlet, a wax element, a spool, a return spring, an air-bleed jiggle pin and a fail-safe relief disc. The existing bench note says it goes in the 19 mm upper coolant bypass hose. This design keeps all of that. No part names change.

### 2.3 How these parts really fail

| Failure | Cause | What the owner notices | Source |
|---|---|---|---|
| Stuck open | Broken or weak return spring, a bad element, debris holding the valve off its seat | Slow warm-up, temperature gauge stays low, heater lukewarm, worse fuel economy, engine code P0128 | S4, S6 |
| Stuck closed | The wax leaks out of the element, so nothing pushes the pin. A patent on fail-safe thermostats calls this the typical failure. | Overheating | S5 |
| External leak | Plastic housings go brittle with heat cycles and crack; seals flatten | Coolant drips, a sweet smell, a low reservoir, colored crust near the leak | S9, S10, S13 |
| Stuck guide | On transmission valves, a plastic guide breaks or debris jams the plunger | Fluid runs hot | S7, S8 |

Evidence strength: the stuck-open and stuck-closed modes are well sourced. For cracked plastic housings I have owner complaint records for one model and vendors selling aluminum replacements [S9, S10]. That shows the failure and the upgrade market are real. It does not prove "widespread across all makes" at the level of a manufacturer bulletin, so the game should claim the problem for its own invented model only.

Cold running costs real money: a gasoline car gets about 15 percent lower city fuel economy at 20 F than at 77 F, and up to 24 percent lower on short trips. [S14]

### 2.4 What a garage inventor can plausibly improve

The wax element is a bought part. Nobody makes one in a garage, and nobody needs to: it is 90 years old and it works. The discovery in this design is therefore not the wax. It is that the element in the failed part still passes the factory test, and that the parts wrapped around it are what failed. The ThermoLock-82 keeps a standard 82 C element and replaces everything else:

| ThermoLock-82 claim | What the stock part does | What the prototype does | Existing part |
|---|---|---|---|
| Zero leak | Two plastic shells snapped together on a molded seam with a flat seal | Machined aluminum body, O-rings in machined grooves, three bolts | 1, 11, 15, 16, 17 to 19 |
| Lower friction | The spool slides in a bare plastic bore that scores and binds | Spool runs in a PTFE-bronze guide bushing, so the pin pushes straight | 2, 10 |
| Opens at 82 C, every time | Trapped air and friction make it open late and jump | Jiggle-pin air bleed plus the guide bushing | 9 |
| 8 mm stroke | Same element, but binding eats part of the stroke | Full stroke reaches the spool | 5, 6, 7 |
| Fails safe | If the wax leaks out, it fails closed and the engine overheats | A relief disc opens a path to the radiator on overpressure | 13, 14 |
| Serviceable | Sealed assembly, replace the whole thing | Three bolts, swap the element in five minutes | 17 to 19 |

Two honest limits, so that an engineer does not laugh:

- "82 C" is not new physics. It is the rating of the element. The player's measurement confirms the old element is still in spec, and the product is named after the number the player read off their own thermometer.
- "Zero leak" should always be stated as a bench result with conditions: 0.0 sccm at 1.5 bar.

The O-ring and guide-bushing reasoning is standard practice. An O-ring in a groove allows metal-to-metal contact between the two parts, so the seal does not depend on how evenly a flat gasket is squeezed; stick-slip comes from a large gap between static and sliding friction. I could confirm the stick-slip definition from an opened source [S15]. The O-ring handbook pages would not open, so treat that sentence as trade knowledge, not a citation.

### 2.5 Sources

Real company and product names appear only in this list. Nothing in the game uses them.

- S1: Wax thermostatic element, Wikipedia. https://en.wikipedia.org/wiki/Wax_thermostatic_element
- S2: Wax motor, Wikipedia (expansion and force figures). https://en.wikipedia.org/wiki/Wax_motor
- S3: A 1.6 L engine service manual, thermostat inspection: heat in water, read start-to-open temperature and full-open lift; 80 to 84 C, 95 C, more than 8.5 mm. https://mazda3.neocities.org/esicont/srvc/html/id0112s3801300.html
- S4: Thermostat diagnosis, stuck open and stuck closed symptoms. https://www.aa1car.com/library/thermostat_diagnose_replace.htm
- S5: US Patent 5,381,952, fail-safe thermostat: loss of the expansive material makes a typical thermostat fail closed. https://patents.google.com/patent/US5381952
- S6: Code P0128 symptoms. https://www.samarins.com/diagnose/p0128.html
- S7: Transmission cooler bypass systems, opening temperatures and failure modes. https://gearsmagazine.com/magazine/keep-your-cool-cooler-bypass-systems/
- S8: A manufacturer's updated thermal bypass valve (90 C replaced by 70 C) and a broken plastic guide case. https://gm-techlink.com/?p=15389 and https://www.alldata.com/us/en/TT/suburban-trans-runs-hot-limp-mode
- S9: Owner complaints, cracked plastic thermostat housing, average 117,800 miles. https://carcomplaints.com/Ford/Focus/2003/cooling_system/cracked_thermostat_housing.shtml
- S10: An aluminum replacement for a brittle plastic thermostat housing, about $80 to $95. https://www.fleeceperformance.com/ford/thermostat-housing-upgrade-for-2011-2025-6-7l-power-stroke.html
- S11: Thermostatic oil sandwich plate, 71, 85 and 93 C options. https://www.mishimoto.com/m22-thermostatic-oil-sandwich-plate.html
- S12: A 180 F (82.2 C) thermostat with a copper case and wax compound. https://motorad.com/part/299-180
- S13: Coolant colors, sweet smell, fluorescein dye that glows green under UV, about 15 psi system pressure. https://engineerfix.com/what-color-is-leaking-coolant/ , https://en.wikipedia.org/wiki/Antifreeze , https://en.wikipedia.org/wiki/Radiator_(engine_cooling)
- S14: Fuel economy in cold weather. https://fueleconomy.gov/FEG/coldweather.shtml
- S15: Stick-slip in plain bearings. https://www.igus.com/info/plain-bearings-iglide-plastic-bushings-coefficients-of-friction-ca
- S16: Thermostat air bleeds and jiggle valves. https://www.coolcatcorp.com/thermostats/Air%20Bleeds.html
- S17: Repair cost estimates for a thermostat housing replacement ($613 to $716 total). https://repairpal.com/estimator/thermostat-housing-replacement-cost

Not confirmed from an opened page, used as common shop practice only: cardboard under the car to locate a drip, the UV dye procedure, the white or green crust of dried coolant, and a numeric response time for a wax element.

## 3. Story facts

- **When and where:** a Saturday in late October, a one-car garage in the Detroit area. The whole act happens inside the garage and at its two doors.
- **The player:** a man of about 38. Proposed for Tim to confirm. Reasons: Tim refers to the character as "him"; epi-narrator has cast a man in his 30s; the story gives him roughly 15 years on a plant floor, a 15-year-old car bought new or nearly new, and a late father who was a machinist. First-person hands, if they are added, are a working man's hands in his late 30s. He is capable, dry and understated.
- **His situation:** laid off on Friday from Halvorsen Stamping (invented). The last check is $2,400. The pay stub and a cardboard box of locker things sit on the bench.
- **The car:** a 15-year-old Meridian Alder sedan, 168,000 miles. Meridian Auto is the invented automaker that already places the pilot order. Making the car a Meridian means the part that fails is Meridian's own, which is why a Meridian engineer cares.
- **The stock part:** Meridian's plastic coolant thermal bypass valve. Dealer price $389, national backorder. He has replaced it once before and kept the old one in a coffee can.
- **Other invented names:** Dunmore Tool and Die (the job shop, run by Walt, who he knows from the plant), AlderOwners (the forum).

## 4. Beat sheet

The beat sheet is two tables with the same beat numbers. Table A is the story and pacing. Table B is the 3D playability check that Tim asked for: the objects, the interaction, what changes in the world, and the animation with its builder. Every beat has all four; a beat that could not be given them was redesigned or cut (see "What changed from revision 1" below).

**Inputs.** Walk and look as today. E takes or uses the thing under the crosshair. Click acts with the held tool. Hold and drag makes a continuous motion (turn, pull, saw, pour, trace). These match the existing interactions as I understand them; epi-assembly is confirming.

**Screen.** Empty by default. Each beat has a world cue that draws the player to it. The one-line objective appears only if the player makes no progress for about 20 seconds, and fades when they act. Instrument readings are read off the instruments. No number, choice or page appears as an overlay.

**Time.** Nothing fades to black to skip time. Short waits are a time-lapse the player watches in the world: the wall clock's hands sweep and the light from the window moves. Nights use the existing house-door sleep.

**Voices in Table A.** `n_` is the narrator, `p_` is the player's inner voice, `v_` is a phone voice. The text is in section 9.

### Table A: story and pacing

| # | Beat | Place | Play min | Game clock | Voice | World cue | Objective if stalled |
|---|---|---|---|---|---|---|---|
| | **Day 1, Saturday** | | | | | | |
| 1 | Read the pay stub | Bench | 0.5 | 8:10 AM | `n_open` | Bench lamp is on over the stub; a slow drip is audible from the car | Check on the car |
| 2 | Slide out the cardboard; a drop falls and spreads | Car, front | 0.5 | 8:15 | `p_not_condensation` | The drip sound; a corner of cardboard sticks out from under the bumper | Find what is dripping |
| 3 | Dab the spot with a paper towel | Car, front | 0.2 | 8:17 | `p_coolant` | Towel roll stands on the fender | Check the fluid |
| 4 | Pour UV dye and coolant into the low reservoir | Shelf, engine bay | 1.0 | 8:20 | (none) | Reservoir level sits visibly below MIN; dye bottle and jug are at the front of the shelf | Add dye and top up |
| 5 | Raise the garage door, turn the key, tape the thermometer to the upper hose, watch ten minutes pass | Door, driver's door, engine bay | 1.5 | 8:25 to 8:40 | `p_door_first_*` if the key is tried with the door down; `p_still_cold` | Keys hang in the ignition with the driver's door ajar | Run the engine ten minutes |
| 6 | Shop light off, UV flashlight on, follow the glowing trail up to the valve | Engine bay | 2.0 | 8:45 | `p_there`, then `p_plastic` | The UV flashlight lies on the fender; one glowing drop is visible on the cardboard even with the light on | Trace the glow |
| 7 | Take the service manual off the shelf, open it at the tab, turn one page | Shelf, bench | 0.8 | 8:55 | `p_sure_it_isnt` | A paper tab sticks out of a worn book; the engine ticks as it cools | Read the manual |
| 8 | Touch the hose (too hot), sit on the stool while an hour passes, open the drain into the pan | Car, front | 1.2 | 9:00 to 10:00 | `p_too_hot_*` | Heat shimmer above the radiator stops; the ticking stops | Drain below the valve |
| 9 | Loosen three clamps, pull three hoses, remove two bolts, lift the valve out | Engine bay | 2.2 | 10:25 | `p_stuck_*` on a hose that resists | The valve still glows faintly under the UV light | Remove the valve |
| 10 | Clamp it in the vise, saw along the seam, pull the halves apart, pick up each part | Bench, vise | 1.8 | 10:40 | `p_rusted`, `p_chewed`, then `p_huh` on the core | The vise jaws are open; the hacksaw hangs on the pegboard above it | Open it up |
| 11 | Drop the crusty core in the pot on the hot plate and turn the knob | Bench, right end | 0.6 | 10:47 | `p_cant_read` | The core's stamp is hidden under crust; the pot already holds water | Clean the brass core |
| 12 | Lift the handset, dial the dealer from the number on the manual's back cover, wait on hold, hear the quote | Wall phone | 1.5 | 10:50 | `v_counter_1`, `p_six_weeks` | The manual lies closed, back cover up, with a dealer stamp | Call for a part |
| 13 | A tick and a burst of bubbles from the bench. Turn, hang up, walk over. The pin stands out of the core. | Wall phone to bench | 1.0 | 10:58 | `p_wait_a_second` | The tick, the bubbling, steam catching the bench lamp | Look in the pot |
| 14 | Lift the core out with tongs; in the air the pin slides back in | Bench | 0.6 | 11:00 | `p_still_works` | Tongs lie next to the hot plate | Take it out |
| 15 | Fresh cold water, clip the thermometer to the pot, stand the steel rule behind the pin, heat. Mark the thermometer's tape at first movement; read the rule at full stroke; write both on masking tape. | Bench | 2.5 | 11:05 to 11:40 | `p_eighty_two`, `p_eight_mm` | Thermometer, rule and tape roll lie in a row by the pot | Measure it |
| 16 | Open the laptop on the bench and read an owner forum thread; scroll once | Bench, left end | 1.0 | 11:50 | `p_everybody` | The laptop's sleep light pulses | See if it is only yours |
| 17 | Take the coffee can off the shelf, tip out the valve he replaced four years ago, turn it over: the same crack on the same seam. A receipt is in the can. | Shelf, bench | 0.3 | 12:00 PM | `p_same_seam` | A forum post says "keep your old one"; the can is labeled in marker | Find the old one |
| 18 | Go inside for the night | House door | 0.3 | to Sunday 8:00 AM | `n_day1` | Window light has gone orange; the house door light is on | Call it a day |
| | **Day 2, Sunday** | | | | | | |
| 19 | Open the notebook to a graph page and draw four shapes with the pencil: cup, pin, spool, body. Write "82". | Bench | 1.5 | 8:00 AM | `p_keep_the_wax` | The notebook lies open at the first blank page, pencil in the gutter | Sketch the idea |
| 20 | Pick a brass tee, two barbs and a cap out of the plumbing bin; cut a gasket; assemble Prototype 1 with the core from the coffee-can valve | Shelf, bench | 2.0 | 9:00 | (none) | The bin is pulled forward on the shelf | Build the first one |
| 21 | Mount it on the dyno and run. At 60 C a green bead grows at the cap joint and drops onto a paper towel. | Dyno | 1.2 | 10:00 | `p_of_course_leaks` | The dyno clamps are open and empty | Test it |
| 22 | Fix it: pick up the sealant tube or an O-ring from the kit and apply it, then run again. Sealant weeps again an hour later. | Bench, dyno | 0.8 | 10:30 | `p_still_weeping` on the wrong pick | Both lie on the bench beside the open cap | Stop the leak |
| 23 | Run Prototype 2. Dry. The indicator pin does not move at 82. At 89 it jumps with a click and stops at 5 mm. | Dyno | 1.5 | 1:00 PM | `p_dry`, `p_come_on_open`, `p_late` | The thermometer needle passing 82 with the pin still | Test the second one |
| 24 | Pull the spool: bright rub marks on one side; an air bubble leaves the cap. Fix it: pick the stiffer spring or the bronze bar stock for a bushing. The spring opens at 93. | Bench | 1.0 | 2:15 | `p_binding`; `p_worse` on the wrong pick | Rub marks catch the bench lamp | Find why it sticks |
| 25 | Add the bushing and bleed pin to the drawing, tear the page out, carry it to the phone, call Dunmore Tool and Die | Bench, wall phone | 1.0 | 3:00 | `v_walt_1`, `p_nine_forty` | Walt's shop card is pinned by the phone | Order the machined parts |
| 26 | Go inside for the night | House door | 0.3 | to Monday 9:00 AM | (none) | As beat 18 | Call it a day |
| | **Day 3, Monday** | | | | | | |
| 27 | Three calls from the numbers on the notepad: a parts chain, a Tier-1 supplier, Meridian's powertrain lab. Cross each off with the pencil. | Wall phone | 2.0 | 9:00 AM to noon | `v_chain_1`, `v_tier1_1`, `p_sure_you_will`, `v_vance_0`, `p_well_see` | Notepad by the phone with three numbers | Find a buyer |
| 28 | Optional (d): turn the guide bushing on the bench lathe: face, turn to 12.00 mm, check with the micrometer, part off | Bench lathe | 2.5 | 1:00 PM | `p_twelve_flat` | The bronze bar is already in the chuck | Turn the bushing |
| 29 | Go inside; the days pass | House door | 0.3 | to Thursday 5:00 PM | (none) | As beat 18 | Wait for Thursday |
| | **Day 6, Thursday** | | | | | | |
| 30 | A knock and a truck pulling away. Raise the garage door: a box on the threshold. Carry it to the bench, slit the tape, fold the flaps back. | Garage door, bench | 0.8 | 5:10 PM | `p_on_time` | The knock; daylight under the door | Get the door |
| 31 | The existing 20-part assembly | Bench | 7.0 | 5:15 to 9:30 | `p_wrong_*` on a failed fit | Existing | Assemble (n/20) |
| 32 | The existing dyno run: the pin moves at 82.0 C, reaches 8.0 mm, and the towel stays dry | Dyno | 1.5 | 9:40 | `p_eureka_82`, `p_it_works` | Existing | Run the thermal cycle |
| 33 | Tear a strip of masking tape, write "ThermoLock-82", press it on the body | Bench | 0.3 | 9:50 | (none) | Tape roll and marker next to the dyno | Name it |
| 34 | Build the second unit from four sub-assemblies he staged while building the first | Bench | 0.5 | 10:00 | (none) | Four groups of parts sit in the second tray | Build the second one |
| 35 | Fit it to the car: two bolts, three hoses, three clamps, refill, start the engine | Engine bay | 2.5 | 10:30 to 11:10 | (none) | Three open hose ends in the engine bay | Fit one to the car |
| 36 | Light off, UV flashlight: no glow at the valve. Slide the cardboard out: dry. The thermometer on the hose reaches 82 as the wall clock shows seven minutes. | Engine bay | 1.0 | 11:20 | `p_dry_car`, `p_seven_minutes` | The UV flashlight is where he left it | Check for leaks |
| 37 | Write the three numbers on a card, put the bench unit and the card in the foam, close and tape the box (existing pack) | Shipping box | 1.0 | 11:30 PM | (none) | Blank card and pencil on the box lid | Pack it for Meridian |
| 38 | Go inside | House door | 0.3 | to Tuesday 6:40 AM | `n_sent` | As beat 18 | Get some sleep |
| 39 | The wall phone rings. Lift the handset. The existing call with a new first line. Hang up. | Wall phone | 1.5 | Tuesday 6:40 AM | `p_this_early`, `v_vance_1` and the existing lines, then `n_close` | The ring | Answer the phone |

Subtotals: Day 1 19.5, Day 2 9.3, Day 3 2.3 (4.8 with the lathe), Day 6 16.4. **Total 47.5 minutes, or 50.0 with the lathe.** All projected.

Trims made in revision 3 to bring the act with the lathe down from 53.6 to 50.0 minutes:

- Beats 2 and 3 run as one action: the towel roll sits on the cardboard's edge, so the dab follows the slide directly (0.4).
- Beat 9: the three hoses and two bolts stay, but each comes off in one drag instead of several (0.8).
- Beat 15: the heat-up time-lapse is shorter (0.5).
- Beat 17: the coffee can stands next to the laptop instead of on the far shelf (0.4).
- Beat 27: one-touch redial from the notepad instead of dialing each number in full (0.5). Both rejections and Vance's call stay.
- Beat 28: the lathe has two cuts and a part-off instead of three cuts (0.5).
- Beat 34: the second unit is two staged halves, not four groups (0.5).

### Table B: 3D playability

Objects: (E) exists in `garage.glb` today, (N) new. Builders: S is epi-story (me), A is epi-assembly, C is epi-clarity, Sh is epi-shaders, L is epi-logic.

| # | 3D objects | Interaction | What the player sees change | Animation (builder) |
|---|---|---|---|---|
| 1 | Bench (E), bench lamp (E), pay stub (N), locker box (N) | Walk to the bench, E to pick up the stub, look, E to put it down | The stub lifts to reading distance, readable, and goes back | Paper lift with a slight curl (S, A) |
| 2 | Sedan (E), floor oil stains (E), cardboard sheet (N), drip and stain (N) | Crouch look, hold and drag to slide the cardboard out | A drop forms at the splash shield, falls, lands and spreads into the wet green stain; the cardboard slides on the concrete | Drop forming and falling on a loop about every 4 s, stain growing with each drop, cardboard slide (S; liquid shading Sh) |
| 3 | Paper towel roll (N), towel sheet (N) | E to tear a sheet, click on the stain | The towel wicks green from the point of contact outward; held up, the lamp shows it glossy | Sheet tear, wicking spread (S) |
| 4 | Overflow reservoir (E, needs a moving level), coolant jug (E on shelf), dye bottle (N), caps (N) | E to take the bottle, click the cap to unscrew, hold to pour; same for the jug | The dye stream enters, the fluid in the reservoir turns brighter yellow-green, the level climbs past MIN to MAX | Cap unscrew, pour stream, level rise, color shift (S; fluid material Sh) |
| 5 | Garage door (E, static today), door handle (N), driver's door (E, needs a hinge), ignition and key (N), dial thermometer with a probe clip (N), wall clock (N), exhaust haze (N) | Hold and drag the door up; E on the car door; hold E on the key; E to clip the thermometer on the upper hose; then stand or sit while the clock runs | The door rolls up and daylight enters; the engine shakes slightly on start and the belt and pulleys turn; haze drifts out of the door; the clock's minute hand sweeps ten minutes in about 15 s; the thermometer needle creeps to 41 C | Door roll-up, car door swing, key turn, engine idle shake, belt spin, haze, clock sweep, needle (S; door and car nodes C) |
| 6 | Shop light and switch (E), UV flashlight (N), dye trail on parts (N), stock valve (N, separable) | E on the wall switch; E to take the flashlight; look to aim, click to toggle | The room goes dark; inside the flashlight's cone the dye glows yellow-green; the trail runs from the splash shield up a hose to the valve, where a wet seam crack glows and a new drop is forming | Light switch-off, UV cone that reveals the dye only where it points, drop forming at the crack (S; reveal shader Sh) |
| 7 | Shelving (E), service manual (N), wall charts (E) | E to take the book, it opens at the tab, click the page edge to turn | The book opens in the hands; the page turns; the diagram, "Replace as assembly" and the test spec are readable at reading distance | Cover open, page turn with bend (S; texture sharpness C) |
| 8 | Upper hose (E), stool (N), wall clock (N), drain cock (N), drain pan (N) | E on the hose (hand goes on, pulls back); E on the stool to sit; drag the pan under; hold and drag to turn the drain cock | Shimmer over the radiator fades while the clock sweeps an hour and the window light shifts; then green coolant runs into the pan and its level rises; the reservoir level falls | Hand recoil, sit, clock sweep, window light move, coolant stream, pan filling (S; time-of-day light L and Sh) |
| 9 | Stock valve (N), three hose ends (N, separable), three worm clamps (N, uses the existing clamp builder), two bolts (N), nut driver (N), ratchet (E in the tool chest) | Take the nut driver, hold and drag on each clamp screw; hold and drag each hose back; take the ratchet, hold and drag on each bolt; E to lift the valve | Each clamp screw turns and the band loosens; each hose twists and comes off its barb with a dribble; each bolt backs out thread by thread and is set on the fender; the valve lifts free, dripping | Screw turns, band slack, hose twist and pull, bolt threading out, ratchet swing, lift (S for parts, A for how tools and parts move in the hands) |
| 10 | Vise (E), hacksaw (N), valve halves (N), seal (N), spool (N), spring (N), brass core (N) | Place the valve in the vise, hold and drag the handle; take the saw, hold and drag back and forth along the seam; hold and drag to pull the halves apart; E on each part | Jaws close; a cut line advances around the seam with plastic dust falling; the halves separate and coolant drains onto a rag; inside: a flattened seal, a scored bore, a rust-brown spring, a crusted but whole brass core | Vise close, saw strokes with advancing kerf and dust, halves parting, parts lifting out (S, A) |
| 11 | Hot plate (N), pot with water (N), brass core (N) | E to drop the core in the pot, hold and drag the hot plate knob | The core sinks with a small splash and ripples; the coil under the pot begins to glow dull orange | Splash, ripples, coil glow ramp (S; water Sh) |
| 12 | Wall phone and handset (E), keypad (N if absent), manual back cover (N texture) | E to lift the handset, click the digits, wait | The handset comes off the hook to the ear with the cord stretching; hold music plays from the earpiece; behind him, small bubbles start on the bottom of the pot and steam begins | Handset lift, cord stretch, keypad presses, first bubbles and steam (S, A) |
| 13 | Pot (N), brass core and pin (N), steam (N), handset (E) | Turn toward the sound, E to hang up, walk to the pot, look in | A column of bubbles leaves the core; the pin has pushed 8 mm out of the cup and the core has tipped against the pot wall | Pin creeping out over about 6 s, bubble burst, core tipping, steam, handset hang-up (S) |
| 14 | Tongs (N), brass core (N) | E to take the tongs, click the core, hold it up | Water runs off the core; over about 8 s the pin slides back into the cup | Lift with drips, pin retracting (S, A) |
| 15 | Pot (N), jug of water (N), dial thermometer (N), steel rule on a small stand (N), masking tape (N), marker (N) | Pour out and refill; E to clip the thermometer to the pot; E to stand the rule; turn the knob; click the thermometer the moment the pin moves (a pencil tick lands on its bezel tape); click the rule at full stroke; write on the tape | The thermometer needle climbs from 20 C while the clock runs; the pin starts to move and the tick mark sits at 82; the pin's tip stops at the rule's 8 mm line; "82 C  8.0 mm" is written stroke by stroke on tape stuck to the bench | Pour, needle climb, pin stroke tied to the needle, tick mark, handwriting strokes (S) |
| 16 | Laptop (N) | E to open the lid, click to scroll, E to close | The lid opens and the screen lights; a forum thread with three short posts and a photo of the same crack is readable in the world; one scroll moves the page | Lid hinge, screen wake, scroll (S; screen sharpness C) |
| 17 | Shelving (E), coffee can (N), old valve (N), receipt (N) | E to take the can, hold and drag to tip it out, E to pick up the valve, drag to rotate it | The old valve and a folded receipt slide out onto the bench; turned over, the same seam shows the same crack with dried green crust | Can tip, parts sliding, rotate in hand (S, A) |
| 18 | House door (E), window (E) | E on the door (existing sleep) | The existing door and sleep transition; morning light on return | Existing (L) |
| 19 | Notebook (N), pencil (N) | E to pick up the pencil, hold and drag along four faint construction lines; write "82" | Each graphite line appears under the pencil tip as it moves, on the paper in the world; the pencil tilts and follows the hand | Pencil follow, line drawing onto the page, page corner lift (S, A) |
| 20 | Plumbing bin (N), brass tee, two barbs, cap (N), gasket paper and scissors (N), spare core (N), spring (N) | E to pick each fitting from the bin; hold and drag to thread each one; cut around the cap on the paper; fit with the existing pick-and-fit | Fittings thread together turn by turn; a ring of gasket paper is cut and laid on; Prototype 1 stands on the mat with an indicator pin showing through the cap | Threading, scissor cut, fit (A for fitting, S for parts) |
| 21 | Dyno rig and dial (E), Prototype 1 (N), paper towel (N), leak bead (N) | Place it in the dyno clamps, E on the run switch, watch | The dial needle climbs; at 60 C a green bead swells at the cap joint, runs down the brass and drops onto the towel, which spots green; more follow | Needle, bead growth, run-down, drop, towel spotting (S; dyno telemetry L) |
| 22 | Sealant tube (N), O-ring kit (N), cap (N) | Pick one up and apply it: drag the tube around the joint, or press an O-ring into the cap's groove; refit; run | Sealant: a bead is laid, and on the rerun the joint weeps again as the clock passes an hour. O-ring: it stretches over and seats in the groove; on the rerun the towel stays dry | Sealant bead extruding, O-ring stretch and seat, weep (S, A) |
| 23 | Dyno (E), Prototype 2 (N), indicator pin (N), steel rule (N), dial (E) | E on the run switch, watch the pin against the rule | The needle passes 82 and the pin does not move; at 89 it jumps with a click to the 5 mm line and stays | Needle, held pin, sudden jump (S) |
| 24 | Prototype 2 parts (N), spool with rub marks (N), stiff spring (N), bronze bar (N) | Unscrew the cap (a bubble rises through the coolant and bursts), lift out the spool, rotate it under the lamp; pick up the spring or the bronze bar and fit it | Bright scoring on one side of the spool only. Spring: the rerun pin moves at 93. Bronze: a sleeve from the bar goes in the bore and the spool drops through it smoothly under its own weight | Cap unscrew, bubble, rotate in hand, spool sliding through the sleeve (S, A) |
| 25 | Notebook (N), pencil (N), wall phone (E), shop card (N) | Draw two more shapes, hold and drag to tear the page out, carry it, lift the handset, dial | Two more lines appear; the page tears along the binding; he holds it up beside the phone while Walt talks | Line drawing, page tear, handset (S, A) |
| 26 | House door (E) | As beat 18 | As beat 18 | Existing (L) |
| 27 | Wall phone (E), notepad (N), pencil (N) | Lift, dial, listen, hang up; click each number to cross it off; three times | A pencil line crosses each number off; the third gets circled | Handset, dialing, pencil strokes (S, A) |
| 28 | Bench lathe (N), bronze bar (N), cutting tool (N), chips (N), micrometer (N), finished bushing (N) | E on the power switch; hold and drag the cross-slide wheel to face; hold and drag the carriage wheel to turn; take the micrometer, close it on the part, read its barrel; drag the parting tool in | The chuck spins; a bright facing cut crosses the end; a curl of bronze chips peels off as the diameter comes down; the micrometer barrel reads 12.00; the bushing parts off and drops into a tray | Chuck spin, handwheel turns, tool travel, chip curl, surface change, micrometer barrel, part-off drop (S; handling A; model review C) |
| 29 | House door (E) | As beat 18 | As beat 18, three nights | Existing (L) |
| 30 | Garage door (E), cardboard box (N), utility knife (N), foam tray with 20 parts (parts E) | Drag the door up, E to lift the box, carry, set down, hold and drag the knife along the tape, drag the flaps | Evening light under the rising door; the box on the threshold; tape splits behind the blade; flaps fold back on the machined parts in foam, with Walt's handwritten invoice on top | Door roll-up, carry, tape cut, flap fold (S, A) |
| 31 | Existing assembly | Existing | Existing | Existing (A) |
| 32 | Dyno (E), ThermoLock (E), paper towel (N) | Existing, plus the towel under the joint | The existing run; the towel stays dry | Existing, plus a visible pin window if epi-assembly agrees (A, L) |
| 33 | Masking tape (N), marker (N) | Hold and drag to tear a strip, write, press it on | The strip tears; the name is written stroke by stroke; the tape wraps onto the body | Tear, handwriting, tape wrap (S) |
| 34 | Second tray with four sub-assemblies (N, from existing part meshes) | Four pick-and-fits and three bolts | The second unit goes together in four pieces | Existing fit motions reused (A) |
| 35 | ThermoLock (E), hose ends, clamps, bolts (N from beat 9), coolant jug (E), reservoir (E), key (N) | Beat 9 in reverse, then pour, then the key | The aluminum valve sits where the plastic one was; clamps tighten; the reservoir fills; the engine starts; a few bubbles rise in the reservoir as the air bleeds out | Beat 9 animations reversed, bleed bubbles (S, A) |
| 36 | Shop light (E), UV flashlight (N), cardboard (N), thermometer (N), wall clock (N) | Switch off, sweep the flashlight, slide the cardboard, watch the thermometer and clock | No glow anywhere on the new valve; the old stain on the cardboard is dry and no drop falls; the needle reaches 82 as the minute hand shows seven minutes | UV cone, clock sweep, needle (S) |
| 37 | Shipping box and lid (E), card (N), pencil (N), foam (E) | Write on the card, place the unit and the card, close and tape (existing) | Three numbers written stroke by stroke; the card goes in on top of the valve | Handwriting, existing pack (S, existing) |
| 38 | House door (E) | As beat 18 | As beat 18 | Existing (L) |
| 39 | Wall phone and handset (E) | E to lift, listen, E to accept, hang up | The existing call, with the handset lifted and hung up in view | Handset lift and hang-up (S), existing call (L) |

### What changed from revision 1 to pass the 3D filter

- **The junkyard trip is cut.** It needed a fade and a place the player never sees. Its job (a second failed unit with the same crack, and a spare core) is done by the valve he replaced four years ago and kept in a coffee can on the shelf. This is also more plausible for a part that fails repeatedly, and it saves $20.
- **The hardware store trip is cut.** Prototype 1 is built from a bin of brass plumbing fittings on the shelf, the kind left over from a water-heater job.
- **The two fix choices are no longer picks on a sketch.** The player picks up one of two physical things from the bench (sealant or O-ring; stiffer spring or bronze bar) and applies it.
- **Time skips are no longer fades.** Short waits are watched on the wall clock; nights use the house door.
- **The second unit no longer appears off screen.** The player builds it from four staged sub-assemblies (beat 34).
- **The dash gauge is replaced by a dial thermometer taped to the hose.** It is one prop used three times (the cold engine, the pot, the warm engine), it is read off the instrument, and it avoids modeling the car's dashboard.
- **Buying is one phone call and one delivery.** Walt quotes a price by phone; the box arrives at the garage door.

### Ledger

| Item | Cost | Cash after |
|---|---|---|
| Start | | $2,400 |
| Two machined sets and four new 82 C cores from Dunmore | $940 | $1,460 |
| Overnight shipping | $64 | $1,396 |

Act 1 ends with $1,396 instead of $2,400 (or $1,516 if the player turns the bushing himself and Walt takes $120 off). Act 2's economy currently assumes $2,400. epi-logic needs to decide whether to retune Act 2 costs or accept the tighter start. I recommend the tighter start: it is the first time the money matters.

## 5. The "Wait a second..." moment: three candidates

All three are physically sound: the core needs only to pass about 82 C, and all three heat sources do that. All three play out in the 3D garage with the pin visibly creeping out.

### A. "Hold music" (recommended)

He drops the crusty core in a pot of water on the hot plate to clean it and read the stamp, then goes to the wall phone to price a replacement. On hold, across the garage, the pot ticks and bubbles. The parts counter says "$389, six weeks" at the same moment the old part proves it still works.

- **Why it is the best:** the accident is the factory test, done by mistake. A real service manual tests a thermostat by heating it in water with a thermometer [S3], so the follow-up measurement uses the same pot and needs no new setup. Water heats the core evenly, so the 82 C reading is honest. The price quote and the moving pin arrive together, so the player gets the engineering insight and the business insight in one beat.
- **Seen and heard:** a tick, a burst of bubbles as trapped air escapes, steam in the lamp light, the pin standing out of the cup, the handset still in his hand.
- **Cost:** hot plate, pot, water surface, bubbles and steam, tongs, dial thermometer, steel rule, one phone voice.

### B. "The heater"

It is October and the garage is cold. He sets the wet valve core on top of the radiant space heater to dry. A minute later the pin pushes the core over and it clangs onto the concrete.

- **For:** the loudest and most physical version; the part moves itself and falls.
- **Against:** dry heat is uneven, so the measurement afterward still needs the pot and thermometer, and the game then builds both. The heater is a new large prop near the lightmapped floor. A core falling on concrete may read as a physics glitch, not a mechanism.

### C. "The work light"

He inspects the core under a 500 W halogen work light and leaves it lying on the lamp's guard. The pin creeps out and pushes a socket off the bench.

- **For:** the pin's motion is clearly visible in bright light; the rolling socket is a good sound.
- **Against:** it is the most contrived. He must leave the part on the lamp for no reason, and a halogen work light dates the garage. It also needs the pot for the measurement.

Recommendation: **A**. It already borrows B's payoff: when the pin extends, the core tips and rings against the side of the pot.

## 6. How the clues add up

Each clue is an object the player handles. None is a text panel.

| Clue | Object | What the player learns |
|---|---|---|
| Service manual | A book taken off the shelf and opened | The part cannot be repaired, only replaced, and here is how the factory tests it |
| Dealer call | The wall phone, handset in hand | A replacement costs $389 and is not available |
| The pot | The core moving in the water | The core of the failed part still works |
| The measurement | Thermometer and steel rule | It still opens at 82 C with a full 8 mm stroke after 168,000 miles |
| Forum | Laptop screen on the bench | Every owner has the same failure, some three times |
| The kept valve | Coffee can on the shelf | His last one cracked in the same place, so it is a design fault |

I changed the order the brief suggested (all research, then the accident). Here the manual and the dealer call come before the accident, and the forum and the kept valve come after. Reason: a real person asks "is it only mine?" after they have an idea, not before, and the dealer call is stronger as the backdrop to the accident than as a separate beat.

## 7. Realism check

| Beats | Why it is plausible | What a real mechanic or engineer would do |
|---|---|---|
| 1 | Layoffs with a final check are ordinary in Detroit-area plants | Fix the car himself; a shop quote for this repair is $600 or more [S17] |
| 2 to 4 | Cardboard under the engine, a paper towel for color, and the reservoir level are the standard first checks | Exactly this, in this order |
| 5 | Coolant dye contains fluorescein and glows under UV [S13]. Running an engine in a closed garage is a carbon monoxide hazard. A valve stuck open keeps the engine cold [S4, S6]. | Open the door first. Feel or measure the upper hose. |
| 6 | UV tracing in a dark bay is how shops find slow leaks | Same, with yellow glasses |
| 7 | Service manuals list this test and its numbers [S3] | Read the procedure before taking anything apart |
| 8 | A hot cooling system is pressurized at about 15 psi [S13] | Wait until it is cool, then drain below the part |
| 9 | Worm clamps and two bolts are a typical mounting | Nut driver, ratchet, a twist to break a stuck hose free |
| 10 | Plastic housings crack with heat cycling [S9, S10]; springs corrode; seals flatten | Cut a failed part open to see why it failed |
| 11 | Hot water loosens scale and dried coolant | Soak or boil the part to clean it |
| 12 | Dealer parts counters quote list price and backorder dates by phone | Call two or three sources |
| 13 to 15 | This is the thermostat test from the manual [S3]. Wax elements are slow, so the game compresses 20 minutes of heating into about 60 seconds and shows the wall clock moving. | Thermometer in the water, not touching the pot; note start-to-open and full lift |
| 16, 17 | Owner forums are where home mechanics confirm a pattern, and people keep old parts | Compare several failed units before blaming the design |
| 19 | A first sketch on graph paper is normal | Sketch, then dimension |
| 20, 21 | A first prototype from plumbing fittings is common. A hand-cut gasket on an uneven brass face weeps when it is hot and under pressure. | Pressure test hot, with a paper towel under the joint |
| 22 | More sealant is the common wrong fix | Cut a groove and use an EPDM O-ring, the usual elastomer for hot water and glycol |
| 23, 24 | A spool in a bare bore under an off-center spring load cocks and sticks, then jumps (stick-slip) [S15]. Trapped air delays opening [S16]. A stiffer spring raises the opening temperature. | Look for witness marks; add a guide and a bleed |
| 25 | A one-off set of small turned and milled parts from a job shop costs hundreds of dollars and takes days | Call someone he knows; pay cash |
| 27 | Chains and Tier-1 suppliers do not buy from individuals. A test engineer with a known warranty problem can accept a sample. | Call until someone says "send it" |
| 28 | Turning a bushing to a 12.00 mm diameter is a beginner lathe job | Face, turn, measure, part off |
| 35, 36 | Refitting, bleeding air and rechecking with UV is the normal end of this repair | Check again after a full heat cycle |
| 37 to 39 | A box packed Thursday night is picked up Friday and delivered Monday. The lab tests it Monday and calls Tuesday morning. | Send the test data with the part |

## 8. Options for Tim

| Option | What it adds | Build cost | Recommendation |
|---|---|---|---|
| (a) Opening | Three versions: **(a1) laid off on Friday, the last check is the $2,400**; (a2) a quiet Saturday fixing the family car; (a3) a favor for a neighbor | a1: a pay stub, a locker box, one narrator line. a2: nothing. a3: a neighbor voice and a second reason to care. | **Yes to a1.** It explains the $2,400, the free weekdays, and why a $389 part is out of reach. It is the boldest, and it fits Detroit. |
| (b) Father's machinist notebook | Character, and the physical object the sketch is drawn in | One prop with page textures. In the design already as the notebook in beats 19 and 25. | **Yes, narrowed.** The notebook holds his father's shop rules in his handwriting on the early pages (an O-ring groove table, "Measure it. Don't guess.") and blank graph pages where the player sketches. It should not hold a half-finished sketch of this valve. If the father already had the idea, the player did not discover it, which defeats the reason for this work. |
| (c) Bills and rent as a clock | Makes the cash feel real | A rent envelope prop on the house door. A countdown timer costs much more: fail states, a HUD element, balance. | **Yes, as a fixed bill, not a countdown.** Rent ($850) is due on the 1st and shows on the envelope he passes each night. Whether it is deducted in Act 1 or Act 2 is epi-logic's call. A timer would also need a permanent HUD element, which breaks the empty-screen rule, and it would punish looking and reading, which are the content of this act. |
| (d) Make one part on a bench lathe | The player makes a part for the first time. In a manufacturing game this is the most on-theme beat in the act. | The largest item: a lathe model, chips, three guided steps, a micrometer, sounds. About 3 minutes of play. | **Yes, built last.** It is self-contained (beat 28), so it can ship after the rest. With the trims in section 4 the act is 50.0 minutes with it. |
| (e) Earn the Meridian call | The pilot order stops being luck. Vance says "Yours won't pass either" on Monday and "I owe you an apology" the next week. | Three short phone voices, a notepad prop, no new scene | **Yes.** It is cheap, and it fixes the weakest logic in the current act: a purchasing director calling a stranger at 6:40 AM about a box nobody asked for. |
| (f) Fit it to the car | The leak that started the story is shown fixed | Reuses the removal interactions in reverse | **Yes.** Beats 35 and 36. |
| (g) Name it on masking tape | The product name becomes something the player writes | One tape strip with handwriting | **Yes.** Beat 33. |
| (h) Skip on replay | A player who finished Act 1 once can start a new game at beat 30 | One flag in the save, one menu item | **Yes**, owned by epi-logic and epi-hud. |

## 9. Voices

### 9.1 The split

| | Narrator | Player's inner voice | Phone voices |
|---|---|---|---|
| Who | A deep, weathered, old-school American voice (being recast) | The player: a man of about 38, dry, capable | The people he calls |
| Tense and person | Past tense, second person: "you" | Present tense, no pronoun needed | Natural speech |
| When | Only at boundaries: the act opening, the end of Day 1, after the box is packed, after the purchase order | In the moment, as a reaction to something he has just seen | During a call, handset lifted |
| Job | Frames the story | One short thought | Give the price, the rejection, the invitation |
| Count in Act 1 | 4 lines | 40 lines, 49 clips with alternates | 6 new lines plus the 3 existing |
| Never | Gives instructions, describes what is on screen, speaks during play between boundaries | Explains, instructs, narrates his own actions, reflects on the past or his feelings, addresses anyone | |

Rules that keep them apart:

- The narrator and the inner voice never speak in the same beat, except beat 39, where the narrator's closing line waits until the handset is back on the hook.
- An inner-voice line never overlaps the narrator or a phone voice. If one is playing, the thought is dropped, except four lines marked WAIT that must always play and are held up to 3 seconds.
- No two inner-voice lines play within 20 seconds of each other, except the reaction pairs marked in the script.
- One sentence per line. Six words is the ceiling; no line here is longer.
- Every line has a subtitle through epi-hud's component and follows the voice volume setting. Proposed convention, pending epi-hud: the inner voice has no speaker label and is italic; the narrator is plain with no label; phone voices carry the speaker's name.
- Mix, agreed with epi-narrator: the inner voice is dry and close, no reverb, 80 Hz high-pass only, at -19 LUFS against the narrator's -16.
- Exposition belongs to the world. The manual page, the forum posts, the receipt and the instruments carry the facts.

### 9.2 Narrator script (12 lines, the lead's decision of 2026-12-10)

The narrator is the storyteller looking back: past tense, second person, never an instruction, never over a thought or a phone line. Each line plays at a quiet boundary, between beats. Voice: David, deep and old-school Southern. Wording to be agreed line by line with epi-narrator before recording.

| Id | Beat | Trigger | Text | Delivery |
|---|---|---|---|---|
| `n_open` | 1 | The player gains control | They let you go on a Friday. By Saturday the car was leaking too. | Unhurried, flat, a man remembering |
| `n_wait` | 8 | Seated on the stool, as the clock starts its hour | You had an hour to sit there. Mostly you thought about money. | Dry, slow |
| `n_found` | 14 | After "It still works." and the core is set down | Most men would've bought the part. You went and found a thermometer. | A little pride in it |
| `n_day1` | 18 | The house door closes | You went in that night with a number on a piece of tape. | Quieter; the number matters |
| `n_proto1` | 22 | The first prototype weeps again after the sealant | Your father used to say the first one always leaks. | Warm, a half smile |
| `n_proto2` | 24 | The spool comes out with rub marks | The second one taught you more than the first. | Even |
| `n_day2` | 26 | The house door closes after Walt's quote | Nine hundred forty dollars was most of what they paid you to leave. | Plain, no self-pity |
| `n_days` | 29 | The house door closes for the three nights | Three days is a long time with nowhere to be. | Slow |
| `n_eureka` | 32 | After `sfx_eureka` ends | Eighty-two degrees, same as the old one. Only this one would last. | Low, certain |
| `n_sent` | 38 | The house door closes | You sent it off with the numbers in the box. Then you waited. | Even; a pause before the last sentence |
| `n_ring` | 39 | The first ring, before "This early?" | The phone rang at six-forty on Tuesday morning. | Even, a little weight on Tuesday |
| `n_close` | 39 | After the handset is hung up | Twelve units. It wasn't much. It was the first order you ever had. | Warm, restrained; replaces `v_after_call` |

### 9.3 Inner voice script (final)

"If blocked" says what happens when the narrator or a phone voice is playing: DROP or WAIT. Status: final. The lead approved the design on 2026-12-10 and every line was rechecked against the limits (one sentence, 6 words or fewer, no explaining).

| Id | Beat | Trigger | Text | Delivery | If blocked |
|---|---|---|---|---|---|
| `p_not_condensation` | 2 | The first drop lands after the cardboard is out | That's not condensation. | Flat, certain | DROP |
| `p_coolant` | 3 | The towel is held up to the lamp | Coolant. | One word, a diagnosis | DROP |
| `p_door_first_a` | 5 | Key tried with the door down, 1st time | Door first. | Mild self-correction | DROP |
| `p_door_first_b` | 5 | 2nd time | Not with the door down. | Same | DROP |
| `p_door_first_c` | 5 | 3rd time and after | Open the door. | Shorter, patient | DROP |
| `p_still_cold` | 5 | The clock stops at ten minutes, needle at 41 | Still cold? | Puzzled, rising | DROP |
| `p_there` | 6 | The UV cone first crosses the trail | There. | Quiet, focused | DROP |
| `p_plastic` | 6 | The cone rests on the glowing crack | Of course it's plastic. | Dry, unsurprised | DROP |
| `p_sure_it_isnt` | 7 | The manual page with "Replace as assembly" has been in view 2 s | Sure it isn't. | Dry disbelief | DROP |
| `p_too_hot_a` | 8 | Hand on the hot hose, 1st time | Too hot. | Quick | DROP |
| `p_too_hot_b` | 8 | 2nd time | Not yet. | Patient | DROP |
| `p_too_hot_c` | 8 | 3rd time and after | Give it time. | Patient | DROP |
| `p_stuck_a` | 9 | A hose resists the first drag | Come on. | Effort in it | DROP |
| `p_stuck_b` | 9 | A second hose resists | Let go. | Effort | DROP |
| `p_stuck_c` | 9 | A hose comes free after resisting | There it goes. | Release | DROP |
| `p_rusted` | 10 | The spring is picked up | Rusted through. | Flat | DROP |
| `p_chewed` | 10 | The scored half is turned to the lamp, at least 20 s after `p_rusted`, otherwise dropped | Chewed up. | Flat | DROP |
| `p_huh` | 10 | The brass core is picked up | Huh. | Small surprise; see 9.4 | DROP |
| `p_cant_read` | 11 | The core is turned stamp side up | Stamp's worn off. | Mutter | DROP |
| `p_six_weeks` | 12 | 0.5 s after `v_counter_1` ends (reaction pair) | Six weeks? | Disbelief, rising | WAIT |
| `p_wait_a_second` | 13 | The player's view reaches the pot | Wait a second... | Slow, trailing, the thought arriving | WAIT |
| `p_still_works` | 14 | The pin has fully retracted | It still works. | Quiet realization | WAIT |
| `p_eighty_two` | 15 | The tick is marked within 2 C of first movement | Eighty-two. | Reading it off, careful | DROP |
| `p_eighty_two_again` | 15 | A second marked run (only if the player repeats) | Eighty-two again. | A little faster | DROP |
| `p_eight_mm` | 15 | The rule is clicked at full stroke | Eight millimeters. | Reading it off | DROP |
| `p_everybody` | 16 | The second forum post has been in view 2 s | It's everybody. | Realization, low | DROP |
| `p_same_seam` | 17 | The old valve is rotated to show the crack | Same seam. | Certain | DROP |
| `p_keep_the_wax` | 19 | The first pencil line is finished | Keep the wax. | Deciding | DROP |
| `p_of_course_leaks` | 21 | The first drop hits the towel | Of course it leaks. | Dry, at himself | DROP |
| `p_still_weeping` | 22 | The sealant fix weeps on the rerun | Still weeping. | Annoyed, quiet | DROP |
| `p_dry` | 23 | The needle passes 60 with a dry towel | Dry. | Small satisfaction | DROP |
| `p_come_on_open` | 23 | The needle reaches 86 with the pin still (reaction pair with `p_late`) | Come on, open. | Willing it | DROP |
| `p_late` | 23 | 1 s after the pin jumps | Late. | Flat | DROP |
| `p_binding` | 24 | The rub marks are under the lamp | It drags. | Diagnosis | DROP |
| `p_worse` | 24 | The stiff spring opens at 93 | Worse. | Flat | DROP |
| `p_nine_forty` | 25 | 0.5 s after `v_walt_1` ends (reaction pair) | Nine forty. | Flat, absorbing it | DROP |
| `p_sure_you_will` | 27 | The handset is hung up after `v_tier1_1` | Sure you will. | Dry | DROP |
| `p_well_see` | 27 | The handset is hung up after `v_vance_0` | We'll see. | Quiet, level | DROP |
| `p_twelve_flat` | 28 | The micrometer barrel reads 12.00 | Twelve flat. | Satisfied | DROP |
| `p_on_time` | 30 | The box is seen on the threshold | Right on time. | Plain | DROP |
| `p_wrong_a` | 31 | A failed fit, rotating through a, b, c, d; at most once per 45 s | Not that one. | Mild | DROP |
| `p_wrong_b` | 31 | Same | Other way. | Mild | DROP |
| `p_wrong_c` | 31 | Same | Nope. | Mild | DROP |
| `p_wrong_d` | 31 | Same | Wrong side. | Mild | DROP |
| `p_eureka_82` | 32 | The pin first moves on the dyno | Eighty-two. | Almost a whisper; held breath | WAIT |
| `p_it_works` | 32 | Full stroke reached, towel dry (reaction pair) | It works. | Quiet, not triumphant; he believes it | WAIT |
| `p_dry_car` | 36 | The UV cone has swept the new valve for 2 s | Dry. | Relief, low | DROP |
| `p_seven_minutes` | 36 | The needle reaches 82 at seven minutes | Seven minutes. | Impressed, understated | DROP |
| `p_this_early` | 39 | The first ring | This early? | Half awake | DROP |

Beats with no line at all, by design: 1, 4, 18, 20, 26, 29, 33, 34, 35, 37, 38. Silence is the default.

The existing Eureka fanfare (`sfx_eureka`, 3.5 s at -10.5 LUFS) would bury `p_it_works`. I recommend the sound enters after the line, or is replaced by something smaller. Owner: epi-narrator and the lead.

### 9.4 Non-word sounds (epi-narrator tests these first)

| Id | Beat | Sound | Note |
|---|---|---|---|
| `p_huh` | 10 | "Huh." | Finding the brass core intact. If it records badly, replace with "That looks fine." |
| `p_exhale` | 1 | One short breath out through the nose | On reading the pay stub. Cut if it does not sound natural. |
| `p_laugh` | 39 | One short breath of a laugh | After Vance's apology, before hanging up. Cut if it does not sound natural. |

The story does not depend on any of the three.

### 9.5 Phone voices (final)

| Id | Beat | Speaker | Text |
|---|---|---|---|
| `v_counter_1` | 12 | Dealer parts counter, bored | That valve? Three eighty-nine. Six weeks. National backorder. |
| `v_walt_1` | 25 | Walt, old machinist | Two sets. Nine forty. Thursday. Cash. |
| `v_chain_1` | 27 | Parts chain buyer, brisk | We don't buy from individuals. |
| `v_tier1_1` | 27 | Tier-1 supplier, receptionist | Send a spec sheet. We'll call you. |
| `v_vance_0` | 27 | Arthur Vance, Meridian | We've got a pallet of those. Yours won't pass either. Ship it to my attention. |
| `v_vance_1` | 39 | Arthur Vance | It's Vance. We ran it twice. I owe you an apology. |

Hold music in beat 12 is a short invented instrumental loop heard thin through the earpiece.

### 9.6 Existing narrator lines affected by the split

Under the split the narrator does not instruct or describe. These existing lines do both, so each needs a decision:

| Line | Problem | Recommendation |
|---|---|---|
| `v_intro_1`, `v_intro_2` | Describe a finished idea at 11:30 at night and tell the player to build it | Retire; `n_open` replaces them |
| `v_sub_b`, `v_sub_c`, `v_sub_d` | Present-tense instructions during the assembly | Retire. The parts tray and the fit prompts already show the order. |
| `v_eureka` | Describes what is on the dyno, and claims a fuel number the bench cannot measure (section 10) | Retire; `p_eureka_82` and `p_it_works` replace it |
| `v_ship` | An instruction | Retire; `n_sent` plays at the door |
| `v_morning_ring` | An instruction ("Answer it") | Retire; the ring and `p_this_early` do the job |
| `v_after_call` | An instruction for Act 2 | Replace with `n_close`; any Act 2 instruction belongs to Act 2 |

## 10. Problems in the existing Act 1 that this design exposes

These are in shipped content owned by others. I am reporting them, not fixing them.

1. **The call arrives before the box can.** The player ships overnight and the phone rings at 6:40 the next morning, before any carrier delivers. Fix: the box is picked up Friday, delivered Monday, tested Monday, and the call comes Tuesday morning (beat 38). Owner: epi-logic.
2. **The bench dyno cannot measure fuel loss.** `v_eureka` says cold-start fuel loss drops 13 percent on the first run. A heated flow bench measures opening temperature, stroke and leak. Fix: the dyno shows those three; the warm-up claim moves to the car (beat 36), where the player watches it happen: 11 minutes down to 7. Owner: epi-logic for the telemetry text.
3. **The warm-up numbers disagree.** The milestone says "+13.4% warm-up gain", the Eureka line says 13 percent fuel loss, and Vance says "thirty-six percent faster warm-up". This design uses one number: 11 minutes to 7 minutes, which is 36 percent faster and matches Vance.
4. **The car's age is inconsistent.** `garage.py` builds a late-1990s sedan; the in-game label says 2010s. The story needs one answer. I propose "15 years old", with no model year stated. Owner: epi-clarity.

Also noticed: a milestone subtitle in `story_beats.js` names a real retailer, which breaks the invented-names rule. Owner: epi-logic. The sedan's current "Workbench Notes" subtitle is a text dump and should go when beat 2 replaces it.

## 11. Build plan

### Code layout

- `act1_story.js` (new, mine): a pure UMD module like `story_beats.js`. It holds the beat table, the order rules, costs, game-clock costs, the two wrong-fix branches and the voice triggers with their DROP and WAIT rules. It runs under `node --test`.
- `act1_discovery.js` (new, mine): the first-person interactions and animations for the new beats, loaded by `game.html`.
- `tests/act1_story.test.mjs` (new, mine): beat order, the cash ledger, wrong-fix time costs, the 20-second voice spacing rule, and that an old save past `assemble` loads with the discovery marked complete.
- `sim.js`, `save_state.js`, `story_beats.js` (epi-logic): a new `act1` object in the state, the gate that keeps `assemble` locked until beat 30, the clock and its time-lapse, the multi-night sleep, and two new milestones. Proposed API for epi-logic to accept or change: `SIM.act1Advance(state, beatId, payload)` returning `{ state, ok, reason }`, with my module supplying the table.
- `game.html` (shared): one script tag, one call from the interactable setup, and the objective switch. I will keep the edit under about 40 lines and clear it with epi-perf and epi-hud first.

### Assets

I propose a new `assets/act1_discovery.glb`, built by a new `tools/blender/act1_discovery.py`, reviewed by epi-clarity. This keeps `garage.glb` under its 5.5 MB cap and avoids rebaking its lightmap for small props. `garage.py` still needs these changes from epi-clarity, because they are part of existing meshes:

- The garage door as a separate node that can roll up, with something to see outside it (a strip of driveway and daylight).
- The driver's door on a hinge, and an ignition with a key on the steering column.
- The overflow reservoir with a fluid level that can move.
- In the engine bay: the stock valve, three hose ends, three clamps and two bolts as separate named nodes, and a second state with the aluminum valve.
- A drain cock on the radiator.
- Named anchors on the bench and shelf for my props.

### Every new prop and animation, with effort

Effort is one agent's work including the scripted browser run and proof screenshots: S is up to 2 hours, M is about half a day, L is a day or more. These are estimates and I would expect them to be off by up to 40 percent in either direction.

| Stage | Beats | New props | New animations and effects | New sounds | Effort |
|---|---|---|---|---|---|
| 1. Hook and leak | 1 to 6 | Pay stub, locker box, cardboard sheet, paper towel roll and sheet, dye bottle, caps, UV flashlight, dial thermometer, wall clock, key, door handle | Falling drop and growing stain (M), towel wicking (S), pour stream and level rise (M), garage door roll-up (M, with epi-clarity), car door and key (S), engine idle shake and belt (S), exhaust haze (S), clock sweep (S), needle (S), UV reveal cone (L, with epi-shaders) | Drip, towel tear, cap twist, pour, garage door, engine start, idle and stop, switch (exists), flashlight click | **L: about 2.5 days**, plus about 1 day of `garage.py` work by epi-clarity |
| 2. Diagnosis and removal | 7 to 10 | Service manual, stool, drain cock, drain pan, nut driver, hacksaw, stock valve whole and in two halves, seal, spool, spring, brass core, bolts | Book open and page turn (M), time-lapse with window light (M, with epi-logic), coolant stream and pan fill (S, reuses the pour), clamp, hose and bolt removal (L, with epi-assembly), vise and saw with advancing cut (M), halves parting (S) | Page turn, engine ticking, trickle, clamp screw, hose pull, ratchet (exists), saw, plastic crack | **L: about 2.5 days** |
| 3. Accident and measurement | 11 to 15 | Hot plate, pot, water, tongs, steel rule and stand, masking tape, marker | Splash and ripples (S), coil glow (S), bubbles and steam (M), pin creep tied to temperature (S), core tipping (S), handset lift and cord (M), keypad (S), tick mark and handwriting strokes (M) | Knob click, simmer, the tick, bubble burst, dial tones, hold music, tape tear, marker | **L: about 2 days** |
| 4. Research | 16, 17 | Laptop with a readable screen, coffee can, old valve, receipt | Lid and screen wake (S), scroll (S), can tip-out (S) | Lid, key tap, can rattle | **M: about 1 day** |
| 5. Sketch and failures | 19 to 25 | Notebook, pencil, plumbing bin, tee, barbs, cap, gasket paper, scissors, Prototype 1 and 2 bodies, indicator pin, sealant tube, O-ring kit, stiff spring, bronze bar, sleeve, shop card | Pencil line drawing on the page (M), threading fittings (M, with epi-assembly), leak bead and drop (S, reuses the drip), sealant bead (S), O-ring seat (S), pin hold and jump (S), bubble (S), page tear (S) | Pencil, brass threads, scissors, dyno drip, the late click | **L: about 2.5 days** |
| 6. Joins | 27, 30, 32 to 39 | Notepad, delivery box, utility knife, invoice, second tray, tape name strip, data card, rent envelope | Cross-off strokes (S), box carry, tape cut and flaps (M), second-unit fits (S, reuses assembly), refit (S, reverses stage 2), bleed bubbles (S) | Knock, truck, tape cut, cardboard | **M to L: about 1.5 days**, plus epi-logic's work on the ending |
| 7. Lathe (optional) | 28 | Bench lathe, cutting tools, chips, micrometer, bushing, tray | Chuck spin, handwheels, tool travel, chip curl, surface change, micrometer barrel, part-off (L) | Motor, cut, part-off | **L: about 1.5 to 2 days** |

**Total for me: about 12 days without the lathe, about 14 with it.** On top of that: epi-clarity's `garage.py` changes (about 1 to 1.5 days), epi-logic's state, clock and ending work, epi-assembly's hand-level verbs, epi-shaders' review of the UV reveal and the liquids, and epi-narrator's casting and recording of 4 narrator lines, 49 inner-voice clips and up to 2 non-word sounds and 6 phone lines.

The largest risks in that estimate are the UV reveal (a new shader effect that also has to work with the path tracer off and on), the garage door (it changes what the scene shows outside), and the hose and bolt removal (it depends on what epi-assembly's system can do).

**First-person hands.** Every beat is designed to work with tools and parts moving at hand level without visible hands, as the assembly does today. I have asked epi-assembly, epi-mpfb2 and epi-appendages what is feasible. If hands arrive, they attach to the same motions and no beat changes. The estimate above does not include hands.

### Stages and verification

Build order follows the stages in the table. Each stage is playable alone and ends with: `bash build.sh`, `node --test tests/*.test.mjs`, WebGL teardown at +0/+0, a scripted browser run of the stage's beats, screenshots in `/home/tim/dirac/docs/epiphany/proofs/r17_act1_story/` that I have looked at, and the lead's review before any push.

## 11a. Stage 1 as built (beats 1 to 6)

Stage 1 is built behind a flag: set the developer switch `localStorage.epiphany_dev_discovery = "1"`. Without the flag the game is unchanged. The flag stays until all five stages are built, because a half-finished discovery followed by the old assembly would make no sense to a player.

What differs from the design above, and why:

- **Remote start, not an ignition key.** The driver's side of the sedan is against the wall and the car is one mesh with no interior, so the player cannot reach an ignition. The keys on the bench have a remote-start fob: aim at the car and press. Remote start is ordinary on a sedan of this age. The door rule is unchanged: with the garage door down the car only flashes its lamps.
- **The garage door goes down again before the UV trace.** Daylight washes out UV dye, so "make it dark" needs the engine off, the door down and the shop light off. Two steps were added for this (`engine_off`, `dark`).
- **The cardboard slides forward, out from under the front bumper.** The front wheels block sliding it sideways.
- **The thermometer is clipped on with a lean-in view**, so its face can be read. The ten minutes run on the wall clock in about 14 seconds.
- **Props are built in code, not in a Blender GLB.** All stage 1 props are small procedural meshes with canvas textures in `act1_discovery.js`. This adds no download and leaves `garage.glb` and its lightmap alone. epi-clarity should still review how they look.
- **The pay stub is optional.** A player who walks straight to the car is not sent back to read it.

Files: `act1_story.js` (steps, clock, voice rules), `act1_discovery.js` (the 3D interactions), `tests/act1_story.test.mjs` (7 tests), and about 30 lines in `game.html` plus 4 in `build.sh`.

### Stage 1 changes after the lead's review

- The story runs on epi-logic's sim: `SIM.startDiscovery`, `SIM.act1Advance`, `SIM.act1SetFlag`. The story module keeps no clock, cash or save of its own. The wall clock's hands follow the sim's clock.
- While the discovery runs, `body.act1Discovery` hides the top bar, the campaign ribbon and the controls hint. epi-hud owns that list.
- No prompt shows during a close-up or a pour, so the prompt no longer sticks on "Cardboard".
- The garage door holds at the top until the hold is released, and it cannot be lowered while the engine runs.
- A held paper (the pay stub, the towel, the manual) is in focus.
- The pay stub's period ends Friday, October 17, the day before the story starts.
- "Coolant." ignores the 20-second gap (the lead's ruling).

## 11b. Stage 2 as built (beats 7 to 10)

All parts are stand-ins built in code until epi-garage's named nodes land. Code: `act1_stage2.js`, which builds on a small kit exported by `act1_discovery.js`.

What differs from the design, and why:

- **The heat comes from the exhaust, not the hose.** After ten minutes at idle the hose reads 41 C, which is warm, not too hot to touch. The cast-iron exhaust manifold beside the valve is too hot to reach past, and it stays hot for most of an hour. So the hand recoils from the manifold, the shimmer rises off the manifold, and the ticking is the exhaust cooling. Same beat, same lines.
- **The light must be on to read the manual.** Stage 1 ends in the dark. Objective if stalled: "Turn the light on".
- **The manual lies on the bench afterward, back cover up,** with the dealer's parts-counter stamp ("Lakeshore Meridian, (586) 555-0143") for beat 12.
- **The tools lie on the passenger fender,** next to the engine bay, where a mechanic puts them. The bolts go there too.
- **The valve is gripped in the vise by one hose barb,** with the body beside the jaws and the seam just above them. Gripping the body would put a port into a jaw.
- **The garage model's vise is hidden and replaced** by one whose jaw moves, until epi-garage's vise has a jaw node.
- **"Huh." may follow another thought closely** (no 20-second gap), because it is the first hint of the discovery. This needs the lead's confirmation.
- The spool and the seal stay in the bottom half; the player picks up the spring, the top half and the core.

## 12. Risks and open questions

- **Length.** 50.0 minutes with the lathe is a projection at the top of the target. The existing assembly's 7 minutes is my estimate; if it really takes 10, more trims are needed.
- **Build cost.** About 12 days of my work is large for one act. If it has to shrink, the order to cut is: the lathe, the cold calls' third voice, the kept valve (merge into the forum beat), the time-lapse light (keep only the clock).
- **The two wrong fixes** (beats 22 and 24) cost game time only.
- **Act 2 balance** with $1,396 instead of $2,400: epi-logic and epi-funding need to check kit costs.
- **Time of day.** The act now runs in daylight on Days 1 to 3 and at night on Day 6. The garage has morning and night lighting; a midday and an evening state are needed.
- **Open answers I am waiting for:** epi-assembly on inputs and verbs; epi-mpfb2 and epi-appendages on hands; epi-hud on the subtitle convention and the stalled-objective behavior.

## 13. David's hints (Tim's request, 2026-12-10)

When the player stalls, the objective line is voiced by David, the narrator: warm, plain, short (under about 3 seconds), and clear about what to do. These may address the player directly; his past-tense story lines stay as they are. Ids are `h_` plus the objective. To be agreed with epi-narrator before recording.

| Id | Objective on screen | David says |
|---|---|---|
| `h_check_car` | Check on the car | Go see about that car. |
| `h_find_drip` | Find what is dripping | Something's dripping under the front end. |
| `h_check_fluid` | Check the fluid | Dab that puddle. See what it is. |
| `h_add_dye` | Add dye and top up | Dye in the reservoir, then top it off. |
| `h_raise_door` | Raise the garage door | Get that big door up before you start her. |
| `h_run_engine` | Run the engine ten minutes | Let her idle ten minutes. |
| `h_clip_thermo` | Clip the thermometer on | Clip the thermometer on the upper hose. |
| `h_shut_off` | Shut it off | Go on and shut her off. |
| `h_lower_door` | Lower the garage door | Bring the door down. You need it dark. |
| `h_make_dark` | Make it dark | Kill the lights. Dye shows in the dark. |
| `h_trace_glow` | Trace the glow | Follow that glow with the flashlight. |
| `h_light_on` | Turn the light on | Get the lights back on. |
| `h_read_manual` | Read the manual | The manual's on the shelf. Read up first. |
| `h_let_cool` | Let it cool | Still too hot. Sit a spell and let it cool. |
| `h_drain` | Drain below the valve | Pan under the drain cock, then open it. |
| `h_remove_valve` | Remove the valve | Clamps, hoses, then the two bolts. |
| `h_open_it` | Open it up | Put it in the vise and saw it open. |
| `h_look_inside` | Look inside | Have a look at what's inside. |
| `h_clean_core` | Clean the brass core | Drop that core in the pot to clean it. |
| `h_call_part` | Call for a part | Call the dealer. Number's on the manual. |
| `h_look_pot` | Look in the pot | Go look in that pot. |
| `h_take_out` | Take it out | Fish it out with the tongs. |
| `h_measure` | Measure it | Thermometer and rule. Measure it proper. |
| `h_forum` | See if it is only yours | Check the forum on the laptop. |
| `h_old_one` | Find the old one | Your old one's in the coffee can. |
| `h_call_day` | Call it a day | That's enough for today. Head inside. |
| `h_sketch` | Sketch the idea | Get it down on paper. |
| `h_build_first` | Build the first one | Build one from what's in the bin. |
| `h_test` | Test it | Put it on the dyno. |
| `h_stop_leak` | Stop the leak | Fix that leak right this time. |
| `h_test_second` | Test the second one | Run the second one. |
| `h_why_sticks` | Find why it sticks | Pull it apart. Find why it sticks. |
| `h_order_parts` | Order the machined parts | Call Walt about the machined parts. |
| `h_find_buyer` | Find a buyer | Somebody's got to buy it. Start calling. |
| `h_bushing` | Turn the bushing | Turn that bushing on the lathe. |
| `h_wait_thursday` | Wait for Thursday | Nothing to do but wait on Thursday. |
| `h_get_door` | Get the door | Somebody's at the door. |
| `h_name_it` | Name it | Give it a name. |
| `h_build_second` | Build the second one | Now build the second one. |
| `h_fit_car` | Fit one to the car | Put one on the car. |
| `h_check_leaks` | Check for leaks | Check it for leaks. |
| `h_pack` | Pack it for Meridian | Pack it up for Meridian. |
| `h_sleep` | Get some sleep | Get some sleep. |
| `h_phone` | Answer the phone | Phone's ringing. Better get it. |

The assembly hints (beat 31, the existing 20-part build) and the controls hints come from epi-hud's inventory and are written there.

## 14. Prologue: the layoff (Tim's request, approved 2026-12-10)

Friday, October 17 (day 0), early 2010s, Halvorsen Stamping. It plays before the discovery when the developer switch is on (`localStorage.epiphany_dev_prologue = "1"`, read by the sim's `setPrologueEnabled`), and needs the discovery switch (`localStorage.epiphany_dev_discovery = "1"`) too. The runtime is `act1_prologue.js`. Spaces by epi-plant, car by epi-garage, state by epi-logic, voices by epi-narrator. The final pay stub in the severance envelope is the stub on the garage bench Saturday.

| Phase | Time | Word | What the player does |
|---|---|---|---|
| `lot` | 5:41 AM, dark | Enter | Sits in the Meridian Alder, gets out, crosses the lot to the staff door |
| `clock_in` | 5:46 | Clock | Swipes the badge at the wall time clock; reads the new flyer; optional locker |
| `press` | 6:00 to 9:15 | Work | Unloads brackets off the out-conveyor into the tub; the clock jumps across cycles |
| `follow` | 9:18 | Follow | The line stops; follows Dale to the office |
| `office` (`take_envelope`, `return_badge`) | 9:22 | Take, Return | Hears the layoff, takes the envelope, hands over the badge |
| `walk_out` | 9:31 to 9:40 | Leave | Bags the thermos and photo, walks out past coworkers, gets in the car |
| `drive` | 9:45 | Drive | Scripted drive; the gauge climbs; steam at a red light; fade to Saturday 8:10 AM |

| Id | Speaker | When | Line |
|---|---|---|---|
| `n_pro_open` | David | Seated in the car | Roger had worked the end of line four at Halvorsen Stamping for eleven years. |
| `p_pro_early` | Roger | Seated | Twenty minutes early. Again. |
| `p_pro_flyer` | Roger | Sees the flyer | That's new. |
| `p_pro_nothing` | Roger | Paired, 2 s later | Probably nothing. |
| `p_pro_rhythm` | Roger | About the 4th part | Same bracket. Eleven years. |
| `p_pro_stopped` | Roger | The line winds down | That's not a jam. |
| `v_pro_dale_office` | Dale | Walks over | Roger. Need you in the office a minute. |
| `p_pro_minute` | Roger | After Dale | A minute. |
| `v_pro_linda_seat` | Linda | Office | Have a seat, Roger. This won't take long. |
| `v_pro_linda_cut` | Linda | Office | Due to lost volume, Halvorsen is eliminating twelve positions on the press lines, effective today. |
| `v_pro_dale_work` | Dale | Office | It's not about your work. |
| `p_pro_eleven` | Roger | Office | Eleven years. |
| `v_pro_linda_envelope` | Linda | Office; the player takes it | Your final check and severance details are in the envelope. |
| `v_pro_linda_badge` | Linda | Office; the player returns it | I'll need your badge. |
| `v_pro_dale_sorry` | Dale | Office | I'm sorry, Roger. |
| `p_pro_dont_look` | Roger | Crossing the floor | Don't look at anybody. |
| `p_pro_money` | Roger | At the locker | House payment's due on the first. |
| `p_pro_badge` | Roger | Passing the time clock | Can't even clock out. |
| `p_pro_okay` | Roger | The lot | Okay. Get to the car. |
| `p_pro_gauge` | Roger | The needle climbs | No. Not today. |
| `p_pro_kidding` | Roger | Steam at the red light | You've got to be kidding me. |
| `n_open_pro` | David | Garage, replaces `n_open` after the prologue | He made it home with the needle in the red. By Saturday morning, the car was dripping on the floor. |

### 14.1 The longer plant opening (Tim, 2026-12-11)

Tim: "Just going into a room and then clocking in is really bad. Have us walk to the locker room and have people in there talking about the all hands and what it could be, then have us get changed, then clock in, then move to the all hands from there." He chose a short shift before the all-hands, and approved up to 5,000 more voice credits (a hard cap: the total stays at or under 44,987).

This replaces the scene table above from `clock_in` to `follow`. The office and everything after it are unchanged; their times move 10 minutes earlier.

| Phase | Time | Word | What the player does |
|---|---|---|---|
| `lot` | 5:41 AM, dark | Enter | As before. |
| `locker_room` | 5:46 | Change | Walks the hallway (the flyer close-up: the all-hands is Friday at 9:00 AM, in the floor break area) into the locker room, where four coworkers are guessing what the all-hands is about (about 75 s, overheard). Stan asks Roger to settle it. Then E on locker 1147: a short fade, and Roger is in work clothes. |
| `clock_in` | 5:55 | Clock | Badges in at the time clock in the hallway. |
| `press`, `press_2`, `press_3` | 6:00, 7:25, 8:40 | Work | Three short runs of brackets off the out-conveyor (14, 14 and 10, about 2 minutes of play), with a fade and a clock jump between runs. In the third run the line winds down, and Dale calls the all-hands over the PA. |
| `all_hands` | 8:55 | Gather | Walks to the break area. The crew gathers, the plant manager speaks for about 45 s and talks around the cuts, and three coworkers react quietly. |
| `follow` | 9:08 | Follow | Dale comes over from the crowd and asks Roger into the office. As before from here. |

Everyone is a crew_workers.glb figure; no capsules are left in the prologue. Stan is the mechanic body, Devon the young machinist, Marek the packer, Hector the carpenter, and Dale the machinist (cap and safety vest). Glen Whitlock is the seated executive body in a suit, stood up (thighs and shins rotated at the hips and knees), on a pallet in the break area. Linda is the seated executive woman in her chair. Four extras are the worker bodies with recolored clothes. While someone talks, the others turn their heads to the speaker, and Stan's question turns everyone to Roger. Walkers swing their legs and arms.

Every line, with a stage note for its voice:

| Id | Speaker | Stage note | Line |
|---|---|---|---|
| `v_lk_stan_doughnuts` | Stan Dombrowski, packer, about 50 | Big, loud, the joker of the room; leaning on the lockers, grinning | I'm telling you, it's doughnuts. Nobody calls an all-hands at nine in the morning without doughnuts. |
| `v_lk_devon_contract` | Devon Price, helper, 24 | Young, quick, eager; believes the good version | Or it's the Meridian contract. My cousin in shipping says they had suits walking press three all week. |
| `v_lk_marek_suits` | Marek Nowak, machinist, 61 | Dry, slow, flat; tying his boots, doesn't look up | Suits walk the floor when they're buying. Or when they're selling. Never when they're handing out raises. |
| `v_lk_hector_house` | Hector Ruiz, setup man, 42 | Quiet, worried, half to himself | Don't say selling. Rosa just put the deposit down on the bigger house. |
| `v_lk_stan_bathrooms` | Stan | Trying to lift the room | Relax. Whoever buys us still needs somebody who knows where the bathrooms are. |
| `v_lk_devon_quarter` | Devon | Hopeful, a little too fast | Could be bonuses. We beat the quarter. It said so right on the board. |
| `v_lk_marek_four` | Marek | Tired, not unkind | Kid, I've sat through four of these. Good news, they put in your check. Bad news, they call a meeting. |
| `p_lk_suits` | Roger (inner) | Uneasy, quiet | Never saw a suit on our floor. |
| `v_lk_hector_friday` | Hector | Grasping for a reason | Then why nine o'clock? Bad news they do on a Friday afternoon. |
| `v_lk_marek_friday` | Marek | Deadpan, one beat | It's Friday, Hector. |
| `v_lk_stan_rog` | Stan | Turning to Roger, too loud, wanting a laugh | Rog. You settle it. Doughnuts or the axe? |
| `v_lk_marek_coffee` | Marek | Covering for Roger, gruff | Leave him be. Man hasn't had his coffee. |
| `p_lk_doughnuts` | Roger (inner) | Half a joke, half a prayer | Doughnuts. Let it be doughnuts. |
| `v_pa_allhands` | Dale Pruitt, over the PA | Tinny plant PA, flat, reading it | Line four, shut it down. All hands to the break area. Five minutes. |
| `v_ah_mgr_morning` | Glen Whitlock, plant manager, 50s | Pressed shirt, practiced warmth, uneasy underneath | Morning, everybody. I'll keep this short. I know the line doesn't run itself. |
| `v_ah_mgr_year` | Glen | Reasonable, rehearsed | It's been a hard year for this whole industry. Orders are down, steel is up. You've all seen it. |
| `v_ah_mgr_leaner` | Glen | Selling it, a little too bright | Corporate has asked every plant to find a leaner way forward. And Halvorsen is going to come out of this stronger. |
| `v_ah_mgr_staffing` | Glen | Slows down, reading off a card, careful | Part of that means some adjustments to staffing. Your supervisors will be speaking with some of you today. Individually. |
| `v_ah_mgr_thanks` | Glen | Quick, relieved to be done | I want to thank every one of you for what you give this place. That's all. Have a safe day. |
| `v_ah_marek` | Marek | Low, to nobody | There it is. |
| `v_ah_hector` | Hector | Under his breath, scared | Individually. What's individually mean? |
| `v_ah_stan` | Stan | Quiet, no joke left in him | Means no doughnuts. |
| `p_ah_who` | Roger (inner) | Flat | Leaner. They never say who. |

Reused, not re-recorded: `p_pro_flyer`, `p_pro_nothing` (hallway), `p_look_locker` (locker room), `p_pro_rhythm` (first run), `p_pro_stopped` (the line winds down in the third run), `v_pro_dale_office`, `p_pro_minute` (after the all-hands). David says nothing new. The new text is 23 lines and 1,512 characters.

**Runtime (agreed with epi-logic and epi-controls).** `act1_prologue.js` mounts each space through `mount(spaceId, { THREE, scene })`, which returns `{ collision, spawn, nodes, dispose }`: epi-logic's `prologue_standins.js` today, epi-plant's `plant_3d.js` later. The player walks with `FP.setSpace` and sits with `FP.sitIn`. The drive is the runtime's own rig. Triggers, in order:

1. `lot`: seated (`plant_lot_player_seat`), `n_pro_open`, then `p_pro_early`. Any movement key or E gets out; E on the staff door (`plant_lot_entrance_door`) advances.
2. `clock_in`: a cut to `plant_entrance`. Looking at the flyer from within 2.5 m plays the pair. The locker is an optional E with no state change. E on the time clock shows the punch (IN and the time) and advances.
3. `press`: a cut to `plant_floor` and the `a_plant_floor` bed. Each E on the out-conveyor moves the front bracket into the tub; `p_pro_rhythm` after the 4th; after the 6th, a fade (the time cut to 9:15) and the advance.
4. `follow`: the line winds down, the andon goes amber, the bed changes to `a_plant_stopped`, then `p_pro_stopped`. Dale walks over: `v_pro_dale_office`, then `p_pro_minute`, and he walks back to the office. Walking into the office door zone advances.
5. `take_envelope`: the player sits in the chair across from Linda; the office lines chain on `epiphany:voice-ended` and `epiphany:thought-ended`. E on the envelope after `v_pro_linda_envelope` advances.
6. `return_badge`: `v_pro_linda_badge`; E on the desk (`plant_floor_badge_drop`) sets the badge down and advances.
7. `walk_out`: `v_pro_dale_sorry`, and the player stands. Leaving the desk plays `p_pro_dont_look`. The floor's entrance door zone leads to `plant_entrance`; E on the locker bags the thermos and photo (`p_pro_money`); near the time clock, `p_pro_badge`; the lot door zone leads to `plant_lot`, `p_pro_okay`. E on the car door seats the player, fades and advances. The state's space stays `plant_entrance` for the whole phase, so after the lot door the player is in `plant_lot` while the state says `plant_entrance`.
8. `drive`: about 24 s of game time. The gauge climbs from 8 s, `p_pro_gauge` at 12 s, the stop at the red light at 18 s with steam from the hood, `p_pro_kidding` at 20 s, the fade, and the hand-off to Saturday 8:10 AM: the voice queue clears, the player is back on the garage map, and `n_open_pro` replaces `n_open`.

A save resumes at the start of its phase, in that phase's space. A line still queued when its phase advances is dropped, except the flyer pair. Scripted runs drive it through `window.__EPIPHANY__.prologue` (`view`, `interact(anchor)`, `enterZone(name, dx, dz)`, `lookAt(name)`, `standUp`).
