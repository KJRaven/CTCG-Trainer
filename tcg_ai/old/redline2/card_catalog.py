"""Authoritative snapshot lookup. Card text is data, never executable code."""
import json
import unicodedata
from pathlib import Path

def normalize(name):
    return unicodedata.normalize('NFKC', name).replace(' — ', ': ').replace('’', "'").casefold().strip()

class CardCatalog:
    def __init__(self, path=None):
        self.data = json.loads(Path(path or Path(__file__).with_name('cyberpunk_tcg_cards.json')).read_text(encoding='utf-8'))
        self.by_id = {c['id']: c for c in self.data['cards']}
        self.by_name = {}
        for card in self.by_id.values():
            for name in [card['name'], *card.get('aliases', [])]:
                key = normalize(name)
                if key in self.by_name and self.by_name[key]['id'] != card['id']:
                    raise ValueError('Ambiguous catalog alias: '+name)
                self.by_name[key] = card

    def lookup(self, name):
        try: return self.by_name[normalize(name)]
        except KeyError: raise ValueError('Unknown card: '+name) from None
