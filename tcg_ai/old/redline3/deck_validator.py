"""Standard snapshot deck validation; simulation support is a separate check."""
from collections import Counter
from card_catalog import CardCatalog

class DeckValidator:
    def __init__(self, catalog=None):
        self.catalog = catalog or CardCatalog()

    def validate(self, deck):
        errors, warnings = [], []
        resolved = {k: [] for k in ('legends', 'units', 'gears', 'programs')}
        for section, entries in resolved.items():
            for entry in deck.get(section, []):
                count = entry.get('count', 1)
                if type(count) is not int or count < 1:
                    errors.append('Counts must be positive integers'); continue
                try: card = self.catalog.lookup(entry['name'])
                except (ValueError, KeyError) as exc:
                    errors.append(str(exc)); continue
                if card['type'].lower()+'s' != section:
                    errors.append(card['name']+': wrong deck section')
                if card.get('legality', {}).get('standard') != 'legal':
                    errors.append(card['name']+': not Standard legal in snapshot')
                if not card.get('eligible_for_standard_simulation'):
                    errors.append(card['name']+': incomplete or ineligible card data')
                entries.extend([card]*count)
        legends = resolved['legends']
        main = sum((resolved[k] for k in ('units','gears','programs')), [])
        if len(legends) != 3: errors.append('Exactly 3 Legends required')
        if len({c['base_name'] for c in legends}) != len(legends):
            errors.append('Legend base names must be distinct, regardless of subtitle')
        if not 40 <= len(main) <= 50: errors.append('Main deck must contain 40–50 cards')
        for name, count in Counter(c['name'] for c in main).items():
            if count > 3: errors.append(name+': exceeds 3 copies')
        limits = Counter()
        for c in legends:
            if type(c.get('ram')) is not int: errors.append(c['name']+': missing RAM')
            else: limits[c['color']] += c['ram']
        for c in {c['id']: c for c in main}.values():
            if type(c.get('ram')) is not int: errors.append(c['name']+': missing RAM')
            elif c['ram'] > limits[c['color']]: errors.append(c['name']+': exceeds '+c['color']+' RAM limit')
        warnings.append('Legality uses catalog snapshot '+self.catalog.data['snapshot_date']+'; does not certify effect implementation or later format changes.')
        return not errors, errors, warnings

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