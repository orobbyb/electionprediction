#!/usr/bin/env python3
"""Build sourced contextual layers and district counts; do not promote approximate pins."""
import csv,io,json,re,sys,html,urllib.request,urllib.parse,concurrent.futures,datetime
from pathlib import Path
from pypdf import PdfReader
from shapely.geometry import shape,Point,Polygon,mapping
from shapely.ops import unary_union
from shapely import make_valid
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
  if re.search(r'Member.*State Board|District (?:Court|Magistrate|Attorney)|Supreme Court|Court of Appeals|Retention|Constitutional',line,re.I):cur=None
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
   name=re.split(r'Sen\.\s*',cells[0])[-1].strip()
   senators[int(cells[2])]={'chamber':'senate','district':int(cells[2]),'name':name,'party':cells[1].strip(),'basis':'Continuing senator; official 2025–2026 roster','source_url':u,'status':'Continuing term; check subsequent appointments'}
 if len(senators)!=40:
  for m in re.finditer(r'Sen\.\s+([A-Z][A-Za-z .’\'-]+?)\s+(Republican|Democrat)\s+District\s+(\d+)',clean):
   n=int(m[3]);senators[n]={'chamber':'senate','district':n,'name':m[1].strip(),'party':m[2],'basis':'Continuing senator; official 2025–2026 roster','source_url':u,'status':'Continuing term; check subsequent appointments'}
 if len(senators)!=40:raise ValueError('Senate roster incomplete: '+str(len(senators))+' '+clean[-1500:])
 u24='https://www.sos.ks.gov/elections/24elec/2024-General-Election-Official-Vote-Totals.pdf'
 text24='\n'.join(p.extract_text(extraction_mode='layout') for p in PdfReader(io.BytesIO(fetch(u24))).pages)
 for m in re.finditer(r'Kansas Senate\s+(\d+)(.*?)(?=Kansas (?:Senate|House of Representatives)|Member.*State Board|\Z)',text24,re.S):
  n=int(m[1]);candidates=[]
  for v in re.finditer(r'\b(D|R|L|UK)-\s*(.+?)\s+([\d,]+)\s+([\d.]+)%',m[2]):candidates.append((int(v[3].replace(',','')),v[2].strip()))
  if candidates and n in senators:
   full=max(candidates)[1]
   if re.sub('[^a-z]','',senators[n]['name'].casefold()) in re.sub('[^a-z]','',full.casefold()):senators[n].update(name=full,election_source=u24)
 for r in rows:
  if r['chamber']=='senate':senators[r['district']]=r
 senators[8].update(name='Successor not yet verified',party='Pending',status='Cindy Holscher is governor-elect; do not treat the outgoing senator as the 2027 member',basis='Vacancy / succession to verify before January session')
 return {'as_of':STAMP,'sources':[url,u,u24],'members':[r for r in rows if r['chamber']=='house']+list(senators.values()),'notes':'House: 2026 certified winners. Senate: continuing official roster, updated with certified 2026 specials. Senate 8 successor remains unverified; later vacancies and appointments can change the roster.'}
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
def state_boundary():
 # Use a single official state geometry: independently generalized county edges do not dissolve cleanly.
 base='https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer'
 meta=get(base+'?f=json');layers=[l for l in meta['layers'] if re.fullmatch('States',l['name'],re.I)]
 if not layers:raise ValueError('Official state layer unavailable')
 q=urllib.parse.urlencode({'where':"STATE='20'",'outFields':'NAME,GEOID','outSR':4326,'returnGeometry':'true','f':'geojson','geometryPrecision':5,'maxAllowableOffset':.001})
 data=get(base+'/'+str(layers[0]['id'])+'/query?'+q);features=data.get('features',[])
 if len(features)!=1 or str(features[0]['properties']['GEOID'])!='20':raise ValueError('Expected one Kansas state polygon')
 geom=features[0]['geometry']
 if geom['type']!='Polygon' or len(geom['coordinates'])!=1:raise ValueError('Unexpected Kansas outline topology')
 return geom
def geocode(address):
 u='https://geocoding.geo.census.gov/geocoder/locations/onelineaddress?'+urllib.parse.urlencode({'address':address,'benchmark':'Public_AR_Current','format':'json'})
 try:
  j=get(u);m=j.get('result',{}).get('addressMatches',[])
  if m:
   a=m[0];return {'lat':a['coordinates']['y'],'lon':a['coordinates']['x'],'matched_address':a['matchedAddress'],'source_url':u,'precision':'Census address interpolation; not a surveyed parcel','score':100,'match_type':'StreetAddress'}
 except Exception:pass
 u='https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates?'+urllib.parse.urlencode({'SingleLine':address,'f':'json','outFields':'Addr_type,Match_addr','maxLocations':1,'countryCode':'USA'})
 j=get(u);m=j.get('candidates',[])
 if not m or m[0].get('score',0)<95:return {'error':'No high-confidence address match','source_url':u}
 a=m[0];return {'lat':a['location']['y'],'lon':a['location']['x'],'matched_address':a['address'],'source_url':u,'precision':'Esri address or intersection match; not a surveyed parcel','score':a['score'],'match_type':a.get('attributes',{}).get('Addr_type')}
def services():
 urls={'highways':'https://carto.nationalmap.gov/arcgis/rest/services/transportation/MapServer','rivers':'https://basemap.nationalmap.gov/arcgis/rest/services/USGSHydroCached/MapServer','satellite':'https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer'}
 out={}
 for key,url in urls.items():
  j=get(url+'?f=json')
  if key=='highways':
   if not j.get('layers') or j.get('error'):raise ValueError('Transportation map unavailable')
   image=fetch(url+'/export?'+urllib.parse.urlencode({'bbox':'-11361933,4439106,-10528500,4865942','bboxSR':3857,'imageSR':3857,'size':'512,512','dpi':96,'format':'png32','transparent':'true','layers':'show:2,3,8,9,16,17,18,29,30','f':'image'}))
   if not image.startswith(b'\x89PNG'):raise ValueError('Transportation export did not return a PNG')
   import struct
   if struct.unpack('>II',image[16:24])!=(512,512):raise ValueError('Transportation export size mismatch')
   d=ROOT/'test-results';d.mkdir(exist_ok=True);(d/'kansas-highway-service.png').write_bytes(image)
  elif not j.get('tileInfo'):raise ValueError(key+' does not expose a tiled map')
  out[key]={'url':url,'description':plain(j.get('description',''))[:400],'attribution':j.get('copyrightText',''),'verified_at':STAMP}
 return out
def vendor():
 d=PUB/'vendor';d.mkdir(exist_ok=True)
 for f in ['leaflet.js','leaflet.css']:(d/f).write_bytes(fetch('https://unpkg.com/leaflet@1.9.4/dist/'+f))
 (d/'leaflet-LICENSE.txt').write_bytes(fetch('https://unpkg.com/leaflet@1.9.4/LICENSE'))
def district_context(snapshot,enrichment,seed,evidence):
 from shapely import make_valid
 county_names={f['properties']['NAME'].removesuffix(' County').casefold():str(f['properties']['GEOID']) for f in snapshot['layers']['counties']['data']['features']}
 county_shapes={str(f['properties']['GEOID']):make_valid(shape(f['geometry'])) for f in snapshot['layers']['counties']['data']['features']}
 cities=snapshot['layers']['cities']['data']['features'];city_union=unary_union([make_valid(shape(f['geometry'])) for f in cities])
 city_names={f['properties']['BASENAME'].casefold():make_valid(shape(f['geometry'])) for f in cities}
 records=[];footprints={}
 reactions={'dc-beale':'City conditionally approved Phase 1; grading and site preparation are reported. [S25]','dc-helium':'County approved development agreements; a resident challenges the process in court. [S26, S79, S86]','dc-compass':'Planning commission did not recommend approval; final county action is pending after the pause. [S29, S75]','dc-bluestem':'County adopted zoning standards, but applicability to this previously initiated project needs review. Developer FAQ and county-filed materials differ in stage. [S24, S74, S77]','dc-emporia':'City adopted annexation and an overlay; voters later supported a prohibition whose legal effect is contested. [S22, S73, S81]','dc-osawatomie':'City officials see tax-base potential; negotiations and zoning review do not establish a final permit. [S27, S84]','dc-finney':'Water officials compare proposed demand with irrigation; residents challenge water and land impacts. [S28]','dc-damac':'City Council overturned a site-plan denial and later approved the plat; petition litigation remains separate. [S30, S32]'}
 for original in evidence['records']:
  r=dict(original);r['county_geoid']=county_names.get(r['county'].casefold());details=seed['records'].get(r['id'],{});g=enrichment['geocodes'].get(r['id'],{});location={'description':details.get('location_note',r['location_precision']),'precision':'approximate','source_ids':details.get('location_source_ids',r['source_ids'])};assign=False
  if 'lat' in g and g.get('match_type') in ('StreetAddress','PointAddress','StreetInt','Subaddress'):
   r.update(lat=g['lat'],lon=g['lon']);location.update(precision='address/intersection',matched_address=g['matched_address'],geocoder_source=g['source_url'],geocoder_precision=g['precision']);assign=True
  elif details.get('verified_point'):
   r.update(details['verified_point']);location['precision']='published site center' if r['id']=='dc-bluestem' else 'developer vicinity';assign=r['id']=='dc-bluestem'
  r['site_location']=location;r['locality_reaction']=reactions.get(r['id'],'')
  if assign and r['kind']=='project':
   point=Point(r['lon'],r['lat']);districts={}
   if r['county_geoid'] and county_shapes[r['county_geoid']].buffer(.0001).covers(point):
    for ch in ('house','senate'):
     hits=[int(f['properties']['BASENAME']) for f in snapshot['layers'][ch]['data']['features'] if make_valid(shape(f['geometry'])).covers(point)]
     if len(hits)==1:districts[ch]=hits[0]
   if len(districts)==2:r['district_assignment']={**districts,'method':'Sourced address, intersection or published site-center reference point in Census 2026 polygons; not a full-campus footprint assignment'}
  if r['kind']=='policy':
   if r.get('county_policy_area') and r['county_geoid']:
    footprints[r['id']]=county_shapes[r['county_geoid']].difference(city_union)
   elif 'City jurisdiction' in r.get('tags',[]) and r['name'].casefold() in city_names:footprints[r['id']]=city_names[r['name'].casefold()]
  records.append(r)
 members={(r['chamber'],r['district']):r for r in enrichment['legislators']['members']};rows=[]
 for ch in ('house','senate'):
  for f in snapshot['layers'][ch]['data']['features']:
   n=int(f['properties']['BASENAME']);geom=make_valid(shape(f['geometry']));projects=[r for r in records if r.get('district_assignment',{}).get(ch)==n and r.get('district_count_category')!='comparator'];actions=[]
   for r in records:
    a=footprints.get(r['id'])
    if a is not None and geom.intersects(a) and geom.intersection(a).area>1e-8:actions.append({k:r[k] for k in ['id','name','status','scope','source_ids','tags']})
   rows.append({'chamber':ch,'district':n,'member':members.get((ch,n)),'projects':projects,'counts':{c:sum(r.get('district_count_category')==c for r in projects) for c in ['operating','approved','proposed','agreement']},'local_actions':actions})
 return {'as_of':STAMP,'method':'Counts identify selected campus/project reference points with a high-confidence street/intersection match or a published technical site-center coordinate. They are not counts of individual buildings, verified complete campus footprints, or every facility in Kansas. Approximate community/vicinity pins are excluded. One campus may span more than one district; verify parcels before legislative outreach. Approved means a documented site/phase approval, not simply an agreement, incentive or favorable staff recommendation.','records':records,'districts':rows,'unassigned_projects':[r for r in records if r['kind']=='project' and not r.get('district_assignment') and r.get('district_count_category')!='comparator']}
def run():
 s=json.loads((PUB/'Kansas_GIS_Snapshot.json').read_text());seed=json.loads((PUB/'Kansas_Atlas_Review.json').read_text());out={'as_of':STAMP,'errors':{}}
 out['state_boundary_source']='https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer'
 jobs={'state_boundary':state_boundary,'legislators':elections,'cities':lambda:citypop(s),'aquifers':aquifers,'vendor':vendor,'services':services}
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
  futs={pool.submit(fn):k for k,fn in jobs.items()}
  for f in concurrent.futures.as_completed(futs):
   k=futs[f]
   try:out[k]=f.result();print(k+': ready')
   except Exception as e:out['errors'][k]=str(e);print(k+': '+str(e),file=sys.stderr)
 geocodes={}
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
  futs={pool.submit(geocode,r.get('address',r.get('intersection'))):i for i,r in seed['records'].items() if r.get('address') or r.get('intersection')}
  for f in concurrent.futures.as_completed(futs):
   k=futs[f]
   try:geocodes[k]=f.result()
   except Exception as e:geocodes[k]={'error':str(e)}
 out['geocodes']=geocodes
 # Preserve diagnostics even if a required input is unavailable; never invent a name or shape.
 write('Kansas_Enrichment.json',out)
 if out['errors']:raise RuntimeError('Enrichment inputs unavailable: '+str(out['errors']))
 write('Kansas_Aquifers.geojson',out.pop('aquifers'));write('Kansas_Enrichment.json',out)
 context=district_context(s,out,seed,json.loads((PUB/'Kansas_Evidence_Register.json').read_text()));write('Kansas_District_Context.json',context)
 print('Assigned project points',[(r['id'],r.get('district_assignment')) for r in context['records'] if r['kind']=='project'])
 print('ENRICHMENT COMPLETE',len(out['legislators']['members']),out['cities']['cities'])
if __name__=='__main__':run()
