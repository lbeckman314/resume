import json, re, sys, html, urllib.parse, urllib.request, urllib.error, concurrent.futures as cf
UA={'User-Agent':'Mozilla/5.0','Accept':'application/json'}
FAILED=[]
def get(u, data=None):
    import time
    for attempt in range(4):
        try:
            req=urllib.request.Request(u, data=json.dumps(data).encode() if data else None, headers={**UA, **({'Content-Type':'application/json'} if data else {})})
            with urllib.request.urlopen(req,timeout=30) as r: return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (429,500,502,503,504) and attempt<3: time.sleep(5*2**attempt); continue
            if e.code!=404: FAILED.append(f'{e.code} {u}')
            return None
        except Exception as e:
            if attempt<3: time.sleep(2); continue
            FAILED.append(f'{type(e).__name__} {u}'); return None
SLUGS = """gitlab newrelic komodohealth reddit tailscale twilio mozilla chainguard natera cloudflare datadog elastic grafanalabs
mongodb cockroachlabs dropbox pinterest stripe figma okta coinbase databricks 10xgenomics tempus flatironhealth recursionpharmaceuticals
insitro twistbioscience ginkgobioworks vercel netlify fastly planetscale temporaltechnologies sourcegraph astronomer prefect sentry supabase
baseten modal posthog linear dagsterlabs render railway flyio airbyte fivetran dbtlabsinc confluent hashicorp redpanda timescale neon
clickhouse zapier gusto instacart lyft doordash discord duolingo samsara anduril brex ramp plaid affirm robinhood toast zillow
color guardanthealth invitae veracyte grail illumina benchling seqera nextflow dnanexus sevenbridges verily calicolabs
jamasoftware vacasa crowdstrike smartsheet puppet perforce cloudsmith pagerduty launchdarkly honeycomb chronosphere
mux rippling airtable notion retool replit anyscale coreweave lambda togetherai fireworksai huggingface weightsandbiases
render upstash turso tigerbeetle buildkite circleci harness jfrog snyk wiz lacework sysdig aquasec teleport strongdm
schrdinger
arcinstitute chanzuckerberginitiative truveta abridge formationbio isomorphiclabs generatebiomedicines profluent asimov
freenome adaptive singulargenomics elementbiosciences ultimagenomics inceptive enveda latchbio absci chaidiscovery
lilasciences newlimit altoslabs retro dotmatics pathai owkin valohealth veeva healthie zocdoc headway commure canvasmedical
""".split()
TITLE=re.compile(r'(platform|infrastructure|infra\b|site reliability|\bsre\b|devops|backend|back-end|distributed|cloud|kubernetes|developer (tools|infrastructure|productivity)|data engineer|bioinformatics|research software|software engineer|scientific computing|research computing|\bhpc\b|computational|bioinformatic|pipeline|workflow|data platform|systems engineer|full.?stack|software developer|applications? (developer|engineer)|automation engineer|build engineer|release engineer|tooling|integration engineer|forward.deployed engineer|data infrastructure|research engineer)',re.I)
BAD=re.compile(r'(manager|director|head of|principal|intern|new grad|frontend|front-end|ios|android|mobile|sales|account|recruit|designer|marketing|security analyst|counsel|\bvp\b|staff product|support engineer|solutions engineer|machine learning research|research scientist)',re.I)
LOC=re.compile(r'(portland|oregon|\bOR\b|beaverton|hillsboro|remote)',re.I)
# West Coast hubs Liam would relocate to for a hybrid or on-site role. Rows matched only by these are tagged [relocate].
WEST=re.compile(r'(seattle|bellevue|redmond|kirkland|vancouver, wa|san francisco|bay area|south san francisco|oakland|berkeley|emeryville|palo alto|mountain view|sunnyvale|san jose|santa clara|san mateo|redwood city|menlo park|foster city|san carlos|cupertino)',re.I)
# Any other US location, for hybrid or on-site roles Liam would move for. Rows matched only by this are tagged [relocate-us].
STATES='AL|AK|AZ|AR|CA|CO|CT|DE|DC|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY'
USLOC=re.compile(r'(united states|\bUSA?\b|, ('+STATES+r')\b|\b(alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|new york|north carolina|north dakota|ohio|oklahoma|pennsylvania|rhode island|south carolina|south dakota|tennessee|texas|utah|vermont|virginia|washington|west virginia|wisconsin|wyoming)\b|new york|nyc|boston|cambridge|chicago|austin|denver|boulder|atlanta|los angeles|san diego|irvine|pittsburgh|philadelphia|raleigh|durham|research triangle|salt lake|phoenix|dallas|houston|minneapolis|madison|ann arbor|detroit|nashville|miami|baltimore|arlington|herndon|reston|columbus|st\.? louis|kansas city|indianapolis|charlotte|richmond|sacramento|las vegas|albuquerque)',re.I)
NONUS=re.compile(r'(emea|europe|\buk\b|united kingdom|london|germany|berlin|canada|toronto|india|apac|brazil|mexico|spain|france|ireland|poland|netherlands|australia|japan|singapore|latam|israel|portugal|hungary|budapest|taiwan|korea|china|philippines|argentina|colombia|romania|czech|british columbia|\bBC\b)',re.I)
def gh(s):
    d=get(f'https://boards-api.greenhouse.io/v1/boards/{s}/jobs')
    return [(s,j['title'],j['location']['name'],j['absolute_url'],j.get('updated_at','')) for j in (d or {}).get('jobs',[])]
def ashby(s):
    d=get(f'https://api.ashbyhq.com/posting-api/job-board/{s}')
    out=[]
    for j in (d or {}).get('jobs',[]):
        # isRemote is also set on hybrid and on-site roles, so it only counts when the workplace type agrees
        loc=j.get('location','')+(' remote' if j.get('isRemote') and j.get('workplaceType') in (None,'Remote') else '')+' '+' '.join(x.get('location','') for x in j.get('secondaryLocations',[]))
        out.append((s,j['title'],loc,j['jobUrl'],j.get('publishedAt','')))
    return out
def lever(s):
    d=get(f'https://api.lever.co/v0/postings/{s}?mode=json')
    return [(s,j['text'],j['categories'].get('location','')+' '+j.get('workplaceType',''),j['hostedUrl'],'') for j in (d or [])] if isinstance(d,list) else []
# Workday career sites for Oregon employers: (label, tenant, host, site). Every posting is in Oregon, so the location filter is skipped.
WORKDAY=[('state-of-oregon','oregon','wd5','SOR_External_Career_Site')]
WD_SEARCH=['information systems specialist','software','developer','programmer','cloud','devops','linux','database','data engineer','systems engineer','infrastructure','platform']
WD_TITLE=re.compile(r'(information systems? (support )?spec|programmer|developer|software|cloud|devops|linux|database|data engineer|systems engineer|site reliability|infrastructure|platform)',re.I)
# Research and biomedical employers on Workday with offices anywhere, so the usual location filter applies.
WORKDAY_US=[('illumina','illumina','wd1','illumina-careers'),('thermofisher','thermofisher','wd5','ThermoFisherCareers'),
    ('roche-genentech','roche','wd3','roche-ext'),('moderna','modernatx','wd1','M_tx'),('regeneron','regeneron','wd1','Careers'),
    ('stjude','stjude','wd1','stjude'),('hhmi','hhmi','wd1','External'),('intel','intel','wd1','External'),('nike','nike','wd1','nke'),('salesforce','salesforce','wd12','External_Career_Site')]
WD_US_SEARCH=['software engineer','platform engineer','infrastructure','devops','cloud engineer','data engineer','bioinformatics','scientific computing','research software']
# iCIMS career sites: (label, host, in_oregon). The search box doesn't filter, so every page is read.
ICIMS=[('ohsu','externalcareers-ohsu',True),('fredhutch','careers-fhcrc',False)]
def icims(c):
    label,host,oregon=c; out=[]
    for pr in range(60):
        try:
            req=urllib.request.Request(f'https://{host}.icims.com/jobs/search?ss=1&in_iframe=1&pr={pr}',headers={'User-Agent':'Mozilla/5.0'})
            h=urllib.request.urlopen(req,timeout=30).read().decode('utf-8','replace')
        except Exception: break
        cards=h.split('iCIMS_JobCardItem')[1:]
        if not cards: break
        for card in cards:
            m=re.search(r'href="(https://[^"]+/jobs/\d+/[^"?]+/job)[^"]*"[^>]*title="\d+ - ([^"]+)"',card)
            if not m: continue
            loc=re.search(r'Location</span>\s*</dt>\s*<dd[^>]*><span\s*>([^<]*)',card)
            loc=loc.group(1).strip() if loc else ''
            out.append((label,html.unescape(m.group(2)),('Oregon: ' if oregon else '')+loc,m.group(1),''))
    return out
# Providence (providence.jobs is a JavaScript shell); its job sitemap lists every posting, with location and title in the URL slug.
def providence():
    try:
        req=urllib.request.Request('https://providence.jobs/sitemaps/jobs_1.xml',headers={'User-Agent':'Mozilla/5.0'})
        with urllib.request.urlopen(req,timeout=60) as r: x=r.read().decode()
    except Exception: return []
    out=[]
    for u in re.findall(r'<loc>(https://providence\.jobs/[^<]+/job/)</loc>',x):
        m=re.match(r'https://providence\.jobs/([^/]+)/([^/]+)/',u)
        if not m: continue
        place=m[1].replace('-',' ').title(); title=m[2].replace('-',' ').title()
        if re.search(r'(^|-)(portland-or|oregon-usa)$|-or$',m[1]) or re.search(r'remote',m[2]): out.append(('providence',title,('Oregon: ' if m[1].endswith('-or') or m[1]=='oregon-usa' else '')+place,u,''))
    return out
# Amazon/AWS, through the search endpoint amazon.jobs's own pages use. Searches Oregon, then US-wide, for each query.
AMAZON_Q=['software development engineer','devops','site reliability','cloud','data engineer','bioinformatics','solutions architect HPC']
def amazon(q):
    out=[]
    for loc in ('Oregon, USA',''):
        d=get('https://www.amazon.jobs/en/search.json?'+urllib.parse.urlencode({'base_query':q,'loc_query':loc,'country':'USA','result_limit':'100'}))
        for j in (d or {}).get('jobs',[]):
            l=j.get('normalized_location') or j.get('location','')
            out.append(('amazon',j['title'],l,'https://www.amazon.jobs'+j['job_path'],j.get('posted_date','')))
    return out
# NEOGOV (governmentjobs.com) agencies in Oregon. The listing's XHR page returns job links whose slugs hold the title.
NEOGOV=['portlandor','oregonmetro','portofportland','trimet','hillsboro']
def neogov(a):
    out=[]; seen=set()
    for page in range(1,16):
        try:
            req=urllib.request.Request(f'https://www.governmentjobs.com/careers/home/index?agency={a}&page={page}',headers={'User-Agent':'Mozilla/5.0','X-Requested-With':'XMLHttpRequest'})
            with urllib.request.urlopen(req,timeout=40) as r: h=r.read().decode('utf-8','replace')
        except Exception as e: FAILED.append(f'{type(e).__name__} neogov {a} page {page}'); break
        new=[m for m in re.findall(rf'/careers/{a}/jobs/(\d+)/([a-z0-9-]+)',h) if m[0] not in seen]
        if not new: break
        for i,sl in new:
            seen.add(i); out.append((f'neogov-{a}',sl.replace('-',' ').title(),'Oregon: '+a,f'https://www.governmentjobs.com/careers/{a}/jobs/{i}/{sl}',''))
    return out
# USAJOBS, through the search endpoint usajobs.gov's own pages use (no API key). An Oregon search also returns
# location-negotiable and multi-site postings that include Oregon. Series: 2210 IT, 1550 computer science,
# 0854 computer engineering, 1560 data science. Only roles open to the public at GS-13 or below (or other pay plans) are kept.
USAJOBS_SERIES=['2210','1550','0854','1560']
def usajobs(series):
    out=[]
    for page in range(1,6):
        d=get('https://www.usajobs.gov/Search/ExecuteSearch',{'JobCategoryCode':[series],'LocationName':['Oregon'],'Page':str(page)})
        jobs=(d or {}).get('Jobs',[])
        for j in jobs:
            if 'public' not in [h.get('Code') for h in j.get('HiringPath',[])]: continue
            if j.get('JobGrade')=='GS' and (j.get('LowGrade') or '0').isdigit() and int(j['LowGrade'])>13: continue
            if re.search(r'supervisory|program manager',j.get('Title',''),re.I): continue
            grade=f"{j.get('JobGrade')}-{j.get('LowGrade')}/{j.get('HighGrade')}"
            out.append(('usajobs',j['Title'],f"Oregon: {j.get('LocationDisplay','')} ({grade}; {j.get('DateDisplay','')}; {j.get('SalaryDisplay','')})",j['PositionURI'].replace(':443',''),''))
        if not (d or {}).get('Pager',{}).get('HasNextPage'): break
    return out
import threading
WD_SEM=threading.Semaphore(2)
def workday(w, q):
    with WD_SEM: return _workday(w, q)
def _workday(w, q):
    label,tenant,host,site=w; out=[]
    for off in range(0,100,20):
        d=get(f'https://{tenant}.{host}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs',{'appliedFacets':{},'limit':20,'offset':off,'searchText':q})
        jobs=(d or {}).get('jobPostings',[])
        pre='Oregon: ' if any(label==x[0] for x in WORKDAY) else ''
        out+=[(label,j['title'],pre+j.get('locationsText',''),f"https://{tenant}.{host}.myworkdayjobs.com/en-US/{site}{j['externalPath']}",j.get('postedOn','')) for j in jobs]
        if len(jobs)<20: break
    return out
rows=[]
with cf.ThreadPoolExecutor(24) as ex:
    for r in ex.map(lambda s: gh(s)+ashby(s)+lever(s), SLUGS): rows+=r
    for r in ex.map(lambda a: workday(*a), [(w,q) for w in WORKDAY for q in WD_SEARCH]): rows+=[x for x in r if WD_TITLE.search(x[1])]
    for r in ex.map(lambda a: workday(*a), [(w,q) for w in WORKDAY_US for q in WD_US_SEARCH]): rows+=r
    for r in ex.map(icims, ICIMS): rows+=r
    for r in ex.map(usajobs, USAJOBS_SERIES): rows+=r
    rows+=providence()
    for r in ex.map(amazon, AMAZON_Q): rows+=r
    for r in ex.map(neogov, NEOGOV): rows+=r
known=set(sys.argv[1:])
seen=set()
for s,t,l,u,d in sorted(rows):
    if u in seen or u in known: continue
    seen.add(u)
    if any(s==w[0] for w in WORKDAY) or s=='usajobs' or l.startswith('Oregon: ') and (s=='providence' or s.startswith('neogov-') or any(s==c[0] for c in ICIMS)):
        if not BAD.search(t) and (s in ('state-of-oregon','usajobs') or TITLE.search(t)): print(f'{s} | {t} | {l[:70]} | {u}')
    elif TITLE.search(t) and not BAD.search(t) and (LOC.search(l) or WEST.search(l) or USLOC.search(l)) and not (NONUS.search(l) and not re.search(r'portland|oregon|\bUS\b|united states|usa|north america|americas',l,re.I)):
        tag='' if LOC.search(l) else (' [relocate]' if WEST.search(l) else ' [relocate-us]')
        print(f'{s} | {t} | {l[:70]}{tag} | {u}')
print('total postings scanned:',len(rows),file=sys.stderr)
if FAILED:
    print(f'WARNING: {len(FAILED)} requests failed (not 404); these sources may be incomplete:',file=sys.stderr)
    for f in sorted(set(FAILED))[:40]: print('  ',f,file=sys.stderr)
