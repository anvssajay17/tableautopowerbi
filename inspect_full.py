import zipfile, json, io, os

outdir = r'c:\v1-tbtopb\bi-migrate-ai\backend\outputs'
fname = '6dc4d59d-2e99-48a7-a354-085644e953b4.zip'
p = os.path.join(outdir, fname)

with zipfile.ZipFile(p) as z:
    pbit_data = z.read('report.pbit')

with zipfile.ZipFile(io.BytesIO(pbit_data)) as pz:
    # Inspect Connections
    conn_raw = pz.read('Connections')
    print("=== Connections ===")
    print(conn_raw.decode('utf-8'))
    print()
    
    # Inspect DataModelSchema for ALL columns
    raw = pz.read('DataModelSchema')
    if raw[:2] == b'\xff\xfe': raw = raw[2:]
    dm = json.loads(raw.decode('utf-16-le'))
    
    print("=== ALL columns in TMSL ===")
    for t in dm['model']['tables']:
        print(f"Table: {t['name']}")
        for col in t['columns']:
            print(f"  col: name={repr(col['name'])} dataType={col.get('dataType')} lineageTag={bool(col.get('lineageTag'))}")
    
    print()
    print("=== ALL measures ===")
    for t in dm['model']['tables']:
        for m in t.get('measures', []):
            print(f"  [{t['name']}] {m['name']} = {m['expression']}")
            print(f"    lineageTag={bool(m.get('lineageTag'))} formatString={repr(m.get('formatString'))}")
    
    print()
    print("=== model top-level keys ===")
    for k, v in dm['model'].items():
        if k != 'tables':
            print(f"  {k}: {repr(str(v)[:60])}")
