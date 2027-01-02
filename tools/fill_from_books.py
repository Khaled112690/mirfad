#!/usr/bin/env python3
import json,re,sys
LAYER=r'(?:من\s+(?:كبار|صغار|أوسط|مخضرمي\s+)?(?:الطبقة\s+)?(?:الأولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة|الثامنة|التاسعة|العاشرة|الحادية عشرة|الثانية عشرة))'
BAD=re.compile(r'عن|حدث|روى|سمع|قال|\[|\]|::')
def norm(t):
    t=re.sub(r'[\u064B-\u0652\u0670\u0640]','',str(t))
    for a,b in (('أ','ا'),('إ','ا'),('آ','ا'),('ى','ي'),('ة','ه'),('ؤ','و'),('ئ','ي')): t=t.replace(a,b)
    t=re.sub(r'[^\w\s]',' ',t)
    return re.sub(r'\s+',' ',t).strip()
def build(slug):
    mm=json.load(open(f'tarajim/{slug}.m.json',encoding='utf-8')); idx={}
    for n,c in enumerate(mm['ch']):
        for r in json.load(open(f'tarajim/chunks/{slug}.{n}.json',encoding='utf-8')):
            name=re.sub(r'^[\d٠-٩]+\s*-\s*','',str(r[1])).strip()
            idx.setdefault(norm(name),(r[0],name,str(r[3] or '')))
    return idx
def strip_t(t):
    return re.sub(r'[\u064B-\u0652\u0670\u0640]','',str(t))
def taqrib_fields(body):
    c=strip_t(body.split('::',1)[-1]); rank=''; tab=''
    t=re.search(LAYER,c)
    if t:
        rank=c[:t.start()].strip(' ،.-'); tab=t.group(0)
    else:
        rank=re.sub(r'مات.*','',c).strip(' ،.-')[:40]
    rank=re.sub(r'\s+',' ',rank)
    if rank.startswith('و') and len(rank)>3: rank=rank[1:]
    if BAD.search(rank) or len(rank)>45: rank=''
    return rank,tab
def death_of(body):
    d=re.search(r'مات\s[^\[\]。]{0,55}',strip_t(body))
    if not d: return ''
    x=re.sub(r'\s+',' ',d.group(0)).strip(' ،')
    if BAD.search(x.replace('مات','')) or len(x)>60: return ''
    return x
def main():
    log=sys.argv[1]
    TQ=build('taqrib'); KS=build('kashif')
    s=open('index.html',encoding='utf-8').read()
    m=re.search(r'(<script id="data" type="application/json">)(.*?)(</script>)',s,re.S)
    d=json.loads(m.group(2)); rij=d['rij']; nc=d['ncard']
    def shown(x):
        g=lambda j:(x[j] if j<len(x) else '')
        if 'محجوز' in str(g(20)) or 'مدمج' in str(g(20)): return False
        if 'نص سند' in str(g(27)) or 'مركّب' in str(g(27)): return False
        if str(g(35))=='مبهم': return False
        return True
    filled=[]
    for i,x in enumerate(rij):
        if not shown(x) or not x[25]: continue
        need=[k for k,f in ((5,x[5]),(6,x[6]),(7,x[7])) if not str(f).strip()]
        if not need: continue
        key=norm(x[24]); got={}; refs=[]
        e=TQ.get(key)
        if e:
            rank,tab=taqrib_fields(e[2])
            if 5 in need and rank: got[5]=rank; refs.append('تقريب التهذيب %s'%e[0])
            if 6 in need and tab: got[6]=tab; refs.append('تقريب التهذيب %s'%e[0])
            if 7 in need:
                dd=death_of(e[2])
                if dd: got[7]=dd; refs.append('تقريب التهذيب %s'%e[0])
        if 7 in need and 7 not in got:
            k2=KS.get(key)
            if k2:
                dd=death_of(k2[2])
                if dd: got[7]=dd; refs.append('الكاشف %s'%k2[0])
        if not got: continue
        for k,v in got.items(): x[k]=v
        note=' · '.join(dict.fromkeys(refs))
        x[3]=(str(x[3])+' · ' if str(x[3]).strip() else '')+note+' (استكمال)'
        nc[i]=[x[24], x[7] or '', x[3], x[5] or '', '']
        filled.append({'row':i,'name':x[0],'fields':sorted(got.keys()),'rank':x[5],'tab':x[6],'death':x[7],'ref':note})
    new=json.dumps(d,ensure_ascii=False,separators=(', ',': '))
    open('index.html','w',encoding='utf-8').write(s[:m.start(2)]+new+s[m.end(2):])
    json.dump({'round':51,'date':'2027-01-02','count':len(filled),'rows':filled},open('review/'+log,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('filled',len(filled))
    for f in filled[:12]: print(' ',f['row'],'|',f['name'][:28],'|',f['fields'],'|',str(f['rank'])[:26],'|',str(f['tab'])[:16],'|',str(f['death'])[:24])
main()
