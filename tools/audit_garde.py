# -*- coding: utf-8 -*-
# 29/11/2026 — Audit de garde (autocritique de fin de garde). Demande du médecin : « un système qui analyse les fiches,
# les courriers, les ordonnances… et tous les jours en fin de journée de garde me fait un audit, une autocritique, pour
# qu'au fur et à mesure je n'aie plus besoin de l'IA ». Tout est calculé sur l'appareil à partir du journal, des dossiers
# validés (12 h puis archive), des ajouts et retraits appris, des dictées et de la tournée :
#  - rythme (patients, visites, temps par patient, tournée) ; fiches utilisées et écarts (lignes ajoutées ou retirées,
#    durées et doses choisies) ; liste de vérification des mémos retrouvée dans l'observation (indicatif) ; durée de visite
#    prévue par la fiche contre réalisée ; documents (feuilles, courriers, certificats, arrêts contre le référentiel, compte
#    rendu copié) ; IA et dictées (dossiers avec IA, motifs dictés sans fiche = fiches à demander) ;
#  - propositions appliquables d'un geste : ajouter ou retirer une ligne par défaut dans une fiche (mémoire chiffrée
#    « mes ajouts / mes retraits », déjà utilisée par les ordonnances) ;
#  - suivi d'une garde à l'autre (sos_audit, chiffré) : écarts, part de l'IA, temps moyen ;
#  - relecture IA facultative du bilan chiffré (aucune identité, aucun texte de patient : noms de fiches, comptes, libellés
#    de lignes), via l'écran « Ce qui part » habituel.
# Accès : écran Fin de garde (carte « Autocritique » en tête, préparée d'elle-même), menu ⋯, en-tête du journal.
# Usage : python tools/audit_garde.py index.html — chaque remplacement doit s'appliquer le nombre de fois attendu.
import sys

AUDIT_JS = r'''
/* ===== 29/11/2026 — Audit de garde : autocritique de fin de garde calculée sur l'appareil (journal, dossiers validés, ajouts et retraits appris, dictées, tournée), propositions d'adaptation des fiches, suivi d'une garde à l'autre, relecture IA facultative du bilan chiffré ===== */
const AUDIT={hist:null,cache:{},loaded:false,arch:null,archTs:0,busy:{}};
async function auditLoad(){try{const h=await secGet("sos_audit",null);AUDIT.hist=(h&&typeof h==="object"&&!Array.isArray(h))?h:{};}catch(e){AUDIT.hist={};}AUDIT.loaded=true;}
function auditSave(){try{if(AUDIT.hist)secSet("sos_audit",AUDIT.hist);}catch(e){}}
function auditPack(n){return PACKS.find(p=>p.n===n)||null;}
function auditMemo(p){const m=p&&p.s.find(sh=>sh.k==="memo");return m?m.l.map(l=>typeof l==="string"?l:(l.t||"")):[];}
function auditChecklist(p){const out={bloquant:[],documenter:[]};auditMemo(p).forEach(t=>{const m=/Vérification — bloquant : ([^;.]*)(?:; à documenter : ([^;.]*))?/.exec(t);if(!m)return;const sp=s=>{const out=[];let cur="",d=0;for(const ch of String(s||"")){if(ch==="(")d++;else if(ch===")")d=Math.max(0,d-1);if((ch===","||ch==="·")&&!d){out.push(cur);cur="";}else cur+=ch;}out.push(cur);return out.map(x=>x.trim()).filter(x=>x&&x.length>2);};out.bloquant=sp(m[1]);out.documenter=sp(m[2]);});return out;}
function auditVisitMin(p){let n=0;auditMemo(p).forEach(t=>{const m=/Durée de visite (\d+) min/.exec(t);if(m)n=+m[1];});return n;}
function auditLineText(p,key){const m=/^(\d+)-(\d+)$/.exec(String(key||""));if(!m||!p||!p.s[+m[1]])return "";const l=p.s[+m[1]].l[+m[2]];if(l===undefined)return "";return typeof l==="string"?l:(l.t||"");}
function auditLabel(t){return printClean(String(t||"")).replace(/\{[^}]*\}/g,"").replace(/\s*\([^)]*\)/g,"").split(" : ")[0].replace(/\s+/g," ").trim().slice(0,60);}
function auditWords(s){return norm(String(s||"")).split(/[^a-z0-9]+/).filter(w=>w.length>=5);}
function auditHas(text,item){if(/\b[âa]ge\b/i.test(item))return null;const ws=auditWords(item);if(!ws.length)return null;return ws.some(w=>text.includes(w.slice(0,6)));} /* racine de 6 lettres : « tympans » retrouve « tympan » */
async function auditDossiers(gk){let L=[...(VALID.hist||[]),...(VALID.stale||[])];
  try{if(AUDIT.arch===null||Date.now()-AUDIT.archTs>60000){const a=await secGet("sos_archive",[]);AUDIT.arch=Array.isArray(a)?a:[];AUDIT.archTs=Date.now();}}catch(e){AUDIT.arch=AUDIT.arch||[];}
  L=L.concat(AUDIT.arch||[]);const seen=new Set();
  return L.filter(v=>v&&v.snap&&!v.pending&&gardeKey(v.ts)===gk).filter(v=>{const k=v.id||(v.ts+"|"+(v.patient||""));if(seen.has(k))return false;seen.add(k);return true;}).sort((a,b)=>a.ts-b.ts);}
/* calcul complet d'une garde : rien ne sort de l'appareil */
async function auditPrepare(gk){gk=gk||gardeKey(Date.now());if(AUDIT.busy[gk])return AUDIT.cache[gk]||null;AUDIT.busy[gk]=true;
  try{if(!AUDIT.loaded)await auditLoad();const es=JOURNAL.filter(e=>gardeKey(e.ts)===gk).sort((a,b)=>a.ts-b.ts);const vs=await auditDossiers(gk);
    const A={gk,ts:Date.now(),n:es.length,vis:0,cons:0,durs:[],fiches:{},props:[],docs:{sheets:0,sent:0,cr:0,let:0,letFree:0,cert:0,at:[],none:0,libre:0,extra:0},ia:{doss:0,dict:0,sans:[]},tour:{done:0,km:0,place:[],leg:[]},dossiers:[],atRef:[]};
    const fiche=n=>{const f=A.fiches[n]=A.fiches[n]||{n:0,durs:[],add:{},rm:{},dur:{},dose:{},chk:{},chkN:0,prev:auditVisitMin(auditPack(n))};return f;};
    es.forEach((e,i)=>{if(e.lieu==="visite")A.vis++;else A.cons++;if(e.dur!=null&&e.dur>0)A.durs.push(e.dur);
      const names=String(e.pack||"").split(" + ").filter(Boolean);names.forEach(n=>{const f=fiche(n);f.n++;if(e.dur!=null&&e.dur>0)f.durs.push(e.dur);});const f0=names.length?fiche(names[0]):null;
      (e.notes||[]).forEach(t=>{let m;if((m=/^Ordonnance : \+ (.*) \((ajouté)\)$/.exec(t))&&f0){const k=auditLabel(m[1]);f0.add[k]=(f0.add[k]||0)+1;}
        else if((m=/^Ordonnance : − (.*) \((retiré pour ce patient|choix retiré pour ce patient)\)$/.exec(t))&&f0){const k=auditLabel(m[1]);f0.rm[k]=(f0.rm[k]||0)+1;}
        else if((m=/^Ordonnance : durée choisie par le médecin : (\d+) j \(fiche : (\d+) j\) — (.*)$/.exec(t))&&f0){const k=auditLabel(m[3])+" : "+m[1]+" j (fiche "+m[2]+" j)";f0.dur[k]=(f0.dur[k]||0)+1;}
        else if((m=/^Ordonnance : dose choisie par le médecin : (.*) \(calculée : (.*)\) — (.*)$/.exec(t))&&f0){const k=auditLabel(m[3])+" : "+m[1]+" (calculée "+m[2]+")";f0.dose[k]=(f0.dose[k]||0)+1;}});
      if(e.at&&e.at.fait){A.docs.at.push({j:+e.at.j||0,pack:names[0]||""});}if(e.cert)A.docs.cert++;
      const v=vs.find(x=>norm(x.patient||"")===norm(e.patient||"")&&Math.abs(x.ts-e.ts)<3*3600*1000);const s=v&&v.snap||null;
      const d={i:i+1,ts:e.ts,code:patCode(e),pack:e.pack||"",lieu:e.lieu||"",dur:e.dur,age:e.age,sheets:v?(+v.sheets||0):null,sent:v?!!v.sent:null,cr:v?!!v.cr:null,ia:!!(s&&Array.isArray(s.aiLog)&&s.aiLog.length),let:!!(s&&Array.isArray(s.lettres)&&s.lettres.length),chk:null};
      if(v){A.docs.sheets+=d.sheets||0;if(d.sent)A.docs.sent++;if(d.cr)A.docs.cr++;if(!d.sheets)A.docs.none++;if(d.ia)A.ia.doss++;if(d.let){A.docs.let++;if((s.lettres||[]).some(l=>l&&String(l.txt||l.t||l.body||"").trim()))A.docs.letFree++;}
        if(s&&s.libre&&Object.values(s.libre).some(t=>String(t||"").trim()))A.docs.libre++;if(s&&s.extra&&Object.values(s.extra).some(l=>Array.isArray(l)&&l.length))A.docs.extra++;
        /* liste de vérification du mémo retrouvée dans l'observation (indicatif) */
        if(f0&&s){const p=auditPack(names[0]);const ck=auditChecklist(p);const txt=norm([...Object.values(s.obs||{}).map(x=>typeof x==="string"?x:""),examTraceTxt(s.examTrace||null),(s.f?Object.values(s.f).join(" "):"")].join(" "));const r={ok:0,tot:0,miss:[]};
          [...ck.bloquant,...ck.documenter].forEach(it=>{const h=auditHas(txt,it);if(h===null)return;r.tot++;if(h)r.ok++;else r.miss.push(it);});
          if(r.tot){d.chk=r;f0.chkN++;r.miss.forEach(it=>{f0.chk[it]=(f0.chk[it]||0)+1;});}}}
      if(!names.length||/^(Visite|Consultation)$/.test(names[0]))A.ia.sans.push({i:i+1,code:d.code,motif:""});
      A.dossiers.push(d);});
    /* dictées de la garde ; motif dicté quand le dossier n'a pas de fiche */
    try{const dd=(typeof DICTH!=="undefined"?DICTH:[]).filter(x=>gardeKey(x.ts)===gk);A.ia.dict=dd.length;A.ia.sans.forEach(sv=>{const e=es[sv.i-1];const x=dd.filter(y=>Math.abs(y.ts-e.ts)<2*3600*1000).sort((y,z)=>Math.abs(y.ts-e.ts)-Math.abs(z.ts-e.ts))[0];if(x)sv.motif=String(x.txt||"").replace(/\s+/g," ").trim().slice(0,90);});}catch(e){}
    /* tournée du jour */
    try{TOUR.stops.filter(s=>s.done&&s.doneTs&&gardeKey(s.doneTs)===gk).forEach(s=>{A.tour.done++;if(s.legKm)A.tour.km+=s.legKm;if(s.dur>0)A.tour.place.push(s.dur);});}catch(e){}
    /* arrêts de travail contre le référentiel de la fiche */
    A.docs.at.forEach(a=>{const ref=(AT_DUREES.find(([re])=>re.test(a.pack||""))||[])[1]||"";const m=/(\d+)(?:\s*à\s*(\d+))?/.exec(ref);if(!m)return;const lo=+m[1],hi=+(m[2]||m[1]);if(a.j&&(a.j<lo||a.j>hi))A.atRef.push({pack:a.pack,j:a.j,ref:m[0]});});
    /* propositions : ajouter ou retirer par défaut (garde en cours ≥ 2, ou appris ≥ 3 sur toutes les gardes) */
    Object.entries(A.fiches).forEach(([pn,f])=>{const p=auditPack(pn);if(!p)return;const mod=ORDO.pmod[pn]||{rm:[],add:[]};const learn=ORDO.learn[pn]||{};
      Object.entries(f.add).forEach(([lab,n])=>{const L=Object.entries(learn).find(([bk])=>norm(lab).startsWith(norm(bk))||norm(bk).startsWith(norm(lab)));const tot=L?L[1].n:n;const text=L?L[1].t:"";if(!text)return;if((mod.add||[]).includes(text))return;if(n>=2||tot>=3)A.props.push({k:"add",pack:pn,lab,text,n,tot});});
      Object.entries(f.rm).forEach(([lab,n])=>{if(n<2)return;let text="";p.s.forEach((sh,si)=>{if(sh.k!=="med"||text)return;sh.l.forEach(l=>{const t=typeof l==="string"?l:(l.t||"");if(!text&&(norm(ordoBrand(t))===norm(lab)||norm(auditLabel(t)).startsWith(norm(lab))))text=t;});});if(!text)return;if((mod.rm||[]).includes(ordoNorm(text)))return;A.props.push({k:"rm",pack:pn,lab,text,n});});});
    A.ecarts=Object.values(A.fiches).reduce((a,f)=>a+Object.values(f.add).reduce((x,y)=>x+y,0)+Object.values(f.rm).reduce((x,y)=>x+y,0)+Object.values(f.dur).reduce((x,y)=>x+y,0)+Object.values(f.dose).reduce((x,y)=>x+y,0),0);
    A.avg=A.durs.length?Math.round(A.durs.reduce((a,b)=>a+b,0)/A.durs.length*10)/10:null;
    AUDIT.cache[gk]=A;
    /* trace d'une garde à l'autre */
    if(A.n&&AUDIT.hist){const h=AUDIT.hist[gk]||{};AUDIT.hist[gk]=Object.assign(h,{ts:A.ts,n:A.n,vis:A.vis,avg:A.avg,ecarts:A.ecarts,ia:A.ia.doss,dict:A.ia.dict,sans:A.ia.sans.length,props:A.props.length});auditSave();}
    return A;}
  finally{AUDIT.busy[gk]=false;}}
function auditApply(pr){const pn=pr.pack;const m=ORDO.pmod[pn]=ORDO.pmod[pn]||{rm:[],add:[]};m.rm=m.rm||[];m.add=m.add||[];
  if(pr.k==="add"){if(!m.add.includes(pr.text))m.add.push(pr.text);}else{const k=ordoNorm(pr.text);if(!m.rm.includes(k))m.rm.push(k);}
  ordoSave();toast((pr.k==="add"?"Ajouté par défaut à « ":"Retiré par défaut de « ")+pn+" » : "+pr.lab);const A=AUDIT.cache[pr.gk];if(A)A.props=A.props.filter(x=>x!==pr);render();}
function auditFicheRows(A){return Object.entries(A.fiches).sort((a,b)=>b[1].n-a[1].n).map(([pn,f])=>{const avg=f.durs.length?Math.round(f.durs.reduce((a,b)=>a+b,0)/f.durs.length):null;const ec=[...Object.entries(f.add).map(([k,n])=>"+ "+k+(n>1?" ×"+n:"")),...Object.entries(f.rm).map(([k,n])=>"− "+k+(n>1?" ×"+n:"")),...Object.entries(f.dur).map(([k,n])=>"durée "+k+(n>1?" ×"+n:"")),...Object.entries(f.dose).map(([k,n])=>"dose "+k+(n>1?" ×"+n:""))];const miss=Object.entries(f.chk).sort((a,b)=>b[1]-a[1]).slice(0,4).map(([k,n])=>k+" ("+n+"/"+f.chkN+")");return {pn,f,avg,ec,miss};});}
function auditText(A,forAi){const L=[];const push=s=>L.push(s);push("Audit de garde — "+fmtKey(A.gk)+(forAi?"":" (calculé sur l'appareil, rien ne sort)"));
  push("Patients : "+A.n+" (visites "+A.vis+", consultations "+A.cons+")"+(A.avg!=null?" · temps moyen par patient "+String(A.avg).replace(".",",")+" min ("+A.durs.length+" chronométrés, max "+Math.max(...A.durs)+" min)":""));
  if(A.tour.done)push("Tournée : "+A.tour.done+" visite(s) faite(s)"+(A.tour.km?", "+String(Math.round(A.tour.km*10)/10).replace(".",",")+" km":"")+(A.tour.place.length?", temps sur place moyen "+Math.round(A.tour.place.reduce((a,b)=>a+b,0)/A.tour.place.length)+" min":""));
  push("Fiches : "+(Object.keys(A.fiches).length||0)+" différentes, "+A.ecarts+" écart(s) aux fiches (lignes ajoutées ou retirées, durées ou doses choisies)");
  auditFicheRows(A).forEach(r=>{push("- "+r.pn+" : "+r.f.n+" dossier(s)"+(r.avg!=null?", "+r.avg+" min en moyenne"+(r.f.prev?" (fiche : "+r.f.prev+" min)":""):"")+(r.ec.length?" ; écarts : "+r.ec.join(", "):"")+(r.miss.length?" ; vérifications non retrouvées dans l'observation : "+r.miss.join(", "):""));});
  if(A.props.length){push("Propositions : "+A.props.map(p=>(p.k==="add"?"ajouter par défaut « ":"retirer par défaut « ")+p.lab+" » dans « "+p.pack+" » ("+p.n+" fois cette garde"+(p.tot&&p.tot!==p.n?", "+p.tot+" au total":"")+")").join(" ; "));}
  push("Documents : "+A.docs.sheets+" feuille(s) imprimée(s), "+A.docs.sent+" envoi(s), compte rendu copié "+A.docs.cr+" fois, "+A.docs.let+" courrier(s)"+(A.docs.letFree?" dont "+A.docs.letFree+" avec texte libre":"")+", "+A.docs.cert+" certificat(s), "+A.docs.at.length+" arrêt(s) de travail"+(A.docs.none?", "+A.docs.none+" dossier(s) validé(s) sans impression":"")+(A.docs.libre?", texte libre dans "+A.docs.libre+" dossier(s)":"")+(A.docs.extra?", lignes ajoutées à la main dans "+A.docs.extra+" dossier(s)":""));
  if(A.atRef.length)push("Arrêts hors référentiel : "+A.atRef.map(a=>a.pack+" "+a.j+" j (référentiel "+a.ref+" j)").join(" ; "));
  push("IA : "+A.ia.doss+" dossier(s) sur "+A.n+" avec une modification acceptée de l'IA ; "+A.ia.dict+" dictée(s) ; "+A.ia.sans.length+" dossier(s) sans fiche"+(A.ia.sans.length&&!forAi?" : "+A.ia.sans.map(s=>s.code+(s.motif?" « "+s.motif+" »":"")).join(" ; "):""));
  return L.join("\n");}
function auditHistHTML(gk){const H=AUDIT.hist||{};const keys=Object.keys(H).filter(k=>H[k]&&H[k].n).sort().slice(-6);if(keys.length<2)return `<div class="hint">Le suivi d'une garde à l'autre apparaîtra à partir de la deuxième garde auditée.</div>`;
  return `<table class="jtab aud-tab aud-hist"><thead><tr><th>Garde</th><th>Patients</th><th>Temps moyen</th><th>Écarts</th><th>IA</th><th>Sans fiche</th></tr></thead><tbody>${keys.map(k=>{const h=H[k];return `<tr class="${k===gk?"cur":""}"><td>${esc(fmtKey(k))}</td><td>${h.n}</td><td>${h.avg!=null?String(h.avg).replace(".",",")+" min":"—"}</td><td>${h.ecarts||0}</td><td>${h.ia||0}/${h.n}</td><td>${h.sans||0}</td></tr>`;}).join("")}</tbody></table>`;}
function auditCardHTML(gk){const A=AUDIT.cache[gk];if(!A){if(!AUDIT.busy[gk])auditPrepare(gk).then(()=>{if(state.view==="fin"||state.view==="audit")render();}).catch(()=>{});return `<div class="aud-card"><b>Autocritique de la garde</b> <span class="hint">calcul en cours sur l'appareil…</span></div>`;}
  if(!A.n)return "";return `<div class="aud-card"><div><b>Autocritique de la garde</b> · ${A.n} dossier(s) · ${A.ecarts} écart(s) aux fiches · ${A.props.length} proposition(s)${A.ia.doss?" · IA sur "+A.ia.doss+" dossier(s)":" · sans IA"}${A.ia.sans.length?" · "+A.ia.sans.length+" sans fiche":""}</div><button type="button" class="btn p sm" data-audit="${esc(gk)}">Voir l'audit</button></div>`;}
function renderAudit(){const m=$("#main");const gk=state.jg||gardeKey(Date.now());const A=AUDIT.cache[gk];
  const gardes=[...new Set(JOURNAL.map(e=>gardeKey(e.ts)).concat(Object.keys(AUDIT.hist||{})))].sort().reverse();if(!gardes.includes(gk))gardes.unshift(gk);
  const head=`<div class="jhead"><button class="btn s" id="au_back">← Fin de garde</button><h1>Audit de garde</h1><span style="flex:1"></span>${topbarBtns()}${lockBtnHTML()}</div>
   <div class="nhopts"><label>Garde <select id="au_garde">${gardes.map(g=>`<option value="${g}" ${g===gk?"selected":""}>${fmtKey(g)}${(GARDES[g]||{}).code?" · "+GARDES[g].code:""}</option>`).join("")}</select></label></div>`;
  if(!A){m.innerHTML=head+`<div class="hint">Calcul de l'audit sur l'appareil…</div>`;if(!AUDIT.busy[gk])auditPrepare(gk).then(()=>{if(state.view==="audit")render();}).catch(e=>{m.insertAdjacentHTML("beforeend",`<div class="alert">Audit impossible : ${esc(e.message||e)}</div>`);});}
  else{const rows=auditFicheRows(A);const ai=(AUDIT.hist&&AUDIT.hist[gk]&&AUDIT.hist[gk].ai)||null;
    m.innerHTML=head+`<div class="audit">
   <div class="hint">Tout est calculé sur l'appareil à partir du journal, des dossiers validés, de vos ajouts et retraits et de la tournée : rien ne sort. L'audit ne juge pas la médecine ; il montre ce que vos documents disent de votre pratique pour adapter les fiches, jusqu'à ne plus avoir besoin de l'IA.</div>
   ${A.n?"":`<div class="hint">Aucun patient enregistré pour cette garde.</div>`}
   <section class="aud-sec"><h2>Rythme</h2><div class="jsum"><div>Patients : <b>${A.n}</b> <span class="hint">(${A.vis} visite(s), ${A.cons} consultation(s))</span></div>${A.avg!=null?`<div>Temps moyen : <b>${String(A.avg).replace(".",",")} min</b> <span class="hint">(${A.durs.length} chronométrés, max ${Math.max(...A.durs)} min)</span></div>`:""}${A.tour.done?`<div>Tournée : <b>${A.tour.done}</b> visite(s)${A.tour.km?`, ${String(Math.round(A.tour.km*10)/10).replace(".",",")} km`:""}${A.tour.place.length?`, sur place ${Math.round(A.tour.place.reduce((a,b)=>a+b,0)/A.tour.place.length)} min en moyenne`:""}</div>`:""}</div></section>
   <section class="aud-sec"><h2>Fiches et écarts <span class="hint">${A.ecarts} écart(s)</span></h2>${rows.length?(isPhone()?rows.map(r=>`<div class="aud-fiche"><div><b>${esc(r.pn)}</b> · ${r.f.n} dossier(s)${r.avg!=null?" · "+r.avg+" min"+(r.f.prev?" (fiche : "+r.f.prev+" min)":""):""}</div><div>${r.ec.length?r.ec.map(esc).join("<br>"):'<span class="hint">aucun écart</span>'}</div>${r.miss.length?`<div class="hint">non retrouvé dans l'observation : ${r.miss.map(esc).join(", ")}</div>`:""}</div>`).join(""):`<table class="jtab aud-tab"><thead><tr><th>Fiche</th><th>Dossiers</th><th>Temps</th><th>Écarts et vérifications</th></tr></thead><tbody>${rows.map(r=>`<tr><td>${esc(r.pn)}</td><td>${r.f.n}</td><td>${r.avg!=null?r.avg+" min":"—"}${r.f.prev?`<div class="hint">fiche : ${r.f.prev} min</div>`:""}</td><td>${r.ec.length?r.ec.map(esc).join("<br>"):'<span class="hint">aucun écart</span>'}${r.miss.length?`<div class="hint">non retrouvé dans l'observation : ${r.miss.map(esc).join(", ")}</div>`:""}</td></tr>`).join("")}</tbody></table>`)+`<div class="hint">« Non retrouvé » : élément de la liste de vérification de la fiche absent du texte de l'observation (recherche de mots, indicatif).</div>`:'<div class="hint">Aucune fiche utilisée.</div>'}</section>
   <section class="aud-sec"><h2>Propositions <span class="hint">${A.props.length}</span></h2>${A.props.length?A.props.map((p,i)=>`<div class="aud-prop"><span>${p.k==="add"?"Ajouter par défaut":"Retirer par défaut"} <b>${esc(p.lab)}</b> dans « ${esc(p.pack)} » <span class="hint">(${p.n} fois cette garde${p.tot&&p.tot!==p.n?", "+p.tot+" au total":""})</span></span><button type="button" class="btn p sm" data-audapply="${i}">Appliquer</button></div>`).join("")+`<div class="hint">Appliqué = inscrit dans « mes ajouts / mes retraits par défaut » de la fiche (mémoire chiffrée de votre profil) ; chaque ligne reste modifiable patient par patient.</div>`:'<div class="hint">Rien à proposer : vos ordonnances suivent les fiches, ou les écarts restent isolés (une proposition naît dès 2 fois dans la garde ou 3 fois au total).</div>'}</section>
   <section class="aud-sec"><h2>Documents</h2><div class="jsum"><div>Feuilles imprimées : <b>${A.docs.sheets}</b></div><div>Envois : <b>${A.docs.sent}</b></div><div>Compte rendu copié : <b>${A.docs.cr}</b>/${A.n}</div><div>Courriers : <b>${A.docs.let}</b>${A.docs.letFree?` <span class="hint">(${A.docs.letFree} avec texte libre)</span>`:""}</div><div>Certificats : <b>${A.docs.cert}</b></div><div>Arrêts de travail : <b>${A.docs.at.length}</b></div>${A.docs.none?`<div>Validés sans impression : <b>${A.docs.none}</b></div>`:""}${A.docs.libre?`<div>Texte libre : <b>${A.docs.libre}</b> dossier(s)</div>`:""}${A.docs.extra?`<div>Lignes ajoutées à la main : <b>${A.docs.extra}</b> dossier(s)</div>`:""}</div>${A.atRef.length?`<div class="hint">Arrêts hors référentiel CNAM de la fiche : ${A.atRef.map(a=>esc(a.pack)+" "+a.j+" j (référentiel "+esc(a.ref)+" j)").join(" ; ")}.</div>`:""}</section>
   <section class="aud-sec"><h2>IA et dictées</h2><div class="jsum"><div>Dossiers avec IA : <b>${A.ia.doss}</b>/${A.n}</div><div>Dictées : <b>${A.ia.dict}</b></div><div>Sans fiche : <b>${A.ia.sans.length}</b></div></div>${A.ia.sans.length?`<div class="hint">Fiches à demander (dossiers sans fiche) : ${A.ia.sans.map(s=>esc(s.code)+(s.motif?" « "+esc(s.motif)+" »":"")).join(" ; ")}.</div>`:""}</section>
   <section class="aud-sec"><h2>D'une garde à l'autre</h2>${auditHistHTML(gk)}</section>
   <section class="aud-sec"><h2>Relecture IA du bilan <span class="hint">facultative</span></h2>${ai?`<div class="aud-ai"><div class="hint">Reçue à ${fmtH(ai.ts)} · bilan chiffré sans identité, aucune posologie</div>${(ai.j.lecons||[]).length?`<b>Leçons</b><ul>${ai.j.lecons.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>`:""}${(ai.j.fiches||[]).length?`<b>Fiches</b><ul>${ai.j.fiches.map(x=>`<li><b>${esc(x.fiche||"")}</b> : ${esc(x.proposition||"")}</li>`).join("")}</ul>`:""}${(ai.j.organisation||[]).length?`<b>Organisation</b><ul>${ai.j.organisation.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>`:""}${ai.j.priorite?`<div><b>Priorité :</b> ${esc(ai.j.priorite)}</div>`:""}</div>`:`<div class="hint">Envoie le bilan chiffré (noms de fiches, comptes, libellés de lignes ; aucune identité, aucun texte de patient) pour cinq leçons et des propositions de fiches. Écran « Ce qui part » comme d'habitude.</div>`}</section>
   <div class="lesbtn"><button type="button" class="btn p" id="au_copy">Copier l'audit</button><button type="button" class="btn s" id="au_ai">${ai?"Relecture IA à nouveau":"Relecture IA du bilan"}</button><button type="button" class="btn s" id="au_fin">Fin de garde</button></div>
   <div class="hint">« Copier l'audit » : texte à coller dans vos notes, ou à transmettre pour faire évoluer le catalogue de fiches (fiches à créer, écarts répétés).</div></div>`;
    m.querySelectorAll("[data-audapply]").forEach(b=>b.onclick=()=>{const pr=A.props[+b.dataset.audapply];if(pr){pr.gk=gk;auditApply(pr);}});
    const cp=$("#au_copy");if(cp)cp.onclick=async()=>{const ok=await copyText(auditText(A,false));cp.textContent=ok?"Audit copié ✓":"Copie impossible";setTimeout(()=>{cp.textContent="Copier l'audit";},1500);};
    const ab=$("#au_ai");if(ab)ab.onclick=()=>{if(!A.n){toast("Aucun dossier à relire");return;}try{aiPrepare("audit",{text:auditText(A,true),gk});}catch(e){toast("IA indisponible : "+(e.message||e));}};
    const fb=$("#au_fin");if(fb)fb.onclick=()=>{state.view="fin";render();};}
  themeApply();$("#au_back").onclick=()=>{state.view="fin";render();};$("#au_garde").onchange=ev=>{state.jg=ev.target.value;render();};}
document.addEventListener("click",ev=>{const b=ev.target.closest&&ev.target.closest("[data-audit]");if(!b)return;ev.preventDefault();const gk=b.dataset.audit;if(gk)state.jg=gk;state.view="audit";try{const jm=document.getElementById("jmenu");if(jm)jm.hidden=true;}catch(e){}render();});
'''

AI_SYS_AUDIT_JS = r'''
const AI_SYS_AUDIT=AI_SYS_COMMUN+`
TÂCHE : autocritique de fin de garde d'un médecin de SOS Médecins, à partir d'un BILAN CHIFFRÉ (noms de fiches de prescription, nombres de dossiers, lignes ajoutées ou retirées par rapport aux fiches, durées et doses choisies, vérifications non retrouvées, durées de visite prévues et réalisées, documents produits, part de l'IA). Aucune donnée de patient n'est transmise : n'en déduis aucune. Objectif du médecin : des fiches qui suivent sa pratique pour ne plus dépendre de l'IA. Clés du JSON :
"lecons": trois à cinq phrases courtes, factuelles, tirées des chiffres transmis (écarts répétés, vérifications manquantes, temps par fiche, documents oubliés), sans jugement ;
"fiches": liste de {"fiche":"nom exact de la fiche","proposition":"modification de défaut à envisager (ligne à cocher ou décocher par défaut, consigne, vérification à rendre visible), formulée comme une question au médecin"} ; jamais de posologie, de dose ni de durée de traitement ; [] si rien ;
"organisation": zéro à trois phrases sur le temps et la tournée (temps par fiche contre durée prévue, visites sans impression, compte rendu non copié) ; [] si rien ;
"priorite": une phrase : le seul point à travailler en priorité à la prochaine garde, d'après ces chiffres.`;
'''

REPL=[
 ("module Audit de garde (avant renderFin)",
  "function renderFin(){\n",
  AUDIT_JS.lstrip("\n")+"function renderFin(){\n"),
 ("répartiteur : vue audit",
  '  if(state.view==="fin"){renderFin();return;}\n',
  '  if(state.view==="fin"){renderFin();return;}\n  if(state.view==="audit"){renderAudit();return;}\n'),
 ("Fin de garde : carte Autocritique en tête",
  '<div class="gbar"><b>${esc(gardeTitle(gk))}</b></div>${gardeEditorHTML(gk)}',
  '<div class="gbar"><b>${esc(gardeTitle(gk))}</b></div>${auditCardHTML(gk)}${gardeEditorHTML(gk)}'),
 ("menu ⋯ : entrée Audit de garde",
  '<button type="button" class="btn ghost" data-blkorg>Organiser ma fiche (ordre des blocs)</button>',
  '<button type="button" class="btn ghost" data-blkorg>Organiser ma fiche (ordre des blocs)</button><button type="button" class="btn ghost" data-audit="">Audit de garde (autocritique)</button>'),
 ("en-tête du journal : bouton Audit",
  'id="j_fin">Fin de garde<',
  'id="j_fin">Fin de garde</button><button class="btn s" data-audit="" title="Autocritique de la garde : fiches, écarts, documents, IA">Audit<'),
 ("chargement du profil : historique des audits",
  "try{await rnwLoad();}catch(e){}\n",
  "try{await rnwLoad();}catch(e){}try{await auditLoad();}catch(e){}\n", 1),
 ("IA : consigne système de l'autocritique",
  "/* ---- Préparation de l'envoi (rien ne part ici) ---- */",
  AI_SYS_AUDIT_JS.lstrip("\n")+"/* ---- Préparation de l'envoi (rien ne part ici) ---- */"),
 ("IA : libellé de la fonction",
  'const AI_FN={obs:"Dictée → observation",plan:"Dictée → synthèse",cr:"Compte rendu",let:"Courrier",doc:"Document ou image"};',
  'const AI_FN={obs:"Dictée → observation",plan:"Dictée → synthèse",cr:"Compte rendu",let:"Courrier",doc:"Document ou image",audit:"Autocritique de la garde"};'),
 ("IA : préparation de la demande audit (bilan chiffré, sans patient)",
  '  else{if(!p){alert("Choisis d\'abord une fiche : le compte rendu et le courrier partent de la consultation en cours.");return null;}',
  '  else if(kind==="audit"){const t=String(opt.text||"").trim();if(!t)return null;system=AI_SYS_AUDIT;parts=[t];build=a=>"BILAN CHIFFRÉ DE LA GARDE (aucune identité, aucun texte de patient)\\n"+a[0];maxT=1600;fns=["audit"];} /* 29/11/2026 : autocritique de fin de garde */\n'
  '  else{if(!p){alert("Choisis d\'abord une fiche : le compte rendu et le courrier partent de la consultation en cours.");return null;}'),
 ("IA : réception de l'autocritique",
  '    if(P.kind==="plan"){AI.busy=false;aiPlanReceive(j,P);aiPlanNext();return;}',
  '    if(P.kind==="audit"){AI.busy=false;try{const gk=(P.opt&&P.opt.gk)||gardeKey(Date.now());if(!AUDIT.loaded)await auditLoad();AUDIT.hist[gk]=Object.assign(AUDIT.hist[gk]||{},{ai:{ts:Date.now(),j}});auditSave();}catch(e){}toast("Relecture IA du bilan reçue");if(state.view==="audit")render();aiPlanNext();return;} /* 29/11/2026 */\n'
  '    if(P.kind==="plan"){AI.busy=false;aiPlanReceive(j,P);aiPlanNext();return;}'),
 ("CSS de l'audit",
  ".jsum{display:flex;flex-wrap:wrap;gap:8px 18px;padding:8px 10px;background:#f7f8fc;border-radius:10px;margin:8px 0;font-size:14px}",
  ".jsum{display:flex;flex-wrap:wrap;gap:8px 18px;padding:8px 10px;background:#f7f8fc;border-radius:10px;margin:8px 0;font-size:14px}\n"
  ".audit h2{font-size:17px;margin:4px 0 6px}.audit h2 .hint{font-weight:400;font-size:13px}.aud-sec{border:1px solid var(--line);border-radius:10px;padding:8px 12px;margin:8px 0;background:var(--panel)}.aud-card{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;justify-content:space-between;border:1px solid var(--gold);border-radius:10px;padding:8px 12px;margin:8px 0;background:var(--panel)}.aud-prop{display:flex;gap:8px 12px;align-items:center;flex-wrap:wrap;margin:6px 0;padding:6px 0;border-bottom:1px solid var(--line)}.aud-prop:last-of-type{border-bottom:0}.aud-tab td,.aud-tab th{vertical-align:top}.aud-tab tr.cur td{font-weight:600}.aud-fiche{padding:8px 0;border-bottom:1px solid var(--line)}.aud-fiche:last-of-type{border-bottom:0}.aud-ai ul{margin:4px 0 8px 18px}"),
]

def apply(path):
    raw=open(path,"rb").read(); nl="\r\n" if b"\r\n" in raw[:20000] else "\n"
    s=raw.decode("utf-8")
    for item in REPL:
        lab,a,b=item[0],item[1],item[2]; want=item[3] if len(item)>3 else 1
        a2=a.replace("\n",nl); b2=b.replace("\n",nl); n=s.count(a2)
        if n!=want: sys.exit(f"ÉCHEC {path} : « {lab} » trouvé {n} fois (attendu {want}) — rien n'est écrit")
        s=s.replace(a2,b2)
    open(path,"wb").write(s.encode("utf-8"))
    print(f"{path} : {len(REPL)} remplacements appliqués")

if __name__=="__main__":
    for p in sys.argv[1:]: apply(p)
