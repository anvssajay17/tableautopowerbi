import zipfile, json, io, os

outdir = r'c:\v1-tbtopb\bi-migrate-ai\backend\outputs'
fname = '6dc4d59d-2e99-48a7-a354-085644e953b4.zip'
p = os.path.join(outdir, fname)

with zipfile.ZipFile(p) as z:
    pbit_data = z.read('report.pbit')

with zipfile.ZipFile(io.BytesIO(pbit_data)) as pz:
    # Check DataModelSchema table names
    raw = pz.read('DataModelSchema')
    if raw[:2] == b'\xff\xfe': raw = raw[2:]
    dm = json.loads(raw.decode('utf-16-le'))
    tmsl_tables = {t['name'] for t in dm['model']['tables']}
    print('TMSL table names:', tmsl_tables)
    print()

    # Check measures
    for t in dm['model']['tables']:
        for m in t.get('measures', []):
            print(f"Measure: {t['name']}[{m['name']}] = {m['expression'][:80]}")
    print()

    # Check Report/Layout for entity references
    raw_layout = pz.read('Report/Layout')
    if raw_layout[:2] == b'\xff\xfe': raw_layout = raw_layout[2:]
    layout = json.loads(raw_layout.decode('utf-16-le'))

    for sec in layout.get('sections', []):
        print(f"Section: {sec.get('displayName')}")
        for vc in sec.get('visualContainers', []):
            cfg = json.loads(vc.get('config', '{}'))
            sv = cfg.get('singleVisual', {})
            vtype = sv.get('visualType')
            pq = sv.get('prototypeQuery', {})
            frm = pq.get('From', [])
            sel = pq.get('Select', [])
            entities = [f.get('Entity') for f in frm]
            proj = sv.get('projections', {})
            print(f"  visual={vtype} entities={entities} projKeys={list(proj.keys())} selectCount={len(sel)}")
            # Check entity vs TMSL
            for entity in entities:
                if entity and entity not in tmsl_tables:
                    print(f"  *** ENTITY MISMATCH: '{entity}' not in TMSL tables {tmsl_tables}")
