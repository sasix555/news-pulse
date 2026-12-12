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
    with urlopen(Request(url,headers={'User-Agent':'NewsPulse/1.0 (personal RSS reader)','Accept':'*/*'}),timeout=12) as r: return r.read(5_000_000)
def js(url): return json.loads(fetch(url))
def google(q): return 'https://news.google.com/rss/search?'+urlencode({'q':q,'hl':'he','gl':'IL','ceid':'IL:he'})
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
    for e in root.findall('.//item')+root.findall('.//{http://www.w3.org/2005/Atom}entry'):
        def get(k):
            return next((x.text or '' for x in e if x.tag.split('}')[-1]==k),'')
        link=get('link') or next((x.get('href','') for x in e if x.tag.split('}')[-1]=='link'),'')
        media=next((x.get('url','') for x in e.iter() if x.tag.split('}')[-1] in ('thumbnail','content','enclosure') and (x.get('medium')=='image' or x.get('type','').startswith('image/') or x.tag.endswith('thumbnail'))),'')
        audio=next((x.get('url','') for x in e if x.tag.endswith('enclosure') and x.get('type','').startswith('audio/')),'')
        title=clean(get('title')); source=clean(get('source')) or name
        source_url=next((x.get('url','') for x in e if x.tag.split('}')[-1]=='source'),'')
        if title and safe(link): out.append(dict(title=title,source=source,source_url=source_url,url=link,date=date(get('pubDate') or get('published') or get('updated')),image=safe(media),audio=safe(audio),summary=clean(get('description'))[:180] if 'news.google.com' not in url else '',feed=name))
    return out[:40]
SOURCES={
'news':[('ynet','https://www.ynet.co.il/Integration/StoryRss1854.xml','site:ynet.co.il מבזקים'),('N12',None,'site:mako.co.il חדשות מבזקים'),('גל״צ',None,'site:glz.co.il חדשות'),('רוטר',None,'site:rotter.net סקופים')],
'economy':[(n,None,'site:'+d) for n,d in [('כלכליסט','calcalist.co.il'),('דה מרקר','themarker.com'),('גלובס','globes.co.il'),('הבורסה','tase.co.il'),('בנק ישראל','boi.org.il')]],
'fintech':[('ישראל',None,'פינטק OR אשראי OR תשלומים OR בנקים ישראל'),('Finextra','https://www.finextra.com/rss/headlines.aspx','site:finextra.com fintech'),('FinTech Futures',None,'site:fintechfutures.com fintech')],
'tech':[('גיקטיים','https://www.geektime.co.il/feed/','site:geektime.co.il'),('TGspot','https://www.tgspot.co.il/feed/','site:tgspot.co.il'),('TechCrunch','https://techcrunch.com/feed/','site:techcrunch.com'),('AI',None,'בינה מלאכותית OR OpenAI OR סייבר')],
'deals':[(n,None,q+' when:2d') for n,q in [
('חבר','מועדון חבר מבצע'),('HOT','מועדון הוט הטבה'),('פיס פלוס','פיס פלוס מבצע'),('ביחד בשבילך','ביחד בשבילך הטבה'),('אשמורת','אשמורת הטבה'),('HTZone','הייטקזון מבצע'),('צרכנות','(מבצע OR הנחה OR הטבה OR קופון)')]],
'cartoons':[(n,None,'site:'+d+' קריקטורה') for n,d in [('ישראל היום','israelhayom.co.il'),('הארץ','haaretz.co.il'),('מעריב','maariv.co.il'),('מקור ראשון','makorrishon.co.il')]]}
def source(n,direct,q):
    if direct:
        try:
            rows=feed(direct,n)
            if rows:return rows,'RSS'
        except Exception: pass
    return feed(google(q),n),'Google News'
# Explicit Israeli publisher allowlist, including Israeli publishers using .com.
DEAL_DOMAINS=('ynet.co.il','mako.co.il','n12.co.il','walla.co.il','calcalist.co.il','themarker.com','globes.co.il','maariv.co.il','israelhayom.co.il','haaretz.co.il','ice.co.il','poenta.co.il','consumers.org.il','htzone.co.il','hot.co.il','hvr.co.il','pais.co.il','ashmoret-itu.co.il','histadrut.org.il','ksp.co.il','ivory.co.il','zap.co.il')
def israeli_deals(n,q):
    rows=[]
    # Scope search at publisher level, then independently validate RSS source URL.
    for group in (DEAL_DOMAINS[:12],DEAL_DOMAINS[12:]):
        sites=' OR '.join('site:'+d for d in group)
        try: rows.extend(feed(google('('+q.replace(' when:2d','')+') ('+sites+') when:2d'),n))
        except Exception: pass
    out=[]; seen=set(); now=time.time()
    for x in rows:
        host=(urlparse(x.get('source_url') or x['url']).hostname or '').lower().rstrip('.')
        if not any(host==d or host.endswith('.'+d) for d in DEAL_DOMAINS): continue
        if not x['date'] or not 0<=now-x['date']<=172800: continue
        if x['url'] in seen: continue
        seen.add(x['url']); out.append(x)
    return sorted(out,key=lambda x:x['date'],reverse=True),'Israeli publishers only'
def fx(): return js('https://www.boi.org.il/PublicApi/GetExchangeRates')['exchangeRates']
def prime(): return float(js('https://www.boi.org.il/PublicApi/GetInterest')['currentInterest'])+1.5
def index():
    a=js('https://query1.finance.yahoo.com/v8/finance/chart/%5ETA125.TA?interval=1d&range=10d')['chart']['result'][0]
    v=[(t,x) for t,x in zip(a['timestamp'],a['indicators']['quote'][0]['close']) if x is not None]
    return {'change':(v[-1][1]/v[-2][1]-1)*100,'date':v[-1][0]}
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
def cartoons(n,direct,q):
    rows,_=source(n,direct,q)
    for x in rows[:8]:
        if x['image'] and 'news.google.com' not in urlparse(x['image']).netloc: continue
        x['image']=''
        # Google News links can be opaque. Do not substitute unrelated thumbnails.
        if 'news.google.com' in urlparse(x['url']).netloc: continue
        try:
            p=CartoonPage(); p.feed(fetch(x['url']).decode('utf-8','replace'))
            if p.images: x['image']=safe(urljoin(x['url'],p.images[0][0]))
        except Exception: pass
    if n=='ישראל היום':
        try:
            u='https://www.israelhayom.co.il/caricatures'
            p=CartoonPage(); p.feed(fetch(u).decode('utf-8','replace'))
            for im,title in p.images[:8]:
                image=safe(urljoin(u,im))
                m=re.search(r'(\\d{1,2})[./](\\d{1,2})[./](\\d{4})',title)
                if image and m:
                    day,month,year=map(int,m.groups())
                    stamp=datetime(year,month,day,tzinfo=timezone.utc).timestamp()
                    rows.append(dict(title=title,source=n,url=u,date=stamp,image=image,audio='',summary='',feed=n))
        except Exception: pass
    return [x for x in rows if x['image']],'public cartoon images'
def main():
    tasks={}
    for cat,ss in SOURCES.items():
        for n,d,q in ss:tasks[cat+'|'+n]=lambda n=n,d=d,q=q,cat=cat:cartoons(n,d,q) if cat=='cartoons' else israeli_deals(n,q) if cat=='deals' else source(n,d,q)
    tasks.update({'metrics|fx':fx,'metrics|prime':prime,'metrics|index':index,'audio|גל״צ':audio})
    def run(pair):
        k,f=pair
        try: return k,dict(value=f(),ok=True,updated=time.time())
        except Exception as e:return k,dict(value=None,ok=False,updated=None,error=str(e)[:160])
    with ThreadPoolExecutor(max_workers=12) as pool: print(json.dumps(dict(pool.map(run,tasks.items())),ensure_ascii=False))
if __name__=='__main__': main()
