import json, glob, re, sys, urllib.request, urllib.error
UA={'User-Agent':'Mozilla/5.0','Accept':'application/json'}
def get(u, data=None):
    req=urllib.request.Request(u, data=data, headers={**UA, **({'Content-Type':'application/json'} if data else {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, r.read().decode('utf-8','replace')
    except urllib.error.HTTPError as e: return e.code, e.read().decode('utf-8','replace')
    except Exception as e: return 0, str(e)
ashby={}
prov=[None]
def check(u):
    m=re.search(r'greenhouse\.io/(\w+)/jobs/(\d+)',u)
    # company career pages that embed Greenhouse carry the job id as gh_jid; the board slug is the site's name
    g=re.search(r'//(?:[\w-]+\.)*?([\w-]+)\.(?:com|io|org|careers)/.*gh_jid=(\d+)',u)
    if not m and g: m=({'toasttab':'toast','pinterestcareers':'pinterest'}.get(g[1],g[1]),g[2]); m=[None,*m]
    if m:
        s,_=get(f'https://boards-api.greenhouse.io/v1/boards/{m[1]}/jobs/{m[2]}'); return 'open' if s==200 else f'closed({s})'
    m=re.search(r'ashbyhq\.com/([\w-]+)/([0-9a-f-]{36})',u)
    if m:
        if m[1] not in ashby:
            s,b=get(f'https://api.ashbyhq.com/posting-api/job-board/{m[1]}'); ashby[m[1]]={j['id'] for j in json.loads(b)['jobs']} if s==200 else None
        ids=ashby[m[1]]; return 'unknown' if ids is None else ('open' if m[2] in ids else 'closed')
    m=re.search(r'//(\w+)\.(wd\d+)\.myworkdayjobs\.com/(?:en-US/)?(\w+)/(?:details|job)/(.+)',u)
    if m:
        s,b=get(f'https://{m[1]}.{m[2]}.myworkdayjobs.com/wday/cxs/{m[1]}/{m[3]}/job/{m[4]}')
        if s in (404,410): return f'closed({s})'
        # Workday answers 403 for a removed posting, so confirm that its own search no longer lists it
        r=re.search(r'_([A-Z]+-?\d+)(?:-\d+)?$',m[4])
        if s==403 and r:
            q=json.dumps({'appliedFacets':{},'limit':20,'offset':0,'searchText':r[1]}).encode()
            s2,b2=get(f'https://{m[1]}.{m[2]}.myworkdayjobs.com/wday/cxs/{m[1]}/{m[3]}/jobs',q)
            if s2==200 and not any(r[1] in j['externalPath'] for j in json.loads(b2).get('jobPostings',[])): return 'closed(403, not in search)'
        if s!=200: return f'unknown({s})'
        return 'open' if json.loads(b).get('jobPostingInfo',{}).get('canApply',True) else 'closed(canApply=false)'
    # providence.jobs pages are a JavaScript shell, so a posting is open when its id is in the site's job sitemap
    m=re.search(r'providence\.jobs/.*/([0-9A-F]{32})/job',u)
    if m:
        if prov[0] is None:
            s,b=get('https://providence.jobs/sitemaps/jobs_1.xml'); prov[0]=b if s==200 and '<urlset' in b else ''
        return 'unknown' if not prov[0] else ('open' if m[1] in prov[0] else 'closed(not in sitemap)')
    m=re.search(r'amazon\.jobs/en/jobs/(\d+)',u)
    if m:
        s,b=get(u); return 'open' if s==200 and 'apply' in b.lower() and 'no longer' not in b.lower() else f'check({s})'
    s,b=get(u); low=b.lower()
    flag=[w for w in ['no longer','not found','expired','has been filled','closed'] if w in low]
    return f'http {s} len={len(b)} flags={flag}'
for f in sorted(glob.glob((sys.argv[1] if len(sys.argv)>1 else 'db/jobs')+'/*.json')):
    x=json.load(open(f)); print(f.split('/')[-1][:-5], x['status'], check(x['url']), sep=' | ', flush=True)
