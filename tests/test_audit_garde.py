# -*- coding: utf-8 -*-
# 29/11/2026 — Audit de garde (autocritique de fin de garde) : carte en tête de « Fin de garde », écran d'audit (rythme,
# fiches et écarts, propositions appliquables, documents, IA et dictées, suivi d'une garde à l'autre, relecture IA
# facultative), entrée du menu ⋯ et de l'en-tête du journal. Données fictives injectées (journal, dossiers validés,
# ajouts appris, dictée). Ordinateur 1280 × 900 et iPhone 375 × 812. Lancer : python tests/test_audit_garde.py
import asyncio, os, subprocess, time, sys, json
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT=8854
UA="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
results=[]
def ok(name,cond,info=""):
    results.append((name,bool(cond),info)); print(("OK  " if cond else "FAIL"),name,"" if cond else str(info)[:600])
async def create(page,uid,xp=False):
    await page.add_init_script(f"try{{localStorage.setItem('sos_xpsug','true');localStorage.setItem('sos_xp','{'true' if xp else 'false'}')}}catch(e){{}}")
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
OMA="Otite moyenne aiguë — enfant"; GEA="Gastro-entérite — adulte"
# journal + dossiers validés fictifs de la garde du jour (horaires 14:05 → 18:40, heure de page réelle)
SEED=r"""(a)=>{const gk=gardeKey(Date.now());const base=new Date();base.setHours(14,5,0,0);let ts=base.getTime();if(gardeKey(ts)!==gk)ts=Date.now()-3*3600*1000;
  const mk=(i,patient,pack,lieu,dur,notes,extra)=>{const e=Object.assign({id:ts+"-"+i,ts:ts+i*40*60000,num:i+1,patient,nom:patient.split(" ")[0],prenom:patient.split(" ")[1]||"",ddn:"",age:extra&&extra.age!=null?extra.age:40,pack,lieu,ecg:false,km:"",extra:[],minus:[],dur,notes:notes||[]},extra||{});delete e.age2;JOURNAL.push(e);return e;};
  JOURNAL.length=0;
  const OMA=a.OMA,GEA=a.GEA;
  const e1=mk(0,"TESTUN Léo",OMA,"visite",18,["Ordonnance : + SPASFON LYOC 80 mg : 1 lyophilisat à laisser fondre sous la langue, jusqu'à 3 fois par jour si douleurs abdominales, pendant 5 jours (ajouté)","Ordonnance : − AERIUS (retiré pour ce patient)","Ordonnance : durée choisie par le médecin : 5 j (fiche : 10 j) — CLAMOXYL"],{age:1});
  const e2=mk(1,"TESTDEUX Mia",OMA,"visite",22,["Ordonnance : + SPASFON LYOC 80 mg : 1 lyophilisat à laisser fondre sous la langue, jusqu'à 3 fois par jour si douleurs abdominales, pendant 5 jours (ajouté)","Ordonnance : − AERIUS (retiré pour ce patient)"],{age:2});
  const e3=mk(2,"TESTTROIS Noa",OMA,"cabinet",12,[],{age:3});
  const e4=mk(3,"TESTQUATRE Paul",GEA,"visite",15,[],{at:{fait:true,j:5}});
  const e5=mk(4,"TESTCINQ Anne",GEA,"cabinet",9,[],{});
  const e6=mk(5,"TESTSIX Jean","Visite","visite",25,[],{});
  const e7=mk(6,"TESTSEPT Luc","Lombalgie aiguë","cabinet",11,[],{cert:{t:"x",j:0}});
  journalSave();
  const snap=(obs,more)=>Object.assign({obs:obs||{},aiLog:[],lettres:[],libre:{},extra:{},f:{}},more||{});
  VALID.hist=[
   {ts:e1.ts+60000,id:"a1",patient:e1.patient,nom:e1.nom,prenom:e1.prenom,pack:OMA,sheets:2,sent:true,cr:true,snap:snap({hist:"Fièvre 38,9 depuis 2 jours, otalgie droite, tympan droit rouge bombé, pas de détresse respiratoire, mange bien"})},
   {ts:e2.ts+60000,id:"a2",patient:e2.patient,nom:e2.nom,prenom:e2.prenom,pack:OMA,sheets:2,sent:true,cr:false,snap:snap({hist:"Otalgie gauche, fébrile, bon état général"},{aiLog:[{ts:Date.now(),f:"cr",quoi:"reformulation acceptée",detail:"x"}]})},
   {ts:e3.ts+60000,id:"a3",patient:e3.patient,nom:e3.nom,prenom:e3.prenom,pack:OMA,sheets:1,sent:true,cr:true,snap:snap({hist:"Température 38,2, tympans congestifs, prises alimentaires conservées, pas de signe de détresse respiratoire"})},
   {ts:e4.ts+60000,id:"a4",patient:e4.patient,nom:e4.nom,prenom:e4.prenom,pack:GEA,sheets:3,sent:true,cr:true,snap:snap({hist:"Diarrhée aiguë"},{lettres:[{txt:"Cher confrère, texte libre"}]})},
   {ts:e5.ts+60000,id:"a5",patient:e5.patient,nom:e5.nom,prenom:e5.prenom,pack:GEA,sheets:0,sent:false,cr:false,snap:snap({hist:"Vomissements"})},
   {ts:e6.ts+60000,id:"a6",patient:e6.patient,nom:e6.nom,prenom:e6.prenom,pack:"Visite",sheets:1,sent:true,cr:true,snap:snap({hist:"Visite"})},
   {ts:e7.ts+60000,id:"a7",patient:e7.patient,nom:e7.nom,prenom:e7.prenom,pack:"Lombalgie aiguë",sheets:2,sent:true,cr:true,snap:snap({hist:"Lumbago"})}];
  validSave();
  ORDO.pmod={};ORDO.learn={};ORDO.learn[OMA]={"SPASFON":{n:3,t:"SPASFON LYOC 80 mg : 1 lyophilisat à laisser fondre sous la langue, jusqu'à 3 fois par jour si douleurs abdominales, pendant 5 jours.",ts:Date.now()}};ordoSave();
  DICTH.length=0;DICTH.unshift({k:"t6",ts:e6.ts+120000,txt:"Monsieur se plaint de vertiges rotatoires depuis ce matin avec nausées",pat:"TS"});
  AUDIT.cache={};if(AUDIT.hist){Object.keys(AUDIT.hist).forEach(k=>delete AUDIT.hist[k]);}
  return {gk,n:JOURNAL.length,v:VALID.hist.length};}"""
async def run(b,mob,label):
    L=label+" : "
    ctx=await b.new_context(viewport={"width":375 if mob else 1280,"height":812 if mob else 900},device_scale_factor=2 if mob else 1,is_mobile=mob,has_touch=mob,user_agent=UA if mob else None)
    await ctx.route("**/*",lambda r:asyncio.ensure_future(r.continue_() if "localhost" in r.request.url else r.abort()))
    page=await ctx.new_page(); errs=[]; page.on("pageerror",lambda e:errs.append(str(e))); dialogs=[]; page.on("dialog",lambda d:(dialogs.append(d.message),asyncio.ensure_future(d.accept())))
    await create(page,"audit"+("m" if mob else "d"))
    seed=await page.evaluate(SEED,{"OMA":OMA,"GEA":GEA}); gk=seed["gk"]
    ok(L+"données fictives : 7 patients au journal, 7 dossiers validés",seed["n"]==7 and seed["v"]==7,seed)
    # ---- 1. Fin de garde : carte Autocritique préparée d'elle-même
    await page.evaluate("()=>{state.jg='';state.view='fin';render();}"); await page.wait_for_timeout(1500)
    card=page.locator(".aud-card").first
    ok(L+"Fin de garde : carte « Autocritique de la garde » en tête (7 dossiers, écarts, propositions, IA, sans fiche)",await card.count()==1 and "7 dossier" in await card.inner_text() and "proposition" in await card.inner_text() and "sans fiche" in await card.inner_text(),(await card.inner_text()) if await card.count() else "absente")
    await card.locator("[data-audit]").first.click(); await page.wait_for_timeout(600)
    ok(L+"« Voir l'audit » ouvre l'écran Audit de garde",await page.evaluate("state.view")=="audit" and await page.locator(".audit").count()==1)
    A=await page.evaluate("(gk)=>{const A=AUDIT.cache[gk];return A&&{n:A.n,vis:A.vis,cons:A.cons,avg:A.avg,ecarts:A.ecarts,props:A.props.map(p=>[p.k,p.pack,p.lab,p.n,p.tot||null]),fiches:Object.fromEntries(Object.entries(A.fiches).map(([k,f])=>[k,{n:f.n,add:f.add,rm:f.rm,dur:f.dur,chkN:f.chkN,chk:f.chk,prev:f.prev}])),docs:A.docs,ia:{doss:A.ia.doss,dict:A.ia.dict,sans:A.ia.sans},atRef:A.atRef};}",gk)
    ok(L+"rythme : 7 patients (4 visites, 3 consultations), temps moyen 16 min",A and A["n"]==7 and A["vis"]==4 and A["cons"]==3 and A["avg"]==16,A and {k:A[k] for k in ("n","vis","cons","avg")})
    f=A["fiches"].get(OMA) if A else None
    ok(L+"fiche Otite : 3 dossiers, écarts + SPASFON ×2, − AERIUS ×2, durée CLAMOXYL 5 j (fiche 10 j), durée prévue 15 min",f and f["n"]==3 and list(f["add"].values())==[2] and f["rm"]=={"AERIUS":2} and any("5 j (fiche 10 j)" in k for k in f["dur"]) and f["prev"]==15,f)
    ok(L+"liste de vérification du mémo retrouvée dans l'observation (indicatif) : 3 dossiers évalués, « aspect des deux tympans » non retrouvé 1 fois (racine « tympan »), mastoïdite et allergie 3 fois",f and f["chkN"]==3 and f["chk"].get("aspect des deux tympans")==1 and f["chk"].get("mastoïdite")==3 and f["chk"].get("allergie")==3,f and (f["chkN"],f["chk"]))
    gf=A["fiches"].get(GEA) if A else None
    ok(L+"liste de vérification : une parenthèse n'est pas coupée (« traitements en cours (diurétiques, IEC, metformine) » reste un seul élément)",gf and any(k.startswith("traitements en cours (diurétiques") and k.endswith("metformine)") for k in gf["chk"]),gf and list(gf["chk"]))
    ok(L+"écarts comptés : 5 (2 ajouts, 2 retraits, 1 durée)",A and A["ecarts"]==5,A and A["ecarts"])
    ok(L+"propositions : ajouter SPASFON par défaut (2 cette garde, 3 au total) et retirer AERIUS par défaut (2 fois)",A and sorted(p[0] for p in A["props"])==["add","rm"] and all(p[1]==OMA for p in A["props"]) and any(p[0]=="add" and p[2].startswith("SPASFON") and p[3]==2 and p[4]==3 for p in A["props"]) and any(p[0]=="rm" and p[2]=="AERIUS" and p[3]==2 for p in A["props"]),A and A["props"])
    d=A["docs"] if A else {}
    ok(L+"documents : 11 feuilles, 6 envois, compte rendu copié 5/7, 1 courrier avec texte libre, 1 certificat, 1 arrêt, 1 validé sans impression",d.get("sheets")==11 and d.get("sent")==6 and d.get("cr")==5 and d.get("let")==1 and d.get("letFree")==1 and d.get("cert")==1 and len(d.get("at",[]))==1 and d.get("none")==1,d)
    ok(L+"arrêt de travail hors référentiel : Gastro-entérite 5 j (référentiel 3 j, convention du médecin)",A and A["atRef"]==[{"pack":GEA,"j":5,"ref":"3"}],A and A["atRef"])
    ok(L+"IA et dictées : 1 dossier avec IA sur 7, 1 dictée, 1 dossier sans fiche avec le motif dicté (« vertiges rotatoires… »)",A and A["ia"]["doss"]==1 and A["ia"]["dict"]==1 and len(A["ia"]["sans"])==1 and "vertiges" in A["ia"]["sans"][0]["motif"],A and A["ia"])
    txt=await page.locator(".audit").inner_text()
    ok(L+"écran : sections Rythme, Fiches et écarts, Propositions, Documents, IA et dictées, D'une garde à l'autre, Relecture IA",all(s in txt for s in ["Rythme","Fiches et écarts","Propositions","Documents","IA et dictées","D'une garde à l'autre","Relecture IA du bilan"]) and "Arrêts hors référentiel" in txt and "vertiges" in txt,txt[:300])
    # ---- 2. appliquer les propositions → mémoire « mes ajouts / mes retraits » de la fiche
    btn=page.locator("[data-audapply]")
    n0=await btn.count(); await btn.first.scroll_into_view_if_needed(); await btn.first.click(); await page.wait_for_timeout(500); await page.locator("[data-audapply]").first.scroll_into_view_if_needed(); await page.locator("[data-audapply]").first.click(); await page.wait_for_timeout(500)
    pm=await page.evaluate("(p)=>ORDO.pmod[p]",OMA)
    ok(L+"« Appliquer » ×2 : retrait AERIUS et ajout SPASFON inscrits par défaut dans la fiche, propositions épuisées",n0==2 and pm and len(pm.get("rm",[]))==1 and "aerius" in pm["rm"][0] and len(pm.get("add",[]))==1 and pm["add"][0].startswith("SPASFON LYOC 80 mg") and await page.locator("[data-audapply]").count()==0,pm)
    eff=await page.evaluate("(p)=>{newPatient();Object.assign(state,{patient:'TEST Enfant',ddn:'01/06/2024',poids:'11',sexe:'f'});state.view='';state.sel=PACKS.findIndex(x=>x.n===p);render();const sh=currentPack().s.findIndex(s=>s.k==='med');const R=resolve(currentPack().s[sh],sh);return {aer:R.filter(x=>/^AERIUS/.test(x.t)).map(x=>[x.on,!!x.prm]),def:R.filter(x=>x.pdef).map(x=>[x.t.slice(0,30),x.on])};}",OMA)
    ok(L+"fiche Otite ouverte ensuite : AERIUS décoché par défaut (retrait), SPASFON LYOC 80 mg ajouté par défaut et coché",eff and eff["aer"]==[[False,True]] and len(eff["def"])==1 and eff["def"][0][0].startswith("SPASFON LYOC 80 mg") and eff["def"][0][1] is True,eff)
    # ---- 3. texte copié, historique d'une garde à l'autre
    t=await page.evaluate("(gk)=>auditText(AUDIT.cache[gk],false)",gk)
    ok(L+"« Copier l'audit » : texte complet (rythme, fiches, propositions, documents, arrêts, IA, motif sans fiche)",all(s in t for s in ["Audit de garde","Patients : 7","Otite moyenne aiguë — enfant : 3 dossier","Documents : 11 feuille","Arrêts hors référentiel","IA : 1 dossier","vertiges"]),t[:400])
    tai=await page.evaluate("(gk)=>auditText(AUDIT.cache[gk],true)",gk)
    ok(L+"texte pour l'IA : mêmes chiffres, sans le motif dicté ni le code de dossier (aucune identité, aucun texte de patient)","vertiges" not in tai and "TEST" not in tai and "Patients : 7" in tai,tai[-200:])
    h=await page.evaluate("(gk)=>AUDIT.hist[gk]&&[AUDIT.hist[gk].n,AUDIT.hist[gk].ecarts,AUDIT.hist[gk].ia,AUDIT.hist[gk].sans]",gk)
    ok(L+"suivi enregistré pour cette garde (sos_audit) : 7 patients, 5 écarts, IA 1, sans fiche 1",h==[7,5,1,1],h)
    await page.evaluate("()=>{AUDIT.hist['2026-11-20']={ts:1,n:10,vis:6,avg:19,ecarts:12,ia:4,dict:5,sans:2,props:3};auditSave();state.view='audit';render();}"); await page.wait_for_timeout(400)
    tab=page.locator(".aud-hist").first
    ok(L+"« D'une garde à l'autre » : tableau avec la garde précédente (10 patients, 12 écarts, IA 4/10) et la garde du jour",await page.locator(".audit .aud-hist").count()==1 and "12" in await tab.inner_text() and "4/10" in await tab.inner_text() and "1/7" in await tab.inner_text(),await tab.inner_text())
    # ---- 4. relecture IA : sans clé, rien ne part (message), aucune erreur
    dialogs.clear(); await page.locator("#au_ai").click(); await page.wait_for_timeout(600)
    ok(L+"« Relecture IA du bilan » sans clé API : message « IA coupée », rien n'est envoyé",any("IA coupée" in m for m in dialogs) and await page.locator("#aisend").count()==0,dialogs)
    # réponse IA simulée : affichée et enregistrée
    await page.evaluate("(gk)=>{AUDIT.hist[gk].ai={ts:Date.now(),j:{lecons:['Leçon un.','Leçon deux.'],fiches:[{fiche:'Otite moyenne aiguë — enfant',proposition:'Décocher AERIUS par défaut ?'}],organisation:['Temps moyen 16 min.'],priorite:'Tracer les tympans.'}};auditSave();render();}",gk); await page.wait_for_timeout(300)
    ai=await page.locator(".aud-ai").inner_text()
    ok(L+"réponse IA (simulée) affichée : leçons, fiches, organisation, priorité",all(s in ai for s in ["Leçon un.","Décocher AERIUS","16 min","Tracer les tympans"]),ai[:200])
    # ---- 5. entrées : menu ⋯ (téléphone) ou en-tête du journal (ordinateur)
    await page.evaluate("()=>{state.view='';render();}"); await page.wait_for_timeout(400)
    if mob:
        await page.locator("#more_btn").click(); await page.wait_for_timeout(300); mb=page.locator("#jmenu [data-audit]").first
        ok(L+"menu ⋯ : « Audit de garde (autocritique) »",await mb.count()==1 and "Audit de garde" in await mb.inner_text()); await mb.click(); await page.wait_for_timeout(500)
    else:
        await page.evaluate("()=>{state.view='journal';render();}"); await page.wait_for_timeout(400); jb=page.locator("#main [data-audit]").first
        ok(L+"en-tête du journal : bouton « Audit »",await jb.count()==1 and (await jb.inner_text()).strip()=="Audit"); await jb.click(); await page.wait_for_timeout(500)
    ok(L+"l'entrée ouvre l'écran Audit de garde",await page.evaluate("state.view")=="audit" and await page.locator(".audit").count()==1)
    await page.locator("#au_back").click(); await page.wait_for_timeout(300)
    ok(L+"« ← Fin de garde » revient à l'écran Fin de garde",await page.evaluate("state.view")=="fin")
    ok(L+"aucune erreur JS",not errs,errs[:2])
    await ctx.close()
async def main():
    srv=subprocess.Popen([sys.executable,"-m","http.server",str(PORT)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b=await p.chromium.launch()
            await run(b,False,"ordinateur"); await run(b,True,"iPhone")
            await b.close()
    finally: srv.terminate()
    n=sum(1 for r in results if r[1]); print(f"\n{n}/{len(results)} tests OK")
    open(os.path.join(ROOT,"tests","resultats_audit_garde.md"),"w",encoding="utf-8").write("# Audit de garde — autocritique de fin de garde (29/11/2026)\n\n"+"\n".join(f"- {'OK' if r[1] else 'ÉCHEC'} — {r[0]}"+("" if r[1] else f" — {str(r[2])[:300]}") for r in results)+"\n")
    sys.exit(0 if n==len(results) else 1)
asyncio.run(main())
