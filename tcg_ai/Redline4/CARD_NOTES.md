# Interpretation notes for newer cards

Card text was checked against cyberpunktcg.com and the official by-card Rules FAQ (updated 2026-11-09); see `validation/CARD_SOURCES.md`. Where the card text alone was ambiguous, the FAQ ruling decides, listed below.

Not implemented: **Rebecca: Having a Moment** (a text-less promo with nothing to implement).

- Street Cred: a player with no Gigs has Null Street Cred (rule 5.11.4): below every number, neither even nor odd, and no 10-point difference for Dexter.
- "Look at a friendly face-down Legend" records the Legend as known to its owner; it stays face-down and hidden from the rival.
- Johnny Silverhand: Rocking Renegade: the cost reduction has no stated minimum, so it can reach 0.
- Kerry Eurodyne: Axe, Attitude, Audience: the min/max draw checks the value that stands after the optional reroll only.
- Modded Kusanagi: Gear on the returned Unit goes to its owner's trash.
- Yorinobu Arasaka: Steel Dragon: the draw trigger fires for any ARASAKA Unit (text says "an ARASAKA Unit", not "friendly"), counted once per Dragon each turn; a Dragon that is itself defeated does not trigger itself.
- Maelstrom Zealots: "loses a fight" means strictly lower power (a tie is not a loss).
- River Ward: "search the top 2 and trash 1" leaves the other card on top in its original order.
- Alt Cunningham: Mother of Daemons: the discard prevents one Gig per discard; one prompt is offered per Gig per Alt.
- Jackie Welles: Mama's Favorite: the replacement works from the Legends area or the field, once per would-be-defeated Unit, and costs any ready resource.
- Fool on the Hill, Shattered Memories and Gunpoint Diplomacy offer their rival/each-player choices as decision prompts to the correct player.
- Valentino Guerrera: the catalog text only lets it attack ready Units with {Blocker}; the Unit is not itself a Blocker.
- Safety Override triggers only when the Unit is actually defeated in the fight (a 0 vs 0 fight defeats neither).
- Rules FAQ rulings applied to the newer cards: Alt Cunningham: Soulkiller Architect's discount is fixed when it resolves and stacks per activation, and also applies to its own replay; Appetite for Destruction names a friendly Unit on resolution; Evelyn Parker's must-attack lasts all turn; Jackie Welles: Pour One Out For Me, Yorinobu Arasaka: Embracing Destruction, Yorinobu Arasaka: Steel Dragon and Rogue Amendiares: Queen of the Afterlife count the first qualifying event each turn even if the card was not yet in play; Maelstrom Goons triggers once per Gig stolen; The Relic bottom-decks only the defeated host; Kiroshi Optics must look; Overwatch, River Ward, Dum Dum, Dexter, Padre and Wakako can be used or chosen even when their effect then finds no target; Misty may name Legend; a face-up Legend may help pay its own Go Solo cost (FAQ, CR 5.7.2 and 11.11.1).
- Playing a Legend by paying its numeric cost (CR 4.5, 4.5.1-4.5.3, 5.7.5; Rules FAQ "Can I play a Legend to the field from the Legends area without using Go Solo?") is the `play_legend` action: it needs a face-up Legend with a numeric cost (a face-down card has no card information, CR 3.4.1; Null cost cannot be played, CR 4.5.3), main phase only. The Legend enters with Lag and in the orientation it had when it left the Legends area, so one spent to help pay for itself enters spent. Go Solo extras (ready, can attack this turn, Riot Shield +2, Nocturne discount, `solo_discount`) do not apply. Played-card effects such as Adam Smasher's still trigger.
