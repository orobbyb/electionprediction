#!/usr/bin/env python3
"""Build public Kansas GIS snapshots from Census sources; no GIS server needed.

Uses only Python's standard library. Run from any directory:
  python3 scripts/build_kansas.py --output public/kansas

Remote failures remain explicit. --require-complete refuses deployment without
all four boundary layers, 105 ACS records and 105 county profile records.
The reviewed policy inventory is never automatically treated as freshly verified.
"""
import argparse, concurrent.futures, csv, datetime, html, importlib.util, json
import os, sys, tempfile, urllib.parse, urllib.request, io, math
from pathlib import Path

sys.dont_write_bytecode=True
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
 with urllib.request.urlopen(req,timeout=60) as response:
  raw=response.read().decode('utf-8')
  try:result=json.loads(raw)
  except json.JSONDecodeError:raise ValueError('Census returned non-JSON: '+raw[:500].replace('\n',' '))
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
SUMMARY_BASE='https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/'
def bulk_table(table):
 """Stream the documented public summary file and retain only Kansas counties.
 Census' query API requires a key in 2026; its public bulk files are a separate
 documented distribution route. Do not borrow another person's API key.
 """
 url=SUMMARY_BASE+'acsdt5y2024-'+table.lower()+'.dat'
 req=urllib.request.Request(url,headers={'User-Agent':'KansasPolicyAtlas/1.0'})
 rows={}
 with urllib.request.urlopen(req,timeout=120) as response:
  stream=io.TextIOWrapper(response,encoding='utf-8-sig');first=stream.readline()
  delimiter='|' if '|' in first else '\t' if '\t' in first else ','
  headers=next(csv.reader([first],delimiter=delimiter))
  if not any(x in headers for x in ('GEO_ID','GEOID')):raise ValueError('Unexpected bulk header for '+table+': '+first[:150])
  for values in csv.reader(stream,delimiter=delimiter):
   row=dict(zip(headers,values));geoid=row.get('GEO_ID',row.get('GEOID',''))
   if geoid=='0400000US20':
    rows['20']=row
   if geoid.startswith('0500000US20') and len(geoid)==14:
    county=geoid[-5:]
    if county in rows:raise ValueError('Duplicate bulk county '+county)
    rows[county]=row
    # County rows precede tract/block-group data; avoid downloading the rest.
    if len([k for k in rows if len(k)==5])==105:break
 if len([k for k in rows if len(k)==5])!=105:raise ValueError(f'{table}: expected 105 Kansas counties, got {len(rows)}')
 return {'url':url,'retrieved_at':now(),'rows':rows}
def percentage(numerator,denominator,numerator_moe,denominator_moe):
 if numerator is None or denominator is None or denominator<=0:return {'estimate':None,'moe':None}
 fraction=numerator/denominator
 if not 0<=fraction<=1:raise ValueError('Subset exceeds denominator')
 margin=None
 if numerator_moe is not None and denominator_moe is not None:
  variance=numerator_moe**2-fraction**2*denominator_moe**2
  if variance<0:variance=numerator_moe**2+fraction**2*denominator_moe**2
  margin=100*math.sqrt(variance)/denominator
 return {'estimate':round(100*fraction,2),'moe':round(margin,2) if margin is not None else None,'moe_method':'Approximate ACS subset-proportion formula; conservative ratio fallback if subtraction is negative'}
def bulk_census():
 tables=['B01003','B19013','B15003','B28002','B17001']
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
  values=dict(zip(tables,pool.map(bulk_table,tables)))
 def value(table,county,stat,cell):
  v=values[table]['rows'][county].get(f'{table}_{stat}{cell:03d}')
  if stat=='M' and v in ('-555555555','*****'):return 0.0
  return numeric(v)
 acs={};profiles={}
 for county in values['B01003']['rows']:
  acs[county]={f'{table}_001{stat}':value(table,county,stat,1) for table in ('B01003','B19013') for stat in ('E','M')}
  item={}
  for field,table,cells,label in [('bachelors_pct','B15003',[22,23,24,25],'Bachelor degree or higher, population age 25+'),('broadband_pct','B28002',[4],'Households with broadband of any type'),('poverty_pct','B17001',[2],'People below poverty level')]:
   estimates=[value(table,county,'E',c) for c in cells];moes=[value(table,county,'M',c) for c in cells]
   numerator=sum(estimates) if all(v is not None for v in estimates) else None
   numerator_moe=math.sqrt(sum(v*v for v in moes)) if all(v is not None for v in moes) else None
   item[field]={**percentage(numerator,value(table,county,'E',1),numerator_moe,value(table,county,'M',1)),'label':label,'numerator':numerator,'denominator':value(table,county,'E',1),'numerator_moe':numerator_moe,'denominator_moe':value(table,county,'M',1),'numerator_variables':[f'{table}_E{c:03d}' for c in cells],'denominator_variable':table+'_E001'}
  profiles[county]=item
 meta={'retrieved_at':now(),'vintage':'2020-2024 ACS 5-year','source_route':'Official Census table-based summary files','sources':[{k:v for k,v in values[t].items() if k!='rows'} for t in tables],'moe_confidence':0.90,'derived_percentage_note':'Percentages and approximate MOEs calculated from detailed tables; may differ slightly from rounded published Data Profile values.'}
 state={'acs':acs.pop('20'),'profile':profiles.pop('20'),'source':meta,'comparison_note':'Income: Kansas household median, not a mean of county medians. Percentages: statewide population/household denominators. Population: average county population (105 counties).'}
 state['county_population_mean']=sum(a['B01003_001E'] for a in acs.values())/105
 return {'acs':{**meta,'rows':acs},'profile':{**meta,'rows':profiles},'state_benchmark':state}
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
   row[field]=v.get('estimate');row[field+'_moe']=v.get('moe');row[field+'_numerator']=v.get('numerator');row[field+'_denominator']=v.get('denominator')
   benchmark=snapshot.get('state_benchmark',{}).get('profile',{}).get(field,{})
   row['kansas_'+field]=benchmark.get('estimate')
   row[field+'_difference_pp']=round(v['estimate']-benchmark['estimate'],2) if v.get('estimate') is not None and benchmark.get('estimate') is not None else None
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
 jobs.update(census=bulk_census)
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
  futures={pool.submit(fn):key for key,fn in jobs.items()}
  for future in concurrent.futures.as_completed(futures):
   key=futures[future]
   try:value=future.result();print(key+': downloaded and validated')
   except Exception as exc:
    snapshot['errors'][key]=str(exc);print(key+': '+str(exc),file=sys.stderr)
    value=old.get('layers',{}).get(key) if key in mod.DEFS else {'acs':old.get('acs'),'profile':old.get('profile')}
    if value:snapshot['retained'].append(key)
   if key in mod.DEFS:
    if value:snapshot['layers'][key]=value
   else:snapshot.update(value)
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
