"""Development-only extraction of the published calculation and drawing library."""
import sys,shutil
from pathlib import Path
root=Path(__file__).resolve().parents[1]
base=Path(r'E:\吊装\publish-liftcalc\src\liftcalc')
dest=root/'engines/hoist/liftcalc'
for spec in ['__init__.py','data/schema.sql','data/pack/**/*.csv','data/pack/*.yaml','drawing/assets/crane_body.png',
             *[k+'/**/*.py' for k in ('core','codecheck','crane','data','drawing','geometry','lifting','report','services','fea','sections')]]:
    for file in base.glob(spec):
        target=dest/file.relative_to(base)
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(file,target)
sys.path.insert(0,str(dest.parent))
from liftcalc.data.importer import build_db
from liftcalc.data.repo import Repo
db=dest/'data/published.sqlite'
print(build_db(dest/'data/pack',db,'bundled'))
print(len(Repo(db).workbench_models()))
# src/hoist.py is maintained independently of the original desktop entry point.
