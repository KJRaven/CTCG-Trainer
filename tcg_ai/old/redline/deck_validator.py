"""Deck validator — strictly follows Cyberpunk TCG rules."""


class DeckValidator:
    """Validates decks against the comprehensive rules (section 7)."""

    def validate(self, deck):
        errors = []
        warnings = []

        legends = deck.get("legends", [])
        if len(legends) != 3 or any(l.get("count", 1) != 1 for l in legends):
            errors.append(f"Must have exactly 3 Legends (found {len(legends)})")
            return len(errors) == 0, errors, warnings

        # Rule 7.3.1 — no duplicate Legend names; "V: Corporate Exile" and "V: Streetkid" are distinct (7.10.2)
        legend_names = [l["name"] for l in legends]
        non_v_names = [n for n in legend_names if not n.startswith("V:")]
        if len(non_v_names) != len(set(non_v_names)):
            errors.append("Duplicate Legends with the same name")

        # Rule 7.3.2 — main deck 40-50 cards
        non_legend = self._non_legend_cards(deck)
        main_size = sum(c["count"] for c in non_legend)
        if main_size < 40:
            errors.append(f"Main deck too small: {main_size} cards (min 40)")
        elif main_size > 50:
            errors.append(f"Main deck too large: {main_size} cards (max 50)")

        # Rule 7.3.3 — max 3 copies per identical name + subtitle combo
        combos = {}
        for c in non_legend:
            key = f"{c['name']}|{c.get('subtitle', '')}"
            combos[key] = combos.get(key, 0) + c["count"]
        for key, total in combos.items():
            if total > 3:
                errors.append(f"'{key}' totals {total} copies (max 3)")

        if any("ram" not in c for c in legends + non_legend):
            warnings.append("RAM legality is unverified: card RAM metadata is missing.")

        # Rule 7.3.4 — RAM Limits
        ram_errors = self._check_ram_limits(deck)
        errors.extend(ram_errors)

        return len(errors) == 0, errors, warnings

    def _non_legend_cards(self, deck):
        return deck.get("units", []) + deck.get("gears", []) + deck.get("programs", [])

    def _check_ram_limits(self, deck):
        """Rule 7.3.4: all non-Legend cards must fit within Legends' RAM Limits (3.20)."""
        errors = []
        legends = deck.get("legends", [])
        ram_limit = {"red": 0, "green": 0, "blue": 0, "yellow": 0}

        for legend in legends:
            for color, value in legend.get("ram", {}).items():
                ram_limit[color] += value

        non_legend = self._non_legend_cards(deck)
        for card in non_legend:
            card_ram = card.get("ram", {})
            for color, value in card_ram.items():
                if value > ram_limit.get(color, 0):
                    errors.append(
                        f"'{card['name']}' has {value} {color} RAM but deck limit is {ram_limit[color]}"
                    )
        return errors

    def load_deck_text(self, text: str) -> dict:
        """Parse the textual deck format into structured data."""
        lines = [l.strip() for l in text.strip().split("\n")]
        deck = {"name": "", "legends": [], "units": [], "gears": [], "programs": []}
        current_section = None

        section_map = {
            "Legends": "legends",
            "Units": "units",
            "Gears": "gears",
            "Programs": "programs",
        }

        for line in lines:
            if not line:
                continue
            if line.startswith("#"):
                deck["name"] = line.lstrip("# ").strip()
                continue
            if line.startswith("//"):
                label = line.split("(")[0].strip("/ ")
                current_section = section_map.get(label)
                continue
            if not deck["name"] and current_section is None:
                deck["name"] = line
                continue
            parts = line.split()
            if parts and parts[0].isdigit() and current_section:
                count = int(parts[0])
                name = " ".join(parts[1:])
                deck[current_section].append({"name": name, "count": count})

        return deck