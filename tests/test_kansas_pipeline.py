import importlib.util, unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('pipeline',Path(__file__).resolve().parents[1]/'scripts'/'build_kansas.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)

class PipelineTests(unittest.TestCase):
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
