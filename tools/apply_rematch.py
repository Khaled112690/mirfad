#!/usr/bin/env python3
# usage: apply_rematch.py logname file1.json [file2...]
import json,re,sys
def split_correct(s):
    s=(s or '').strip()
    m=re.search(r'https?://\S+',s)
    url=m.group(0) if m else ''
    name=re.sub(r'\(?\s*https?://\S+\s*\)?','',s).strip(' ()')
    return name,url
def main():
    logname=sys.argv[1]; files=sys.argv[2:]
    vs=[]
    for f in files: vs+=json.load(open(f,encoding='utf-8'))
    s=open('index.html',encoding='utf-8').read()
    m=re.search(r'(<script id="data" type="application/json">)(.*?)(</script>)',s,re.S)
    d=json.loads(m.group(2)); rij=d['rij']; nc=d['ncard']
    fixed=[];ok=[];unsure=[]
    for v in vs:
        i=v.get('row'); verd=v.get('verdict','')
        if not isinstance(i,int) or i>=len(rij): continue
        x=rij[i]
        if 'خطأ' in verd:
            name,url=split_correct(v.get('correct'))
            if not name: unsure.append((i,'no correct name')); continue
            old=x[24]
            src='المكتبة الشاملة (shamela.ws) — ترجمة الراوي: '+(url or '—')+' | تصحيح ربط (جولة ٤٩): الاسم المخزَّن سابقًا «'+str(old)+'» يخص شخصًا آخر. '+(v.get('evidence') or '')
            x[3]=src; x[24]=name; x[5]=''; x[6]=''; x[7]=''
            x[25]=1; x[35]='له ترجمة'; x[26]='تصحيح ربط — جولة ٤٩'
            nc[i]=[name,'',src,'','']
            fixed.append({'row':i,'was':old,'now':name,'src':url})
        elif 'صحيح' in verd:
            ok.append({'row':i,'name':x[24],'why':(v.get('evidence') or '')[:200]})
        else:
            unsure.append((i,(v.get('missing') or v.get('evidence') or '')[:120]))
    new=json.dumps(d,ensure_ascii=False,separators=(', ',': '))
    open('index.html','w',encoding='utf-8').write(s[:m.start(2)]+new+s[m.end(2):])
    json.dump({'round':49,'date':'2027-01-02','fixed':fixed,'confirmed':ok,'unresolved':unsure},open('review/'+logname,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('fixed',len(fixed),'confirmed',len(ok),'unresolved',len(unsure))
    for f in fixed: print('  ',f['row'],'|',str(f['was'])[:45],'→',f['now'][:55])
main()
