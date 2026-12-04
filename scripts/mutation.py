from pathlib import Path
import shutil, tempfile, subprocess
root=Path.cwd()
with tempfile.TemporaryDirectory() as tmp:
    dest=Path(tmp)/'copy'; shutil.copytree(root,dest,ignore=shutil.ignore_patterns('.git','node_modules','dist','evidence','__pycache__'))
    p=dest/'src/core/model.ts'; src=p.read_text(); old='energy-=d.generator.cost'
    # formatting independent
    import re
    changed,n=re.subn(r'energy\s*-=\s*d\.generator\.cost','energy += d.generator.cost',src,count=1)
    assert n==1, 'mutation target missing';p.write_text(changed)
    # Resolve the same locked dependencies without installing a second copy.
    (dest/'node_modules').symlink_to(root/'node_modules', target_is_directory=True)
    subprocess.run([root/'node_modules/.bin/tsc', '-p', dest/'tsconfig.json'], cwd=dest, check=True)
    result=subprocess.run(['node','--test','--test-name-pattern=generate deterministic','tests/core.test.mjs'],cwd=dest,capture_output=True,text=True)
    print(result.stdout); print(result.stderr); assert result.returncode!=0 and 'generate deterministic' in result.stdout and 'not ok' in result.stdout, 'mutation survived or wrong failure'
    print('MUTATION KILLED; temporary copy deleted')
