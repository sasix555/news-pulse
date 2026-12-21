const $=id=>document.getElementById(id),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),url=s=>/^https?:\/\//i.test(s||'')?esc(s):'#';
const read=(k,d)=>{try{return JSON.parse(localStorage.getItem(k))??d}catch{return d}},store=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v))}catch{}};let settings=read('np-settings',{design:'dashboard',count:5,auto:true,backend:''}),saved=read('np-saved',{}),data={},busy=false;
settings.design=settings.design==='tabs'?'tabs':'dashboard';if(!settings.headerVisualV3){settings.headerWrap=true;settings.headerOrder=['tel','ness','eur','usd','prime','index'];settings.headerVisualV3=true;}store('np-settings',settings);
const sections=[['economy','כלכלה ושוק ההון','#42655f'],['fintech','פינטק וחדשנות טכנולוגית בישראל','#436587'],['tech','טכנולוגיה ובינה מלאכותית','#635b7d'],['deals','צרכנות ומבצעים','#8c714e'],['cartoons','קריקטורות','#536171']];
const fmt=t=>t?new Date(t*1000).toLocaleString('he-IL',{timeZone:'Asia/Jerusalem',day:'numeric',month:'numeric',hour:'2-digit',minute:'2-digit'}):'מועד לא ידוע',val=k=>data[k]?.value,pct=n=>Number.isFinite(Number(n))&&n!=null?(Number(n)>0?'+':'')+Number(n).toFixed(2)+'%':'—';
function entries(cat,names){let all=Object.entries(data).filter(([k])=>k.startsWith(cat+'|')&&(!names||names.includes(k.split('|')[1]))).flatMap(([k,v])=>Array.isArray(v.value?.[0])?v.value[0].map(x=>({...x,feed:k.split('|')[1]})):[]);let max=(cat==='deals'||cat==='cartoons')?Infinity:cat==='news'?168:(cat==='economy'||cat==='fintech')?720:168;let keys=new Set();return all.filter(x=>x&&typeof x.title==='string'&&x.date&&x.date<=Date.now()/1000+300&&Date.now()/1000-x.date<=max*3600).sort((a,b)=>b.date-a.date).filter(x=>{let k=x.title.replace(/[^\p{L}\p{N}]/gu,'').toLowerCase();if(keys.has((cat==='economy'||cat==='deals')?x.feed+'|'+k:k)||(x.url!==undefined&&keys.has(x.url)&&cat!=='news'))return false;keys.add((cat==='economy'||cat==='deals')?x.feed+'|'+k:k);if(cat!=='news')keys.add(x.url);return true})}
const economySources=['דה מרקר','גלובס','כלכליסט','ביזפורטל'];
const fintechSources=['אנשים ומחשבים','כלכליסט','גלובס','גיקטיים'];
const techSources=['TGspot','HWzone','TechCrunch','The Verge'];
const dealsSources=['Bee.Deals','KSP','I Need It','AliBuy'];
const cartoonSources=['הארץ','ישראל היום','Work Chronicles','xkcd'];
const columnSources=id=>id==='economy'?economySources:id==='fintech'?fintechSources:id==='tech'?techSources:id==='deals'?dealsSources:id==='cartoons'?cartoonSources:null;

function tabMode(){return settings.design==='tabs'}
function activeTab(){return ['news','economy','deals','cartoons'].includes(settings.activeTab)?settings.activeTab:'news'}
function modeFont(){return Number(tabMode()?settings.tabFontSize:settings.fontSize)||(tabMode()?15:12)}
function liveVisible(){return !tabMode()||activeTab()==='news'}
function syncViewControls(){
    const tab=tabMode(),active=activeTab();
    document.body.classList.toggle('tabView',tab);
    const nav=$('viewTabs');nav.hidden=!tab;
    $('viewToggle').setAttribute('aria-pressed',String(tab));
    $('viewToggle').title=tab?'מעבר לדשבורד':'מעבר לתצוגת טאבים';
    $('viewToggle').setAttribute('aria-label',$('viewToggle').title);
    nav.querySelectorAll('[data-view-tab]').forEach(b=>{const selected=b.dataset.viewTab===active;b.setAttribute('aria-selected',String(selected));b.tabIndex=selected?0:-1});
}
function switchView(design,tab){
    if(editing)edit(false);
    settings.design=design;if(tab)settings.activeTab=tab;
    store('np-settings',settings);render();syncLiveVisibility();
}
function syncLiveVisibility(){
    const show=liveVisible(),frame=document.querySelector('#live12Panel iframe');
    if(frame){if(!frame.dataset.liveSrc)frame.dataset.liveSrc=frame.getAttribute('src')||'';if(show){if(frame.getAttribute('src')!==frame.dataset.liveSrc)frame.src=frame.dataset.liveSrc}else if(frame.getAttribute('src')!=='about:blank')frame.src='about:blank'}
    document.querySelectorAll('main video').forEach(v=>{if(!show)v.pause()});
    if(typeof liveControllers!=='undefined')for(const controller of Object.values(liveControllers))controller(show);
}
function sectionCount(id){if(id==='deals')return 24;if(id==='cartoons')return 4;const min=columnSources(id)?4:1,max=id==='news'?20:40;return Math.min(max,Math.max(min,Math.floor(Number((tabMode()?settings.tabAreaCounts:settings.areaCounts)?.[id])||(tabMode()?(id==='news'?10:24):(id==='economy'?Number(settings.count)||6:6)))))}
function sectionCountSettings(){return '<div class="areaFontSettings">'+[['news','מבזקי חדשות (לכל מקור)'],...sections].filter(([id])=>!['deals','cartoons'].includes(id)).map(([id,name])=>'<label>'+esc(name)+' <input type="number" data-area-count="'+id+'" min="'+(columnSources(id)?4:1)+'" max="'+(id==='news'?20:40)+'" value="'+sectionCount(id)+'"></label>').join('')+'</div>'}
function areaFont(id){return Math.min(26,Math.max(10,Number((tabMode()?settings.tabAreaFonts:settings.areaFonts)?.[id])||modeFont()))}
function selectEconomy(a,n,sources=economySources){const groups=sources.map(name=>a.filter(x=>x.feed===name).sort((x,y)=>y.date-x.date));const base=Math.floor(n/groups.length),extra=n%groups.length;const order=groups.map((g,i)=>({i,date:g[base]?.date||0})).sort((x,y)=>y.date-x.date||x.i-y.i).slice(0,extra).map(x=>x.i);return groups.flatMap((g,i)=>g.slice(0,base+(order.includes(i)?1:0))).sort((x,y)=>y.date-x.date)}
function economyRelevant(x){const title=x.title||'',summary=x.summary||'',link=x.url||'';const core=/בנק(?:ים|אות|אי|אית| ישראל)?|אשראי|משכנת|פיקדו(?:ן|נות)|ריבית|אינפלציה|מדד המחירים|שוק ההון|בורס[הת]|וול סטריט|נאסד[״"׳']?ק|מני(?:ה|ות)|אג[״"׳']?ח|איגרות חוב|תשוא[הת]|קופות? גמל|פנסי[הת]|הלווא|הנפק[הת]|דוחות כספיים|גירעון|תוצר|מיתון|רווח נקי|מיסוי|שוק העבודה|אבטלה|שער החליפין|רשות ניירות ערך|תקציב המדינה|יוקר המחיה|פינטק|סליקה|ישראכרט/i;const broad=/כלכל[הת]|מימון|השקע(?:ה|ות)|הדולר|השקל|האירו|תקציב|מס הכנסה|מכס|קרן (?:נאמנות|סל|השקעות|גידור)|קרנות (?:נאמנות|סל|השקעה|גידור|השתלמות)|מיזוג|רכישת חברה|חדלות פירעון|פשיטת רגל|שוק הדיור|נדל[״"׳']?ן|ביטוח|רווחיות|שכר מינימום|מחירי (?:דיור|דירות|נפט|הנפט|חשמל|החשמל|מזון|המזון)|יצוא|ייצוא|יבוא|ייבוא|צמיחה|תחרות במשק|פריון|הוצאות המדינה|הוצאות הממשלה|סחר עולמי|משק האנרגיה/i;if(/\/(?:sports?|health|culture|celebs|entertainment|food|recipes|travel|fashion|lifestyle|opinion|magazine)(?:\/|\?)/i.test(link)&&!core.test(title))return false;return core.test(title)||broad.test(title)||(/\/(?:markets?|capitalmarket|capital_market|capital-market|wallstreet|banking|banks|finance|economy|economics|money|financial|stocks|stockmarket|macro|pension|investments?|insurance|capital|realestate|real_estate|real-estate)(?:\/|\?)/i.test(link)&&core.test(summary))||new Set(summary.match(new RegExp(core.source,'gi'))||[]).size>=2}

function dealRows(){
    const selected=sectionItems('deals');
    return '<div class="dealRows">'+dealsSources.map(name=>{
        const rows=selected.filter(x=>x.feed===name);
        const state=data['deals|'+name];
        return '<div class="dealLane"><h3>'+esc(name)+'</h3><div class="dealTrack" tabindex="0" aria-label="'+esc(name)+'">'+(rows.length?rows.map(x=>'<div class="dealCard">'+(x.image?'<a class="dealThumb" data-record-link href="'+url(x.url)+'"><img loading="lazy" src="'+url(x.image)+'" alt="" referrerpolicy="no-referrer"></a>':'')+article(x)+'</div>').join(''):'<div class="empty">'+(state?.ok===false?'המקור אינו זמין כרגע':'אין פרסומים זמינים')+'</div>')+'</div></div>'
    }).join('')+'</div>'
}
function economyColumns(id='economy'){if(id==='deals')return dealRows();const selected=sectionItems(id);return columnSources(id).map(name=>{const rows=selected.filter(x=>x.feed===name);const state=data[id+'|'+name];return '<div class="economyColumn"><h3>'+esc(name)+'</h3><div class="economyRecords">'+(rows.length?rows.map(x=>article(x,id==='cartoons',['economy','fintech','tech'].includes(id))).join(''):'<div class="empty">'+(state?.ok===false?'המקור אינו זמין כרגע':(id==='economy'?'אין כתבות כלכליות מתאימות':id==='tech'?'אין כתבות טכנולוגיה ובינה מלאכותית מתאימות':id==='deals'?'אין פרסומים זמינים':id==='cartoons'?'אין תמונת קריקטורה זמינה':'אין כתבות פינטק וטכנולוגיה מתאימות'))+'</div>')+'</div></div>'}).join('')}

function fintechRelevant(x){const re=/פינטק|fintech|בנקאות דיגיטלית|בנק דיגיטלי|בנקאות פתוחה|open banking|ארנק דיגיטלי|תשלומים|סליקה|כרטיסי אשראי|חברות אשראי|ישראכרט|פייבוקס|paybox|bit\b|תשתית פיננסית|רגולציה פיננסית|הונאות פיננסיות|בינה מלאכותית|סייבר|הייטק|היי[ -]טק|סטארט[ -]?אפ|חברות הזנק|ענן|מערכות מידע|טרנספורמציה דיגיטלית|אוטומציה|פיתוח תוכנה|קוד פתוח|שבבים|גיוס הון|אקזיט|טכנולוגי[הת]|טכנולוגיות|למידת מכונה|generative ai|artificial intelligence|machine learning|cybersecurity|software|startup|openai|anthropic|chatgpt|copilot|claude|gemini|data center|מרכזי נתונים/gi;if(/\/(?:sports?|health|culture|celebs|entertainment|food|recipes|travel|fashion|lifestyle)(?:\/|\?)/i.test(x.url||''))return false;return (x.title||'').match(re)!==null||new Set(((x.summary||'').match(re)||[]).map(t=>t.toLowerCase())).size>=2}
function techRelevant(x){return /בינה מלאכותית|מודל שפה|סייבר|טכנולוגי|מחשב|מעבד|שבב|סמארטפון|אפליקצי|מערכת הפעלה|תוכנה|חומרה|מיקרוסופט|גוגל|אפל|אנבידיה|אינטל|רובוט|אוטומציה|ענן|שרתים|AI\b|artificial intelligence|machine learning|LLM\b|generative|chatbot|OpenAI|Anthropic|ChatGPT|Claude|Gemini|Copilot|Nvidia|AMD\b|Intel\b|Apple\b|Google\b|Microsoft\b|Android|iOS\b|macOS|Windows|software|hardware|chip|processor|smartphone|laptop|robot|cybersecurity|app\b|browser|cloud|data cent[er]+|automation|open source|tech(?:nology)?\b/i.test((x.title||'')+' '+(x.summary||''))}
function articleKey(x){try{const u=new URL(x.url);return u.hostname.replace(/^www\./,'')+u.pathname.replace(/\/$/,'')}catch{return x.url}}
function techItems(a){const used=new Set(sectionItems('fintech').map(articleKey));return selectEconomy(a.filter(x=>(x.feed==='TGspot'||techRelevant(x))&&!used.has(articleKey(x))),sectionCount('tech'),techSources)}
function selectFintech(a,n){const groups=fintechSources.map(name=>a.filter(x=>x.feed===name).sort((x,y)=>y.date-x.date));const chosen=[];const counts=groups.map(()=>0);while(chosen.length<n){const available=groups.map((g,i)=>({i,row:g[counts[i]],count:counts[i]})).filter(x=>x.row).sort((x,y)=>x.count-y.count||y.row.date-x.row.date||x.i-y.i);if(!available.length)break;const next=available[0];chosen.push(next.row);counts[next.i]++}return chosen.sort((x,y)=>y.date-x.date)}
function sectionItems(id){if(id==='cartoons')return cartoonSources.flatMap(name=>entries('cartoons',[name]).filter(x=>x.image).slice(0,1));const a=entries(id,columnSources(id)||undefined).filter(x=>id!=='cartoons'||x.image);return id==='economy'?selectEconomy(a.filter(economyRelevant),sectionCount(id)):id==='fintech'?selectFintech(a.filter(x=>x.feed==='גיקטיים'||(x.feed==='גלובס'&&x.fintech_topic===true)||fintechRelevant(x)),sectionCount(id)):id==='tech'?techItems(a):id==='deals'?dealsSources.flatMap(name=>entries('deals',[name]).slice(0,6)):a.slice(0,sectionCount(id))}

function sectionFontSettings(){return '<div class="areaFontSettings">'+[['news','מבזקי חדשות'],...sections,['live12','חדשות 12 · שידור חי'],['live24','i24NEWS · שידור חי'],['live11','כאן 11 · שידור חי'],['live13','רשת 13 · שידור חי']].map(([id,name])=>'<label>'+esc(name)+' <select data-area-font="'+id+'">'+Array.from({length:17},(_,i)=>i+10).map(n=>'<option value="'+n+'" '+(n===areaFont(id)?'selected':'')+'>'+n+' px</option>').join('')+'</select></label>').join('')+'</div>'}
function panelFontControls(id){return '<div class="panelFontControls"><button data-panel-font="'+id+'" data-step="-1" aria-label="הקטנת פונט">−</button><span>'+areaFont(id)+'px</span><button data-panel-font="'+id+'" data-step="1" aria-label="הגדלת פונט">+</button></div>'}
function subtitle(x){let t=String(x.summary||x.subtitle||'').trim();return t&&t!==String(x.title||'').trim()?'<div class="summary">'+esc(t)+'</div>':''}
function article(x,cart=false,thumb=false){return '<article class="item"><div class="meta"><span>'+esc(x.source)+' · '+fmt(x.date)+(Date.now()/1000-x.date>604800?' · מהחודש האחרון':Date.now()/1000-x.date>43200?' · מהשבוע האחרון':'')+'</span><button data-save="'+esc(x.url)+'">'+(saved[x.url]?'★':'☆')+'</button></div>'+(cart&&x.image?'<button class="cartoonImage" data-image="'+url(x.image)+'" data-title="'+esc(x.title)+'"><img loading="lazy" src="'+url(x.image)+'" alt="'+esc(x.title)+'"></button>':'')+'<div class="articleReading'+(thumb&&x.image?' withArticleThumb':'')+'">'+(thumb&&x.image?'<a class="articleThumb" data-record-link href="'+url(x.url)+'" aria-label="'+esc(x.title)+'"><img loading="lazy" decoding="async" referrerpolicy="no-referrer" src="'+url(x.image)+'" alt=""></a>':'')+'<div class="articleText"><a class="headline" href="'+url(x.url)+'" data-record-link rel="noopener">'+esc(x.title)+'</a>'+subtitle(x)+'</div></div></article>'}
const headerIds=['tel','ness','eur','usd','prime','index','inflation','ta35','clock'];
const headerNames={usd:'דולר USD',eur:'אירו EUR',index:'ת״א 125',ta35:'ת״א 35',inflation:'אינפלציה · 12 חודשים',prime:'ריבית פריים',ness:'נס ציונה',tel:'תל אביב'};
const headerSources={usd:'https://www.boi.org.il/roles/markets/exchangerates/',eur:'https://www.boi.org.il/roles/markets/exchangerates/',index:'https://finance.yahoo.com/quote/%5ETA125.TA/',ta35:'https://finance.yahoo.com/quote/TA35.TA/',inflation:'https://www.boi.org.il/',prime:'https://www.boi.org.il/',ness:'https://open-meteo.com/en/docs?latitude=31.93&longitude=34.80',tel:'https://open-meteo.com/en/docs?latitude=32.0853&longitude=34.7818'};
function headerOrder(){let a=Array.isArray(settings.headerOrder)?settings.headerOrder.filter(x=>headerIds.includes(x)):[];return [...new Set([...a,...headerIds])]}
function headerDate(v){if(v==null||v==='')return '';if(typeof v==='number')return fmt(v>1e12?v/1000:v);let d=new Date(v);return Number.isFinite(d.getTime())?(/^\d{4}-\d{2}-\d{2}$/.test(v)?d.toLocaleDateString('he-IL',{timeZone:'Asia/Jerusalem'}):fmt(d.getTime()/1000)):''}
function stampLink(id,v,checked){let label=headerDate(v),fallback=headerDate(checked);return '<a class="dataStamp" href="'+url(headerSources[id])+'" target="_blank" rel="noopener" title="'+esc('פתיחת מקור הנתונים'+(fallback?' · נבדק: '+fallback:''))+'">'+esc(label?'מועד נתון: '+label:fallback?'נבדק: '+fallback:'מועד לא זמין')+'</a>'}
function headerSize(id){let n=Number(settings.headerSizes?.[id]);return Number.isFinite(n)&&n>=90&&n<=400?n:0}
function weatherIcon(code){const cloud='<path d="M4 16a6 6 0 1 1 11.4-3H17a4 4 0 0 1 2 7.5"/>',full='<path d="M6 18a4 4 0 1 1 .8-7.9A6 6 0 0 1 18.4 12 3 3 0 0 1 18 18Z"/>',sun='<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4m0-14.2-1.4 1.4M6.3 17.7l-1.4 1.4"/>',part='<path d="M12 2v2m6 1-1.5 1.5M22 10h-2M6 5l1.5 1.5M9 9a4 4 0 0 1 7 3"/><path d="M6 21a4 4 0 1 1 1.1-7.8 5 5 0 0 1 9.7 2.1A3 3 0 1 1 18 21Z"/>';let p=code==null?'<path d="M8 12h8"/>':code===0?sun:code<3?part:code===3?full:code<50?'<path d="M3 8h18M6 12h15M3 16h15"/>':code>=95?cloud+'<path d="m13 14-3 5h4l-2 4"/>':(code>=71&&code<=77||code===85||code===86)?cloud+'<path d="M8 17v4m-2-2h4m7-2v4m-2-2h4"/>':cloud+'<path d="M8 16v5m4-7v9m4-7v5"/>';return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+p+'</svg>'}
function rainIcon(){return '<svg class="rainIcon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M12 3C9 8 5 12 5 15a7 7 0 0 0 14 0c0-3-4-7-7-12Z"/></svg>'}
function trendIcon(n){return '<svg class="trendIcon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(n>0?'<path d="M2 12 7 7l3 3 4-6M10 4h4v4"/>':n<0?'<path d="m2 4 5 5 3-3 4 6m-4 0h4V8"/>':'<path d="M3 8h10"/>')+'</svg>'}
const israelZone='Asia/Jerusalem';
const gregorianFmt=new Intl.DateTimeFormat('he-IL',{timeZone:israelZone,weekday:'long',day:'numeric',month:'long',year:'numeric'});
const hebrewFmt=new Intl.DateTimeFormat('he-IL-u-ca-hebrew',{timeZone:israelZone,day:'numeric',month:'long',year:'numeric'});
const clockFmt=new Intl.DateTimeFormat('en-GB',{timeZone:israelZone,hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'});
function hebrewNumber(n){if(!Number.isInteger(n)||n<1||n>999)return String(n);let out='';for(const [value,letter] of [[400,'ת'],[300,'ש'],[200,'ר'],[100,'ק']])while(n>=value){out+=letter;n-=value}if(n===15||n===16){out+=n===15?'טו':'טז';n=0}for(const [value,letter] of [[90,'צ'],[80,'פ'],[70,'ע'],[60,'ס'],[50,'נ'],[40,'מ'],[30,'ל'],[20,'כ'],[10,'י'],[9,'ט'],[8,'ח'],[7,'ז'],[6,'ו'],[5,'ה'],[4,'ד'],[3,'ג'],[2,'ב'],[1,'א']])if(n>=value){out+=letter;n-=value}return out.length===1?out+'׳':out.slice(0,-1)+'״'+out.slice(-1)}
function clockStrings(now=new Date()){const h=hebrewFmt.formatToParts(now),part=k=>h.find(x=>x.type===k)?.value||'';const day=Number(part('day')),year=Number(part('year'));return {greg:gregorianFmt.format(now),heb:(Number.isInteger(day)&&day>0?hebrewNumber(day):part('day'))+' ב'+part('month')+' '+(year>=5000&&year<6000?'ה׳'+hebrewNumber(year-5000):part('year')),time:clockFmt.format(now)}}
function tickClock(){const t=clockStrings();for(const [id,value] of [['clockGreg',t.greg],['clockHeb',t.heb],['clockTime',t.time]]){const el=$(id);if(el&&el.textContent!==value)el.textContent=value}}
const clockFontDefaults={date:16,time:36};
function clockFont(k){const n=Number(settings.clockFonts?.[k]);const [min,max]=k==='date'?[10,32]:[18,64];return Number.isFinite(n)&&n>=min&&n<=max?n:clockFontDefaults[k]}
function clockFontControls(){return ['date','time'].map(k=>'<div class="clockFontRow"><span>'+ (k==='date'?'תאריך':'שעה') +'</span><button data-clock-font="'+k+'" data-delta="-1" aria-label="הקטנת פונט '+(k==='date'?'תאריך':'שעה')+'">−</button><output>'+clockFont(k)+'px</output><button data-clock-font="'+k+'" data-delta="1" aria-label="הגדלת פונט '+(k==='date'?'תאריך':'שעה')+'">+</button></div>').join('')}
function headerCards(){let fx=Array.isArray(val('metrics|fx'))?val('metrics|fx'):[],usd=fx.find(x=>x?.key==='USD'),eur=fx.find(x=>x?.key==='EUR'),idx=val('metrics|index'),ta35=val('metrics|ta35'),inf=val('metrics|inflation'),p=val('metrics|prime');const num=(x,d=2)=>x!=null&&Number.isFinite(Number(x))?Number(x).toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d}):'—';const trend=(n,points=false)=>n==null||!Number.isFinite(Number(n))?'<small>שינוי לא זמין</small>':'<small class="trend '+(n>0?'positive':n<0?'negative':'neutral')+'">'+trendIcon(n)+num(Math.abs(n))+(points?' נק׳ אחוז':'%')+'</small>';let cards={};const ct=clockStrings();cards.clock='<div id="clockGreg" class="clockGreg" style="font-size:'+clockFont('date')+'px">'+esc(ct.greg)+'</div><div id="clockHeb" class="clockHeb" style="font-size:'+Math.max(10,clockFont('date')-1)+'px">'+esc(ct.heb)+'</div><div id="clockTime" class="clockTime" style="font-size:'+clockFont('time')+'px" dir="ltr">'+esc(ct.time)+'</div>'+(editing?'<div class="clockFontControls">'+clockFontControls()+'</div>':'');
for(const [id,v,c,points,dt,check] of [['usd',usd?'₪'+num(usd.currentExchangeRate,3):'—',usd?.currentChange,false,usd?.lastUpdate||usd?.date,data['metrics|fx']?.updated],['eur',eur?'₪'+num(eur.currentExchangeRate,3):'—',eur?.currentChange,false,eur?.lastUpdate||eur?.date,data['metrics|fx']?.updated],['index',num(idx?.value),idx?.change,false,idx?.date,data['metrics|index']?.updated],['ta35',num(ta35?.value),ta35?.change,false,ta35?.date,data['metrics|ta35']?.updated],['inflation',inf?.value!=null?num(inf.value,1)+'%':'—',inf?.change,true,inf?.date,data['metrics|inflation']?.updated],['prime',p!=null?num(typeof p==='object'?p.value:p)+'%':'—',p?.change,true,p?.date,data['metrics|prime']?.updated]])cards[id]='<small class="metricLabel">'+headerNames[id]+'</small><b class="metricValue">'+v+'</b>'+trend(c,points)+stampLink(id,dt,check);
for(const [id,city] of [['ness','נס ציונה'],['tel','תל אביב']]){let a=val('weather|'+city);cards[id]='<b class="cityName">'+city+'</b><div class="cityDays">'+[0,1,2].map(i=>{let c=a?.weather_code?.[i],hi=a?.temperature_2m_max?.[i],lo=a?.temperature_2m_min?.[i],rain=a?.precipitation_probability_max?.[i];return '<div><small>'+['היום','מחר','מחרתיים'][i]+'</small><span class="weatherSymbol">'+weatherIcon(c)+'</span><span class="tempHigh">'+(hi!=null?Math.round(hi)+'°':'—')+'</span><span class="tempLow">'+(lo!=null?Math.round(lo)+'°':'—')+'</span><small class="rainChance">'+(rain!=null?rainIcon()+' '+rain+'%':'—')+'</small></div>'}).join('')+'</div>'+stampLink(id,null,data['weather|'+city]?.updated)}
$('metrics').classList.toggle('wrapTiles',settings.headerWrap===true);const ordered=headerOrder();const tile=(id)=>{const i=ordered.indexOf(id);return '<div '+(editing?'draggable="true" ':'')+'class="metric headerTile '+(id==='clock'?'clockTile':['ness','tel'].includes(id)?'weatherTile':'')+'" data-tile="'+id+'"'+(headerSize(id)?' style="--tile-width:'+headerSize(id)+'px"':'')+'>'+cards[id]+(editing?'<div class="tileControls"><button data-shift="-1" data-id="'+id+'" '+((settings.headerWrap?ordered.filter(k=>['ness','tel','clock'].includes(k)===['ness','tel','clock'].includes(id)).indexOf(id)===0:i===0)?'disabled':'')+' aria-label="הזזה שמאלה">←</button><button data-shift="1" data-id="'+id+'" '+((settings.headerWrap?ordered.filter(k=>['ness','tel','clock'].includes(k)===['ness','tel','clock'].includes(id)).slice(-1)[0]===id:i===headerIds.length-1)?'disabled':'')+' aria-label="הזזה ימינה">→</button><button data-resize-tile="-20" data-id="'+id+'" aria-label="הקטנה">−</button><button data-resize-tile="20" data-id="'+id+'" aria-label="הגדלה">+</button></div>':'')+'</div>'};const finance=ordered.filter(id=>!['ness','tel','clock'].includes(id));const weather=ordered.filter(id=>['ness','tel','clock'].includes(id));$('metrics').innerHTML=settings.headerWrap?ordered.map(id=>['ness','tel','clock'].includes(id)?tile(id):id===finance[0]?'<div class="financeStack" style="grid-template-columns:repeat('+Math.ceil(finance.length/2)+',max-content)">'+finance.map(tile).join('')+'</div>':'').join(''):ordered.map(tile).join('');
}
function render(){document.documentElement.style.setProperty('--reading-size',Math.min(22,Math.max(12,modeFont()))+'px');document.body.classList.remove('paper');headerCards();
$('news').innerHTML=[['ynet'],['כאן 11'],['רוטר'],['N12']].map(ns=>'<div class="ticker"><strong>'+ns.join(' / ')+'</strong><div class="flashList">'+(entries('news',ns).slice(0,sectionCount('news')).map(x=>'<div class="flashRecord"><a href="'+url(x.url)+'" data-record-link rel="noopener"><time>'+fmt(x.date)+(Date.now()/1000-x.date>43200?' · עדכון ישן':'')+'</time>'+esc(x.title)+'</a>'+subtitle(x)+'</div>').join('')||'<span class="empty">אין מבזקים זמינים מהשבוע האחרון</span>')+'</div></div>').join('');
const newsRows=entries('news');const newestNews=Math.max(0,...newsRows.map(x=>x.date||0));const newsNote=$('newsFreshness');if(newsNote){newsNote.textContent=newestNews?'מבזק אחרון: '+fmt(newestNews)+(Date.now()/1000-newestNews>43200?' · הנתונים אינם עדכניים; מוצגים מבזקים קודמים':''):'אין נתונים זמינים כעת ממקורות המבזקים';}
let au=val('audio|גל״צ');const audioKey=(au?.audio||'')+'|'+(au?.edition||au?.date||'');if($('audio').dataset.url!==audioKey){$('audio').dataset.url=audioKey;$('audio').innerHTML=au?.audio?'<button id="playLatest">▶ האזנה למהדורת גל״צ</button><span></span><audio id="bulletinPlayer" controls preload="none" src="'+url(au.audio)+'"></audio><span id="audioError" role="status"></span>':'<button id="playLatest">▶ בדיקת מהדורת גל״צ</button><span id="audioError" role="status"></span>'}if(!$('audio').querySelector('.glzLatest'))$('audio').insertAdjacentHTML('beforeend','<a class="glzLatest" href="https://omny.fm/shows/newsbulletin" target="_blank" rel="noopener">כל המהדורות העדכניות באתר גל״צ ↗</a>');const audioLabel=$('audio').querySelector('span:not([id])');if(audioLabel&&au){const age=Math.floor((Date.now()/1000-(au.edition||au.date))/60);audioLabel.textContent=au.title+' · '+fmt(au.edition||au.date)+(age>=90?' · מהדורה ישנה – ייתכן שקיימת חדשה באתר המקור':'')}
$('sections').innerHTML=sections.map(([id,title,color])=>'<section class="'+(id==='cartoons'?'cartoons':'')+'" style="--accent:'+color+'"><div class="head"><h2>'+title+'</h2><button data-more="'+id+'">'+sectionCount(id)+' העדכונים ↗</button></div>'+(columnSources(id)?'<div class="economyColumns">'+economyColumns(id)+'</div>':'<div class="items" style="--count:'+sectionCount(id)+'">'+(sectionItems(id).map(x=>article(x,id==='cartoons')).join('')||'<div class="empty">'+(id==='cartoons'?'אין תמונות קריקטורה זמינות מהמקורות':'אין עדכונים זמינים בטווח הזמן')+'</div>')+'</div>')+'</section>').join('');applyLayout()}
async function refreshPublisherFeeds(){
    const feeds=[
        ['economy','גלובס','https://www.globes.co.il/webservice/rss/rssfeeder.asmx/FeederNode?iID=2',economyRelevant],
        ['economy','כלכליסט','https://www.calcalist.co.il/GeneralRSS/0,16335,L-2,00.xml',economyRelevant],
        ['economy','דה מרקר','https://www.themarker.com/srv/tm-all-articles',economyRelevant],
        ['fintech','אנשים ומחשבים','https://www.pc.co.il/feed/',fintechRelevant],
        ['fintech','כלכליסט','https://www.calcalist.co.il/GeneralRSS/0,16335,L-8,00.xml',fintechRelevant],
        ['fintech','גלובס','https://www.globes.co.il/webservice/rss/rssfeeder.asmx/FeederNode?iID=585',fintechRelevant],
        ['fintech','גיקטיים','https://www.geektime.co.il/feed/',()=>true],
        ['tech','TGspot','https://www.tgspot.co.il/feed/',()=>true],
        ['tech','HWzone','https://hwzone.co.il/feed/',techRelevant],
        ['tech','TechCrunch','https://techcrunch.com/feed/',techRelevant],
        ['tech','The Verge','https://www.theverge.com/rss/index.xml',techRelevant],
        ['cartoons','Work Chronicles','https://www.workchronicles.com/feed',x=>/\bcomic\b/i.test(x.title)&&!!x.image]
    ];
    await Promise.allSettled(feeds.map(async ([cat,name,endpoint,filter])=>{
        const k=cat+'|'+name,old=data[k]?.value?.[0]||[];
        const rows=(await directFeed(endpoint,name)).filter(x=>filter(x)&&!/תוכן ממומן|תוכן שיווקי|sponsored/i.test(x.title));
        if(!rows.length)return;
        const merged=new Map(old.map(x=>[x.url,x]));
        for(const x of rows){const prior=merged.get(x.url)||{};merged.set(x.url,{...prior,...x,image:x.image||prior.image||'',summary:x.summary||prior.summary||''})}
        const newest=[...merged.values()].sort((a,b)=>b.date-a.date).slice(0,40);
        data[k]={ok:true,updated:Date.now()/1000,count:newest.length,value:[newest,'Direct browser RSS + publisher snapshot']};
    }));
}
async function refreshMarketQuote(key,symbol){
    for(const host of ['query1.finance.yahoo.com','query2.finance.yahoo.com']){
        try{
            const r=await timedFetch('https://'+host+'/v8/finance/chart/'+symbol+'?interval=1d&range=10d&np='+Date.now());
            if(!r.ok)continue;
            const a=(await r.json()).chart.result[0],m=a.meta||{},price=Number(m.regularMarketPrice),stamp=Number(m.regularMarketTime);
            if(!Number.isFinite(price)||!stamp)continue;
            const day=t=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Jerusalem',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(t*1000));
            const prev=(a.timestamp||[]).map((t,i)=>({t,v:a.indicators.quote[0].close[i]})).filter(x=>x.v!=null&&day(x.t)<day(stamp)).at(-1)?.v||m.chartPreviousClose;
            if(stamp>=(val(key)?.date||0))data[key]={ok:true,updated:Date.now()/1000,value:{value:price,date:stamp,change:prev?(price/prev-1)*100:null}};
            return
        }catch{}
    }
}
async function refreshDirectMetrics(){
    await Promise.allSettled([refreshMarketQuote('metrics|index','%5ETA125.TA'),refreshMarketQuote('metrics|ta35','TA35.TA'),
        (async()=>{const r=await timedFetch('https://www.boi.org.il/PublicApi/GetExchangeRates?np='+Date.now());if(!r.ok)throw Error(r.status);const x=await r.json();if(Array.isArray(x.exchangeRates))data['metrics|fx']={ok:true,updated:Date.now()/1000,value:x.exchangeRates}})(),
        (async()=>{const r=await timedFetch('https://www.boi.org.il/PublicApi/GetInterest?np='+Date.now());if(!r.ok)throw Error(r.status);const x=await r.json();if(x.currentInterest!=null&&Number.isFinite(Number(x.currentInterest)))data['metrics|prime']={ok:true,updated:Date.now()/1000,value:Number(x.currentInterest)+1.5}})(),
        (async()=>{const r=await timedFetch('https://xkcd.com/info.0.json?np='+Date.now());if(!r.ok)throw Error(r.status);const x=await r.json();if(x.img&&x.num&&x.year&&x.month&&x.day){const row={title:x.title,source:'xkcd',feed:'xkcd',url:'https://xkcd.com/'+x.num+'/',date:Date.UTC(+x.year,+x.month-1,+x.day)/1000,image:x.img};data['cartoons|xkcd']={ok:true,updated:Date.now()/1000,count:1,value:[[row],'Direct browser JSON']}}})()
    ])
}
function manualRefreshStatus(start){
    const recent=Object.entries(data).filter(([k,v])=>v?.ok&&Number(v.updated)>=start-2&&!v.retained);
    const all=Object.keys(data).length;
    const message='רענון הסתיים · '+recent.length+' מתוך '+all+' מקורות נבדקו מחדש'+(recent.length<all?' · יתר המקורות מוצגים מעדכון השרת האחרון':'');
    $('refreshFeedback').textContent=message;$('refreshFeedback').hidden=false;$('refresh').title=message;
}
async function manualRefresh(){
    if(busy){manualQueued=true;return}
    await update(true)
}
let manualQueued=false;
async function update(manual=false){if(busy)return;busy=true;const started=Date.now()/1000;$('refresh').disabled=true;$('status').textContent='מעדכן…';if(manual){$('refreshFeedback').hidden=false;$('refreshFeedback').textContent='מסנכרן את כל מקורות המידע…';tickClock()}try{let endpoint=settings.backend?settings.backend.replace(/\/$/,'')+'/api/data?group=all&force=1':'./data.json';let r=await timedFetch(endpoint+(endpoint.includes('?')?'&':'?')+'t='+Date.now(),settings.backend?90000:15000);if(!r.ok)throw Error(r.status);const incoming=await r.json();for(const [k,v] of Object.entries(incoming)){if(k.startsWith('news|')||k==='audio|גל״צ'){const old=data[k];const oldTime=k.startsWith('news|')?Math.max(0,...(old?.value?.[0]||[]).map(x=>x.date||0)):(old?.value?.edition||old?.value?.date||0);const newTime=k.startsWith('news|')?Math.max(0,...(v?.value?.[0]||[]).map(x=>x.date||0)):(v?.value?.edition||v?.value?.date||0);if(oldTime>newTime)continue}if(k.startsWith('metrics|')&&data[k]?.ok&&(!v?.ok||Number(data[k].updated)>Number(v.updated)))continue;data[k]=v}$('status').textContent=(settings.backend?'שליפה חיה':'תמונת מצב אחרונה')+' · '+Object.values(data).filter(x=>x.ok).length+' מקורות זמינים'}catch(e){$('status').textContent='נתוני החדשות אינם זמינים · נדרש מקור נתונים'}finally{await Promise.allSettled([refreshDirectNews(),refreshDirectMetrics(),...(manual?[refreshPublisherFeeds(),refreshAudio(false)]:[])]);await Promise.allSettled([['נס ציונה',31.93,34.80],['תל אביב',32.0853,34.7818]].map(async ([city,lat,lon])=>{let r=await timedFetch('https://api.open-meteo.com/v1/forecast?latitude='+lat+'&longitude='+lon+'&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=Asia%2FJerusalem&forecast_days=3&np='+Date.now());if(!r.ok)throw Error(r.status);data['weather|'+city]={value:(await r.json()).daily,ok:true,updated:Date.now()/1000}}));try{render();if(manual){if(liveVisible()){for(const controller of Object.values(liveControllers))controller(false);const frame=document.querySelector('#live12Panel iframe');if(frame){frame.dataset.liveSrc=frame.dataset.liveSrc||frame.getAttribute('src');frame.src='about:blank'}syncLiveVisibility()}manualRefreshStatus(started)}}finally{busy=false;$('refresh').disabled=false;if(manualQueued){manualQueued=false;manualRefresh()}}}}
function modal(title,body){$('modalTitle').textContent=title;$('modalBody').innerHTML=body;if(!$('modal').open)$('modal').showModal()}
$('close').onclick=()=>$('modal').close();$('refresh').onclick=manualRefresh;$('sources').onclick=()=>modal('תקינות מקורות',Object.entries(data).map(([k,v])=>'<p>'+esc(k)+' · '+(v.ok?(v.count===0?'אין ידיעות מתאימות':'✓'):'לא זמין')+' · '+(v.count!=null?v.count+' רשומות · ':'')+esc(v.method||v.error||'')+' · '+fmt(v.updated)+'</p>').join('')||'טרם התקבלו נתונים');$('saved').onclick=()=>modal('שמורים',Object.values(saved).map(x=>article(x)).join('')||'אין ידיעות שמורות');$('settings').onclick=()=>modal(tabMode()?'הגדרות תצוגת טאבים':'הגדרות דשבורד','<p>גודל טקסט <select id="fontSize">'+[12,13,14,15,16,18,20,22].map(n=>'<option value="'+n+'" '+(n===modeFont()?'selected':'')+'>'+n+' px</option>').join('')+'</select></p><p>גודל פונט לכל אזור</p>'+sectionFontSettings()+'<p>מספר כתבות לכל אזור</p>'+sectionCountSettings()+'<p><label><input id="auto" type="checkbox" '+(settings.auto?'checked':'')+'> רענון אוטומטי</label></p><p>כתובת שרת נתונים אופציונלי <input id="backend" type="url" value="'+esc(settings.backend)+'"></p><button id="apply">שמירה</button> <button id="editLayout">עריכת פריסת אזורים</button>');
document.addEventListener('click',e=>{let b=e.target.closest('button');if(!b)return;if(b.dataset.image)modal(b.dataset.title,'<img class="largeCartoon" src="'+url(b.dataset.image)+'" alt="'+esc(b.dataset.title)+'">');if(b.dataset.more)modal(sections.find(s=>s[0]===b.dataset.more)[1],columnSources(b.dataset.more)?'<div class="economyColumns">'+economyColumns(b.dataset.more)+'</div>':sectionItems(b.dataset.more).map(x=>article(x,b.dataset.more==='cartoons')).join('')||'אין עדכונים');if(b.dataset.save){let u=b.dataset.save;if(saved[u])delete saved[u];else{let x=Object.values(data).flatMap(v=>Array.isArray(v.value?.[0])?v.value[0]:[]).find(x=>x.url===u);if(x)saved[u]=x}store('np-saved',saved);b.textContent=saved[u]?'★':'☆';render()}if(b.id==='apply'){settings[tabMode()?'tabFontSize':'fontSize']=Number($('fontSize').value)||12;settings[tabMode()?'tabAreaCounts':'areaCounts']=Object.fromEntries(Array.from(document.querySelectorAll('[data-area-count]')).map(el=>[el.dataset.areaCount,Math.min(Number(el.max),Math.max(Number(el.min),Math.floor(Number(el.value)||sectionCount(el.dataset.areaCount))))]));if(!tabMode())settings.count=sectionCount('economy');settings[tabMode()?'tabAreaFonts':'areaFonts']=Object.fromEntries(Array.from(document.querySelectorAll('[data-area-font]')).map(el=>[el.dataset.areaFont,Number(el.value)]));settings.auto=$('auto').checked;settings.backend=$('backend').value.trim();store('np-settings',settings);$('modal').close();render();update()}});const layoutIds=['news','economy','fintech','tech','deals','cartoons','live12','live24','live11','live13'];let editing=false,drag=null;
function defaultLayout(){return Object.fromEntries(layoutIds.map((id,i)=>[id,{x:['live24','live13'].includes(id)?6:0,y:['live11','live13'].includes(id)?42:id.startsWith('live')?29:i===0?0:6+(i-1)*4,w:id.startsWith('live')?6:12,h:id.startsWith('live')?13:i===0?6:id==='cartoons'?7:4}]))}

function tabPanels(){return {news:['news','live12','live24','live11','live13'],economy:['economy','fintech','tech'],deals:['deals'],cartoons:['cartoons']}[activeTab()]}
function tabLayoutKey(){return 'tab-'+activeTab()}
function defaultTabLayout(){
    const all={news:{x:0,y:0,w:12,h:24},live12:{x:0,y:24,w:3,h:9},live24:{x:3,y:24,w:3,h:9},live11:{x:6,y:24,w:3,h:9},live13:{x:9,y:24,w:3,h:9},economy:{x:0,y:0,w:12,h:27},fintech:{x:0,y:27,w:12,h:27},tech:{x:0,y:54,w:12,h:27},deals:{x:0,y:0,w:12,h:55},cartoons:{x:0,y:0,w:12,h:48}};
    return Object.fromEntries(tabPanels().map(id=>[id,all[id]]))
}
function tabLayout(){
    const base=defaultTabLayout(),stored=settings.layout?.[tabLayoutKey()]||{};
    for(const id of tabPanels()){const r=stored[id];if(r&&['x','y','w','h'].every(k=>Number.isInteger(r[k]))&&r.x>=0&&r.y>=0&&r.y<300&&r.w>=3&&r.x+r.w<=12&&r.h>=3&&r.h<=120)base[id]={...r}}
    return base
}
function customTabLayout(){return tabMode()&&(editing||!!settings.layout?.[tabLayoutKey()])}
function layout(){if(tabMode())return tabLayout();const base=defaultLayout(),stored=settings.layout?.dashboard||{};for(const id of layoutIds){const r=stored[id];if(r&&['x','y','w','h'].every(k=>Number.isInteger(r[k]))&&r.x>=0&&r.y>=0&&r.y<300&&r.w>=3&&r.x+r.w<=12&&r.h>=3&&r.h<=30)base[id]=r}let bottom=Math.max(...layoutIds.filter(id=>!id.startsWith('live')).map(id=>base[id].y+base[id].h));for(const id of ['live12','live24','live11','live13'])if(stored[id])bottom=Math.max(bottom,base[id].y+base[id].h);for(const pair of [['live12','live24'],['live11','live13']]){let added=false;for(const id of pair)if(!stored[id]){base[id].y=bottom;added=true}if(added)bottom+=13;}return base}
function panels(){return Array.from(document.querySelectorAll('main section'))}

function orientationKey(){return tabMode()?tabLayoutKey():'dashboard'}
function panelOrientation(id){
    const v=settings.panelOrientations?.[orientationKey()]?.[id];
    return v==='horizontal'||v==='vertical'?v:'';
}
function currentOrientation(id){
    return panelOrientation(id)||(id==='deals'||id==='cartoons'||id.startsWith('live')?'horizontal':'vertical')
}
function orientationControl(id){
    const horizontal=currentOrientation(id)==='horizontal',next=horizontal?'אנכית':'אופקית';
    return '<button type="button" class="panelOrientation" data-panel-orientation="'+id+'" title="מעבר לפריסה '+next+'" aria-label="מעבר לפריסה '+next+'" aria-pressed="'+horizontal+'"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/>'+(horizontal?'<path d="M3 12h18M9 3v9M15 3v9M9 12v9M15 12v9"/>':'<path d="M12 3v18M3 9h9M3 15h9M12 9h9M12 15h9"/>')+'</svg></button>'
}
document.addEventListener('click',e=>{
    const b=e.target.closest('button[data-panel-orientation]');if(!editing||!b)return;
    const id=b.dataset.panelOrientation;if(!layoutIds.includes(id))return;
    const key=orientationKey();settings.panelOrientations??={};settings.panelOrientations[key]??={};
    settings.panelOrientations[key][id]=currentOrientation(id)==='horizontal'?'vertical':'horizontal';
    store('np-settings',settings);applyLayout();
    document.querySelector('button[data-panel-orientation="'+id+'"]')?.focus()
});
function applyLayout(){
    const p=layout(),main=document.querySelector('main'),tabs=tabMode(),active=activeTab();
    syncViewControls();main.classList.toggle('editing',editing);main.classList.toggle('customTabLayout',customTabLayout());
    const groups={news:['news','live12','live24','live11','live13'],economy:['economy','fintech','tech'],deals:['deals'],cartoons:['cartoons']};
    panels().forEach((el,i)=>{
        const id=el.id==='live11Panel'?'live11':el.id==='live13Panel'?'live13':el.id==='live12Panel'?'live12':el.id==='live24Panel'?'live24':i===0?'news':sections[i-1][0],r=p[id]||defaultLayout()[id];
        el.dataset.panel=id;el.dataset.orientation=panelOrientation(id);el.hidden=tabs&&!groups[active].includes(id);el.style.setProperty('--reading-size',areaFont(id)+'px');
        el.querySelector('.panelFontControls')?.remove();el.querySelector('.panelOrientation')?.remove();el.querySelector('.resizeGrip')?.remove();
        if(tabs&&!customTabLayout()){el.style.removeProperty('grid-column');el.style.removeProperty('grid-row')}
        else {el.style.gridColumn=(r.x+1)+' / span '+r.w;el.style.gridRow=(r.y+1)+' / span '+r.h;
        if(editing&&!el.hidden){el.querySelector('.head').insertAdjacentHTML('beforeend',orientationControl(id)+panelFontControls(id));let grip=document.createElement('button');grip.className='resizeGrip';grip.textContent='↙';grip.title='שינוי גודל';el.append(grip)}}
    })
}
function saveLayout(p){settings.layout??={};settings.layout[tabMode()?tabLayoutKey():'dashboard']=p;store('np-settings',settings)}
function edit(on){if(on&&tabMode()&&!settings.layout?.[tabLayoutKey()]){saveLayout(defaultTabLayout())}editing=on;if($('wrapHeader'))$('wrapHeader').textContent=settings.headerWrap?'מדדים פיננסיים בשורה אחת':'מדדים פיננסיים בשתי שורות';document.body.classList.toggle('layoutMode',on);document.getElementById('layoutBar').hidden=!on;applyLayout();headerCards()}
document.addEventListener('click',e=>{if(e.target.id==='editLayout'){$('modal').close();edit(true)}if(e.target.id==='finishLayout')edit(false);if(e.target.id==='resetLayout'){if(tabMode()){delete settings.layout?.[tabLayoutKey()];delete settings.panelOrientations?.[tabLayoutKey()];store('np-settings',settings);edit(false);return}saveLayout(defaultLayout());delete settings.panelOrientations?.dashboard;settings.headerOrder=[...headerIds];settings.headerSizes={};settings.clockFonts={};settings.headerWrap=false;store('np-settings',settings);applyLayout();headerCards()}if(e.target.id==='playLatest'){playLatest()}});
document.addEventListener('click',e=>{const b=e.target.closest('button[data-shift]');if(!b||!editing)return;let a=headerOrder(),i=a.indexOf(b.dataset.id),j=i+Number(b.dataset.shift);if(settings.headerWrap){const group=a.filter(id=>['ness','tel','clock'].includes(id)===['ness','tel','clock'].includes(b.dataset.id));const target=group[group.indexOf(b.dataset.id)+Number(b.dataset.shift)];j=target?a.indexOf(target):-1}if(i<0||j<0||j>=a.length)return;[a[i],a[j]]=[a[j],a[i]];settings.headerOrder=a;store('np-settings',settings);headerCards()});
document.addEventListener('click',e=>{if(!editing)return;const b=e.target.closest('button[data-resize-tile]');if(b){const id=b.dataset.id,old=headerSize(id)||(id==='clock'?230:['ness','tel'].includes(id)?214:112);settings.headerSizes??={};settings.headerSizes[id]=Math.max(['ness','tel','clock'].includes(id)?150:90,Math.min(400,old+Number(b.dataset.resizeTile)));store('np-settings',settings);headerCards()}if(e.target.id==='wrapHeader'){settings.headerWrap=!settings.headerWrap;store('np-settings',settings);headerCards();e.target.textContent=settings.headerWrap?'מדדים פיננסיים בשורה אחת':'מדדים פיננסיים בשתי שורות'}});
document.addEventListener('click',e=>{const b=e.target.closest('button[data-clock-font]');if(!editing||!b)return;const k=b.dataset.clockFont;if(!['date','time'].includes(k))return;const [min,max]=k==='date'?[10,32]:[18,64];settings.clockFonts??={};settings.clockFonts[k]=Math.max(min,Math.min(max,clockFont(k)+Number(b.dataset.delta)*(k==='time'?2:1)));store('np-settings',settings);headerCards()});
document.addEventListener('click',e=>{const b=e.target.closest('button[data-panel-font]');if(!editing||!b)return;const id=b.dataset.panelFont;if(!layoutIds.includes(id))return;const key=tabMode()?'tabAreaFonts':'areaFonts';settings[key]??={};settings[key][id]=Math.min(26,Math.max(10,areaFont(id)+Number(b.dataset.step)));store('np-settings',settings);applyLayout()});
let draggedHeader=null;
$('metrics').addEventListener('dragstart',e=>{const t=e.target.closest('[data-tile]');if(!editing||!t||e.target.closest('button,a')){e.preventDefault();return}draggedHeader=t.dataset.tile;e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',draggedHeader);t.classList.add('tileDragging')});
$('metrics').addEventListener('dragover',e=>{if(!editing||!draggedHeader)return;const t=e.target.closest('[data-tile]');if(!t)return;e.preventDefault();e.dataTransfer.dropEffect='move';$('metrics').querySelectorAll('.tileDrop').forEach(x=>x.classList.remove('tileDrop'));if(t.dataset.tile!==draggedHeader)t.classList.add('tileDrop')});
$('metrics').addEventListener('drop',e=>{const t=e.target.closest('[data-tile]');if(!editing||!draggedHeader||!t)return;e.preventDefault();const target=t.dataset.tile,source=draggedHeader;draggedHeader=null;if(source===target){headerCards();return}let a=headerOrder(),i=a.indexOf(source),j=a.indexOf(target);if(i<0||j<0)return;const isWeather=id=>['ness','tel','clock'].includes(id);if(settings.headerWrap&&isWeather(source)!==isWeather(target)){const f=a.filter(id=>!isWeather(id));let groups=a.filter(id=>isWeather(id)||id===f[0]);const from=isWeather(source)?source:f[0],to=isWeather(target)?target:f[0];let x=groups.indexOf(from),y=groups.indexOf(to);[groups[x],groups[y]]=[groups[y],groups[x]];a=groups.flatMap(id=>isWeather(id)?[id]:f)}else{[a[i],a[j]]=[a[j],a[i]]}settings.headerOrder=a;store('np-settings',settings);headerCards()});
$('metrics').addEventListener('dragend',()=>{draggedHeader=null;$('metrics').querySelectorAll('.tileDragging,.tileDrop').forEach(x=>x.classList.remove('tileDragging','tileDrop'))});
document.addEventListener('pointerdown',e=>{if(!editing||innerWidth<850)return;let el=e.target.closest('section[data-panel]');if(!el||(!e.target.closest('.resizeGrip')&&!e.target.closest('.head'))||e.target.closest('button:not(.resizeGrip),audio,a'))return;e.preventDefault();let main=document.querySelector('main'),p=structuredClone(layout()),id=el.dataset.panel;drag={id,p,start:{...p[id]},x:e.clientX,y:e.clientY,resize:!!e.target.closest('.resizeGrip'),unit:(main.clientWidth-2*parseFloat(getComputedStyle(main).paddingLeft)+parseFloat(getComputedStyle(main).columnGap))/12,rowUnit:tabMode()?40:36};el.setPointerCapture(e.pointerId)});
document.addEventListener('pointermove',e=>{if(!drag)return;let {id,p,start,x,y,resize,unit,rowUnit}=drag,dx=Math.round((x-e.clientX)/unit),dy=Math.round((e.clientY-y)/rowUnit),r={...start};if(resize){r.w=Math.max(3,Math.min(12-r.x,start.w+dx));r.h=Math.max(3,Math.min(tabMode()?120:30,start.h+dy))}else{r.x=Math.max(0,Math.min(12-r.w,start.x+dx));r.y=Math.max(0,start.y+dy)}let clash=Object.entries(p).some(([k,q])=>k!==id&&r.x<q.x+q.w&&r.x+r.w>q.x&&r.y<q.y+q.h&&r.y+r.h>q.y);if(!clash){p[id]=r;saveLayout(p);applyLayout()}else if(tabMode()&&resize){const candidate=structuredClone(p);candidate[id]=r;const overlaps=(a,b)=>a.x<b.x+b.w&&a.x+a.w>b.x&&a.y<b.y+b.h&&a.y+a.h>b.y;const placed=[r];for(const [k,q] of Object.entries(candidate).filter(([k])=>k!==id).sort((a,b)=>a[1].y-b[1].y)){while(placed.some(o=>overlaps(q,o))){q.y=Math.max(...placed.filter(o=>overlaps(q,o)).map(o=>o.y+o.h))}placed.push(q)}if(Object.values(candidate).every(q=>q.y<300)){saveLayout(candidate);applyLayout()}}});
document.addEventListener('pointerup',()=>{drag=null});document.addEventListener('pointercancel',()=>{drag=null});

async function timedFetch(endpoint,ms=8000){const c=new AbortController();const timer=setTimeout(()=>c.abort(),ms);try{return await fetch(endpoint,{cache:'no-store',signal:c.signal})}finally{clearTimeout(timer)}}
function parseDirectRss(xml,name){
    const doc=new DOMParser().parseFromString(xml,'application/xml');
    return Array.from(doc.querySelectorAll('item')).map(el=>{
        const get=k=>el.querySelector(k)?.textContent?.trim()||'';
        const date=Date.parse(get('pubDate'))/1000,link=get('link'),title=get('title');
        const audio=el.querySelector('enclosure')?.getAttribute('url')||'';const enclosure=el.querySelector('enclosure[type^="image/"]');const media=Array.from(el.getElementsByTagName('*')).find(e=>['thumbnail','content'].includes(e.localName)&&(e.localName==='thumbnail'||e.getAttribute('medium')==='image'||(e.getAttribute('type')||'').startsWith('image/'))&&e.getAttribute('url'));const image=media?.getAttribute('url')||enclosure?.getAttribute('url')||'';const docBody=new DOMParser().parseFromString(get('description'),'text/html');
        return {title,source:name,feed:name,url:link,date,audio,image,summary:(docBody.body.textContent||'').trim().slice(0,240)}
    }).filter(x=>x.title&&/^https?:\/\//i.test(x.url)&&Number.isFinite(x.date)&&x.date<=Date.now()/1000+300)
}
async function directFeed(endpoint,name){const r=await timedFetch(endpoint+(endpoint.includes('?')?'&':'?')+'np='+Date.now());if(!r.ok)throw Error(r.status);return parseDirectRss(await r.text(),name)}
async function refreshKanDirect(){
    const endpoint='https://www.kan.org.il/umbraco/surface/WhatsHappeningSurface/GetNews';
    const results=await Promise.allSettled([endpoint,endpoint+'/'].map(async u=>{
        const response=await timedFetch(u,8000);if(!response.ok)throw Error(response.status);
        const doc=new DOMParser().parseFromString(await response.text(),'text/html');
        const out=[];let day=null;
        const walker=doc.createTreeWalker(doc.body,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);
        let node;
        while(node=walker.nextNode()){
            if(node.nodeType===Node.TEXT_NODE){
                if(node.parentElement?.closest('a,script,style'))continue;
                const m=node.textContent.match(/(?:^|\D)(\d{1,2})[./](\d{1,2})[./](\d{4})(?!\d)/);
                if(m)day=[Number(m[3]),Number(m[2]),Number(m[1])];
                continue
            }
            if(node.tagName!=='A'||!day)continue;
            const text=node.textContent.trim(),m=text.match(/(?:^|\s)([01]?\d|2[0-3]):([0-5]\d)(?!\d)/);
            if(!m)continue;
            const title=text.replace(m[0],'').trim();if(title.length<10||title.startsWith('שידור ישיר'))continue;
            let link;try{link=new URL(node.getAttribute('href')||'',u)}catch{continue}
            if(link.hostname!=='www.kan.org.il'||!/\/liveid-|\/newsflash\/|\/content\/kan-news\//i.test(link.pathname)||link.pathname==='/newsflash/')continue;
            const [y,month,d]=day;const local=Date.UTC(y,month-1,d,+m[1],+m[2])/1000;
            // Compute the Jerusalem offset at the publication date, including DST.
            const parts=new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Jerusalem',timeZoneName:'shortOffset'}).formatToParts(new Date(local*1000));
            const z=parts.find(p=>p.type==='timeZoneName')?.value.match(/GMT([+-])(\d{1,2})(?::(\d{2}))?/);
            if(!z)continue;
            const offset=(+z[2]*60+ +(z[3]||0))*(z[1]==='-'?-1:1)*60;
            const date=local-offset,age=Date.now()/1000-date;
            if(age<0||age>604800)continue;
            out.push({title,source:'כאן 11',feed:'כאן 11',url:link.href,date,summary:''})
        }
        return out
    }));
    const fresh=results.flatMap(r=>r.status==='fulfilled'?r.value:[]);
    if(!fresh.length)return;
    const k='news|כאן 11',previous=data[k]?.value?.[0]||[];
    if(Math.max(...fresh.map(x=>x.date))<Math.max(0,...previous.map(x=>x.date||0)))return;
    const combined=new Map();for(const x of [...previous,...fresh]){const key=x.url+'|'+x.title;const old=combined.get(key);if(!old||x.date>=old.date)combined.set(key,x)}
    const rows=[...combined.values()].sort((a,b)=>b.date-a.date).slice(0,20);
    data[k]={ok:true,updated:Date.now()/1000,count:rows.length,value:[rows,'Kan official direct fragment']};
}
async function refreshDirectNews(){
    const sources=[['ynet','https://www.ynet.co.il/Integration/StoryRss1854.xml'],['רוטר','https://rotter.net/rss/rotternews.xml']];
    await Promise.allSettled([refreshKanDirect(),...sources.map(async ([name,endpoint])=>{const rows=await directFeed(endpoint,name);const k='news|'+name;const previous=entries('news',[name]);if(rows.length&&Math.max(...rows.map(x=>x.date))>=Math.max(0,...previous.map(x=>x.date))){data[k]={ok:true,updated:Date.now()/1000,count:rows.length,value:[rows,'Direct browser RSS']}}})])
}
async function omnyLatest(){
    const r=await timedFetch('https://api.omny.fm/programs/newsbulletin/playlists/podcast/clips?pageSize=20',8000);
    if(!r.ok)throw Error(r.status);
    const obj=await r.json(),rows=Array.isArray(obj.Clips)?obj.Clips:[];
    return rows.flatMap(x=>{
        const title=x.Title||'',audio=x.AudioUrl||x.MediaUrls?.AudioUrl||'',stamp=Date.parse(x.PublishedUtc)/1000;
        const m=title.match(/(\d{1,2})[:.]00/);
        if(!m||Number(m[1])>23||!/^https:\/\//i.test(audio)||!Number.isFinite(stamp)||stamp>Date.now()/1000+300)return [];
        const h=Number(new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Jerusalem',hour:'2-digit',hourCycle:'h23'}).format(new Date(stamp*1000)));
        const offset=(h-Number(m[1])+24)%24,edition=Math.floor(stamp/3600)*3600-offset*3600;
        return [{ok:true,updated:Date.now()/1000,value:{title,source:'גל״צ',url:x.PublishedUrl||'https://omny.fm/shows/newsbulletin',audio,date:stamp,edition}}]
    }).sort((a,b)=>b.value.edition-a.value.edition)[0];
}
async function refreshAudio(redraw=true){
    const candidates=[];
    const prior=data['audio|גל״צ'];if(prior?.value?.audio)candidates.push(prior);
    await Promise.allSettled([
        (async()=>{const latest=await omnyLatest();if(latest)candidates.push(latest)})(),
        (async()=>{let endpoint=settings.backend?settings.backend.replace(/\/$/,'')+'/api/data?group=audio&force=1':'./data.json';const r=await timedFetch(endpoint+(endpoint.includes('?')?'&':'?')+'t='+Date.now());if(r.ok){const fresh=(await r.json())['audio|גל״צ'];if(fresh?.value?.audio)candidates.push(fresh)}})(),
        (async()=>{const rows=await directFeed('https://omny.fm/shows/newsbulletin/playlists/podcast.rss','גל״צ');for(const x of rows){if(!/^https:\/\//i.test(x.audio))continue;const m=x.title.match(/(\d{1,2})[:.]00/);if(!m)continue;const hour=Number(m[1]);const publishedHour=Number(new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Jerusalem',hour:'2-digit',hourCycle:'h23'}).format(new Date(x.date*1000)));if(hour>23)continue;let offset=(publishedHour-hour+24)%24;const edition=Math.floor(x.date/3600)*3600-offset*3600;if(edition>Date.now()/1000+300)continue;candidates.push({ok:true,updated:Date.now()/1000,value:{...x,edition}})}})()
    ]);
    candidates.sort((a,b)=>(b.value.edition||b.value.date)-(a.value.edition||a.value.date));
    if(candidates.length&&(!$('bulletinPlayer')||$('bulletinPlayer').paused)){data['audio|גל״צ']=candidates[0];if(redraw)render()}
}
function playLatest(){
    const player=$('bulletinPlayer');
    const a=val('audio|גל״צ');
    if(player&&!player.paused){player.pause();return}
    if(player&&a&&Date.now()/1000-(a.edition||a.date)<5400){player.play().catch(()=>{$('audioError').textContent='לא ניתן לנגן כרגע – נסה באתר המקור'});refreshAudio();return}
    refreshAudio();$('audioError').textContent='בודק מהדורה חדשה. אם לא התעדכן, פתח את כל המהדורות באתר המקור.';
}
setInterval(()=>{if(settings.auto&&!document.hidden&&!editing)refreshAudio()},60000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden){update();refreshAudio()}});window.addEventListener('pageshow',()=>{update();refreshAudio()});$('viewToggle').onclick=()=>switchView(tabMode()?'dashboard':'tabs');
$('viewTabs').addEventListener('click',e=>{const b=e.target.closest('[data-view-tab]');if(b)switchView('tabs',b.dataset.viewTab)});
$('viewTabs').addEventListener('keydown',e=>{if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;const buttons=[...$('viewTabs').querySelectorAll('[data-view-tab]')],i=buttons.indexOf(document.activeElement);if(i<0)return;e.preventDefault();const n=e.key==='Home'?0:e.key==='End'?buttons.length-1:(i+(e.key==='ArrowLeft'?1:-1)+buttons.length)%buttons.length;switchView('tabs',buttons[n].dataset.viewTab);buttons[n].focus()});
render();tickClock();setInterval(tickClock,1000);update();refreshAudio();setInterval(()=>{if(settings.auto&&!document.hidden&&!editing)update()},120000);

/* Direct i24 playback with explicit startup diagnostics. */
const liveControllers={};
const i24Sources=['https://i24newshebrew-cdn.encoders.immergo.tv/2/streamPlaylist.m3u8','https://i24newshebrew-cdn.encoders.immergo.tv/master.m3u8'];
let i24Hls=null,i24Timer=null,i24Generation=0;
function connectI24(index=0){
 const v=$('i24Player'),status=$('i24Status');if(!v||!status)return;
 const generation=++i24Generation;clearTimeout(i24Timer);
 if(i24Hls){i24Hls.destroy();i24Hls=null}
 v.onerror=null;v.onplaying=null;v.pause();v.removeAttribute('src');v.load();
 const current=()=>generation===i24Generation;
 let failed=false;
 const fail=reason=>{if(!current()||failed)return;failed=true;clearTimeout(i24Timer);
 if(i24Hls){i24Hls.destroy();i24Hls=null}
 if(index+1<i24Sources.length){status.textContent='מנסה מקור חלופי: '+reason;i24Timer=setTimeout(()=>{if(current())connectI24(index+1)},1000)}
 else status.textContent='לא ניתן לנגן: '+reason+' · נסה חיבור מחדש או צפייה באתר הערוץ';};
 status.textContent='מתחבר למקור '+(index+1)+' מתוך '+i24Sources.length;
 v.onplaying=()=>{if(current()&&!failed){clearTimeout(i24Timer);status.textContent='שידור חי'}};
 v.onerror=()=>{if(current()&&!failed&&!i24Hls)fail('שגיאת וידאו '+(v.error?.code||''))};
 const play=()=>{if(!current()||failed)return;v.play().catch(e=>{if(current()&&!failed&&e.name==='NotAllowedError'){clearTimeout(i24Timer);status.textContent='לחץ על הפעלה בנגן'}})};
 i24Timer=setTimeout(()=>fail('לא התקבל וידאו תוך 20 שניות'),20000);
 try{
 if(window.Hls&&window.Hls.isSupported()){
 const h=new window.Hls({enableWorker:false,lowLatencyMode:false,liveSyncDurationCount:3});i24Hls=h;
 h.on(window.Hls.Events.MEDIA_ATTACHED,()=>{if(current()&&!failed)h.loadSource(i24Sources[index])});
 h.on(window.Hls.Events.MANIFEST_PARSED,()=>{if(current()&&!failed){status.textContent='מקור נטען, ממתין לווידאו';play()}});
 h.on(window.Hls.Events.ERROR,(_,e)=>{if(current()&&e.fatal)fail((e.details||e.type||'HLS')+(e.response?.code?' HTTP '+e.response.code:''))});
 h.attachMedia(v);
 }else if(v.canPlayType('application/vnd.apple.mpegurl')){v.src=i24Sources[index];play()}
 else fail('ספריית HLS לא נטענה או שהדפדפן אינו תומך');
 }catch(e){fail(e.message||'שגיאת אתחול')}
}
liveControllers.i24=show=>{if(show){if(!$('i24Player').getAttribute('src')&&!i24Hls)connectI24()}else{++i24Generation;clearTimeout(i24Timer);if(i24Hls){i24Hls.destroy();i24Hls=null}const v=$('i24Player');v.pause();v.removeAttribute('src');v.load()}};if($('i24Player')&&liveVisible()){connectI24()}

/* Additional direct public broadcaster streams; independent of dashboard refresh. */
function initPublicLive(id,source){
 const v=$(id);if(!v)return;
 let h=null,attempts=0,timer=null,started=false;
 const stopTimer=()=>clearTimeout(timer);
 const fail=()=>{stopTimer();if(h){h.destroy();h=null}if(attempts++<2)timer=setTimeout(connect,5000*attempts)};
 function connect(){if(!liveVisible())return;stopTimer();started=false;if(h){h.destroy();h=null}
 v.pause();v.removeAttribute('src');v.load();
 const play=()=>v.play().catch(()=>{});
 timer=setTimeout(()=>{if(!started)fail()},25000);
 if(window.Hls&&window.Hls.isSupported()){
 h=new window.Hls({enableWorker:false,lowLatencyMode:false});
 h.on(window.Hls.Events.MEDIA_ATTACHED,()=>h?.loadSource(source));
 h.on(window.Hls.Events.MANIFEST_PARSED,play);
 h.on(window.Hls.Events.ERROR,(_,e)=>{if(e.fatal)fail()});
 h.attachMedia(v);
 }else if(v.canPlayType('application/vnd.apple.mpegurl')){v.src=source;play()}
 else stopTimer();
 }
 v.addEventListener('playing',()=>{started=true;attempts=0;stopTimer()});
 liveControllers[id]=show=>{if(show){if(!h&&!v.getAttribute('src'))connect()}else{stopTimer();if(h){h.destroy();h=null}v.pause();v.removeAttribute('src');v.load()}};
 if(liveVisible())connect();
}
initPublicLive('kan11Player','https://n-160-6.cdn.avcom-bezeq.tv/webcache/redge-il/livehls/oil/kancdn-live/live/kan11/live.livx/playlist.m3u8?bitrate=5692000&audioId=1&videoId=0');
initPublicLive('reshet13Player','https://d18b0e6mopany4.cloudfront.net/out/v1/1a7c55961dec4c72b51d79e5d9216cff/index_4.m3u8');


syncLiveVisibility();
function openRecord(anchor){
    const href=anchor.href;
    if(!/^https?:\/\//i.test(href))return;
    const rows=Object.values(data).flatMap(v=>Array.isArray(v.value?.[0])?v.value[0]:[]);
    const x=rows.find(r=>r.url===href||r.url===anchor.getAttribute('href'))||saved[href]||{};
    const title=x.title||anchor.textContent.trim();
    const d=$('recordModal'),body=$('recordBody');
    $('recordTitle').textContent=title;
    $('recordSource').textContent=[x.source,x.date?fmt(x.date):''].filter(Boolean).join(' · ');
    $('recordOriginal').href=href;
    body.replaceChildren();
    const frame=document.createElement('iframe');
    frame.title=title;frame.referrerPolicy='strict-origin-when-cross-origin';
    frame.setAttribute('sandbox','allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox');
    frame.src=$('recordOriginal').href;
    body.append(frame);
    if(!d.open)d.showModal();
}
$('recordClose').onclick=()=>$('recordModal').close();
$('recordModal').addEventListener('close',()=>{$('recordBody').replaceChildren()});
$('recordModal').addEventListener('click',e=>{if(e.target===$('recordModal')){const r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close()}});
document.addEventListener('click',e=>{const a=e.target.closest('a[data-record-link]');if(!a)return;e.preventDefault();openRecord(a)});

document.addEventListener('error',e=>{if(e.target instanceof HTMLImageElement&&e.target.closest('.articleThumb')){const a=e.target.closest('.articleThumb');a.parentElement.classList.remove('withArticleThumb');a.remove()}},true);
