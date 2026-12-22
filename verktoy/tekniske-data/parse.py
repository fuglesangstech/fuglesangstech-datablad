import subprocess,re,json,sys
ROWS=[(r'^Thickener( Type)?$','fortykker'),(r'^NLGI Grade$','nlgi'),(r'^Base (Oil|Fluid)( Type)?$','baseolje'),
 (r'^(Base Oil |Kinematic )?Viscosity (at|@) 40 ?°C','v40'),(r'^(Base Oil |Kinematic )?Viscosity (at|@) 100 ?°C','v100'),
 (r'^Viscosity Index','vi'),(r'^Pour Point','pour'),(r'^Flash Point','flash'),(r'^Dropping Point','drop'),
 (r'^(ISO|SAE|ISO Viscosity)( Viscosity)? Grade$','hdr'),(r'^ISO VG / SAE Grade$','isosae'),(r'^Product( Identifier)?$','hdr')]
METH=re.compile(r'^(ASTM ?D[- ]?\d+\w*|Visual|ISO \d+(-\d+)?|DIN \d+|IP ?\d+|-|—|N/A|TEST METHOD|RESULT|cSt|mm2/s)$',re.I)
def parse(path,numhdr=False):
    t=subprocess.run(['pdftotext','-layout',path,'-'],capture_output=True,text=True).stdout
    out={}; hdr=None
    for line in t.split('\n'):
        if not line.strip(): continue
        cells=[c.strip() for c in re.split(r'\s{2,}',line.strip()) if c.strip()]
        if not cells: continue
        lab=cells[0]; vals=cells[1:]
        # RPI: metode står i etiketten
        lab2=re.sub(r',?\s*(cSt,?\s*)?ASTM ?D[- ]?\d+\w*.*$','',lab).strip().rstrip(',')
        lab2=re.sub(r'\s*°C \(°F\)|\s*\(°C\)|\s*\(cSt\)|\s*cSt$','',lab2).strip().rstrip(',')
        vals=[v for v in vals if not METH.match(v)]
        if numhdr and len(cells)>=1 and all(re.match(r'^\d{3,4}[A-Z]?$',x) for x in cells) and len(line)-len(line.lstrip())>12 and not (hdr and hdr[0]!='num' and hdr[1]):
            hdr=('num',(hdr[1] if hdr and hdr[0]=='num' and not out else [])+cells) if not (hdr and hdr[0]=='num' and out) else hdr; continue
        if 'TEST METHOD' in line.upper():
            hdr=('vik',(hdr[1] if hdr else [])+[v for v in vals]); continue
        for rx,key in ROWS:
            if re.match(rx,lab2,re.I) and vals:
                if key=='hdr' and hdr and hdr[0]=='num': pass
                elif key=='hdr': hdr=(lab2.split()[0],(hdr[1] if hdr and hdr[0]==lab2.split()[0] else [])+vals) if not (hdr and hdr[0]!='vik' and hdr[0]!=lab2.split()[0]) else hdr
                else: out.setdefault(key,[]).extend(vals)
                break
    return hdr,out,t

def parse_le(path):
    """LE-produktblad: én tabelldel per rad med produktnumre; innen en del gjelder første forekomst av hver rad.
    Noen blad bryter raden over flere linjer (etikett – verdier – ASTM-metode); verdilinjen kobles da til etiketten over."""
    t=subprocess.run(['pdftotext','-layout',path,'-'],capture_output=True,text=True).stdout
    segs=[[None,{}]]; vent=[]
    NR=r'^\d{3,4}[A-Z]?(/\d{3,4})?\*?$'
    for line in t.split('\n'):
        if not line.strip(): continue
        cells=[c.strip() for c in re.split(r'\s{2,}',line.strip()) if c.strip()]
        if vent and all(re.match(r'^[<>≥≤]?\s*[-−]?[\d.,]+( ?\([^)]*\))?$|^[-–—]+$',c) for c in cells):
            k=vent.pop(0)   # etiketter uten verdi på linjen får verdilinjene under, i samme rekkefølge
            if k not in segs[-1][1]: segs[-1][1][k]=cells
            continue
        if cells and all(re.match(NR,x) for x in cells) and len(line)-len(line.lstrip())>12:
            segs.append([cells,{}]); vent=[]; continue
        if len(cells)>=2 and re.match(r'^(Performance Requirements|Typical (Properties|Characteristics)|Properties|Product)$',cells[0],re.I) and all(re.match(NR,x) for x in cells[1:]):
            segs.append([cells[1:],{}]); vent=[]; continue
        lab=cells[0]; vals=[v for v in cells[1:] if not METH.match(v)]
        lab2=re.sub(r',?\s*(cSt,?\s*)?ASTM ?D[- ]?\d+\w*.*$','',lab).strip().rstrip(',')
        lab2=re.sub(r'\s*°C \(°F\)|\s*\(°C\)|\s*\(cSt\)|,?\s*cSt$','',lab2).strip().rstrip(',')
        hit=None
        for rx,key in ROWS:
            if re.match(rx,lab2,re.I): hit=key; break
        if hit in (None,'hdr','isosae'):
            if not re.match(r'^ASTM',lab): vent=[]
            continue
        if vals:
            if hit not in segs[-1][1]: segs[-1][1][hit]=vals
            vent=[]
        else: vent.append(hit)
    return [x for x in segs if x[1]]
if __name__=='__main__':
    for f in sys.argv[1:]:
        h,o,_=parse(f); print(f.split('/')[-1]); print('  HDR',h); [print('  ',k,v) for k,v in o.items()]
