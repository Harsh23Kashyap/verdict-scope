"""Verify original seals and exact public case/grade projections."""
import json,gzip,importlib.util
from build_upgrade import ROOT,OUT,digest,originals
s=originals();f=json.loads((ROOT/'results/freeze.json').read_text())
for n,h in f['files'].items():assert digest(ROOT/n)==h,n
manifest=json.loads((OUT/'release-manifest.json').read_text());assert set(manifest)|{'release-manifest.json'}=={str(p.relative_to(OUT))for p in OUT.rglob('*')if p.is_file()}
for n,h in manifest.items():assert digest(OUT/n)==h,n
assert digest(OUT/'review-index.json')==digest(OUT/'original/data.json');d=json.loads((OUT/'review-index.json').read_text());spec=importlib.util.spec_from_file_location('projection',ROOT/'website/build.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
raw=[json.loads(line)for line in gzip.open(ROOT/'results/cases.jsonl.gz','rt')];prepared=json.loads((ROOT/'data/cases.json').read_text());assert [module.project_case(c,p)for c,p in zip(raw,prepared)]==d['cases'];assert len(raw)==330
print(json.dumps({'baseline_unchanged':len(s['files']),'scientific_seals':len(f['files']),'exact_episode_grades':3960,'runtime_files':len(manifest)+1}))
