# -*- coding: utf-8 -*-
"""Rustine du 18/12/2026 — plusieurs fiches pour un même patient, lignes libres multiples (branche ia).

Usage : git checkout -- index.html && python tools/multi_fiches.py index.html
Rejouable : chaque remplacement est compté (exactement une occurrence attendue, sinon arrêt), fins de ligne CRLF conservées.

Ce que la rustine change :
- currentPack() : la fusion de plusieurs fiches dédoublonne par médicament (marque ou DCI, même âge de ligne, même forme au poids,
  même variante simple / à risque) et par texte normalisé ailleurs ; les courriers et les feuilles « texte » (protocole, interprétation)
  restent une feuille par fiche ; le résultat est mémorisé (recalcul seulement si la sélection change).
- selAdd / selRemove / selRemap : ajouter ou retirer une fiche conserve ce qui est coché, décoché, modifié ou ajouté (états re-clés
  par type de feuille et texte de ligne) ; mode complet (catalogue, bloc Sélection, « Autre version »), Express (« + motif »,
  chips ×, certificats enfant malade / absence scolaire).
- Express : « + motif » ouvre le choix d'une seconde fiche (la première reste ouverte), chips avec × quand il y a plusieurs fiches,
  gravité de chaque fiche dans le bandeau.
- Lignes libres : Entrée ajoute le texte tel quel quand il a plusieurs mots qui n'abrègent pas la première proposition (sgEnterPick) ;
  bouton « ＋ Ajouter tel quel » sous les propositions ; plus d'erreur silencieuse en mode complet quand aucune proposition ne
  correspond (le div d'aide répondait à « .sg ») ; un doublon n'est jugé que sur une marque connue (ordoBrandKnown).
- Courrier et arrêt de travail : motif « A et B » quand plusieurs fiches.
"""
import io, sys
P = sys.argv[1] if len(sys.argv) > 1 else "index.html"
raw = io.open(P, encoding="utf-8", newline="").read()
CRLF = "\r\n" in raw
s = raw.replace("\r\n", "\n")
N = 0
def apply(old, new, count=1):
    global s, N
    n = s.count(old)
    if n != count:
        sys.stderr.write("ÉCHEC : %d occurrence(s) au lieu de %d pour : %s\n" % (n, count, old[:100].replace("\n", "⏎")))
        sys.exit(1)
    s = s.replace(old, new); N += 1

# ---------------------------------------------------------------- 1. fusion des fiches, selAdd / selRemove / selRemap
apply(r"""function currentPack(){
  const idx=selIdx(); if(!idx.length) return null;
  if(idx.length===1) return PACKS[idx[0]];
  const order=["med","ide","dm","bio","img","kine","podo","cert","let","agenda","cons","memo"];
  const by={}; const seen={}; let fields=[]; let nopatient=true; let body=false;
  idx.forEach(i=>{const p=PACKS[i]; if(p.fields) fields=[...new Set([...fields,...p.fields])]; if(p.body) body=true; if(!p.nopatient) nopatient=false;
    p.s.forEach(sh=>{ const k=sh.k==="agenda"?"agenda"+(sh.cols?sh.cols.join(""):""):sh.k; const key=k;
      if(!by[key]) by[key]=Object.assign({},sh,{l:[]}); seen[key]=seen[key]||new Set();
      sh.l.forEach(l=>{ const t=norm(typeof l==="string"?l:l.t); if(seen[key].has(t)) return; seen[key].add(t); by[key].l.push(l); (by[key].src=by[key].src||[]).push(p.n); }); });});
  const s=Object.keys(by).sort((x,y)=>order.indexOf(by[x].k)-order.indexOf(by[y].k)).map(k=>by[k]);
  return {n:idx.map(i=>PACKS[i].n).join(" + "),k:"",fields,nopatient,body,s,merged:true};
}
""", r"""/* 18/12/2026 — plusieurs fiches pour un même patient : fusion dédoublonnée (médicament : marque ou DCI, même âge de ligne, même forme au poids,
   même variante simple / à risque ; ailleurs : texte normalisé), une feuille par fiche pour les courriers et les feuilles « texte »,
   résultat mémorisé ; selAdd / selRemove gardent le travail du médecin (selRemap re-clé les états par type de feuille et texte de ligne). */
const CP_CACHE={key:"",val:null};
function selSep(k){return k==="let"||!!(TYPES[k]&&TYPES[k].txt&&k!=="cert"&&k!=="memo");} /* une feuille par fiche : courrier, protocole, interprétation */
function selLineKey(k,l){const o=(l&&typeof l==="object")?l:{};const t=typeof l==="string"?l:String(o.t||"");const sr=o.sr||"";const base=t.replace(/^(\{[^}]*\})+/,"").trim();
  if(k==="med"){let b="";try{b=brandKey(base)||((medOf(base)||{}).n||"").toUpperCase();}catch(e){b="";}
    if(b&&b.length>2)return "b:"+norm(b)+"|"+(lineAge(t)||"")+"|"+(o.wmin||"")+"-"+(o.wmax||"")+"|"+sr;}
  return "t:"+norm(base.replace(/\([^)]*\)/g," ").replace(/[\s.;,:]+$/,""))+"|"+sr;}
function shMKey(sh,pn,j){if(sh.mk)return sh.mk;const k=sh.k;if(k==="agenda")return "agenda"+(sh.cols?sh.cols.join(""):"");return selSep(k)?k+"#"+pn+"#"+(j||0):k;}
function currentPack(){
  const idx=selIdx(); if(!idx.length) return null;
  if(idx.length===1) return PACKS[idx[0]];
  const ck=idx.join(",")+"|"+idx.map(i=>{const p=PACKS[i];return p?p.s.length+":"+p.s.reduce((a,sh)=>a+(sh.l?sh.l.length:0),0):"-";}).join(",");
  if(CP_CACHE.key===ck&&CP_CACHE.val)return CP_CACHE.val;
  const order=["med","ide","dm","bio","img","kine","podo","cert","let","agenda","cons","memo"];const oi=k=>{const i=order.indexOf(k);return i<0?order.length:i;};
  const by={}; const seen={}; const ks=[]; let fields=[]; let nopatient=true; let body=false;
  idx.forEach(i=>{const p=PACKS[i]; if(!p) return; if(p.fields) fields=[...new Set([...fields,...p.fields])]; if(p.body) body=true; if(!p.nopatient) nopatient=false; const cnt={};
    p.s.forEach(sh=>{ const k=sh.k; cnt[k]=(cnt[k]||0)+1; const key=shMKey(sh,p.n,cnt[k]-1);
      if(!by[key]){by[key]=Object.assign({},sh,{l:[],mk:key,src:[]});ks.push(key);} seen[key]=seen[key]||new Set();
      sh.l.forEach(l=>{ const t=selLineKey(k,l); if(seen[key].has(t)) return; seen[key].add(t); by[key].l.push(l); by[key].src.push(p.n); }); });});
  const s=ks.map(k=>by[k]).sort((x,y)=>oi(x.k)-oi(y.k));
  const val={n:idx.map(i=>PACKS[i].n).join(" + "),k:"",fields,nopatient,body,s,merged:true,ids:idx.slice()};
  CP_CACHE.key=ck;CP_CACHE.val=val;return val;
}
function selReset(){state.off={};state.lo={};state.gs={};state.edits={};state.f={};state.libre={};state.extra={};}
function selApply(cur,before){cur=[...new Set(cur)];state.sel=cur.length===0?null:cur.length===1?cur[0]:cur;if(!cur.length){selReset();return;}selRemap(before,currentPack());}
function selAdd(i){if(i==null||!PACKS[i])return false;const idx=selIdx();if(idx.includes(i)){try{toast("Fiche déjà ouverte : "+PACKS[i].n);}catch(e){}return false;}const before=currentPack();selApply([...idx,i],before);return true;}
function selRemove(i){const idx=selIdx();if(!idx.includes(i))return false;const before=currentPack();selApply(idx.filter(x=>x!==i),before);return true;}
/* re-clé les états du patient quand la liste des fiches change : feuilles par type (shMKey), lignes par texte ; les lignes d'une fiche retirée disparaissent, les ajouts libres suivent leur feuille */
function selRemap(oldP,newP){try{if(!oldP||!newP||oldP===newP)return;
  const keysOf=p=>{const cnt={};return p.s.map(sh=>{cnt[sh.k]=(cnt[sh.k]||0)+1;return shMKey(sh,p.n,cnt[sh.k]-1);});};
  const ok=keysOf(oldP),nk=keysOf(newP);const siMap={};ok.forEach((k,si)=>{const j=nk.indexOf(k);if(j>=0)siMap[si]=j;});
  const lt=l=>norm(typeof l==="string"?l:String((l&&l.t)||""));
  const keyMap={};ok.forEach((k,si)=>{const j=siMap[si];if(j===undefined)return;const NL=newP.s[j].l.map(lt);const used=new Set();
    oldP.s[si].l.forEach((l,li)=>{const t=lt(l);const nj=NL.findIndex((x,q)=>x===t&&!used.has(q));if(nj<0)return;used.add(nj);keyMap[si+"-"+li]=j+"-"+nj;});});
  const mapKey=key=>{key=String(key);let m=/^(\d+)-(\d+)(-\d+)?$/.exec(key);if(m){const b=keyMap[m[1]+"-"+m[2]];return b===undefined?null:b+(m[3]||"");}
    m=/^([a-z]+)(\d+)(-.*)?$/.exec(key);if(m){const j=siMap[m[2]];if(j===undefined)return null;return m[1]+j+(m[3]||"");}return key;};
  const lo={};Object.keys(state.lo||{}).forEach(k=>{const n=mapKey(k);if(n!==null)lo[n]=state.lo[k];});state.lo=lo;
  const gs={};Object.keys(state.gs||{}).forEach(k=>{const m=/^(\d+):(.*)$/.exec(k);if(!m)return;const j=siMap[m[1]];if(j===undefined)return;const v=state.gs[k];const nv=(v==null)?v:mapKey(v);if(v!=null&&nv===null)return;gs[j+":"+m[2]]=nv;});state.gs=gs;
  const ed={};Object.keys(state.edits||{}).forEach(si=>{const j=siMap[si];if(j===undefined)return;const o=state.edits[si]||{};Object.keys(o).forEach(k=>{const n=mapKey(k);if(n!==null)(ed[j]=ed[j]||{})[n]=o[k];});});state.edits=ed;
  const bySi=o=>{const r={};Object.keys(o||{}).forEach(si=>{const j=siMap[si];if(j!==undefined)r[j]=o[si];});return r;};
  state.extra=bySi(state.extra);state.libre=bySi(state.libre);state.off=bySi(state.off);
  ["atbDur","atbDose"].forEach(f=>{if(!state[f])return;const r={};Object.keys(state[f]).forEach(k=>{const i=k.indexOf("|");if(i<0)return;const j=siMap[k.slice(0,i)];const n2=mapKey(k.slice(i+1));if(j===undefined||n2===null)return;r[j+"|"+n2]=state[f][k];});state[f]=r;});
}catch(e){console.warn("selRemap",e);}}
""")

# ---------------------------------------------------------------- 2. bascule d'âge réutilisable (ageSwapIdx)
apply(r"""function autoAgePack(){
  const a=ageY(); if(!a) return; const child=a.y<15;
  const swap=i=>{const n=PACKS[i].n; let target=null;
    if(child&&/ — adulte$/.test(n)) target=n.replace(/ — adulte$/," — enfant");
    else if(!child&&/ — enfant$/.test(n)) target=n.replace(/ — enfant$/," — adulte");
    else if(child&&!/enfant/.test(n)){const t=n+" — enfant";if(PACKS.some(p=>p.n===t))target=t;}
    if(!target) return i; const j=PACKS.findIndex(p=>p.n===target); if(j<0) return i; (ADAPT_NOTES.pack=ADAPT_NOTES.pack||[]).push("Pack « "+PACKS[j].n+" » sélectionné d'après l'âge"); return j;};
  const idx=selIdx(); if(!idx.length) return; const nidx=idx.map(swap); if(nidx.some((v,k)=>v!==idx[k])){state.sel=nidx.length===1?nidx[0]:nidx;state.off={};state.lo={};state.gs={};state.edits={};}
}""", r"""function ageSwapIdx(i){const a=ageY(); if(!a||!PACKS[i]) return i; const child=a.y<15; const n=PACKS[i].n; let target=null; /* 18/12/2026 : variante d'âge d'une fiche (aussi pour « + motif ») */
    if(child&&/ — adulte$/.test(n)) target=n.replace(/ — adulte$/," — enfant");
    else if(!child&&/ — enfant$/.test(n)) target=n.replace(/ — enfant$/," — adulte");
    else if(child&&!/enfant/.test(n)){const t=n+" — enfant";if(PACKS.some(p=>p.n===t))target=t;}
    if(!target) return i; const j=PACKS.findIndex(p=>p.n===target); if(j<0) return i; (ADAPT_NOTES.pack=ADAPT_NOTES.pack||[]).push("Pack « "+PACKS[j].n+" » sélectionné d'après l'âge"); return j;}
function autoAgePack(){
  const idx=selIdx(); if(!idx.length) return; const nidx=idx.map(ageSwapIdx); if(nidx.some((v,k)=>v!==idx[k])){state.sel=nidx.length===1?nidx[0]:nidx;state.off={};state.lo={};state.gs={};state.edits={};}
}""")

# ---------------------------------------------------------------- 3. mode complet : catalogue, bloc Sélection, « Autre version »
apply(r"""const un=()=>{let cur=selIdx().filter(x=>x!==i);state.sel=cur.length===0?null:cur.length===1?cur[0]:cur;state.off={};state.lo={};state.gs={};state.edits={};state.f={};state.libre={};state.extra={};render();search($("#q").value);}; /* 16/10/2026 n° 10 : l'observation et la dictée sont conservées */""",
      r"""const un=()=>{selRemove(i);render();search($("#q").value);}; /* 16/10/2026 n° 10 : l'observation et la dictée sont conservées ; 18/12/2026 : retirer une fiche garde les lignes, choix et ajouts des autres (selRemove) */""")
apply(r"""    const reset=()=>{state.off={};state.lo={};state.gs={};state.edits={};state.f={};state.libre={};state.extra={};}; /* n° 10 : observation conservée */
    const toggle=()=>{let cur=selIdx();if(cur.includes(i)){cur=cur.filter(x=>x!==i);}else cur=[...cur,i];state.sel=cur.length===0?null:cur.length===1?cur[0]:cur;reset();render();search($("#q").value);};""",
      r"""    const toggle=()=>{if(selIdx().includes(i))selRemove(i);else selAdd(i);render();search($("#q").value);}; /* n° 10 : observation conservée ; 18/12/2026 : une fiche ajoutée s'unit à la fiche ouverte sans rien perdre (selAdd / selRemap) */""")
apply(r"""t.onclick=()=>{let cur=selIdx();cur=cur.includes(tw.i)?cur.filter(x=>x!==tw.i):[...cur,tw.i];state.sel=cur.length===0?null:cur.length===1?cur[0]:cur;reset();render();search($("#q").value);};res.appendChild(t);});""",
      r"""t.onclick=()=>{if(selIdx().includes(tw.i))selRemove(tw.i);else selAdd(tw.i);render();search($("#q").value);};res.appendChild(t);});""")

# ---------------------------------------------------------------- 4. ligne libre, mode complet
apply(r"""if(kind==="med"){ordoSuggBox(box,si,q,addLine);return;}""", r"""if(kind==="med"){ordoSuggBox(box,si,q,addLine,e.value.trim());return;}""")
apply(r"""b.className="sg"+(ci?" ci":"");b.innerHTML="<b>"+esc(m.n)+(ci?""", r"""b.className="sg"+(ci?" ci":"");b.dataset.hay=m.n;b.innerHTML="<b>"+esc(m.n)+(ci?""")
apply(r"""addLine(t);};box.appendChild(b);});};""", r"""addLine(t);};box.appendChild(b);});sgFreeBtn(box,e.value.trim(),addLine);};""")
apply(r"""e.onkeydown=ev=>{if(ev.key==="Enter"){ev.preventDefault();const f=box.querySelector(".sg:not(.ci)")||box.querySelector(".sg");const q=e.value.trim();if(f)f.onmousedown(ev);else if(q)addLine(q,true);}if(ev.key==="Escape")box.innerHTML="";};""",
      r"""e.onkeydown=ev=>{if(ev.key==="Enter"){ev.preventDefault();const q=e.value.trim();const f=sgEnterPick(box,q);if(f)f.onmousedown(ev);else if(q.length>=2)addLine(q,true);}if(ev.key==="Escape")box.innerHTML="";}; /* 18/12/2026 : un texte de plusieurs mots qui n'abrège pas la proposition est ajouté tel quel (sgEnterPick) ; plus d'erreur quand seul le div d'aide est affiché */""")

# ---------------------------------------------------------------- 5. propositions : bouton « Ajouter tel quel », Entrée
apply(r"""function ordoSuggBox(box,si,q,add){if(!box)return;box.innerHTML="";const list=ordoSuggest(si,q);
  if(!list.length){if(q.length>=3)box.innerHTML='<div class="sg hint">Aucune proposition : Entrée ajoute le texte tel quel (écrire la posologie).</div>';return;}
  list.forEach(x=>{const b=document.createElement("button");b.type="button";b.className="sg"+(x.tag==="habituel"||x.tag==="souvent ici"?" mine":"");let prev="";try{prev=fill(x.t).s;}catch(e){prev=x.t;}
    b.innerHTML="<b>"+esc(x.n)+'</b> <span class="otag '+esc(x.tag.replace(/\s/g,""))+'">'+esc(x.tag)+"</span><small>"+esc(String(prev).replace(/\{[^}]*\}/g,"…").slice(0,130))+"</small>";
    b.onmousedown=ev=>{ev.preventDefault();add(x.t,!!x.free);};box.appendChild(b);});}""",
      r"""/* 18/12/2026 — ligne libre : Entrée prend la première proposition pour un mot seul (abréviation : vog, augm, amox) ou quand chaque mot tapé commence un mot
   du nom (ou de la DCI) de cette proposition ; sinon le texte tapé est ajouté tel quel. Le bouton « ＋ Ajouter tel quel » force la ligne libre d'un toucher. */
function sgTokOK(hay,words){const T=norm(String(hay||"")).split(/[^a-z0-9]+/).filter(Boolean);return words.every(w=>T.some(tk=>tk.startsWith(w)));}
function sgEnterPick(box,raw){if(!box)return null;const f=box.querySelector(".sg:not(.ci):not(.hint):not(.free)")||box.querySelector(".sg.ci");if(!f||typeof f.onmousedown!=="function")return null;
  const words=norm(String(raw||"")).split(/\s+/).filter(Boolean);if(words.length<=1)return f;const hay=f.dataset.hay||((f.querySelector("b")||f).textContent||"");return sgTokOK(hay,words)?f:null;}
function sgFreeBtn(box,raw,add){if(!box)return;raw=String(raw||"").trim();if(raw.length<3)return;const b=document.createElement("button");b.type="button";b.className="sg free";
  b.innerHTML="<b>＋ Ajouter tel quel</b><small>« "+esc(raw)+" » — ligne libre, cochée</small>";b.onmousedown=ev=>{ev.preventDefault();add(raw,true);};box.appendChild(b);}
function ordoSuggBox(box,si,q,add,raw){if(!box)return;box.innerHTML="";const list=ordoSuggest(si,q);raw=String(raw||"").trim();
  if(!list.length){if(raw.length>=3)sgFreeBtn(box,raw,add);else if(q.length>=3)box.innerHTML='<div class="sg hint">Aucune proposition : Entrée ajoute le texte tel quel (écrire la posologie).</div>';return;}
  list.forEach(x=>{const b=document.createElement("button");b.type="button";b.className="sg"+(x.tag==="habituel"||x.tag==="souvent ici"?" mine":"");let prev="";try{prev=fill(x.t).s;}catch(e){prev=x.t;}
    try{b.dataset.hay=x.n+" "+(((medInfo(x.n)||{}).dci)||"");}catch(e){b.dataset.hay=x.n;} /* nom et DCI : le texte tapé abrège-t-il cette proposition ? (Entrée) */
    b.innerHTML="<b>"+esc(x.n)+'</b> <span class="otag '+esc(x.tag.replace(/\s/g,""))+'">'+esc(x.tag)+"</span><small>"+esc(String(prev).replace(/\{[^}]*\}/g,"…").slice(0,130))+"</small>";
    b.onmousedown=ev=>{ev.preventDefault();add(x.t,!!x.free);};box.appendChild(b);});
  if(raw.length>=3&&!list.some(x=>norm(x.n)===norm(raw)))sgFreeBtn(box,raw,add);}""")

# ---------------------------------------------------------------- 6. ligne libre, Express
apply(r"""const show=()=>{ordoSuggBox(box,si,norm(inp.value.trim()),add);};""", r"""const show=()=>{ordoSuggBox(box,si,norm(inp.value.trim()),add,inp.value.trim());};""")
apply(r"""inp.onkeydown=ev=>{if(ev.key==="Enter"){ev.preventDefault();const f=box&&box.querySelector(".sg:not(.hint)");const v=inp.value.trim();if(f)f.onmousedown(ev);else if(v.length>=3)add(v,true);}if(ev.key==="Escape"&&box)box.innerHTML="";};}""",
      r"""inp.onkeydown=ev=>{if(ev.key==="Enter"){ev.preventDefault();const v=inp.value.trim();const f=sgEnterPick(box,v);if(f)f.onmousedown(ev);else if(v.length>=3)add(v,true);else if(v){try{toast("3 caractères au moins");}catch(e){}}}if(ev.key==="Escape"&&box)box.innerHTML="";};} /* 18/12/2026 : plusieurs mots qui n'abrègent pas la proposition → texte ajouté tel quel */""")
apply(r"""placeholder="+ Ajouter un médicament (2 ou 3 lettres : vog, augm, amox…)" """.rstrip(), r"""placeholder="+ Ajouter un médicament (vog, augm, amox…) ou un texte libre (ceinture lombaire…), puis Entrée" """.rstrip())

# ---------------------------------------------------------------- 7. doublon jugé sur une marque connue seulement
apply(r"""function ordoBrand(t){""", r"""function ordoBrandKnown(t){const x=String(t||"").replace(/^(\{[^}]*\})+/,"").trim();return brandKey(x)||((medOf(x)||{}).n||"").toUpperCase()||"";} /* 18/12/2026 : marque connue seulement (jamais le début du texte) : un texte libre n'est pas le « doublon » d'un autre */
function ordoBrand(t){""")
apply(r"""const m=medOf(t);const bk=ordoBrand(t);""", r"""const m=medOf(t);const bk=ordoBrand(t);const bkk=ordoBrandKnown(t);""")
apply(r"""const same=(m&&xm&&norm(xm.n)===norm(m.n))||(bk&&bk.length>3&&ordoBrand(x.t)===bk);""", r"""const same=(m&&xm&&norm(xm.n)===norm(m.n))||(bkk&&bkk.length>3&&ordoBrandKnown(x.t)===bkk);""")
apply(r"""b:ordoBrand(x.t)}));""", r"""b:ordoBrandKnown(x.t)}));""")
apply(r"""const m=((medOf(String(x.fill&&x.fill.s||x.t))||{}).n||"");const b=ordoBrand(x.t);""", r"""const m=((medOf(String(x.fill&&x.fill.s||x.t))||{}).n||"");const b=ordoBrandKnown(x.t);""")

# ---------------------------------------------------------------- 8. Express : gravité de chaque fiche, chips, « + motif »
apply(r"""function xpGravite(p){if(!p)return "";const m=p.s.find(s=>s.k==="memo");""",
      r"""function xpGravite(p){if(!p)return "";if(p.merged&&p.ids){const G=p.ids.map(i=>{const g=xpGravite(PACKS[i]);return g?diagName(PACKS[i])+" : "+g:"";}).filter(Boolean);return G.join("  ·  ");} /* 18/12/2026 : plusieurs fiches → la gravité de chacune */
  const m=p.s.find(s=>s.k==="memo");""")
apply(r"""  const g=xpGravite(p);
  return `<section class="xp xp-s2">${xpHeadHTML()}<div class="xp-fiche"><span class="xp-pn">${esc(p.n)}</span><button type="button" class="lc" id="xp_change">changer</button></div>${g?`<div class="xp-grav" title="${esc(g)}">⚠ ${esc(g)}</div>`:""}""",
      r"""  if(XP.addMode)return `<section class="xp xp-s1 xp-addm">${xpHeadHTML()}<div id="xp_prop">${xpPropHTML()}</div></section>`; /* 18/12/2026 : « + motif » : choix d'une seconde fiche, la première reste ouverte */
  const g=xpGravite(p);const ids=selIdx();
  const fh=ids.length>1?`<span class="xp-pn multi">${ids.map((i,k)=>`<span class="xp-chip">${k?'<span class="xp-chipsep">+</span>':""}${esc(PACKS[i].n)}<button type="button" class="xp-chiprm" data-xprm="${i}" title="Retirer cette fiche : ses lignes seules disparaissent, le reste est gardé" aria-label="Retirer ${esc(PACKS[i].n)}">×</button></span>`).join("")}</span>`:`<span class="xp-pn">${esc(p.n)}</span>`;
  return `<section class="xp xp-s2">${xpHeadHTML()}<div class="xp-fiche">${fh}<button type="button" class="lc" id="xp_addf" title="Ajouter un second motif : les lignes des deux fiches sont réunies, sans doublon">+ motif</button><button type="button" class="lc" id="xp_change">changer</button></div>${g?`<div class="xp-grav" title="${esc(g)}">⚠ ${esc(g)}</div>`:""}""")
apply(r"""function xpPropHTML(){const noSug=xpVisite()&&!xpSuggestOn();const q=noSug?String(XP.q||""):xpMotif();const c=xpCandidates(q);const pi=xpProposed();""",
      r"""/* 18/12/2026 — « + motif » : seconde fiche à réunir à la fiche ouverte (fiches déjà ouvertes exclues, recherche propre XP.aq) */
function xpAddHTML(){const cp=currentPack();const q=String(XP.aq||"");let c={ok:[],other:[]};try{c=xpCandidates(q)||c;}catch(e){}const S=new Set(selIdx());const ok=(c.ok||[]).filter(i=>!S.has(i)),other=(c.other||[]).filter(i=>!S.has(i));
  const btn=(i,cls)=>`<button type="button" class="xp-cand${cls||""}" data-xppick="${i}">${esc(PACKS[i].n)}</button>`;
  return `<div class="xp-prop add"><div class="xp-lbl">Ajouter un motif à « ${esc(diagName(cp))} »</div><div class="xp-other"><input id="xp_q" value="${esc(q)}" placeholder="Motif, symptôme, organe" autocomplete="off"><div class="xp-cands">${ok.slice(0,15).map(i=>btn(i)).join("")||'<span class="hint">Aucune autre fiche pour ce motif et cet âge.</span>'}</div>${other.length?`<button type="button" class="lc" id="xp_others">${XP.others?"▾":"▸"} Autres âges (${other.length})</button>${XP.others?`<div class="xp-cands">${other.slice(0,15).map(i=>btn(i," alt")).join("")}</div>`:""}`:""}</div>
   <div class="hint">Les lignes des deux fiches sont réunies, les doublons retirés ; ce qui est coché, décoché ou ajouté est conservé.</div><div class="xp-acts"><button type="button" class="btn s" id="xp_addcancel">Annuler</button></div></div>`;}
function xpPropHTML(){if(XP.addMode&&currentPack())return xpAddHTML();const noSug=xpVisite()&&!xpSuggestOn();const q=noSug?String(XP.q||""):xpMotif();const c=xpCandidates(q);const pi=xpProposed();""")
apply(r"""function xpConfirm(i){if(i==null||!PACKS[i])return;state.sel=i;""",
      r"""function xpConfirm(i){if(i==null||!PACKS[i])return;if(XP.addMode){XP.addMode=false;XP.aq="";XP.list=false;XP.others=false;state.xpPick=null;const j=ageSwapIdx(i);if(selAdd(j)){try{toast("Fiche ajoutée : "+PACKS[j].n);}catch(e){}}render();setTimeout(()=>{const c=document.querySelector(".xp");if(c)c.scrollIntoView({block:"start"});},0);return;} /* 18/12/2026 : « + motif » : la fiche s'ajoute à celle ouverte */
  state.sel=i;""")
apply(r"""const xq=q("xp_q");if(xq)xq.oninput=()=>{if(xpVisite()&&!xpSuggestOn())XP.q=xq.value;else state.xpMotif=xq.value;""",
      r"""const xq=q("xp_q");if(xq)xq.oninput=()=>{if(XP.addMode)XP.aq=xq.value;else if(xpVisite()&&!xpSuggestOn())XP.q=xq.value;else state.xpMotif=xq.value;""")
apply(r"""const ch=q("xp_change");if(ch)ch.onclick=()=>{state.xpPick=null;XP.list=true;state.sel=null;render();};""",
      r"""const ch=q("xp_change");if(ch)ch.onclick=()=>{state.xpPick=null;XP.list=true;XP.addMode=false;state.sel=null;render();};
  const af=q("xp_addf");if(af)af.onclick=()=>{XP.addMode=true;XP.aq="";XP.others=false;state.xpPick=null;render();setTimeout(()=>{const n=q("xp_q");if(n&&!isPhone())n.focus();},0);}; /* 18/12/2026 : seconde fiche réunie à la première */
  const ac=q("xp_addcancel");if(ac)ac.onclick=()=>{XP.addMode=false;XP.aq="";render();};
  document.querySelectorAll("[data-xprm]").forEach(b=>b.onclick=()=>{const i=+b.dataset.xprm;const n=PACKS[i]?PACKS[i].n:"";if(selRemove(i)){try{toast("Fiche retirée : "+n+" — le reste est gardé");}catch(e){}render();}});""")
apply(r"""document.querySelectorAll("#xp_cem,#xp_cas").forEach(ce=>{ce.onchange=()=>{const i=+ce.dataset.cem;let cur=selIdx().filter(x=>x!==i);if(ce.checked)cur.push(i);state.sel=cur.length===1?cur[0]:cur;render();};});""",
      r"""document.querySelectorAll("#xp_cem,#xp_cas").forEach(ce=>{ce.onchange=()=>{const i=+ce.dataset.cem;if(ce.checked)selAdd(i);else selRemove(i);render();};}); /* 18/12/2026 : selAdd / selRemove : les lignes décochées de la fiche restent décochées */""")
apply(r"""XP.list=false;XP.others=false;XP.q="";XP.addq="";XP.ordoMsg=null;""", r"""XP.list=false;XP.others=false;XP.q="";XP.addq="";XP.ordoMsg=null;XP.addMode=false;XP.aq="";""")

# ---------------------------------------------------------------- 9. courrier et arrêt de travail : motif « A et B »
apply(r"""const motif=(String(state.f&&state.f.motif||"").trim())||histMotif||p.n.split(" —")[0].toLowerCase();""",
      r"""const motif=(String(state.f&&state.f.motif||"").trim())||histMotif||(p.merged?diagName(p).split(" + ").join(" et "):p.n.split(" —")[0]).toLowerCase(); /* 18/12/2026 : plusieurs fiches → « a et b » */""")
apply(r"""L.push("Motif médical : "+(a.motif||p.n));}""", r"""L.push("Motif médical : "+(a.motif||(p.merged?diagName(p).split(" + ").join(" et "):p.n)));}""")

# ---------------------------------------------------------------- 10. style
apply(r""".xp-fiche{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;margin:8px 0 2px}""",
      r""".xp-fiche{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;margin:8px 0 2px}
.xp-pn.multi{display:flex;flex-wrap:wrap;gap:2px 6px;align-items:center}.xp-chip{display:inline-flex;align-items:center;gap:2px;max-width:100%}.xp-chipsep{color:var(--muted);font-weight:400;margin-right:4px}
.xp-chiprm{border:0;background:none;color:var(--muted);font:inherit;font-size:20px;line-height:1;padding:0 6px;min-width:30px;min-height:30px;cursor:pointer}.xp-chiprm:active{color:var(--bad,#b00)}
.xp-prop.add .xp-acts{margin-top:8px}.sg.free b{color:#1b7a3d}""")

out = s.replace("\n", "\r\n") if CRLF else s
io.open(P, "w", encoding="utf-8", newline="").write(out)
print("%d remplacements appliqués" % N, "(CRLF)" if CRLF else "(LF)")
