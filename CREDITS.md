# Credits & Third-Party Asset Attributions

## Human characters in `assets/crew_workers.glb`

The 8 crew and investor characters are built by `tools/blender/mpfb2_humans.py` from MakeHuman community assets. `tools/blender/stage_mpfb2_studio.sh` downloads and stages the tool and the asset packs from scratch. Every asset was downloaded without a login from the official asset pack mirrors (`files.makehumancommunity.org/asset_packs/`). The license of each asset is the one recorded in its asset pack metadata.

### Tool

- MPFB 2.0.18 (MakeHuman Plugin for Blender), by Joel Palmius and the MakeHuman Community, GPL-3.0-or-later. Used only as a build tool inside Blender. None of its code ships with the game. Its bundled base mesh, morph targets and rig data are CC0.

### CC0 1.0 Universal assets

- MakeHuman system assets pack (`makehuman_system_assets`), MakeHuman Community (Data Collection AB, Joel Palmius, Jonas Hauquier): the hm08 base body mesh, macro and detail morph targets, default rig and weights, high-poly eyes, eye textures (`blue`, `brown`, `brownlight`, `green`), eyebrows (`eyebrow001`, `002`, `003`, `005`, `006`, `009`, `010`, `012`), eyelashes (`eyelashes01`), hair (`short01`, `short02`, `short04`, `ponytail01`), skins (`young_caucasian_male`, `middleage_caucasian_male`, `old_caucasian_male`, `young_african_male`, `young_asian_male`, `middleage_caucasian_female`), clothes (`male_casualsuit01`, `male_casualsuit05`, `male_worksuit01`, `shoes01`, `shoes03`, `shoes04`).
- `toigo_male_suit_3`, `toigo_male_suit_tie_and_jacket`, `toigo_female_suit_2` (pack `suits01`), `toigo_curled_under_bob` (pack `hair01`), `toigo_maga_hat` cap mesh with a plain replacement texture (pack `hats01`), `toigo_light_skin_male_freckles` (pack `skins02`), by MargaretToigo.
- `jartur69_middleage_slavic_male_with_genitals_and_beard` skin (pack `skins02`), by jartur69.
- `elvs_crude_t-shirt_male` (pack `shirts01`), by Elvaerwyn.
- `kwnet_at_optical_glasses` (pack `glasses01`), by kwnet_at.
- `spamrakuen_tbm_glasses_frames_01` (pack `glasses01`), by spamrakuen.

### CC BY assets (attribution required)

Each asset below is recolored, posed and reduced for the game. The link is the asset's page in the MakeHuman community asset repository.

- `elvs_hooded_sweat_jacket1` by Elvaerwyn, CC BY, pack `shirts02`. http://www.makehumancommunity.org/node/1450
- `elvs_male_shirt_untucked_bd1` by Elvaerwyn, CC BY, pack `shirts02`. http://www.makehumancommunity.org/node/1800
- `mindfront_male_trousers_1` by Mindfront, CC BY, pack `pants02`. http://www.makehumancommunity.org/node/746
- `mindfront_male_trousers_2` by Mindfront, CC BY, pack `pants02`. http://www.makehumancommunity.org/node/1497
- `mindfront_shoes_oxford_female` by Mindfront, CC BY, pack `shoes02`. http://www.makehumancommunity.org/node/619

## First-person hands in `assets/fp_hands.glb`

Built by `tools/blender/fp_hands.py` from the same CC0 MakeHuman base body as the crew.

- The knuckle fold relief (`tools/blender/fp_hands_knuckle_folds.png`, made by `tools/blender/fp_hands_fold_patch.py`) is derived from "Hand-351277.jpg" by Witizia (modification: Mielon), CC0, Wikimedia Commons. https://commons.wikimedia.org/wiki/File:Hand-351277.jpg

## Older procedural crew build (`EPIPHANY_PROCEDURAL_CREW=1`)

These sources are used only by the fallback procedural character build in `tools/blender/crew_workers.py`. They are not in the shipped `assets/crew_workers.glb`.

- Infinite, 3D Head Scan by Lee Perry-Smith (www.triplegangers.com / www.ir-ltd.net), licensed under Creative Commons Attribution 3.0 Unported (CC BY 3.0). Head foundation and tangent-space skin pore normal map.
- MakeHuman Community base body mesh, morph targets, and high-poly eye mesh in `assets/cc0_human/` (CC0 1.0 Universal).

## Props and materials

- Poly Haven photographic fabric and leather PBR textures (`poly_wool_herringbone`, `denim_fabric_05`, `stretch_poplin`, `fabric_leather_01`) (CC0 1.0 Universal).
