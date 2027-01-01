// 01/01/2027 — banc d'essai du script Apps Script v2 généré par l'application (bouton « Copier le script » de la synchronisation) :
// Google Sheets, LockService, ContentService, CalendarApp, Utilities et Session simulés en mémoire. Vérifie le refus des anciens clients (v36),
// le mot de passe, l'enregistrement « mt plus récent seulement », l'exclusion de l'appareil demandeur, les tombes, les pages, les blocs trop longs,
// la lecture groupée des blocs (> 25 lignes) et le planning de l'agenda. Appelé par tests/test_sync_v2.py.
// Usage : node tests/sync_script_harness.js <fichier contenant le script>  → dernière ligne : JSON [[nom, ok, info], …]
"use strict";
const fs=require("fs");
const src=fs.readFileSync(process.argv[2],"utf8");
function mkSheet(){const rows=[];return{_rows:rows,getLastRow:()=>rows.length,getLastColumn:()=>rows.length?rows[0].length:0,setFrozenRows(){},appendRow(r){rows.push(r.slice());},
 getRange(r,c,nr,nc){nr=nr||1;nc=nc||1;return{
  getValues(){const out=[];for(let i=0;i<nr;i++){const row=rows[r-1+i]||[];const line=[];for(let j=0;j<nc;j++)line.push(row[c-1+j]===undefined?"":row[c-1+j]);out.push(line);}return out;},
  getValue(){const row=rows[r-1]||[];return row[c-1]===undefined?"":row[c-1];},
  setValues(v){for(let i=0;i<v.length;i++){while(rows.length<r+i)rows.push([]);for(let j=0;j<v[i].length;j++)rows[r-1+i][c-1+j]=v[i][j];}},
  setValue(v){while(rows.length<r)rows.push([]);rows[r-1][c-1]=v;}};}};}
const SS={sheets:{},getSheetByName(n){return this.sheets[n]||null;},insertSheet(n){return (this.sheets[n]=mkSheet());}};
let EVENTS=[];
Object.assign(globalThis,{
 SpreadsheetApp:{getActiveSpreadsheet:()=>SS},
 LockService:{getScriptLock:()=>({waitLock(){},releaseLock(){}})},
 ContentService:{createTextOutput:(s)=>({_s:s,setMimeType(){return this;}}),MimeType:{JSON:"json"}},
 CalendarApp:{getCalendarById:()=>({getEvents:()=>EVENTS}),getCalendarsByName:()=>[],getDefaultCalendar:()=>({getEvents:()=>EVENTS})},
 Utilities:{formatDate:(d)=>d.toISOString().slice(0,10)},
 Session:{getScriptTimeZone:()=>"Europe/Paris"}});
const R=[];const ok=(n,c,i)=>R.push([n,!!c,c?"":String(i===undefined?"":(typeof i==="string"?i:JSON.stringify(i))).slice(0,600)]);
let api;
try{api=new Function(src+" ; return {doPost:doPost,doGet:doGet};")();ok("texte du script analysable et exécutable (SECRET, doPost, doGet)",typeof api.doPost==="function"&&typeof api.doGet==="function");}
catch(e){ok("texte du script analysable et exécutable (SECRET, doPost, doGet)",false,String(e));console.log(JSON.stringify(R));process.exit(0);}
const post=(b)=>JSON.parse(api.doPost({postData:{contents:JSON.stringify(b)}})._s);
const get=(p)=>JSON.parse(api.doGet({parameter:p})._s);
const SECRET="secret-essai";
const sheetRows=()=>SS.sheets.sync?SS.sheets.sync._rows.length-1:0;
// 1. ancien client (v36 : pas de champ v, lignes en clair) refusé avant toute écriture ; mot de passe
let r=post({secret:SECRET,device:"PC",rows:[{id:"abc",ts:1,pack:"Angine",enc:"x"}],since:0,planning_from:"2026-12-01",planning_to:"2026-12-31"});
ok("ancien client (sans v:2) refusé avec un message « version 2 », rien écrit",r.ok===false&&/version 2/.test(r.error||"")&&sheetRows()===0,r);
r=post({v:2,secret:"autre",dev:"A",device:"iPhone",rows:[],since:0});
ok("mot de passe incorrect refusé",r.ok===false&&/mot de passe/.test(r.error||""),r);
// 2. premier envoi de A : 2 éléments, aucune ligne renvoyée à A (son propre appareil)
r=post({v:2,secret:SECRET,dev:"A",device:"iPhone",rows:[{id:"j:1",mt:100,blob:"iv1.ct1"},{id:"s:g:2026-12-24",mt:1,blob:"iv2.ct2"}],since:0,limit:300});
ok("envoi de A : 2 enregistrés, v:2, aucune ligne renvoyée à l'expéditeur, count 2, next = plus grand srv",r.ok===true&&r.v===2&&r.saved===2&&r.skipped===0&&r.rows.length===0&&r.count===2&&r.next>0&&r.more===false,r);
const hwm1=r.next;
ok("onglet « sync » : en-tête + 2 lignes, colonnes id, mt, del, srv, dev, appareil, blob",sheetRows()===2&&JSON.stringify(SS.sheets.sync._rows[0])===JSON.stringify(["id","mt","del","srv","dev","appareil","blob"])&&SS.sheets.sync._rows[1][0]==="j:1"&&SS.sheets.sync._rows[1][6]==="iv1.ct1"&&SS.sheets.sync._rows[1][5]==="iPhone",SS.sheets.sync._rows);
// 3. B lit tout depuis 0 : les 2 lignes de A, triées par srv, avec leurs blocs
r=post({v:2,secret:SECRET,dev:"B",device:"PC",rows:[],since:0,limit:300});
ok("lecture de B depuis 0 : 2 lignes de A dans l'ordre srv, blocs et nom d'appareil présents",r.ok&&r.rows.length===2&&r.rows[0].id==="j:1"&&r.rows[0].blob==="iv1.ct1"&&r.rows[0].appareil==="iPhone"&&r.rows[1].id==="s:g:2026-12-24"&&r.rows[0].srv<r.rows[1].srv&&r.next===hwm1&&r.more===false,r);
// 4. B : une version plus ancienne est ignorée, une plus récente remplace sur place ; une tombe efface le bloc
r=post({v:2,secret:SECRET,dev:"B",device:"PC",rows:[{id:"j:1",mt:50,blob:"vieux"},{id:"s:g:2026-12-24",mt:2,blob:"iv3.ct3"}],since:hwm1,limit:300});
ok("B : mt plus ancien ignoré (skipped 1), mt plus récent enregistré (saved 1) sur la même ligne",r.ok&&r.skipped===1&&r.saved===1&&sheetRows()===2&&SS.sheets.sync._rows[2][6]==="iv3.ct3"&&SS.sheets.sync._rows[2][4]==="B",r);
const hwm2=r.next;
r=post({v:2,secret:SECRET,dev:"B",device:"PC",rows:[{id:"j:1",mt:200,del:1}],since:hwm2,limit:300});
ok("tombe de B sur j:1 : del 1, bloc vidé, ligne réutilisée",r.ok&&r.saved===1&&sheetRows()===2&&SS.sheets.sync._rows[1][2]===1&&SS.sheets.sync._rows[1][6]===""&&SS.sheets.sync._rows[1][1]===200,SS.sheets.sync._rows);
// 5. A reprend depuis son dernier point : reçoit les 2 modifications de B, pas les siennes
r=post({v:2,secret:SECRET,dev:"A",device:"iPhone",rows:[],since:hwm1,limit:300});
ok("A depuis son point de reprise : reçoit la tombe et le réglage modifié par B (2 lignes), rien de lui",r.ok&&r.rows.length===2&&r.rows.some(x=>x.id==="j:1"&&x.del===1&&x.blob==="")&&r.rows.some(x=>x.id==="s:g:2026-12-24"&&x.blob==="iv3.ct3"),r);
const hwm3=r.next;
// 6. pages : A envoie 3 lignes, B lit par 2
r=post({v:2,secret:SECRET,dev:"A",device:"iPhone",rows:[{id:"j:2",mt:300,blob:"b2"},{id:"j:3",mt:300,blob:"b3"},{id:"j:4",mt:300,blob:"b4"}],since:hwm3,limit:300});
ok("A envoie 3 nouvelles lignes (ajoutées en bloc)",r.ok&&r.saved===3&&sheetRows()===5,r);
r=post({v:2,secret:SECRET,dev:"B",device:"PC",rows:[],since:hwm2,limit:2});
ok("B lit par pages de 2 : 2 lignes, more, next = srv de la dernière servie",r.ok&&r.rows.length===2&&r.more===true&&r.next===r.rows[1].srv&&r.rows[0].id==="j:2"&&r.rows[1].id==="j:3",r);
const p2=post({v:2,secret:SECRET,dev:"B",device:"PC",rows:[],since:r.next,limit:2});
ok("page suivante : la dernière ligne, plus de suite",p2.ok&&p2.rows.length===1&&p2.rows[0].id==="j:4"&&p2.more===false,p2);
// 7. bloc trop long refusé (skipped), ligne sans bloc ni tombe ignorée sans compter
r=post({v:2,secret:SECRET,dev:"A",device:"iPhone",rows:[{id:"j:big",mt:1,blob:"x".repeat(46000)},{id:"j:vide",mt:1}],since:9e15,limit:300});
ok("bloc > 45 000 caractères refusé (skipped 1), ligne vide ignorée, rien au-delà du point de reprise",r.ok&&r.skipped===1&&r.saved===0&&r.rows.length===0&&sheetRows()===5,r);
// 8. plus de 25 lignes à servir : lecture groupée des blocs
const many=[];for(let i=0;i<30;i++)many.push({id:"j:m"+i,mt:1,blob:"bloc"+i});
r=post({v:2,secret:SECRET,dev:"C",device:"Portable",rows:many,since:0,limit:500});
ok("C envoie 30 lignes",r.ok&&r.saved===30&&sheetRows()===35,r);
r=post({v:2,secret:SECRET,dev:"B",device:"PC",rows:[],since:0,limit:500});
const m=r.rows.filter(x=>/^j:m/.test(x.id));
ok("B lit 33 lignes d'un coup (> 25 : blocs lus en une fois), chaque bloc correspond à son identifiant, sans champ interne",r.ok&&r.rows.length===33&&m.length===30&&m.every(x=>x.blob==="bloc"+x.id.slice(3))&&r.rows.every(x=>!("row" in x)),{n:r.rows.length,m:m.length,first:r.rows[0]});
// 9. planning de l'agenda : événements jour entier « B md », « N md » + « A md » le même jour, « en md », titre sans « md » ignoré
const D=(s)=>new Date(s+"T12:00:00Z");
const ev=(t,d)=>({getTitle:()=>t,isAllDayEvent:()=>true,getAllDayStartDate:()=>D(d),getStartTime:()=>D(d)});
EVENTS=[ev("B md","2026-12-25"),ev("N md","2026-12-26"),ev("A md","2026-12-26"),ev("Consultation","2026-12-27"),ev("en md","2026-12-28")];
r=post({v:2,secret:SECRET,dev:"A",device:"iPhone",rows:[],since:9e15,limit:300,planning_from:"2026-12-01",planning_to:"2026-12-31"});
ok("planning lu dans l'agenda : B le 25, N+A le 26, EN le 28, titre sans « md » ignoré",r.ok&&JSON.stringify(r.planning)===JSON.stringify({"2026-12-25":"B","2026-12-26":"N+A","2026-12-28":"EN"}),r.planning);
// 10. doGet : compte des éléments, mot de passe
r=get({secret:SECRET});ok("doGet : compte des éléments (35)",r.ok&&r.v===2&&r.count===35,r);
r=get({secret:"x"});ok("doGet : mot de passe incorrect refusé",r.ok===false,r);
console.log(JSON.stringify(R));
