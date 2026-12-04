"""Strict text imports, snapshot Standard legality and executable coverage."""
from collections import Counter
import re
from card_catalog import CardCatalog
from coverage import SUPPORTED
SECTIONS=('legends','units','gears','programs')
class DeckError(ValueError): pass

def parse(text):
    if not isinstance(text,str) or len(text)>100000:raise DeckError('Deck text missing or too large')
    d={'name':'Imported deck',**{s:[] for s in SECTIONS}};section=None;errors=[]
    for num,line in enumerate(text.splitlines(),1):
        line=line.strip()
        if not line:continue
        if line.startswith('#'):d['name']=line.lstrip('# ').strip() or 'Imported deck';continue
        if line.startswith('//'):
            label=line[2:].split('(')[0].strip().lower();section=label if label in SECTIONS else None
            if section is None:errors.append(f'Line {num}: unknown section {label}')
            continue
        m=re.fullmatch(r'(\d+)\s+(.+)',line)
        if not m or section is None:errors.append(f'Line {num}: expected a count and name inside a section');continue
        d[section].append({'name':m[2].strip(),'count':int(m[1])})
    if errors:raise DeckError('; '.join(errors))
    return d

def validate(d, require_supported=True):
    cat=CardCatalog();errors=[];resolved={s:[] for s in SECTIONS}
    if not isinstance(d,dict):return {'legal':False,'ready':False,'errors':['Deck must be an object'],'unsupported':[]}
    for s in SECTIONS:
        if not isinstance(d.get(s,[]),list):errors.append(s+' must be a list');continue
        for entry in d.get(s,[]):
            if not isinstance(entry,dict) or type(entry.get('count')) is not int or not 1<=entry['count']<=50:errors.append('Counts must be integers from 1 to 50');continue
            try:c=cat.lookup(entry['name'])
            except (KeyError,ValueError,TypeError) as e:errors.append(str(e));continue
            if c['type'].lower()+'s'!=s:errors.append(c['name']+': wrong section')
            if c.get('legality',{}).get('standard')!='legal' or not c.get('eligible_for_standard_simulation'):errors.append(c['name']+': not playable Standard data in snapshot')
            resolved[s].extend([c]*entry['count'])
    ls=resolved['legends'];main=sum((resolved[s] for s in SECTIONS[1:]),[])
    if len(ls)!=3:errors.append('Exactly three Legends required')
    if len({c['base_name'].casefold() for c in ls})!=len(ls):errors.append('Legend base names must differ, even with different subtitles')
    if not 40<=len(main)<=50:errors.append('Main deck must contain 40–50 cards')
    for name,n in Counter(c['id'] for c in main).items():
        if n>3:errors.append(cat.by_id[name]['name']+': more than three copies')
    ram=Counter()
    for c in ls:
        if type(c.get('ram')) is not int:errors.append(c['name']+': missing RAM')
        else:ram[c['color']]+=c['ram']
    for c in {c['id']:c for c in main}.values():
        if type(c.get('ram')) is not int or c['ram']>ram[c['color']]:errors.append(c['name']+': exceeds '+c['color']+' RAM')
    unsupported=sorted({c['name'] for c in ls+main if c['id'] not in SUPPORTED})
    return {'legal':not errors,'ready':not errors and not unsupported,'errors':errors,'unsupported':unsupported,'ram':dict(ram),'main_count':len(main),'snapshot':cat.data['snapshot_date']}

def require(d):
    r=validate(d)
    if not r['ready']:raise DeckError('; '.join(r['errors']+(['Unsupported card effects: '+', '.join(r['unsupported'])] if r['unsupported'] else [])))
    return r

def render(d):
    return '# '+d.get('name','Deck')+'\n\n'+'\n\n'.join('// '+s.title()+'\n'+'\n'.join(f"{e['count']} {e['name']}" for e in d.get(s,[])) for s in SECTIONS)+'\n'

def canonical(d):
    cat=CardCatalog();out={'name':d.get('name','Deck')}
    for s in SECTIONS:
        counts=Counter()
        for e in d.get(s,[]):counts[cat.lookup(e['name'])['name']]+=e['count']
        out[s]=[{'name':n,'count':c} for n,c in sorted(counts.items()) if c]
    return out
