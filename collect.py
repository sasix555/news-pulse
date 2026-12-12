import json, re, html, time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlparse
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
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
        if title and safe(link): out.append(dict(title=title,source=source,url=link,date=date(get('pubDate') or get('published') or get('updated')),image=safe(media),audio=safe(audio),summary=clean(get('description'))[:180] if 'news.google.com' not in url else '',feed=name))
    return out[:40]
SOURCES={
'news':[('ynet','https://www.ynet.co.il/Integration/StoryRss1854.xml','site:ynet.co.il מבזקים'),('N12',None,'site:mako.co.il חדשות מבזקים'),('גל״צ',None,'site:glz.co.il חדשות'),('רוטר',None,'site:rotter.net סקופים')],
'economy':[(n,None,'site:'+d) for n,d in [('כלכליסט','calcalist.co.il'),('דה מרקר','themarker.com'),('גלובס','globes.co.il'),('הבורסה','tase.co.il'),('בנק ישראל','boi.org.il')]],
'fintech':[('ישראל',None,'פינטק OR אשראי OR תשלומים OR בנקים ישראל'),('Finextra','https://www.finextra.com/rss/headlines.aspx','site:finextra.com fintech'),('FinTech Futures',None,'site:fintechfutures.com fintech')],
'tech':[('גיקטיים','https://www.geektime.co.il/feed/','site:geektime.co.il'),('TGspot','https://www.tgspot.co.il/feed/','site:tgspot.co.il'),('TechCrunch','https://techcrunch.com/feed/','site:techcrunch.com'),('AI',None,'בינה מלאכותית OR OpenAI OR סייבר')],
'deals':[(n,None,q+' when:2d') for n,q in [('חבר','מועדון חבר מבצע'),('HOT','מועדון הוט הטבה'),('פיס פלוס','פיס פלוס מבצע'),('ביחד בשבילך','ביחד בשבילך הטבה'),('צרכנות','מבצע הנחה צרכנות קופון')]],
'cartoons':[(n,None,'site:'+d+' קריקטורה') for n,d in [('ישראל היום','israelhayom.co.il'),('הארץ','haaretz.co.il'),('מעריב','maariv.co.il'),('מקור ראשון','makorrishon.co.il')]]}
def source(n,direct,q):
    if direct:
        try:
            rows=feed(direct,n)
            if rows:return rows,'RSS'
        except Exception: pass
    return feed(google(q),n),'Google News'
def fx(): return js('https://www.boi.org.il/PublicApi/GetExchangeRates')['exchangeRates']
def prime(): return float(js('https://www.boi.org.il/PublicApi/GetInterest')['currentInterest'])+1.5
def index():
    a=js('https://query1.finance.yahoo.com/v8/finance/chart/%5ETA125.TA?interval=1d&range=10d')['chart']['result'][0]
    v=[(t,x) for t,x in zip(a['timestamp'],a['indicators']['quote'][0]['close']) if x is not None]
    return {'change':(v[-1][1]/v[-2][1]-1)*100,'date':v[-1][0]}
def audio():
    a=feed('https://omny.fm/shows/newsbulletin/playlists/podcast/rss','גל״צ')
    return max((x for x in a if x['audio'] and x['date']),key=lambda x:x['date'])
def main():
    tasks={}
    for cat,ss in SOURCES.items():
        for n,d,q in ss:tasks[cat+'|'+n]=lambda n=n,d=d,q=q:source(n,d,q)
    tasks.update({'metrics|fx':fx,'metrics|prime':prime,'metrics|index':index,'audio|גל״צ':audio})
    def run(pair):
        k,f=pair
        try: return k,dict(value=f(),ok=True,updated=time.time())
        except Exception as e:return k,dict(value=None,ok=False,updated=None,error=str(e)[:160])
    with ThreadPoolExecutor(max_workers=12) as pool: print(json.dumps(dict(pool.map(run,tasks.items())),ensure_ascii=False))
if __name__=='__main__': main()
