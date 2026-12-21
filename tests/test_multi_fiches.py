# -*- coding: utf-8 -*-
# 18/12/2026 — Plusieurs fiches pour un même patient et lignes libres multiples (branche ia).
# Express (iPhone 375 × 812) : « + motif » réunit une seconde fiche à la fiche ouverte sans rien perdre (lignes décochées, textes modifiés,
# lignes libres), chips avec × (retirer une fiche garde le reste), fusion sans doublon (médicament : marque / DCI), gravité de chaque fiche,
# ligne libre : Entrée ajoute le texte tel quel quand il a plusieurs mots qui n'abrègent pas la proposition, bouton « ＋ Ajouter tel quel »,
# plusieurs lignes libres cochées. Mode complet (ordinateur) : clic sur une seconde fiche du catalogue = union (plus de remise à zéro),
# × du bloc Sélection, ligne libre sans proposition ajoutée (plus d'erreur silencieuse), abréviation d'un examen → proposition.
# Patients fictifs. Lancer : python tests/test_multi_fiches.py
import asyncio, os, subprocess, time, sys, json, re
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT=8867
UA="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
results=[]
def ok(name,cond,info=""):
    results.append((name,bool(cond),info)); print(("OK  " if cond else "FAIL"),name,"" if cond else str(info)[:700])
async def create(page,uid,xp):
    await page.add_init_script("try{localStorage.setItem('sos_xpsug','true');localStorage.setItem('sos_xp','%s')}catch(e){}"%("true" if xp else "false"))
    await page.add_init_script("window.navOpen=u=>{window.__navOpened=(window.__navOpened||[]).concat([u]);};")
    await page.goto(f"http://localhost:{PORT}/index.html"); await page.wait_for_selector("#uid",timeout=20000); await page.wait_for_timeout(600)
    for _ in range(4):
        await page.fill("#uid",uid); await page.fill("#pin1","1234"); await page.fill("#pin2","1234"); await page.click("#pin_ok")
        try:
            await page.wait_for_selector("#rec_ack",timeout=8000); break
        except Exception: await page.wait_for_timeout(600)
    await page.check("#rec_ack"); await page.click("#rec_done")
    try:
        await page.wait_for_selector("#id_demo",timeout=8000); await page.click("#id_demo")
    except Exception: pass
    await page.wait_for_selector("#lock",state="detached",timeout=15000); await page.wait_for_timeout(800)
# index de la fiche de ce nom qui a le plus de feuilles (les fiches jumelles anciennes ont peu ou pas de feuilles)
FIND="(n)=>{let b=-1,m=-1;PACKS.forEach((p,i)=>{if(p.n===n&&p.s.length>m){m=p.s.length;b=i;}});return b;}"
LINES="()=>xpOrdoLines(currentPack()).map(m=>({t:m.t,on:m.on,x:m.extra!==undefined,key:m.key,si:m.si,ed:m.edited}))"
MERGE=r"""()=>{const p=currentPack();const med=p.s.find(s=>s.k==="med");const keys=med.l.map(l=>selLineKey("med",l));
  const all=new Set();p.ids.forEach(i=>PACKS[i].s.filter(s=>s.k==="med").forEach(s=>s.l.forEach(l=>all.add(selLineKey("med",l)))));
  const txt=l=>typeof l==="string"?l:l.t;const doli=med.l.filter(l=>/^(\{[^}]*\})*DOLIPRANE/.test(txt(l))).length;
  const doliAll=p.ids.map(i=>PACKS[i].s.filter(s=>s.k==="med").reduce((a,s)=>a+s.l.filter(l=>/^(\{[^}]*\})*DOLIPRANE/.test(txt(l))).length,0));
  return {n:p.n,merged:!!p.merged,ids:p.ids,sheets:p.s.map(s=>s.k),dupKeys:keys.length-new Set(keys).size,missing:[...all].filter(k=>!keys.includes(k)).length,doli,doliAll,src:[...new Set(med.src)].length,same:currentPack()===currentPack()};}"""

async def express(b):
    L="iPhone Express : "
    ctx=await b.new_context(viewport={"width":375,"height":812},device_scale_factor=2,is_mobile=True,has_touch=True,user_agent=UA)
    await ctx.route(re.compile(r"^(?!.*localhost).*$"),lambda r:asyncio.ensure_future(r.abort()))
    page=await ctx.new_page(); errs=[]; page.on("pageerror",lambda e:errs.append(str(e))); page.on("dialog",lambda d:asyncio.ensure_future(d.accept()))
    await create(page,"mfx1",True)
    iD=await page.evaluate(FIND,"Diverticulite"); iL=await page.evaluate(FIND,"Lombalgie aiguë")
    ok(L+"fiches de l'essai présentes : Diverticulite, Lombalgie aiguë",iD>=0 and iL>=0,(iD,iL))
    # ---- 1. fiche seule : en-tête, « + motif », aucune chip ×
    await page.evaluate("(i)=>{TESTMODE=true;newPatient();state.patient='ESSAI Multi';state.pn='Multi';state.ddn='01/01/1980';state.sexe='f';state.xpManual=true;xpConfirm(i);}",iD); await page.wait_for_timeout(400)
    h=await page.evaluate("()=>({pn:(document.querySelector('.xp-pn')||{}).textContent||'',addf:!!document.getElementById('xp_addf'),rm:document.querySelectorAll('[data-xprm]').length,chg:!!document.getElementById('xp_change'),sel:state.sel})")
    ok(L+"fiche seule : nom affiché, bouton « + motif », « changer », aucune chip ×",h["pn"]=="Diverticulite" and h["addf"] and h["rm"]==0 and h["chg"] and h["sel"]==iD,h)
    # ---- 2. travail du médecin : DOLIPRANE décoché d'un toucher, SPASFON au texte modifié
    L0=await page.evaluate(LINES); doli=next((m for m in L0 if m["t"].startswith("DOLIPRANE")),None); spas=next((m for m in L0 if m["t"].startswith("SPASFON")),None)
    ok(L+"Diverticulite : DOLIPRANE et SPASFON cochés d'origine",doli and doli["on"] and spas and spas["on"],[m["t"][:30] for m in L0])
    await page.click(f'.xp-ordo [data-xk="{doli["si"]}|{doli["key"]}"]'); await page.wait_for_timeout(300)
    await page.evaluate("(a)=>{state.edits=state.edits||{};(state.edits[a.si]=state.edits[a.si]||{})[a.key]='SPASFON LYOC 160 mg : 1 lyophilisat sous la langue, 2 fois par jour au plus, texte modifié pour ce patient.';render();}",{"si":spas["si"],"key":spas["key"]}); await page.wait_for_timeout(200)
    L1=await page.evaluate(LINES); d1=next((m for m in L1 if m["t"].startswith("DOLIPRANE")),None); s1=next((m for m in L1 if m["t"].startswith("SPASFON")),None)
    ok(L+"DOLIPRANE décoché (toucher), SPASFON modifié (✎)",d1 and not d1["on"] and s1 and s1["ed"] and "texte modifié" in s1["t"],(d1,s1))
    # ---- 3. lignes libres : plusieurs mots → texte ajouté tel quel, coché ; une deuxième aussi ; un mot → première proposition
    await page.fill("#xp_add","Ceinture lombaire : taille M, à porter le jour"); await page.wait_for_timeout(250); await page.press("#xp_add","Enter"); await page.wait_for_timeout(400)
    L2=await page.evaluate(LINES); c1=next((m for m in L2 if m["t"].startswith("Ceinture lombaire")),None)
    ok(L+"ligne libre « Ceinture lombaire : taille M… » + Entrée : ajoutée telle quelle et cochée",c1 and c1["on"] and c1["x"] and c1["t"]=="Ceinture lombaire : taille M, à porter le jour",c1 or [m["t"][:40] for m in L2])
    await page.fill("#xp_add","Canne anglaise : 1 paire, à régler à la hauteur du poignet"); await page.wait_for_timeout(250); await page.press("#xp_add","Enter"); await page.wait_for_timeout(400)
    L3=await page.evaluate(LINES); c2=next((m for m in L3 if m["t"].startswith("Canne anglaise")),None); c1b=next((m for m in L3 if m["t"].startswith("Ceinture lombaire")),None)
    ok(L+"deuxième ligne libre « Canne anglaise : 1 paire… » : les deux présentes et cochées (plus de blocage)",c2 and c2["on"] and c1b and c1b["on"],[(m["t"][:30],m["on"]) for m in L3 if m["x"]])
    await page.fill("#xp_add","Attelle de poignet droit : à porter la nuit 3 semaines"); await page.wait_for_timeout(250); await page.press("#xp_add","Enter"); await page.wait_for_timeout(400)
    L3b=await page.evaluate(LINES); nx=[m for m in L3b if m["x"]]
    ok(L+"troisième ligne libre : 3 lignes ajoutées, toutes cochées, aucune « doublon »",len(nx)==3 and all(m["on"] for m in nx),[(m["t"][:30],m["on"]) for m in nx])
    await page.fill("#xp_add","amox"); await page.wait_for_timeout(300)
    sg=await page.evaluate("()=>[...document.querySelectorAll('#xp_sg .sg')].map(b=>({c:b.className,n:(b.querySelector('b')||{}).textContent||''}))")
    ok(L+"« amox » : propositions puis bouton « ＋ Ajouter tel quel » en dernier",len(sg)>=2 and sg[-1]["c"].endswith("free") and "Ajouter tel quel" in sg[-1]["n"] and not sg[0]["c"].endswith("free"),sg[:3]+sg[-1:])
    await page.press("#xp_add","Enter"); await page.wait_for_timeout(400)
    L4=await page.evaluate(LINES); am=[m for m in L4 if m["x"] and re.search(r"amox",m["t"],re.I)]
    ok(L+"« amox » + Entrée : première proposition (ligne complète, jamais le mot « Amox » seul)",len(am)==1 and am[0]["t"]!="Amox" and len(am[0]["t"])>12,[m["t"][:60] for m in am])
    await page.fill("#xp_add","Pansement sec quotidien"); await page.wait_for_timeout(300)
    fb=await page.query_selector("#xp_sg .sg.free"); ok(L+"« Pansement sec quotidien » : bouton « ＋ Ajouter tel quel » présent",fb is not None)
    if fb: await fb.click(); await page.wait_for_timeout(400)
    L5=await page.evaluate(LINES); pa=next((m for m in L5 if m["t"]=="Pansement sec quotidien"),None)
    ok(L+"toucher « Ajouter tel quel » : ligne libre ajoutée, cochée",pa and pa["on"] and pa["x"],pa or [m["t"][:30] for m in L5 if m["x"]])
    # ---- 4. « + motif » : écran de choix, fiche ouverte exclue, Lombalgie ajoutée → chips, union sans doublon, travail conservé
    await page.click("#xp_addf"); await page.wait_for_timeout(300)
    a=await page.evaluate("(i)=>({add:!!document.querySelector('.xp-prop.add'),q:!!document.getElementById('xp_q'),lbl:(document.querySelector('.xp-prop.add .xp-lbl')||{}).textContent||'',self:!![...document.querySelectorAll('[data-xppick]')].find(b=>+b.dataset.xppick===i),sel:state.sel,cancel:!!document.getElementById('xp_addcancel')})",iD)
    ok(L+"« + motif » : écran d'ajout, « Ajouter un motif à « Diverticulite » », fiche ouverte conservée et exclue, « Annuler »",a["add"] and a["q"] and "Diverticulite" in a["lbl"] and not a["self"] and a["sel"]==iD and a["cancel"],a)
    await page.click("#xp_addcancel"); await page.wait_for_timeout(250)
    ok(L+"« Annuler » : retour à la fiche, rien perdu",await page.evaluate("()=>!!document.querySelector('.xp-s2')&&state.sel===%d&&(state.extra[0]||[]).length>=4"%iD))
    await page.click("#xp_addf"); await page.wait_for_timeout(250); await page.fill("#xp_q","lombalgie"); await page.wait_for_timeout(350)
    await page.screenshot(path=os.path.join(ROOT,"tests","captures","multi-fiches-iphone-plus-motif.png"))
    cand=page.locator(".xp-prop.add [data-xppick]",has_text="Lombalgie aiguë").first
    ok(L+"recherche « lombalgie » : candidate « Lombalgie aiguë »",await cand.count()>=1)
    await cand.click(); await page.wait_for_timeout(500)
    m=await page.evaluate(MERGE)
    ok(L+"fiche réunie : « Diverticulite + Lombalgie aiguë », state.sel tableau, feuilles fusionnées",m["merged"] and m["n"]=="Diverticulite + Lombalgie aiguë" and m["ids"]==[iD,iL] and m["sheets"].count("med")==1 and m["sheets"].count("cons")==1,m)
    ok(L+"ordonnance réunie sans doublon : aucune clé en double, toutes les lignes distinctes des deux fiches présentes, DOLIPRANE une seule fois",m["dupKeys"]==0 and m["missing"]==0 and m["doli"]==1 and all(x>=1 for x in m["doliAll"]) and m["src"]==2,m)
    h2=await page.evaluate("()=>({multi:!!document.querySelector('.xp-pn.multi'),chips:document.querySelectorAll('.xp-chip').length,rm:[...document.querySelectorAll('[data-xprm]')].map(b=>+b.dataset.xprm),txt:(document.querySelector('.xp-pn')||{}).textContent||'',grav:(document.querySelector('.xp-grav')||{}).title||''})")
    ok(L+"en-tête : deux chips avec ×, les deux noms",h2["multi"] and h2["chips"]==2 and h2["rm"]==[iD,iL] and "Diverticulite" in h2["txt"] and "Lombalgie aiguë" in h2["txt"],h2)
    ok(L+"bandeau de gravité : celle de chaque fiche, préfixée de son nom",("Diverticulite :" in h2["grav"]) or h2["grav"]=="",h2["grav"][:160])
    L6=await page.evaluate(LINES); d6=next((m for m in L6 if m["t"].startswith("DOLIPRANE")),None); s6=next((m for m in L6 if m["t"].startswith("SPASFON")),None); x6=[m for m in L6 if m["x"]]
    ok(L+"après l'ajout : DOLIPRANE toujours décoché, SPASFON toujours modifié, 5 lignes libres toujours là et cochées",d6 and not d6["on"] and s6 and s6["ed"] and len(x6)==5 and all(m["on"] for m in x6),(d6,s6,[(m["t"][:25],m["on"]) for m in x6]))
    lomb=[m for m in L6 if re.search(r"BI-PROF|IBUPROF|kétoprof|ibuprof",m["t"],re.I)]
    ok(L+"lignes propres à la lombalgie présentes (AINS)",len(lomb)>=1,[m["t"][:50] for m in L6][:14])
    cr=await page.evaluate("()=>({dn:diagName(currentPack()),cr:buildCR(currentPack()),motif:letData(currentPack()).motif,title:xpTitle(currentPack())})")
    ok(L+"compte rendu et courrier : les deux motifs (« Diverticulite + Lombalgie aiguë », motif « diverticulite et lombalgie aiguë »)",cr["dn"]=="Diverticulite + Lombalgie aiguë" and "Diverticulite" in cr["cr"] and "Lombalgie" in cr["cr"] and cr["motif"]=="diverticulite et lombalgie aiguë",{k:(v[:120] if isinstance(v,str) else v) for k,v in cr.items()})
    ok(L+"fusion mémorisée : le même objet tant que la sélection ne change pas",m["same"])
    await page.evaluate("()=>window.scrollTo(0,0)"); await page.wait_for_timeout(200); await page.screenshot(path=os.path.join(ROOT,"tests","captures","multi-fiches-iphone-express.png"))
    # ---- 5. retirer une fiche par sa chip : ses lignes seules disparaissent, le reste est gardé
    await page.click(f'[data-xprm="{iL}"]'); await page.wait_for_timeout(400)
    L7=await page.evaluate(LINES); d7=next((m for m in L7 if m["t"].startswith("DOLIPRANE")),None); s7=next((m for m in L7 if m["t"].startswith("SPASFON")),None); x7=[m for m in L7 if m["x"]]
    lomb7=[m for m in L7 if re.search(r"BI-PROF|IBUPROF|kétoprof|ibuprof",m["t"],re.I)]
    st=await page.evaluate("(i)=>({sel:state.sel,pn:(document.querySelector('.xp-pn')||{}).textContent||'',multi:!!document.querySelector('.xp-pn.multi')})",iD)
    ok(L+"× sur Lombalgie : fiche seule « Diverticulite », AINS partis, DOLIPRANE décoché, SPASFON modifié et 5 lignes libres gardés",st["sel"]==iD and st["pn"]=="Diverticulite" and not st["multi"] and not lomb7 and d7 and not d7["on"] and s7 and s7["ed"] and len(x7)==5,(st,len(lomb7),d7,s7,len(x7)))
    # ---- 6. retirer la première fiche : la seconde reste avec les lignes libres (re-clés par feuille)
    await page.click("#xp_addf"); await page.wait_for_timeout(250); await page.fill("#xp_q","lombalgie"); await page.wait_for_timeout(350)
    await page.locator(".xp-prop.add [data-xppick]",has_text="Lombalgie aiguë").first.click(); await page.wait_for_timeout(400)
    await page.click(f'[data-xprm="{iD}"]'); await page.wait_for_timeout(400)
    L8=await page.evaluate(LINES); x8=[m for m in L8 if m["x"]]; st8=await page.evaluate("()=>({sel:state.sel,n:currentPack().n})")
    ok(L+"× sur la première fiche : « Lombalgie aiguë » seule, les 5 lignes libres suivent la feuille Ordonnance",st8["sel"]==iL and st8["n"]=="Lombalgie aiguë" and len(x8)==5 and all(m["on"] for m in x8),(st8,[(m["t"][:25],m["on"]) for m in x8]))
    # ---- 7. « changer » : retour au choix, sélection vide
    await page.click("#xp_change"); await page.wait_for_timeout(300)
    ok(L+"« changer » : sélection vide, liste de fiches affichée",await page.evaluate("()=>state.sel===null&&!!document.getElementById('xp_q')&&!XP.addMode"))
    # ---- 8. certificat enfant malade (case Express) : ajout sans perdre une ligne décochée
    iA=await page.evaluate(FIND,"Angine — enfant")
    if iA>=0:
        await page.evaluate("(i)=>{newPatient();state.patient='ESSAI Petit';state.pn='Petit';state.ddn='01/06/2020';state.sexe='h';state.poids='20';state.xpManual=true;xpConfirm(i);}",iA); await page.wait_for_timeout(400)
        cem=await page.query_selector("#xp_cem")
        if cem:
            La=await page.evaluate(LINES); first=next((m for m in La if m["on"] and not m["x"] and not m["key"].startswith("x")),None)
            if first:
                await page.evaluate("(k)=>{state.lo[k]=false;render();}",first["key"]); await page.wait_for_timeout(200)
                await page.check("#xp_cem"); await page.wait_for_timeout(400)
                r=await page.evaluate("(k)=>({n:currentPack().n,off:xpOrdoLines(currentPack()).some(m=>!m.on&&m.t.slice(0,20)===%s)})"%json.dumps(first["t"][:20]),first["key"])
                ok(L+"case « Certificat enfant malade » : fiche réunie, la ligne décochée avant reste décochée","Certificat — enfant malade" in r["n"] and r["off"],r)
                await page.uncheck("#xp_cem"); await page.wait_for_timeout(300)
                ok(L+"case décochée : certificat retiré, fiche d'angine seule",await page.evaluate("()=>currentPack().n")=="Angine — enfant")
        else: print("     (case Certificat enfant malade absente des favoris : point non joué)")
    ok(L+"aucune erreur de page",not errs,errs[:3])
    await ctx.close()

async def complet(b):
    L="ordinateur complet : "
    ctx=await b.new_context(viewport={"width":1280,"height":900})
    await ctx.route(re.compile(r"^(?!.*localhost).*$"),lambda r:asyncio.ensure_future(r.abort()))
    page=await ctx.new_page(); errs=[]; page.on("pageerror",lambda e:errs.append(str(e))); page.on("dialog",lambda d:asyncio.ensure_future(d.accept()))
    await create(page,"mfc1",False)
    iD=await page.evaluate(FIND,"Diverticulite"); iL=await page.evaluate(FIND,"Lombalgie aiguë")
    await page.evaluate("()=>{TESTMODE=true;newPatient();state.patient='ESSAI Multi';state.pn='Multi';state.ddn='01/01/1980';state.sexe='f';render();}")
    await page.fill("#q","diverticulite"); await page.wait_for_timeout(300); await page.locator("#res button.res",has_text="Diverticulite").first.click(); await page.wait_for_timeout(400)
    si=await page.evaluate("()=>currentPack().s.findIndex(s=>s.k==='med')")
    ok(L+"Diverticulite ouverte, feuille Ordonnance présente",await page.evaluate("()=>state.sel")==iD and si>=0,si)
    # ligne décochée par sa case
    key=await page.evaluate("(si)=>{const x=resolve(currentPack().s[si],si).find(y=>/^DOLIPRANE/.test(y.t)&&y.on);return x?x.key:'';}",si)
    if key: await page.click(f'[data-line="{key}"]'); await page.wait_for_timeout(250)
    ok(L+"DOLIPRANE décoché par sa case",key and await page.evaluate("(k)=>state.lo[k]===false",key))
    # ---- ligne libre : plusieurs mots → tel quel ; sans proposition → ajoutée (plus d'erreur) ; un mot → proposition
    await page.fill(f"#fl_{si}","Ceinture lombaire : taille M, à porter le jour"); await page.wait_for_timeout(250); await page.press(f"#fl_{si}","Enter"); await page.wait_for_timeout(400)
    await page.fill(f"#fl_{si}","Zzqxw texte sans proposition"); await page.wait_for_timeout(250); await page.press(f"#fl_{si}","Enter"); await page.wait_for_timeout(400)
    ex=await page.evaluate("(si)=>state.extra[si]||[]",si)
    ok(L+"deux lignes libres ajoutées par Entrée (dont une sans aucune proposition : plus d'erreur silencieuse)",ex==["Ceinture lombaire : taille M, à porter le jour","Zzqxw texte sans proposition"],ex)
    on=await page.evaluate("(si)=>resolve(currentPack().s[si],si).filter(x=>x.extra!==undefined).map(x=>x.on)",si)
    ok(L+"les deux lignes libres sont cochées",on==[True,True],on)
    await page.fill(f"#fl_{si}","amox"); await page.wait_for_timeout(300); await page.press(f"#fl_{si}","Enter"); await page.wait_for_timeout(400)
    ex2=await page.evaluate("(si)=>state.extra[si]||[]",si)
    ok(L+"« amox » + Entrée : première proposition (ligne complète)",len(ex2)==3 and ex2[2]!="Amox" and re.search(r"amox",ex2[2],re.I) and len(ex2[2])>12,ex2[2:] )
    # examen abrégé → proposition du catalogue ; texte avec deux-points → tel quel
    isi=await page.evaluate("()=>currentPack().s.findIndex(s=>s.k==='img')")
    if isi>=0:
        pick=await page.evaluate(r"""()=>{const c=catFor("img");const m=c.find(x=>/^Radiographie [a-zéèê]+ [a-zéèê]+$/i.test(x.n)&&x.a);if(!m)return null;const ab=norm(m.n).split(/[^a-z0-9]+/).filter(w=>w.length>3).map(w=>w.slice(0,4)).join(" ");return {n:m.n,a:m.a,ab};}""")
        if pick:
            await page.fill(f"#fl_{isi}",pick["ab"]); await page.wait_for_timeout(300); await page.press(f"#fl_{isi}","Enter"); await page.wait_for_timeout(400)
            exi=await page.evaluate("(si)=>state.extra[si]||[]",isi)
            ok(L+"imagerie : « %s » + Entrée → proposition « %s » (chaque mot abrège un mot du nom)"%(pick["ab"],pick["n"]),len(exi)==1 and exi[0]==pick["a"],exi)
        else: print("     (aucun examen de radiographie simple dans le catalogue : point non joué)")
        await page.fill(f"#fl_{isi}","Échographie demandée par le docteur traitant : foie et voies biliaires"); await page.wait_for_timeout(300); await page.press(f"#fl_{isi}","Enter"); await page.wait_for_timeout(400)
        exi2=await page.evaluate("(si)=>state.extra[si]||[]",isi)
        ok(L+"imagerie : phrase de plusieurs mots avec deux-points → ajoutée telle quelle",exi2 and exi2[-1]=="Échographie demandée par le docteur traitant : foie et voies biliaires",exi2)
    # ---- seconde fiche cliquée dans le catalogue : union, travail conservé ; × du bloc Sélection
    await page.fill("#q","lombalgie"); await page.wait_for_timeout(300); await page.locator("#res button.res",has_text="Lombalgie aiguë").first.click(); await page.wait_for_timeout(500)
    m=await page.evaluate(MERGE); si2=await page.evaluate("()=>currentPack().s.findIndex(s=>s.k==='med')")
    kept=await page.evaluate("(si)=>({lo:Object.values(state.lo).filter(v=>v===false).length,ex:(state.extra[si]||[]).length,doliOff:resolve(currentPack().s[si],si).some(x=>/^DOLIPRANE/.test(x.t)&&!x.on),sel:document.querySelector('#res .cat.sel')?document.querySelector('#res .cat.sel').textContent:''})",si2)
    ok(L+"clic sur « Lombalgie aiguë » : fiche réunie « Diverticulite + Lombalgie aiguë », bloc « Sélection (2) »",m["merged"] and m["n"]=="Diverticulite + Lombalgie aiguë" and kept["sel"].startswith("Sélection (2)"),(m["n"],kept["sel"]))
    ok(L+"après l'union : DOLIPRANE toujours décoché, 3 lignes libres toujours dans l'ordonnance, aucun doublon",kept["doliOff"] and kept["ex"]==3 and m["dupKeys"]==0 and m["missing"]==0,(kept,m["dupKeys"],m["missing"]))
    rms=page.locator("#res button.rm"); n=await rms.count()
    if n>=2: await rms.nth(1).click(); await page.wait_for_timeout(400)
    st=await page.evaluate("()=>({sel:state.sel,n:currentPack()?currentPack().n:'',ex:(state.extra[currentPack().s.findIndex(s=>s.k==='med')]||[]).length,doliOff:(()=>{const si=currentPack().s.findIndex(s=>s.k==='med');return resolve(currentPack().s[si],si).some(x=>/^DOLIPRANE/.test(x.t)&&!x.on);})()})")
    ok(L+"× sur Lombalgie dans le bloc Sélection : Diverticulite seule, DOLIPRANE décoché et lignes libres gardés",st["sel"]==iD and st["n"]=="Diverticulite" and st["ex"]==3 and st["doliOff"],st)
    # ---- 20/12/2026 : deux schémas d'un même médicament dans une fiche (colchicine de la crise et de la prévention, ds:true) survivent à l'union
    iG=await page.evaluate(FIND,"Crise de goutte")
    g=await page.evaluate("([a,b])=>{newPatient();state.patient='ESSAI Multi';state.pn='Multi';state.ddn='01/01/1960';state.sexe='m';state.sel=[a,b];CP_CACHE.key='';const p=currentPack();const si=p.s.findIndex(s=>s.k==='med');const R=resolve(p.s[si],si);return {n:p.n,col:R.filter(x=>/COLCHICINE OPOCALCIUM|COLCHIMAX/.test(x.t)).length,colOn:R.filter(x=>/COLCHICINE OPOCALCIUM|COLCHIMAX/.test(x.t)&&x.on).length,doli:R.filter(x=>/^DOLIPRANE 1 g comprimé/.test(x.t)).length,acupan:R.filter(x=>/^ACUPAN/.test(x.t)).length,dd:Object.values(ADAPT_NOTES).flat().filter(n=>/double/.test(n)).length};}",[iG,iL])
    ok(L+"Crise de goutte + Lombalgie aiguë : les 6 lignes de colchicine gardées (COLCHIMAX et sa dose réduite, colchicine seule et sa dose réduite, prévention, prévention réduite), 2 cochées (COLCHIMAX, prévention), DOLIPRANE et ACUPAN une seule fois, aucune note « en double »",g["col"]==6 and g["colOn"]==2 and g["doli"]==1 and g["acupan"]==1 and g["dd"]==0,g)
    # ---- courriers : une feuille par fiche ; aide-mémoire réuni
    two=await page.evaluate(r"""()=>{const L=[];PACKS.forEach((p,i)=>{if(p.s.some(s=>s.k==="let")&&p.s.some(s=>s.k==="memo")&&!/enfant|nourrisson/i.test(p.n))L.push(i);});
      if(L.length<2)return null;const a=L[0];const b=L.find(i=>i!==a&&PACKS[i].n!==PACKS[a].n);if(b==null)return null;newPatient();state.sel=[a,b];const p=currentPack();
      const lets=p.s.filter(s=>s.k==="let");const memo=p.s.filter(s=>s.k==="memo");return {a:PACKS[a].n,b:PACKS[b].n,lets:lets.length,letSrc:lets.map(s=>[...new Set(s.src)]),memo:memo.length,memoSrc:memo.length?[...new Set(memo[0].src)].length:0,order:p.s.map(s=>s.k)};}""")
    if two:
        ok(L+"deux fiches à courrier (%s + %s) : une feuille Courrier par fiche, un seul aide-mémoire réuni"%(two["a"][:22],two["b"][:22]),two["lets"]==2 and all(len(x)==1 for x in two["letSrc"]) and two["memo"]==1 and two["memoSrc"]==2,two)
        ok(L+"ordre des feuilles conservé (aide-mémoire en dernier, courriers côte à côte)",two["order"][-1]=="memo" and two["order"].index("let")+1==len(two["order"])-1-two["order"][::-1].index("let"),two["order"])
    else: print("     (pas deux fiches adultes à courrier et aide-mémoire : point non joué)")
    ok(L+"aucune erreur de page",not errs,errs[:3])
    await ctx.close()

async def main():
    srv=subprocess.Popen([sys.executable,"-m","http.server",str(PORT)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1.2)
    try:
        async with async_playwright() as p:
            b=await p.chromium.launch()
            await express(b); await complet(b)
            await b.close()
    finally:
        srv.terminate()
    n=sum(1 for r in results if r[1]); print(f"\n{n}/{len(results)} tests OK")
    with open(os.path.join(ROOT,"tests","resultats_multi_fiches.md"),"w",encoding="utf-8") as f:
        f.write("# Plusieurs fiches pour un même patient et lignes libres multiples (18/12/2026)\n\n")
        f.write(f"Résultat : {n}/{len(results)} tests OK — chromium, iPhone 375 × 812 (Express) et ordinateur 1280 × 900 (mode complet).\n\n")
        for name,c,info in results: f.write(("- OK — " if c else "- **ÉCHEC** — ")+name+("" if c else " — "+str(info)[:300])+"\n")
    sys.exit(0 if n==len(results) else 1)
asyncio.run(main())
