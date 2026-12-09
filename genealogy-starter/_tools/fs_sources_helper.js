// FamilySearch source reader, shared by fh-family-evaluation and rerun-ancestor-log.
// Run this whole file once per session in javascript_tool on any familysearch.org page.
// It saves the helper in the site's localStorage as __x. Then, on a person's Details page, run:
//   await (new (Object.getPrototypeOf(async function(){}).constructor)(localStorage.__x))()
// and read the result with get_page_text: the vitals plus one compact line per attached source (first 22).
// Each source line ends with "IDS:" and the record IDs found in its panel (links and citation text),
// so RecordSeek sources (Ancestry, Newspapers.com, Find a Grave, Findmypast) can be matched to a log
// by record ID, not by title. Compare them with the log using match_sources.py.
// The first ID is the source's own record (its record link, or a RecordSeek source's web link);
// later IDs are other people in the record or links in the Notes text RecordSeek copies from Ancestry.
// A source with Notes (RecordSeek sources) also gets "NOTES:" with that text, Notes expanded with MORE.
// RecordSeek can attach one record to everyone in it (a household, a couple, parents and child), so a
// record whose "Name" is someone else is still right for this person when the Notes name them
// (Spouse, Father, Mother, Household Members…). match_sources.py checks this.
localStorage.__x = String.raw`await new Promise(r=>setTimeout(r,2500));
const K=u=>{let m; u=String(u).replace(/[).,;]+$/,'');
 if(/ark:\/61903\/4:1/.test(u)) return null;
 if(m=u.match(/ark:\/61903\/(?:\d:\d:)?([A-Z0-9]{2,5}-[A-Z0-9]{2,5}(?:-[A-Z0-9]{2,5})?)/i)) return 'fs:'+m[1].toUpperCase();
 if(/ancestry\./i.test(u)){ if(m=u.match(/collections\/(\d+)\/records\/(\d+)/)) return 'anc:'+m[1]+'/'+m[2];
  if(m=u.match(/view\/(\d+):(\d+)/)) return 'anc:'+m[2]+'/'+m[1];
  const d=u.match(/[?&]dbid=(\d+)/), h=u.match(/[?&]h=(\d+)/); if(d&&h) return 'anc:'+d[1]+'/'+h[1];
  if(m=u.match(/collections\/(\d+)\/images\/([^?#\/]+)/)) return 'ancimg:'+m[1]+'/'+m[2]; return null; }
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
const isSrc=b=>{const x=b.innerText.trim(); return x.length>6&&!/^(ADD SOURCE|REVIEW HINTS?|DISMISS|VIEW ALL|SEE ALL|SHOW ALL|SHOW MORE|SHOW LESS|VIEW TREE|VIEW RELATIONSHIP|FOLLOW|EDIT|VIEW|DETACH|SORT|FILTER)\b/i.test(x);};
let btns=[], c=sh; for(let i=0;i<8&&c;i++){ c=c.parentElement; const bs=[...c.querySelectorAll('button')].filter(isSrc); if(bs.length>=N&&bs.length){btns=bs;break;} }
if(!btns.length) btns=[...document.querySelectorAll('button')].filter(b=>/^\d{4}\s*•/.test(b.innerText.trim()));
const tagsOf=b=>{const m=b.innerText.match(/(\d+)\s+Tags?/); return m?+m[1]:0;};
const drop=/^(Book Number|Line Number|Page Number|Piece\/Folio|Registration Number|Household Identifier|Event Type|Event Place \(Original\)|Folio Number.*|Sub-District.*|Enumeration District|District Number|Record Type|Document Type|Source Page Type|Schedule Type|Series Name|Source Details|Affiliate Film Number|Entry Number)$/;
const out=[];
for(const b of btns.slice(0,22)){ b.click(); await new Promise(r=>setTimeout(r,1300));
 const h=[...document.querySelectorAll('h2,h3,div')].find(e=>e.innerText?.trim()==='Source Information');
 let p=h; for(let i=0;i<6&&p;i++){p=p.parentElement; if(p.innerText.length>300) break;}
 const more=p?[...p.querySelectorAll('button')].find(x=>/^(MORE|SHOW MORE)$/i.test(x.innerText.trim())):null;
 if(more){ more.click(); await new Promise(r=>setTimeout(r,500)); }
 const raw=p?p.innerText:'';
 const nm=raw.match(/\nNotes\n(?:EDIT\n)?([\s\S]*?)\n(?:(?:MORE|LESS|SHOW MORE|SHOW LESS)\n)?(?:Reason This Source Is Attached:|Citation Details|$)/);
 const notes=nm?nm[1].replace(/\|/g,'/').replace(/\s+/g,' ').trim().slice(0,1500):''; const us=[...(p?[...p.querySelectorAll('a[href]')].map(a=>a.href):[]), ...(raw.match(/https?:\/\/[^\s"<>]+/g)||[])];
 const ids=[...new Set(us.map(K).filter(Boolean))];
 let t=raw.replace(/Citation Details[\s\S]*/,'').replace(/Source Date\n[\s\S]*?(Reason This Source Is Attached:)/,'$1').replace(/https?:\S+/g,'').replace(/[?&=]/g,' ');
 const L=t.split('\n').map(x=>x.trim()).filter(x=>x&&!/^(Source Information|VIEW|EDIT|REVIEW ATTACHMENTS|DETACH|Tags|\+ ADD TAG|\+ ADD|DISMISS|VIEW IMAGE|VIEW ORIGINAL DOCUMENT|Check Image Availability|Image Unavailable|No Image Available|No reason provided\.|Reason This Source Is Attached:|Birth|Sex|Name|Death|Burial|Marriage|Christening|Relationships|Residence|Male|Female|UNFINISHED ATTACHMENTS|This source has not been attached to all people found in the record\.)$/.test(x)&&!/person details$|^View on/.test(x));
 const o=[];for(let i=0;i<L.length;i++){if(drop.test(L[i])){i++;continue;}o.push(L[i]);}
 out.push((/Attached by RecordSeek/.test(raw)?'[RecordSeek] ':'')+'TAGS:'+tagsOf(b)+'|'+o.join('|').replace(/Birth Year \(Estimated\)/g,'BYE').replace(/Relationship to Head of Household/g,'Rel').replace(/Event Place/g,'Pl').replace(/Event Date/g,'Dt')+(notes?'|NOTES:'+notes:'')+'|IDS:'+(ids.join(',')||'none'));
}
const m=document.querySelector('main'); const pre=document.createElement('pre');
pre.textContent='VITALS: '+vit+'\nSOURCES('+btns.length+(N&&N!==btns.length?' of '+N+' on the page':'')+'):\n'+out.map((s,i)=>i+') '+s).join('\n');
m.innerHTML=''; m.appendChild(pre); return 'ok '+btns.length;`; 'saved'
