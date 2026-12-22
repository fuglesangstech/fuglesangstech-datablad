"""Bygger tekniske-data.json: tekniske data for Vickers, Royal Purple Industrial og BioMax, lest fra tabellene i produktdatabladene (PDS).
Kjør: python3 verktoy/tekniske-data/build.py  (krever pdftotext). Se gjennom utskriften før commit – tall skal aldri rettes for hånd uten å sjekke databladet."""
import json,re,sys,collections
import os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from parse import parse
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..')+'/'
TR={'aluminium complex':'Aluminiumkompleks','aluminum complex':'Aluminiumkompleks','pao synthetic':'Syntetisk (PAO)','pharmaceutical white oil':'Medisinsk hvitolje','inorganic':'Uorganisk','calcium sulfonate complex':'Kalsiumsulfonatkompleks','calcium sulphonate complex':'Kalsiumsulfonatkompleks','calcium sulfonate':'Kalsiumsulfonat','silica gel':'Silikagel','synthetic oil':'Syntetisk','synthetic':'Syntetisk','silicone oil':'Silikonolje','lithium complex':'Litiumkompleks','calcium complex':'Kalsiumkompleks'}
unk=collections.Counter()
def tr(v):
    k=v.lower().strip()
    if k in TR: return TR[k]
    unk[v]+=1; return v
def num(v): return re.sub(r'^(\d{1,3}),(\d{3})$',r'\1 \2',v).replace('.',',') if re.match(r'^\d{1,3},\d{3}$',v) else v.replace('.',',')
def temp(v):
    m=re.match(r'^\s*([<>]?)\s*([-−]?\d+)',v)
    if not m: return None
    return {'':'','>':'over ','<':'under '}[m.group(1)]+m.group(2).replace('-','−')+' °C'
def rows(cols,grease=False,alltid=False):
    if not cols: return []
    out=[]; grease=grease or any('nlgi' in c or 'fortykker' in c for _,c in cols)
    def emit(lab,vals):
        if any(v is None for v in vals): return
        par=[(l,v) for (l,_),v in zip(cols,vals) if not re.match(r'^(--|–|-|—)?$',v.replace(' mm²/s','').strip())]
        if not par: return
        if len(set(v for _,v in par))==1 and len(par)==len(cols) and not (alltid and cols[0][0]): out.append([lab,par[0][1]])
        else: out.append([lab,' · '.join(f'{l}: {v}' for l,v in par)])
    g=lambda k:[c.get(k) for _,c in cols]
    if all(g('fortykker')): emit('Fortykker',[tr(v) for v in g('fortykker')])
    if all(g('baseolje')): emit('Baseolje',[tr(v) for v in g('baseolje')])
    if all(g('nlgi')) and len(set(g('nlgi')))==1: emit('NLGI-klasse',[re.sub(r'^NLGI\s*','',v) for v in g('nlgi')])
    if all(g('v40')):
        v=[num(a)+(' / '+num(b) if (b and all(g('v100'))) else '')+' mm²/s' for a,b in zip(g('v40'),g('v100'))]
        emit(('Baseoljens viskositet' if grease else 'Viskositet')+(' 40 / 100 °C' if all(g('v100')) else ' ved 40 °C'),v)
    elif all(g('v100')): emit(('Baseoljens viskositet' if grease else 'Viskositet')+' ved 100 °C',[num(a)+' mm²/s' for a in g('v100')])
    if all(g('vi')): emit('Viskositetsindeks',g('vi'))
    if all(g('drop')): emit('Dryppunkt',[temp(v) for v in g('drop')])
    if all(g('flash')): emit('Flammepunkt',[temp(v) for v in g('flash')])
    if all(g('pour')): emit('Stivnepunkt',[temp(v) for v in g('pour')])
    return out
ISOVG={'10','15','22','32','46','68','100','150','220','320','460','680','1000','1500'}
def columns(hdr,o,single,fb=None):
    n=max((len(v) for v in o.values()),default=0)
    if n==0: return []
    if n==1: return [(single,{k:v[0] for k,v in o.items()})]
    if 'nlgi' in o and len(o['nlgi'])==n: labs=['NLGI '+re.sub(r'^NLGI\s*','',x) for x in o['nlgi']]
    elif hdr and len(hdr[1])==n: labs=[({'ISO':'ISO VG ','vik':'ISO VG ','SAE':'SAE ','NLGI':'NLGI ','AGMA':'AGMA '}.get(hdr[0],'')+x) for x in hdr[1]]
    elif 'v40' in o and len(o['v40'])==n and all(x in ISOVG for x in o['v40']): labs=['ISO VG '+x for x in o['v40']]
    elif fb and len(fb)==n: labs=fb
    else: return None
    return [(labs[i],{k:(v[i] if len(v)==n else v[0]) for k,v in o.items() if len(v) in (n,1)}) for i in range(n)]
res={'vik':{},'rpi':{},'biomax':{}}; prob=[]
V=json.load(open(R+'vickers/produkter.json'))['produkter']; fam=collections.OrderedDict()
for p in V:
    m=re.match(r'^(.*?)\s+(EP\s?\d+|\d+)$',p['navn']); k=m.group(1) if m else p['navn']
    fam.setdefault(k,[]).append((p,m.group(2) if m else ''))
for k,mem in fam.items():
    name=k if len(mem)>1 else mem[0][0]['navn']; cols=[]; seen=set()
    for p,suf in mem:
        for x in p.get('pds',[]):
            if x[2] in seen: continue
            seen.add(x[2]); h,o,_=parse(R+x[2]); fett=p.get('kategori')=='Fett'; c=columns(h,o,(('NLGI ' if fett and re.match(r'^\d+$',suf) else '')+suf) if len(mem)>1 else '')
            if c is None: prob.append((name,x[2],h,{a:len(b) for a,b in o.items()})); continue
            cols+=c
    r=rows(cols,any(p.get('kategori')=='Fett' for p,_ in mem),len(mem)>1 and len(cols)<len(mem))
    if r: res['vik'][name]=r
for p in json.load(open(R+'rpi/produkter.json'))['produkter']:
    x=p['pds'][0]; h,o,_=parse(R+x[2]); c=columns(h,o,'',[v.get('grad') or v['navn'] for v in p['varianter']])
    if c is None: prob.append((p['navn'],x[2],h,{a:len(b) for a,b in o.items()})); continue
    r=rows(c,p.get('kategori') in ('Industrifett','Fett'))
    if r: res[p.get('serie','rpi')][p['navn']]=r
ut={'oppdatert':__import__('datetime').date.today().isoformat(),'kilde':'Hentet fra produsentenes produktdatablad (PDS) i dette repoet med verktoy/tekniske-data/build.py. Nøkkel: leverandør → produktnavn slik det står på /produkter. Rader: [etikett, verdi].'}
ut.update(res)
json.dump(ut,open(R+'tekniske-data.json','w'),ensure_ascii=False,indent=1)
for s,d in res.items():
    for n,r in d.items():
        print(s,'|',n); [print('     ',a,'=',b[:150]) for a,b in r]
print('PROBLEM',*prob,sep='\n  '); print('UKJENT',unk)
print({s:len(d) for s,d in res.items()})
