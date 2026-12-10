# -*- coding: utf-8 -*-
# 10/12/2026 — Tournée : ordre optimisé depuis ma position du moment, enchaînement le plus court, nouvelle visite intégrée d'elle-même.
# Demande du médecin : « l'ordre des visites, il faut vraiment que ce soit optimisé en fonction de ma position du moment, pouvoir
# organiser les choses pour que je fasse le plus rapidement possible l'ensemble des visites, notamment lorsque je rajoute une
# nouvelle visite : il faut que ça s'ajuste tout seul pour que ce soit un enchaînement. »
#  1. Départ = ma position : relevé suivi pendant la tournée (watchPosition basse précision, réglage « posSuivi » activé par
#     défaut, coupé quand l'application est cachée ou la tournée vide), sinon lecture rapide (6 s), sinon dernière position
#     connue (< 20 min), puis le patient en cours, la dernière visite faite, le cabinet. « Départ » vaut « Ma position » par défaut
#     (le cabinet reste un choix explicite). L'ordre est recalculé sans question quand je me suis déplacé de plus de 500 m
#     depuis le point de départ du dernier calcul (au plus toutes les 90 s, sans patient en cours, hors ordre manuel).
#  2. Un seul appel OSRM (table complète : départ, cabinet, visites, arrivée) puis l'ordre est calculé sur l'appareil (tpSolve) :
#     prioritaires ★ d'abord, puis le trajet total le plus court, créneaux « avant HH:MM » et attente longue en pénalités
#     (plus de groupes imposés qui faisaient zigzaguer la tournée), arrivée comprise ; exact jusqu'à 10 visites (Held-Karp sur
#     les minutes de route) puis 2-opt / or-opt sur le coût complet ; même calcul hors connexion sur des trajets à vol d'oiseau.
#  3. Nouvelle visite pendant la tournée : en ordre automatique tout l'enchaînement est recalculé depuis ma position (la visite
#     prend sa place dedans) ; en ordre manuel elle prend la place qui coûte le moins (plus jamais en fin de liste d'office).
#     Plusieurs fiches ajoutées d'un coup : un seul calcul. Une nouvelle tournée (plus aucune visite à faire) repart en ordre
#     automatique ; « Vider la tournée » aussi ; bouton « ↺ Ordre automatique » dans l'écran Tournée en ordre manuel.
#  4. Carte : point bleu « ma position », tracé depuis ma position quand aucun patient n'est en cours ; patients qui attendent :
#     bouton « ★ Priorité » dans l'alerte (l'attente pèse dans l'ordre sans imposer de détour).
# Usage : python tools/tournee_position.py index.html [test/index.html ...] — chaque remplacement doit s'appliquer le nombre
# de fois attendu, sinon rien n'est écrit. Rejouable depuis un index.html propre (git checkout -- index.html).
import sys

# ---------------------------------------------------------------------------------------------------------------------
# Remplacements simples : (libellé, ancien, nouveau[, nombre attendu])
# ---------------------------------------------------------------------------------------------------------------------
REPL=[
 ("TOUR : départ « ma position » par défaut",
  'let TOUR={origin:"cabinet",dest:"",destAddr:"",destGeo:null,stops:[],base:null,pos:null,order:[],legs:[],total:null,computed:0,status:""};',
  'let TOUR={origin:"position",dest:"",destAddr:"",destGeo:null,stops:[],base:null,pos:null,order:[],legs:[],total:null,computed:0,status:""}; /* 10/12/2026 : départ = ma position du moment (le cabinet reste un choix explicite) */'),
 ("tourLoad : origine, choix explicite",
  'TOUR.origin=t.origin||"cabinet";',
  'TOUR.origin=t.origin||"position";TOUR.originSet=!!t.originSet;if(TOUR.origin==="cabinet"&&!TOUR.originSet)TOUR.origin="position";'),
 ("tourLoad : demandes en attente intégrées en un seul calcul",
  "setTimeout(()=>{try{TOUR.stops.filter(s=>s.isNew&&!s.done).forEach(s=>tpAutoInsert(s).catch(()=>{}));}catch(e){}},0);",
  "setTimeout(()=>{try{tpAutoInsertAll(TOUR.stops.filter(s=>s.isNew&&!s.done)).catch(()=>{});}catch(e){}},0);"),
 ("tourSave : choix explicite du départ enregistré",
  'secSet("sos_tour",{origin:TOUR.origin,',
  'secSet("sos_tour",{origin:TOUR.origin,originSet:!!TOUR.originSet,'),
 ("tourSave : suivi de position (re)lancé à chaque changement de la tournée",
  "given:TOUR.given||[]});}",
  "given:TOUR.given||[]});try{tpPosWatch();}catch(e){}}"),
 ("tourAfterAddAll : un seul calcul pour plusieurs fiches",
  "async function tourAfterAddAll(list){const nw=(list||[]).filter(s=>s&&s.isNew&&!s.done);if(!nw.length){try{tourOptimize();}catch(e){}return;}for(const s of nw){try{await tpAutoInsert(s);}catch(e){}}}",
  "async function tourAfterAddAll(list){const nw=(list||[]).filter(s=>s&&s.isNew&&!s.done);if(!nw.length){try{tourOptimize();}catch(e){}return;}try{await tpAutoInsertAll(nw);}catch(e){}} /* 10/12/2026 : un seul calcul */"),
 ("tourAdd : nouvelle tournée → ordre automatique",
  'function tourAdd(addr,label,prio,geo){addr=String(addr||"").trim();if(!addr)return null;const s={id:',
  'function tourAdd(addr,label,prio,geo){addr=String(addr||"").trim();if(!addr)return null;if(TOUR.manual&&!TOUR.current&&!tourRemaining().length){TOUR.manual=false;TOUR.optTs=0;TOUR.optFrom="";} /* 10/12/2026 : nouvelle tournée → ordre automatique */const s={id:'),
 ("écran Tournée : Départ, « Ma position » en premier",
  '<label>Départ <select id="tr_orig"><option value="cabinet" ${TOUR.origin==="cabinet"?"selected":""}>Cabinet (44 rue Chanzy)</option><option value="position" ${TOUR.origin==="position"?"selected":""}>Ma position</option>',
  '<label>Départ <select id="tr_orig"><option value="position" ${TOUR.origin==="position"?"selected":""}>Ma position (suivie pendant la tournée)</option><option value="cabinet" ${TOUR.origin==="cabinet"?"selected":""}>Cabinet (44 rue Chanzy)</option>'),
 ("écran Tournée : changement de départ = choix explicite",
  '$("#tr_orig").onchange=()=>{TOUR.origin=$("#tr_orig").value;tourSave();tourOptimize();};',
  '$("#tr_orig").onchange=()=>{TOUR.origin=$("#tr_orig").value;TOUR.originSet=true;tourSave();tourOptimize();};'),
 ("écran Tournée : titre du bouton Optimiser",
  'title="Vos prioritaires ★ restent en tête dans votre ordre (sinon la première visite de la liste), puis la suite est calculée au plus court"',
  'title="Recalcule l\'ordre depuis ma position (prioritaires ★ d\'abord, puis le trajet total le plus court) ; en ordre manuel, vos prioritaires ★ restent en tête dans votre ordre puis la suite est calculée au plus court"'),
 ("écran Tournée : Optimiser depuis ma position, bouton Ordre automatique",
  '{const tro=$("#tr_opt");if(tro)tro.onclick=()=>{if(TOUR.busy)return;toast(TOUR.manual?"Optimisation : prioritaires en tête, puis la suite au plus court":"Recalcul de l\'ordre");tourOptimize(TOUR.manual?{reopt:true}:undefined).catch(()=>{});}; /* 26/11/2026 */',
  '{const tro=$("#tr_opt");if(tro)tro.onclick=()=>{if(TOUR.busy)return;toast(TOUR.manual?"Optimisation : prioritaires en tête, puis la suite au plus court":"Recalcul de l\'ordre depuis ma position");if(!TOUR.manual)TOUR.posOnce=true;tourOptimize(TOUR.manual?{reopt:true}:undefined).catch(()=>{});}; /* 26/11/2026 ; 10/12/2026 : depuis ma position */\n'
  '   const tra=$("#tr_auto");if(tra)tra.onclick=()=>{TOUR.manual=false;TOUR.optTs=0;TOUR.optFrom="";tourSave();render();tourAuto();toast("Ordre automatique rétabli : recalcul depuis ma position");}; /* 10/12/2026 */'),
 ("écran Tournée : message d'ordre + bouton « Ordre automatique » en ordre manuel",
  '<span class="hint tr-auto">${esc([tourAutoMsg(),tourChgMsg()].filter(Boolean).join(" · "))}</span>',
  '<span class="hint tr-auto">${esc([tourAutoMsg(),tourChgMsg()].filter(Boolean).join(" · "))}</span>${TOUR.manual?`<button type="button" class="btn s sm" id="tr_auto" title="Reprendre le recalcul automatique depuis ma position">↺ Ordre automatique</button>`:""}'),
 ("écran Tournée : aide sous la liste",
  '<div class="hint tr-drag">Appui long sur une visite pour la déplacer, puis relâchez ; « Optimiser la tournée » garde vos prioritaires ★ en tête dans votre ordre et calcule la suite au plus court.</div>',
  '<div class="hint tr-drag">L\'ordre se recalcule seul depuis ta position (visite ajoutée, validée ou retirée, déplacement de plus de 500 m) : prioritaires ★ d\'abord, puis le trajet total le plus court ; une nouvelle visite prend sa place dans l\'enchaînement. Appui long sur une visite pour la déplacer (l\'ordre devient manuel) ; « Optimiser la tournée » garde alors vos prioritaires ★ en tête et calcule la suite au plus court.</div>'),
 ("écran Tournée : « Comment ça marche » (téléphone et ordinateur)",
  "l'ordre calculé par OSRM : seules les adresses partent, jamais le nom ni le motif.",
  "les temps de trajet viennent d'OSRM, l'ordre est calculé sur l'appareil depuis ta position : seules des adresses et des coordonnées partent, jamais le nom ni le motif.",2),
 ("écran Tournée : Vider la tournée → ordre automatique",
  'TOUR.stops=[];TOUR.order=[];TOUR.legs=[];TOUR.total=null;TOUR.current="";TOUR.lastDone="";state.tedit="";tourSave();render();};',
  'TOUR.stops=[];TOUR.order=[];TOUR.legs=[];TOUR.total=null;TOUR.current="";TOUR.lastDone="";TOUR.manual=false;TOUR.optTs=0;TOUR.optFrom="";TOUR.optPos=null;state.tedit="";tourSave();render();};'),
 ("carte : point « ma position »",
  'MAP.marks.push(L.marker([base.lat,base.lon],{icon:mapIcon("base","⌂"),zIndexOffset:-100}).addTo(m).bindPopup(mapPopup({lbl:"Cabinet",label:TOUR_BASE_ADDR,lat:base.lat,lon:base.lon,id:"base"},"base")));pts.push([base.lat,base.lon]);}',
  'MAP.marks.push(L.marker([base.lat,base.lon],{icon:mapIcon("base","⌂"),zIndexOffset:-100}).addTo(m).bindPopup(mapPopup({lbl:"Cabinet",label:TOUR_BASE_ADDR,lat:base.lat,lon:base.lon,id:"base"},"base")));pts.push([base.lat,base.lon]);}\n'
  '  try{const mp=tpPosFresh(TP_POS_OLD);if(mp){MAP.marks.push(L.circleMarker([mp.lat,mp.lon],{radius:8,color:"#fff",weight:2,fillColor:"#1E88E5",fillOpacity:1}).addTo(m).bindPopup("Ma position ("+fmtH(mp.ts)+")"));pts.push([mp.lat,mp.lon]);}}catch(e){} /* 10/12/2026 */'),
 ("carte : tracé depuis ma position quand aucun patient n'est en cours",
  "mapRoute(cur&&cur.lat&&!cur.done?cur:(base&&base.lat?base:null),ordered.filter(s=>s.lat));",
  "mapRoute(cur&&cur.lat&&!cur.done?cur:(tpPosRound()||(base&&base.lat?base:null)),ordered.filter(s=>s.lat)); /* 10/12/2026 : depuis ma position (arrondie à 200 m : pas de nouvel itinéraire à chaque relevé) */"),
 ("carte : légende",
  '<span><span class="mk base">⌂</span>cabinet</span>',
  '<span><span class="mk base">⌂</span>cabinet</span><span><span class="mk" style="background:#1E88E5;color:#fff;border-color:#fff">●</span>ma position</span>'),
 ("réglages : suivi de position par défaut",
  'const TP_DEF={fin:"",marge:10,attente:120,pointe:20,finMode:60,geo:false,ex:{etage:5,digicode:2,ehpad:10,parking:5}};',
  'const TP_DEF={fin:"",marge:10,attente:120,pointe:20,finMode:60,geo:false,posSuivi:true,ex:{etage:5,digicode:2,ehpad:10,parking:5}};'),
 ("réglages : case « suivre ma position »",
  '${navMenuHTML("set")}<div style="flex-basis:100%;display:flex;gap:10px;align-items:center"><button type="button" class="btn s sm" id="tp_set_ok">',
  '<label style="flex-basis:100%"><input type="checkbox" id="tp_pos" ${c.posSuivi!==false?"checked":""}> Suivre ma position pendant la tournée : ordre recalculé depuis l\'endroit où je suis, et quand je me déplace de plus de 500 m (calcul sur l\'appareil ; seules des coordonnées partent vers le calculateur d\'itinéraire)</label>\n'
  '   ${navMenuHTML("set")}<div style="flex-basis:100%;display:flex;gap:10px;align-items:center"><button type="button" class="btn s sm" id="tp_set_ok">'),
 ("réglages : lecture de la case",
  'const ge=g("tp_geo");if(ge)c.geo=ge.checked;',
  'const ge=g("tp_geo");if(ge)c.geo=ge.checked;const pe=g("tp_pos");if(pe)c.posSuivi=pe.checked;'),
 ("réglages : suivi relancé à la validation",
  'try{tpGeoWatch();}catch(e){}const s2=document.getElementById("tp_set_st");',
  'try{tpGeoWatch();}catch(e){}try{tpPosWatch();}catch(e){}const s2=document.getElementById("tp_set_st");'),
 ("alerte d'attente : bouton ★ Priorité",
  "<li>${esc(stopName(s))} — ${tpDur(tpWait(s))}</li>",
  "<li>${esc(stopName(s))} — ${tpDur(tpWait(s))}${s.prio?' <span class=\"gtag\">prioritaire</span>':` <button type=\"button\" class=\"lc\" data-tpprio=\"${esc(s.id)}\" title=\"Passer devant tout\">★ Priorité</button>`}</li>"),
 ("alerte d'attente : explication",
  "</summary><ul>${L.sort((a,b)=>tpWait(b)-tpWait(a)).map(s=>",
  "</summary><div class=\"hint\">L'attente longue pèse dans l'ordre sans imposer de détour ; « ★ Priorité » fait passer le patient devant tout.</div><ul>${L.sort((a,b)=>tpWait(b)-tpWait(a)).map(s=>"),
 ("tpImpactCalc : la visite déjà dans la liste n'est pas comptée deux fois (plan de référence)",
  'const o0=legs?{legs}:{};if(now)o0.now=now;const base=tpEndTime(o0);',
  'const o0=legs?{legs}:{};if(now)o0.now=now;if(geo.id)o0.skip=[geo.id];const base=tpEndTime(o0); /* 10/12/2026 : la visite elle-même est retirée du plan */'),
 ("tpImpactCalc : la visite déjà dans la liste n'est pas comptée deux fois (chaque place essayée)",
  'for(const i of pos){const o={add:fake,addAt:i};if(legs)o.legs=legs;if(now)o.now=now;const p=tpEndTime(o);',
  'for(const i of pos){const o={add:fake,addAt:i};if(legs)o.legs=legs;if(now)o.now=now;if(geo.id)o.skip=[geo.id];const p=tpEndTime(o);'),
 ("carte : information d'intégration en ordre manuel",
  'if(i.manual)return "ajoutée en fin de tournée (ordre manuel)"+att;',
  'if(i.manual){const pm=tourOrdered().filter(x=>x.id!==TOUR.current).findIndex(x=>x.id===s.id)+1;return "intégrée"+(pm?" en "+tpOrd(pm)+" position":"")+" (ordre manuel conservé)"+(i.d!=null?", + "+i.d+" min":"")+att;} /* 10/12/2026 */'),
 ("tpRef : ma position (fraîche) sauf départ « cabinet » choisi",
  'function tpRef(){const cur=TOUR.current?tourStop(TOUR.current):null;if(cur&&cur.lat)return cur;if(TOUR.origin==="position"&&TOUR.pos)return TOUR.pos;return TOUR.base&&TOUR.base.lat?TOUR.base:null;}',
  'function tpRef(){const cur=TOUR.current?tourStop(TOUR.current):null;if(cur&&cur.lat)return cur;if(TOUR.origin!=="cabinet"){const f=tpPosFresh(TP_POS_OLD);if(f)return f;}return TOUR.base&&TOUR.base.lat?TOUR.base:null;} /* 10/12/2026 */'),
 ("tpPlan : point de départ = tpRef",
  'if(!pos){const st=TOUR.origin==="position"&&TOUR.pos?TOUR.pos:(TOUR.base&&TOUR.base.lat?TOUR.base:null);pos=st;}',
  'if(!pos)pos=tpRef(); /* 10/12/2026 */'),
 ("tpImpactLegs : point de départ = tpRef",
  '  const start=cur&&cur.lat!=null?cur:(TOUR.origin==="position"&&TOUR.pos?TOUR.pos:(TOUR.base&&TOUR.base.lat?TOUR.base:null));',
  '  const start=tpRef(); /* 10/12/2026 : patient en cours, sinon ma position, sinon le cabinet */'),
 ("tpImpactCalc : place libre, seule la priorité compte",
  "const rk=tpRank(geo),ranks=list.map(tpRank);let pos=[];for(let i=0;i<=list.length;i++){if(ranks.slice(0,i).every(x=>x<=rk)&&ranks.slice(i).every(x=>x>=rk))pos.push(i);}if(!pos.length)pos=list.map((x,i)=>i).concat([list.length]);",
  "let fp=list.findIndex(x=>!x.prio);if(fp<0)fp=list.length;let pos=[];for(let i=0;i<=list.length;i++){if(geo.prio?i<=fp:i>=fp)pos.push(i);}if(!pos.length)pos=list.map((x,i)=>i).concat([list.length]); /* 10/12/2026 : la place est libre (le trajet décide), seule la priorité ★ compte */"),
 ("arrivée automatique : relevé partagé avec le suivi de position (watch)",
  "TP_WATCH=navigator.geolocation.watchPosition(p=>{const cur=TOUR.current?tourStop(TOUR.current):null;if(!cur||cur.tArr){tpGeoStop();return;}",
  "TP_WATCH=navigator.geolocation.watchPosition(p=>{tpPosSet(p);const cur=TOUR.current?tourStop(TOUR.current):null;if(!cur||cur.tArr){tpGeoStop();return;}"),
 ("arrivée automatique : relevé partagé (retour dans l'application)",
  "navigator.geolocation.getCurrentPosition(p=>{const c=TOUR.current?tourStop(TOUR.current):null;if(!c||c.tArr||c.id!==cur.id)return;const d=tpHav(",
  "navigator.geolocation.getCurrentPosition(p=>{tpPosSet(p);const c=TOUR.current?tourStop(TOUR.current):null;if(!c||c.tArr||c.id!==cur.id)return;const d=tpHav("),
 ("suivi de position : bloc",
  "let TP_WATCH=null;\nfunction tpGeoStop(){",
  "/* 10/12/2026 : position suivie pendant la tournée (réglage « posSuivi », activé par défaut) : précision basse, calcul sur l'appareil, jamais enregistrée ;\n"
  "   l'ordre est recalculé sans question quand je me suis déplacé de plus de 500 m depuis le point de départ du dernier calcul (au plus toutes les 90 s), sans patient en cours, hors ordre manuel. */\n"
  "let TP_PWATCH=null;const TP_MOVE_KM=0.5,TP_MOVE_MS=90000;\n"
  "function tpPosSet(p){try{TOUR.pos={lat:p.coords.latitude,lon:p.coords.longitude,acc:p.coords.accuracy||null,ts:Date.now()};}catch(e){}}\n"
  "function tpPosRound(){const p=tpPosFresh(TP_POS_OLD);return p?{lat:Math.round(p.lat*500)/500,lon:Math.round(p.lon*500)/500}:null;}\n"
  "function tpPosWanted(){try{const c=tpCfg();return c.posSuivi!==false&&!(TOUR.origin===\"cabinet\"&&TOUR.originSet)&&(\"geolocation\" in navigator)&&document.visibilityState===\"visible\"&&(tourRemaining().length>0||!!TOUR.current);}catch(e){return false;}}\n"
  "function tpPosStop(){if(TP_PWATCH!=null){try{navigator.geolocation.clearWatch(TP_PWATCH);}catch(e){}TP_PWATCH=null;}}\n"
  "function tpPosWatch(){if(!tpPosWanted()){tpPosStop();return;}if(TP_PWATCH!=null)return;\n"
  "  try{TP_PWATCH=navigator.geolocation.watchPosition(p=>{tpPosSet(p);tpPosMoved();},()=>{},{enableHighAccuracy:false,maximumAge:30000,timeout:60000});}catch(e){TP_PWATCH=null;}}\n"
  "function tpPosMoved(){try{if(TOUR.manual||TOUR.busy||TOUR.current||navigator.onLine===false)return;if(tourRemaining().filter(s=>s.lat).length<2)return;const p=TOUR.pos,o=TOUR.optPos;if(!p)return;\n"
  "  if(o&&tpHav(p,o)<TP_MOVE_KM)return;if(Date.now()-(TOUR.computed||0)<TP_MOVE_MS)return;TOUR.posOnce=true;tourOptimize().catch(()=>{});}catch(e){}}\n"
  "document.addEventListener(\"visibilitychange\",()=>{try{tpPosWatch();}catch(e){}});setTimeout(()=>{try{tpPosWatch();}catch(e){}},3000);\n"
  "let TP_WATCH=null;\nfunction tpGeoStop(){"),
]

# ---------------------------------------------------------------------------------------------------------------------
# Remplacements d'un bloc entier : (libellé, début (unique), fin (première occurrence après le début, incluse), nouveau)
# ---------------------------------------------------------------------------------------------------------------------
NEW_START = (
 "/* 10/12/2026 : départ = ma position du moment. Relevé suivi pendant la tournée (tpPosWatch), sinon lecture rapide (6 s), sinon dernière position connue (< 20 min) ;\n"
 "   puis le patient en cours, la dernière visite faite, le cabinet. Le point de départ retenu est gardé en mémoire (TOUR.optPos) pour recalculer quand je me déplace. */\n"
 "const TP_POS_FRESH=120000,TP_POS_OLD=20*60000;\n"
 "function tpPosFresh(ms){const p=TOUR.pos;return p&&p.lat!=null&&p.ts&&Date.now()-p.ts<(ms||TP_POS_FRESH)?p:null;}\n"
 "function tpPosRead(ms){return new Promise(ok=>{if(!(\"geolocation\" in navigator))return ok(null);let done=false;const fin=v=>{if(done)return;done=true;ok(v);};const t=setTimeout(()=>fin(null),ms||6000);\n"
 "  try{navigator.geolocation.getCurrentPosition(p=>{clearTimeout(t);tpPosSet(p);fin(TOUR.pos);},()=>{clearTimeout(t);fin(null);},{enableHighAccuracy:false,timeout:ms||6000,maximumAge:30000});}catch(e){clearTimeout(t);fin(null);}});}\n"
 "async function tourStart(){const once=TOUR.posOnce;TOUR.posOnce=false;const cur=TOUR.current?tourStop(TOUR.current):null;\n"
 "  if(once&&cur&&cur.lat&&!cur.done){TOUR.startSrc=\"le patient en cours\";return {lat:cur.lat,lon:cur.lon};}\n"
 "  const cabFix=TOUR.origin===\"cabinet\"&&TOUR.originSet; /* Départ « Cabinet » choisi explicitement : la position n'est jamais lue */\n"
 "  if(!cabFix&&(TOUR.origin===\"position\"||once)){const f=tpPosFresh();if(f){TOUR.startSrc=\"ma position\";return {lat:f.lat,lon:f.lon};}\n"
 "    const p=await tpPosRead(6000);if(p){TOUR.startSrc=\"ma position\";return {lat:p.lat,lon:p.lon};}\n"
 "    const o=tpPosFresh(TP_POS_OLD);if(o){TOUR.startSrc=\"ma dernière position connue\";return {lat:o.lat,lon:o.lon};}\n"
 "    if(!once&&TOUR.origin===\"position\")TOUR.status=\"position indisponible : départ \"+(cur&&cur.lat&&!cur.done?\"du patient en cours\":\"du cabinet\");}\n"
 "  if(cur&&cur.lat&&!cur.done){TOUR.startSrc=\"le patient en cours\";return {lat:cur.lat,lon:cur.lon};}\n"
 "  if(TOUR.origin===\"dernier\"||once){const d=TOUR.stops.filter(s=>s.done&&s.lat).sort((a,b)=>(a.doneTs||0)-(b.doneTs||0)).pop();if(d){TOUR.startSrc=\"la dernière visite\";return {lat:d.lat,lon:d.lon};}}\n"
 "  TOUR.startSrc=\"le cabinet\";return tourBase();}"
)

NEW_OPT = (
 "/* 10/12/2026 : un seul appel OSRM (table complète : départ, cabinet, visites, arrivée), puis l'ordre est calculé sur l'appareil (tpSolve) :\n"
 "   prioritaires ★ d'abord, puis le trajet total le plus court depuis ma position, créneaux « avant HH:MM » et attente longue en pénalités, arrivée comprise.\n"
 "   Hors connexion ou OSRM muet : même calcul sur des trajets à vol d'oiseau majorés (estimation). opt.reopt = « Optimiser la tournée » en ordre manuel (ancres = prioritaires dans l'ordre du médecin, sinon la première visite). */\n"
 "async function tourOptimize(opt){opt=opt||{};let anchors=[];if(opt.reopt){try{const ordR=tourOrdered().filter(s=>s.lat&&s.id!==TOUR.current);anchors=ordR.filter(s=>s.prio);if(!anchors.length&&ordR.length)anchors=[ordR[0]];}catch(e){anchors=[];}}\n"
 "  if(TOUR.busy){const ag=TOUR.again||{reopt:false,once:false};if(opt.reopt)ag.reopt=true;if(TOUR.posOnce)ag.once=true;TOUR.again=ag;return;} /* un calcul en cours : le suivant repart dès la fin */\n"
 "  TOUR.busy=true;TOUR.status=\"calcul en cours…\";tourStatusUI();\n"
 "  if(TOUR.manual&&!opt.reopt){try{for(const s of TOUR.stops){if(!s.lat){try{const g=await geocode(s.addr);Object.assign(s,{lat:g.lat,lon:g.lon,label:g.label,city:g.city});delete s.err;}catch(e){s.err=e.message||\"adresse introuvable\";}}}const known=new Set(TOUR.order);const unknown=tourRemaining().filter(x=>!known.has(x.id)&&x.id!==TOUR.current&&!x.isNew);TOUR.status=\"\";if(unknown.length)await tpAutoInsertAll(unknown);else{await tpLegsRefresh();tpEtaApply();tourSave();}}catch(e){TOUR.status=\"trajets non recalculés\";}TOUR.busy=false;render();tourAgain();return;}\n"
 "  let start0=null;try{const before=tourOrdered().filter(s=>s.id!==TOUR.current).map(s=>s.id);\n"
 "    let bad=0;for(const s of TOUR.stops){if(!s.lat){try{const g=await geocode(s.addr);Object.assign(s,{lat:g.lat,lon:g.lon,label:g.label,city:g.city});delete s.err;}catch(e){s.err=e.message||\"adresse introuvable\";bad++;}}}\n"
 "    const base=await tourBase();const start=await tourStart();start0=start;\n"
 "    const rem=tourRemaining().filter(s=>s.lat&&s.id!==TOUR.current);let dest=null;if(TOUR.dest===\"cabinet\")dest=base;else if(TOUR.dest===\"adresse\"&&TOUR.destGeo&&TOUR.destGeo.lat)dest=TOUR.destGeo;\n"
 "    let R;if(!rem.length){R={order:[],legs:[],destLeg:null,km:0,min:0};}\n"
 "    else{const pts=[start,base].concat(rem).concat(dest?[dest]:[]);const M=await osrmMatrix(pts); /* 0 = départ, 1 = cabinet (km de la cotation), puis les visites, puis l'arrivée */\n"
 "      rem.forEach((s,i)=>{const k=M.km[1]&&M.km[1][2+i];if(k!=null)s.km=Math.round(k*10)/10;});\n"
 "      const leg=(i,j)=>{const mk=M.km[i]&&M.km[i][j],mm=M.min[i]&&M.min[i][j];return mm!=null?{km:mk!=null?mk:tpHav(pts[i],pts[j])*1.4,min:mm}:tpCrow(pts[i],pts[j]);};\n"
 "      R=tpSolve(rem,{start:0,dest:dest?pts.length-1:-1,idx:s=>2+rem.indexOf(s),leg,anchors:opt.reopt?anchors:null});}\n"
 "    TOUR.order=R.order;TOUR.legs=R.legs;TOUR.destLeg=R.destLeg;TOUR.est=false;TOUR.total={km:Math.round(R.km*10)/10,min:Math.round(R.min)};TOUR.computed=Date.now();TOUR.optPos={lat:start.lat,lon:start.lon};\n"
 "    if(opt.reopt){TOUR.manual=true;TOUR.optTs=TOUR.computed;TOUR.optFrom=anchors.length?stopName(anchors[anchors.length-1],\"\"):\"\";}else{TOUR.autoTs=TOUR.computed;TOUR.autoSrc=TOUR.startSrc||\"le cabinet\";}\n"
 "    tourChgSet(before,R.order);TOUR.status=bad?bad+\" adresse(s) introuvable(s) : corrigez-les avec « Modifier »\":\"\";tpEtaApply();tourSave();\n"
 "  }catch(e){if(tpOffline(opt.reopt?anchors:null,start0)){if(opt.reopt){TOUR.manual=true;TOUR.optTs=Date.now();TOUR.optFrom=anchors.length?stopName(anchors[anchors.length-1],\"\"):\"\";}else{TOUR.autoTs=Date.now();TOUR.autoSrc=TOUR.startSrc||\"le cabinet\";}TOUR.status=(navigator.onLine===false?\"hors connexion\":\"itinéraire indisponible\")+\" — ordre et heures estimés à vol d'oiseau (majoré)\";}else TOUR.status=navigator.onLine===false?\"hors connexion — ordre non recalculé, liste conservée\":\"échec : \"+(e.message||e);}\n"
 "  TOUR.busy=false;render();tourAgain();}\n"
 "function tourAgain(){const ag=TOUR.again;TOUR.again=null;if(!ag)return;setTimeout(()=>{if(ag.once)TOUR.posOnce=true;tourOptimize(ag.reopt?{reopt:true}:undefined).catch(()=>{});},0);}\n"
 "async function tourOptimizeWait(opt){let n=0;while(TOUR.busy&&n++<100)await new Promise(r=>setTimeout(r,200));return tourOptimize(opt);}\n"
 "/* 10/12/2026 : ordre des visites restantes calculé sur l'appareil.\n"
 "   rem = visites géocodées (hors patient en cours) ; o.leg(i,j) = {km,min} entre deux points de la table ; o.idx(s) = indice d'une visite ; o.start ; o.dest (-1 : aucune) ; o.anchors (ordre manuel : visites imposées en tête, dans l'ordre).\n"
 "   Coût d'un ordre = minutes de route (majorées aux heures de pointe) + pénalités : créneau « avant HH:MM » dépassé (30 min + 3 × le retard), patient au-delà du seuil d'attente à l'heure d'arrivée prévue (0,3 min par minute de dépassement : 1 h d'attente de plus « vaut » 18 min de route ; plafond 4 h).\n"
 "   Règles dures : prioritaires ★ avant les autres (ordre automatique) ; ancres en tête (optimisation manuelle). Méthode : plus proche voisin, ordre exact en minutes de route jusqu'à 10 visites (tpExact) comme second point de départ, puis 2-opt et or-opt sur le coût complet. */\n"
 "const TP_W_AVANT=30,TP_W_AVANT_MIN=3,TP_W_WAIT=0.3,TP_W_WAIT_MAX=240;\n"
 "function tpSolve(rem,o){const n=rem.length;const out={order:[],legs:[],destLeg:null,km:0,min:0,cost:0};if(!n){if(o.dest>=0){const l=o.leg(o.start,o.dest);out.destLeg={km:l.km,min:l.min};out.km=l.km;out.min=l.min;}return out;}\n"
 "  const vis=tpVisits(),rh=tpRhythm(vis);const now=Date.now();const cur=TOUR.current?tourStop(TOUR.current):null;\n"
 "  let t0=now;if(cur&&!cur.done){if(cur.tArr)t0+=Math.max(5,tpVisitMin(cur,vis,rh)-(now-cur.tArr)/60000)*60000;else t0+=(tpLegMin(cur.legMin!=null?cur.legMin:20,now)+tpVisitMin(cur,vis,rh))*60000;}\n"
 "  const idx=rem.map(o.idx),dur=rem.map(s=>tpVisitMin(s,vis,rh)),prio=rem.map(s=>!!s.prio);\n"
 "  const lim=rem.map(s=>{if(!/^\\d{1,2}:\\d{2}$/.test(s.avant||\"\"))return 0;const d=new Date(now);const [h,m]=s.avant.split(\":\").map(Number);d.setHours(h,m,0,0);if(d.getTime()<now-12*3600000)d.setDate(d.getDate()+1);return d.getTime();});\n"
 "  const c=tpCfg();const seuil=(+c.attente||120)*60000;const reg=rem.map(s=>(s.regTs||s.ts||0));const pk=1+(+c.pointe||0)/100;const pkc=new Map();const lm=(m,t)=>{const k=Math.floor(t/60000);let f=pkc.get(k);if(f===undefined){f=tpPeak(t)?pk:1;pkc.set(k,f);}return m*f;};\n"
 "  const A=(o.anchors||[]).map(s=>rem.indexOf(s)).filter(i=>i>=0);const fixed=new Set(A);const legMin=(a,b)=>o.leg(a,b).min;\n"
 "  const cost=seq=>{let t=t0,tot=0,p=o.start;for(let k=0;k<seq.length;k++){const i=seq[k];const m=lm(legMin(p,idx[i]),t);t+=m*60000;tot+=m;\n"
 "      if(lim[i]&&t>lim[i])tot+=TP_W_AVANT+TP_W_AVANT_MIN*(t-lim[i])/60000;\n"
 "      if(reg[i]){const w=(t-reg[i]-seuil)/60000;if(w>0)tot+=Math.min(TP_W_WAIT_MAX,TP_W_WAIT*w);}\n"
 "      t+=dur[i]*60000;p=idx[i];}\n"
 "    if(o.dest>=0)tot+=lm(legMin(p,o.dest),t);return tot;};\n"
 "  const okOrder=seq=>{for(let k=0;k<A.length;k++)if(seq[k]!==A[k])return false;if(A.length)return true;let np=false;for(const i of seq){if(prio[i]){if(np)return false;}else np=true;}return true;};\n"
 "  const nn=()=>{const seq=A.slice();let p=A.length?idx[A[A.length-1]]:o.start;const left=new Set(rem.map((s,i)=>i).filter(i=>!fixed.has(i)));\n"
 "    const pick=f=>{for(;;){let bi=-1,bd=Infinity;left.forEach(i=>{if(!f(i))return;const d=legMin(p,idx[i]);if(d<bd){bd=d;bi=i;}});if(bi<0)break;seq.push(bi);left.delete(bi);p=idx[bi];}};\n"
 "    if(!A.length)pick(i=>prio[i]);pick(()=>true);return seq;};\n"
 "  let best=nn(),bc=cost(best);\n"
 "  const free=rem.map((s,i)=>i).filter(i=>!fixed.has(i));\n"
 "  if(free.length>=3&&free.length<=10){try{const ex=tpExact(free,A,idx,prio,o,legMin);if(ex&&okOrder(ex)){const ec=cost(ex);if(ec<bc){best=ex;bc=ec;}}}catch(e){}}\n"
 "  const f0=A.length;let improved=true,guard=0;\n"
 "  while(improved&&guard++<60){improved=false;\n"
 "    for(let i=f0;i<best.length-1;i++)for(let j=i+1;j<best.length;j++){const s2=best.slice(0,i).concat(best.slice(i,j+1).reverse(),best.slice(j+1));if(!okOrder(s2))continue;const c2=cost(s2);if(c2<bc-1e-9){best=s2;bc=c2;improved=true;}}\n"
 "    for(let L=1;L<=3;L++)for(let i=f0;i+L<=best.length;i++){const seg=best.slice(i,i+L);const rest=best.slice(0,i).concat(best.slice(i+L));for(let k=f0;k<=rest.length;k++){if(k===i)continue;const s2=rest.slice(0,k).concat(seg,rest.slice(k));if(!okOrder(s2))continue;const c2=cost(s2);if(c2<bc-1e-9){best=s2;bc=c2;improved=true;}}}}\n"
 "  let p=o.start,km=0,min=0;best.forEach(i=>{const l=o.leg(p,idx[i]);out.order.push(rem[i].id);out.legs.push({km:l.km,min:l.min});km+=l.km;min+=l.min;p=idx[i];});\n"
 "  if(o.dest>=0){const l=o.leg(p,o.dest);out.destLeg={km:l.km,min:l.min};km+=l.km;min+=l.min;}out.km=km;out.min=min;out.cost=bc;return out;}\n"
 "/* ordre exact (Held-Karp) en minutes de route, ≤ 10 visites libres : prioritaires ★ avant les autres ; départ = dernière ancre ou point de départ ; arrivée comprise */\n"
 "function tpExact(free,A,idx,prio,o,legMin){const n=free.length;if(n>10||n<1)return null;const start=A.length?idx[A[A.length-1]]:o.start;const N=1<<n;const INF=1e18;const D=new Float64Array(N*n).fill(INF),P=new Int16Array(N*n).fill(-1);\n"
 "  const pm=free.reduce((m,i,k)=>m|(prio[i]?1<<k:0),0);\n"
 "  for(let k=0;k<n;k++){if(pm&&!(pm&(1<<k)))continue;D[(1<<k)*n+k]=legMin(start,idx[free[k]]);}\n"
 "  for(let m=1;m<N;m++){const allP=(m&pm)===pm;for(let j=0;j<n;j++){const dj=D[m*n+j];if(dj>=INF||!(m&(1<<j)))continue;for(let k=0;k<n;k++){if(m&(1<<k))continue;if(!allP&&!(pm&(1<<k)))continue;const nm=m|(1<<k);const v=dj+legMin(idx[free[j]],idx[free[k]]);if(v<D[nm*n+k]){D[nm*n+k]=v;P[nm*n+k]=j;}}}}\n"
 "  let bj=-1,bv=INF;for(let j=0;j<n;j++){let v=D[(N-1)*n+j];if(v>=INF)continue;if(o.dest>=0)v+=legMin(idx[free[j]],o.dest);if(v<bv){bv=v;bj=j;}}if(bj<0)return null;\n"
 "  const seq=[];let m=N-1,j=bj;while(j>=0){seq.push(free[j]);const pj=P[m*n+j];m=m&~(1<<j);j=pj;}seq.reverse();return A.concat(seq);}"
)

NEW_OFFLINE = (
 "/* point 12 ; 10/12/2026 : hors ligne ou OSRM indisponible — même calcul (tpSolve) sur des trajets à vol d'oiseau majorés, depuis ma position (ou le patient en cours, ou le cabinet) ; ancres en tête en optimisation manuelle */\n"
 "function tpOffline(anchors,start0){const rem=tourRemaining().filter(s=>s.lat&&s.id!==TOUR.current);if(!rem.length){const d0=tpDestPt(),p0=tpRef();TOUR.destLeg=d0&&p0?tpCrow(p0,d0):null;TOUR.order=[];TOUR.legs=[];TOUR.est=true;TOUR.total={km:0,min:0};TOUR.computed=Date.now();tourSave();return true;}\n"
 "  const pos=(start0&&start0.lat!=null?start0:null)||tpRef()||rem[0];const dest=tpDestPt(); /* même départ que le calcul en ligne */const pts=[pos].concat(rem).concat(dest?[dest]:[]);const leg=(i,j)=>tpCrow(pts[i],pts[j]);const A=(anchors||[]).filter(s=>rem.includes(s));\n"
 "  const before=TOUR.order.slice();const R=tpSolve(rem,{start:0,dest:dest?pts.length-1:-1,idx:s=>1+rem.indexOf(s),leg,anchors:A.length?A:null});\n"
 "  TOUR.destLeg=R.destLeg;TOUR.order=R.order;TOUR.legs=R.legs;TOUR.est=true;TOUR.total={km:Math.round(R.km*10)/10,min:Math.round(R.min)};TOUR.computed=Date.now();TOUR.optPos={lat:pos.lat,lon:pos.lon};tourChgSet(before,R.order);tpEtaApply();tourSave();return true;}"
)

NEW_INSERT = (
 "async function tpAutoPrepare(s){if(!s.lat){try{const g=await geocode(s.addr);Object.assign(s,{lat:g.lat,lon:g.lon,label:g.label,city:g.city});delete s.err;}catch(e){s.err=s.err||\"adresse introuvable\";}}\n"
 "  if(s.lat&&s.km==null){try{const base=await tourBase();const t=await osrmTable(base,[s]);if(t.km[0]!=null)s.km=Math.round(t.km[0]*10)/10;}catch(e){}}}\n"
 "/* 10/12/2026 : nouvelles visites pendant la tournée — ordre automatique : tout l'enchaînement est recalculé depuis ma position et la visite prend sa place dedans (un seul calcul pour plusieurs fiches) ;\n"
 "   ordre manuel : l'ordre du médecin est conservé, la visite prend la place qui retarde le moins l'arrivée (plus jamais en fin de liste d'office). s.ins = information affichée sur la carte. */\n"
 "/* meilleure place connue d'une visite dans l'ordre en place (ordre manuel, ou recalcul impossible) : celle qui retarde le moins l'arrivée ; sans coordonnées : en fin de liste */\n"
 "async function tpInsertCheapest(s,manual){const L=tourOrdered().filter(x=>x.id!==TOUR.current&&x.id!==s.id&&!(x.isNew&&!x.done));let bi=L.length,r=null;\n"
 "  if(s.lat){let legs=null;try{legs=await tpImpactLegs({id:s.id,lat:s.lat,lon:s.lon});}catch(e){}try{r=tpImpactCalc({id:s.id,lat:s.lat,lon:s.lon,label:s.label||s.addr,motif:s.motif||\"\",prio:!!s.prio,avant:s.avant||\"\",regTs:s.regTs||0,ts:s.ts||0},legs);if(r)bi=Math.min(r.at,L.length);}catch(e){}}\n"
 "  const ids=L.map(x=>x.id);ids.splice(bi,0,s.id);TOUR.order=ids;s.isNew=false;s.ins={ts:Date.now(),at:bi+1,d:r?r.d:null,dest:r?r.dest:\"\",est:!!(r&&r.est),ok:r?r.ok:null,noGeo:!s.lat,manual:!!manual};}\n"
 "async function tpAutoInsertAll(list){list=(list||[]).filter(s=>s&&!s.done);if(!list.length)return;if(list.some(s=>s.isNew)){try{render();}catch(e){}} /* la carte « Nouvelle demande · intégration en cours… » s'affiche tout de suite, avant le réseau */ for(const s of list)await tpAutoPrepare(s);\n"
 "  const insDest=()=>TOUR.dest===\"cabinet\"&&tpDestPt()?\"cabinet\":(TOUR.dest===\"adresse\"&&tpDestPt()?\"adresse\":\"\");\n"
 "  if(TOUR.manual){for(const s of list)await tpInsertCheapest(s,true);try{await tpLegsRefresh();}catch(e){}tpEtaApply();tourSave();render();return;}\n"
 "  let base0=0;try{base0=tpPlan().arr;}catch(e){}list.forEach(s=>{s.isNew=false;});\n"
 "  TOUR.posOnce=true;try{await tourOptimizeWait();}catch(e){}\n"
 "  const miss=list.filter(s=>!TOUR.order.includes(s.id)); /* recalcul impossible ou adresse introuvable : meilleure place connue (sans coordonnées : en fin de liste) */\n"
 "  if(miss.length){for(const s of miss)await tpInsertCheapest(s,false);try{await tpLegsRefresh();}catch(e){}tpEtaApply();}\n"
 "  let p=null;try{p=tpPlan();}catch(e){}const ord=tourOrdered().filter(x=>x.id!==TOUR.current);const d=p&&base0?Math.max(0,Math.round((p.arr-base0)/60000)):null;\n"
 "  list.forEach(s=>{if(miss.includes(s))return;const at=ord.findIndex(x=>x.id===s.id)+1;s.ins={ts:Date.now(),at:at||ord.length,d,dest:insDest(),est:!!TOUR.est,ok:p?p.ok:null,noGeo:!s.lat};});tourSave();render();}\n"
 "async function tpAutoInsert(s){return tpAutoInsertAll([s]);}\n"
)

NEW_LEGS = (
 "async function tpLegsRefresh(){const order=TOUR.order.map(tourStop).filter(Boolean);let prev=null;try{prev=TOUR.current?tourStop(TOUR.current):await tourStart();}catch(e){prev=null;} /* 10/12/2026 : une seule table OSRM pour tous les trajets */\n"
 "  const seq=(prev&&prev.lat!=null?[prev]:[]).concat(order.filter(s=>s.lat!=null));let M=null;if(seq.length>=2&&navigator.onLine!==false){try{M=await osrmMatrix(seq);}catch(e){M=null;}}\n"
 "  const legs=[];let km=0,min=0,est=false;let p=prev&&prev.lat!=null?prev:null,pi=p?0:-1;\n"
 "  for(const s of order){let lg={km:0,min:0};if(p&&s.lat!=null){const si=seq.indexOf(s);const mn=M&&pi>=0&&M.min[pi]?M.min[pi][si]:null;if(mn!=null)lg={km:(M.km[pi]&&M.km[pi][si])||0,min:mn};else{lg=tpCrow(p,s);est=true;}}\n"
 "    legs.push(lg);km+=lg.km;min+=lg.min;if(s.lat!=null){p=s;pi=seq.indexOf(s);}}\n"
 "  TOUR.legs=legs;TOUR.total={km:Math.round(km*10)/10,min:Math.round(min)};TOUR.est=est;TOUR.computed=Date.now();}"
)

SPANS=[
 ("tourStart : départ = ma position du moment",
  "async function tourStart(){const once=TOUR.posOnce;TOUR.posOnce=false;",
  'TOUR.startSrc="le cabinet";return tourBase();}',
  NEW_START),
 ("tourOptimize : une table OSRM puis calcul sur l'appareil (tpSolve, tpExact)",
  "async function tourOptimize(opt){opt=opt||{};let anchors=[];",
  "  TOUR.busy=false;render();}",
  NEW_OPT),
 ("tpOffline : même calcul à vol d'oiseau",
  "function tpOffline(anchors){const rem0=tourRemaining()",
  "tpEtaApply();tourSave();return true;}",
  NEW_OFFLINE),
 ("tpAutoInsert : recalcul complet (automatique) ou meilleure place (manuel)",
  "async function tpAutoInsert(s){if(!s||s.done)return;",
  "  try{await tpLegsRefresh();}catch(e){}tpEtaApply();tourSave();render();}\n",
  NEW_INSERT),
 ("tpLegsRefresh : une seule table OSRM",
  "async function tpLegsRefresh(){const order=TOUR.order.map(tourStop).filter(Boolean);",
  "TOUR.legs=legs;TOUR.total={km:Math.round(km*10)/10,min:Math.round(min)};TOUR.est=est;TOUR.computed=Date.now();}",
  NEW_LEGS),
]

def apply(path):
    raw=open(path,"rb").read(); nl="\r\n" if b"\r\n" in raw[:20000] else "\n"
    s=raw.decode("utf-8"); n_ok=0
    for lab,start,end,new in SPANS:
        a2=start.replace("\n",nl); e2=end.replace("\n",nl); nw=new.replace("\n",nl)
        if s.count(a2)!=1: sys.exit(f"ÉCHEC {path} : début « {lab} » trouvé {s.count(a2)} fois — rien n'est écrit")
        i=s.index(a2); j=s.find(e2,i+len(a2))
        if j<0: sys.exit(f"ÉCHEC {path} : fin « {lab} » introuvable après le début — rien n'est écrit")
        if j-i>40000: sys.exit(f"ÉCHEC {path} : bloc « {lab} » trop long ({j-i} caractères) — ancre de fin douteuse")
        s=s[:i]+nw+s[j+len(e2):]; n_ok+=1
    for item in REPL:
        lab,a,b=item[0],item[1],item[2]; want=item[3] if len(item)>3 else 1
        a2=a.replace("\n",nl); b2=b.replace("\n",nl); n=s.count(a2)
        if n!=want: sys.exit(f"ÉCHEC {path} : « {lab} » trouvé {n} fois (attendu {want}) — rien n'est écrit")
        s=s.replace(a2,b2); n_ok+=1
    open(path,"wb").write(s.encode("utf-8"))
    print(f"{path} : {n_ok} remplacements appliqués")

if __name__=="__main__":
    for p in (sys.argv[1:] or ["index.html"]): apply(p)
