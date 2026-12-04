# Card text verification (CARD_SOURCES)

Verified **2026-12-04** against two independent-looking sources (note: cyberpunktcg.com states that its card database is powered by Netdeck.gg, so they share a backend):

1. **cyberpunktcg.com** card pages (`https://cyberpunktcg.com/cards/<id>`), "Official current rules text" field, fetched for all 152 catalog cards. Also read: [Card Errata](https://cyberpunktcg.com/errata), [Rules FAQ](https://cyberpunktcg.com/rules-faq) (25 general + 286 by-card entries, last updated Nov 9 2026) and the [Comprehensive Rules](https://cyberpunktcg.com/comprehensive-rules).
2. **Netdeck API** (`api.netdeck.gg/api/cards/cyberpunk`, 154 cards), fields `rules_text`, `official_rules_text_en`, `printed_rules_text`, `rulings`.

Method: rules text was compared after removing whitespace; cost, power and RAM were also compared with the site. (api.netdeck.gg is blocked from cloud containers, so both fetches ran in the Claude desktop browser pane.)

## Result

- **152 / 152** catalog cards match the official text, both sources. Cost/power/RAM also match for all 152 (Legend values left null where the site shows none).
- **No text mismatches** between the catalog and the sources.
- **Rebecca: Having a Moment** has no rules text to find (see its row). **The Relic: Experimental Biochip** has an equip line on the printed card that the catalog drops (see its row).
- Netdeck has 2 cards that the catalog lacks: *David Martinez: Built Different* (Legend, Set 1 Promos) and *Guts: Rebecca's Carnage* (Gear, Edgerunner Open S1). Both have no published text, so there is nothing to implement.
- The official FAQ has per-card rulings that the catalog does not carry (e.g. "Nocturne costs 1 when fixer is empty, you cannot pay 3"). They are what the engine audit below was checked against. Netdeck `rulings` is empty for every card.
- Errata on file (5 are artist-credit fixes only: Nocturne OP55 N1, Judy Nothing to Doubt, Yorinobu Embracing Destruction, Towerfall, Corpo Security promo): Kiroshi Optics reminder text, Johnny Silverhand: Never Stop Fighting (Beta Iconic Rare erroneous Sell tag). The catalog already matches these.

## Engine behavior audit (55 implemented cards)

Checked `engine.py` against official text, Comprehensive Rules (revision as fetched 2026-12-04) and the by-card FAQ. This was a read-through, not a test run. **3 mismatches, 1 note, the other 51 cards match.**

| Card | Verdict | Detail |
|---|---|---|
| bootleg-black-sapphire-show | MISMATCH | Engine sets `self.sold=True` when the program sells the top card (engine.py `auto_task` `bootleg`). Rule 11.12.2.2 (UPDATED) says an effect "Sell" does not count as the "Sell a Card" action, and the official FAQ confirms you can still use Sell for Turn afterwards (and sell via the effect after already selling). The README also states the opposite. Fix: delete `self.sold=True` and correct the README/rules_provenance wording. |
| goro-takemura-losing-his-way | MISMATCH | Engine `goro_power` uses `all(face_up for legends in Legends area)`, which is true when that list is empty (e.g. all Legends have gone solo or left). Official FAQ: with 0 friendly Legends there are none face-up, so no +5. It also ignores friendly Legends on the field. Fix: require at least one friendly Legend and consider Legends in both the Legends area and the field. |
| safety-override | MISMATCH | Engine stores a player-wide `safety` modifier, so any friendly Unit that loses a fight this turn triggers it. Official FAQ: on resolution you must choose a friendly Unit currently on the field, and only that Unit's next lost fight counts. Fix: make it a chosen-Unit task. |
| hanako-arasaka-daughter-of-the-emperor | NOTE | Engine lists the Spend ability even when either player has 0 Gigs and then spends Hanako for no effect. FAQ: you cannot swap if either side controls 0 Gigs. Should not be offered. Value-pair counting (pairs per value, three of a kind = 1 pair) matches rule 6.6.1. |

Rules facts the audit confirmed engine behavior against: Null Street Cred (rule 5.11.4: no Gigs = Null, not counted as even/odd, smaller than 0) matches the engine's `-1` sentinel; fights (rule 11.4.1.3: ties make both Units lose; 11.4.2.3.2: power-0 Units cannot defeat) match `fight()`; value-pair (6.6); min Gig = value 1 (FAQ); Nocturne cost 1 only when the fixer area is empty; Pyramid Song and Towerfall resolve power-then-bottom with no choice of order; Towerfall "both" only when Street Cred is strictly lower.

## Per-card table

Columns: *Text match* = catalog `rules_text` equals the official text; *Engine* = audit verdict for implemented cards only.

| Card | Type | Status | Text match | Engine | Source | Notes |
|---|---|---|---|---|---|---|
| Adrenaline Converter | Gear | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/adrenaline-converter) / `adrenaline-converter` |  |
| Arasaka Emergency Radioport | Gear | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/arasaka-emergency-radioport) / `arasaka-emergency-radioport` |  |
| Deadman Transmitter | Gear | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/deadman-transmitter) / `deadman-transmitter` |  |
| Dying Night: V's Pistol | Gear | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/dying-night-v-s-pistol) / `dying-night-v-s-pistol` |  |
| Gorilla Arms | Gear | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/gorilla-arms) / `gorilla-arms` |  |
| Kiroshi Optics | Gear | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/kiroshi-optics) / `kiroshi-optics` | Errata: reminder text was changed to "Equip to a friendly Unit or face-up Legend" (matches catalog). |
| Mandibular Upgrade | Gear | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/mandibular-upgrade) / `mandibular-upgrade` |  |
| Mantis Blades | Gear | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/mantis-blades) / `mantis-blades` | Official text field contains only a flavour quote, no rules. Treated as a vanilla card (stats only); consistent across site and Netdeck. |
| NetWatch Netdriver | Gear | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/netwatch-netdriver) / `netwatch-netdriver` |  |
| Overwatch: Panam's Gift | Gear | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/overwatch-panam-s-gift) / `overwatch-panam-s-gift` | Card page lists the same effect twice ("current" and "printed"); Netdeck `printed_rules_text` lacks the equip reminder. Same effect. Not a text conflict. |
| Riot Shield | Gear | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/riot-shield) / `riot-shield` |  |
| Sandevistan | Gear | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/sandevistan) / `sandevistan` |  |
| Satori: Sword of Saburo | Gear | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/satori-sword-of-saburo) / `satori-sword-of-saburo` |  |
| Tetratronic Rippler | Gear | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/tetratronic-rippler) / `tetratronic-rippler` |  |
| The Relic: Experimental Biochip | Gear | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/the-relic-experimental-biochip) / `the-relic-experimental-biochip` | Official text field omits the equip reminder, but the printed card reads "(Equip to a friendly Unit or face-up Legend.)" above the Defeated effect (checked on the card image). "this Unit" means the equipped Unit/Legend. Official FAQ: the Gear that moved to the trash with it is NOT bottom-decked. Catalog should gain the equip line. |
| Zetatech Berserk | Gear | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/zetatech-berserk) / `zetatech-berserk` |  |
| Zetatech Faceplate | Gear | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/zetatech-faceplate) / `zetatech-faceplate` |  |
| Adam Smasher: Ender of Legends | Legend | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/adam-smasher-ender-of-legends) / `adam-smasher-ender-of-legends` |  |
| Alt Cunningham: Soulkiller Architect | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/alt-cunningham-soulkiller-architect) / `alt-cunningham-soulkiller-architect` |  |
| Dexter DeShawn: Off the Grid | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/dexter-deshawn-off-the-grid) / `dexter-deshawn-off-the-grid` |  |
| Dum Dum: Maelstrom Triggerman | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/dum-dum-maelstrom-triggerman) / `dum-dum-maelstrom-triggerman` |  |
| Evelyn Parker: Beautiful Enigma | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/evelyn-parker-beautiful-enigma) / `evelyn-parker-beautiful-enigma` |  |
| Goro Takemura: Hands Unclean | Legend | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/goro-takemura-hands-unclean) / `goro-takemura-hands-unclean` |  |
| Goro Takemura: Vengeful Bodyguard | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/goro-takemura-vengeful-bodyguard) / `goro-takemura-vengeful-bodyguard` |  |
| Hanako Arasaka: Daughter of the Emperor | Legend | implemented | yes | NOTE | [site](https://cyberpunktcg.com/cards/hanako-arasaka-daughter-of-the-emperor) / `hanako-arasaka-daughter-of-the-emperor` | See engine audit. |
| Jackie Welles: Mama's Favorite | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/jackie-welles-mama-s-favorite) / `jackie-welles-mama-s-favorite` |  |
| Jackie Welles: Pour One Out For Me | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/jackie-welles-pour-one-out-for-me) / `jackie-welles-pour-one-out-for-me` |  |
| Johnny Silverhand: Rocking Renegade | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/johnny-silverhand-rocking-renegade) / `johnny-silverhand-rocking-renegade` |  |
| Judy Álvarez: Braindance Maestro | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/judy-a-lvarez-braindance-maestro) / `judy-a-lvarez-braindance-maestro` |  |
| Kerry Eurodyne: Axe, Attitude, Audience | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/kerry-eurodyne-axe-attitude-audience) / `kerry-eurodyne-axe-attitude-audience` |  |
| Lucyna Kushinada: Fresh Beginnings | Legend | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/lucyna-kushinada-fresh-beginnings) / `lucyna-kushinada-fresh-beginnings` | Catalog data note: source wording "min Gigs" kept verbatim. FAQ defines min Gig as a Gig showing its minimum value (1). Engine matches. |
| Muamar Reyes: El Capitán | Legend | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/muamar-reyes-el-capita-n) / `muamar-reyes-el-capita-n` |  |
| Padre: Man of the Cross | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/padre-man-of-the-cross) / `padre-man-of-the-cross` |  |
| Panam Palmer: Nomad Cavalry | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/panam-palmer-nomad-cavalry) / `panam-palmer-nomad-cavalry` |  |
| Rebecca: Having a Moment | Legend | not implemented | n/a (no text published) | - | [site](https://cyberpunktcg.com/cards/rebecca-having-a-moment) / `rebecca-having-a-moment` | No rules text, cost, power or RAM anywhere: card page and Netdeck API are empty, and the card art (Set 1 Promos, Nova Rare) has no text box. Treated as a text-less promo; correctly excluded from play (`not-legal`). |
| River Ward: Detective on the Hunt | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/river-ward-detective-on-the-hunt) / `river-ward-detective-on-the-hunt` |  |
| Rogue Amendiares: Preem Solo | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/rogue-amendiares-preem-solo) / `rogue-amendiares-preem-solo` |  |
| Royce: Psycho on the Edge | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/royce-psycho-on-the-edge) / `royce-psycho-on-the-edge` |  |
| Saburo Arasaka: Stubborn Patriarch | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/saburo-arasaka-stubborn-patriarch) / `saburo-arasaka-stubborn-patriarch` |  |
| Sasha Yakovleva: Won't Let You Down | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/sasha-yakovleva-won-t-let-you-down) / `sasha-yakovleva-won-t-let-you-down` |  |
| V: Corporate Exile | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/v-corporate-exile) / `v-corporate-exile` |  |
| V: Streetkid | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/v-streetkid) / `v-streetkid` |  |
| Viktor Vektor: Sit Down and Relax | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/viktor-vektor-sit-down-and-relax) / `viktor-vektor-sit-down-and-relax` |  |
| Wakako Okada: Peace and Harmony | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/wakako-okada-peace-and-harmony) / `wakako-okada-peace-and-harmony` |  |
| Yorinobu Arasaka: Embracing Destruction | Legend | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/yorinobu-arasaka-embracing-destruction) / `yorinobu-arasaka-embracing-destruction` |  |
| (Don't Fear) The Reaper | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/don-t-fear-the-reaper) / `don-t-fear-the-reaper` |  |
| Afterparty at Lizzie's | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/afterparty-at-lizzie-s) / `afterparty-at-lizzie-s` |  |
| All is Lost | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/all-is-lost) / `all-is-lost` |  |
| Appetite for Destruction | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/appetite-for-destruction) / `appetite-for-destruction` |  |
| Bonnie and Clyde | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/bonnie-and-clyde) / `bonnie-and-clyde` |  |
| Bootleg Black Sapphire Show | Program | implemented | yes | MISMATCH | [site](https://cyberpunktcg.com/cards/bootleg-black-sapphire-show) / `bootleg-black-sapphire-show` | See engine audit. |
| Carnage at the Colosseum | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/carnage-at-the-colosseum) / `carnage-at-the-colosseum` |  |
| Chrome Reverie | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/chrome-reverie) / `chrome-reverie` |  |
| Corporate Surveillance | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/corporate-surveillance) / `corporate-surveillance` |  |
| Cyberpsychosis | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/cyberpsychosis) / `cyberpsychosis` |  |
| Detonate | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/detonate) / `detonate` |  |
| Floor It | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/floor-it) / `floor-it` |  |
| Fool on the Hill | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/fool-on-the-hill) / `fool-on-the-hill` |  |
| Gunpoint Diplomacy | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/gunpoint-diplomacy) / `gunpoint-diplomacy` |  |
| Industrial Assembly | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/industrial-assembly) / `industrial-assembly` |  |
| Les Élémens | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/les-e-le-mens) / `les-e-le-mens` |  |
| Live with the Aftermath | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/live-with-the-aftermath) / `live-with-the-aftermath` |  |
| Memory Relapse | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/memory-relapse) / `memory-relapse` |  |
| Nocturne OP55 N1 | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/nocturne-op55-n1) / `nocturne-op55-n1` |  |
| Over the Edge | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/over-the-edge) / `over-the-edge` |  |
| Peace Offering | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/peace-offering) / `peace-offering` |  |
| Pyramid Song | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/pyramid-song) / `pyramid-song` |  |
| Reboot Optics | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/reboot-optics) / `reboot-optics` |  |
| Safety Override | Program | implemented | yes | MISMATCH | [site](https://cyberpunktcg.com/cards/safety-override) / `safety-override` | See engine audit. |
| Shattered Memories | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/shattered-memories) / `shattered-memories` |  |
| Synapse Burnout | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/synapse-burnout) / `synapse-burnout` |  |
| Take Control | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/take-control) / `take-control` |  |
| The Heist | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/the-heist) / `the-heist` |  |
| Three Mouths, One Desire | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/three-mouths-one-desire) / `three-mouths-one-desire` |  |
| Towerfall | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/towerfall) / `towerfall` |  |
| Trust No One | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/trust-no-one) / `trust-no-one` |  |
| Unlikely Bond | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/unlikely-bond) / `unlikely-bond` |  |
| We Gotta Live Together | Program | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/we-gotta-live-together) / `we-gotta-live-together` |  |
| Wild in the Streets | Program | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/wild-in-the-streets) / `wild-in-the-streets` |  |
| 6th Street Recruits | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/6th-street-recruits) / `6th-street-recruits` |  |
| Adam Smasher: Metal Over Meat | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/adam-smasher-metal-over-meat) / `adam-smasher-metal-over-meat` |  |
| Alt Cunningham: Mother of Daemons | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/alt-cunningham-mother-of-daemons) / `alt-cunningham-mother-of-daemons` |  |
| Animals Wrecker | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/animals-wrecker) / `animals-wrecker` | Official text field contains only a flavour quote, no rules. Treated as a vanilla card (stats only); consistent across site and Netdeck. |
| Augmented Negotiators | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/augmented-negotiators) / `augmented-negotiators` |  |
| Caliber: Totentanz's Top Dog | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/caliber-totentanz-s-top-dog) / `caliber-totentanz-s-top-dog` |  |
| Chrome Fang | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/chrome-fang) / `chrome-fang` |  |
| Corpo Security | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/corpo-security) / `corpo-security` |  |
| Delamain Cab | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/delamain-cab) / `delamain-cab` |  |
| Delamain: Rideshare AI | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/delamain-rideshare-ai) / `delamain-rideshare-ai` |  |
| Dexter DeShawn: One Last Chance | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/dexter-deshawn-one-last-chance) / `dexter-deshawn-one-last-chance` |  |
| El Sombrerón: La Venganza Lenta | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/el-sombrero-n-la-venganza-lenta) / `el-sombrero-n-la-venganza-lenta` |  |
| Emergency Atlus | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/emergency-atlus) / `emergency-atlus` | Official text field contains only a flavour quote, no rules. Treated as a vanilla card (stats only); consistent across site and Netdeck. |
| Evelyn Parker: Scheming Siren | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/evelyn-parker-scheming-siren) / `evelyn-parker-scheming-siren` |  |
| Field Operator | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/field-operator) / `field-operator` |  |
| Gilded Matón | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/gilded-mato-n) / `gilded-mato-n` |  |
| Goro Takemura: Losing His Way | Unit | implemented | yes | MISMATCH | [site](https://cyberpunktcg.com/cards/goro-takemura-losing-his-way) / `goro-takemura-losing-his-way` | See engine audit. |
| Hacked Corpo | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/hacked-corpo) / `hacked-corpo` |  |
| Hanako Arasaka: In a Gilded Cage | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/hanako-arasaka-in-a-gilded-cage) / `hanako-arasaka-in-a-gilded-cage` |  |
| Heywood Ripperdoc | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/heywood-ripperdoc) / `heywood-ripperdoc` |  |
| Jacked-In Voodoo Boy | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/jacked-in-voodoo-boy) / `jacked-in-voodoo-boy` |  |
| Jackie Welles: Ride or Die Choom | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/jackie-welles-ride-or-die-choom) / `jackie-welles-ride-or-die-choom` |  |
| Japantown Jonin | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/japantown-jonin) / `japantown-jonin` |  |
| Johnny Silverhand: Never Stop Fighting | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/johnny-silverhand-never-stop-fighting) / `johnny-silverhand-never-stop-fighting` | Errata: Beta Iconic Rare printing erroneously shows the Sell tag; the card cannot be sold. Catalog already has `sellable: false`. |
| Judy Álvarez: Nothing to Doubt | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/judy-a-lvarez-nothing-to-doubt) / `judy-a-lvarez-nothing-to-doubt` |  |
| Kerry Eurodyne: The Last Rockerboy | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/kerry-eurodyne-the-last-rockerboy) / `kerry-eurodyne-the-last-rockerboy` |  |
| La Llorona: Ghost of the Past | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/la-llorona-ghost-of-the-past) / `la-llorona-ghost-of-the-past` |  |
| Lizzy Wizzy: Delicate Weapon | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/lizzy-wizzy-delicate-weapon) / `lizzy-wizzy-delicate-weapon` |  |
| Maelstrom Goons | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/maelstrom-goons) / `maelstrom-goons` |  |
| Maelstrom Zealots | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/maelstrom-zealots) / `maelstrom-zealots` |  |
| Maman Brigitte: Spirit of Death | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/maman-brigitte-spirit-of-death) / `maman-brigitte-spirit-of-death` |  |
| MaxTac AV | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/maxtac-av) / `maxtac-av` |  |
| MaxTac Heavy | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/maxtac-heavy) / `maxtac-heavy` |  |
| MaxTac Squadron | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/maxtac-squadron) / `maxtac-squadron` |  |
| MaxTac Suppression Team | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/maxtac-suppression-team) / `maxtac-suppression-team` |  |
| Meredith Stout: Stone Cold Corpo | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/meredith-stout-stone-cold-corpo) / `meredith-stout-stone-cold-corpo` |  |
| Minotaur | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/minotaur) / `minotaur` |  |
| Misty Olszewski: Mender of Broken Spirits | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/misty-olszewski-mender-of-broken-spirits) / `misty-olszewski-mender-of-broken-spirits` |  |
| Modded Kusanagi | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/modded-kusanagi) / `modded-kusanagi` |  |
| Modded Muramasa | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/modded-muramasa) / `modded-muramasa` |  |
| Mox Inciters | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/mox-inciters) / `mox-inciters` |  |
| MT0D12 Flathead | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/mt0d12-flathead) / `mt0d12-flathead` |  |
| Nadia: Fighting Through Grief | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/nadia-fighting-through-grief) / `nadia-fighting-through-grief` |  |
| Octant | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/octant) / `octant` |  |
| Offduty Malfini | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/offduty-malfini) / `offduty-malfini` |  |
| Pacifica Netrunner | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/pacifica-netrunner) / `pacifica-netrunner` |  |
| Panam Palmer: Strength Through Family | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/panam-palmer-strength-through-family) / `panam-palmer-strength-through-family` |  |
| Pepe Najarro: Working Doubles | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/pepe-najarro-working-doubles) / `pepe-najarro-working-doubles` |  |
| Placide: Voodoo Sentinel | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/placide-voodoo-sentinel) / `placide-voodoo-sentinel` |  |
| Psycho Squad | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/psycho-squad) / `psycho-squad` | Official text field contains only a flavour quote, no rules. Treated as a vanilla card (stats only); consistent across site and Netdeck. |
| Riding Nomad | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/riding-nomad) / `riding-nomad` |  |
| Rita Wheeler: No Stupid Questions | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/rita-wheeler-no-stupid-questions) / `rita-wheeler-no-stupid-questions` |  |
| Rockn' Rockerboy | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/rockn-rockerboy) / `rockn-rockerboy` | Official text field contains only a flavour quote, no rules. Treated as a vanilla card (stats only); consistent across site and Netdeck. |
| Rogue Amendiares: Queen of the Afterlife | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/rogue-amendiares-queen-of-the-afterlife) / `rogue-amendiares-queen-of-the-afterlife` |  |
| Royce: Don't Call Me Simon | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/royce-don-t-call-me-simon) / `royce-don-t-call-me-simon` |  |
| Ruthless Lowlife | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/ruthless-lowlife) / `ruthless-lowlife` |  |
| Sandayu Oda: Hanako's Guardian | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/sandayu-oda-hanako-s-guardian) / `sandayu-oda-hanako-s-guardian` |  |
| Saul Bright: Stormrider | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/saul-bright-stormrider) / `saul-bright-stormrider` |  |
| Screw: Lovelorn Fool | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/screw-lovelorn-fool) / `screw-lovelorn-fool` |  |
| Secondhand Bombus | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/secondhand-bombus) / `secondhand-bombus` |  |
| Sketchy Ripper | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/sketchy-ripper) / `sketchy-ripper` |  |
| Swordwise Huscle | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/swordwise-huscle) / `swordwise-huscle` |  |
| T-Bug: Amateur Philosopher | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/t-bug-amateur-philosopher) / `t-bug-amateur-philosopher` |  |
| Trauma Team Operatives | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/trauma-team-operatives) / `trauma-team-operatives` |  |
| Tyger's Whisper | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/tyger-s-whisper) / `tyger-s-whisper` |  |
| V: Roamer of the Badlands | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/v-roamer-of-the-badlands) / `v-roamer-of-the-badlands` |  |
| Valentino Guerrera | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/valentino-guerrera) / `valentino-guerrera` |  |
| Valentino Street Racer | Unit | implemented | yes | OK | [site](https://cyberpunktcg.com/cards/valentino-street-racer) / `valentino-street-racer` |  |
| Viktor Vektor: Drop Your Illusions | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/viktor-vektor-drop-your-illusions) / `viktor-vektor-drop-your-illusions` |  |
| Viktor Vektor: You Might Feel a Little Pinch | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/viktor-vektor-you-might-feel-a-little-pinch) / `viktor-vektor-you-might-feel-a-little-pinch` |  |
| Westbrook Netrunner | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/westbrook-netrunner) / `westbrook-netrunner` |  |
| Wraith Marauders | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/wraith-marauders) / `wraith-marauders` |  |
| Yorinobu Arasaka: Steel Dragon | Unit | not implemented | yes | - | [site](https://cyberpunktcg.com/cards/yorinobu-arasaka-steel-dragon) / `yorinobu-arasaka-steel-dragon` |  |
