"""Export the contextual Kansas atlas as one self-contained review HTML file."""
import argparse,base64,json
from pathlib import Path

def build_preview(site_root:Path,output:Path):
 html=(site_root/'index.html').read_text()
 css=(site_root/'vendor/leaflet.css').read_text()+'\n'+(site_root/'atlas.css').read_text()
 js=(site_root/'vendor/leaflet.js').read_text()+'\n'+(site_root/'atlas.js').read_text()+'\n'+(site_root/'simulator.js').read_text()
 files=['Kansas_GIS_Snapshot.json','Kansas_Evidence_Register.json','Kansas_Enrichment.json','Kansas_Aquifers.geojson','Kansas_District_Context.json']
 data={f:json.loads((site_root/f).read_text()) for f in files}
 html=html.replace('<link rel="stylesheet" href="./vendor/leaflet.css"><link rel="stylesheet" href="./atlas.css">','<style>'+css+'</style>')
 bundle='<script id="previewData" type="application/json">'+json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')+'</script><script>'+js.replace('</script','<\\/script')+'</script>'
 html=html.replace('<script src="./vendor/leaflet.js"></script><script src="./atlas.js"></script><script src="./simulator.js"></script>',bundle)
 html=html.replace('<body>','<body><div style="padding:8px 24px;background:#eff6ff;color:#1e3a8a;font-size:13px">Saved review copy · geographic and policy dates remain independent. Street/satellite tiles require internet access.</div>',1)
 for filename,mime in [('county-summary.csv','text/csv'),('README.md','text/plain'),('Kansas_Atlas_Review.json','application/json'),('Kansas_Sources.json','application/json'),('vendor/leaflet-LICENSE.txt','text/plain')]:
  source=site_root/filename
  if source.exists():
   url='data:'+mime+';base64,'+base64.b64encode(source.read_bytes()).decode()
   html=html.replace('href="./'+filename+'"','href="'+url+'" download="'+Path(filename).name+'"')
 output.parent.mkdir(parents=True,exist_ok=True);output.write_text(html);print('Exported',output)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--site-root',type=Path,default=Path('public/kansas'));p.add_argument('--output',type=Path,default=Path('preview/Kansas_Atlas_Preview.html'));a=p.parse_args();build_preview(a.site_root,a.output)
