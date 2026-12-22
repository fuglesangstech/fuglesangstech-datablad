import subprocess,re,json,sys
ROWS=[(r'^Thickener( Type)?$','fortykker'),(r'^NLGI Grade$','nlgi'),(r'^Base (Oil|Fluid)( Type)?$','baseolje'),
 (r'^(Base Oil |Kinematic )?Viscosity (at|@) 40 ?°C','v40'),(r'^(Base Oil |Kinematic )?Viscosity (at|@) 100 ?°C','v100'),
 (r'^Viscosity Index','vi'),(r'^Pour Point','pour'),(r'^Flash Point','flash'),(r'^Dropping Point','drop'),
 (r'^(ISO|SAE|NLGI|ISO Viscosity|AGMA)( Viscosity)? Grade$','hdr'),(r'^Product( Identifier)?$','hdr')]
METH=re.compile(r'^(ASTM ?D[- ]?\d+\w*|Visual|ISO \d+(-\d+)?|DIN \d+|IP ?\d+|-|—|N/A|TEST METHOD|RESULT|cSt|mm2/s)$',re.I)
def parse(path):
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
        if 'TEST METHOD' in line.upper():
            hdr=('vik',(hdr[1] if hdr else [])+[v for v in vals]); continue
        for rx,key in ROWS:
            if re.match(rx,lab2,re.I) and vals:
                if key=='hdr': hdr=(lab2.split()[0],(hdr[1] if hdr and hdr[0]==lab2.split()[0] else [])+vals) if not (hdr and hdr[0]!='vik' and hdr[0]!=lab2.split()[0]) else hdr
                else: out.setdefault(key,[]).extend(vals)
                break
    return hdr,out,t
if __name__=='__main__':
    for f in sys.argv[1:]:
        h,o,_=parse(f); print(f.split('/')[-1]); print('  HDR',h); [print('  ',k,v) for k,v in o.items()]
