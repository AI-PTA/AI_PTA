"""Bounded, same-site public HTML retrieval; no paid search or embeddings."""
import re
import time
import math
import unicodedata
from collections import Counter, deque
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser
from datetime import datetime, timezone
import requests
from bs4 import BeautifulSoup

BASE = 'https://disanvietnam.vn/'
HOSTS = {'disanvietnam.vn', 'www.disanvietnam.vn'}
AGENT = 'DiSanVietnamHeritageBot/3.0'
SEEDS = [BASE, BASE+'ho-so-chuyen-gia/', BASE+'nghien-cuu/', BASE+'di-san/']
MAX_PAGES = 60
MAX_ATTEMPTS = 85
MAX_BYTES = 2_000_000
MAX_SECONDS = 85
STOP = set('toi ban anh chi hay cho biet nhung cac cua the nao nhu voi duoc trong mot tim hieu gi thong tin ve la co khong nay do va tai giup xin vui long'.split())

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.lower().replace('đ','d')) if unicodedata.category(c)!='Mn')

def tokens(s):
    return [w for w in re.findall(r'[a-z0-9]+', norm(s)) if len(w)>1 and w not in STOP]

def safe_url(value, parent=BASE):
    try:
        u=urlsplit(urljoin(parent,value))
        if u.scheme!='https' or u.hostname not in HOSTS or u.username or u.password or u.port not in (None,443): return None
        if u.query or re.search(r'/(wp-admin|wp-json|wp-content|wp-login|feed|cart|checkout|search|author)(/|\.|$)',u.path,re.I): return None
        if re.search(r'\.(pdf|docx?|xlsx?|zip|jpg|jpeg|png|gif|svg|webp|mp4|css|js|xml|json)$',u.path,re.I): return None
        return urlunsplit(('https',u.hostname,u.path or '/', '', ''))
    except (ValueError,TypeError): return None

class Crawler:
    def __init__(self):
        self.session=requests.Session()
        self.session.headers.update({'User-Agent':AGENT,'Accept':'text/html,text/plain;q=0.9,*/*;q=0.1'})
        self.robots={}
        self.deadline=time.monotonic()+MAX_SECONDS
        self.last=0
        self.attempts=0
    def raw(self,url):
        if time.monotonic()>=self.deadline: raise TimeoutError()
        time.sleep(max(0,0.35-(time.monotonic()-self.last)))
        self.last=time.monotonic()
        self.attempts+=1
        with self.session.get(url, timeout=(4,6), allow_redirects=False, stream=True) as r:
            status=r.status_code
            if status!=200: return status,r.headers,''
            parts=[]; size=0
            for b in r.iter_content(16384):
                if time.monotonic()>=self.deadline: raise TimeoutError()
                size+=len(b)
                if size>MAX_BYTES: raise ValueError('body too large')
                parts.append(b)
            enc=r.encoding or 'utf-8'
            if enc.lower() in ('iso-8859-1','ascii'): enc='utf-8'
            return status,r.headers,b''.join(parts).decode(enc,errors='replace')
    def allowed(self,url):
        host=urlsplit(url).hostname
        if host not in self.robots:
            try:
                status,_,body=self.raw('https://'+host+'/robots.txt')
                rp=RobotFileParser()
                if status==200: rp.parse(body.splitlines())
                elif status in (404,410): rp.parse(['User-agent: *','Allow: /'])
                else: rp.parse(['User-agent: *','Disallow: /'])
                self.robots[host]=rp
            except Exception: return False
        rp=self.robots[host]
        delay=rp.crawl_delay(AGENT) or rp.crawl_delay('*') or 0
        if delay:
            if time.monotonic()+delay>self.deadline: return False
            time.sleep(max(0,delay-(time.monotonic()-self.last)))
        return rp.can_fetch(AGENT,url)
    def page(self,url):
        for _ in range(4):
            if not url or not self.allowed(url): return None
            status,headers,body=self.raw(url)
            if status in (301,302,303,307,308):
                url=safe_url(headers.get('Location',''),url); continue
            if status!=200 or 'html' not in headers.get('Content-Type','').lower(): return None
            return url,body
        return None

def parse_page(url,body):
    soup=BeautifulSoup(body,'html.parser')
    links=[]
    for a in soup.find_all('a',href=True):
        u=safe_url(a['href'],url)
        if u and u not in links: links.append(u)
    title=soup.title.get_text(' ',strip=True) if soup.title else url
    main=soup.select_one('main, article, #main, #content, .entry-content') or soup.body or soup
    for node in main.select('script,style,nav,footer,header,form,iframe,noscript,svg,aside,button,input'):
        node.decompose()
    text=main.get_text('\n',strip=True)
    # Minimize contact data before forwarding excerpts.
    text=re.sub(r'[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}', '[email đã ẩn]', text)
    text=re.sub(r'(?<!\w)(?:\+84|0)(?:[ .-]?\d){9,10}(?!\w)', '[điện thoại đã ẩn]',text)
    return title[:220],text[:100000],links

def collect():
    c=Crawler(); queue=deque(SEEDS); seen=set(); pages={}; errors=0
    try:
        while queue and len(pages)<MAX_PAGES and c.attempts<MAX_ATTEMPTS and time.monotonic()<c.deadline:
            url=queue.popleft()
            if url in seen: continue
            seen.add(url)
            try:
                result=c.page(url)
                if not result: errors+=1; continue
                final,body=result
                title,text,links=parse_page(final,body)
                seen.add(final)
                if len(text)>=120: pages[final]={'url':final,'title':title,'text':text}
                for link in links:
                    if link not in seen and link not in queue and len(queue)<500: queue.append(link)
            except (requests.RequestException,TimeoutError,ValueError): errors+=1
    finally: c.session.close()
    return {'pages':list(pages.values()),'errors':errors,'updated':datetime.now(timezone.utc).isoformat(),'partial':bool(queue) or bool(errors)}

def retrieve(index,question,previous='',limit=4):
    q=Counter(tokens(question)); prior=Counter(tokens(previous)); weights={w:2.0 for w in q}
    for w in prior: weights.setdefault(w,0.45)
    if not weights: return []
    docs=index.get('pages',[])
    if not docs: return []
    # Rare terms count more than generic menu words.
    df=Counter()
    for d in docs: df.update(set(tokens(d['title']+' '+d['text'])))
    idf={w:math.log(1+len(docs)/(1+df[w])) for w in weights}
    out=[]
    for d in docs:
        titlewords=set(tokens(d['title']))
        text=d['text']; best=[]
        for pos in range(0,len(text),1050):
            chunk=text[max(0,pos-120):pos+1050]
            words=set(tokens(chunk)); hits=words & weights.keys()
            score=sum(weights[w]*idf[w] for w in hits)
            if score>0: best.append((score, pos, chunk))
        if not best: continue
        best.sort(key=lambda x:(-x[0],x[1]))
        title_score=sum(weights[w]*idf[w] for w in titlewords & weights.keys())
        if not any(w in q for w in tokens(best[0][2]+' '+d['title'])) and not previous: continue
        out.append((best[0][0]+title_score*1.5,d,'\n…\n'.join(x[2] for x in sorted(best[:2],key=lambda x:x[1]))[:2400]))
    out.sort(key=lambda x:-x[0])
    return [{'id':i+1,'url':d['url'],'title':d['title'],'excerpt':excerpt} for i,(_,d,excerpt) in enumerate(out[:limit])]
