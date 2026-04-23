import sys, os, json, zipfile
sys.path.insert(0, r'c:\v1-tbtopb\bi-migrate-ai\backend')
os.chdir(r'c:\v1-tbtopb\bi-migrate-ai\backend')
from core.pbix_writer import PbixWriter
from core.layout_mapper import PBIPageLayout, PBIVisual

vis_cfg = {
  "name":"v1","singleVisual":{"visualType":"columnChart",
    "projections":{"Category":[{"queryRef":"T.Category","active":True}],"Y":[{"queryRef":"T.Sales","active":True}]},
    "prototypeQuery":{"Version":2,"From":[{"Name":"t","Entity":"T","Type":0}],
      "Select":[
        {"Column":{"Expression":{"SourceRef":{"Source":"t"}},"Property":"Category"},"Name":"T.Category","NativeReferenceName":"Category"},
        {"Column":{"Expression":{"SourceRef":{"Source":"t"}},"Property":"Sales"},"Name":"T.Sales","NativeReferenceName":"Sales"}],},
    "vcObjects":{},"drillFilterOtherVisuals":True}}
page = PBIPageLayout(page_name="P", display_name="Dashboard 1", width=1280, height=720, background_color="#FFF",
  visuals=[PBIVisual(x=20,y=20,width=600,height=400,z_index=0,visual_config=vis_cfg)])

class FakeCol:
    def __init__(self, name, dt='string'):
        self.name=name; self.datatype=dt; self.datasource_name='T'; self.is_calculated=False; self.is_hidden=False
cols=[FakeCol('Category'), FakeCol('Sales','real')]

w = PbixWriter()
out = w.write([page], [], [], [], 'outputs/_smoke_render.pbit', source_columns=cols)
print('wrote', out)

with zipfile.ZipFile(out) as z:
    raw = z.read('Report/Layout')
    if raw[:2]==b'\xff\xfe': raw=raw[2:]
    lay = json.loads(raw.decode('utf-16-le'))
    raw2 = z.read('DataModelSchema')
    if raw2[:2]==b'\xff\xfe': raw2=raw2[2:]
    dm = json.loads(raw2.decode('utf-16-le'))

s = lay['sections'][0]
print('section name=', s.get('name'), 'displayOption=', s.get('displayOption'))
vc = s['visualContainers'][0]
print('vc keys:', sorted(vc.keys()))
print('has query:', 'query' in vc, 'has dataTransforms:', 'dataTransforms' in vc)

t = dm['model']['tables'][0]
m = t['partitions'][0]['source']['expression']
m_text = '\n'.join(m) if isinstance(m,list) else m
print('M expr:', m_text)
print('OK' if 'query' in vc and 'dataTransforms' in vc and s.get('name') and s.get('displayOption') is not None and ('{{' in m_text or 'Category' in m_text or 'Json.Document' in m_text) else 'FAIL')
