#!/usr/bin/env python3
# usage: apply_verdicts.py logname file1.json [file2.json ...]
import json,re,sys
LAYER=re.compile(r'(الأولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة|الثامنة|التاسعة|العاشرة|الحادية عشرة|الثانية عشرة)')
def main():
    logname=sys.argv[1]; files=sys.argv[2:]
    vs=[]
    for f in files: vs+=json.load(open(f,encoding='utf-8'))
    s=open('index.html',encoding='utf-8').read()
    m=re.search(r'(<script id="data" type="application/json">)(.*?)(</script>)',s,re.S)
    d=json.loads(m.group(2)); rij=d['rij']; nc=d['ncard']
    applied=[];skipped=[]
    for v in vs:
        if v.get('verdict')!='مؤكد': continue
        i=v.get('row')
        if not isinstance(i,int) or i>=len(rij): skipped.append((i,'bad row')); continue
        x=rij[i]
        if x[25]: skipped.append((i,'already')); continue
        ident=(v.get('identified') or '').strip()
        if not ident: skipped.append((i,'no name')); continue
        ev=(v.get('evidence') or '').strip()
        if len(ev)<25: skipped.append((i,'thin evidence')); continue
        rank=(v.get('rank') or '').strip(); death=(v.get('death') or '').strip()
        if ident==x[0] and not rank and not death and not (v.get('source') or '').strip(): skipped.append((i,'no gain')); continue
        tab=(v.get('tabaqa') or '').strip()
        if tab and LAYER.search(tab) and not tab.startswith('من '): tab='من '+tab
        src='المكتبة الشاملة (shamela.ws) — ترجمة الراوي: '+(v.get('source') or '').strip()+' | '+ev
        before=x[0]
        x[3]=src
        if rank: x[5]=rank
        if tab: x[6]=tab
        if death: x[7]=death
        x[24]=ident; x[25]=1; x[35]='له ترجمة'
        x[26]='مطابقة اسم صريحة مع قرينة الإسناد — جولة ٤٦'
        nc[i]=[ident, x[7] or '', src, x[5] or '', '']
        applied.append({'row':i,'before':before,'after':ident,'rank':x[5],'tab':x[6],'death':x[7],'src':(v.get('source') or '')[:100]})
    new=json.dumps(d,ensure_ascii=False,separators=(', ',': '))
    open('index.html','w',encoding='utf-8').write(s[:m.start(2)]+new+s[m.end(2):])
    disp=notar=0
    for x in rij:
        g=lambda j:(x[j] if j<len(x) else '')
        if 'محجوز' in str(g(20)) or 'مدمج' in str(g(20)): continue
        if 'نص سند' in str(g(27)) or 'مركّب' in str(g(27)): continue
        if str(g(35))=='مبهم': continue
        disp+=1
        if not x[25]: notar+=1
    json.dump(applied,open('review/'+logname,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('applied',len(applied),'skipped',skipped,'| displayed',disp,'notar',notar)
    for a in applied: print(' ',a['row'],'|',a['before'],'→',a['after'][:55],'|',a['rank'][:22],'|',a['death'][:16])
main()
