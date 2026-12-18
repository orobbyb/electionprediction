"""Integration invariants for the published data, not a mock of the UI."""
import json
from pathlib import Path
p=Path('public/kansas')
s=json.loads((p/'Kansas_GIS_Snapshot.json').read_text());x=json.loads((p/'Kansas_Enrichment.json').read_text());c=json.loads((p/'Kansas_District_Context.json').read_text());e=json.loads((p/'Kansas_Evidence_Register.json').read_text())
assert x['state_boundary']['type']=='Polygon' and len(x['state_boundary']['coordinates'])==1, 'State outline includes internal county seams'
assert len(c['districts'])==165
assert len({(r['chamber'],r['district']) for r in c['districts']})==165
assert len(x['legislators']['members'])==165
house={r['district']:r for r in x['legislators']['members'] if r['chamber']=='house'}
assert 'Shannon' in house[125]['name'] and 'Francis' in house[125]['name'], 'Parser crossed from House 125 into Board of Education races'
assert all(r['votes']<30000 for r in house.values())
sen={r['district']:r for r in x['legislators']['members'] if r['chamber']=='senate'}
assert sen[8]['name']=='Successor not yet verified'
assert 'Scott' in sen[24]['name'] and 'Miller' in sen[25]['name']
assert all('Sen.' not in r['name'] and 'View' not in r['name'] for r in sen.values())
assert 'Oletha' in sen[29]['name']
assert all(' ' in r['name'] for n,r in sen.items() if n!=8), 'Continuing Senate full names not resolved'
for ch in ['house','senate']:
 for category in ['approved','operating','proposed','agreement']:
  total=sum(r['counts'][category] for r in c['districts'] if r['chamber']==ch)
  expected=sum(r.get('district_count_category')==category and bool(r.get('district_assignment')) for r in c['records'])
  assert total==expected,(ch,category,total,expected)
assert all(not r.get('district_assignment') for r in c['unassigned_projects'])
assert all(r.get('district_count_category')!='comparator' for d in c['districts'] for r in d['projects'])
assert len(x['cities']['cities'])==10
assert x['cities']['cities'][0]['name']=='Wichita'
assert all(a['population']>=b['population'] for a,b in zip(x['cities']['cities'],x['cities']['cities'][1:]))
b=s['state_benchmark'];assert abs(sum(r['B01003_001E'] for r in s['acs']['rows'].values())/105-b['county_population_mean'])<.001
assert b['acs']['B19013_001E']>0
for r in s['profile']['rows'].values():
 for k in ['bachelors_pct','broadband_pct','poverty_pct']:
  v=r[k];assert v['denominator']>0 and 0<=v['numerator']<=v['denominator']
  assert abs(100*v['numerator']/v['denominator']-v['estimate'])<.011
assert all(r['tags'] and r['tag_review']['source_ids'] for r in e['records'])
assert len(json.loads((p/'Kansas_Aquifers.geojson').read_text())['features'])>0
print('PASS: 165 district rows; election race boundaries; complete continuing Senate names; no guessed assignments; counted campus conservation; raw Census denominators and statewide comparisons; source-linked tags.')
