# -*- coding: utf-8 -*-
# 10/12/2026 — Tournée : ordre optimisé depuis ma position du moment (position suivie, recalcul quand je me déplace), enchaînement
# le plus court (une table OSRM puis calcul sur l'appareil : exact jusqu'à 10 visites), nouvelle visite intégrée d'elle-même
# (recalcul complet en ordre automatique, meilleure place en ordre manuel), bouton « ↺ Ordre automatique », attente longue en
# pénalité (plus de détour imposé, bouton ★ Priorité dans l'alerte), créneau « avant HH:MM » respecté, repli hors connexion.
# iPhone 375 × 812 (géolocalisation émulée, OSRM bouchonné par une table déterministe : vol d'oiseau × 1,3 à 35 km/h),
# contexte hors connexion (aucune requête externe) et ordinateur 1280 × 900. Adresses et patients fictifs.
# Lancer : python tests/test_tournee_position.py
import asyncio, os, subprocess, time, sys, json, math, re, itertools, datetime
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT=8866
UA="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
results=[]
def ok(name,cond,info=""):
    results.append((name,bool(cond),info)); print(("OK  " if cond else "FAIL"),name,"" if cond else str(info)[:700])
BASE={"lat":47.9029,"lon":1.9093}
def hav(a,b):
    R=6371.0; p1,p2=math.radians(a[0]),math.radians(b[0]); dp=p2-p1; dl=math.radians(b[1]-a[1])
    h=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2; return 2*R*math.asin(min(1,math.sqrt(h)))
def leg_osrm(a,b):   # minutes de la table bouchonnée (durée arrondie au dixième de seconde, comme le bouchon)
    return round(hav(a,b)*1.3/35*3600,1)/60
def leg_crow(a,b):   # minutes à vol d'oiseau majorées (tpCrow : × 1,4 à 35 km/h)
    return hav(a,b)*1.4/35*60
def best_order(start,pts,prio=(),leg=leg_osrm):
    """ordre exact d'un chemin ouvert (minutes de route minimales), prioritaires d'abord"""
    best=None
    for perm in itertools.permutations(list(pts)):
        np=False; good=True
        for l in perm:
            if l in prio:
                if np: good=False; break
            else: np=True
        if not good: continue
        c=0; p=start
        for l in perm: c+=leg(p,pts[l]); p=pts[l]
        if best is None or c<best[0]-1e-9: best=(c,list(perm))
    return best[1]
def best_insert(cur,lst,pts,new,leg=leg_osrm):
    """place de la nouvelle visite qui ajoute le moins de minutes de route à un ordre conservé (depuis le patient en cours)"""
    def tot(seq):
        c=0; p=cur
        for l in seq: c+=leg(p,pts[l]); p=pts[l]
        return c
    return min(range(len(lst)+1),key=lambda i:tot(lst[:i]+[new]+lst[i:]))
OSRM={"n":0,"last":"","urls":[]}
async def osrm_mock(route):
    url=route.request.url; m=re.search(r"/(table|trip|route)/v1/driving/([^?]+)",url)
    if not m or m.group(1)=="route":
        await route.fulfill(status=200,content_type="application/json",body=json.dumps({"code":"NoRoute"})); return
    pts=[tuple(map(float,c.split(","))) for c in m.group(2).split(";")]; ll=[(p[1],p[0]) for p in pts]
    OSRM["n"]+=1; OSRM["last"]=url; OSRM["urls"].append(m.group(1)+":"+str(len(pts))+" pts")
    if m.group(1)=="table":
        km=[[hav(a,b)*1.3 for b in ll] for a in ll]
        body={"code":"Ok","durations":[[round(d/35*3600,1) for d in row] for row in km],"distances":[[round(d*1000,1) for d in row] for row in km]}
    else:
        legs=[{"distance":round(hav(ll[i],ll[i+1])*1.3*1000,1),"duration":round(hav(ll[i],ll[i+1])*1.3/35*3600,1)} for i in range(len(ll)-1)]
        body={"code":"Ok","waypoints":[{"waypoint_index":i,"trips_index":0} for i in range(len(ll))],"trips":[{"legs":legs,"distance":sum(l["distance"] for l in legs),"duration":sum(l["duration"] for l in legs)}]}
    await route.fulfill(status=200,content_type="application/json",body=json.dumps(body))
STOPS1=[("A","1 rue de la République, Orléans",47.9040,1.9050),("B","10 rue de Bourgogne, Orléans",47.9000,1.9150),("C","5 avenue Dauphine, Orléans",47.8900,1.9100),("D","20 rue des Fossés, Saint-Jean-de-Braye",47.9130,1.9700),("E","3 rue du Faubourg Bannier, Orléans",47.9100,1.9000)]
PTS1={l:(la,lo) for (l,_,la,lo) in STOPS1}
# a.stops : [repère, adresse, lat, lon, prioritaire, attente en minutes (heure de régulation), « avant HH:MM »]
SET="""(a)=>{TESTMODE=true;newPatient();TOUR.base={lat:%f,lon:%f,label:'Cabinet, 44 rue Chanzy, 45000 Orléans'};TOUR.origin='position';TOUR.originSet=false;TOUR.dest='';TOUR.destGeo=null;TOUR.manual=false;TOUR.optTs=0;TOUR.optFrom='';TOUR.cfg=null;TOUR.autoChg=null;TOUR.given=[];TOUR.current='';TOUR.lastDone='';TOUR.stops=[];TOUR.order=[];TOUR.legs=[];TOUR.total=null;TOUR.computed=0;TOUR.busy=false;TOUR.again=null;TOUR.optPos=null;TOUR.autoTs=0;TOUR.autoSrc='';TOUR.status='';delete TOUR.started;
  a.stops.forEach(s=>{const st=tourAdd(s[1],s[0],!!s[4],{lat:s[2],lon:s[3],label:s[1],city:'Orléans'});if(s[5])st.regTs=Date.now()-s[5]*60000;if(s[6])st.avant=s[6];});tourSave();return TOUR.stops.map(s=>[s.lbl,s.id]);}"""%(BASE["lat"],BASE["lon"])
ORDER="()=>TOUR.order.map(id=>{const s=tourStop(id);return s?s.lbl:id;})"
WAIT=r"""async([cond,ms])=>{const f=new Function('return ('+cond+')');const t0=performance.now();while(performance.now()-t0<ms){try{if(f())return Math.round(performance.now()-t0);}catch(e){}await new Promise(r=>setTimeout(r,40));}return -1;}"""
async def wait_cond(page,cond,ms=5000): return await page.evaluate(WAIT,[cond,ms])
async def create(page,uid):
    await page.add_init_script("try{localStorage.setItem('sos_xpsug','true');localStorage.setItem('sos_xp','false')}catch(e){}")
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
async def wait_opt(page):
    await page.wait_for_timeout(150); await page.wait_for_function("!TOUR.busy",timeout=20000); await page.wait_for_timeout(300)
def hhmm_in(minutes):
    d=datetime.datetime.now()+datetime.timedelta(minutes=minutes); return "%02d:%02d"%(d.hour,d.minute)

async def iphone(b):
    L="iPhone : "
    POS1={"latitude":47.905,"longitude":1.980}; P1=(POS1["latitude"],POS1["longitude"])
    ctx=await b.new_context(viewport={"width":375,"height":812},device_scale_factor=2,is_mobile=True,has_touch=True,user_agent=UA,geolocation=POS1,permissions=["geolocation"])
    await ctx.route(re.compile(r"^(?!.*localhost).*$"),lambda r:asyncio.ensure_future(r.abort()))
    await ctx.route(re.compile(r".*router\.project-osrm\.org.*"),osrm_mock)
    page=await ctx.new_page(); errs=[]; page.on("pageerror",lambda e:errs.append(str(e))); page.on("dialog",lambda d:asyncio.ensure_future(d.accept()))
    await create(page,"tposm")
    # ---- 1. ordre automatique depuis ma position (loin du cabinet), une seule table OSRM
    ids=await page.evaluate(SET,{"stops":STOPS1}); await page.wait_for_timeout(700); await wait_opt(page); n0=OSRM["n"]  # le premier relevé de position peut déjà lancer un calcul (tournée jamais calculée)
    await page.evaluate("tourOptimize()"); await wait_opt(page)
    exp=best_order(P1,PTS1); order=await page.evaluate(ORDER)
    st=await page.evaluate("({src:TOUR.autoSrc,op:TOUR.optPos,est:TOUR.est,manual:TOUR.manual,legs:TOUR.legs.length,tot:TOUR.total,status:TOUR.status})")
    ok(L+"5 visites : ordre = trajet total le plus court depuis ma position, pas depuis le cabinet ("+" → ".join(exp)+")",order==exp and st["src"]=="ma position" and st["op"] and abs(st["op"]["lat"]-P1[0])<1e-6 and st["est"] is False and st["legs"]==5 and st["status"]=="",(order,st))
    ok(L+"une seule requête OSRM (table complète) pour tout l'ordre",OSRM["n"]-n0==1,OSRM["urls"][n0:])
    km=await page.evaluate("TOUR.stops.map(s=>s.km)")
    ok(L+"kilomètres depuis le cabinet (cotation) remplis pour chaque visite à partir de la même table",all(k is not None and k>0 for k in km),km)
    await page.evaluate("()=>{state.view='tour';render();}"); await page.wait_for_timeout(900)
    msg=await page.locator(".tr-auto").inner_text(); sel=await page.evaluate("[document.querySelector('#tr_orig').value,document.querySelector('#tr_orig option').value]")
    ok(L+"écran Tournée : « Ordre automatique · depuis ma position », pas de bouton Ordre automatique, Départ = « Ma position » en premier",("depuis ma position" in msg) and await page.locator("#tr_auto").count()==0 and sel==["position","position"],(msg,sel))
    leg=await page.evaluate("()=>{const l=document.querySelector('.tmap-leg');return l?l.textContent:'';}"); mk=await page.evaluate("()=>{try{return (MAP.me&&MAP.el&&MAP.el.contains(MAP.me.getElement()))?1:0;}catch(e){return -1;}}")
    ok(L+"carte : point « Moi » (ma position réelle, 29/12/2026) et légende",("ma position" in leg) and mk==1,(leg,mk))
    hint=await page.locator(".hint.tr-drag").inner_text()
    ok(L+"aide sous la liste : recalcul depuis ta position, nouvelle visite intégrée, appui long",("depuis ta position" in hint) and ("Appui long" in hint) and ("enchaînement" in hint),hint)
    ok(L+"suivi de position actif (watchPosition) tant qu'il reste des visites",await page.evaluate("TP_PWATCH!=null"))
    # ---- 2. je me déplace de 2,5 km sans patient en cours → recalcul seul depuis la nouvelle position ; 220 m → rien
    POS2={"latitude":47.885,"longitude":1.905}; P2=(POS2["latitude"],POS2["longitude"])
    await page.evaluate("TOUR.computed=Date.now()-120000;"); t_auto=await page.evaluate("TOUR.autoTs")
    await ctx.set_geolocation(POS2)
    ms=await wait_cond(page,f"TOUR.autoTs>{t_auto}&&!TOUR.busy",8000)
    exp2=best_order(P2,PTS1); order=await page.evaluate(ORDER); op=await page.evaluate("TOUR.optPos")
    ok(L+"déplacement de 2,5 km : ordre recalculé seul depuis la nouvelle position ("+" → ".join(exp2)+"), sans question",ms>=0 and order==exp2 and op and abs(op["lat"]-P2[0])<1e-6,(ms,order,op))
    await page.evaluate("TOUR.computed=Date.now()-120000;"); t_auto=await page.evaluate("TOUR.autoTs")
    await ctx.set_geolocation({"latitude":POS2["latitude"]+0.002,"longitude":POS2["longitude"]}); await page.wait_for_timeout(1500)
    ok(L+"déplacement de 220 m : aucun recalcul",await page.evaluate("TOUR.autoTs")==t_auto)
    # 29/12/2026 — le point « Moi » suit la position réelle sans redessiner la carte, reste cadré avec les visites ; bouton ⌖ ; cercle de précision
    me=await page.evaluate("()=>{const l=MAP.me&&MAP.me.getLatLng();const b=MAP.m.getBounds();return {me:l?[l.lat,l.lng]:null,inside:!!(l&&b.contains(l)),ctl:!!document.querySelector('.tmap-me a'),leg:(document.querySelector('.tmap-leg')||{}).textContent||'',old:!!(MAP.me&&MAP.me.getElement().querySelector('.mk.me.old')),marks:MAP.marks.filter(x=>x instanceof L.CircleMarker).length,hi:TP_PWATCH_HI};}")
    ok(L+"carte : le point « Moi » suit ma position réelle sans redessiner la carte (220 m plus loin), reste dans le cadre, bouton ⌖ « me cadrer », légende « ma position », suivi en haute précision",me["me"] is not None and abs(me["me"][0]-(POS2["latitude"]+0.002))<1e-4 and abs(me["me"][1]-POS2["longitude"])<1e-4 and me["inside"] and me["ctl"] and ("ma position" in me["leg"]) and not me["old"] and me["marks"]==0 and me["hi"] is True,me)
    await ctx.set_geolocation({"latitude":POS2["latitude"]+0.002,"longitude":POS2["longitude"],"accuracy":40}); await page.wait_for_timeout(1200)
    acc=await page.evaluate("()=>MAP.meAcc?Math.round(MAP.meAcc.getRadius()):null")
    ok(L+"carte : cercle de précision (40 m) autour de « Moi »",acc==40,acc)
    rt=await page.evaluate("()=>{const r=MAP.route&&MAP.route.getLatLngs();const a=r&&r.length?r[0]:null;const l=MAP.me&&MAP.me.getLatLng();return a&&l?Math.round(tpHav({lat:a.lat,lon:a.lng},{lat:l.lat,lon:l.lng})*1000):null;}")
    ok(L+"carte : l'itinéraire en pointillé repart de ma position réelle (à moins de 300 m, arrondi à 200 m)",rt is not None and rt<300,rt)
    # ---- 3. nouvelle visite pendant la tournée (patient en cours) : tout l'enchaînement recalculé, F à sa place
    first=order[0]; fid=[i for (l,i) in ids if l==first][0]
    await page.evaluate(f"tourUse('{fid}')"); await page.wait_for_timeout(300); n0=OSRM["n"]
    await page.evaluate("()=>{const s=tourAdd('7 rue des Murlins, Orléans','F',false,{lat:47.9070,lon:1.8990,label:'7 rue des Murlins, Orléans',city:'Orléans'});window.__f=s.id;tourAfterAdd(s);}")
    ms=await wait_cond(page,"(()=>{const s=tourStop(window.__f);return s&&!s.isNew&&!!s.ins&&!TOUR.busy;})()",12000)
    PTS2=dict(PTS1); PTS2["F"]=(47.9070,1.8990); rem={l:PTS2[l] for l in PTS2 if l!=first}
    exp3=best_order(PTS1[first],rem); order=await page.evaluate(ORDER); info=await page.evaluate("tpNewInfo(tourStop(window.__f))"); ins=await page.evaluate("tourStop(window.__f).ins")
    ok(L+"nouvelle visite F pendant la tournée : enchaînement recalculé depuis le patient en cours, F à sa place ("+" → ".join(exp3)+"), information « intégrée en Ne position »",ms>=0 and order==exp3 and ins and ins["at"]==order.index("F")+1 and ("intégrée en" in info) and ("ordre manuel" not in info),(ms,order,info,ins))
    ok(L+"ajout pendant la tournée : au plus deux requêtes OSRM (distance au cabinet de la visite, puis la table)",0<OSRM["n"]-n0<=2,OSRM["n"]-n0)
    # ---- 4. deux fiches d'un coup : un seul calcul
    await page.evaluate("()=>{window.__tO=window.tourOptimize;window.__n=0;window.tourOptimize=async function(o){window.__n++;return window.__tO(o);};}")
    await page.evaluate("()=>{const a=tourAdd('2 rue Royale, Orléans','G',false,{lat:47.9015,lon:1.9080,label:'2 rue Royale, Orléans',city:'Orléans'});const b=tourAdd('9 rue Jeanne d Arc, Orléans','H',false,{lat:47.9025,lon:1.9060,label:'9 rue Jeanne d Arc, Orléans',city:'Orléans'});window.__gh=[a.id,b.id];tourAfterAddAll([a,b]);}")
    ms=await wait_cond(page,"window.__gh.every(id=>{const s=tourStop(id);return s&&!s.isNew&&!!s.ins;})&&!TOUR.busy",12000)
    nopt=await page.evaluate("window.__n"); await page.evaluate("window.tourOptimize=window.__tO;"); order=await page.evaluate(ORDER)
    PTS2["G"]=(47.9015,1.9080); PTS2["H"]=(47.9025,1.9060); rem={l:PTS2[l] for l in PTS2 if l!=first}; exp4=best_order(PTS1[first],rem)
    ok(L+"deux fiches ajoutées d'un coup : un seul calcul, toutes deux à leur place ("+" → ".join(exp4)+")",ms>=0 and nopt==1 and order==exp4,(ms,nopt,order))
    # ---- 5. ordre manuel : nouvelle visite à la place qui coûte le moins, bouton « ↺ Ordre automatique »
    await page.evaluate("()=>{TOUR.manual=true;TOUR.optTs=0;TOUR.optFrom='';tourSave();state.view='tour';render();}"); await page.wait_for_timeout(500)
    man=await page.evaluate(ORDER)
    ok(L+"ordre manuel : bouton « ↺ Ordre automatique » dans l'écran Tournée, ▲ ▼ présents",await page.locator("#tr_auto").count()==1 and await page.locator("[data-tmv]").count()==2*len(man))
    await page.evaluate("()=>{const s=tourAdd('15 rue de la Gare, Orléans','I',false,{lat:47.9080,lon:1.9050,label:'15 rue de la Gare, Orléans',city:'Orléans'});window.__i=s.id;tourAfterAdd(s);}")
    ms=await wait_cond(page,"(()=>{const s=tourStop(window.__i);return s&&!s.isNew&&!!s.ins&&!TOUR.busy;})()",12000)
    order=await page.evaluate(ORDER); info=await page.evaluate("tpNewInfo(tourStop(window.__i))"); PTS2["I"]=(47.9080,1.9050)
    exp_i=best_insert(PTS1[first],man,PTS2,"I"); others=[x for x in order if x!="I"]
    ok(L+"ordre manuel : visite I intégrée à la place qui ajoute le moins de route (rang "+str(exp_i+1)+"), ordre des autres conservé, information « ordre manuel conservé », ordre toujours manuel",ms>=0 and others==man and ("I" in order) and order.index("I")==exp_i and ("ordre manuel conservé" in info) and await page.evaluate("TOUR.manual") is True,(order,man,info,exp_i))
    t_auto=await page.evaluate("TOUR.autoTs")
    await page.locator("#tr_auto").first.click(); ms=await wait_cond(page,f"TOUR.autoTs>{t_auto}&&!TOUR.busy",12000)
    rem={l:PTS2[l] for l in PTS2 if l!=first}; exp5=best_order(PTS1[first],rem); order=await page.evaluate(ORDER); st=await page.evaluate("({manual:TOUR.manual,src:TOUR.autoSrc,btn:document.querySelectorAll('#tr_auto').length,mv:document.querySelectorAll('[data-tmv]').length})")
    ok(L+"« ↺ Ordre automatique » : recalcul depuis le patient en cours ("+" → ".join(exp5)+"), plus de bouton ni de ▲ ▼",ms>=0 and order==exp5 and st["manual"] is False and st["src"]=="le patient en cours" and st["btn"]==0 and st["mv"]==0,(ms,order,st))
    # ---- 6. patient qui attend depuis longtemps mais loin : plus de détour imposé ; ★ Priorité dans l'alerte le fait passer devant
    POS3={"latitude":47.900,"longitude":1.900}; P3=(POS3["latitude"],POS3["longitude"]); await ctx.set_geolocation(POS3); await page.wait_for_timeout(300)
    STOPS6=[("A","1 rue A, Orléans",47.902,1.903),("B","2 rue B, Orléans",47.904,1.906),("C","3 rue C, Orléans",47.906,1.909),("W","4 rue W, Loury",47.980,2.020,False,240)]
    ids=await page.evaluate(SET,{"stops":STOPS6}); await page.evaluate("tourOptimize()"); await wait_opt(page)
    order=await page.evaluate(ORDER)
    ok(L+"W attend depuis 4 h mais à 12 km : les 3 visites proches passent d'abord, W en dernier (l'attente pèse 0,3 min par minute au-delà du seuil, sans imposer 25 min de détour)",order[-1]=="W" and order[:3]==best_order(P3,{l:(la,lo) for (l,_,la,lo,*r) in STOPS6 if l!="W"}),order)
    await page.evaluate("()=>{state.view='tour';state.tpWaitOpen=true;render();}"); await page.wait_for_timeout(500)
    w=await page.evaluate("()=>{const d=document.querySelector('.tp-wait');if(!d)return null;return {sum:d.querySelector('summary').textContent,btn:d.querySelectorAll('[data-tpprio]').length,txt:d.textContent};}")
    ok(L+"alerte « 1 patient attend depuis plus de 2 h » avec un bouton « ★ Priorité » et l'explication",w and ("attend depuis plus de 2 h" in w["sum"]) and w["btn"]==1 and ("sans imposer de détour" in w["txt"]),w)
    t_auto=await page.evaluate("TOUR.autoTs"); await page.locator(".tp-wait [data-tpprio]").first.click(); ms=await wait_cond(page,f"TOUR.autoTs>{t_auto}&&!TOUR.busy",12000)
    order=await page.evaluate(ORDER)
    ok(L+"★ Priorité sur W depuis l'alerte : W passe devant tout, la suite au plus court",ms>=0 and order[0]=="W" and await page.evaluate("tourStop(TOUR.order[0]).prio") is True,(ms,order))
    # ---- 7. créneau « avant HH:MM » serré : la visite passe en premier même si elle n'est pas la plus proche
    STOPS7=[("A","1 rue A, Orléans",47.901,1.902),("B","2 rue B, Orléans",47.902,1.904),("C","3 rue C, Orléans",47.903,1.906),("V","5 rue V, Orléans",47.910,1.920,False,0,hhmm_in(12))]
    await page.evaluate(SET,{"stops":STOPS7}); await page.evaluate("tourOptimize()"); await wait_opt(page)
    order=await page.evaluate(ORDER); late=await page.evaluate("!!tourStop(TOUR.order[0]).late")
    ok(L+"V à voir avant "+hhmm_in(12)+" (dans 12 min) : V en premier malgré 1,9 km de détour, pas de dépassement prévu",order[0]=="V" and not late,(order,late))
    ok(L+"aucune erreur JS (iPhone)",not errs,errs[:3])
    await ctx.close()

async def offline(b):
    L="hors connexion : "
    POS1={"latitude":47.905,"longitude":1.980}; P1=(POS1["latitude"],POS1["longitude"])
    ctx=await b.new_context(viewport={"width":375,"height":812},device_scale_factor=2,is_mobile=True,has_touch=True,user_agent=UA,geolocation=POS1,permissions=["geolocation"])
    await ctx.route("**/*",lambda r:asyncio.ensure_future(r.continue_() if "localhost" in r.request.url else r.abort()))
    page=await ctx.new_page(); errs=[]; page.on("pageerror",lambda e:errs.append(str(e))); page.on("dialog",lambda d:asyncio.ensure_future(d.accept()))
    await create(page,"tposo")
    ids=await page.evaluate(SET,{"stops":STOPS1}); await page.evaluate("tourOptimize()"); await wait_opt(page)
    exp=best_order(P1,PTS1,leg=leg_crow); order=await page.evaluate(ORDER); st=await page.evaluate("({est:TOUR.est,src:TOUR.autoSrc,status:TOUR.status,op:TOUR.optPos})")
    ok(L+"OSRM muet : même calcul à vol d'oiseau depuis ma position ("+" → ".join(exp)+"), signalé « estimation »",order==exp and st["est"] is True and st["src"]=="ma position" and ("vol d'oiseau" in st["status"]) and st["op"] and abs(st["op"]["lat"]-P1[0])<1e-6,(order,st))
    # réglage « suivre ma position »
    await page.evaluate("()=>{state.view='tour';render();}"); await page.wait_for_timeout(500)
    await page.evaluate("()=>{const d=document.getElementById('tp_set');if(d)d.open=true;}"); await page.wait_for_timeout(200)
    ok(L+"réglages : case « Suivre ma position pendant la tournée » cochée par défaut, suivi actif",await page.evaluate("()=>{const c=document.getElementById('tp_pos');return !!(c&&c.checked)&&TP_PWATCH!=null;}"))
    await page.evaluate("()=>{const c=document.getElementById('tp_pos');c.checked=false;c.dispatchEvent(new Event('input'));}"); await page.click("#tp_set_ok"); await page.wait_for_timeout(400)
    ok(L+"case décochée + OK : réglage enregistré, suivi coupé",await page.evaluate("()=>TOUR.cfg.posSuivi===false&&TP_PWATCH==null"),await page.evaluate("[TOUR.cfg.posSuivi,TP_PWATCH]"))
    await page.evaluate("()=>{const d=document.getElementById('tp_set');if(d)d.open=true;}"); await page.wait_for_timeout(200)
    await page.evaluate("()=>{const c=document.getElementById('tp_pos');c.checked=true;c.dispatchEvent(new Event('input'));}"); await page.click("#tp_set_ok"); await page.wait_for_timeout(400)
    ok(L+"case recochée : suivi relancé",await page.evaluate("()=>TOUR.cfg.posSuivi!==false&&TP_PWATCH!=null"))
    # point de départ : patient en cours, dernière position connue, cabinet
    fid=[i for (l,i) in ids if l==order[0]][0]
    src=await page.evaluate(f"async()=>{{tourUse('{fid}');TOUR.posOnce=true;await tourStart();return TOUR.startSrc;}}")
    ok(L+"recalcul automatique avec un patient en cours : départ = le patient en cours",src=="le patient en cours",src)
    src=await page.evaluate("async()=>{tourFree();tpPosStop();navigator.geolocation.getCurrentPosition=(a,b)=>b({code:1});navigator.geolocation.watchPosition=(a,b)=>{b({code:1});return 1;};TOUR.pos={lat:47.95,lon:1.95,ts:Date.now()-5*60000};TOUR.posOnce=true;const p=await tourStart();return [TOUR.startSrc,p.lat];}")
    ok(L+"position introuvable mais relevé de 5 min : départ = ma dernière position connue",src[0]=="ma dernière position connue" and abs(src[1]-47.95)<1e-6,src)
    src=await page.evaluate("async()=>{TOUR.pos={lat:47.95,lon:1.95,ts:Date.now()-30*60000};TOUR.posOnce=true;const p=await tourStart();return [TOUR.startSrc,p.lat];}")
    ok(L+"position introuvable, relevé de 30 min trop vieux : départ = le cabinet",src[0]=="le cabinet" and abs(src[1]-BASE["lat"])<1e-6,src)
    # nouvelle tournée → ordre automatique ; Vider la tournée aussi
    r=await page.evaluate("()=>{TOUR.stops.forEach(s=>{s.done=true;s.doneTs=Date.now();});TOUR.order=[];TOUR.current='';TOUR.manual=true;tourSave();const s=tourAdd('8 rue Neuve, Orléans','N',false,{lat:47.905,lon:1.905,label:'8 rue Neuve, Orléans',city:'Orléans'});return [TOUR.manual,!!s];}")
    ok(L+"toutes les visites faites, ordre manuel : la première visite d'une nouvelle tournée rend l'ordre automatique",r==[False,True],r)
    await page.evaluate("()=>{TOUR.manual=true;state.view='tour';render();}"); await page.wait_for_timeout(400)
    await page.click("#tr_clear"); await page.wait_for_timeout(500)
    ok(L+"« Vider la tournée » : liste vide, ordre automatique, suivi coupé",await page.evaluate("()=>TOUR.stops.length===0&&TOUR.manual===false&&TP_PWATCH==null"))
    ok(L+"aucune erreur JS (hors connexion)",not errs,errs[:3])
    await ctx.close()

async def desktop(b):
    L="ordinateur : "
    POS1={"latitude":47.905,"longitude":1.980}; P1=(POS1["latitude"],POS1["longitude"])
    ctx=await b.new_context(viewport={"width":1280,"height":900},geolocation=POS1,permissions=["geolocation"])
    await ctx.route(re.compile(r"^(?!.*localhost).*$"),lambda r:asyncio.ensure_future(r.abort()))
    await ctx.route(re.compile(r".*router\.project-osrm\.org.*"),osrm_mock)
    page=await ctx.new_page(); errs=[]; page.on("pageerror",lambda e:errs.append(str(e)))
    await create(page,"tposd")
    await page.evaluate(SET,{"stops":STOPS1}); await page.evaluate("tourOptimize()"); await wait_opt(page)
    exp=best_order(P1,PTS1); order=await page.evaluate(ORDER)
    ok(L+"ordre depuis ma position ("+" → ".join(exp)+")",order==exp and await page.evaluate("TOUR.autoSrc")=="ma position",order)
    await page.evaluate("()=>{TOUR.manual=true;state.view='tour';render();}"); await page.wait_for_timeout(500)
    ok(L+"écran Tournée en ordre manuel : bouton « ↺ Ordre automatique » et aide « depuis ta position »",await page.locator("#tr_auto").count()==1 and ("depuis ta position" in await page.locator(".hint.tr-drag").inner_text()))
    t_auto=await page.evaluate("TOUR.autoTs"); await page.locator("#tr_auto").first.click(); ms=await wait_cond(page,f"TOUR.autoTs>{t_auto}&&!TOUR.busy",12000)
    ok(L+"« ↺ Ordre automatique » : ordre automatique rétabli, recalcul depuis ma position",ms>=0 and await page.evaluate("TOUR.manual") is False and await page.evaluate("TOUR.autoSrc")=="ma position" and await page.evaluate(ORDER)==exp)
    ok(L+"aucune erreur JS (ordinateur)",not errs,errs[:3])
    await ctx.close()

async def main():
    srv=subprocess.Popen([sys.executable,"-m","http.server",str(PORT)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b=await p.chromium.launch()
            await iphone(b); await offline(b); await desktop(b)
            await b.close()
    finally: srv.terminate()
    n=sum(1 for r in results if r[1]); print(f"\n{n}/{len(results)} tests OK")
    open(os.path.join(ROOT,"tests","resultats_tournee_position.md"),"w",encoding="utf-8").write("# Tournée — ordre depuis ma position, enchaînement le plus court, nouvelle visite intégrée (10/12/2026)\n\n"+"\n".join(f"- {'OK' if r[1] else 'ÉCHEC'} — {r[0]}"+("" if r[1] else f" — {str(r[2])[:300]}") for r in results)+"\n")
    sys.exit(0 if n==len(results) else 1)
asyncio.run(main())
