#!/usr/bin/env python3
"""Fetch an auditable Census GIS/ACS snapshot for Kansas_Policy_Atlas.html.
Standard-library Python only. Run on a network that permits Census endpoints.
Usage: python3 Fetch_Kansas_GIS.py [output.json]
No fabricated substitute data are produced if a request fails.
"""
import concurrent.futures, datetime, json, re, sys, urllib.parse, urllib.request
from pathlib import Path
ROOT='https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/'
DEFS={
 'counties':('State_County',r'^Counties$',105),
 'cities':('Places_CouSub_ConCity_SubMCD',r'^Incorporated Places$',None),
 'house':('Legislative',r'State Legislative Districts.*Lower',125),
 'senate':('Legislative',r'State Legislative Districts.*Upper',40),
}
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def get(url):
 req=urllib.request.Request(url,headers={'User-Agent':'KansasTTermResearch/1.0'})
 with urllib.request.urlopen(req,timeout=60) as r:
  raw=r.read().decode('utf-8')
  try:j=json.loads(raw)
  except json.JSONDecodeError:raise ValueError('Census returned non-JSON: '+raw[:500].replace('\n',' '))
 if isinstance(j,dict) and 'error' in j:raise ValueError(j['error'])
 return j
def fetch_layer(key):
 service,pattern,count=DEFS[key];base=ROOT+service+'/MapServer'
 metadata=get(base+'?f=json')
 candidates=[l for l in metadata['layers'] if re.search(pattern,l['name'],re.I)]
 candidates.sort(key=lambda l:(-int((re.search(r'20\d\d',l['name'])or['0'])[0]),l['id']))
 if not candidates:raise ValueError('No matching layer: '+key)
 layer=candidates[0];features=[]
 for offset in range(0,20000,1000):
  q=urllib.parse.urlencode(dict(where="STATE='20'",outFields='*',outSR=4326,returnGeometry='true',f='geojson',geometryPrecision=5,maxAllowableOffset=.001,resultOffset=offset,resultRecordCount=1000))
  j=get(base+'/'+str(layer['id'])+'/query?'+q)
  features.extend(j['features'])
  if not j.get('exceededTransferLimit') and len(j['features'])<1000:break
  if not j['features']:raise ValueError('Incomplete pagination')
 ids=[f['properties']['GEOID'] for f in features]
 if len(set(ids))!=len(ids) or not all(str(i).startswith('20') for i in ids):raise ValueError('Invalid/duplicate GEOIDs')
 if count and len(features)!=count:raise ValueError(f'{key}: expected {count}, got {len(features)}')
 if not features or not all(f.get('geometry') for f in features):raise ValueError('Missing geometry')
 return {'url':base+'/'+str(layer['id']),'layer_name':layer['name'],'retrieved_at':now(),'data':{'type':'FeatureCollection','features':features}}
def fetch_acs():
 url='https://api.census.gov/data/2024/acs/acs5?'+urllib.parse.urlencode({'get':'NAME,B01003_001E,B01003_001M,B19013_001E,B19013_001M','for':'county:*','in':'state:20'})
 table=get(url);h=table[0];rows={}
 for values in table[1:]:
  row=dict(zip(h,values));rows[row['state']+row['county']]=row
 if len(rows)!=105:raise ValueError('Expected 105 ACS counties')
 return {'url':url,'retrieved_at':now(),'vintage':'2020-2024 ACS 5-year','rows':rows}
def main():
 result={'schema':'kansas-gis-snapshot-v1','created_at':now(),'layers':{},'acs':None,'errors':{}}
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
  work={pool.submit(fetch_layer,k):k for k in DEFS};work[pool.submit(fetch_acs)]='acs'
  for future in concurrent.futures.as_completed(work):
   key=work[future]
   try:
    data=future.result()
    if key=='acs':result['acs']=data
    else:result['layers'][key]=data
    print(key+': downloaded and validated')
   except Exception as e:result['errors'][key]=str(e);print(key+': FAILED: '+str(e),file=sys.stderr)
 out=Path(sys.argv[1] if len(sys.argv)>1 else 'Kansas_GIS_Snapshot.json')
 out.write_text(json.dumps(result,separators=(',',':')))
 print('Snapshot saved:',out.resolve())
 if result['errors']:print('Partial snapshot only; absent layers are recorded as errors.',file=sys.stderr);return 1
 return 0
if __name__=='__main__':raise SystemExit(main())
