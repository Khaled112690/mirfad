#!/usr/bin/env python3
import json,re,sys
LAYER=r'(?:من\s+(?:كبار\s+)?(?:الطبقة\s+)?(?:الأولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة|الثامنة|التاسعة|العاشرة|الحادية عشرة|الثانية عشرة))'
def norm(t):
    t=re.sub(r'[\u064B-\u0652\u0670\u0640]','',str(t))
    for a,b in (('أ','ا'),('إ','ا'),('آ','ا'),('ى','ي'),('ة','ه'),('ؤ','و'),('ئ','ي')): t=t.replace(a,b)
    t=re.sub(r'[^\w\s]',' ',t)
    return re.sub(r'\s+',' ',t).strip()
def parse(body):
    c=body.split('::',1)[-1]
    tab=re.search(LAYER,c)
    rank=''; death=''
    if tab:
        rank=c[:tab.start()].strip(' ،.-')
        after=c[tab.end():]
        d=re.search(r'مات\s[^\[\]]{0,60}',after)
        if d: death=d.group(0).strip(' ،')
    else:
        d=re.search(r'مات\s[^\[\]]{0,60}',c)
        if d: death=d.group(0).strip(' ،')
        rank=re.sub(r'مات.*','',c).strip(' ،.-')[:60]
    rank=re.sub(r'\s+',' ',rank)
    if rank.startswith('و') and len(rank)>3: rank=rank[1:]
    return rank, (tab.group(0) if tab else ''), death
def main():
    log=sys.argv[1]
    mm=json.load(open('tarajim/taqrib.m.json',encoding='utf-8'))
    ent={}
    for n,c in enumerate(mm['ch']):
        for r in json.load(open(f'tarajim/chunks/taqrib.{n}.json',encoding='utf-8')):
            name=re.sub(r'^[\d٠-٩]+\s*-\s*','',str(r[1])).strip()
            ent.setdefault(norm(name),(r[0],name,str(r[3] or '')))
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
        e=ent.get(norm(x[24]))
        if not e: continue
        rank,tab,death=parse(e[2])
        changed=[]
        if 5 in need and rank: x[5]=rank; changed.append('رتبة')
        if 6 in need and tab: x[6]=tab; changed.append('طبقة')
        if 7 in need and death: x[7]=death; changed.append('وفاة')
        if not changed: continue
        note='تقريب التهذيب %s'%e[0]
        x[3]=(str(x[3])+' · ' if str(x[3]).strip() else '')+note+' (استكمال رتبة/طبقة/وفاة)'
        nc[i]=[x[24], x[7] or '', x[3], x[5] or '', '']
        filled.append({'row':i,'name':x[0],'fields':changed,'rank':x[5],'tab':x[6],'death':x[7]})
    new=json.dumps(d,ensure_ascii=False,separators=(', ',': '))
    open('index.html','w',encoding='utf-8').write(s[:m.start(2)]+new+s[m.end(2):])
    json.dump({'round':51,'date':'2027-01-02','source':'تقريب التهذيب (مطابقة اسم تامة)','count':len(filled),'rows':filled},open('review/'+log,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('filled',len(filled))
    for f in filled[:12]: print(' ',f['row'],'|',f['name'][:35],'|',f['fields'],'|',str(f['rank'])[:30],'|',str(f['tab'])[:20],'|',str(f['death'])[:20])
main()
