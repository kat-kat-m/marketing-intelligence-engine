"""Bounded public website reader for company onboarding."""
import http.client
import ipaddress
import json
import re
import socket
import ssl
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit, quote
from urllib.robotparser import RobotFileParser

AGENT = 'MarketingPlannerBot'
LIMIT = 1_500_000
TEST_PAGE_LIMIT = 5


class WebsiteAccessError(ValueError):
    """Public page requires access that the simple HTTP reader cannot provide."""


def clean_url(url):
    p = urlsplit(url if '://' in url else 'https://' + url)
    if p.scheme != 'https' or not p.hostname or p.username or p.password or p.port not in (None, 443):
        raise ValueError('Enter a public HTTPS website address.')
    return urlunsplit(('https', p.hostname.encode('idna').decode(), p.path or '/', p.query, ''))


def request(url):
    p = urlsplit(clean_url(url))
    addresses = socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)
    ips = [ipaddress.ip_address(a[4][0]) for a in addresses]
    if not ips or any(not ip.is_global or ip.is_multicast for ip in ips):
        raise ValueError('Only publicly accessible websites can be read.')
    # Pin the connection to a checked address and verify TLS against the hostname.
    conn = http.client.HTTPSConnection(p.hostname, timeout=5)
    try:
        with socket.create_connection((str(ips[0]), 443), timeout=5) as sock:
            conn.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=p.hostname)
            path = quote(p.path + ('?' + p.query if p.query else ''), safe='/%?=&;+,:@!$~()*')
            conn.request('GET', path, headers={'User-Agent': AGENT, 'Accept-Encoding':'identity'})
            response = conn.getresponse()
            body = response.read(LIMIT + 1)
            if len(body) > LIMIT:
                raise ValueError('Page exceeds the scan size limit.')
            return response.status, dict(response.getheaders()), body.decode('utf-8', 'replace')
    finally:
        conn.close()


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta, self.links, self.blocks, self.schemas = {}, [], [], []
        self.active = []
        self.hidden = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta':
            self.meta[a.get('property') or a.get('name') or ''] = a.get('content') or ''
        if self.hidden or tag in ('nav','footer','form','button','aside') or a.get('role') in ('navigation','dialog'):
            if tag not in ('br','img','input','link','meta','hr','source','wbr','area','base','col','embed','param','track'):
                self.hidden.append(tag)
        if tag == 'a' or (not self.hidden and tag in ('h1','h2','p','title','script','style')):
            self.active.append((tag,a,[]))

    def handle_data(self, data):
        for tag,_,buf in self.active:
            if tag=='a' or not self.hidden:
                buf.append(data)

    def handle_endtag(self, tag):
        if self.hidden and tag==self.hidden[-1]:
            self.hidden.pop()
        for i in range(len(self.active)-1,-1,-1):
            name,a,buf=self.active[i]
            if name!=tag:
                continue
            self.active.pop(i)
            value=' '.join(''.join(buf).split())
            if tag=='a' and a.get('href'):
                self.links.append((value,a['href']))
            elif tag=='script' and a.get('type')=='application/ld+json':
                try:
                    self.schemas.append(json.loads(value))
                except ValueError:
                    pass
            elif tag!='script' and value:
                self.blocks.append((tag,value))
            break


def objects(node):
    if isinstance(node, dict):
        yield node
        for child in node.values():
            yield from objects(child)
    elif isinstance(node, list):
        for child in node:
            yield from objects(child)


def analyze(raw_url, company_name=""):
    home = clean_url(raw_url.strip())
    domain = urlsplit(home).hostname.removeprefix('www.')
    policies, evidence, products, markets, styles, skipped = {}, [], {}, [], [], []
    skip_reasons = {}
    material = []
    candidates = {}

    def fetch(url):
        for _ in range(4):
            url = clean_url(url)
            host = urlsplit(url).hostname
            if host.removeprefix('www.') != domain:
                raise ValueError('The page redirects to another site.')
            if host not in policies:
                policy_url = 'https://' + host + '/robots.txt'
                for _hop in range(4):
                    status, policy_headers, body = request(policy_url)
                    if status not in (301,302,303,307,308):
                        break
                    location = {k.lower():v for k,v in policy_headers.items()}.get('location')
                    if not location:
                        raise ValueError('The robots.txt redirect has no destination.')
                    policy_url = clean_url(urljoin(policy_url, location))
                    if urlsplit(policy_url).hostname.removeprefix('www.') != domain:
                        raise ValueError('The robots.txt redirect points outside this website.')
                if status not in (200,404,410):
                    if 'checking your browser' in body.lower() or 'javascript required' in body.lower():
                        raise WebsiteAccessError('This website requires a browser check. Open the page in your browser and use its text below to continue.')
                    raise ValueError(f'The robots.txt request to {host} returned HTTP {status}. The scanner stopped before reading page content.')
                policy = RobotFileParser()
                policy.parse(body.splitlines() if status == 200 else [])
                policies[host] = policy
            if not policies[host].can_fetch(AGENT, url):
                raise ValueError(f'The robots.txt policy for {host} excludes this page for {AGENT}.')
            status, headers, body = request(url)
            headers = {k.lower():v for k,v in headers.items()}
            if status in (301,302,303,307,308):
                url = urljoin(url, headers.get('location',''))
                continue
            if 'checking your browser' in body.lower() or 'javascript required' in body.lower():
                raise WebsiteAccessError('This website requires a browser check. Open the page in your browser and use its text below to continue.')
            if status != 200 or 'html' not in headers.get('content-type',''):
                raise ValueError(f'Website returned HTTP {status} or a non-HTML response.')
            page = Page()
            page.feed(body)
            return url, page
        raise ValueError('Too many redirects.')

    queue = [home]
    while queue and len(evidence)+len(skipped)<TEST_PAGE_LIMIT:
        url = queue.pop(0)
        try:
            url, page = fetch(url)
        except WebsiteAccessError:
            if not evidence:
                raise
            skipped.append(url)
            skip_reasons[url]='Browser check required.'
            continue
        except (OSError, ValueError, http.client.HTTPException) as exc:
            if not evidence:
                raise ValueError(f'Could not read the homepage. {exc}') from exc
            skipped.append(url)
            skip_reasons[url]=str(exc)
            continue
        evidence.append(url)
        material.append((url,page))
        color=page.meta.get('theme-color','')
        if color:
            styles.append('Page theme color: '+color[:50])
        for tag,value in page.blocks:
            if tag=='style':
                font=re.search(r'font-family\s*:\s*([^;}]{2,100})',value,re.I)
                if font:
                    styles.append('Typeface specified on page: '+font[1].split(',')[0].strip().strip(chr(34)+chr(39)))
        for schema in page.schemas:
            for item in objects(schema):
                kind=item.get('@type',[])
                kinds=kind if isinstance(kind,list) else [kind]
                if any(k in ('Product','Service') for k in kinds) and isinstance(item.get('name'),str):
                    products.setdefault(item['name'][:160],url)
                for market in item.get('areaServed',[]) if isinstance(item.get('areaServed'),list) else [item.get('areaServed')]:
                    if isinstance(market,dict) and market.get('@type')=='Country' and isinstance(market.get('name'),str):
                        markets.append(market['name']+' ('+url+')')
        for label,href in page.links:
            target=urljoin(url,href).split('#')[0]
            if urlsplit(target).hostname != urlsplit(url).hostname:
                continue
            if re.search(r'/(products?|services?)/[^/?#]+/?$',urlsplit(target).path,re.I) and 2<len(label)<120:
                products.setdefault(label,target)
            if len(evidence)==1 and re.search(r'about|products?|services?|locations?|markets?',label+' '+href,re.I) and target!=url:
                priority=0 if re.search(r'about|who we are|our story',label+' '+href,re.I) else 1
                candidates[target]=min(priority,candidates.get(target,2))
        if len(evidence)==1:
            queue=sorted(candidates,key=candidates.get)[:TEST_PAGE_LIMIT-1]
    from editorial_profile import editorial_draft
    brief=editorial_draft(company_name,material)
    return dict(**brief,website=home,style='\n'.join(dict.fromkeys(styles)),markets='\n'.join(dict.fromkeys(markets)),products=products,pages=evidence,skipped=skipped,skip_reasons=skip_reasons)
