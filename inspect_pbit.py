import zipfile, json, io, os, datetime

outdir = r'c:\v1-tbtopb\bi-migrate-ai\backend\outputs'
files = [f for f in os.listdir(outdir) if f.endswith('.zip') and not f.startswith('_')]
files.sort(key=lambda f: os.path.getmtime(os.path.join(outdir, f)), reverse=True)

print('Latest 3 output files:')
for fname in files[:3]:
    mtime = os.path.getmtime(os.path.join(outdir, fname))
    dt = datetime.datetime.fromtimestamp(mtime).strftime('%H:%M:%S')
    p = os.path.join(outdir, fname)
    with zipfile.ZipFile(p) as z:
        names = z.namelist()
        has_pbit = 'report.pbit' in names
        has_err = any('ERROR' in n for n in names)
        print(f'  {fname} [{dt}] pbit={has_pbit} error_txt={has_err}')
        if has_pbit:
            pbit_data = z.read('report.pbit')
            with zipfile.ZipFile(io.BytesIO(pbit_data)) as pz:
                inner = pz.namelist()
                print(f'    pbit parts: {inner}')
                raw = pz.read('DataModelSchema')
                if raw[:2] == b'\xff\xfe':
                    raw = raw[2:]
                dm = json.loads(raw.decode('utf-16-le'))
                model = dm['model']
                print(f'    defaultMode={model.get("defaultMode")}')
                print(f'    discourageImplicitMeasures={model.get("discourageImplicitMeasures")}')
                for t in model['tables']:
                    cols = len(t.get('columns', []))
                    meas = len(t.get('measures', []))
                    lt = t.get('lineageTag', 'MISSING')
                    print(f'    table={repr(t["name"])} cols={cols} measures={meas} lineageTag={lt[:8] if lt!="MISSING" else "MISSING"}')
                    for part in t.get('partitions', []):
                        expr = part.get('source', {}).get('expression', [])
                        line1 = (expr[1] if isinstance(expr, list) and len(expr) > 1 else expr)
                        print(f'      M: {repr(str(line1)[:100])}')
                    # Check column lineageTags
                    for col in t.get('columns', [])[:2]:
                        clt = col.get('lineageTag', 'MISSING')
                        print(f'      col={repr(col["name"])} dt={col.get("dataType")} lineageTag={clt[:8] if clt!="MISSING" else "MISSING"}')
        elif has_err:
            err_file = next(n for n in names if 'ERROR' in n)
            err_text = z.read(err_file).decode('utf-8')
            print(f'    PBIT ERROR: {err_text[:300]}')
