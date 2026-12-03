# -*- coding: utf-8 -*-
# Tests du 03/12/2026 — antibiotiques : première intention cochée, alternatives visibles (2e, 3e, 4e), bascule automatique selon la case
# « allergie aux pénicillines » (sans ou avec gravité), la grossesse et les allergies notées ; toucher d'un antibiotique contre-indiqué dans un
# groupe → premier membre adapté sélectionné (vue complète et Express) ; partie 2 : nouvelles alternatives sourcées (Lyme, pneumopathie de l'enfant,
# dermohypodermite, méningocoque, cystite, morsure, abcès, mastite), gabarits {mgpk} gélules et {mg:…|0}, règles grossesse au libellé du CRAT.
# iPhone 375 × 812 tactile (Express et mode complet) et ordinateur.
# Patients fictifs. Lancer : python tests/test_atb_alternatives.py
import asyncio, os, re, subprocess, time, sys, datetime
from playwright.async_api import async_playwright
sys.stdout.reconfigure(encoding="utf-8")
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT=os.path.join(ROOT,"tests","captures")
PORT=8862
results=[]
def ok(name,cond,info=""):
    results.append((name,bool(cond),info)); print(("OK  " if cond else "FAIL"),name,"" if cond else str(info)[:600])
def years_ago(n):
    t=datetime.date.today(); return f"{min(t.day,28):02d}/{t.month:02d}/{t.year-n}"
async def unlock(page,uid,xp):
    await page.add_init_script(f"try{{localStorage.setItem('sos_xpsug','true');localStorage.setItem('sos_xp','{'true' if xp else 'false'}')}}catch(e){{}}")
    await page.goto(f"http://localhost:{PORT}/index.html"); await page.wait_for_selector("#uid",timeout=15000)
    await page.fill("#uid",uid); await page.fill("#pin1","1234"); await page.fill("#pin2","1234")
    await page.click("#pin_ok"); await page.wait_for_selector("#rec_ack",timeout=15000); await page.check("#rec_ack"); await page.click("#rec_done")
    try:
        await page.wait_for_selector("#id_demo",timeout=8000); await page.click("#id_demo")
    except Exception: pass
    await page.wait_for_selector("#lock",state="detached",timeout=15000); await page.wait_for_timeout(700)
SET="""(a)=>{newPatient();Object.assign(state,{patient:a.pat||'DURAND Camille',ddn:a.ddn||'',poids:a.poids||'',sexe:a.sexe||'f'});if(a.allergie)state.allergie=true;if(a.grave!==undefined)state.allergieGrave=a.grave;if(a.grossesse){state.grossesse=true;state.sexe='f';}if(a.allergies){state.allergies=a.allergies.slice();}state.cot.lieu='cabinet';state.cot.auto=false;state.view='';state.sel=PACKS.findIndex(p=>p.n===a.n);render();return state.sel;}"""
MEDS="""()=>{const p=currentPack();const out=[];p.s.forEach((sh,si)=>{if(sh.k!=='med')return;resolve(sh,si).forEach(x=>out.push({si,key:x.key,t:String(x.t).replace(/^(\\{[^}]*\\})+/,'').slice(0,70),s:x.fill.s,on:!!x.on,miss:x.fill.miss,grp:x.grp||'',opt:!!x.opt,atb:x.fill.atb||''}));});return out;}"""
NOTES="""()=>Object.values(ADAPT_NOTES).flat()"""
XPV="""()=>[...document.querySelectorAll('.xp-ordo .xp-med')].map(e=>({t:e.textContent.trim().slice(0,60),on:!e.classList.contains('off'),xk:e.dataset.xk}))"""
XPO="""()=>[...document.querySelectorAll('.xp-ordo .xp-optl')].map(e=>({t:e.textContent.trim().slice(0,60),xk:e.dataset.xk}))"""
def atbs(M): return [m for m in M if m["atb"] and m["grp"]=="atb"]
def first_on(M):
    on=[m for m in M if m["on"] and m["atb"]]; return on[0]["t"] if on else ""
async def shot(page,name,sel=None):
    try:
        if sel: await page.evaluate("(s)=>{const e=document.querySelector(s);if(e)e.scrollIntoView({block:'center'});}",sel); await page.wait_for_timeout(250)
        await page.screenshot(path=os.path.join(OUT,name))
    except Exception as e: print("capture",name,e)
async def setp(page,**a):
    await page.evaluate(SET,a); await page.wait_for_timeout(300); return await page.evaluate(MEDS)
async def run(b,w,h,xp,label):
    mob=w<500; tag=label.replace(" ","-"); L=label+" : "
    ctx=await b.new_context(viewport={"width":w,"height":h},device_scale_factor=2 if mob else 1,is_mobile=mob,has_touch=mob)
    await ctx.route("**/*",lambda r:asyncio.ensure_future(r.continue_() if "localhost" in r.request.url else r.abort()))
    page=await ctx.new_page(); errors=[]; page.on("pageerror",lambda e:errors.append(str(e))); page.on("dialog",lambda d:asyncio.ensure_future(d.accept()))
    await unlock(page,("alt"+tag)[:12],xp)
    # ---------- 1. Angine adulte : première intention cochée, alternatives visibles ----------
    M=await setp(page,n="Angine — adulte (TROD positif)",ddn=years_ago(30))
    A=atbs(M); ok(L+"Angine adulte : CLAMOXYL coché d'office, au moins 3 autres propositions dessous",first_on(M).startswith("CLAMOXYL") and len(A)>=4 and sum(1 for m in A if m["on"])==1,[(m["t"][:18],m["on"]) for m in A])
    if xp and mob:
        V=await page.evaluate(XPV); O=await page.evaluate(XPO)
        ok(L+"Express : alternatives du groupe antibiotique visibles sous l'ordonnance (pas sous « Options du pack »)",sum(1 for v in V if any(k in v["t"] for k in ("ORELOX","ZINNAT","ZECLAR")))>=3 and not any("ORELOX" in o["t"] for o in O),(V,O))
    # allergie aux pénicillines sans gravité → cefpodoxime ; avec gravité → clarithromycine
    M=await setp(page,n="Angine — adulte (TROD positif)",ddn=years_ago(30),allergie=True,grave=False)
    ok(L+"Angine adulte, allergie sans gravité : ORELOX sélectionné à la place de CLAMOXYL, note « écarté → sélectionné »",first_on(M).startswith("ORELOX") and any("écarté" in n and "ORELOX" in n for n in await page.evaluate(NOTES)),(first_on(M),await page.evaluate(NOTES)))
    if xp and mob:
        ok(L+"Express : la note « CLAMOXYL écarté … → ORELOX sélectionné » est affichée sous l'ordonnance",await page.locator(".xp-ordo .xp-adapt").count()==1 and "ORELOX" in await page.locator(".xp-ordo .xp-adapt").inner_text(),await page.locator(".xp-ordo .xp-adapt").count())
        await shot(page,f"atb-alt-angine-allergie-{tag}.png",".xp-ordo")
    M=await setp(page,n="Angine — adulte (TROD positif)",ddn=years_ago(30),allergie=True,grave=True)
    ok(L+"Angine adulte, allergie grave : céphalosporines écartées, ZECLAR sélectionné",first_on(M).startswith("ZECLAR"),first_on(M))
    # allergie notée (liste) sans case cochée : « Pénicillines » notée → même bascule ; « Macrolides » notée + allergie grave → aucun adapté : CLAMOXYL reste coché, alerte
    M=await setp(page,n="Angine — adulte (TROD positif)",ddn=years_ago(30),allergies=["Pénicillines"])
    ok(L+"Angine adulte, allergie notée « Pénicillines » (sans case) : bascule vers ORELOX",first_on(M).startswith("ORELOX"),first_on(M))
    M=await setp(page,n="Angine — adulte (TROD positif)",ddn=years_ago(30),allergies=["Céphalosporines"],allergie=True,grave=False)
    ok(L+"Angine adulte, allergie pénicilline + céphalosporines notée : ZECLAR sélectionné",first_on(M).startswith("ZECLAR"),first_on(M))
    # ---------- 2. Scarlatine : anciennes alternatives cachées rendues visibles ----------
    M=await setp(page,n="Scarlatine — enfant",ddn=years_ago(6),poids="20")
    A=atbs(M); ok(L+"Scarlatine 6 ans 20 kg : CLAMOXYL coché, ORELOX / ZECLAR visibles, ZITHROMAX en option (plus de ZINNAT : retiré par la HAS en 2025)",first_on(M).startswith("CLAMOXYL") and [m["t"][:7] for m in A]==["CLAMOXY","ORELOX ","ZECLAR ","ZITHROM"] and A[3]["opt"],[(m["t"][:12],m["on"],m["opt"]) for m in A])
    cl=[m for m in A if m["t"].startswith("CLAMOXYL")][0]
    ok(L+"Scarlatine : amoxicilline 20 kg = 5 ml matin et soir pendant 6 jours","5 ml matin et soir pendant 6 jours" in cl["s"],cl["s"])
    M=await setp(page,n="Scarlatine — enfant",ddn=years_ago(6),poids="20",allergie=True,grave=False)
    ok(L+"Scarlatine, allergie sans gravité : ORELOX sélectionné, 5 jours",first_on(M).startswith("ORELOX") and "pendant 5 jours" in [m for m in M if m["on"] and m["atb"]][0]["s"],[(m["t"][:12],m["s"][-40:]) for m in M if m["on"] and m["atb"]])
    M=await setp(page,n="Scarlatine — enfant",ddn=years_ago(6),poids="20",allergie=True,grave=True)
    ok(L+"Scarlatine, allergie grave : ZECLAR sélectionné, 5 jours",first_on(M).startswith("ZECLAR") and "pendant 5 jours" in [m for m in M if m["on"] and m["atb"]][0]["s"],[(m["t"][:12],m["s"][-40:]) for m in M if m["on"] and m["atb"]])
    # ---------- 3. Plaie infectée : alternatives AUGM_ALT visibles ----------
    M=await setp(page,n="Plaie infectée — soins et pansement",ddn=years_ago(40))
    A=atbs(M); ok(L+"Plaie infectée adulte : AUGMENTIN coché, PYOSTACINE / DALACINE / BACTRIM visibles",first_on(M).startswith("AUGMENTIN 1 g") and sum(1 for m in A if m["t"][:9] in ("PYOSTACIN","DALACINE ","BACTRIM F"))==3,[m["t"][:14] for m in A])
    M=await setp(page,n="Plaie infectée — soins et pansement",ddn=years_ago(40),allergie=True,grave=True)
    ok(L+"Plaie infectée, allergie grave : PYOSTACINE sélectionnée",first_on(M).startswith("PYOSTACINE 500"),first_on(M))
    M=await setp(page,n="Plaie infectée — soins et pansement",ddn=years_ago(8),poids="25",allergie=True,grave=True)
    ok(L+"Plaie infectée enfant 8 ans allergique : PYOSTACINE 250 mg (à partir de 6 ans) sélectionnée, pas une ligne adulte",first_on(M).startswith("PYOSTACINE 250"),first_on(M))
    # ---------- 4. Groupe en option (abcès dentaire) : toucher CLAMOXYL chez un allergique → ZECLAR, second toucher → CLAMOXYL ----------
    M=await setp(page,n="Douleur dentaire — abcès",ddn=years_ago(30),allergie=True,grave=True)
    ok(L+"Abcès dentaire allergique : aucun antibiotique coché d'office (groupe en option)",not first_on(M),first_on(M))
    cl=[m for m in M if m["t"].startswith("CLAMOXYL")][0]
    if xp and mob:
        await page.evaluate("()=>{XP.opts=true;render();}"); await page.wait_for_timeout(250)
        el=page.locator(f'.xp-ordo [data-xk="{cl["si"]}|{cl["key"]}"]').first; await el.scroll_into_view_if_needed(); await el.tap(); await page.wait_for_timeout(400)
    else:
        await page.locator(f'input[data-grp][data-key="{cl["key"]}"]').first.click(); await page.wait_for_timeout(400)
    M=await page.evaluate(MEDS)
    ok(L+"toucher CLAMOXYL (contre-indiqué) : ZECLAR sélectionné à sa place, message affiché",first_on(M).startswith("ZECLAR") and "écarté" in await page.evaluate("()=>(document.getElementById('toast')||{}).textContent||''"),(first_on(M),await page.evaluate("()=>(document.getElementById('toast')||{}).textContent||''")))
    if xp and mob:
        el=page.locator(f'.xp-ordo [data-xk="{cl["si"]}|{cl["key"]}"]').first; await el.scroll_into_view_if_needed(); await el.tap(); await page.wait_for_timeout(400)
    else:
        await page.locator(f'input[data-grp][data-key="{cl["key"]}"]').first.click(); await page.wait_for_timeout(400)
    M=await page.evaluate(MEDS)
    ok(L+"second toucher : CLAMOXYL imposé par le médecin",first_on(M).startswith("CLAMOXYL"),first_on(M))
    # ---------- 5. Grossesse : érythème migrant, doxycycline écartée → amoxicilline ----------
    M=await setp(page,n="Érythème migrant (Lyme précoce)",ddn=years_ago(30),grossesse=True)
    on=[m for m in M if m["on"] and m["atb"]]
    ok(L+"Érythème migrant, grossesse : DOXYCYCLINE écartée, CLAMOXYL 1 g 3 fois par jour 14 jours sélectionné",len(on)==1 and on[0]["s"].startswith("CLAMOXYL 1 g comprimé : 1 comprimé 3 fois par jour pendant 14 jours") and not any(m["on"] for m in M if m["t"].startswith("DOXY")),[(m["t"][:12],m["on"],m["s"][:60]) for m in M if m["atb"]])
    # ---------- 6. Partie 2 (03/12) : nouvelles alternatives, gabarits, règles d'âge et de grossesse ----------
    # Érythème migrant, adulte sans date de naissance ni poids : la ligne amoxicilline est remplie (forme adulte, plus de ligne brute) et l'azithromycine HAS 2025 est visible
    M=await setp(page,n="Érythème migrant (Lyme précoce)")
    cl=[m for m in M if m["s"].startswith("CLAMOXYL")]; az=[m for m in M if m["s"].startswith(("AZITHROMYCINE","ZITHROMAX"))]
    ok(L+"Érythème migrant sans poids : CLAMOXYL 1 g 3 fois par jour rempli (plus de ligne brute), azithromycine 3e intention visible (4 comprimés le 1er jour), non cochée",bool(cl) and cl[0]["s"].startswith("CLAMOXYL 1 g comprimé : 1 comprimé 3 fois par jour pendant 14 jours") and "poids" not in cl[0]["miss"] and bool(az) and "4 comprimés en une prise le 1er jour" in az[0]["s"] and not az[0]["on"],([c["s"][:80] for c in cl],[c["miss"] for c in cl],[a["s"][:70] for a in az]))
    M=await setp(page,n="Érythème migrant (Lyme précoce)",ddn=years_ago(6),poids="20",allergie=True,grave=False)
    on=[m for m in M if m["on"] and m["atb"]]
    ok(L+"Érythème migrant 6 ans 20 kg allergique : doxycycline et amoxicilline écartées, ZITHROMAX enfant 5 jours sélectionné",len(on)==1 and on[0]["s"].startswith("ZITHROMAX") and "pendant 5 jours" in on[0]["s"],[(m["t"][:12],m["on"],m["s"][:70]) for m in M if m["atb"]])
    if on: print("     →",on[0]["s"][:110])
    # Pneumopathie enfant 4 ans 16 kg : CLAMOXYL coché ; allergie sans gravité → ceftriaxone IM 800 mg (50 mg/kg) ; allergie grave → ZECLAR
    M=await setp(page,n="Pneumopathie aiguë — enfant",ddn=years_ago(4),poids="16")
    A=atbs(M); ok(L+"Pneumopathie enfant 16 kg : CLAMOXYL coché, ROCÉPHINE / ZECLAR / ZITHROMAX visibles",first_on(M).startswith("CLAMOXYL") and sum(1 for m in A if m["t"][:6] in ("ROCÉPH","ZECLAR","ZITHRO"))==3,[m["t"][:10] for m in A])
    M=await setp(page,n="Pneumopathie aiguë — enfant",ddn=years_ago(4),poids="16",allergie=True,grave=False)
    on=[m for m in M if m["on"] and m["atb"]]
    ok(L+"Pneumopathie enfant allergique sans gravité : ceftriaxone IM 800 mg (50 mg/kg) sélectionnée, dose en mg seule",len(on)==1 and on[0]["s"].startswith("ROCÉPHINE") and "800 mg en 1 injection intramusculaire" in on[0]["s"] and "comprimé" not in on[0]["s"],[(m["t"][:12],m["on"],m["s"][:120]) for m in M if m["atb"]])
    M=await setp(page,n="Pneumopathie aiguë — enfant",ddn=years_ago(4),poids="16",allergie=True,grave=True)
    ok(L+"Pneumopathie enfant allergie grave : céphalosporine écartée, ZECLAR sélectionné",first_on(M).startswith("ZECLAR"),first_on(M))
    # Dermohypodermite enfant : 3 ans 14 kg allergique → DALACINE (gélules à partir de 6 ans) écartée pour l'âge, BACTRIM sélectionné ; 8 ans 25 kg → DALACINE 150 mg (2 gélules) 3 fois par jour
    M=await setp(page,n="Dermohypodermite — enfant",ddn=years_ago(3),poids="14",allergie=True,grave=False)
    on=[m for m in M if m["on"] and m["atb"]]
    ok(L+"Dermohypodermite 3 ans allergique : DALACINE gélules (dès 6 ans) écartée pour l'âge, BACTRIM sélectionné",len(on)==1 and on[0]["s"].startswith("BACTRIM"),[(m["t"][:12],m["on"],m["miss"]) for m in M if m["atb"]])
    M=await setp(page,n="Dermohypodermite — enfant",ddn=years_ago(8),poids="25",allergie=True,grave=False)
    on=[m for m in M if m["on"] and m["atb"]]
    ok(L+"Dermohypodermite 8 ans 25 kg allergique : DALACINE 150 mg (2 gélules) 3 fois par jour sélectionnée",len(on)==1 and on[0]["s"].startswith("DALACINE 75 mg gélule") and "150 mg (2 gélules) 3 fois par jour" in on[0]["s"],[(m["t"][:12],m["on"],m["s"][:90]) for m in M if m["atb"]])
    # Méningocoque : CIFLOX coché ; ceftriaxone IM dose unique visible : adulte 250 mg (1 ml), enfant 5 ans 125 mg (0,5 ml)
    M=await setp(page,n="Méningocoque — prophylaxie des contacts",ddn=years_ago(30))
    on=[m for m in M if m["on"] and m["atb"]]; ce=[m for m in M if m["s"].startswith("CEFTRIAXONE")]
    ok(L+"Méningocoque adulte : CIFLOX coché, ceftriaxone 250 mg (1 ml) IM en dose unique visible et non cochée",bool(on) and on[0]["s"].startswith("CIFLOX") and bool(ce) and "250 mg, soit 1 ml" in ce[0]["s"] and not ce[0]["on"],([o["s"][:50] for o in on],[c["s"][:90] for c in ce]))
    M=await setp(page,n="Méningocoque — prophylaxie des contacts",ddn=years_ago(5),poids="18")
    ce=[m for m in M if m["s"].startswith("CEFTRIAXONE")]
    ok(L+"Méningocoque enfant 5 ans : ceftriaxone 125 mg (0,5 ml)",bool(ce) and "125 mg, soit 0,5 ml" in ce[0]["s"],[c["s"][:90] for c in ce])
    # Cystite simple : MONURIL coché, SELEXID 200 mg 2 comprimés matin et soir 3 jours visible, plus aucun « SELEXID 400 »
    M=await setp(page,n="Cystite simple — femme",ddn=years_ago(30))
    se=[m for m in M if m["t"].startswith("SELEXID")]
    ok(L+"Cystite simple : MONURIL coché, SELEXID 200 mg (2 comprimés matin et soir, 3 jours) visible, aucun SELEXID 400 mg",first_on(M).startswith("MONURIL") and bool(se) and se[0]["s"].startswith("SELEXID 200 mg comprimé (pivmécillinam) : 2 comprimés matin et soir") and "pendant 3 jours" in se[0]["s"] and not any("SELEXID 400" in m["s"] for m in M),(first_on(M),[m["s"][:70] for m in se]))
    # Morsure, femme enceinte allergique : AUGMENTIN (allergie) et doxycycline (CRAT) écartés → PYOSTACINE 500 sélectionnée ; les règles grossesse portent le libellé du CRAT
    M=await setp(page,n="Morsure animale (chien, chat, humain)",ddn=years_ago(30),grossesse=True,allergie=True,grave=False)
    on=[m for m in M if m["on"] and m["atb"]]
    ok(L+"Morsure, femme enceinte allergique : AUGMENTIN et doxycycline écartés, PYOSTACINE 500 sélectionnée",len(on)==1 and on[0]["s"].startswith("PYOSTACINE 500"),[(m["t"][:12],m["on"]) for m in M if m["atb"]])
    ci=await page.evaluate("()=>({doxy:lineCI('DOXYCYCLINE 100 mg comprimé : 1 comprimé matin et soir'),flagyl:lineCI('FLAGYL 500 mg comprimé : 1 comprimé 3 fois par jour'),bactrim:lineCI('BACTRIM FORTE comprimé : 1 comprimé matin et soir'),fura:lineCI('FURADANTINE 50 mg gélule : 2 gélules 3 fois par jour'),lab:PREG_RULES.filter(r=>r[0].test('DOXYCYCLINE')).map(r=>r[1])})")
    ok(L+"grossesse : doxycycline, cotrimoxazole et nitrofurantoïne écartés (libellés CRAT), métronidazole possible",ci["doxy"]==["grossesse"] and ci["bactrim"]==["grossesse"] and ci["fura"]==["grossesse"] and ci["flagyl"]==[] and any("CRAT 2024" in x for x in ci["lab"]),ci)
    # Abcès cutané incisé : alternatives cachées devenues visibles, 5 jours (HAS 2019), rien coché d'office (antibiotique non systématique)
    M=await setp(page,n="Abcès cutané incisé et méché",ddn=years_ago(40))
    A=atbs(M); alt=[m for m in A if m["t"].startswith(("DALACINE 300","PYOSTACINE 500"))]
    ok(L+"Abcès cutané incisé : DALACINE et PYOSTACINE 5 jours visibles en option, rien coché d'office",not first_on(M) and len(alt)==2 and all("pendant 5 jours" in m["s"] and m["opt"] for m in alt),[(m["t"][:14],m["on"],m["opt"]) for m in A])
    # Mastite : KEFORAL en option, non coché
    M=await setp(page,n="Allaitement — crevasses, engorgement, mastite",ddn=years_ago(30))
    ke=[m for m in M if m["t"].startswith("KEFORAL")]
    ok(L+"Mastite : KEFORAL 1 g (céfalexine) visible en option, non coché",bool(ke) and ke[0]["opt"] and not ke[0]["on"],[(m["t"][:12],m["on"],m["opt"]) for m in M if m["atb"]])
    # Plaie simple enfant, mode à risque : plus de suspension DALACINE (inexistante en France), gélules à partir de 6 ans
    M=await setp(page,n="Plaie simple / suture — enfant",ddn=years_ago(8),poids="25")
    await page.evaluate("()=>{state.risk='r';render();}"); await page.wait_for_timeout(250); M=await page.evaluate(MEDS)
    da=[m for m in M if "DALACINE" in m["s"]]
    ok(L+"Plaie simple enfant (à risque) : DALACINE 75 mg gélule au poids (2 gélules), plus de suspension 75 mg/5 ml",bool(da) and not any("75 mg/5 ml" in m["s"] for m in M) and "150 mg (2 gélules)" in da[0]["s"],[m["s"][:80] for m in da])
    ok(L+"aucune erreur JS",not errors,errors[:3])
    await ctx.close()
async def main():
    srv=subprocess.Popen([sys.executable,"-m","http.server",str(PORT)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b=await p.chromium.launch()
            for (w,h,xp,label) in [(375,812,True,"iPhone Express"),(375,812,False,"iPhone mode complet"),(1280,900,False,"ordinateur")]:
                await run(b,w,h,xp,label)
            await b.close()
    finally: srv.terminate()
    n=sum(1 for r in results if r[1]); print(f"\n{n}/{len(results)} tests OK")
    open(os.path.join(ROOT,"tests","resultats_atb_alternatives.md"),"w",encoding="utf-8").write("# Tests antibiotiques — alternatives visibles et bascule (03/12/2026)\n\n"+"\n".join(f"- {'OK' if r[1] else 'ÉCHEC'} — {r[0]}{(' — '+str(r[2])[:300]) if not r[1] else ''}" for r in results)+f"\n\n{n}/{len(results)} tests OK\n")
    sys.exit(0 if n==len(results) else 1)
asyncio.run(main())
