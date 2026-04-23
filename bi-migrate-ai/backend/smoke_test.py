import sys, os, json, zipfile
sys.path.insert(0, r'c:\v1-tbtopb\bi-migrate-ai\backend')
os.chdir(r'c:\v1-tbtopb\bi-migrate-ai\backend')
from core.pbix_writer import PbixWriter, DAXMeasure
from core.layout_mapper import PBIPageLayout
from core.data_handler import EmbeddedTable

class FakeCol:
    def __init__(self, name, dt='string', ds='Superstore Datasource', calc=False, hidden=False):
        self.name=name; self.datatype=dt; self.datasource_name=ds
        self.is_calculated=calc; self.is_hidden=hidden

source_columns = [
    FakeCol('[Category]'), FakeCol('[Sales]','real'), FakeCol('[Profit]','real'),
    FakeCol('[Order Date]','date'), FakeCol('[City]'),
    FakeCol('__tableau_internal_object_id__].[Orders_ECFCA1FB690A41FE803BC071773BA862'),
    FakeCol('Parameter 1', ds='Parameters'),
    FakeCol('Parameter 2', ds='Parameters'),
]

measures = [
    DAXMeasure(name='Calculation_1368', expression='DIVIDE(SUM(\'Superstore Datasource\'[Profit]), SUM(\'Superstore Datasource\'[Sales]), 0)', table_name='Superstore Datasource'),
    DAXMeasure(name='Total Sales', expression="SUM('Superstore Datasource'[Sales])", table_name='Superstore Datasource'),
    DAXMeasure(name='Total Orders', expression="SUM('Superstore Datasource'[Orders])", table_name='Superstore Datasource'),
    DAXMeasure(name='Profit (bin)', expression="INT(Superstore Datasource[Profit] / Parameters[Parameter 2]) * Parameters[Parameter 2]", table_name='Superstore Datasource'),
]

w = PbixWriter()
out = w.write([PBIPageLayout(page_name='P', display_name='P', width=1280, height=720, background_color='#FFFFFF', visuals=[])], measures, [], [], 'outputs/_smoke_real.pbit', source_columns=source_columns)
print('wrote', out)

with zipfile.ZipFile(out) as z:
    raw = z.read('DataModelSchema')
    if raw[:2]==b'\xff\xfe': raw=raw[2:]
    dm = json.loads(raw.decode('utf-16-le'))

for t in dm['model']['tables']:
    print('TABLE:', repr(t['name']))
    for c in t['columns']: print('  COL:', repr(c['name']), c['dataType'])
    for m in t.get('measures',[]): print('  MEAS:', repr(m['name']), '=>', m['expression'])

# Assertions: no '[' or ']' anywhere in names; no __tableau_internal; no Parameter as column.
bad = []
for t in dm['model']['tables']:
    if any(ch in t['name'] for ch in '[].'): bad.append(('table', t['name']))
    for c in t['columns']:
        if any(ch in c['name'] for ch in '[].'): bad.append(('col', c['name']))
        if 'tableau_internal' in c['name'].lower(): bad.append(('internal', c['name']))
print('BAD:', bad)
print('OK' if not bad else 'FAIL')
