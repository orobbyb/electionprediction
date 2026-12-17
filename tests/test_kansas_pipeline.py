import importlib.util, unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('pipeline',Path(__file__).resolve().parents[1]/'scripts'/'build_kansas.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)

class PipelineTests(unittest.TestCase):
 def test_percentage_and_moe(self):
  r=p.percentage(25,100,3,0)
  self.assertEqual(r['estimate'],25)
  self.assertEqual(r['moe'],3)
  self.assertIsNone(p.percentage(1,0,1,1)['estimate'])
  self.assertGreater(p.percentage(50,100,1,10)['moe'],0)
 def test_bulk_parser_filters_counties(self):
  from unittest.mock import patch
  import io
  header='GEO_ID|B01003_E001|B01003_M001\n'
  data=header+'0500000US29001|100|2\n'+''.join(f'0500000US20{n:03d}|1000|5\n' for n in range(1,210,2))
  with patch.object(p.urllib.request,'urlopen',return_value=io.BytesIO(data.encode())):
   r=p.bulk_table('B01003')
  self.assertEqual(len(r['rows']),105)
  self.assertNotIn('29001',r['rows'])
  self.assertEqual(r['rows']['20001']['B01003_E001'],'1000')
 def test_census_missing_values(self):
  self.assertIsNone(p.numeric('-666666666'))
  self.assertIsNone(p.numeric(None))
  self.assertEqual(p.numeric('0'),0)
 def test_county_join_does_not_assign_legislators(self):
  snapshot={'layers':{'counties':{'data':{'features':[{'properties':{'NAME':'Harvey County','GEOID':'20079'}}]}}}}
  record={'id':'one','county':'Harvey','kind':'policy','lat':38,'lon':-97}
  result=p.join_counties(snapshot,{'records':[record]})[0]
  self.assertEqual(result['county_geoid'],'20079')
  self.assertNotIn('house_district',result)
  self.assertNotIn('county_geoid',record)
 def test_unknown_county_is_unmatched(self):
  self.assertIsNone(p.join_counties({}, {'records':[{'county':'Unknown'}]})[0]['county_geoid'])
 def test_svg_labels_generalization_and_escapes_names(self):
  svg=p.svg_map({},[{'lon':-97,'lat':38,'kind':'policy','name':'<example>','status':'Proposed'}])
  self.assertIn('&lt;example&gt;',svg)
  self.assertIn('Generalized locations',svg)

if __name__=='__main__':unittest.main()
