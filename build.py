"""Stage only the public application and its exact source receipt."""
import hashlib, json, shutil, subprocess
from pathlib import Path
root = Path(__file__).resolve().parent
out = root / 'public'
out.mkdir(exist_ok=True)
(out/'data').mkdir(exist_ok=True)
for name in ('index.html', 'data/discoveries.json'):
    shutil.copyfile(root/name, out/name)
revision = subprocess.check_output(['git','rev-parse','HEAD'], cwd=root, text=True).strip()
receipt = {'version':'0.3', 'sourceRevision':revision, 'files':{name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in ('index.html','data/discoveries.json')}}
(out/'release.json').write_text(json.dumps(receipt, indent=2)+'\n')
