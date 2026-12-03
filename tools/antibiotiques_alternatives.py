# -*- coding: utf-8 -*-
"""Antibiotiques — première intention cochée, alternatives visibles (allergie aux pénicillines, allergie grave, grossesse, allergie notée).
Demande du médecin (03/12/2026) : « l'antibiotique de première intention coché, puis une autre en cas d'allergie à la pénicilline, puis une
troisième puis une quatrième ; toujours en fonction de si je coche enceinte ou si je coche allergie ou si je note une allergie ».
Appliqué à index.html (branche ia) : git checkout -- index.html ; python tools/antibiotiques_alternatives.py
1. Détection et règles : antibiotiques par voie générale complétés (céfalexine KEFORAL, lymécycline), pénicillines (SELEXID, ORACILLINE,
   EXTENCILLINE), céphalosporines (KEFORAL, ALFATIL), fluoroquinolones en DCI (grossesse, allaitement, âge), âge minimal des gélules de
   clindamycine, des comprimés de céfalexine et de la lymécycline ; l'âge minimal d'un gabarit {agemin} compte comme contre-indication
   (la bascule ne retient plus un comprimé « à partir de 6 ans » chez un enfant de 3 ans) ; règles grossesse au libellé du CRAT (2024-2025 :
   doxycycline, lymécycline, cotrimoxazole, nitrofurantoïne, métronidazole, fluoroquinolones, acide fusidique) ; gabarit {mgpk} avec unité
   (gélules), gabarit {mg:…|0} sans nombre de comprimés (injectable) ; gabarit {agelt} imbriqué résolu avant la dose au poids.
2. Bascule automatique : antibiotique contre-indiqué touché dans un groupe sans choix explicite → premier membre adapté sélectionné, message,
   second toucher pour l'imposer (vue complète et Express) ; note « écarté → sélectionné » affichée dans l'Express.
3. Alternatives cachées (« alt », visibles seulement si la case allergie était cochée) transformées en membres visibles du groupe.
4. Groupes complétés avec des lignes déjà validées du catalogue (même indication, même âge) ou des posologies vérifiées sur leur source
   (HAS 2019-2025, GPIP 2023, SFMU 2017, SPILF 2026, DGS 2018-2025, ABM 2022, RCP) ; présentations inexistantes corrigées (SELEXID 400 mg,
   DALACINE suspension buvable). Chaque fiche touchée reçoit une ligne de mémo datée quand elle a une feuille mémo."""
import io, re, sys, json
sys.stdout.reconfigure(encoding="utf-8")
ROOT=__file__.replace("\\","/").rsplit("/tools/",1)[0]
P=ROOT+"/index.html"
s=io.open(P,encoding="utf-8",newline="").read()
N=0
EOL=chr(13)+chr(10) if chr(13)+chr(10) in s else chr(10)
def nl(x): return x.replace(chr(13)+chr(10),chr(10)).replace(chr(10),EOL)
def rep(a,b,lab,n=1):
    global s,N
    a=nl(a); b=nl(b)
    c=s.count(a); assert c==n,(lab,"occurrences",c,"attendu",n); s=s.replace(a,b); N+=1; print("ok ",lab)
def pack_span(name):
    idx=[m.start() for m in re.finditer(re.escape('{n:"'+name+'"'),s)]
    assert idx,("pack introuvable",name)
    i=idx[-1]; j=s.find('{n:"',i+5); k=s.find(EOL+"];",i)
    if j<0 or (0<=k<j): j=k
    return i,j
def obj_end(pos):
    i=pos; instr=False; e=False
    while i<len(s):
        ch=s[i]
        if instr:
            if e: e=False
            elif ch=="\\": e=True
            elif ch=='"': instr=False
        else:
            if ch=='"': instr=True
            elif ch=='}': return i
        i+=1
    raise AssertionError("fin d'objet introuvable")
def J(t): return json.dumps(t,ensure_ascii=False)
def line(t,**k):
    o='{t:'+J(t)
    for a,b in k.items(): o+=","+a+":"+(J(b) if isinstance(b,str) else ("true" if b is True else str(b)))
    return o+"}"
def add_after(name,anchor,new_js,lab):
    """insère new_js (objets JS séparés par des virgules) après l'objet ligne contenant anchor, dans la dernière définition du pack."""
    global s,N
    i,j=pack_span(name); seg=s[i:j]; c=seg.count(anchor); assert c==1,(lab,"ancre",c)
    p=i+seg.find(anchor); e=obj_end(p); assert s[e+1] in ",]",(lab,"après l'objet :",s[e:e+20])
    s=s[:e+1]+","+new_js+s[e+1:]; N+=1; print("ok ",lab)
def rep_in_pack(name,a,b,lab,n=1):
    global s,N
    i,j=pack_span(name); seg=s[i:j]; c=seg.count(a); assert c==n,(lab,"occurrences",c,"attendu",n)
    s=s[:i]+seg.replace(a,b)+s[j:]; N+=1; print("ok ",lab)
def memo_add(name,text):
    """ajoute une ligne en tête de la feuille mémo du pack (rien si la fiche n'a pas de mémo : la source est alors dans la note de la ligne)."""
    global s,N
    i,j=pack_span(name); seg=s[i:j]; k=seg.find('{k:"memo",l:[')
    if k<0: print("—  "+name+" : pas de feuille mémo (source dans la note de la ligne)"); return
    p=i+k+len('{k:"memo",l:['); s=s[:p]+J(text)+","+s[p:]; N+=1; print("ok ",name+" : mémo")

# ───────── 1. détection et règles ─────────
rep(' [/\\bZYVOXID\\b|\\bLIN[ÉE]ZOLIDE\\b/i,"linézolide"]];',
    ' [/\\bZYVOXID\\b|\\bLIN[ÉE]ZOLIDE\\b/i,"linézolide"],\n [/\\bKEFORAL\\b|\\bC[ÉE]FALEXINE\\b/i,"céfalexine"],\n [/\\bTETRALYSAL\\b|\\bLYM[ÉE]CYCLINE\\b/i,"lymécycline"]];',
    "ATB_SYS : céfalexine (KEFORAL), lymécycline")
rep('const PENI_RE=/AMOXICILLINE|CLAMOXYL|AUGMENTIN|PIVMÉCILLINAM|ORBÉNINE|OXACILLINE/i;',
    'const PENI_RE=/AMOXICILLINE|CLAMOXYL|AUGMENTIN|PIVM[ÉE]CILLINAM|SELEXID|ORB[ÉE]NINE|CLOXACILLINE|OXACILLINE|BRISTOPEN|ORACILLINE|P[ÉE]NICILLINE V\\b|EXTENCILLINE|BENZATHINE/i; /* 03/12/2026 : pivmécillinam (SELEXID), pénicilline V, benzathine benzylpénicilline */',
    "PENI_RE : SELEXID, ORACILLINE, EXTENCILLINE")
rep('re:/AMOXICILLINE|CLAMOXYL|AUGMENTIN|ORACILLINE|PÉNICILLINE|PENICILLINE|OXACILLINE|BRISTOPEN|ORBÉNINE|PIPÉRACILLINE|amoxicilline/i,note:"allergie aux pénicillines"}',
    're:/AMOXICILLINE|CLAMOXYL|AUGMENTIN|ORACILLINE|PÉNICILLINE|PENICILLINE|OXACILLINE|BRISTOPEN|ORBÉNINE|CLOXACILLINE|PIPÉRACILLINE|SELEXID|PIVM[ÉE]CILLINAM|EXTENCILLINE|BENZATHINE|amoxicilline/i,note:"allergie aux pénicillines"}',
    "ALLERGY_RULES pénicillines : SELEXID, EXTENCILLINE, cloxacilline")
rep('re:/ORELOX|CEFPODOXIME|CÉFPODOXIME|OROKEN|CÉFIXIME|CEFIXIME|ZINNAT|CÉFUROXIME|CEFUROXIME|ROCÉPHINE|CEFTRIAXONE|CÉFADROXIL|CEFADROXIL|céphalosporine|CEFAZOLINE/i,note:"allergie aux céphalosporines"}',
    're:/ORELOX|CEFPODOXIME|CÉFPODOXIME|OROKEN|CÉFIXIME|CEFIXIME|ZINNAT|CÉFUROXIME|CEFUROXIME|ROCÉPHINE|CEFTRIAXONE|CÉFADROXIL|CEFADROXIL|KEFORAL|C[ÉE]FALEXINE|ALFATIL|C[ÉE]FACLOR|céphalosporine|CEFAZOLINE/i,note:"allergie aux céphalosporines"}',
    "ALLERGY_RULES céphalosporines : KEFORAL, ALFATIL")
rep('re:/CIFLOX|OFLOCET|TAVANIC|LÉVOFLOX|LEVOFLOX|CIPROFLOX|OFLOX|NORFLOX|MOXIFLOX|IZILOX/i,note:"allergie aux quinolones"}',
    're:/CIFLOX|OFLOCET|MONOFLOCET|TAVANIC|NOROXINE|LÉVOFLOX|LEVOFLOX|CIPROFLOX|OFLOX|NORFLOX|MOXIFLOX|IZILOX/i,note:"allergie aux quinolones"}',
    "ALLERGY_RULES quinolones : MONOFLOCET, NOROXINE")
FQ_OLD='/CIFLOX|OFLOCET|TAVANIC/i'
FQ_NEW='/CIFLOX|OFLOCET|MONOFLOCET|TAVANIC|NOROXINE|IZILOX|CIPROFLOXACINE|OFLOXACINE|L[ÉE]VOFLOXACINE|NORFLOXACINE|MOXIFLOXACINE/i'
rep('['+FQ_OLD+',"fluoroquinolone : à éviter"]','['+FQ_NEW+',"fluoroquinolone : à éviter"]',"PREG_RULES et LACT_RULES : fluoroquinolones en DCI",n=2)
rep(' ['+FQ_OLD+',15,"fluoroquinolone déconseillée avant 15 ans"],',
    ' ['+FQ_NEW+',15,"fluoroquinolone déconseillée avant 15 ans"],\n [/TETRALYSAL|LYM[ÉE]CYCLINE/i,8,"lymécycline (cycline) contre-indiquée avant 8 ans"],\n [/DALACINE|CLINDAMYCINE/i,6,"clindamycine en gélule : contre-indiquée avant 6 ans (RCP, fausse route)"],\n [/KEFORAL (?:500 mg|1 g)|C[ÉE]FALEXINE (?:500 mg|1 g)/i,6,"céfalexine en comprimé : pas avant 6 ans (RCP)"],',
    "AGE_RULES : fluoroquinolones en DCI, lymécycline, clindamycine et céfalexine en gélule ou comprimé")
# grossesse : libellés du CRAT (lecrat.fr, 2024-2025). Un libellé contenant « préférer », « éviter », « déconseillé » ou « contre-indiqué » écarte la
# ligne (bascule de groupe) ; les autres s'affichent seulement. Convention du médecin : le CRAT est la source unique, la divergence est affichée,
# il décide à chaque fois (second toucher = choix imposé).
rep('[/DOXYCYCLINE/i,"doxycycline : contre-indiquée (2e et 3e trimestres)"],['+FQ_NEW+',"fluoroquinolone : à éviter"],[/STROMECTOL/i,"ivermectine : préférer TOPISCAB"]',
    '[/DOXYCYCLINE|TOLEXINE|VIBRAMYCINE/i,"doxycycline : au-delà du 1er trimestre, préférer si possible un autre antibiotique (coloration des dents de lait), envisageable si réel avantage (CRAT 2024) ; érythème migrant : la HAS 2025 la garde en 1re intention chez la femme enceinte"],'
    '[/TETRALYSAL|LYM[ÉE]CYCLINE/i,"lymécycline : acné, éviter de l\'instaurer au 1er trimestre, préférer un autre antibiotique ensuite (CRAT 2024)"],'
    '['+FQ_NEW+',"fluoroquinolone : éviter si une alternative existe (HAS : pas dans l\'infection urinaire de la femme enceinte) ; ciprofloxacine possible selon le CRAT 2024"],'
    '[/FURADANTINE|NITROFURANTO[ÏI]NE/i,"nitrofurantoïne : préférer fosfomycine ou pivmécillinam ; réservée au résultat de l\'antibiogramme, une fois les autres options écartées (CRAT 2025)"],'
    '[/FUCIDINE 250 mg|ACIDE FUSIDIQUE 250 mg/i,"acide fusidique oral : préférer un anti-staphylococcique mieux connu ; envisageable sans alternative (CRAT 2026)"],'
    '[/STROMECTOL/i,"ivermectine : préférer TOPISCAB"]',
    "PREG_RULES : doxycycline, lymécycline, fluoroquinolones, nitrofurantoïne, acide fusidique (CRAT)")
rep('[/BACTRIM/i,"cotrimoxazole : éviter au 1er trimestre (acide folique) et au 3e"]',
    '[/BACTRIM|COTRIMOXAZOLE/i,"cotrimoxazole : avant 10 SA, préférer un autre antibiotique (acide folique 5 mg par jour si aucune alternative) ; possible ensuite (CRAT 2025)"]',
    "PREG_RULES : cotrimoxazole (CRAT 2025)")
rep('[/FLAGYL|SECNOL/i,"métronidazole : possible, éviter la dose unique de 2 g"]',
    '[/FLAGYL|M[ÉE]TRONIDAZOLE/i,"métronidazole : possible quel que soit le terme (CRAT 2024)"],[/SECNOL|SECNIDAZOLE/i,"secnidazole : pas de fiche CRAT, préférer le métronidazole (possible quel que soit le terme, CRAT 2024)"]',
    "PREG_RULES : métronidazole possible (CRAT 2024), secnidazole à part")
# âge minimal d'un gabarit {agemin:ans|nom} : contre-indication « âge » pour la bascule de groupe
rep('  AGE_RULES.forEach(([x,min,lab])=>{ if(min===null||!x.test(t)) return; if(a&&a.m<Math.round(min*12)) r.push("âge"); });\n  if(state.allergie&&PENI_RE.test(t)) r.push("allergie aux pénicillines");',
    '  AGE_RULES.forEach(([x,min,lab])=>{ if(min===null||!x.test(t)) return; if(a&&a.m<Math.round(min*12)) r.push("âge"); });\n  try{const am=/\\{agemin:([\\d.]+)\\|/.exec(String(t));if(am&&a&&a.m<Math.round(+am[1]*12))r.push("âge");}catch(e){} /* 03/12/2026 : « à partir de 6 ans » du gabarit compte comme contre-indication (bascule de groupe) */\n  if(state.allergie&&PENI_RE.test(t)) r.push("allergie aux pénicillines");',
    "lineCI : gabarit {agemin} = contre-indication d'âge")
# gabarit {mgpk:x|max|pas|unité} : unité facultative (gélule) ; gabarit {mg:x|max|pas|0} : dose en mg seule (injectable)
rep('.replace(/\\{mgpk:([\\d.]+)\\|([\\d.]+)\\|([\\d.]+)\\}/g,(m,x,mx,st)=>{const cpOf=mg=>{const c=mg/+st;return fmt(c)+" comprimé"+(c>1?"s":"");};',
    '.replace(/\\{mgpk:([\\d.]+)\\|([\\d.]+)\\|([\\d.]+)(?:\\|([^}|]+))?\\}/g,(m,x,mx,st,u)=>{const cpOf=mg=>{const c=mg/+st;return fmt(c)+" "+(u||"comprimé")+(c>1?"s":"");};',
    "gabarit {mgpk} : unité facultative (gélules)")
rep('const cp=+(mg/(cpmg?+cpmg:(+st===125?250:20))).toFixed(3);return fmt(mg)+" mg ("+fmt(cp)+" comprimé"+(cp>1?"s":"")+")";})',
    'if(cpmg==="0")return fmt(mg)+" mg";const cp=+(mg/(cpmg?+cpmg:(+st===125?250:20))).toFixed(3);return fmt(mg)+" mg ("+fmt(cp)+" comprimé"+(cp>1?"s":"")+")";}) /* 03/12/2026 : 4e paramètre 0 = dose en mg seule (injectable) */',
    "gabarit {mg} : dose en mg seule si 4e paramètre 0")

# ───────── 1b. gabarit {agelt} dont une branche contient une dose au poids : branche choisie d'abord (adulte sans poids : ligne brute, « poids manquant », non imprimée) ─────────
rep("""  let s=line
   .replace(/\\{(agelt|wlt|wle):([\\d.]+)\\|([^{}|]*)\\|([^{}]*)\\}/g,""",
    """  const agelN=(txt)=>{ /* 03/12/2026 : {agelt:n|enfant|adulte} dont une branche contient un autre gabarit ({ml}, {dp}, {mgpk}…) : la branche est choisie d'abord selon l'âge, le gabarit intérieur est rempli ensuite ; auparavant la ligne restait brute chez l'adulte sans poids (érythème migrant, amoxicilline) */
    let out="",i=0;while(i<txt.length){const j=txt.indexOf("{agelt:",i);if(j<0){out+=txt.slice(i);break;}let k=j+1,d=1;while(k<txt.length&&d){if(txt[k]==="{")d++;else if(txt[k]==="}")d--;k++;}const body=txt.slice(j+7,k-1);
      const parts=[];let cur="",dd=0;for(const ch of body){if(ch==="{")dd++;else if(ch==="}")dd--;if(ch==="|"&&!dd){parts.push(cur);cur="";}else cur+=ch;}parts.push(cur);
      if(parts.length!==3||!/\\{/.test(body)){out+=txt.slice(i,k);i=k;continue;}
      const [n,low,high]=parts;const lab=(+n<1?Math.round(+n*12)+" mois":n+" ans");const key=x=>x.split("{")[0].slice(0,40);let ch;
      if(!a){advW.push({k:key(high),m:"Vigilance : prescription standard imprimée (« "+key(high).trim()+" ») ; avant "+lab+" ce serait la forme enfant — renseigner la date de naissance pour l'adapter"});ch=high;}
      else if(a.m<Math.round(+n*12)){advW.push({k:key(low),m:"Adapté à l'âge : forme enfant (moins de "+lab+")"});ch=low;}else ch=high;
      out+=txt.slice(i,j)+ch;i=k;}
    return out;};
  let s=agelN(line)
   .replace(/\\{(agelt|wlt|wle):([\\d.]+)\\|([^{}|]*)\\|([^{}]*)\\}/g,""",
    "fill : {agelt} imbriqué résolu avant la dose au poids")

# ───────── 2. bascule automatique au toucher d'un antibiotique contre-indiqué ─────────
rep('function touchLine(si,key){state.lastTouch={si:String(si),key:String(key),ts:Date.now()};}',
    'function touchLine(si,key){state.lastTouch={si:String(si),key:String(key),ts:Date.now()};}\n'
    'function grpPick(gk,key){ /* 03/12/2026 : antibiotique d\'un groupe touché alors qu\'il est contre-indiqué (allergie cochée ou notée, grossesse, allaitement, âge) et qu\'aucun choix explicite n\'a encore été fait → le premier membre adapté est sélectionné à sa place, le médecin est averti ; un second toucher impose le choix */\n'
    '  const cur=state.gs[gk];if(cur===key){state.gs[gk]=null;return null;}\n'
    '  try{const i=gk.indexOf(":");const si=gk.slice(0,i),g=gk.slice(i+1);const p=currentPack();const sh=p&&p.s[si];\n'
    '    if(sh&&sh.k==="med"&&(cur===undefined||cur===null)){const L=expand(sh,si).filter(x=>x.grp===g);const me=L.find(x=>x.key===key);\n'
    '      if(me&&atbSys(me.t)){const ci=lineCI(lineText(me));if(ci.length){const okL=y=>y.key!==key&&!lineCI(lineText(y)).length&&!(childNow()&&lineAge(y.t)==="adulte");const alt=L.find(y=>okL(y)&&!y.opt)||L.find(okL);\n'
    '        if(alt){state.gs[gk]=alt.key;const nm=x=>brandKey(String(x.t).replace(/^(\\{[^}]*\\})+/,""))||String(x.t).replace(/^(\\{[^}]*\\})+/,"").split(" ")[0];toast(nm(me)+" écarté ("+ci.join(", ")+") → "+nm(alt)+" sélectionné. Touchez à nouveau "+nm(me)+" pour l\'imposer.");return alt.key;}}}}}catch(e){}\n'
    '  state.gs[gk]=key;return key;}',
    "grpPick : bascule vers le premier membre adapté")
rep('r.onclick=()=>{const gk=r.dataset.grp;const k=r.dataset.key;state.gs[gk]=(state.gs[gk]===k)?null:k;if(state.gs[gk]===k){touchLine(gk.split(":")[0],k);shUse(gk.split(":")[0]);}render();};',
    'r.onclick=()=>{const gk=r.dataset.grp;const k=r.dataset.key;const sel=grpPick(gk,k);if(sel){touchLine(gk.split(":")[0],sel);shUse(gk.split(":")[0]);}render();};',
    "vue complète : radio de groupe → grpPick")
rep('if(g){state.gs[si+":"+g]=off?key:null;}else state.lo[key]=off;if(off)touchLine(si,key);render();};',
    'let kt=key;if(g){const gk=si+":"+g;if(!off)state.gs[gk]=null;else{const sel=grpPick(gk,key);if(sel)kt=sel;}}else state.lo[key]=off;if(off)touchLine(si,kt);render();};',
    "Express : toucher d'un membre de groupe → grpPick")
rep('${L.map(m=>xpOrdoLineHTML(m)+(m.ctl||"")).join("")}${atbBoxHTML()}',
    '${L.map(m=>xpOrdoLineHTML(m)+(m.ctl||"")).join("")}${atbBoxHTML()}${xpAdaptHTML(medSi)}',
    "Express : note d'adaptation sous l'ordonnance")
rep('function xpOrdoHTML(p){if(!p)return "";',
    'function xpAdaptHTML(si){try{const n=(ADAPT_NOTES[si]||[]).filter(x=>/écarté|non adapté/.test(x));return n.length?`<div class="adapt xp-adapt">${n.map(esc).join(" · ")}</div>`:"";}catch(e){return "";}} /* 03/12/2026 : « CLAMOXYL écarté (allergie aux pénicillines) → ORELOX sélectionné » visible dans l\'Express */\n'
    'function xpOrdoHTML(p){if(!p)return "";',
    "xpAdaptHTML")

# ───────── 3. alternatives cachées → membres visibles du groupe ─────────
# Scarlatine — enfant : traitement de l'angine streptococcique, lignes de la fiche « Angine — enfant (TROD positif) » (HAS 2021, mise à jour mai 2025 :
# cefpodoxime si allergie sans gravité, clarithromycine si contre-indication aux bêta-lactamines ; le céfuroxime a été retiré de la fiche enfant)
SCA_OLD='{t:"CLAMOXYL 500 mg/5 ml poudre pour suspension buvable : {ml:0.25|10} matin et soir pendant 6 jours.",alt:["ZECLAR 50 mg/ml granulés pour suspension buvable (clarithromycine) : {dp:ZECLAR50|2|1000} matin et soir pendant 5 jours.","ZITHROMAX 40 mg/ml suspension buvable enfant : {dp:ZITH} en une prise par jour pendant 3 jours (si contre-indication à toutes les bêta-lactamines, en option seulement : azithromycine retirée de la fiche HAS angine en 2024, clarithromycine seule recommandée).","ORELOX 40 mg/5 ml suspension buvable : {dp:ORELOX|2|200} matin et soir au cours des repas pendant 5 jours, en l\'absence d\'allergie sévère aux pénicillines."]}'
ANG_ORELOX="ORELOX 40 mg/5 ml suspension buvable : {dp:ORELOX|2|200} matin et soir au cours des repas pendant {atbdur:angine} (allergie à la pénicilline sans signe de gravité)."
i0,j0=pack_span("Angine — enfant (TROD positif)"); ANG=s[i0:j0]
def ang_line(head):
    m=re.search(r'\{t:"('+re.escape(head)+r'[^"]*)",grp:"atb"(,opt:true)?\}',ANG); assert m,("ligne angine enfant introuvable",head); return m.group(1),bool(m.group(2))
ANG_ZECLAR,_=ang_line("ZECLAR 50 mg/ml granulés pour suspension buvable (clarithromycine) : {dp:ZECLAR50|2|500}")
ANG_ZITH,zopt=ang_line("ZITHROMAX 40 mg/ml suspension buvable enfant : {dp:ZITH}"); assert zopt
assert ANG.count('{t:"'+ANG_ORELOX+'",grp:"atb"}')==1
rep_in_pack("Scarlatine — enfant",SCA_OLD,
    line("CLAMOXYL 500 mg/5 ml poudre pour suspension buvable : {ml:0.25|10} matin et soir pendant 6 jours.",grp="atb")+","
    +line(ANG_ORELOX,grp="atb")+","+line(ANG_ZECLAR,grp="atb")+","+line(ANG_ZITH,grp="atb",opt=True),
    "Scarlatine — enfant : CLAMOXYL coché, ORELOX et ZECLAR visibles, ZITHROMAX en option (céfuroxime retiré par la HAS en 2025)")
memo_add("Scarlatine — enfant","Antibiotiques (03/12/2026) : mêmes lignes que la fiche Angine — enfant (HAS mai 2025) ; allergie sans gravité → cefpodoxime, contre-indication aux bêta-lactamines → clarithromycine, azithromycine en option.")
# Plaie infectée : alternatives AUGM_ALT_A / AUGM_ALT_E (lot 1) rendues visibles (SFMU 2017 : pristinamycine, clindamycine ou cotrimoxazole si allergie)
rep('{t:AUGM_A,grp:"atb",alt:AUGM_ALT_A},{t:AUGM_E,grp:"atb",alt:AUGM_ALT_E}',
    '{t:AUGM_A,grp:"atb"},{t:AUGM_E,grp:"atb"},{t:AUGM_ALT_A[0],grp:"atb"},{t:AUGM_ALT_A[1],grp:"atb"},{t:AUGM_ALT_A[2],grp:"atb"},{t:AUGM_ALT_E[0],grp:"atb"},{t:AUGM_ALT_E[1],grp:"atb"}',
    "Plaie infectée : PYOSTACINE, DALACINE, BACTRIM (adulte), PYOSTACINE 250 et BACTRIM enfant visibles")
# Abcès cutané incisé et méché : mêmes alternatives cachées ; HAS 2019 et fiche HAS abcès 2025 — si antibiotique en complément du drainage : clindamycine 600 mg × 3 ou pristinamycine 1 g × 3, 5 jours
rep_in_pack("Abcès cutané incisé et méché",'localisation médio-faciale).",grp:"atb",opt:true,alt:AUGM_ALT_A},',
    'localisation médio-faciale).",grp:"atb",opt:true},'
    +line("DALACINE 300 mg gélule (clindamycine) : 2 gélules 3 fois par jour pendant 5 jours (allergie à la pénicilline ; HAS 2019 et 2025 : clindamycine 600 mg × 3 ou pristinamycine 1 g × 3, 5 jours, en complément du drainage ; 2 gélules 4 fois par jour si plus de 100 kg ; arrêter en cas de diarrhée importante).",grp="atb",opt=True)+","
    +line("PYOSTACINE 500 mg comprimé (pristinamycine) : 2 comprimés 3 fois par jour au cours des repas pendant 5 jours (allergie à la pénicilline ; HAS 2019 et 2025 : 1 g × 3, 5 jours, en complément du drainage).",grp="atb",opt=True)+",",
    "Abcès cutané incisé : DALACINE et PYOSTACINE visibles (HAS 2019-2025) à la place de l'alternative cachée")
rep_in_pack("Abcès cutané incisé et méché",'au début des repas pendant 7 jours.",grp:"atb",opt:true,alt:AUGM_ALT_E}]}',
    'au début des repas pendant 7 jours.",grp:"atb",opt:true},{t:AUGM_ALT_E[0],grp:"atb",opt:true},{t:AUGM_ALT_E[1],grp:"atb",opt:true}]}',
    "Abcès cutané incisé : PYOSTACINE 250 et BACTRIM enfant visibles")
# Érythème migrant : alternatives cachées périmées (azithromycine 7 jours, céfuroxime : absents de la fiche HAS 2025) remplacées par la 3e intention HAS 2025
rep_in_pack("Érythème migrant (Lyme précoce)",',alt:["AZITHROMYCINE 250 mg comprimé : 2 comprimés en une prise par jour pendant 7 jours (en cas d\'impossibilité de la doxycycline).","ZINNAT 500 mg comprimé : 1 comprimé matin et soir au cours des repas pendant 14 jours."]}','}',
    "Érythème migrant : anciennes alternatives cachées retirées (azithromycine 7 jours, ZINNAT)")
add_after("Érythème migrant (Lyme précoce)",'t:"{agelt:15|CLAMOXYL 500 mg/5 ml poudre pour suspension buvable : {ml:0.17|10} 3 fois par jour pendant 14 jours|',
    line("{agelt:15|ZITHROMAX 40 mg/ml suspension buvable enfant : {dp:ZITH} en une prise par jour pendant 5 jours|AZITHROMYCINE 250 mg comprimé : 4 comprimés en une prise le 1er jour, puis 2 comprimés en une prise par jour du 2e au 5e jour} (si doxycycline et amoxicilline impossibles : 3e intention HAS 2025, adulte 1 g le 1er jour puis 500 mg par jour, enfant 20 mg/kg/j sans dépasser 500 mg par prise, 5 jours).",grp="atb"),
    "Érythème migrant : azithromycine 3e intention HAS 2025 (adulte et enfant)")

# ───────── 4. groupes complétés ─────────
# textes validés réutilisés (fiches « Plaie simple / suture — adulte » et « Érysipèle — dermohypodermite »)
DAL_A7="DALACINE 300 mg gélule (clindamycine) : 2 gélules 3 fois par jour pendant 7 jours (allergie à la pénicilline ; arrêter en cas de diarrhée importante)."
BAC_A7="BACTRIM FORTE comprimé : 1 comprimé matin et soir au cours des repas pendant 7 jours (allergie ; demi-dose si DFG 15 à 30)."
DAL_294="DALACINE 300 mg gélule (clindamycine) : 2 gélules 3 fois par jour pendant 7 jours (allergie à la pénicilline ; 2 gélules 4 fois par jour si plus de 100 kg ; arrêter et consulter en cas de diarrhée)."
for t in (DAL_A7,BAC_A7,DAL_294): assert s.count(J(t))>=1,("texte validé introuvable",t[:40])
# Cystite simple — femme (lot 1) : SELEXID n'existe qu'à 200 mg (BDPM) ; HAS 2024-2025 : pivmécillinam 400 mg × 2 pendant 3 jours en 2e intention, « les autres antibiotiques ne sont pas indiqués »
rep_in_pack("Cystite simple — femme",'{t:"SELEXID 400 mg comprimé : 1 comprimé matin et soir pendant 3 jours (si échec ou intolérance de la fosfomycine).",grp:"atb",sr:"s"}',
    line("SELEXID 200 mg comprimé (pivmécillinam) : 2 comprimés matin et soir au milieu d'un repas pendant 3 jours (si échec ou intolérance de la fosfomycine : 2e intention HAS 2024-2025 ; seul dosage commercialisé : 200 mg ; RCP et SPILF : 5 jours).",grp="atb",sr="s"),
    "Cystite simple : SELEXID 200 mg × 2 (3 jours) — le comprimé à 400 mg n'existe pas")
rep_in_pack("Cystite simple — femme",'{t:"SELEXID 400 mg comprimé : 1 comprimé matin et soir pendant 7 jours (si adaptation à l\'antibiogramme).",grp:"atb",opt:true,sr:"r"}',
    line("SELEXID 200 mg comprimé (pivmécillinam) : 2 comprimés matin et soir au milieu d'un repas pendant 7 jours (si adaptation à l'antibiogramme ; seul dosage commercialisé : 200 mg).",grp="atb",opt=True,sr="r"),
    "Cystite à risque : SELEXID 200 mg × 2 (7 jours)")
memo_add("Cystite simple — femme","Antibiotiques (03/12/2026) : SELEXID n'existe qu'en comprimé à 200 mg (2 comprimés × 2 par jour) ; cystite simple HAS 2024-2025 : fosfomycine puis pivmécillinam 3 jours, « les autres antibiotiques ne sont pas indiqués » (pas de 3e intention) ; RCP et SPILF 2018 : pivmécillinam 5 jours.")
# Morsure animale : SFMU 2017 (plaies aiguës) — allergie : doxycycline, sinon pristinamycine 1 g × 3, clindamycine 600 mg × 3 ou cotrimoxazole, 5 jours ; enfant allergique : pristinamycine 50 mg/kg/j
add_after("Morsure animale (chien, chat, humain)",'t:"{agemin:8|DOXYCYCLINE}DOXYCYCLINE 100 mg comprimé : 1 comprimé matin et soir au milieu du repas pendant 5 jours',
    line("PYOSTACINE 500 mg comprimé (pristinamycine) : 2 comprimés 3 fois par jour au cours des repas pendant 5 jours (allergie à la pénicilline et doxycycline impossible, adulte ; SFMU 2017 : 1 g × 3, 5 jours, 10 à 14 jours si infection constituée).",grp="atb",opt=True)+","
    +line("DALACINE 300 mg gélule (clindamycine) : 2 gélules 3 fois par jour pendant 5 jours (allergie à la pénicilline et doxycycline impossible, adulte ; SFMU 2017 : 600 mg × 3 ; arrêter en cas de diarrhée importante).",grp="atb",opt=True)+","
    +line("{agemin:6|PYOSTACINE}PYOSTACINE 250 mg comprimé : {mgpk:25|1000|250} matin et soir au cours des repas pendant 5 jours (allergie à la pénicilline chez l'enfant, à partir de 6 ans ; SFMU 2017 : pristinamycine 50 mg/kg/j ; 10 à 14 jours si infection constituée).",grp="atb",opt=True),
    "Morsure animale : PYOSTACINE et DALACINE (adulte), PYOSTACINE 250 (enfant) — SFMU 2017")
memo_add("Morsure animale (chien, chat, humain)","Antibiotiques (03/12/2026) : allergie à la pénicilline — doxycycline (adulte), sinon pristinamycine ou clindamycine 5 jours, enfant : pristinamycine à partir de 6 ans (SFMU 2017, « Plaies aiguës en structure d'urgence » ; la HAS 2019 renvoie à un avis spécialisé en cas d'allergie).")
# Impétigo : fiche HAS 2025 — forme grave de l'enfant allergique : clarithromycine, clindamycine (plus de 6 ans) ou cotrimoxazole 30 mg/kg/j en 2 prises (800 mg/j au plus), 7 jours
add_after("Impétigo",'t:"PYOSTACINE 500 mg comprimé (pristinamycine) : 2 comprimés 3 fois par jour au cours des repas pendant 7 jours (impétigo grave de l\'adulte).',
    line("BACTRIM 40 mg/ml + 8 mg/ml suspension buvable (cotrimoxazole) : {ml:0.375|10} matin et soir au cours des repas pendant 7 jours (allergie à la pénicilline, impétigo grave de l'enfant ; HAS 2025 : 30 mg/kg/j de sulfaméthoxazole en 2 prises, 800 mg par jour au plus ; contre-indiqué avant 6 semaines et en cas de déficit en G6PD).",grp="atb",opt=True),
    "Impétigo : BACTRIM enfant (HAS 2025)")
memo_add("Impétigo","Antibiotiques (03/12/2026) : fiche HAS impétigo 2025 — forme grave de l'enfant : amoxicilline-acide clavulanique ou céfalexine, allergie : clarithromycine, clindamycine (plus de 6 ans) ou cotrimoxazole, 7 jours ; adulte : pristinamycine ou céfalexine.")
# Épistaxis : pas de recommandation (convention de la fiche) — anti-staphylococcique si contre-indication aux bêta-lactamines (RCP pristinamycine : 2 g par jour)
add_after("Épistaxis",'t:"ZECLAR 500 mg comprimé (clarithromycine) : 1 comprimé matin et soir pendant toute la durée du méchage et 5 jours après son retrait',
    line("PYOSTACINE 500 mg comprimé (pristinamycine) : 2 comprimés matin et soir au cours des repas pendant toute la durée du méchage et 5 jours après son retrait (si contre-indication à toutes les bêta-lactamines et à la clarithromycine ; anti-staphylococcique, RCP : 2 g par jour ; pas de recommandation, convention de la fiche).",grp="atb",opt=True,sr="r"),
    "Épistaxis : PYOSTACINE (convention)")
# Panaris : pas de recommandation française propre ; clindamycine comme dans les abcès cutanés (HAS 2019)
add_after("Panaris",'t:"PYOSTACINE 500 mg comprimé : 2 comprimés matin et soir pendant 7 jours."',line(DAL_A7,grp="atb"),"Panaris : DALACINE")
memo_add("Panaris","Antibiotiques (03/12/2026) : pas de recommandation française propre au panaris ; allergie à la pénicilline : pristinamycine ou clindamycine, comme dans les abcès cutanés (HAS 2019).")
# Érysipèle de jambe — adulte : HAS 2019 et fiche DHBNN adulte 2024 — amoxicilline ; allergie : pristinamycine 1 g × 3 ou clindamycine 600 mg × 3 (× 4 si plus de 100 kg), 7 jours
add_after("Érysipèle de jambe — adulte",'t:"PYOSTACINE 500 mg comprimé : 2 comprimés 3 fois par jour pendant 7 jours."',line(DAL_294,grp="atb"),"Érysipèle de jambe : DALACINE (HAS 2019-2024)")
memo_add("Érysipèle de jambe — adulte","Antibiotiques (03/12/2026) : HAS 2019 et fiche DHBNN adulte 2024 — amoxicilline 7 jours ; allergie : pristinamycine 1 g × 3 ou clindamycine 600 mg × 3 (× 4 si plus de 100 kg), 7 jours ; pas de 4e option écrite.")
# Lymphangite : SFMU 2017 — lymphangite sur plaie : amoxicilline-acide clavulanique 7 jours ; allergie : pristinamycine, clindamycine ou cotrimoxazole
add_after("Lymphangite",'t:"PYOSTACINE 500 mg comprimé : 2 comprimés matin et soir pendant 7 jours."',line(DAL_A7,grp="atb")+","+line(BAC_A7,grp="atb"),"Lymphangite : DALACINE, BACTRIM (SFMU 2017)")
memo_add("Lymphangite","Antibiotiques (03/12/2026) : SFMU 2017 (plaies aiguës) — lymphangite sur plaie : amoxicilline-acide clavulanique 7 jours ; allergie : pristinamycine, clindamycine ou cotrimoxazole.")
# Pneumopathie aiguë — enfant : GPIP 2023 et HAS 2025 — amoxicilline 5 jours ; alternative (allergie, voie orale impossible) : ceftriaxone IM 50 mg/kg/j, 2 g/j au plus, 5 jours ;
# atypique : clarithromycine ; azithromycine 20 mg/kg/j 3 jours (GPIP 2023, HAS Mycoplasma 2023) si pneumocoque improbable
add_after("Pneumopathie aiguë — enfant",'t:"CLAMOXYL 500 mg/5 ml poudre pour suspension buvable : {ml:0.45|15} matin et soir pendant {atbdur:pneumo}."',
    line("ROCÉPHINE 1 g/3,5 ml poudre et solvant pour solution injectable IM (ceftriaxone, solvant à la lidocaïne) : {mg:50|2000|50|0} en 1 injection intramusculaire par jour par un infirmier pendant 5 jours, dose à prélever après reconstitution du flacon de 1 g dans ses 3,5 ml de solvant (allergie aux pénicillines sans gravité ou voie orale impossible, enfant ; GPIP 2023 et HAS 2025 : 50 mg/kg/j en 1 injection, 2 g par jour au plus, 5 jours).",grp="atb"),
    "Pneumopathie enfant : ceftriaxone IM (allergie) — GPIP 2023, HAS 2025")
add_after("Pneumopathie aiguë — enfant",'t:"ZECLAR 50 mg/ml granulés pour suspension buvable (clarithromycine) : {dp:ZECLAR50|2|1000} matin et soir pendant {atbdur:pneumo}',
    line("ZITHROMAX 40 mg/ml suspension buvable enfant : {dp:ZITH} en une prise par jour pendant 3 jours (si bactérie atypique suspectée et pneumocoque improbable, en alternative à la clarithromycine ; GPIP 2023 et HAS Mycoplasma 2023 : 20 mg/kg/j, 500 mg par jour au plus ; antibiotique « critique », clarithromycine à privilégier).",grp="atb"),
    "Pneumopathie enfant : ZITHROMAX (atypique) — GPIP 2023, HAS Mycoplasma 2023")
# Ongle incarné : ligne isolée → groupe ; allergie : pristinamycine, clindamycine ou cotrimoxazole (SFMU 2017, plaies ; HAS 2019, abcès)
rep_in_pack("Ongle incarné — onychocryptose",'{t:"AMOXICILLINE 1 g comprimé : 1 comprimé matin et soir, 7 jours (cellulite périunguéale avec fièvre ou lymphangite).",opt:true}',
    line("AMOXICILLINE 1 g comprimé : 1 comprimé matin et soir, 7 jours (cellulite périunguéale avec fièvre ou lymphangite).",grp="atb",opt=True)+","
    +line("PYOSTACINE 500 mg comprimé : 2 comprimés 3 fois par jour au cours des repas pendant 7 jours (allergie à la pénicilline, cellulite périunguéale).",grp="atb",opt=True)+","
    +line("DALACINE 300 mg gélule (clindamycine) : 2 gélules 3 fois par jour pendant 7 jours (allergie à la pénicilline, cellulite périunguéale ; arrêter en cas de diarrhée importante).",grp="atb",opt=True)+","
    +line("BACTRIM FORTE comprimé : 1 comprimé matin et soir au cours des repas pendant 7 jours (allergie, cellulite périunguéale ; demi-dose si DFG 15 à 30).",grp="atb",opt=True),
    "Ongle incarné : groupe antibiotique AMOXICILLINE, PYOSTACINE, DALACINE, BACTRIM (options)")
memo_add("Ongle incarné — onychocryptose","Antibiotiques (03/12/2026) : cellulite périunguéale — amoxicilline ; allergie à la pénicilline : pristinamycine, clindamycine ou cotrimoxazole 7 jours (SFMU 2017 plaies aiguës, HAS 2019 abcès) ; toutes en option, l'antibiotique n'étant pas systématique.")
# Bourse aiguë : SPILF 2026 (infections urinaires masculines) — orchi-épididymite non liée à une IST : fluoroquinolone ou cotrimoxazole 10 jours, relais oral préférentiel cotrimoxazole
add_after("Bourse aiguë — torsion / orchi-épididymite",'t:"TAVANIC 500 mg comprimé (lévofloxacine) : 1 comprimé par jour pendant 10 jours (orchi-épididymite non liée à une IST',
    line("BACTRIM FORTE comprimé (cotrimoxazole) : 1 comprimé matin et soir au cours des repas pendant 10 jours (si orchi-épididymite non liée à une IST, après ECBU : relais oral préférentiel selon l'antibiogramme ou allergie aux fluoroquinolones, SPILF 2026 ; demi-dose si DFG 15 à 30).",grp="atb",opt=True),
    "Bourse aiguë : BACTRIM FORTE (SPILF 2026)")
memo_add("Bourse aiguë — torsion / orchi-épididymite","Antibiotiques (03/12/2026) : IST (HAS 2025) — ceftriaxone 1 g IM + doxycycline 10 jours ; non IST (SPILF 2026) — ciprofloxacine ou lévofloxacine, relais cotrimoxazole, 10 jours.")
# Dermohypodermite — enfant : fiche HAS DHBNN enfant 2025 — amoxicilline-acide clavulanique ; allergie : avant 6 ans cotrimoxazole, à partir de 6 ans clindamycine (HAS : 30 mg/kg/j ; RCP DALACINE gélule :
# 8 à 25 mg/kg/j en 3 prises, gélules à partir de 6 ans → dose du RCP retenue, écart écrit) ; pristinamycine en option (RCP : infections de la peau, 50 mg/kg/j)
DAL_E="{agemin:6|DALACINE}DALACINE 75 mg gélule (clindamycine) : {mgpk:6.5|300|75|gélule} 3 fois par jour pendant 7 jours (allergie à la pénicilline, à partir de 6 ans ; HAS 2025 : clindamycine 30 mg/kg/j, RCP : 8 à 25 mg/kg/j en 3 prises, dose du RCP retenue ; la suspension buvable n'existe pas en France ; arrêter en cas de diarrhée importante)."
add_after("Dermohypodermite — enfant",'t:"AUGMENTIN 100 mg/12,5 mg par ml poudre pour suspension buvable (enfant de moins de 40 kg) : {ml:0.27|10} 3 fois par jour au début des repas pendant 7 jours."',
    line(DAL_E,grp="atb"),"Dermohypodermite enfant : DALACINE gélules à partir de 6 ans (HAS 2025, dose RCP)")
add_after("Dermohypodermite — enfant",'t:"BACTRIM 40 mg/ml + 8 mg/ml suspension buvable (cotrimoxazole) : {ml:0.25|13} 3 fois par jour pendant 7 jours (allergie à la pénicilline, avant 6 ans)."',
    line("{agemin:6|PYOSTACINE}PYOSTACINE 250 mg comprimé : {mgpk:25|1000|250} matin et soir au cours des repas pendant 7 jours (allergie à la pénicilline, à partir de 6 ans ; RCP : infections de la peau, 50 mg/kg/j en 2 prises ; hors fiche HAS dermohypodermite de l'enfant).",grp="atb",opt=True),
    "Dermohypodermite enfant : PYOSTACINE 250 en option (RCP)")
memo_add("Dermohypodermite — enfant","Antibiotiques (03/12/2026) : fiche HAS DHBNN enfant 2025 — amoxicilline-acide clavulanique 80 mg/kg/j 7 jours ; allergie : avant 6 ans cotrimoxazole 30 mg/kg/j en 3 prises, à partir de 6 ans clindamycine 30 mg/kg/j (RCP DALACINE : 8 à 25 mg/kg/j, gélules dès 6 ans ; dose du RCP retenue, divergence écrite) ; pristinamycine en option (RCP).")
# Abcès / furoncle : fiche HAS furoncle 2024 — enfant allergique avant 6 ans : cotrimoxazole 30 mg/kg/j, 800 mg/j au plus, 5 jours
add_after("Abcès / furoncle",'t:"AUGMENTIN 100 mg/12,5 mg par ml poudre pour suspension buvable (enfant de moins de 40 kg) : {ml:0.27|10} 3 fois par jour au début des repas pendant 5 jours (enfant, furoncle compliqué)."',
    line("BACTRIM 40 mg/ml + 8 mg/ml suspension buvable (cotrimoxazole) : {ml:0.375|10} matin et soir au cours des repas pendant 5 jours (allergie à la pénicilline chez l'enfant, furoncle compliqué ou abcès ; HAS 2024 : 30 mg/kg/j de sulfaméthoxazole, 800 mg par jour au plus ; contre-indiqué avant 6 semaines et en cas de déficit en G6PD).",grp="atb",opt=True),
    "Abcès / furoncle : BACTRIM enfant (HAS 2024)")
memo_add("Abcès / furoncle","Antibiotiques (03/12/2026) : fiche HAS furoncles 2024 — adulte : clindamycine ou pristinamycine 5 jours ; enfant : amoxicilline-acide clavulanique ou céfalexine, allergie : cotrimoxazole avant 6 ans, clindamycine ensuite.")
# Méningocoque : DGS 2018 et DGS-Urgent 2025 — ciprofloxacine ou ceftriaxone en première ligne (rifampicine réservée) ; ceftriaxone IM dose unique : adulte 250 mg, enfant 125 mg ; utilisable pendant la
# grossesse (la ligne ne cite pas la grossesse : ctxEdit retire chez l'enfant toute ligne qui la cite ; la règle grossesse des fluoroquinolones fait basculer vers la ceftriaxone)
# Les notes entre parenthèses commencent par « si » ou « allergie » (DNOTE_RE) : retirées à l'impression et avant lineCI, pour qu'une molécule citée dans la note ne déclenche pas une règle.
add_after("Méningocoque — prophylaxie des contacts",'t:"{agelt:15|CIFLOX 500 mg/5 ml granulés et solvant pour suspension buvable : {ml:0.2|5} en une prise unique|CIFLOX 500 mg comprimé : 1 comprimé en une prise unique}',
    line("{agelt:15|CEFTRIAXONE 500 mg/2 ml poudre et solvant pour solution injectable IM : 125 mg, soit 0,5 ml, en une injection intramusculaire unique par un infirmier|CEFTRIAXONE 500 mg/2 ml poudre et solvant pour solution injectable IM : 250 mg, soit 1 ml, en une injection intramusculaire unique par un infirmier} (si ciprofloxacine impossible : contre-indication, souche résistante ou non documentée ; DGS 2018 et DGS-Urgent 2025 : adulte 250 mg, enfant 125 mg).",grp="proph"),
    "Méningocoque : ceftriaxone IM dose unique (DGS 2018, 2025)")
memo_add("Méningocoque — prophylaxie des contacts","Antibiotiques (03/12/2026) : DGS-Urgent 2025 (pénurie de rifampicine) — ciprofloxacine ou ceftriaxone en première ligne, rifampicine réservée aux souches résistantes avec contre-indication à la ceftriaxone ; grossesse : ciprofloxacine ou ceftriaxone utilisables (DGS 2018).")
# Allaitement — mastite : ABM 2022 (protocole 36) — céphalexine ou anti-staphylococcique 10 à 14 jours, clindamycine ou cotrimoxazole en 2e ligne ; KEFORAL : RCP 2 g par jour, indication cutanée hors AMM
add_after("Allaitement — crevasses, engorgement, mastite",'t:"DALACINE 300 mg gélule (clindamycine) : 2 gélules matin et soir pendant 10 jours (allergie aux pénicillines ; alternative à la pristinamycine)."',
    line("KEFORAL 1 g comprimé (céfalexine) : 1 comprimé matin et soir pendant 10 jours (allergie à la pénicilline sans signe de gravité ; ABM 2022 : céphalexine 10 à 14 jours ; RCP : 2 g par jour, indication cutanée hors AMM ; compatible avec l'allaitement).",grp="atb",opt=True),
    "Mastite : KEFORAL (ABM 2022)")
memo_add("Allaitement — crevasses, engorgement, mastite","Antibiotiques (03/12/2026) : ABM 2022 (protocole 36) — anti-staphylococcique ou céphalexine 10 à 14 jours, clindamycine ou cotrimoxazole en 2e ligne ; aucune posologie française officielle (ANAES 2002 : antibiotique compatible avec l'allaitement, sans molécule).")
# Plaie simple / suture — enfant : la suspension DALACINE 75 mg/5 ml n'existe pas en France (accès compassionnel hospitalier) et la dose dépassait le RCP → gélules à partir de 6 ans, dose du RCP
rep_in_pack("Plaie simple / suture — enfant",'{t:"DALACINE 75 mg/5 ml granulés pour suspension buvable (clindamycine) : {ml:0.9|40} 3 fois par jour pendant 7 jours (allergie à la pénicilline ; arrêter en cas de diarrhée importante).",grp:"atb",opt:true,sr:"r"}',
    line("{agemin:6|DALACINE}DALACINE 75 mg gélule (clindamycine) : {mgpk:6.5|300|75|gélule} 3 fois par jour pendant 7 jours (allergie à la pénicilline, à partir de 6 ans ; RCP : 8 à 25 mg/kg/j en 3 prises ; la suspension buvable n'existe pas en France ; arrêter en cas de diarrhée importante).",grp="atb",opt=True,sr="r"),
    "Plaie simple enfant : DALACINE suspension (inexistante) → gélules à partir de 6 ans")
memo_add("Plaie simple / suture — enfant","Antibiotiques (03/12/2026) : la suspension buvable de clindamycine n'est pas commercialisée en France (accès compassionnel hospitalier) ; gélules DALACINE 75 mg à partir de 6 ans, 8 à 25 mg/kg/j (RCP) ; avant 6 ans, cotrimoxazole (HAS 2025).")

io.open(P,"w",encoding="utf-8",newline="").write(s)
print("\n%d remplacements — index.html écrit"%N)
