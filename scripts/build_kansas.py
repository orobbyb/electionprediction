#!/usr/bin/env python3
"""Build public Kansas GIS snapshots from Census sources; no GIS server needed.

Uses only Python's standard library. Run from any directory:
  python3 scripts/build_kansas.py --output public/kansas

Remote failures remain explicit. --require-complete refuses deployment without
all four boundary layers, 105 ACS records and 105 county profile records.
The reviewed policy inventory is never automatically treated as freshly verified.
"""
import argparse, concurrent.futures, csv, datetime, html, importlib.util, json
import os, sys, tempfile, urllib.parse, urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/'public'/'kansas'
FIELDS={
 'DP02_0068PE':('bachelors_pct','Population 25 years and over with a bachelor degree or higher','DP02_0068PM'),
 'DP02_0154PE':('broadband_pct','Households with a broadband Internet subscription','DP02_0154PM'),
 'DP03_0128PE':('poverty_pct','People below the poverty level','DP03_0128PM'),
}
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def request_json(url):
 req=urllib.request.Request(url,headers={'User-Agent':'KansasPolicyAtlas/1.0 (public research)'})
 with urllib.request.urlopen(req,timeout=60) as response:result=json.load(response)
 if isinstance(result,dict) and result.get('error'):raise ValueError(result['error'])
 return result
def atom(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False,encoding='utf-8') as f:
  json.dump(data,f,separators=(',',':'),ensure_ascii=False);temp=f.name
 os.replace(temp,path)
def numeric(value):
 try:
  v=float(value)
  return v if v>=0 else None
 except (TypeError,ValueError):return None
def profile():
 base='https://api.census.gov/data/2024/acs/acs5/profile'
 names=['NAME']+[v for est,(_,_,moe) in FIELDS.items() for v in (est,moe)]
 q={'get':','.join(names),'for':'county:*','in':'state:20'}
 key=os.environ.get('CENSUS_API_KEY')
 if key:q['key']=key
 url=base+'?'+urllib.parse.urlencode(q);table=request_json(url)
 if not isinstance(table,list) or len(table)!=106:raise ValueError('Expected 105 Kansas profile rows')
 header=table[0];rows={}
 for values in table[1:]:
  p=dict(zip(header,values));geoid=p['state']+p['county']
  if not geoid.startswith('20') or geoid in rows:raise ValueError('Invalid/duplicate profile GEOID')
  item={'NAME':p['NAME']}
  for est,(field,label,moe) in FIELDS.items():item[field]={'estimate':numeric(p.get(est)),'moe':numeric(p.get(moe)),'label':label,'estimate_variable':est,'moe_variable':moe}
  rows[geoid]=item
 # Never publish the optional API key in the metadata URL.
 q.pop('key',None)
 return {'url':base+'?'+urllib.parse.urlencode(q),'retrieved_at':now(),'vintage':'2020-2024 ACS 5-year','moe_confidence':0.90,'rows':rows}
def join_counties(snapshot,evidence):
 counties=snapshot.get('layers',{}).get('counties',{}).get('data',{}).get('features',[])
 names={f['properties']['NAME'].removesuffix(' County').casefold():str(f['properties']['GEOID']) for f in counties}
 result=[]
 for record in evidence['records']:
  r=dict(record);r['county_geoid']=names.get(r['county'].casefold())
  r['county_join_method']='Source-record county name; not generalized-point geocoding'
  # Deliberately do not assign House/Senate districts from approximate pins.
  result.append(r)
 return result
def summary(snapshot,records):
 rows=[]
 for f in snapshot.get('layers',{}).get('counties',{}).get('data',{}).get('features',[]):
  p=f['properties'];geoid=str(p['GEOID']);a=(snapshot.get('acs')or{}).get('rows',{}).get(geoid,{})
  row={'county_geoid':geoid,'county':p['NAME'],'population':numeric(a.get('B01003_001E')),'population_moe':numeric(a.get('B01003_001M')),'median_household_income':numeric(a.get('B19013_001E')),'income_moe':numeric(a.get('B19013_001M'))}
  for field in ('bachelors_pct','broadband_pct','poverty_pct'):
   v=(snapshot.get('profile')or{}).get('rows',{}).get(geoid,{}).get(field,{})
   row[field]=v.get('estimate');row[field+'_moe']=v.get('moe')
  row['selected_policy_records']=sum(r['county_geoid']==geoid and r['kind']=='policy' for r in records)
  row['selected_project_records']=sum(r['county_geoid']==geoid and r['kind']=='project' for r in records)
  rows.append(row)
 return rows
def svg_map(snapshot,records):
 def point(lon,lat):return (20+(lon+102.15)/7.75*960,45+(40.15-lat)/3.35*480)
 def path(g):
  polygons=g['coordinates'] if g['type']=='MultiPolygon' else [g['coordinates']]
  return ''.join(''.join(('M' if i==0 else 'L')+','.join(f'{v:.2f}' for v in point(*xy[:2])) for i,xy in enumerate(ring))+'Z' for poly in polygons for ring in poly)
 chunks=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 580" role="img" aria-label="Kansas selected policy and project reference map">','<rect width="1000" height="580" fill="#F7F4EE"/>','<text x="20" y="28" fill="#1B4332" font-family="DM Serif Display" font-size="22">Kansas policy and project reference map</text>']
 for f in snapshot.get('layers',{}).get('counties',{}).get('data',{}).get('features',[]):chunks.append(f'<path d="{path(f["geometry"])}" fill="#EFF3F7" stroke="#5C5C56" stroke-width="0.6"/>')
 for r in records:
  x,y=point(r['lon'],r['lat']);col='#1B4332' if r['kind']=='policy' else '#2E6DA4'
  chunks.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4.5" fill="{col}" stroke="#F7F4EE"><title>{html.escape(r["name"]+": "+r["status"])}</title></circle>')
 chunks+=['<text x="20" y="555" fill="#5C5C56" font-family="DM Sans" font-size="12">Green: local/utility action. Blue: facility/proposal. Generalized locations; not parcel or legal coverage.</text>','<text x="20" y="575" fill="#5C5C56" font-family="DM Sans" font-size="12">Policy evidence: December 17, 2026. Boundaries: Census TIGERweb. Selected inventory; absence is not evidence of no activity.</text>','</svg>']
 return ''.join(chunks)
def run(output,require_complete=False):
 spec=importlib.util.spec_from_file_location('census_fetch',PUBLIC/'Fetch_Kansas_GIS.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 output.mkdir(parents=True,exist_ok=True);dest=output/'Kansas_GIS_Snapshot.json'
 old=json.loads(dest.read_text()) if dest.exists() else {}
 snapshot={'schema':'kansas-gis-snapshot-v1','created_at':now(),'layers':{},'acs':None,'profile':None,'errors':{},'retained':[],'policy_verified_as_of':'2026-12-17'}
 jobs={key:(lambda k=key:mod.fetch_layer(k)) for key in mod.DEFS}
 jobs.update(acs=mod.fetch_acs,profile=profile)
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
  futures={pool.submit(fn):key for key,fn in jobs.items()}
  for future in concurrent.futures.as_completed(futures):
   key=futures[future]
   try:value=future.result();print(key+': downloaded and validated')
   except Exception as exc:
    snapshot['errors'][key]=str(exc);print(key+': '+str(exc),file=sys.stderr)
    value=old.get('layers',{}).get(key) if key in mod.DEFS else old.get(key)
    if value:snapshot['retained'].append(key)
   if key in mod.DEFS:
    if value:snapshot['layers'][key]=value
   else:snapshot[key]=value
 records=join_counties(snapshot,json.loads((PUBLIC/'Kansas_Evidence_Register.json').read_text()))
 snapshot['complete']=len(snapshot['layers'])==4 and bool(snapshot['acs']) and bool(snapshot['profile'])
 if require_complete and (not snapshot['complete'] or snapshot['errors']):
  atom(output/'build-error.json',{'created_at':now(),'errors':snapshot['errors'],'complete':False})
  raise RuntimeError('Refusing incomplete/stale GIS deployment; see build-error.json')
 atom(dest,snapshot);atom(output/'reviewed-records.json',{'policy_verified_as_of':'2026-12-17','records':records})
 rows=summary(snapshot,records)
 if rows:
  with (output/'county-summary.csv').open('w',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 (output/'Kansas_Overview.svg').write_text(svg_map(snapshot,records))
 report={'built_at':now(),'complete':snapshot['complete'],'errors':snapshot['errors'],'retained_layers':snapshot['retained'],'layers':{k:len(v['data']['features']) for k,v in snapshot['layers'].items()},'acs_counties':len((snapshot['acs']or{}).get('rows',{})),'profile_counties':len((snapshot['profile']or{}).get('rows',{})),'policy_records':sum(r['kind']=='policy' for r in records),'project_records':sum(r['kind']=='project' for r in records),'policy_verified_as_of':'2026-12-17'}
 atom(output/'build-report.json',report);print(json.dumps(report,indent=2));return report
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=PUBLIC);parser.add_argument('--require-complete',action='store_true');a=parser.parse_args();run(a.output,a.require_complete)
if __name__=='__main__':main()
