import json, re, html, time
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from email.utils import parsedate_to_datetime
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlparse, urljoin
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
def fetch(url):
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; NewsPulse/1.2)','Accept':'*/*','Accept-Language':'he-IL,he;q=0.9,en;q=0.5'}),timeout=12) as r: return r.read(5_000_000)
def js(url): return json.loads(fetch(url))
def clean(s): return html.unescape(re.sub('<[^>]+>',' ',s or '')).strip()
def safe(s): return s if urlparse(s or '').scheme in ('https','http') else ''
def date(s):
    try: d=parsedate_to_datetime(s)
    except Exception:
        try: d=datetime.fromisoformat(s.replace('Z','+00:00'))
        except Exception: return None
    return d.replace(tzinfo=d.tzinfo or timezone.utc).timestamp()
def feed(url,name):
    root=ET.fromstring(fetch(url)); out=[]
    for e in [e for e in root.iter() if e.tag.split('}')[-1] in ('item','entry')]:
        def get(k):
            return next((x.text or '' for x in e if x.tag.split('}')[-1]==k),'')
        link=get('link') or next((x.get('href','') for x in e if x.tag.split('}')[-1]=='link'),'')
        media=next((x.get('url','') for x in e.iter() if x.tag.split('}')[-1] in ('thumbnail','content','enclosure') and (x.get('medium')=='image' or x.get('type','').startswith('image/') or x.tag.endswith('thumbnail'))),'')
        audio=next((x.get('url','') for x in e if x.tag.endswith('enclosure') and x.get('type','').startswith('audio/')),'')
        title=clean(get('title')); source=clean(get('source')) or name
        source_url=next((x.get('url','') for x in e if x.tag.split('}')[-1]=='source'),'')
        if title and safe(link): out.append(dict(title=title,source=source,source_url=source_url,url=link,date=date(get('pubDate') or get('published') or get('updated')),image=safe(media),audio=safe(audio),summary=clean(get('subtitle') or get('description') or get('summary'))[:240] if 'news.google.com' not in url else '',feed=name))
    return out[:40]
# Direct public sources only; no Google News fallback.
SOURCES={
'news':[('ynet','https://www.ynet.co.il/Integration/StoryRss1854.xml',''),('כאן 11','https://www.kan.org.il/newsflash/',''),('רוטר','https://rotter.net/news/news.php',''),('N12','https://www.mako.co.il/news-dailynews','')],
'economy':[('כלכליסט','https://www.calcalist.co.il/',''),('דה מרקר','https://www.themarker.com/',''),('גלובס','https://www.globes.co.il/',''),('ביזפורטל','https://www.bizportal.co.il/','')],
'fintech':[('אנשים ומחשבים','https://www.pc.co.il/feed/',''),('כלכליסט','https://www.calcalist.co.il/calcalistech',''),('גלובס','https://www.globes.co.il/',''),('גיקטיים','https://www.geektime.co.il/feed/','')],
'tech':[('TGspot','https://www.tgspot.co.il/feed/',''),('HWzone','https://hwzone.co.il/feed/',''),('TechCrunch','https://techcrunch.com/feed/',''),('The Verge','https://www.theverge.com/rss/index.xml','')],
'deals':[('Bee.Deals','https://bee.deals/dashboard/newDeals',''),('KSP','https://t.me/s/KSPcoil',''),('I Need It','https://t.me/s/ineeditil',''),('AliBuy','https://t.me/s/AliBuy4','')],
'cartoons':[('הארץ','https://www.haaretz.co.il/opinions/caricatures',''),('ישראל היום','https://www.israelhayom.co.il/caricatures',''),('Work Chronicles','https://www.workchronicles.com/feed',''),('xkcd','https://xkcd.com/info.0.json','')]}

class PublicPage(HTMLParser):
    def __init__(self):
        super().__init__(); self.scripts=[]; self.current=None; self.feeds=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='script' and a.get('type')=='application/ld+json': self.current=''
        if tag=='link' and a.get('type') in ('application/rss+xml','application/atom+xml') and a.get('href'): self.feeds.append(a['href'])
    def handle_data(self,d):
        if self.current is not None:self.current+=d
    def handle_endtag(self,tag):
        if tag=='script' and self.current is not None:self.scripts.append(self.current);self.current=None
def walk(obj):
    if isinstance(obj,dict):
        yield obj
        for v in obj.values():yield from walk(v)
    elif isinstance(obj,list):
        for v in obj:yield from walk(v)
def same_site(a,b):
    def host(u):return (urlparse(u).hostname or '').lower().removeprefix('www.')
    x,y=host(a),host(b)
    return bool(x and y and (x==y or x.endswith('.'+y) or y.endswith('.'+x)))
DIRECT_FEEDS={
'גלובס':['https://www.globes.co.il/webservice/rss/rssfeeder.asmx/FeederNode?iID=2','https://www.globes.co.il/webservice/rss/rssfeeder.asmx/FeederNode?iID=585'],
'כלכליסט':['https://www.calcalist.co.il/GeneralRSS/0,16335,L-8,00.xml','https://www.calcalist.co.il/GeneralRSS/0,16335,L-2,00.xml'],
'דה מרקר':['https://www.themarker.com/srv/tm-all-articles'],
'הארץ':['https://www.haaretz.co.il/srv/htz---all-articles']}
def source(n,direct,q):
    for endpoint in DIRECT_FEEDS.get(n,[]):
        try:
            rows=[x for x in feed(endpoint,n) if same_site(x['url'],direct)]
            if any(x['date'] and 0<=time.time()-x['date']<=604800 for x in rows):return rows,'publisher RSS'
        except Exception:pass
    try:
        rows=feed(direct,n)
        if rows:return [x for x in rows if same_site(x['url'],direct)],'direct RSS'
    except Exception:pass
    p=PublicPage();p.feed(fetch(direct).decode('utf-8','replace'))
    out=[]
    # N12's chat must be explicitly identifiable; do not substitute general articles.
    for raw in p.scripts:
        try:
            for x in walk(json.loads(raw)):
                typ=x.get('@type','')
                if not any(t in str(typ) for t in ('NewsArticle','Article','BlogPosting','LiveBlogPosting')):continue
                title=clean(x.get('headline') or x.get('name') or '')
                if n=='N12' and q and not any(t in title for t in ('צ׳אט הכתבים','צ\'אט הכתבים','צאט הכתבים')):continue
                link=x.get('url') or x.get('mainEntityOfPage') or direct
                if isinstance(link,dict):link=link.get('@id','')
                if not isinstance(link,str):continue
                link=urljoin(direct,link)
                stamp=date(x.get('datePublished') or '')
                if not title or not stamp or not same_site(link,direct):continue
                im=x.get('image','')
                if isinstance(im,list):im=im[0] if im else ''
                if isinstance(im,dict):im=im.get('url','')
                out.append(dict(title=title,source=n,feed=n,url=link,date=stamp,image=safe(urljoin(direct,im)) if isinstance(im,str) and im else '',audio='',summary=clean(x.get('alternativeHeadline') or x.get('description') or '')[:240]))
        except Exception:pass
    if any(x['date'] and 0<=time.time()-x['date']<=604800 for x in out):return out,'direct structured data'
    if n not in ('N12','כאן 11','רוטר'):
        for href in p.feeds[:3]:
            u=urljoin(direct,href)
            if not same_site(u,direct):continue
            try:
                rows=feed(u,n)
                if rows:return [x for x in rows if same_site(x['url'],direct)],'direct discovered RSS'
            except Exception:pass
    return linked_articles(n,direct),'direct article metadata'
AGES={'news':12,'economy':720,'fintech':168,'tech':168,'deals':168,'cartoons':168}
def flash_item(n,title,link,stamp):
    return dict(title=title,source=n,feed=n,url=link,date=stamp,image='',audio='',summary='')
def decode_page(b):
    for enc in ('utf-8','windows-1255'):
        try:return b.decode(enc)
        except UnicodeDecodeError:pass
    return b.decode('utf-8','replace')
def rotter_flash(u):
    # The requested news page has dated table rows linking to original publishers.
    page=decode_page(fetch(u)); out=[]
    now=datetime.now(ZoneInfo('Asia/Jerusalem'))
    for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',page,re.I|re.S):
        cells=re.findall(r'<td\b[^>]*>(.*?)</td>',row,re.I|re.S)
        if len(cells)<3:continue
        m=re.search(r'(\d{1,2}):(\d{2})\s+(\d{1,2})/(\d{1,2})',clean(cells[0]))
        if not m:continue
        h,minute,day,month=map(int,m.groups())
        try:
            d=now.replace(month=month,day=day,hour=h,minute=minute,second=0,microsecond=0)
            if d>now+timedelta(days=1):d=d.replace(year=d.year-1)
        except ValueError:continue
        for href,body in re.findall(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',cells[-1],re.I|re.S):
            title=clean(body);link=safe(urljoin(u,html.unescape(href)))
            if len(title)>10 and link:out.append(flash_item('רוטר',title,link,d.timestamp()))
    if out:return out,'Rotter dated news table'
    rows=feed('https://rotter.net/rss/rotternews.xml','רוטר')
    if rows:return rows,'Rotter official RSS fallback'
    raise ValueError('Rotter table and RSS unavailable')
class KanDirectParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.rows=[]; self.href=None; self.buf=[]; self.context=''; self.anchor_context=''
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            self.href=dict(attrs).get('href','');self.buf=[];self.anchor_context=self.context
    def handle_data(self,d):
        if self.href is not None:self.buf.append(d)
        else:self.context=(self.context+' '+d)[-1000:]
    def handle_endtag(self,tag):
        if tag=='a' and self.href is not None:
            self.rows.append((self.href,' '.join(' '.join(self.buf).split()),self.anchor_context))
            self.href=None;self.buf=[]
def kan_direct(u):
    endpoint='https://www.kan.org.il/umbraco/surface/WhatsHappeningSurface/GetNews'
    req=Request(endpoint,headers={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36','Accept':'text/html,application/xhtml+xml,*/*','Accept-Language':'he-IL,he;q=0.9','Referer':u})
    with urlopen(req,timeout=15) as r:body=decode_page(r.read(5_000_000))
    p=KanDirectParser();p.feed(body)
    now=datetime.now(ZoneInfo('Asia/Jerusalem'));out=[]
    for href,text,context in p.rows:
        m=re.search(r'(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)',text)
        if not m:
            m=re.search(r'(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)\s*$',context)
            if not m:continue
            h,minute=int(m.group(1)),int(m.group(2));title=text.strip(' ·|-')
        else:
            h,minute=int(m.group(1)),int(m.group(2));title=(text[:m.start()]+' '+text[m.end():]).strip(' ·|-')
        if len(title)<10 or title.startswith('שידור ישיר'):continue
        try:d=now.replace(hour=h,minute=minute,second=0,microsecond=0)
        except ValueError:continue
        dates=list(re.finditer(r'(?<!\d)(\d{1,2})[./](\d{1,2})[./](\d{4})(?!\d)',context))
        if dates:
            day,month,year=map(int,dates[-1].groups())
            try:d=d.replace(day=day,month=month,year=year)
            except ValueError:continue
        elif d>now+timedelta(minutes=5):d-=timedelta(days=1)
        link=urljoin(u,href)
        if not same_site(link,u):continue
        out.append(flash_item('כאן 11',title,link,d.timestamp()))
    if not out:raise ValueError('Kan direct endpoint: no dated headline links')
    return out,'Kan official WhatsHappening endpoint'
def kan_structured_flashes(u):
    # The official page and its fragment can contain JSON, HTML, or dated live-blog records.
    out=[];now=time.time()
    for endpoint in (u,'https://www.kan.org.il/umbraco/surface/WhatsHappeningSurface/GetNews'):
        try:
            raw=decode_page(fetch(endpoint))
            objects=[]
            try:objects.append(json.loads(raw))
            except ValueError:pass
            for v in re.findall(r'<script\b[^>]*type=["\']application/(?:ld\+)?json["\'][^>]*>(.*?)</script>',raw,re.I|re.S):
                try:objects.append(json.loads(v))
                except ValueError:pass
            for obj in objects:
                for item in walk(obj):
                    title=item.get('headline') or item.get('title') or item.get('name') or item.get('text')
                    stamp=item.get('datePublished') or item.get('publishedAt') or item.get('publishDate') or item.get('dateModified')
                    link=item.get('url') or item.get('link') or item.get('href') or item.get('mainEntityOfPage')
                    if isinstance(link,dict):link=link.get('@id')
                    if not isinstance(title,str) or not isinstance(stamp,str) or not isinstance(link,str):continue
                    link=urljoin(u,link);ts=date(stamp)
                    if not same_site(link,u) or not ts or not 0<=now-ts<=43200 or len(clean(title))<10:continue
                    out.append(flash_item('כאן 11',clean(title),link,ts))
        except Exception:pass
    if not out:raise ValueError('Kan structured flash data unavailable')
    return out,'Kan official structured flash data'

def kan_flash(u):
    errors=[]; now=time.time()
    for fn in (kan_direct,kan_flash_legacy,kan_page_flashes,kan_structured_flashes):
        try:
            rows,method=fn(u)
            recent=[x for x in rows if x.get('date') and 0<=now-x['date']<=43200]
            if recent:return recent,method
            errors.append(method+': no items within 12 hours')
        except Exception as e:errors.append(str(e))
    raise ValueError('Kan: '+'; '.join(errors))
def kan_page_flashes(u):
    # Parse dated flash links on the official page itself, not general news.
    page=decode_page(fetch(u));p=KanDirectParser();p.feed(page)
    now=datetime.now(ZoneInfo('Asia/Jerusalem'));out=[]
    for href,text,context in p.rows:
        link=urljoin(u,href)
        if not same_site(link,u) or not re.search(r'/liveid-|/newsflash/|/content/kan-news/',link,re.I) or link.rstrip('/')==u.rstrip('/'):continue
        m=re.search(r'(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)',text)
        if not m:continue
        title=(text[:m.start()]+' '+text[m.end():]).strip(' ·|-')
        if len(title)<10:continue
        stamp=now.replace(hour=int(m[1]),minute=int(m[2]),second=0,microsecond=0)
        if stamp>now:stamp-=timedelta(days=1)
        out.append(flash_item('כאן 11',title,link,stamp.timestamp()))
    if not out:raise ValueError('Kan public flash page: no timestamped links')
    return out,'Kan public newsflash page'
def kan_flash_legacy(u):
    page=decode_page(fetch(u))
    m=re.search(r'data-page-id\s*=\s*["\']([^"\']+)["\']',page)
    if not m:raise ValueError('Kan newsflash page ID missing')
    endpoint='https://www.kan.org.il/umbraco/surface/NewsFlashSurface/GetNews?'+urlencode({'timeZone':'Asia/Jerusalem','currentPageId':m.group(1)})
    req=Request(endpoint,headers={'User-Agent':'Mozilla/5.0','Accept':'text/html,application/json,*/*','Referer':u,'X-Requested-With':'XMLHttpRequest'})
    with urlopen(req,timeout=15) as r: body=decode_page(r.read(5_000_000))
    try:
        obj=json.loads(body)
        if isinstance(obj,str):body=obj
        elif isinstance(obj,dict):body=next((v for v in obj.values() if isinstance(v,str) and 'f-news__item' in v),body)
    except ValueError:pass
    now=datetime.now(ZoneInfo('Asia/Jerusalem'));out=[]
    blocks=re.split(r'<[a-z][^>]*class=["\'][^"\']*\bf-news__item\b[^"\']*["\'][^>]*>',body,flags=re.I)
    for block in blocks[1:]:
        text=clean(block)
        m=re.search(r'\b(\d{1,2}):(\d{2})\b',text)
        if not m:continue
        h,minute=map(int,m.groups())
        try:d=now.replace(hour=h,minute=minute,second=0,microsecond=0)
        except ValueError:continue
        dm=re.search(r'(\d{1,2})[./](\d{1,2})(?:[./](\d{4}))?',text)
        if dm:
            try:d=d.replace(day=int(dm.group(1)),month=int(dm.group(2)),year=int(dm.group(3) or now.year))
            except ValueError:continue
        elif 'אתמול' in text or d>now:d-=timedelta(days=1)
        titles=re.findall(r'<h[1-6]\b[^>]*>(.*?)</h[1-6]>',block,re.I|re.S)
        if not titles:titles=re.findall(r'<(?:div|span|p)\b[^>]*class=["\'][^"\']*(?:headline|title)[^"\']*["\'][^>]*>(.*?)</(?:div|span|p)>',block,re.I|re.S)
        title=next((clean(t) for t in titles if len(clean(t))>10),'')
        if not title:
            candidates=re.findall(r'<(?:div|span|p)\b[^>]*class=["\'][^"\']*(?:f-news__text|f-news__content|f-news__desc)[^"\']*["\'][^>]*>(.*?)</(?:div|span|p)>',block,re.I|re.S)
            title=next((clean(t) for t in candidates if len(clean(t))>10),'')
        if not title:continue
        href=re.search(r'<a\b[^>]*href=["\']([^"\']+)["\']',block,re.I)
        link=safe(urljoin(u,html.unescape(href.group(1)))) if href else u
        out.append(flash_item('כאן 11',title,link or u,d.timestamp()))
    if not out:raise ValueError('Kan endpoint returned no recognizable dated headlines; inspect actual response selectors')
    return out,'Kan newsflash endpoint'
def n12_flash(u):
    # Only explicit chat data, never general news articles or unofficial channels.
    page=decode_page(fetch(u));out=[]
    for raw in re.findall(r'<script\b[^>]*type=["\']application/(?:ld\+)?json["\'][^>]*>(.*?)</script>',page,re.I|re.S):
        try:obj=json.loads(raw)
        except ValueError:continue
        for item in walk(obj):
            for k,v in item.items():
                if not re.search(r'reporters.?chat|reporter.?updates|chat.?messages',k,re.I):continue
                for msg in walk(v):
                    title=msg.get('text') or msg.get('message') or msg.get('content')
                    stamp=msg.get('datePublished') or msg.get('publishedAt') or msg.get('createdAt')
                    if not isinstance(title,str) or not isinstance(stamp,str):continue
                    ts=date(stamp)
                    if ts and len(clean(title))>10:out.append(flash_item('N12',clean(title),u,ts))
    if not out:raise ValueError('N12 reporters chat not exposed in public HTML; dynamic endpoint needed')
    return out,'N12 explicit embedded chat data'
def n12_daily(u):
    # Discover article URLs on the requested page, then use each article's own published metadata.
    page=decode_page(fetch(u))
    links=[]
    for href in re.findall(r'<a\b[^>]*href=["\']([^"\']+)["\']',page,re.I):
        link=urljoin(u,html.unescape(href)).split('?')[0].split('#')[0]
        if same_site(link,u) and re.search(r'/Article-[\w-]+\.htm',link,re.I) and link not in links:links.append(link)
    def article_link(link):
        try:
            p=CartoonPage();p.feed(decode_page(fetch(link)))
            m=p.meta
            stamp=date(m.get('article:published_time') or m.get('datePublished') or '')
            title=clean(m.get('og:title') or '')
            if not stamp or not title:
                obj=PublicPage();obj.feed(decode_page(fetch(link)))
                for raw in obj.scripts:
                    try:
                        for x in walk(json.loads(raw)):
                            if x.get('headline') and x.get('datePublished'):
                                stamp=date(x['datePublished']);title=clean(x['headline']);break
                    except Exception:pass
                    if stamp and title:break
            if stamp and title:
                row=flash_item('N12',title,link,stamp)
                row['summary']=clean(m.get('og:description') or m.get('description') or '')[:240]
                return row
        except Exception:pass
    with ThreadPoolExecutor(max_workers=5) as pool:
        rows=[x for x in pool.map(article_link,links[:24]) if x]
    if rows:return rows,'N12 daily page article metadata'
    return source('N12',u,'')
def linked_articles(n,u,cartoon=False):
    p=CartoonPage();p.feed(decode_page(fetch(u)))
    links=[]
    for href in p.links:
        link=urljoin(u,href).split('#')[0]
        if not same_site(link,u) or link==u or link in links:continue
        if re.search(r'/article/|/Article-|/ty-article|[?&]did=|/Article/|/news/[^/]+/[^/]+|/opinions/[^/]+|/caricatur',link,re.I) or (n=='גיקטיים' and re.fullmatch(r'/[a-z0-9]+(?:-[a-z0-9]+){2,}/?',urlparse(link).path,re.I)):links.append(link)
    def one(link):
        try:
            raw=decode_page(fetch(link));p=CartoonPage();p.feed(raw);m=p.meta
            title=clean(m.get('og:title') or '')
            stamp=date(m.get('article:published_time') or m.get('datePublished') or '')
            im=m.get('og:image','')
            summary=clean(m.get('og:description') or m.get('description') or '')[:240]
            ld=PublicPage();ld.feed(raw)
            for script in ld.scripts:
                try:
                    for x in walk(json.loads(script)):
                        if not x.get('headline') or not x.get('datePublished'):continue
                        title=clean(x['headline']);stamp=date(x['datePublished'])
                        summary=clean(x.get('alternativeHeadline') or x.get('description') or summary)[:240]
                        break
                except Exception:pass
            if not title or not stamp:return None
            if cartoon and not re.search(r'קריקטור|cartoon',title,re.I):return None
            if cartoon and p.images:im=p.images[0][0]
            row=flash_item(n,title,link,stamp);row.update(summary=summary,image=safe(urljoin(link,im)) if im else '')
            return row
        except Exception:return None
    with ThreadPoolExecutor(max_workers=4) as pool:rows=[x for x in pool.map(one,links[:30]) if x]
    if not rows:raise ValueError('No dated public article metadata from '+u)
    return rows
# Keep economy focused on banking, finance and material economic developments.
ECONOMY_TITLE=re.compile(r'בנק(?:ים|אות|אי|אית| ישראל| הפועלים| לאומי| דיסקונט| מזרחי| ירושלים)?|אשראי|משכנת|פיקדו(?:ן|נות)|ריבית|אינפלציה|מדד המחירים|יוקר המחיה|שוק ההון|בורס[הת]|וול סטריט|נאסד[״"׳\']?ק|דאו ג׳ונס|מני(?:ה|ות)|אג[״"׳\']?ח|איגרות חוב|תשוא[הת]|קרן (?:נאמנות|סל|השקעות|גידור)|קרנות (?:נאמנות|סל|השקעה|גידור|השתלמות)|קופות? גמל|פנסי[הת]|פינטק|סליקה|כרטיסי אשראי|ישראכרט|מימון|הלווא|מט[״"׳\']?ח|שער (?:הדולר|האירו|החליפין)|הדולר|השקל|האירו|תקציב|גירעון|מיסוי|מס הכנסה|מע[״"׳\']?מ|מכס(?:ים)?|תוצר|צמיחה כלכלית|מיתון|כלכל[הת]|מקרו|מאקרו|שוק העבודה|אבטלה|שכר מינימום|הנפק[הת]|דוחות כספיים|רווח נקי|רווחיות|רווחי |הכנסות החברה|מיזוג|רכישת חברה|חדלות פירעון|פשיטת רגל|מחירי (?:דיור|דירות|הנפט|הגז|החשמל|המזון)|שוק הדיור|נדל[״"׳\']?ן|ביטוח|הפרטה|רגולציה פיננסית|רשות ניירות ערך|מוסדיים|השקע(?:ה|ות)|תחרות במשק|פריון|הוצאות הממשלה|הוצאות המדינה|יצוא|ייצוא|יבוא|ייבוא|סחר (?:עולמי|בינלאומי)|מחיר הנפט|משק האנרגיה',re.I)
ECONOMY_CORE=re.compile(r'בנק(?:ים|אות|אי|אית| ישראל)?|אשראי|משכנת|פיקדו(?:ן|נות)|ריבית|אינפלציה|מדד המחירים|שוק ההון|בורס[הת]|וול סטריט|נאסד[״"׳\']?ק|מני(?:ה|ות)|אג[״"׳\']?ח|איגרות חוב|תשוא[הת]|קופות? גמל|פנסי[הת]|הלווא|הנפק[הת]|דוחות כספיים|גירעון|תוצר|מיתון|רווח נקי|מיסוי|שוק העבודה|אבטלה|שער החליפין|רשות ניירות ערך|תקציב המדינה|יוקר המחיה|פינטק|סליקה|ישראכרט',re.I)
ECONOMY_SECTION=re.compile(r'/(?:markets?|capitalmarket|capital_market|capital-market|wallstreet|banking|banks|finance|economy|economics|money|financial|stocks|stockmarket|macro|pension|investments?|insurance|capital|realestate|real_estate|real-estate|consumerism)(?:/|[?])',re.I)
ECONOMY_NOISE=re.compile(r'/(?:sports?|health|culture|celebs|entertainment|food|recipes|travel|fashion|lifestyle|opinion|magazine)(?:/|[?])',re.I)
def economy_relevant(x):
    title=x.get('title','')
    summary=x.get('summary','')
    link=x.get('url','')
    if ECONOMY_NOISE.search(link) and not ECONOMY_CORE.search(title):return False
    if ECONOMY_TITLE.search(title):return True
    if ECONOMY_SECTION.search(link) and ECONOMY_CORE.search(summary):return True
    # A generic article mentioning money once is not enough.
    return len(set(m.group(0) for m in ECONOMY_CORE.finditer(summary)))>=2

def bizportal_telegram():
    # Publisher's own publicly accessible Telegram channel, not a news aggregator.
    endpoint='https://t.me/s/Bizportal_il'
    class Posts(HTMLParser):
        def __init__(self):
            super().__init__();self.posts=[];self.post=None;self.stack=[];self.capture=[]
        def handle_starttag(self,tag,attrs):
            a=dict(attrs);cls=a.get('class','').split()
            if 'tgme_widget_message' in cls:
                if self.post:self.posts.append(self.post)
                self.post={'date':None,'links':[],'title':[],'text':[],'desc':[]}
                self.stack=[];self.capture=[]
            if not self.post:return
            if tag=='time' and a.get('datetime'):self.post['date']=date(a['datetime'])
            if tag=='a':
                link=a.get('href','')
                if same_site(link,'https://www.bizportal.co.il/') and re.search(r'/news/article/\d+',link,re.I):self.post['links'].append(link)
            if tag in ('br','img','input','meta','link','hr','source','wbr'):return
            kind=next((k for c,k in [('link_preview_title','title'),('link_preview_description','desc'),('tgme_widget_message_text','text')] if c in cls),None)
            self.stack.append((tag,kind))
        def handle_endtag(self,tag):
            for i in range(len(self.stack)-1,-1,-1):
                if self.stack[i][0]==tag:self.stack=self.stack[:i];break
        def handle_data(self,d):
            if self.post:
                kind=next((k for _,k in reversed(self.stack) if k),None)
                if kind:self.post[kind].append(d)
    rows={};url=endpoint
    for _ in range(3):
        raw=decode_page(fetch(url));p=Posts();p.feed(raw)
        if p.post:p.posts.append(p.post)
        for post in p.posts:
            if not post['date'] or not post['links']:continue
            body=clean(' '.join(post['text']))
            body=re.sub(r'https?://\S+','',body).strip()
            title=clean(' '.join(post['title']))
            if not title or title.lower()=='bizportal':title=body[:180].strip()
            if not title:continue
            link=post['links'][0].split('?')[0]
            if link in rows:continue
            row=flash_item('ביזפורטל',title,link,post['date'])
            row['summary']=clean(' '.join(post['desc']))[:240] or (body[:240] if body!=title else '')
            row['date_kind']='telegram';rows[link]=row
        ids=[int(x) for x in re.findall(r'data-post=["\']Bizportal_il/(\d+)["\']',raw,re.I)]
        if not ids or len(rows)>=40:break
        url=endpoint+'?before='+str(min(ids))
    if not rows:raise ValueError('Publisher Telegram: no dated Bizportal article links')
    return sorted(rows.values(),key=lambda x:x['date'],reverse=True),'Bizportal official Telegram (post date)'

def bizportal_source():
    # Public publisher category pages; no third-party news aggregation.
    endpoints=['https://www.bizportal.co.il/capitalmarket/','https://www.bizportal.co.il/todays_headlines','https://www.bizportal.co.il/']
    rows={};errors=[]
    for endpoint in endpoints:
        try:
            found,method=source('ביזפורטל',endpoint,'')
            for x in found:
                if x.get('date') and same_site(x['url'],endpoint):rows[x['url']]=x
        except Exception as e:errors.append(str(e))
    if rows:return sorted(rows.values(),key=lambda x:x['date'],reverse=True),'Bizportal public category pages'
    try:return bizportal_telegram()
    except Exception as e:raise ValueError('Bizportal public pages: '+'; '.join(errors)+'; Telegram: '+str(e))

FINTECH_RE=re.compile(r'פינטק|fintech|בנקאות דיגיטלית|בנק דיגיטלי|בנקאות פתוחה|open banking|ארנק דיגיטלי|תשלומים|סליקה|כרטיסי אשראי|חברות אשראי|ישראכרט|פייבוקס|paybox|bit\b|תשתית פיננסית|רגולציה פיננסית|הונאות פיננסיות|בינה מלאכותית|סייבר|הייטק|היי[ -]טק|סטארט[ -]?אפ|חברות הזנק|ענן|מערכות מידע|טרנספורמציה דיגיטלית|אוטומציה|פיתוח תוכנה|קוד פתוח|שבבים|גיוס הון|אקזיט|טכנולוגי[הת]|טכנולוגיות|למידת מכונה|generative ai|artificial intelligence|machine learning|cybersecurity|software|startup|openai|anthropic|chatgpt|copilot|claude|gemini|data center|מרכזי נתונים',re.I)
FINTECH_NOISE=re.compile(r'/(?:sports?|health|culture|celebs|entertainment|food|recipes|travel|fashion|lifestyle)(?:/|[?])',re.I)
def fintech_relevant(x):
    title=x.get('title','');summary=x.get('summary','');link=x.get('url','')
    if FINTECH_NOISE.search(link):return False
    if FINTECH_RE.search(title):return True
    return len(set(m.group(0).lower() for m in FINTECH_RE.finditer(summary)))>=2
def fintech_source(n,u,q):
    # Merge publisher-owned feeds and relevant sections, preserving dates and links.
    candidates={
        'אנשים ומחשבים':['https://www.pc.co.il/feed/','https://www.pc.co.il/'],
        'כלכליסט':['https://www.calcalist.co.il/calcalistech','https://www.calcalist.co.il/GeneralRSS/0,16335,L-8,00.xml'],
        'גלובס':['https://www.globes.co.il/news/פינטק.tag','https://www.globes.co.il/webservice/rss/rssfeeder.asmx/FeederNode?iID=585','https://www.globes.co.il/webservice/rss/rssfeeder.asmx/FeederNode?iID=2'],
        'גיקטיים':['https://www.geektime.co.il/feed/','https://www.geektime.co.il/']
    }.get(n,[u])
    rows={};errors=[]
    for endpoint in candidates:
        try:
            if 'rss' in endpoint.lower() or endpoint.endswith('/feed/'):
                found=feed(endpoint,n)
            else:
                # Prefer section links over generic feed shortcuts.
                found=linked_articles(n,endpoint)
            for x in found:
                if x.get('date') and 0<=time.time()-x['date']<=604800 and same_site(x['url'],u) and (n=='גיקטיים' or fintech_relevant(x)):
                    rows[x['url'].split('#')[0]]=x
        except Exception as e:errors.append(str(e))
    if rows:return sorted(rows.values(),key=lambda x:x['date'],reverse=True),'publisher fintech/technology feeds and sections'
    # Use existing source discovery only if targeted sources supplied no matching items.
    try:return source(n,u,q)
    except Exception as e:raise ValueError('Fintech source: '+'; '.join(errors+[str(e)]))

TECH_RE=re.compile(r'בינה מלאכותית|מודל שפה|סוכן חכם|סוכני AI|צ[׳\']אטבוט|סייבר|טכנולוגי[הת]|טכנולוגיות|מחשב|מעבד|שבב|סמארטפון|אפליקצי|מערכת הפעלה|תוכנה|חומרה|מיקרוסופט|גוגל|אפל\b|אנבידיה|אינטל|רובוט|אוטומציה|ענן|שרתים|קוד פתוח|AI\b|artificial intelligence|machine learning|LLM\b|generative|chatbot|OpenAI|Anthropic|ChatGPT|Claude|Gemini|Copilot|Nvidia|AMD\b|Intel\b|Apple\b|Google\b|Microsoft\b|Android|iOS\b|macOS|Windows|software|hardware|chip|processor|smartphone|laptop|robot|cybersecurity|app\b|browser|cloud|data cent[er]+|automation|open source|tech(?:nology)?\b',re.I)
TECH_AI=re.compile(r'בינה מלאכותית|מודל שפה|למידת מכונה|סוכני AI|AI\b|artificial intelligence|machine learning|LLM\b|generative|chatbot|OpenAI|Anthropic|ChatGPT|Claude|Gemini|Copilot',re.I)
def tech_relevant(x):
    if FINTECH_NOISE.search(x.get('url','')):return False
    text=x.get('title','')+' '+x.get('summary','')
    return bool(TECH_RE.search(text))
def tech_source(n,u,q):
    endpoints=[u]
    if n=='TechCrunch':endpoints.insert(0,'https://techcrunch.com/category/artificial-intelligence/feed/')
    if n=='The Verge':endpoints.insert(0,'https://www.theverge.com/rss/ai-artificial-intelligence/index.xml')
    rows={};errors=[]
    for endpoint in endpoints:
        try:
            for x in feed(endpoint,n):
                if x.get('date') and same_site(x['url'],u) and tech_relevant(x):rows[x['url'].split('#')[0]]=x
        except Exception as e:errors.append(str(e))
    if rows:return sorted(rows.values(),key=lambda x:x['date'],reverse=True),'publisher technology and AI RSS'
    # Discover feeds or article metadata on the publisher homepage.
    try:return source(n,'https://'+urlparse(u).netloc+'/',q)
    except Exception as e:raise ValueError('Tech source: '+'; '.join(errors+[str(e)]))

class DealPosts(HTMLParser):
    def __init__(self,channel):
        super().__init__();self.channel=channel.lower();self.posts=[];self.post=None;self.stack=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);cls=a.get('class','').split()
        if 'tgme_widget_message' in cls:
            if self.post:self.posts.append(self.post)
            pid=a.get('data-post','')
            self.post={'id':pid,'date':None,'text':[],'title':[],'links':[]};self.stack=[]
        if not self.post:return
        if tag=='time' and a.get('datetime'):self.post['date']=date(a['datetime'])
        if tag=='a' and a.get('href'):self.post['links'].append(a['href'])
        if tag=='br':
            if any(k=='text' for _,k in self.stack):self.post['text'].append('\n')
            return
        if tag in ('img','input','meta','link','hr','source','wbr'):return
        kind='text' if 'tgme_widget_message_text' in cls else 'title' if 'link_preview_title' in cls else None
        self.stack.append((tag,kind))
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:self.stack=self.stack[:i];break
    def handle_data(self,d):
        if self.post:
            kind=next((k for _,k in reversed(self.stack) if k),None)
            if kind:self.post[kind].append(d)
DEAL_RE=re.compile(r'מבצע|הנח[הת]|הטב[הת]|קופון|מחיר|דיל|סייל|משלוח חינם|כפל|₪|ש[״"׳\']?ח|[$€£]\s*\d|\d\s*[%$€£]|coupon|discount|deal|sale',re.I)
def telegram_deals(n,channel,bee=False):
    endpoint='https://t.me/s/'+channel;rows={};before=None;now=time.time()
    for _ in range(4):
        raw=decode_page(fetch(endpoint+('?before='+str(before) if before else '')))
        p=DealPosts(channel);p.feed(raw)
        if p.post:p.posts.append(p.post)
        ids=[]
        for post in p.posts:
            pid=post['id'];stamp=post['date']
            if not re.fullmatch(re.escape(channel)+r'/\d+',pid,re.I):continue
            ids.append(int(pid.rsplit('/',1)[1]))
            if not stamp or not 0<=now-stamp:continue
            body=html.unescape(''.join(post['text'])).strip()
            body=re.sub(r'https?://\S+','',body).strip()
            body=re.sub(r'\n{2,}','\n',body)
            if not body or not DEAL_RE.search(body):continue
            lines=[x.strip() for x in body.splitlines() if x.strip()]
            title=lines[0][:180]
            if len(title)<12 and len(lines)>1:title=(title+' '+lines[1])[:180]
            link='https://t.me/'+pid
            if bee:
                direct=next((x for x in post['links'] if same_site(x,'https://bee.deals/') and urlparse(x).path not in ('','/')),None)
                if not direct:continue
                link=direct
            row=flash_item(n,title,link,stamp)
            row['summary']=body[:500]
            row['date_kind']='telegram'
            rows[link]=row
        if not ids or len(rows)>=40 or min(ids)==before:break
        before=min(ids)
    if not rows:raise ValueError('No recent public deal posts found: '+channel)
    return sorted(rows.values(),key=lambda x:x['date'],reverse=True),'public publisher Telegram posts'
def deals_source(n,u,q):
    if n=='Bee.Deals':
        try:
            rows,method=source(n,u,q)
            valid=[x for x in rows if x.get('date') and DEAL_RE.search(x['title']+' '+x.get('summary','')) and 0<=time.time()-x['date']]
            if len(valid)>=4:return valid,method
        except Exception:pass
        return telegram_deals(n,'BeeDealsLive',True)
    return telegram_deals(n,{'KSP':'KSPcoil','I Need It':'ineeditil','AliBuy':'AliBuy4'}[n])

def category(n,u,q,cat):
    if cat=='news' and n=='רוטר':rows,method=rotter_flash(u)
    elif cat=='news' and n=='כאן 11':rows,method=kan_flash(u)
    elif cat=='news' and n=='N12':rows,method=n12_daily(u)
    elif cat=='deals':rows,method=deals_source(n,u,q)
    elif cat=='tech':rows,method=tech_source(n,u,q)
    elif cat=='fintech':rows,method=fintech_source(n,u,q)
    elif n=='ביזפורטל' and cat=='economy':rows,method=bizportal_source()
    elif cat=='cartoons':rows,method=cartoons(n,u,q)
    else:rows,method=source(n,u,q)
    now=time.time()
    out=[]
    for x in rows:
        if not x['date'] or x['date']>now or (cat not in ('deals','cartoons') and now-x['date']>AGES[cat]*3600):continue
        t=x['title']+' '+x.get('summary','')
        if re.search(r'תוכן ממומן|בשיתוף|תוכן שיווקי|פרסומת|sponsored',t,re.I):continue
        if cat=='economy' and not economy_relevant(x):continue
        if cat=='tech' and not tech_relevant(x):continue
        if cat=='fintech' and n!='גיקטיים' and not fintech_relevant(x):continue
        if cat=='deals' and not DEAL_RE.search(t):continue
        if cat=='cartoons' and not x.get('image'):continue
        out.append(x)
    return sorted(out,key=lambda x:x['date'],reverse=True)[:40 if cat!='news' else 20],method
def fx(): return js('https://www.boi.org.il/PublicApi/GetExchangeRates')['exchangeRates']
def prime(): return float(js('https://www.boi.org.il/PublicApi/GetInterest')['currentInterest'])+1.5
def inflation():
    page=clean(decode_page(fetch('https://www.boi.org.il/')))
    m=re.search(r'אינפלציה\s*([−-]?\d+(?:[.,]\d+)?)\s*%\s*ב\s*[-־]?\s*12\s*החודשים\s*האחרונים',page)
    if not m:raise ValueError('Bank of Israel annual inflation headline unavailable')
    return {'value':float(m.group(1).replace('−','-').replace(',','.')),'date':None,'change':None}
def index(symbol='%5ETA125.TA'):
    a=js('https://query1.finance.yahoo.com/v8/finance/chart/'+symbol+'?interval=1d&range=10d')['chart']['result'][0]
    v=[(t,x) for t,x in zip(a['timestamp'],a['indicators']['quote'][0]['close']) if x is not None]
    return {'value':v[-1][1],'change':(v[-1][1]/v[-2][1]-1)*100,'date':v[-1][0]}
def audio():
    israel=ZoneInfo('Asia/Jerusalem')
    now=datetime.now(israel)
    target=now.replace(minute=0,second=0,microsecond=0)
    candidates=['https://omny.fm/shows/newsbulletin/playlists/podcast.rss','https://omny.fm/shows/newsbulletin/playlists/podcast/rss']
    for u in candidates:
        try:
            rows=feed(u,'גל״צ')
            editions=[]
            for x in rows:
                m=re.search(r'(\d{1,2}):00',x['title'])
                if not m or not x['audio'] or not x['date']: continue
                published=datetime.fromtimestamp(x['date'],israel)
                hour=int(m.group(1))
                if hour>23: continue
                edition=published.replace(hour=hour,minute=0,second=0,microsecond=0)
                if edition>published+timedelta(minutes=5): edition-=timedelta(days=1)
                if edition<=target and target-edition<=timedelta(hours=3):
                    editions.append(dict(x,edition=edition.timestamp()))
            if editions:return max(editions,key=lambda x:x['edition'])
        except Exception: pass
    raise ValueError('No recent playable hourly bulletin')
class CartoonPage(HTMLParser):
    def __init__(self):
        super().__init__(); self.images=[]; self.meta={}; self.links=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='meta':
            self.meta[a.get('property') or a.get('name') or '']=a.get('content','')
        if tag=='img':
            alt=a.get('alt','')
            if 'קריקטור' in alt or 'cartoon' in alt.lower():
                self.images.append((a.get('data-src') or a.get('src') or '',alt))
        if tag=='a' and a.get('href'): self.links.append(a['href'])
def xkcd_cartoon():
    x=js('https://xkcd.com/info.0.json')
    stamp=datetime(int(x['year']),int(x['month']),int(x['day']),tzinfo=timezone.utc).timestamp()
    row=flash_item('xkcd',x['title'],'https://xkcd.com/'+str(int(x['num']))+'/',stamp)
    row['image']=safe(x['img'])
    if not row['image']:raise ValueError('xkcd image missing')
    return [row],'xkcd official JSON API'
class ComicImages(HTMLParser):
    def __init__(self):
        super().__init__();self.images=[]
    def handle_starttag(self,tag,attrs):
        if tag!='img':return
        a=dict(attrs);src=a.get('data-src') or a.get('src') or ''
        if src and not re.search(r'avatar|logo|icon|pixel|badge|subscribe',src,re.I):
            self.images.append(src)
def work_chronicles():
    endpoint='https://www.workchronicles.com/feed'
    root=ET.fromstring(fetch(endpoint));rows=[]
    for e in root.iter():
        if e.tag.split('}')[-1]!='item':continue
        def get(k):return next((x.text or '' for x in e if x.tag.split('}')[-1]==k),'')
        title=clean(get('title'));link=get('link');stamp=date(get('pubDate'))
        if not re.search(r'\bcomic\b',title,re.I) or not stamp or not same_site(link,endpoint):continue
        p=ComicImages();p.feed(get('encoded') or get('description'))
        im=next((safe(urljoin(link,x)) for x in p.images if safe(urljoin(link,x))), '')
        if not im:
            try:
                page=CartoonPage();page.feed(decode_page(fetch(link)));im=safe(page.meta.get('og:image',''))
            except Exception:pass
        if im:
            row=flash_item('Work Chronicles',title,link,stamp);row['image']=im;rows.append(row)
    if not rows:raise ValueError('Work Chronicles: no dated public comic image in RSS')
    return [max(rows,key=lambda x:x['date'])],'Work Chronicles public comic RSS'
def israel_hayom_cartoon_fallback(direct):
    # Publisher uses /caricature/DD-MM-YYYY for individual daily cartoons.
    # Probe recent dates in descending batches; validate the actual article
    # title and date, since missing pages may redirect to a generic gallery.
    today=datetime.now(ZoneInfo('Asia/Jerusalem')).date()
    def dated_page(day):
        link='https://www.israelhayom.co.il/caricature/'+day.strftime('%d-%m-%Y')
        try:
            raw=decode_page(fetch(link))
            p=CartoonPage();p.feed(raw)
            title=clean(p.meta.get('og:title') or '')
            if not title:
                m=re.search(r'<title\b[^>]*>(.*?)</title>',raw,re.I|re.S)
                title=clean(m.group(1)) if m else ''
            if not re.search(r'קריקטור',title):return None
            dates=re.findall(r'(?<!\d)(\d{1,2})[./-](\d{1,2})[./-](\d{4})(?!\d)',title)
            valid=False
            for d,m,y in dates:
                try:valid=valid or datetime(int(y),int(m),int(d)).date()==day
                except ValueError:pass
            if not valid:return None
            im=next((safe(urljoin(link,x)) for x,alt in p.images if x and not re.search(r'logo|placeholder|avatar',x,re.I)), '')
            if not im:im=safe(urljoin(link,p.meta.get('og:image',''))) if p.meta.get('og:image') else ''
            if not im or re.search(r'logo|placeholder|avatar|default[-_]?image',im,re.I):return None
            stamp=datetime(day.year,day.month,day.day,tzinfo=ZoneInfo('Asia/Jerusalem')).timestamp()
            row=flash_item('ישראל היום',title,link,stamp);row['image']=im
            return row
        except Exception:return None
    for offset in range(0,14,4):
        days=[today-timedelta(days=i) for i in range(offset,min(offset+4,14))]
        with ThreadPoolExecutor(max_workers=4) as pool:
            found=[x for x in pool.map(dated_page,days) if x]
        if found:return [max(found,key=lambda x:x['date'])],'Israel Hayom dated daily cartoon pages'
    raise ValueError('Israel Hayom: no validated dated cartoon image in last 14 days')

def cartoons(n,direct,q):
    if n=='xkcd':return xkcd_cartoon()
    if n=='Work Chronicles':return work_chronicles()
    if n=='ישראל היום':return israel_hayom_cartoon_fallback(direct)
    # Only the publisher's dedicated cartoon section and explicitly identified cartoons.
    try:raw=decode_page(fetch(direct))
    except Exception:
        if n=='ישראל היום':return israel_hayom_cartoon_fallback(direct)
        raise
    p=CartoonPage();p.feed(raw)
    rows=[];now=time.time()
    def add(title,link,stamp,im):
        if not stamp or stamp>now or not im:return
        im=safe(urljoin(link,im))
        if not im or not same_site(link,direct):return
        row=flash_item(n,title or 'קריקטורה',link,stamp);row['image']=im;rows.append(row)
    for im,title in p.images:
        m=re.search(r'(\d{1,2})[./-](\d{1,2})[./-](\d{4})',title)
        if m:
            try:
                day,month,year=map(int,m.groups())
                add(title,direct,datetime(year,month,day,tzinfo=ZoneInfo('Asia/Jerusalem')).timestamp(),im)
            except ValueError:pass
    ld=PublicPage();ld.feed(raw)
    for script in ld.scripts:
        try:
            for x in walk(json.loads(script)):
                title=x.get('headline') or x.get('name') or ''
                if not isinstance(title,str) or not re.search(r'קריקטור|cartoon',title,re.I):continue
                link=x.get('url') or x.get('mainEntityOfPage') or direct
                if isinstance(link,dict):link=link.get('@id',direct)
                if not isinstance(link,str):continue
                im=x.get('image') or x.get('contentUrl') or ''
                if isinstance(im,list):im=im[0] if im else ''
                if isinstance(im,dict):im=im.get('url') or im.get('contentUrl') or ''
                stamp=date(x.get('datePublished') or x.get('uploadDate') or '')
                if isinstance(im,str):add(title,urljoin(direct,link),stamp,im)
        except Exception:pass
    try:
        for x in linked_articles(n,direct,True):
            add(x['title'],x['url'],x['date'],x.get('image'))
    except Exception:pass
    # A dynamic empty gallery is not evidence of a current image.
    if not rows and n=='ישראל היום':return israel_hayom_cartoon_fallback(direct)
    if not rows:raise ValueError('No dated cartoon image exposed by dedicated publisher page; dynamic endpoint may be required')
    return [max(rows,key=lambda x:x['date'])],'latest dated image from dedicated cartoon section'

def main():
    tasks={}
    for cat,ss in SOURCES.items():
        for n,d,q in ss:tasks[cat+'|'+n]=lambda n=n,d=d,q=q,cat=cat:category(n,d,q,cat)
    tasks.update({'metrics|fx':fx,'metrics|prime':prime,'metrics|index':index,'metrics|ta35':lambda:index('TA35.TA'),'metrics|inflation':inflation,'audio|גל״צ':audio})
    def run(pair):
        k,f=pair
        try:
            value=f()
            count=len(value[0]) if isinstance(value,tuple) and isinstance(value[0],list) else None
            return k,dict(value=value,ok=True,updated=time.time(),count=count,method=value[1] if count is not None else None)
        except Exception as e:return k,dict(value=None,ok=False,updated=None,error=str(e)[:160])
    with ThreadPoolExecutor(max_workers=12) as pool: print(json.dumps(dict(pool.map(run,tasks.items())),ensure_ascii=False))
if __name__=='__main__': main()
,context)
            if not m:continue
            h,minute=int(m.group(1)),int(m.group(2));title=text.strip(' ·|-')
        else:
            h,minute=int(m.group(1)),int(m.group(2));title=(text[:m.start()]+' '+text[m.end():]).strip(' ·|-')
        if len(title)<10 or title.startswith('שידור ישיר'):continue
        try:d=now.replace(hour=h,minute=minute,second=0,microsecond=0)
        except ValueError:continue
        dates=list(re.finditer(r'(?<!\d)(\d{1,2})[./](\d{1,2})[./](\d{4})(?!\d)',context))
        if dates:
            day,month,year=map(int,dates[-1].groups())
            try:d=d.replace(day=day,month=month,year=year)
            except ValueError:continue
        elif d>now+timedelta(minutes=5):d-=timedelta(days=1)
        link=urljoin(u,href)
        if not same_site(link,u):continue
        out.append(flash_item('כאן 11',title,link,d.timestamp()))
    if not out:raise ValueError('Kan direct endpoint: no dated headline links')
    return out,'Kan official WhatsHappening endpoint'
def kan_structured_flashes(u):
    # The official page and its fragment can contain JSON, HTML, or dated live-blog records.
    out=[];now=time.time()
    for endpoint in (u,'https://www.kan.org.il/umbraco/surface/WhatsHappeningSurface/GetNews'):
        try:
            raw=decode_page(fetch(endpoint))
            objects=[]
            try:objects.append(json.loads(raw))
            except ValueError:pass
            for v in re.findall(r'<script\b[^>]*type=["\']application/(?:ld\+)?json["\'][^>]*>(.*?)</script>',raw,re.I|re.S):
                try:objects.append(json.loads(v))
                except ValueError:pass
            for obj in objects:
                for item in walk(obj):
                    title=item.get('headline') or item.get('title') or item.get('name') or item.get('text')
                    stamp=item.get('datePublished') or item.get('publishedAt') or item.get('publishDate') or item.get('dateModified')
                    link=item.get('url') or item.get('link') or item.get('href') or item.get('mainEntityOfPage')
                    if isinstance(link,dict):link=link.get('@id')
                    if not isinstance(title,str) or not isinstance(stamp,str) or not isinstance(link,str):continue
                    link=urljoin(u,link);ts=date(stamp)
                    if not same_site(link,u) or not ts or not 0<=now-ts<=43200 or len(clean(title))<10:continue
                    out.append(flash_item('כאן 11',clean(title),link,ts))
        except Exception:pass
    if not out:raise ValueError('Kan structured flash data unavailable')
    return out,'Kan official structured flash data'

def kan_flash(u):
    errors=[]; now=time.time()
    for fn in (kan_direct,kan_flash_legacy,kan_page_flashes,kan_structured_flashes):
        try:
            rows,method=fn(u)
            recent=[x for x in rows if x.get('date') and 0<=now-x['date']<=43200]
            if recent:return recent,method
            errors.append(method+': no items within 12 hours')
        except Exception as e:errors.append(str(e))
    raise ValueError('Kan: '+'; '.join(errors))
def kan_page_flashes(u):
    # Parse dated flash links on the official page itself, not general news.
    page=decode_page(fetch(u));p=KanDirectParser();p.feed(page)
    now=datetime.now(ZoneInfo('Asia/Jerusalem'));out=[]
    for href,text,context in p.rows:
        link=urljoin(u,href)
        if not same_site(link,u) or not re.search(r'/liveid-|/newsflash/|/content/kan-news/',link,re.I) or link.rstrip('/')==u.rstrip('/'):continue
        m=re.search(r'(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)',text)
        if not m:continue
        title=(text[:m.start()]+' '+text[m.end():]).strip(' ·|-')
        if len(title)<10:continue
        stamp=now.replace(hour=int(m[1]),minute=int(m[2]),second=0,microsecond=0)
        if stamp>now:stamp-=timedelta(days=1)
        out.append(flash_item('כאן 11',title,link,stamp.timestamp()))
    if not out:raise ValueError('Kan public flash page: no timestamped links')
    return out,'Kan public newsflash page'
def kan_flash_legacy(u):
    page=decode_page(fetch(u))
    m=re.search(r'data-page-id\s*=\s*["\']([^"\']+)["\']',page)
    if not m:raise ValueError('Kan newsflash page ID missing')
    endpoint='https://www.kan.org.il/umbraco/surface/NewsFlashSurface/GetNews?'+urlencode({'timeZone':'Asia/Jerusalem','currentPageId':m.group(1)})
    req=Request(endpoint,headers={'User-Agent':'Mozilla/5.0','Accept':'text/html,application/json,*/*','Referer':u,'X-Requested-With':'XMLHttpRequest'})
    with urlopen(req,timeout=15) as r: body=decode_page(r.read(5_000_000))
    try:
        obj=json.loads(body)
        if isinstance(obj,str):body=obj
        elif isinstance(obj,dict):body=next((v for v in obj.values() if isinstance(v,str) and 'f-news__item' in v),body)
    except ValueError:pass
    now=datetime.now(ZoneInfo('Asia/Jerusalem'));out=[]
    blocks=re.split(r'<[a-z][^>]*class=["\'][^"\']*\bf-news__item\b[^"\']*["\'][^>]*>',body,flags=re.I)
    for block in blocks[1:]:
        text=clean(block)
        m=re.search(r'\b(\d{1,2}):(\d{2})\b',text)
        if not m:continue
        h,minute=map(int,m.groups())
        try:d=now.replace(hour=h,minute=minute,second=0,microsecond=0)
        except ValueError:continue
        dm=re.search(r'(\d{1,2})[./](\d{1,2})(?:[./](\d{4}))?',text)
        if dm:
            try:d=d.replace(day=int(dm.group(1)),month=int(dm.group(2)),year=int(dm.group(3) or now.year))
            except ValueError:continue
        elif 'אתמול' in text or d>now:d-=timedelta(days=1)
        titles=re.findall(r'<h[1-6]\b[^>]*>(.*?)</h[1-6]>',block,re.I|re.S)
        if not titles:titles=re.findall(r'<(?:div|span|p)\b[^>]*class=["\'][^"\']*(?:headline|title)[^"\']*["\'][^>]*>(.*?)</(?:div|span|p)>',block,re.I|re.S)
        title=next((clean(t) for t in titles if len(clean(t))>10),'')
        if not title:
            candidates=re.findall(r'<(?:div|span|p)\b[^>]*class=["\'][^"\']*(?:f-news__text|f-news__content|f-news__desc)[^"\']*["\'][^>]*>(.*?)</(?:div|span|p)>',block,re.I|re.S)
            title=next((clean(t) for t in candidates if len(clean(t))>10),'')
        if not title:continue
        href=re.search(r'<a\b[^>]*href=["\']([^"\']+)["\']',block,re.I)
        link=safe(urljoin(u,html.unescape(href.group(1)))) if href else u
        out.append(flash_item('כאן 11',title,link or u,d.timestamp()))
    if not out:raise ValueError('Kan endpoint returned no recognizable dated headlines; inspect actual response selectors')
    return out,'Kan newsflash endpoint'
def n12_flash(u):
    # Only explicit chat data, never general news articles or unofficial channels.
    page=decode_page(fetch(u));out=[]
    for raw in re.findall(r'<script\b[^>]*type=["\']application/(?:ld\+)?json["\'][^>]*>(.*?)</script>',page,re.I|re.S):
        try:obj=json.loads(raw)
        except ValueError:continue
        for item in walk(obj):
            for k,v in item.items():
                if not re.search(r'reporters.?chat|reporter.?updates|chat.?messages',k,re.I):continue
                for msg in walk(v):
                    title=msg.get('text') or msg.get('message') or msg.get('content')
                    stamp=msg.get('datePublished') or msg.get('publishedAt') or msg.get('createdAt')
                    if not isinstance(title,str) or not isinstance(stamp,str):continue
                    ts=date(stamp)
                    if ts and len(clean(title))>10:out.append(flash_item('N12',clean(title),u,ts))
    if not out:raise ValueError('N12 reporters chat not exposed in public HTML; dynamic endpoint needed')
    return out,'N12 explicit embedded chat data'
def n12_daily(u):
    # Discover article URLs on the requested page, then use each article's own published metadata.
    page=decode_page(fetch(u))
    links=[]
    for href in re.findall(r'<a\b[^>]*href=["\']([^"\']+)["\']',page,re.I):
        link=urljoin(u,html.unescape(href)).split('?')[0].split('#')[0]
        if same_site(link,u) and re.search(r'/Article-[\w-]+\.htm',link,re.I) and link not in links:links.append(link)
    def article_link(link):
        try:
            p=CartoonPage();p.feed(decode_page(fetch(link)))
            m=p.meta
            stamp=date(m.get('article:published_time') or m.get('datePublished') or '')
            title=clean(m.get('og:title') or '')
            if not stamp or not title:
                obj=PublicPage();obj.feed(decode_page(fetch(link)))
                for raw in obj.scripts:
                    try:
                        for x in walk(json.loads(raw)):
                            if x.get('headline') and x.get('datePublished'):
                                stamp=date(x['datePublished']);title=clean(x['headline']);break
                    except Exception:pass
                    if stamp and title:break
            if stamp and title:
                row=flash_item('N12',title,link,stamp)
                row['summary']=clean(m.get('og:description') or m.get('description') or '')[:240]
                return row
        except Exception:pass
    with ThreadPoolExecutor(max_workers=5) as pool:
        rows=[x for x in pool.map(article_link,links[:24]) if x]
    if rows:return rows,'N12 daily page article metadata'
    return source('N12',u,'')
def linked_articles(n,u,cartoon=False):
    p=CartoonPage();p.feed(decode_page(fetch(u)))
    links=[]
    for href in p.links:
        link=urljoin(u,href).split('#')[0]
        if not same_site(link,u) or link==u or link in links:continue
        if re.search(r'/article/|/Article-|/ty-article|[?&]did=|/Article/|/news/[^/]+/[^/]+|/opinions/[^/]+|/caricatur',link,re.I) or (n=='גיקטיים' and re.fullmatch(r'/[a-z0-9]+(?:-[a-z0-9]+){2,}/?',urlparse(link).path,re.I)):links.append(link)
    def one(link):
        try:
            raw=decode_page(fetch(link));p=CartoonPage();p.feed(raw);m=p.meta
            title=clean(m.get('og:title') or '')
            stamp=date(m.get('article:published_time') or m.get('datePublished') or '')
            im=m.get('og:image','')
            summary=clean(m.get('og:description') or m.get('description') or '')[:240]
            ld=PublicPage();ld.feed(raw)
            for script in ld.scripts:
                try:
                    for x in walk(json.loads(script)):
                        if not x.get('headline') or not x.get('datePublished'):continue
                        title=clean(x['headline']);stamp=date(x['datePublished'])
                        summary=clean(x.get('alternativeHeadline') or x.get('description') or summary)[:240]
                        break
                except Exception:pass
            if not title or not stamp:return None
            if cartoon and not re.search(r'קריקטור|cartoon',title,re.I):return None
            if cartoon and p.images:im=p.images[0][0]
            row=flash_item(n,title,link,stamp);row.update(summary=summary,image=safe(urljoin(link,im)) if im else '')
            return row
        except Exception:return None
    with ThreadPoolExecutor(max_workers=4) as pool:rows=[x for x in pool.map(one,links[:30]) if x]
    if not rows:raise ValueError('No dated public article metadata from '+u)
    return rows
# Keep economy focused on banking, finance and material economic developments.
ECONOMY_TITLE=re.compile(r'בנק(?:ים|אות|אי|אית| ישראל| הפועלים| לאומי| דיסקונט| מזרחי| ירושלים)?|אשראי|משכנת|פיקדו(?:ן|נות)|ריבית|אינפלציה|מדד המחירים|יוקר המחיה|שוק ההון|בורס[הת]|וול סטריט|נאסד[״"׳\']?ק|דאו ג׳ונס|מני(?:ה|ות)|אג[״"׳\']?ח|איגרות חוב|תשוא[הת]|קרן (?:נאמנות|סל|השקעות|גידור)|קרנות (?:נאמנות|סל|השקעה|גידור|השתלמות)|קופות? גמל|פנסי[הת]|פינטק|סליקה|כרטיסי אשראי|ישראכרט|מימון|הלווא|מט[״"׳\']?ח|שער (?:הדולר|האירו|החליפין)|הדולר|השקל|האירו|תקציב|גירעון|מיסוי|מס הכנסה|מע[״"׳\']?מ|מכס(?:ים)?|תוצר|צמיחה כלכלית|מיתון|כלכל[הת]|מקרו|מאקרו|שוק העבודה|אבטלה|שכר מינימום|הנפק[הת]|דוחות כספיים|רווח נקי|רווחיות|רווחי |הכנסות החברה|מיזוג|רכישת חברה|חדלות פירעון|פשיטת רגל|מחירי (?:דיור|דירות|הנפט|הגז|החשמל|המזון)|שוק הדיור|נדל[״"׳\']?ן|ביטוח|הפרטה|רגולציה פיננסית|רשות ניירות ערך|מוסדיים|השקע(?:ה|ות)|תחרות במשק|פריון|הוצאות הממשלה|הוצאות המדינה|יצוא|ייצוא|יבוא|ייבוא|סחר (?:עולמי|בינלאומי)|מחיר הנפט|משק האנרגיה',re.I)
ECONOMY_CORE=re.compile(r'בנק(?:ים|אות|אי|אית| ישראל)?|אשראי|משכנת|פיקדו(?:ן|נות)|ריבית|אינפלציה|מדד המחירים|שוק ההון|בורס[הת]|וול סטריט|נאסד[״"׳\']?ק|מני(?:ה|ות)|אג[״"׳\']?ח|איגרות חוב|תשוא[הת]|קופות? גמל|פנסי[הת]|הלווא|הנפק[הת]|דוחות כספיים|גירעון|תוצר|מיתון|רווח נקי|מיסוי|שוק העבודה|אבטלה|שער החליפין|רשות ניירות ערך|תקציב המדינה|יוקר המחיה|פינטק|סליקה|ישראכרט',re.I)
ECONOMY_SECTION=re.compile(r'/(?:markets?|capitalmarket|capital_market|capital-market|wallstreet|banking|banks|finance|economy|economics|money|financial|stocks|stockmarket|macro|pension|investments?|insurance|capital|realestate|real_estate|real-estate|consumerism)(?:/|[?])',re.I)
ECONOMY_NOISE=re.compile(r'/(?:sports?|health|culture|celebs|entertainment|food|recipes|travel|fashion|lifestyle|opinion|magazine)(?:/|[?])',re.I)
def economy_relevant(x):
    title=x.get('title','')
    summary=x.get('summary','')
    link=x.get('url','')
    if ECONOMY_NOISE.search(link) and not ECONOMY_CORE.search(title):return False
    if ECONOMY_TITLE.search(title):return True
    if ECONOMY_SECTION.search(link) and ECONOMY_CORE.search(summary):return True
    # A generic article mentioning money once is not enough.
    return len(set(m.group(0) for m in ECONOMY_CORE.finditer(summary)))>=2

def bizportal_telegram():
    # Publisher's own publicly accessible Telegram channel, not a news aggregator.
    endpoint='https://t.me/s/Bizportal_il'
    class Posts(HTMLParser):
        def __init__(self):
            super().__init__();self.posts=[];self.post=None;self.stack=[];self.capture=[]
        def handle_starttag(self,tag,attrs):
            a=dict(attrs);cls=a.get('class','').split()
            if 'tgme_widget_message' in cls:
                if self.post:self.posts.append(self.post)
                self.post={'date':None,'links':[],'title':[],'text':[],'desc':[]}
                self.stack=[];self.capture=[]
            if not self.post:return
            if tag=='time' and a.get('datetime'):self.post['date']=date(a['datetime'])
            if tag=='a':
                link=a.get('href','')
                if same_site(link,'https://www.bizportal.co.il/') and re.search(r'/news/article/\d+',link,re.I):self.post['links'].append(link)
            if tag in ('br','img','input','meta','link','hr','source','wbr'):return
            kind=next((k for c,k in [('link_preview_title','title'),('link_preview_description','desc'),('tgme_widget_message_text','text')] if c in cls),None)
            self.stack.append((tag,kind))
        def handle_endtag(self,tag):
            for i in range(len(self.stack)-1,-1,-1):
                if self.stack[i][0]==tag:self.stack=self.stack[:i];break
        def handle_data(self,d):
            if self.post:
                kind=next((k for _,k in reversed(self.stack) if k),None)
                if kind:self.post[kind].append(d)
    rows={};url=endpoint
    for _ in range(3):
        raw=decode_page(fetch(url));p=Posts();p.feed(raw)
        if p.post:p.posts.append(p.post)
        for post in p.posts:
            if not post['date'] or not post['links']:continue
            body=clean(' '.join(post['text']))
            body=re.sub(r'https?://\S+','',body).strip()
            title=clean(' '.join(post['title']))
            if not title or title.lower()=='bizportal':title=body[:180].strip()
            if not title:continue
            link=post['links'][0].split('?')[0]
            if link in rows:continue
            row=flash_item('ביזפורטל',title,link,post['date'])
            row['summary']=clean(' '.join(post['desc']))[:240] or (body[:240] if body!=title else '')
            row['date_kind']='telegram';rows[link]=row
        ids=[int(x) for x in re.findall(r'data-post=["\']Bizportal_il/(\d+)["\']',raw,re.I)]
        if not ids or len(rows)>=40:break
        url=endpoint+'?before='+str(min(ids))
    if not rows:raise ValueError('Publisher Telegram: no dated Bizportal article links')
    return sorted(rows.values(),key=lambda x:x['date'],reverse=True),'Bizportal official Telegram (post date)'

def bizportal_source():
    # Public publisher category pages; no third-party news aggregation.
    endpoints=['https://www.bizportal.co.il/capitalmarket/','https://www.bizportal.co.il/todays_headlines','https://www.bizportal.co.il/']
    rows={};errors=[]
    for endpoint in endpoints:
        try:
            found,method=source('ביזפורטל',endpoint,'')
            for x in found:
                if x.get('date') and same_site(x['url'],endpoint):rows[x['url']]=x
        except Exception as e:errors.append(str(e))
    if rows:return sorted(rows.values(),key=lambda x:x['date'],reverse=True),'Bizportal public category pages'
    try:return bizportal_telegram()
    except Exception as e:raise ValueError('Bizportal public pages: '+'; '.join(errors)+'; Telegram: '+str(e))

FINTECH_RE=re.compile(r'פינטק|fintech|בנקאות דיגיטלית|בנק דיגיטלי|בנקאות פתוחה|open banking|ארנק דיגיטלי|תשלומים|סליקה|כרטיסי אשראי|חברות אשראי|ישראכרט|פייבוקס|paybox|bit\b|תשתית פיננסית|רגולציה פיננסית|הונאות פיננסיות|בינה מלאכותית|סייבר|הייטק|היי[ -]טק|סטארט[ -]?אפ|חברות הזנק|ענן|מערכות מידע|טרנספורמציה דיגיטלית|אוטומציה|פיתוח תוכנה|קוד פתוח|שבבים|גיוס הון|אקזיט|טכנולוגי[הת]|טכנולוגיות|למידת מכונה|generative ai|artificial intelligence|machine learning|cybersecurity|software|startup|openai|anthropic|chatgpt|copilot|claude|gemini|data center|מרכזי נתונים',re.I)
FINTECH_NOISE=re.compile(r'/(?:sports?|health|culture|celebs|entertainment|food|recipes|travel|fashion|lifestyle)(?:/|[?])',re.I)
def fintech_relevant(x):
    title=x.get('title','');summary=x.get('summary','');link=x.get('url','')
    if FINTECH_NOISE.search(link):return False
    if FINTECH_RE.search(title):return True
    return len(set(m.group(0).lower() for m in FINTECH_RE.finditer(summary)))>=2
def fintech_source(n,u,q):
    # Merge publisher-owned feeds and relevant sections, preserving dates and links.
    candidates={
        'אנשים ומחשבים':['https://www.pc.co.il/feed/','https://www.pc.co.il/'],
        'כלכליסט':['https://www.calcalist.co.il/calcalistech','https://www.calcalist.co.il/GeneralRSS/0,16335,L-8,00.xml'],
        'גלובס':['https://www.globes.co.il/news/פינטק.tag','https://www.globes.co.il/webservice/rss/rssfeeder.asmx/FeederNode?iID=585','https://www.globes.co.il/webservice/rss/rssfeeder.asmx/FeederNode?iID=2'],
        'גיקטיים':['https://www.geektime.co.il/feed/','https://www.geektime.co.il/']
    }.get(n,[u])
    rows={};errors=[]
    for endpoint in candidates:
        try:
            if 'rss' in endpoint.lower() or endpoint.endswith('/feed/'):
                found=feed(endpoint,n)
            else:
                # Prefer section links over generic feed shortcuts.
                found=linked_articles(n,endpoint)
            for x in found:
                if x.get('date') and 0<=time.time()-x['date']<=604800 and same_site(x['url'],u) and fintech_relevant(x):
                    rows[x['url'].split('#')[0]]=x
        except Exception as e:errors.append(str(e))
    if rows:return sorted(rows.values(),key=lambda x:x['date'],reverse=True),'publisher fintech/technology feeds and sections'
    # Use existing source discovery only if targeted sources supplied no matching items.
    try:return source(n,u,q)
    except Exception as e:raise ValueError('Fintech source: '+'; '.join(errors+[str(e)]))

TECH_RE=re.compile(r'בינה מלאכותית|מודל שפה|סוכן חכם|סוכני AI|צ[׳\']אטבוט|סייבר|טכנולוגי[הת]|טכנולוגיות|מחשב|מעבד|שבב|סמארטפון|אפליקצי|מערכת הפעלה|תוכנה|חומרה|מיקרוסופט|גוגל|אפל\b|אנבידיה|אינטל|רובוט|אוטומציה|ענן|שרתים|קוד פתוח|AI\b|artificial intelligence|machine learning|LLM\b|generative|chatbot|OpenAI|Anthropic|ChatGPT|Claude|Gemini|Copilot|Nvidia|AMD\b|Intel\b|Apple\b|Google\b|Microsoft\b|Android|iOS\b|macOS|Windows|software|hardware|chip|processor|smartphone|laptop|robot|cybersecurity|app\b|browser|cloud|data cent[er]+|automation|open source|tech(?:nology)?\b',re.I)
TECH_AI=re.compile(r'בינה מלאכותית|מודל שפה|למידת מכונה|סוכני AI|AI\b|artificial intelligence|machine learning|LLM\b|generative|chatbot|OpenAI|Anthropic|ChatGPT|Claude|Gemini|Copilot',re.I)
def tech_relevant(x):
    if FINTECH_NOISE.search(x.get('url','')):return False
    text=x.get('title','')+' '+x.get('summary','')
    return bool(TECH_RE.search(text))
def tech_source(n,u,q):
    endpoints=[u]
    if n=='TechCrunch':endpoints.insert(0,'https://techcrunch.com/category/artificial-intelligence/feed/')
    if n=='The Verge':endpoints.insert(0,'https://www.theverge.com/rss/ai-artificial-intelligence/index.xml')
    rows={};errors=[]
    for endpoint in endpoints:
        try:
            for x in feed(endpoint,n):
                if x.get('date') and same_site(x['url'],u) and tech_relevant(x):rows[x['url'].split('#')[0]]=x
        except Exception as e:errors.append(str(e))
    if rows:return sorted(rows.values(),key=lambda x:x['date'],reverse=True),'publisher technology and AI RSS'
    # Discover feeds or article metadata on the publisher homepage.
    try:return source(n,'https://'+urlparse(u).netloc+'/',q)
    except Exception as e:raise ValueError('Tech source: '+'; '.join(errors+[str(e)]))

class DealPosts(HTMLParser):
    def __init__(self,channel):
        super().__init__();self.channel=channel.lower();self.posts=[];self.post=None;self.stack=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);cls=a.get('class','').split()
        if 'tgme_widget_message' in cls:
            if self.post:self.posts.append(self.post)
            pid=a.get('data-post','')
            self.post={'id':pid,'date':None,'text':[],'title':[],'links':[]};self.stack=[]
        if not self.post:return
        if tag=='time' and a.get('datetime'):self.post['date']=date(a['datetime'])
        if tag=='a' and a.get('href'):self.post['links'].append(a['href'])
        if tag=='br':
            if any(k=='text' for _,k in self.stack):self.post['text'].append('\n')
            return
        if tag in ('img','input','meta','link','hr','source','wbr'):return
        kind='text' if 'tgme_widget_message_text' in cls else 'title' if 'link_preview_title' in cls else None
        self.stack.append((tag,kind))
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:self.stack=self.stack[:i];break
    def handle_data(self,d):
        if self.post:
            kind=next((k for _,k in reversed(self.stack) if k),None)
            if kind:self.post[kind].append(d)
DEAL_RE=re.compile(r'מבצע|הנח[הת]|הטב[הת]|קופון|מחיר|דיל|סייל|משלוח חינם|כפל|₪|ש[״"׳\']?ח|[$€£]\s*\d|\d\s*[%$€£]|coupon|discount|deal|sale',re.I)
def telegram_deals(n,channel,bee=False):
    endpoint='https://t.me/s/'+channel;rows={};before=None;now=time.time()
    for _ in range(4):
        raw=decode_page(fetch(endpoint+('?before='+str(before) if before else '')))
        p=DealPosts(channel);p.feed(raw)
        if p.post:p.posts.append(p.post)
        ids=[]
        for post in p.posts:
            pid=post['id'];stamp=post['date']
            if not re.fullmatch(re.escape(channel)+r'/\d+',pid,re.I):continue
            ids.append(int(pid.rsplit('/',1)[1]))
            if not stamp or not 0<=now-stamp:continue
            body=html.unescape(''.join(post['text'])).strip()
            body=re.sub(r'https?://\S+','',body).strip()
            body=re.sub(r'\n{2,}','\n',body)
            if not body or not DEAL_RE.search(body):continue
            lines=[x.strip() for x in body.splitlines() if x.strip()]
            title=lines[0][:180]
            if len(title)<12 and len(lines)>1:title=(title+' '+lines[1])[:180]
            link='https://t.me/'+pid
            if bee:
                direct=next((x for x in post['links'] if same_site(x,'https://bee.deals/') and urlparse(x).path not in ('','/')),None)
                if not direct:continue
                link=direct
            row=flash_item(n,title,link,stamp)
            row['summary']=body[:500]
            row['date_kind']='telegram'
            rows[link]=row
        if not ids or len(rows)>=40 or min(ids)==before:break
        before=min(ids)
    if not rows:raise ValueError('No recent public deal posts found: '+channel)
    return sorted(rows.values(),key=lambda x:x['date'],reverse=True),'public publisher Telegram posts'
def deals_source(n,u,q):
    if n=='Bee.Deals':
        try:
            rows,method=source(n,u,q)
            valid=[x for x in rows if x.get('date') and DEAL_RE.search(x['title']+' '+x.get('summary','')) and 0<=time.time()-x['date']]
            if len(valid)>=4:return valid,method
        except Exception:pass
        return telegram_deals(n,'BeeDealsLive',True)
    return telegram_deals(n,{'KSP':'KSPcoil','I Need It':'ineeditil','AliBuy':'AliBuy4'}[n])

def category(n,u,q,cat):
    if cat=='news' and n=='רוטר':rows,method=rotter_flash(u)
    elif cat=='news' and n=='כאן 11':rows,method=kan_flash(u)
    elif cat=='news' and n=='N12':rows,method=n12_daily(u)
    elif cat=='deals':rows,method=deals_source(n,u,q)
    elif cat=='tech':rows,method=tech_source(n,u,q)
    elif cat=='fintech':rows,method=fintech_source(n,u,q)
    elif n=='ביזפורטל' and cat=='economy':rows,method=bizportal_source()
    elif cat=='cartoons':rows,method=cartoons(n,u,q)
    else:rows,method=source(n,u,q)
    now=time.time()
    out=[]
    for x in rows:
        if not x['date'] or x['date']>now or (cat not in ('deals','cartoons') and now-x['date']>AGES[cat]*3600):continue
        t=x['title']+' '+x.get('summary','')
        if re.search(r'תוכן ממומן|בשיתוף|תוכן שיווקי|פרסומת|sponsored',t,re.I):continue
        if cat=='economy' and not economy_relevant(x):continue
        if cat=='tech' and not tech_relevant(x):continue
        if cat=='fintech' and not fintech_relevant(x):continue
        if cat=='deals' and not DEAL_RE.search(t):continue
        if cat=='cartoons' and not x.get('image'):continue
        out.append(x)
    return sorted(out,key=lambda x:x['date'],reverse=True)[:40 if cat!='news' else 20],method
def fx(): return js('https://www.boi.org.il/PublicApi/GetExchangeRates')['exchangeRates']
def prime(): return float(js('https://www.boi.org.il/PublicApi/GetInterest')['currentInterest'])+1.5
def inflation():
    page=clean(decode_page(fetch('https://www.boi.org.il/')))
    m=re.search(r'אינפלציה\s*([−-]?\d+(?:[.,]\d+)?)\s*%\s*ב\s*[-־]?\s*12\s*החודשים\s*האחרונים',page)
    if not m:raise ValueError('Bank of Israel annual inflation headline unavailable')
    return {'value':float(m.group(1).replace('−','-').replace(',','.')),'date':None,'change':None}
def index(symbol='%5ETA125.TA'):
    a=js('https://query1.finance.yahoo.com/v8/finance/chart/'+symbol+'?interval=1d&range=10d')['chart']['result'][0]
    v=[(t,x) for t,x in zip(a['timestamp'],a['indicators']['quote'][0]['close']) if x is not None]
    return {'value':v[-1][1],'change':(v[-1][1]/v[-2][1]-1)*100,'date':v[-1][0]}
def audio():
    israel=ZoneInfo('Asia/Jerusalem')
    now=datetime.now(israel)
    target=now.replace(minute=0,second=0,microsecond=0)
    candidates=['https://omny.fm/shows/newsbulletin/playlists/podcast.rss','https://omny.fm/shows/newsbulletin/playlists/podcast/rss']
    for u in candidates:
        try:
            rows=feed(u,'גל״צ')
            editions=[]
            for x in rows:
                m=re.search(r'(\d{1,2}):00',x['title'])
                if not m or not x['audio'] or not x['date']: continue
                published=datetime.fromtimestamp(x['date'],israel)
                hour=int(m.group(1))
                if hour>23: continue
                edition=published.replace(hour=hour,minute=0,second=0,microsecond=0)
                if edition>published+timedelta(minutes=5): edition-=timedelta(days=1)
                if edition<=target and target-edition<=timedelta(hours=3):
                    editions.append(dict(x,edition=edition.timestamp()))
            if editions:return max(editions,key=lambda x:x['edition'])
        except Exception: pass
    raise ValueError('No recent playable hourly bulletin')
class CartoonPage(HTMLParser):
    def __init__(self):
        super().__init__(); self.images=[]; self.meta={}; self.links=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='meta':
            self.meta[a.get('property') or a.get('name') or '']=a.get('content','')
        if tag=='img':
            alt=a.get('alt','')
            if 'קריקטור' in alt or 'cartoon' in alt.lower():
                self.images.append((a.get('data-src') or a.get('src') or '',alt))
        if tag=='a' and a.get('href'): self.links.append(a['href'])
def xkcd_cartoon():
    x=js('https://xkcd.com/info.0.json')
    stamp=datetime(int(x['year']),int(x['month']),int(x['day']),tzinfo=timezone.utc).timestamp()
    row=flash_item('xkcd',x['title'],'https://xkcd.com/'+str(int(x['num']))+'/',stamp)
    row['image']=safe(x['img'])
    if not row['image']:raise ValueError('xkcd image missing')
    return [row],'xkcd official JSON API'
class ComicImages(HTMLParser):
    def __init__(self):
        super().__init__();self.images=[]
    def handle_starttag(self,tag,attrs):
        if tag!='img':return
        a=dict(attrs);src=a.get('data-src') or a.get('src') or ''
        if src and not re.search(r'avatar|logo|icon|pixel|badge|subscribe',src,re.I):
            self.images.append(src)
def work_chronicles():
    endpoint='https://www.workchronicles.com/feed'
    root=ET.fromstring(fetch(endpoint));rows=[]
    for e in root.iter():
        if e.tag.split('}')[-1]!='item':continue
        def get(k):return next((x.text or '' for x in e if x.tag.split('}')[-1]==k),'')
        title=clean(get('title'));link=get('link');stamp=date(get('pubDate'))
        if not re.search(r'\bcomic\b',title,re.I) or not stamp or not same_site(link,endpoint):continue
        p=ComicImages();p.feed(get('encoded') or get('description'))
        im=next((safe(urljoin(link,x)) for x in p.images if safe(urljoin(link,x))), '')
        if not im:
            try:
                page=CartoonPage();page.feed(decode_page(fetch(link)));im=safe(page.meta.get('og:image',''))
            except Exception:pass
        if im:
            row=flash_item('Work Chronicles',title,link,stamp);row['image']=im;rows.append(row)
    if not rows:raise ValueError('Work Chronicles: no dated public comic image in RSS')
    return [max(rows,key=lambda x:x['date'])],'Work Chronicles public comic RSS'
def israel_hayom_cartoon_fallback(direct):
    # Publisher uses /caricature/DD-MM-YYYY for individual daily cartoons.
    # Probe recent dates in descending batches; validate the actual article
    # title and date, since missing pages may redirect to a generic gallery.
    today=datetime.now(ZoneInfo('Asia/Jerusalem')).date()
    def dated_page(day):
        link='https://www.israelhayom.co.il/caricature/'+day.strftime('%d-%m-%Y')
        try:
            raw=decode_page(fetch(link))
            p=CartoonPage();p.feed(raw)
            title=clean(p.meta.get('og:title') or '')
            if not title:
                m=re.search(r'<title\b[^>]*>(.*?)</title>',raw,re.I|re.S)
                title=clean(m.group(1)) if m else ''
            if not re.search(r'קריקטור',title):return None
            dates=re.findall(r'(?<!\d)(\d{1,2})[./-](\d{1,2})[./-](\d{4})(?!\d)',title)
            valid=False
            for d,m,y in dates:
                try:valid=valid or datetime(int(y),int(m),int(d)).date()==day
                except ValueError:pass
            if not valid:return None
            im=next((safe(urljoin(link,x)) for x,alt in p.images if x and not re.search(r'logo|placeholder|avatar',x,re.I)), '')
            if not im:im=safe(urljoin(link,p.meta.get('og:image',''))) if p.meta.get('og:image') else ''
            if not im or re.search(r'logo|placeholder|avatar|default[-_]?image',im,re.I):return None
            stamp=datetime(day.year,day.month,day.day,tzinfo=ZoneInfo('Asia/Jerusalem')).timestamp()
            row=flash_item('ישראל היום',title,link,stamp);row['image']=im
            return row
        except Exception:return None
    for offset in range(0,14,4):
        days=[today-timedelta(days=i) for i in range(offset,min(offset+4,14))]
        with ThreadPoolExecutor(max_workers=4) as pool:
            found=[x for x in pool.map(dated_page,days) if x]
        if found:return [max(found,key=lambda x:x['date'])],'Israel Hayom dated daily cartoon pages'
    raise ValueError('Israel Hayom: no validated dated cartoon image in last 14 days')

def cartoons(n,direct,q):
    if n=='xkcd':return xkcd_cartoon()
    if n=='Work Chronicles':return work_chronicles()
    if n=='ישראל היום':return israel_hayom_cartoon_fallback(direct)
    # Only the publisher's dedicated cartoon section and explicitly identified cartoons.
    try:raw=decode_page(fetch(direct))
    except Exception:
        if n=='ישראל היום':return israel_hayom_cartoon_fallback(direct)
        raise
    p=CartoonPage();p.feed(raw)
    rows=[];now=time.time()
    def add(title,link,stamp,im):
        if not stamp or stamp>now or not im:return
        im=safe(urljoin(link,im))
        if not im or not same_site(link,direct):return
        row=flash_item(n,title or 'קריקטורה',link,stamp);row['image']=im;rows.append(row)
    for im,title in p.images:
        m=re.search(r'(\d{1,2})[./-](\d{1,2})[./-](\d{4})',title)
        if m:
            try:
                day,month,year=map(int,m.groups())
                add(title,direct,datetime(year,month,day,tzinfo=ZoneInfo('Asia/Jerusalem')).timestamp(),im)
            except ValueError:pass
    ld=PublicPage();ld.feed(raw)
    for script in ld.scripts:
        try:
            for x in walk(json.loads(script)):
                title=x.get('headline') or x.get('name') or ''
                if not isinstance(title,str) or not re.search(r'קריקטור|cartoon',title,re.I):continue
                link=x.get('url') or x.get('mainEntityOfPage') or direct
                if isinstance(link,dict):link=link.get('@id',direct)
                if not isinstance(link,str):continue
                im=x.get('image') or x.get('contentUrl') or ''
                if isinstance(im,list):im=im[0] if im else ''
                if isinstance(im,dict):im=im.get('url') or im.get('contentUrl') or ''
                stamp=date(x.get('datePublished') or x.get('uploadDate') or '')
                if isinstance(im,str):add(title,urljoin(direct,link),stamp,im)
        except Exception:pass
    try:
        for x in linked_articles(n,direct,True):
            add(x['title'],x['url'],x['date'],x.get('image'))
    except Exception:pass
    # A dynamic empty gallery is not evidence of a current image.
    if not rows and n=='ישראל היום':return israel_hayom_cartoon_fallback(direct)
    if not rows:raise ValueError('No dated cartoon image exposed by dedicated publisher page; dynamic endpoint may be required')
    return [max(rows,key=lambda x:x['date'])],'latest dated image from dedicated cartoon section'

def main():
    tasks={}
    for cat,ss in SOURCES.items():
        for n,d,q in ss:tasks[cat+'|'+n]=lambda n=n,d=d,q=q,cat=cat:category(n,d,q,cat)
    tasks.update({'metrics|fx':fx,'metrics|prime':prime,'metrics|index':index,'metrics|ta35':lambda:index('TA35.TA'),'metrics|inflation':inflation,'audio|גל״צ':audio})
    def run(pair):
        k,f=pair
        try:
            value=f()
            count=len(value[0]) if isinstance(value,tuple) and isinstance(value[0],list) else None
            return k,dict(value=value,ok=True,updated=time.time(),count=count,method=value[1] if count is not None else None)
        except Exception as e:return k,dict(value=None,ok=False,updated=None,error=str(e)[:160])
    with ThreadPoolExecutor(max_workers=12) as pool: print(json.dumps(dict(pool.map(run,tasks.items())),ensure_ascii=False))
if __name__=='__main__': main()
