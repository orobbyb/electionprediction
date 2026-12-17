#!/usr/bin/env python3
"""Build sourced contextual layers and district counts; do not promote approximate pins."""
import csv,io,json,re,sys,html,urllib.request,urllib.parse,concurrent.futures,datetime
from pathlib import Path
from pypdf import PdfReader
from shapely.geometry import shape,Point,mapping
from shapely.ops import unary_union
ROOT=Path(__file__).resolve().parents[1];PUB=ROOT/'public/kansas'
STAMP='2026-12-17'
def fetch(u):
 req=urllib.request.Request(u,headers={'User-Agent':'KansasPolicyAtlas/2.0 public research'})
 with urllib.request.urlopen(req,timeout=90) as r:return r.read()
def get(u):return json.loads(fetch(u))
def write(name,j):(PUB/name).write_text(json.dumps(j,ensure_ascii=False,separators=(',',':')))
def plain(s):return html.unescape(re.sub('<[^>]+>',' ',s))
def elections():
 url='https://sos.ks.gov/elections/26elec/2026-General-Election-Official-Vote-Totals.pdf'
 text='\n'.join(p.extract_text(extraction_mode='layout') for p in PdfReader(io.BytesIO(fetch(url))).pages)
 races={};cur=None
 for line in text.splitlines():
  m=re.search(r'Kansas (House of Representatives|Senate)\s+(\d+)',line)
  if m:cur=('house' if m[1].startswith('House') else 'senate',int(m[2]));races.setdefault(cur,[]);continue
  m=re.search(r'\b(D|R|L|UK)-\s*(.+?)\s+([\d,]+)\s+([\d.]+)%',line)
  if cur and m:races[cur].append({'name':m[2].strip(),'party':m[1],'votes':int(m[3].replace(',','')),'pct':float(m[4])})
 rows=[]
 for (ch,n),v in races.items():
  if not v:continue
  win=max(v,key=lambda a:a['votes']);rows.append({'chamber':ch,'district':n,**win,'basis':'2026 certified election winner','source_url':url,'status':'Member-elect; subject to subsequent vacancies/appointments'})
 if len([r for r in rows if r['chamber']=='house'])!=125:raise ValueError('Could not parse all 125 House winners; parsed '+str(len(rows)))
 # Current official Senate roster is authoritative for continuing terms; specials override it.
 u='https://www.kslegislature.gov/b2025_26/senate/senators/'
 raw=fetch(u).decode();clean=plain(raw)
 # Roster HTML can be table or cards. Parse each table row first.
 senators={}
 for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',raw,re.S|re.I):
  cells=[plain(x).strip() for x in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',tr,re.S|re.I)]
  if len(cells)>=3 and cells[2].strip().isdigit():
   name=re.sub(r'View Sen\.\s*\w+','',cells[0]).strip();name=re.sub(r'^Sen\.\s*','',name)
   senators[int(cells[2])]={'chamber':'senate','district':int(cells[2]),'name':name,'party':cells[1].strip(),'basis':'Continuing senator; official 2025–2026 roster','source_url':u,'status':'Continuing term; check subsequent appointments'}
 if len(senators)!=40:
  for m in re.finditer(r'Sen\.\s+([A-Z][A-Za-z .’\'-]+?)\s+(Republican|Democrat)\s+District\s+(\d+)',clean):
   n=int(m[3]);senators[n]={'chamber':'senate','district':n,'name':m[1].strip(),'party':m[2],'basis':'Continuing senator; official 2025–2026 roster','source_url':u,'status':'Continuing term; check subsequent appointments'}
 if len(senators)!=40:raise ValueError('Senate roster incomplete: '+str(len(senators))+' '+clean[-1500:])
 for r in rows:
  if r['chamber']=='senate':senators[r['district']]=r
 senators[8].update(name='Successor not yet verified',party='Pending',status='Cindy Holscher is governor-elect; do not treat the outgoing senator as the 2027 member',basis='Vacancy / succession to verify before January session')
 return {'as_of':STAMP,'sources':[url,u],'members':[r for r in rows if r['chamber']=='house']+list(senators.values()),'notes':'House: 2026 certified winners. Senate: continuing official roster, updated with certified 2026 specials. Senate 8 successor remains unverified; later vacancies and appointments can change the roster.'}
def citypop(snapshot):
 url='https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/cities/totals/sub-est2025_20.csv'
 raw=fetch(url).decode('utf-8-sig');rows=list(csv.DictReader(io.StringIO(raw)));pop=[]
 for r in rows:
  if str(r.get('SUMLEV','')).zfill(3)=='162' and str(r.get('STATE','')).zfill(2)=='20':
   pop.append({'name':r['NAME'].removesuffix(' city'),'population':int(r['POPESTIMATE2025']),'geoid':'20'+str(r['PLACE']).zfill(5)})
 pop=sorted(pop,key=lambda r:r['population'],reverse=True)[:10]
 if len(pop)!=10:raise ValueError('Top city CSV did not yield ten incorporated places; headers '+str(rows[0]))
 places={str(f['properties']['GEOID']):f for f in snapshot['layers']['cities']['data']['features']}
 for i,r in enumerate(pop,1):
  p=places[r['geoid']]['properties'];r.update(rank=i,lat=float(p['INTPTLAT']),lon=float(p['INTPTLON']))
 return {'vintage':'July 1, 2025 Census Population Estimates, Vintage 2025','source_url':url,'locations':'Census TIGERweb incorporated-place internal points, not city halls','cities':pop}
def aquifers():
 root='https://maps.kdhe.ks.gov/kdhe_oits/rest/services/Reference/Hydro_Boundary/MapServer'
 features=[];sources=[]
 for n in range(14,21):
  meta=get(root+'/'+str(n)+'?f=json');sources.append({'name':meta['name'],'url':root+'/'+str(n),'description':plain(meta.get('description',''))[:1000]})
  offset=0
  while True:
   q=urllib.parse.urlencode({'where':'1=1','outFields':'*','outSR':4326,'f':'geojson','geometryPrecision':4,'maxAllowableOffset':.003,'resultOffset':offset,'resultRecordCount':1000})
   j=get(root+'/'+str(n)+'/query?'+q)
   for f in j.get('features',[]):
    f['properties']={'aquifer':meta['name'],'source_url':root+'/'+str(n)};features.append(f)
   if not j.get('exceededTransferLimit') and len(j.get('features',[]))<1000:break
   offset+=1000
   if offset>20000:raise ValueError('Aquifer pagination overflow')
 return {'type':'FeatureCollection','features':features,'sources':sources,'retrieved_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'note':'Regional aquifer extents from KDHE. Overlapping units possible. Not a map of recoverable water, site yield or water rights.'}
def geocode(address):
 u='https://geocoding.geo.census.gov/geocoder/locations/onelineaddress?'+urllib.parse.urlencode({'address':address,'benchmark':'Public_AR_Current','format':'json'})
 j=get(u);m=j.get('result',{}).get('addressMatches',[])
 if not m:return {'error':'No Census address match','source_url':u}
 a=m[0];return {'lat':a['coordinates']['y'],'lon':a['coordinates']['x'],'matched_address':a['matchedAddress'],'source_url':u,'precision':'Census address interpolation; not a surveyed parcel'}
def vendor():
 d=PUB/'vendor';d.mkdir(exist_ok=True)
 for f in ['leaflet.js','leaflet.css']:(d/f).write_bytes(fetch('https://unpkg.com/leaflet@1.9.4/dist/'+f))
 (d/'leaflet-LICENSE.txt').write_bytes(fetch('https://unpkg.com/leaflet@1.9.4/LICENSE'))
def run():
 s=json.loads((PUB/'Kansas_GIS_Snapshot.json').read_text());seed=json.loads((PUB/'Kansas_Atlas_Review.json').read_text());out={'as_of':STAMP,'errors':{}}
 jobs={'legislators':elections,'cities':lambda:citypop(s),'aquifers':aquifers,'vendor':vendor}
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
  futs={pool.submit(fn):k for k,fn in jobs.items()}
  for f in concurrent.futures.as_completed(futs):
   k=futs[f]
   try:out[k]=f.result();print(k+': ready')
   except Exception as e:out['errors'][k]=str(e);print(k+': '+str(e),file=sys.stderr)
 geocodes={}
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
  futs={pool.submit(geocode,r['address']):i for i,r in seed['records'].items() if r.get('address')}
  for f in concurrent.futures.as_completed(futs):
   k=futs[f]
   try:geocodes[k]=f.result()
   except Exception as e:geocodes[k]={'error':str(e)}
 out['geocodes']=geocodes
 # Preserve diagnostics even if a required input is unavailable; never invent a name or shape.
 write('Kansas_Enrichment.json',out)
 if out['errors']:raise RuntimeError('Enrichment inputs unavailable: '+str(out['errors']))
 write('Kansas_Aquifers.geojson',out.pop('aquifers'));write('Kansas_Enrichment.json',out)
 print('ENRICHMENT COMPLETE',len(out['legislators']['members']),out['cities']['cities'])
if __name__=='__main__':run()
