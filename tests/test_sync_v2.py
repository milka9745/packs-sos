# -*- coding: utf-8 -*-
"""01/01/2027 — synchronisation complète entre appareils (version 2), chiffrée de bout en bout, par le Google Sheet du médecin (branche ia, non publié).
Demande du médecin : « que sur mon téléphone ou sur ordinateur tous les journaux soient synchronisés et que les patients que je vois en visite ou en
consultation, peu importe où, soient synchronisés, pour faire la comptabilité de façon juste et corriger peu importe l'ordi ou le téléphone ».
Deux (puis trois) appareils = contextes de navigateur séparés, même profil fictif (même clé bk) ; le script Apps Script est simulé en Python (même logique :
la version la plus récente gagne, srv croissant, pages, lignes de l'appareil demandeur exclues). Patients fictifs. Lancer : python tests/test_sync_v2.py"""
import asyncio, os, sys, json, subprocess, time, base64, io, tempfile
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT=8890; SITE=(sys.argv[1].strip("/")+"/") if len(sys.argv)>1 and sys.argv[1].strip("/") else ""  # sous-dossier facultatif : « test » pour le canal de test
B=f"http://localhost:{PORT}/{SITE}"
URL="https://script.google.com/macros/s/TESTSYNC/exec"; SECRET="motdepasse-essai"
BK=base64.b64encode(bytes(range(32))).decode()
STAMP="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
results=[]
def ok(name,cond,info=""):
    results.append((name,bool(cond),info)); print(("OK  " if cond else "FAIL"),name,"" if cond else str(info)[:900])
INIT="try{localStorage.setItem('sos_xpsug','true');if(localStorage.getItem('sos_xp')===null)localStorage.setItem('sos_xp','false');}catch(e){}"

class FakeSheet:
    """Réplique du script Apps Script v2 : onglet « sync » (id, mt, del, srv, dev, appareil, blob)."""
    def __init__(self):
        self.rows={}; self.calls=0; self.version=2; self.secret=SECRET; self.planning={}; self.last_body=None
    def handle(self,body):
        self.calls+=1; self.last_body=body
        if body.get("secret")!=self.secret: return {"ok":False,"error":"mot de passe incorrect"}
        if body.get("v")!=2: return {"ok":False,"error":"script de synchronisation en version 2 : mettez l'application à jour sur cet appareil (rien n'a été envoyé ni modifié)"}
        if self.version!=2: return {"ok":True,"v":1,"rows":[]}
        mx=max([x["srv"] for x in self.rows.values()]+[0]); srv=max(int(time.time()*1000),mx+1)
        dev=str(body.get("dev") or ""); name=str(body.get("device") or ""); saved=skipped=0
        for r in (body.get("rows") or []):
            if not r or not r.get("id"): continue
            rid=str(r["id"]); mt=int(r.get("mt") or 0); dl=1 if r.get("del") else 0; blob="" if dl else str(r.get("blob") or "")
            if not dl and not blob: continue
            if len(blob)>45000: skipped+=1; continue
            cur=self.rows.get(rid)
            if cur and cur["mt"]>=mt: skipped+=1; continue
            self.rows[rid]={"mt":mt,"del":dl,"srv":srv,"dev":dev,"name":name,"blob":blob}; srv+=1; saved+=1
        hwm=max([x["srv"] for x in self.rows.values()]+[0])
        since=int(body.get("since") or 0); limit=max(0,min(500,int(body.get("limit") or 300)))
        out=[{"id":k,"mt":x["mt"],"del":x["del"],"srv":x["srv"],"appareil":x["name"],"blob":x["blob"]} for k,x in self.rows.items() if limit and x["srv"]>since and x["dev"]!=dev]
        out.sort(key=lambda o:o["srv"]); more=len(out)>limit; out=out[:limit]
        res={"ok":True,"v":2,"saved":saved,"skipped":skipped,"rows":out,"more":more,"next":(out[-1]["srv"] if more else hwm),"count":len(self.rows),"now":int(time.time()*1000)}
        if body.get("planning_from") and body.get("planning_to"): res["planning"]=dict(self.planning)
        return res
SHEET=FakeSheet()
async def route_handler(route):
    req=route.request
    try:
        body=json.loads(req.post_data or "{}") if req.method=="POST" else {}
        res=SHEET.handle(body) if req.method=="POST" else {"ok":True,"v":2,"count":len(SHEET.rows)}
    except Exception as e:
        res={"ok":False,"error":"simulateur : "+str(e)}
    await route.fulfill(status=200,content_type="application/json",body=json.dumps(res),headers={"Access-Control-Allow-Origin":"*"})

async def create(page,uid):
    await page.goto(B+"index.html"); await page.wait_for_selector("#uid",timeout=20000); await page.wait_for_timeout(400)
    await page.fill("#uid",uid); await page.fill("#pin1","1234"); await page.fill("#pin2","1234"); await page.click("#pin_ok")
    try: await page.wait_for_selector("#rec_ack",timeout=25000)
    except Exception:
        await page.fill("#uid",uid); await page.fill("#pin1","1234"); await page.fill("#pin2","1234"); await page.click("#pin_ok"); await page.wait_for_selector("#rec_ack",timeout=60000)
    await page.check("#rec_ack"); await page.click("#rec_done")
    try:
        await page.wait_for_selector("#id_demo",timeout=8000); await page.click("#id_demo")
    except Exception: pass
    await page.wait_for_selector("#lock",state="detached",timeout=60000); await page.wait_for_timeout(400)
    try:
        pg=page.get_by_text("Pas de garde",exact=True)
        if await pg.count(): await pg.first.click(); await page.wait_for_timeout(200)
    except Exception: pass
async def enter_code(page,uid):
    await page.wait_for_selector("#pin1",timeout=15000); await page.fill("#uid",uid); await page.fill("#pin1","1234")
    try: await page.click("#pin_ok",timeout=2000)
    except Exception: pass
    await page.wait_for_selector("#lock",state="detached",timeout=30000); await page.wait_for_timeout(500)
PROFILE="""async(o)=>{const id={nom:"Docteur TEST Fictif",adeli:"000000000",assoc:["SOS Essai (fictif)"],stamp:o.stamp,kitId:"t1",created:Date.now(),since:Date.now(),bk:o.bk};await secPut("sos_ident",id);identApply(id);return IDENT.on&&!!IDENT.bk;}"""
CONFIG="""(o)=>{Object.assign(SYNC,{url:o.url,secret:o.secret,device:o.name});syncSave();return syncOn();}"""
ADD="""(e)=>{const o=Object.assign({ddn:"",age:null,lieu:"cabinet",ecg:false,km:"",commune:"",extra:[],minus:[]},e);JOURNAL.push(o);journalSave();return JOURNAL.length;}"""
GET="""(id)=>{const e=JOURNAL.find(x=>x.id===id);return e?JSON.parse(JSON.stringify(e)):null;}"""
async def device(ctx,uid,name,profile=True,dialogs=None):
    page=await ctx.new_page(); await page.add_init_script(INIT)
    errors=[]; page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("dialog",lambda d:(dialogs.append(d.message) if dialogs is not None else None,asyncio.ensure_future(d.accept())))
    await ctx.route("https://script.google.com/**",route_handler)
    await create(page,uid)
    if profile:
        pr=await page.evaluate(PROFILE,{"stamp":STAMP,"bk":BK}); assert pr,"profil fictif non activé"
    on=await page.evaluate(CONFIG,{"url":URL,"secret":SECRET,"name":name}); assert on,"synchronisation non configurée"
    return page,errors
async def sync(page):
    # une synchronisation automatique (4 s après une écriture, période) peut être en cours : on attend sa fin dans la page, puis on lance la nôtre
    # dans le même tour JavaScript (syncNow pose busy avant son premier await : aucun croisement possible)
    return await page.evaluate("async()=>{for(let i=0;i<300&&SYNC.busy;i++)await new Promise(r=>setTimeout(r,50));await syncNow(false);return {status:SYNC.status,err:SYNC.err,stat:SYNC.stat,since:SYNC.since,dirty:Object.keys(SYNC.dirty).length};}")
def mt_of(rows,rid): return rows[rid]["mt"] if rid in rows else None

async def main():
    srv=subprocess.Popen([sys.executable,"-m","http.server",str(PORT)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1.2)
    try:
        async with async_playwright() as p:
            b=await p.chromium.launch()
            mk=lambda: b.new_context(viewport={"width":1280,"height":850},device_scale_factor=1,service_workers="block")
            ctxA=await mk(); ctxB=await mk()
            A,errA=await device(ctxA,"synca","iPhone"); dlgB=[]; Bp,errB=await device(ctxB,"syncb","PC cabinet",dialogs=dlgB)
            T=int(time.time()*1000)
            # ---- 1. deux patients sur A, premier envoi
            await A.evaluate(ADD,{"id":"A1-aaaa","ts":T-3600000,"num":1,"patient":"DUPONT Jean","ddn":"01/01/1980","age":46,"pack":"Angine","lieu":"cabinet"})
            await A.evaluate(ADD,{"id":"A2-bbbb","ts":T-1800000,"num":2,"patient":"MARTIN Claire","ddn":"02/02/1990","age":36,"pack":"Gastro-entérite aiguë — adulte","lieu":"visite","km":"12","commune":"Saran"})
            r=await sync(A)
            jrows=[k for k in SHEET.rows if k.startswith("j:")]
            ok("A : première synchronisation — 2 lignes de journal envoyées, statut « à jour », rien ne reste à envoyer",r["status"].startswith("à jour") and r["stat"]["sent"]>=2 and sorted(jrows)==["j:A1-aaaa","j:A2-bbbb"] and r["dirty"]==0,(r,jrows))
            allv=json.dumps(SHEET.rows,ensure_ascii=False)
            ok("tableau : aucun nom, motif ni cotation lisible (DUPONT, MARTIN, Angine, Gastro, Saran absents) ; colonnes id, mt, del, srv, dev, appareil, blob seulement",all(w not in allv for w in ["DUPONT","MARTIN","Angine","Gastro","Saran","cabinet"]) and all(set(x.keys())=={"mt","del","srv","dev","name","blob"} for x in SHEET.rows.values()),allv[:300])
            ok("tableau : chaque bloc est « iv.ct » en base64, identifiants j: (journal) ou s: (réglages)",all(x["del"]==1 or (x["blob"].count(".")==1 and len(x["blob"])>40) for x in SHEET.rows.values()) and all(k[:2] in ("j:","s:") for k in SHEET.rows),list(SHEET.rows)[:6])
            # ---- 2. B reçoit tout, noms en clair
            r=await sync(Bp)
            e1=await Bp.evaluate(GET,"A1-aaaa"); e2=await Bp.evaluate(GET,"A2-bbbb")
            ok("B : reçoit les 2 patients de A avec nom, naissance, fiche, lieu et km déchiffrés",e1 and e2 and e1["patient"]=="DUPONT Jean" and e1["ddn"]=="01/01/1980" and e1["pack"]=="Angine" and e2["patient"]=="MARTIN Claire" and e2["km"]=="12" and e2["commune"]=="Saran" and r["stat"]["recv"]>=2,(r,e1,e2))
            ok("B : la ligne reçue porte l'horodatage de modification (mt) et n'est pas marquée « autre appareil »",e1 and e1.get("mt") and not e1.get("remote"),e1)
            await Bp.evaluate("()=>{state.view='journal';render();}"); html=await Bp.content()
            ok("B : l'écran Journal affiche DUPONT Jean et MARTIN Claire",("DUPONT Jean" in html) and ("MARTIN Claire" in html))
            # ---- 3. corrections sur B → A (cotation, lieu, km, heure de l'acte, impayé)
            await Bp.evaluate("""()=>{const e=JOURNAL.find(x=>x.id==="A1-aaaa");e.extra=["MD"];e.lieu="visite";e.km="7";e.tActe=e.ts+600000;e.impaye=5;journalSave();}""")
            r=await sync(Bp); r2=await sync(A); a1=await A.evaluate(GET,"A1-aaaa")
            ok("correction sur B (majoration MD, visite 7 km, heure de l'acte, impayé 5 €) → retrouvée sur A après synchronisation",a1 and a1["extra"]==["MD"] and a1["lieu"]=="visite" and a1["km"]=="7" and a1["impaye"]==5 and a1["tActe"]==a1["ts"]+600000,(r,r2,a1))
            ok("la correction n'a créé ni doublon ni ligne supplémentaire (2 lignes sur A, 2 sur B)",await A.evaluate("JOURNAL.length")==2 and await Bp.evaluate("JOURNAL.length")==2)
            # ---- 4. suppression sur A → B, et la ligne ne revient pas
            await A.evaluate("""()=>{JOURNAL=JOURNAL.filter(x=>x.id!=="A2-bbbb");journalSave();}""")
            r=await sync(A); r2=await sync(Bp)
            ok("suppression d'une ligne sur A → retirée sur B ; le tableau garde une tombe (del = 1, sans bloc)",await Bp.evaluate(GET,"A2-bbbb") is None and SHEET.rows["j:A2-bbbb"]["del"]==1 and SHEET.rows["j:A2-bbbb"]["blob"]=="",(r,r2,SHEET.rows.get("j:A2-bbbb")))
            await sync(Bp); await sync(A)
            ok("la ligne supprimée ne revient sur aucun appareil aux synchronisations suivantes",await A.evaluate(GET,"A2-bbbb") is None and await Bp.evaluate(GET,"A2-bbbb") is None and await A.evaluate("JOURNAL.length")==1)
            # ---- 5. conflits : la modification la plus récente gagne
            await A.evaluate("""()=>{const e=JOURNAL.find(x=>x.id==="A1-aaaa");e.impaye=10;journalSave();}"""); await A.wait_for_timeout(30)
            await Bp.evaluate("""()=>{const e=JOURNAL.find(x=>x.id==="A1-aaaa");e.impaye=20;journalSave();}""")
            await sync(A); await sync(Bp); await sync(A)
            ok("même ligne corrigée sur A (impayé 10) puis sur B (impayé 20), synchronisées ensuite : la plus récente (20) l'emporte partout",(await A.evaluate(GET,"A1-aaaa"))["impaye"]==20 and (await Bp.evaluate(GET,"A1-aaaa"))["impaye"]==20)
            await Bp.evaluate("""()=>{const e=JOURNAL.find(x=>x.id==="A1-aaaa");e.impaye=30;journalSave();}"""); await Bp.wait_for_timeout(30)
            await A.evaluate("""()=>{const e=JOURNAL.find(x=>x.id==="A1-aaaa");e.impaye=40;journalSave();}""")
            await sync(A); rb=await sync(Bp)
            ok("B avait corrigé en premier (30) sans synchroniser, A a corrigé après (40) et synchronisé : B reprend la version de A (40) et son envoi est refusé",(await Bp.evaluate(GET,"A1-aaaa"))["impaye"]==40 and (await A.evaluate(GET,"A1-aaaa"))["impaye"]==40 and SHEET.last_body is not None,rb)
            # ---- 6. réglages comptables : rapprochement, tarifs, astreintes, gardes
            await A.evaluate("""()=>{RAPPRO["2026-12"]={cpam:"1234.5",cb:"200"};lsSet("sos_rappro",RAPPRO);TARIFS.G=31;lsSet("sos_tarifs",Object.assign({},TARIFS,{_v:17}));astrSet("2026-12-24",500);gardeSet("2026-12-24","B",null,null,"manuel");}""")
            await sync(A); await sync(Bp)
            rb=await Bp.evaluate("""()=>({rap:RAPPRO["2026-12"],G:TARIFS.G,ast:ASTR["2026-12-24"],garde:(GARDES["2026-12-24"]||{}).code,ls:JSON.parse(localStorage.getItem("sos_rappro")||"{}")["2026-12"]})""")
            ok("rapprochement du mois (CPAM, CB), tarif G modifié, astreinte et garde saisis sur A → présents sur B (mémoire et stockage)",rb["rap"]=={"cpam":"1234.5","cb":"200"} and rb["G"]==31 and rb["ast"]==500 and rb["garde"]=="B" and rb["ls"]=={"cpam":"1234.5","cb":"200"},rb)
            await A.evaluate("""()=>{astrSet("2026-12-24",0);}"""); await sync(A); await sync(Bp)
            ok("astreinte retirée sur A → retirée sur B (tombe de réglage)",await Bp.evaluate("ASTR['2026-12-24']===undefined") and SHEET.rows["s:a:2026-12-24"]["del"]==1)
            # un troisième appareil aux tarifs par défaut ne doit pas écraser les tarifs personnalisés de A
            ctxC=await mk(); C,errC=await device(ctxC,"syncc","Portable")
            rc=await sync(C); gC=await C.evaluate("TARIFS.G")
            ok("nouvel appareil C (tarifs par défaut) : première synchronisation → il adopte le tarif G = 31 de A au lieu d'écraser avec ses défauts",gC==31 and (await A.evaluate("TARIFS.G"))==31,(rc,gC))
            ok("C reçoit aussi le journal (DUPONT Jean) et le rapprochement de décembre",(await C.evaluate(GET,"A1-aaaa") or {}).get("patient")=="DUPONT Jean" and (await C.evaluate("RAPPRO['2026-12']"))=={"cpam":"1234.5","cb":"200"})
            # ---- 7. planning lu dans l'agenda par le script, jamais renvoyé comme réglage
            SHEET.planning={"2026-12-25":"N"}; await sync(A)
            plA=await A.evaluate("PLANNING['2026-12-25']")
            ok("planning de l'agenda renvoyé par le script → PLANNING (source agenda) ; les gardes de l'agenda ne sont pas poussées comme réglages",plA=={"code":"N","src":"agenda"} and not any(k.startswith("s:p:") for k in SHEET.rows),(plA,[k for k in SHEET.rows if k.startswith("s:p:")]))
            SHEET.planning={}
            # ---- 8. ancienne ligne partielle (synchronisation v36) remplacée par la version complète, jamais poussée
            await Bp.evaluate(ADD,{"id":"A3-cccc","ts":T-900000,"patient":"B-24/12-03 — iPhone","pack":"Lombalgie","remote":True})
            await A.evaluate(ADD,{"id":"A3-cccc","ts":T-900000,"num":3,"patient":"LEGACY Paul","ddn":"03/03/1970","age":56,"pack":"Lombalgie"})
            await sync(Bp); await sync(A); await sync(Bp)
            e3=await Bp.evaluate(GET,"A3-cccc"); devA=await A.evaluate("SYNC.devId")
            ok("ligne partielle « autre appareil » sur B + version complète sur A → B reçoit le nom complet, et la ligne du tableau vient de A",e3 and e3["patient"]=="LEGACY Paul" and not e3.get("remote") and SHEET.rows["j:A3-cccc"]["dev"]==devA,(e3,SHEET.rows.get("j:A3-cccc",{}).get("dev"),devA))
            # ---- 9. hors connexion : attente, puis reprise au retour du réseau
            await ctxB.set_offline(True)
            await Bp.evaluate(ADD,{"id":"B1-dddd","ts":T-600000,"num":4,"patient":"HORS Ligne","ddn":"04/04/2000","age":26,"pack":"Otite"})
            r=await sync(Bp)
            ok("B hors connexion : statut « hors connexion — en attente », ligne gardée à envoyer",r["status"].startswith("hors connexion") and r["dirty"]>=1,r)
            calls=SHEET.calls; await ctxB.set_offline(False); await Bp.wait_for_timeout(3500)
            st=await Bp.evaluate("SYNC.status")
            ok("retour du réseau : synchronisation automatique (événement online) → statut « à jour », ligne envoyée",st.startswith("à jour") and SHEET.calls>calls and "j:B1-dddd" in SHEET.rows,(st,SHEET.calls-calls))
            await sync(A); ok("A reçoit la ligne saisie hors connexion sur B",(await A.evaluate(GET,"B1-dddd") or {}).get("patient")=="HORS Ligne")
            # ---- 10. robustesse : ancien script, mauvais mot de passe, profil non actif
            SHEET.version=1; r=await sync(A); SHEET.version=2
            ok("script du tableau en ancienne version → message clair (recopier le script et redéployer)","ancienne version" in r["err"],r)
            SHEET.secret="autre"; r=await sync(A); SHEET.secret=SECRET
            ok("mot de passe du script différent → « mot de passe incorrect »","mot de passe incorrect" in r["err"],r)
            ctxD=await mk(); D,errD=await device(ctxD,"syncd","Sans profil",profile=False)
            calls=SHEET.calls; r=await sync(D)
            ok("appareil sans profil activé : synchronisation refusée (« profil non actif »), aucun appel au tableau","profil non actif" in r["status"] and SHEET.calls==calls,(r,SHEET.calls-calls))
            # ---- 11. état conservé : après rechargement et code, rien à renvoyer, reprise depuis le dernier point
            await A.reload(); await enter_code(A,"synca"); await A.wait_for_timeout(2500)
            stA=await A.evaluate("()=>({inited:SYNC.inited,since:SYNC.since,shadow:Object.keys(SYNC.shadow).length,on:syncOn(),n:JOURNAL.length})")
            r=await sync(A)
            ok("A après rechargement : réglages, point de reprise et empreintes conservés ; nouvelle synchronisation sans rien renvoyer",stA["inited"] and stA["since"]>0 and stA["shadow"]>=3 and stA["on"] and r["stat"]["sent"]==0 and r["status"].startswith("à jour"),(stA,r))
            # ---- 12. profil : adresse et mot de passe voyagent dans le kit ; adoption sur un appareil non configuré ; sauvegarde fusionnée
            kit=await A.evaluate("""async()=>{const k=await kitEncrypt({nom:"Docteur TEST Fictif",adeli:"000000000",assoc:[],stamp:IDENT.stamp,ai:null},"phrase essai fictive");const id=await kitDecrypt(k,"phrase essai fictive");return id.sync||null;}""")
            ok("kitEncrypt : le profil emporte l'adresse et le mot de passe du tableau (chiffrés par la phrase maître)",kit=={"url":URL,"secret":SECRET},kit)
            ad=await D.evaluate("""(o)=>{SYNC.url="";SYNC.secret="";syncSave();syncAdoptKit(o);return {on:syncOn(),url:SYNC.url};}""",{"url":URL,"secret":SECRET})
            ok("syncAdoptKit : un appareil non configuré adopte le tableau du profil",ad["on"] and ad["url"]==URL,ad)
            bm=await D.evaluate("""async()=>{SYNC.url="";SYNC.secret="";syncSave();await new Promise(r=>setTimeout(r,300));const msg=await backupApply({enc:{sos_sync:{v:2,url:"https://script.google.com/macros/s/AUTRE/exec",secret:"s2",device:"Ancien",since:999,devId:"zz",shadow:{x:"1"}}},plain:{}},"merge");await new Promise(r=>setTimeout(r,400));return await secGet("sos_sync",null);}""")
            ok("sauvegarde fusionnée : seuls adresse, mot de passe et nom d'appareil sont repris (jamais le point de reprise ni l'identifiant d'un autre appareil)",bm and bm.get("url","").endswith("AUTRE/exec") and bm.get("secret")=="s2" and "since" not in bm and "devId" not in bm and "shadow" not in bm,bm)
            # ---- 13. « Tout effacer » sur B : avertissement, puis suppression reportée sur A
            await Bp.evaluate("()=>{state.view='journal';render();}"); await Bp.click("#j_wipe"); await Bp.wait_for_timeout(300)
            ok("« Tout effacer » avec synchronisation active : la confirmation prévient que la suppression sera reportée sur les autres appareils",any("autres appareils synchronisés" in m for m in dlgB),dlgB[-2:])
            await sync(Bp); await sync(A)
            ok("journal effacé sur B → vide sur A après synchronisation (tombes), tableau : toutes les lignes j: en del = 1",await A.evaluate("JOURNAL.length")==0 and all(x["del"]==1 for k,x in SHEET.rows.items() if k.startswith("j:")))
            # ---- 14. changement de tableau depuis l'écran Journal : tout est renvoyé au nouveau tableau, lecture reprise du début
            await C.evaluate("()=>{state.view='journal';render();}")
            await C.fill("#sy_url","https://script.google.com/macros/s/NOUVEAU/exec"); await C.click("#sy_save"); await C.wait_for_timeout(300)
            rc=await C.evaluate("()=>({since:SYNC.since,dirty:Object.keys(SYNC.dirty).length,shadow:Object.keys(SYNC.shadow).length,url:SYNC.url})")
            ok("C change l'adresse du tableau : point de reprise à zéro et toutes les empreintes repassent « à envoyer » (le nouveau tableau recevra tout)",rc["since"]==0 and rc["dirty"]>=rc["shadow"]>=1 and rc["url"].endswith("NOUVEAU/exec"),rc)
            # ---- 15. le script Apps Script v2 lui-même (texte du bouton « Copier le script ») : banc d'essai Node, tableau Google simulé (tests/sync_script_harness.js)
            script=await A.evaluate("()=>syncScript('secret-essai')")
            td=tempfile.mkdtemp(prefix="sync_script_"); sp=os.path.join(td,"script.gs.js"); io.open(sp,"w",encoding="utf-8",newline="").write(script)
            pr=subprocess.run(["node",os.path.join(ROOT,"tests","sync_script_harness.js"),sp],capture_output=True,text=True,encoding="utf-8",timeout=60)
            try: pts=json.loads(pr.stdout.strip().splitlines()[-1])
            except Exception: pts=[]; ok("script v2 : banc d'essai Node exécutable",False,(pr.returncode,pr.stdout[-400:],pr.stderr[-800:]))
            ok("script v2 : le texte généré contient le mot de passe, l'onglet « sync », doPost et doGet, aucun gabarit ${ } non remplacé","secret-essai" in script and '"sync"' in script and "function doPost" in script and "function doGet" in script and "${" not in script)
            for nm,cond,info in pts: ok("script v2 : "+nm,cond,info)
            ok("aucune erreur JavaScript sur les appareils",not errA and not errB and not errC and not errD,(errA[:2],errB[:2],errC[:2],errD[:2]))
            await b.close()
    finally: srv.terminate()
    n=sum(1 for r in results if r[1]); print(f"\n{n}/{len(results)} tests OK")
    sys.exit(0 if n==len(results) else 1)
asyncio.run(main())
