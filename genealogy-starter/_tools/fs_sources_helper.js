// FamilySearch source reader, shared by fh-family-evaluation and rerun-ancestor-log.
// Run this whole file once per session in javascript_tool on any familysearch.org page.
// It saves the helper in the site's localStorage as __x. Then open a person's Details page (navigate,
// in its own call) and start it without waiting for it:
//   (new (Object.getPrototypeOf(async function(){}).constructor)(localStorage.__x))(); 'started'
// wait about 15 seconds, then read the result with get_page_text: the vitals plus one compact line per
// attached source (first 22). If the page has no "SOURCES(" line yet, it is still running: wait 10
// seconds and read again (never start it a second time on the same page; it refuses, "already running").
// A run takes 1 to 2 seconds a source, longer when Chrome's window is behind other windows (Chrome
// slows background pages), which is why it is not awaited: javascript_tool gives up after 45 seconds.
// Each source line ends with "IDS:" and the record IDs found in its panel (links and citation text),
// so RecordSeek sources (Ancestry, Newspapers.com, Find a Grave, Findmypast) can be matched to a log
// by record ID, not by title. Compare them with the log using match_sources.py.
// The first ID is the source's own record (its record link, or a RecordSeek source's web link);
// later IDs are other people in the record or links in the Notes text RecordSeek copies from Ancestry.
// A source with Notes (RecordSeek sources) also gets "NOTES:" with that text, Notes expanded with MORE.
// RecordSeek can attach one record to everyone in it (a household, a couple, parents and child), so a
// record whose "Name" is someone else is still right for this person when the Notes name them
// (Spouse, Father, Mother, Household Members…). match_sources.py checks this.
// Since FamilySearch's page change of 19 Dec 2026 the Details page draws its vitals and source list
// several seconds after loading, so the helper waits (up to 15 seconds) until the "Sources (N)" list
// and its buttons are there, and after each click waits until that source's panel is open and its
// record details have filled in, instead of using fixed pauses. Every wait has a time limit, not a
// count of rounds, so it still ends on time when Chrome slows the page. It reads the page only: it never calls FamilySearch's data service and
// never reads the sign-in cookie (FamilySearch's Terms of Use need written permission for scraping).
// More than 22 sources: set localStorage.__xstart = '22' and run it again (then '44' …); the
// numbering carries on from there. It resets to 0 after each run.
//
// TWO WAYS OF READING (the FH Research Builder app's "FamilySearch reading" setting, saved in
// Genealogy/_tools/fs_settings.json as "fs_read": "dataset" or "click"; no file means click).
// Before starting the helper, set localStorage.__xmode = 'dataset' or 'click' (it stays set).
//  - click (the default): clicks each source and reads its panel, as described above.
//  - dataset: reads the same sources from FamilySearch's own data service, from inside the open
//    page: the source list and descriptions from /service/… (the requests the person page makes for
//    itself), then each indexed FamilySearch record in full from /platform/records/personas/<id>
//    (everyone in the record with ages, birthplaces, occupations and relationships, plus piece/folio,
//    volume/page). The record service needs the sign-in token, which the helper takes from the page's
//    own session cookie. The token is
//    sent only to familysearch.org with these read requests and is never shown, returned or saved.
//    All sources at once (no 22-source limit), one record request every quarter second. It reads
//    only, never writes. Each FamilySearch record's line carries "Record person:", "Record:" and
//    "Other People on This Record:", and its IDS list the other people's record IDs too, as in click mode.
//    If any request is refused or doesn't return data (signed out, a bot check, access withdrawn),
//    it reads that person by clicking instead and says why on its "MODE:" line. A record that is
//    gone (404) is noted on its line and the rest carry on.
// The output's second line says which way was used: "MODE: data set" or "MODE: click".
localStorage.__x = String.raw`if(window.__xrun) return 'already running'; window.__xrun=1;
const W=ms=>new Promise(r=>setTimeout(r,ms));
const until=async(ms,f)=>{const e=Date.now()+ms; while(Date.now()<e){ if(f()) return true; await W(150); } return !!f();};
const S0=+(localStorage.__xstart||0); localStorage.__xstart='0';
const t1=Date.now();
await until(15000,()=>{ const mt=document.querySelector('main')?.textContent||''; const sm=mt.match(/Sources \((\d+)\)/);
 const n=sm?+sm[1]:-1; return n===0||(n>0&&/Last Changed:/.test(mt)&&(/\d{4}\s*•/.test(mt.slice(mt.indexOf(sm[0])))||Date.now()-t1>8000)); });
await W(400);
const K=u=>{let m; u=String(u).replace(/[).,;]+$/,'');
 if(/ark:\/61903\/4:1/.test(u)) return null;
 if(m=u.match(/ark:\/61903\/(?:\d:\d:)?([A-Z0-9]{2,5}-[A-Z0-9]{2,5}(?:-[A-Z0-9]{2,5})?)/i)) return 'fs:'+m[1].toUpperCase();
 if(/ancestry\./i.test(u)){ if(m=u.match(/collections\/(\d+)\/records\/(\d+)/)) return 'anc:'+m[1]+'/'+m[2];
  if(m=u.match(/view\/(\d+):(\d+)/)) return 'anc:'+m[2]+'/'+m[1];
  const d=u.match(/[?&]dbid=(\d+)/), h=u.match(/[?&]h=(\d+)/); if(d&&h) return 'anc:'+d[1]+'/'+h[1];
  const fb=u.match(/[?&]db=FreeBMD(Birth|Marriage|Death)/); if(fb&&h) return 'anc:'+{Birth:8912,Marriage:8913,Death:8914}[fb[1]]+'/'+h[1];
  if(m=u.match(/collections\/(\d+)\/images\/([^?#\/]+)/)||u.match(/interactive\.ancestry\.[a-z.]+\/(\d+)\/([^?#\/]+)/)) return 'ancimg:'+m[1]+'/'+m[2]; return null; }
 if(/newspapers\.com/i.test(u)){ if(m=u.match(/\/image\/(\d+)/)) return 'npc:img'+m[1]; if(m=u.match(/\/(?:article|clip)\/[^?#]*?(\d{5,})/)) return 'npc:clip'+m[1]; return null; }
 if(m=u.match(/findagrave\.com\/memorial\/(\d+)/i)) return 'fag:'+m[1];
 if(/findmypast/i.test(u)&&(m=u.match(/[?&]id=([^&#]+)/))) return 'fmp:'+decodeURIComponent(m[1]).toUpperCase();
 return null; };
const main=document.querySelector('main').innerText;
const vit=main.split('Sources (')[0].replace(/Quality Score[\s\S]*?Vitals\n/,'').replace(/Last Changed:[^\n]*\n[A-Z]\n[^\n]*\n/g,'').replace(/Detail View\n/g,'').replace(/\n•\n/g,' ').replace(/\n+/g,' | ');
// Source buttons: every button in the "Sources (N)" section. RecordSeek sources show no "YYYY •" line
// until they are tagged (only a year, or no date at all), so they can't be picked by a date pattern.
// A [RecordSeek] source's record ID comes from its "Web Page (Link to the Record)" link.
const sh=[...document.querySelectorAll('main *')].filter(e=>e.children.length<=2&&/^Sources \(\d+\)$/.test((e.innerText||'').trim())).pop();
const N=sh?+sh.innerText.match(/\d+/)[0]:0;
// ---- data-set reading (localStorage.__xmode = 'dataset'); on any refusal, fall through to clicking
const MODE=String(localStorage.__xmode||'click').toLowerCase(); let modeNote='';
if(MODE==='dataset'){ try{
 const pid=(location.pathname.match(/details\/([A-Z0-9]{3,4}-[A-Z0-9]{3,4})/i)||[])[1];
 if(!pid) throw new Error('no PID in the page address');
 const get=async u=>{ const r=await fetch(u,{credentials:'include',headers:{Accept:'application/json'}}); const t=await r.text();
  if(!r.ok) throw new Error(r.status+' from '+u.split('?')[0]); try{ return JSON.parse(t); }catch(e){ throw new Error('no data ('+r.status+') from '+u.split('?')[0]); } };
 const er=await get('/service/tree/tf/person/'+pid+'/entityref?version=2');
 const refs=(er.entityRefs||[]).filter(e=>e.value&&e.value.type==='SOURCE');
 const tagOf={}, rsRef={};
 refs.forEach(e=>{ tagOf[e.value.uri]=(e.affectedConclusionTypes||[]).map(t=>String(t).split('/').pop());
  if(/RecordSeek/i.test((e.attribution||{}).changeMessage||'')) rsRef[e.value.uri]=1; });
 const srcs=[];
 for(let i=0;i<refs.length;i+=20){ const ids=refs.slice(i,i+20).map(e=>e.value.uri);
  const j=await get('/service/tree/links/sources/'+ids.join(',')+'?readExternalData=true'); srcs.push(...(j.sources||[])); }
 if(srcs.length!==refs.length) throw new Error('read '+srcs.length+' of '+refs.length+' sources');
 const ev=s=>s.event||{};
 srcs.sort((a,b)=>String(ev(a).sortKey||'Z').localeCompare(String(ev(b).sortKey||'Z')));
 const clean=x=>String(x||'').replace(/<[^>]+>/g,'').replace(/\|/g,'/').replace(/\s+/g,' ').trim();
 // Full record details (everyone in the record, ages, relationships, piece/folio, volume/page) come from
 // FamilySearch's record service, which needs the sign-in token. It is taken from the page's own session
 // cookie and sent only to familysearch.org with these read requests: it is never shown, returned or saved.
 const tk=(document.cookie.match(/(?:^|;\s*)fssessionid=([^;]+)/)||[])[1];
 if(!tk) throw new Error('no sign-in token in the page (signed out?)');
 const rec={};
 for(const s of srcs){ const u=(s.uri||{}).uri||''; const k=K(u);
  if(s.sourceType!=='FSREADONLY'||!k||!/ark:\/61903\/1:1:/.test(u)) continue;
  const id=k.slice(3); await W(250);                               // one record at a time, gently
  const r=await fetch('/platform/records/personas/'+id,{headers:{Accept:'application/x-gedcomx-v1+json',Authorization:'Bearer '+tk}});
  if(r.status===404||r.status===410){ rec[s.id]={id,missing:r.status}; continue; }   // record withdrawn: note it, carry on
  if(!r.ok) throw new Error(r.status+' from the record details of '+id);
  try{ rec[s.id]={id, j:await r.json()}; }catch(e){ throw new Error('no data from the record details of '+id); } }
 const tl=x=>String(x||'').split('/').pop();
 const fv=f=>(f.values||[]).map(v=>v.text||'').sort((a,b)=>b.length-a.length)[0]||'';
 // clerical fields left out (batch, film, image and system numbers); register references are kept
 const DROPF=/^(CdsBatchId|RecordVersion|BatchLocality|UserModified|TravelerTitle|SortKey|PublicationStatus|RecordGroup|VisStatus|FsVisStatus|PpqId|ExtData|FsUnsupported|ExtImageId|RecordId|ExtRecordType|ExtRecordId|SourceHouseholdId|UniqueIdentifier|UniqueId|ImageNbr|ImageNumber|ImageApid|ImageArk|DigitalFilmNbr|DigitalFilmNumber|FilmNbr|FilmNumber|ExtLineNbr|FsModelVer|SystemOfRecord|SystemOfOrigin|FsDisplayType|BatchId|UdeBatchNbr|UdeBatchNumber|PacketLtr|PacketLetter|PubUnit|CollectionId|RecordNbr|RecordNumber|MiscFlag.*)$/;
 const ark=p=>(((p.identifiers||{})['http://gedcomx.org/Persistent'])||[])[0]||'';
 const pname=p=>clean(((((p.names||[])[0]||{}).nameForms||[])[0]||{}).fullText)||'(no name)';
 const fieldsOf=(o,other)=>(o.fields||[]).filter(f=>!DROPF.test(tl(f.type))&&!(other&&/^Source/.test(tl(f.type)))&&fv(f)&&!/^\{/.test(fv(f))).map(f=>tl(f.type)+' '+clean(fv(f)));
 const factsOf=p=>(p.facts||[]).filter(f=>tl(f.type)!=='Census').map(f=>[tl(f.type),f.date&&f.date.original,f.place&&f.place.original,f.value].filter(Boolean).map(clean).join(' '));
 const rel=(j,me,p)=>{ const R=j.relationships||[], P='#'+p.id, M='#'+me.id, g=tl((p.gender||{}).type);
  for(const r of R){ const a=(r.person1||{}).resource, b=(r.person2||{}).resource, t=tl(r.type);
   if(t==='Couple'&&((a===P&&b===M)||(a===M&&b===P))) return 'Spouse';
   if(t==='ParentChild'&&a===P&&b===M) return g==='Male'?'Father':g==='Female'?'Mother':'Parent';
   if(t==='ParentChild'&&a===M&&b===P) return g==='Male'?'Son':g==='Female'?'Daughter':'Child'; }
  for(const r of R){ if(tl(r.type)!=='ParentChild'||(r.person1||{}).resource!==P) continue; const kid=(r.person2||{}).resource;
   if(R.some(c=>tl(c.type)==='Couple'&&[(c.person1||{}).resource,(c.person2||{}).resource].includes(kid)&&[(c.person1||{}).resource,(c.person2||{}).resource].includes(M)))
    return g==='Female'?'Mother-in-law':'Father-in-law'; }
  return ''; };
 const detail=s=>{ const d=rec[s.id]; if(!d) return null; if(d.missing) return {txt:'Record details: not found ('+d.missing+')',ids:[]};
  const j=d.j, ps=j.persons||[]; const me=ps.find(p=>ark(p).toUpperCase().includes(d.id))||ps.find(p=>p.principal)||ps[0];
  if(!me) return null;
  const desc=(p,other)=>[pname(p), tl((p.gender||{}).type), other?rel(j,me,p):'', ...fieldsOf(p,other), ...factsOf(p)].filter(Boolean).join(', ');
  const others=ps.filter(p=>p!==me); const rf=fieldsOf(j,false);
  const parts=['Record person: '+desc(me,false)];
  if(rf.length) parts.push('Record: '+rf.join('; '));
  if(others.length) parts.push('Other People on This Record: '+others.map(p=>desc(p,true)).join(' / '));
  return {txt:parts.join('|'), ids:others.map(ark).filter(Boolean)}; };
 const urlsIn=x=>String(x||'').match(/https?:\/\/[^\s"<>]+/g)||[];
 const lines=srcs.map((s,i)=>{ const e=ev(s);
  const rs=rsRef[s.id]||/RecordSeek/i.test(String(s.citationJustification||'')+String(s.notesJustification||'')+String(s.notes||''));
  const fm=new Map(); ((s.evidence||{}).facts||[]).filter(f=>f.factType!=='OTHER'&&f.value).forEach(f=>{ const v=clean(f.value);
   if(!fm.has(f.factType)||v.length>fm.get(f.factType).length) fm.set(f.factType,v); });   // one value per field ("Gender F" and "Gender Female" → Female)
  const facts=[...fm].map(([k,v])=>(k==='Name'?'':k+' ')+v);
  const head=[e.displayDate||e.sortYear||'', e.factType||''].filter(Boolean).join(' • ');
  const dt=detail(s);
  const parts=[head, clean(s.title), clean(e.eventPlace), ...(dt?[dt.txt]:facts)].filter(Boolean);
  const notes=(s.sourceType!=='FSREADONLY'&&s.notes)?clean(s.notes).slice(0,1500):'';
  const ids=[...new Set([(s.uri||{}).uri, ...(dt?dt.ids:[]), ...urlsIn(s.citation), ...urlsIn(s.notes)].filter(Boolean).map(K).filter(Boolean))];
  return i+') '+(rs?'[RecordSeek] ':'')+'TAGS:'+(tagOf[s.id]||[]).length+'|'+parts.join('|')+(notes?'|NOTES:'+notes:'')+'|IDS:'+(ids.join(',')||'none'); });
 const pre=document.createElement('pre');
 pre.textContent='VITALS: '+vit+'\nMODE: data set\nSOURCES('+lines.length+(N&&N!==lines.length?' of '+N+' on the page':'')+'):\n'+lines.join('\n');
 const m0=document.querySelector('main'); m0.innerHTML=''; m0.appendChild(pre); window.__xrun=0; return 'ok (data set) '+lines.length;
 }catch(err){ modeNote='MODE: click (data set refused: '+String((err&&err.message)||err).slice(0,120)+')\n'; } }
const isSrc=b=>{const x=b.innerText.trim(); return x.length>6&&!/^(ADD SOURCE|REVIEW HINTS?|DISMISS|VIEW ALL|SEE ALL|SHOW ALL|SHOW MORE|SHOW LESS|VIEW TREE|VIEW RELATIONSHIP|FOLLOW|EDIT|VIEW|DETACH|SORT|FILTER)\b/i.test(x);};
let btns=[], c=sh; for(let i=0;i<8&&c;i++){ c=c.parentElement; const bs=[...c.querySelectorAll('button')].filter(isSrc); if(bs.length>=N&&bs.length){btns=bs;break;} }
if(!btns.length) btns=[...document.querySelectorAll('button')].filter(b=>/^\d{4}\s*•/.test(b.innerText.trim()));
const tagsOf=b=>{const m=b.innerText.match(/(\d+)\s+Tags?/); return m?+m[1]:0;};
const drop=/^(Book Number|Line Number|Page Number|Piece\/Folio|Registration Number|Household Identifier|Event Type|Event Place \(Original\)|Folio Number.*|Sub-District.*|Enumeration District|District Number|Record Type|Document Type|Source Page Type|Schedule Type|Series Name|Source Details|Affiliate Film Number|Entry Number)$/;
const out=[]; let prev='';
const sel=btns.slice(S0,S0+22);
for(const b of sel){ const want=(b.innerText.trim().split('\n').map(x=>x.trim()).filter(x=>!/^(Unfinished Attachments|\d+ Tags?)$/i.test(x)).sort((u,v)=>v.length-u.length)[0]||'').slice(0,40); b.click();
 // The source opens in a side panel (an <aside>); older panels can stay in the page, hidden, so take
 // the visible one that shows this source's title and its citation, and is not still the last source's
 // panel (two sources can have the same title, such as two christenings of an Elizabeth).
 const isP=a=>a.offsetParent!==null&&/^\s*Source Information/.test(a.innerText)&&a.innerText.includes(want)&&/Citation Details|Reason This Source Is Attached/.test(a.innerText)&&a.innerText!==prev;
 let p=null; await W(150); await until(3000,()=>(p=[...document.querySelectorAll('aside')].find(isP)||null));
 if(!p) p=[...document.querySelectorAll('aside')].find(a=>a.offsetParent!==null&&/^\s*Source Information/.test(a.innerText))||null;
 // The panel shows its citation at once; the title line and the record's details ("… person details")
 // fill in about a second later, and until then the details can still be the last record's. So wait
 // until a link in the details points to the record in the citation (its ark ID). A panel with no
 // FamilySearch citation (RecordSeek and other web sources) just waits until its text stops changing.
 let pl=-1, st=0; await until(4000,()=>{ if(!p) return true; const tx=p.innerText; st=tx.length===pl?st+1:0; pl=tx.length;
  const c=(tx.match(/ark:\/61903\/(?:\d:\d:)?([A-Z0-9]{2,5}-[A-Z0-9]{2,5}(?:-[A-Z0-9]{2,5})?)/i)||[])[1];
  return c?(st>=1&&[...p.querySelectorAll('a[href]')].some(a=>a.href.toUpperCase().includes(c.toUpperCase()))):st>=3; });
 const more=p?[...p.querySelectorAll('button')].find(x=>/^(MORE|SHOW MORE)$/i.test(x.innerText.trim())):null;
 if(more){ more.click(); await new Promise(r=>setTimeout(r,500)); }
 const raw=p?p.innerText:''; prev=raw;
 const nm=raw.match(/\nNotes\n(?:EDIT\n)?([\s\S]*?)\n(?:(?:MORE|LESS|SHOW MORE|SHOW LESS)\n)?(?:Reason This Source Is Attached:|Citation Details|$)/);
 const notes=nm?nm[1].replace(/\|/g,'/').replace(/\s+/g,' ').trim().slice(0,1500):''; const us=[...(p?[...p.querySelectorAll('a[href]')].map(a=>a.href):[]), ...(raw.match(/https?:\/\/[^\s"<>]+/g)||[])];
 const ids=[...new Set(us.map(K).filter(Boolean))];
 let t=raw.replace(/Citation Details[\s\S]*/,'').replace(/Source Date\n[\s\S]*?(Reason This Source Is Attached:)/,'$1').replace(/https?:\S+/g,'').replace(/[?&=]/g,' ');
 const L=t.split('\n').map(x=>x.trim()).filter(x=>x&&!/^(Source Information|VIEW|EDIT|REVIEW ATTACHMENTS|DETACH|Tags|\+ ADD TAG|\+ ADD|DISMISS|VIEW IMAGE|VIEW ORIGINAL DOCUMENT|Check Image Availability|Image Unavailable|No Image Available|No reason provided\.|Reason This Source Is Attached:|Birth|Sex|Name|Death|Burial|Marriage|Christening|Relationships|Residence|Male|Female|UNFINISHED ATTACHMENTS|This source has not been attached to all people found in the record\.)$/.test(x)&&!/person details$|^View on/.test(x));
 const o=[];for(let i=0;i<L.length;i++){if(drop.test(L[i])){i++;continue;}o.push(L[i]);}
 out.push((/Attached by RecordSeek|Created by https?:\/\/RecordSeek/i.test(raw)?'[RecordSeek] ':'')+'TAGS:'+tagsOf(b)+'|'+o.join('|').replace(/Birth Year \(Estimated\)/g,'BYE').replace(/Relationship to Head of Household/g,'Rel').replace(/Event Place/g,'Pl').replace(/Event Date/g,'Dt')+(notes?'|NOTES:'+notes:'')+'|IDS:'+(ids.join(',')||'none'));
}
const m=document.querySelector('main'); const pre=document.createElement('pre');
const rng=(S0||btns.length>S0+22)?' – read '+(S0+1)+'–'+(S0+out.length)+(btns.length>S0+22?'; more: set localStorage.__xstart = \''+(S0+22)+'\' and run again':''):'';
pre.textContent='VITALS: '+vit+'\n'+(modeNote||'MODE: click\n')+'SOURCES('+btns.length+(N&&N!==btns.length?' of '+N+' on the page':'')+rng+'):\n'+out.map((s,i)=>(S0+i)+') '+s).join('\n');
m.innerHTML=''; m.appendChild(pre); window.__xrun=0; return 'ok '+out.length+' of '+btns.length;`; 'saved'
