#!/usr/bin/env python3
"""Offline mutation controls against the real fixture admission CLI."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import build_compiled as b

CASES=[]
def require(ok,reason):
    if not ok:raise ValueError(reason)
def report_controls():
    total=0
    for control,names in ((False,b.NATIVE_REQUIRED),(True,b.CONTROL_REQUIRED)):
        good={'schema':1} if control else {'ndebug':True}
        good['cases']=[{'name':n,'checks':1,'status':'passed'} for n in sorted(names)]
        b.validate_report(good,control)
        reordered=copy.deepcopy(good);reordered['cases'].reverse();b.validate_report(reordered,control)
        bad=[None,{},{'cases':[]}]
        for index in range(len(good['cases'])):
            x=copy.deepcopy(good);x['cases'].pop(index);bad.append(x)
        if not control:
            x=copy.deepcopy(good);x['cases']=[row for row in x['cases'] if row['name'] in {'compiled_semantics','compiled_call_stack','compiled_runtime_input','compiled_lr_vectors','compiled_stack_vectors','compiled_invalid_forms','compiled_profile_compatibility','compiled_initial_reset'}];bad.append(x)
        for field,value in (('checks',0),('checks',True),('checks',1.0),('status','skipped'),('status','failed'),('name','unknown')):
            x=copy.deepcopy(good);x['cases'][0][field]=value;bad.append(x)
        x=copy.deepcopy(good);x['cases'].pop();bad.append(x)
        x=copy.deepcopy(good);x['cases'][0]=x['cases'][1];bad.append(x)
        x=copy.deepcopy(good);x['extra']=1;bad.append(x)
        x=copy.deepcopy(good);x['schema' if control else 'ndebug']=True if control else 1;bad.append(x)
        for x in bad:
            try:b.validate_report(x,control)
            except ValueError:total+=1
            else:raise ValueError('compiled false report accepted')
    return total

def main():
    with tempfile.TemporaryDirectory(prefix='gamecubicle-compiled-controls-') as directory:
        root=Path(directory);fixture=root/'fixtures/compiled';fixture.mkdir(parents=True)
        tool=root/'tools/build_compiled.py';tool.parent.mkdir()
        shutil.copy2(b.ROOT/'tools/build_compiled.py',tool)
        for name in (*b.SOURCE_NAMES,'fixture.elf','admission.json'):shutil.copy2(b.FIXTURE/name,fixture/name)
        build=root/'build';receipt=build/'compiled-proof.json';build.mkdir()
        def invoke(mode='--check',extra=()):
            return subprocess.run([sys.executable,tool,'--build-dir',build,mode,*extra],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
        def refused(marker,mode='--check',extra=()):
            receipt.write_text('{"status":"passed"}')
            before=(fixture/'admission.json').read_bytes()
            p=invoke(mode,extra)
            require(p.returncode==1 and marker in p.stderr and not p.stdout and not receipt.exists(),'compiled refusal reason/receipt: '+marker+' '+p.stderr)
            require((fixture/'admission.json').read_bytes()==before,'compiled refusal mutated admission')
        def case(name,checks):CASES.append({'name':name,'checks':checks,'status':'passed'})
        p=invoke('--generate');require(p.returncode==0 and 'COMPILED_PROOF_PASS' in p.stdout,'compiled offline generate')
        require((build/'generated/compiled.elf').read_bytes()==(fixture/'fixture.elf').read_bytes(),'compiled copy identity')
        require(invoke().returncode==0,'compiled check')
        legacy=root/'legacy-build';legacy.mkdir();(legacy/'CMakeCache.txt').touch()
        (legacy/'compile_commands.json').write_text('[]')
        def prepare_probe():
            code='import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);import build_compiled as b;b.prepare(Path(sys.argv[2]))'
            return subprocess.run([sys.executable,'-c',code,str(tool.parent),str(legacy)],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
        require(prepare_probe().returncode==0,'compiled legacy enrollment')
        for path in (legacy/'generated/compiled.elf',legacy/'generated/compiled_fixture.h'):path.unlink()
        (legacy/'compile_commands.json').write_text(json.dumps([{'file':'tests/compiled_api.c'}]))
        require(prepare_probe().returncode!=0,'compiled missing-all silently regenerated')
        case('offline_identity',5)
        admission=fixture/'admission.json';original=admission.read_bytes();obj=json.loads(original)
        samples=[]
        for path in ((),('toolchain',),('rights',),('product',),('product','inventory'),('recipe',),('oracle',)):
            for kind in ('extra','missing','bool'):
                x=copy.deepcopy(obj);d=x
                for k in path:d=d[k]
                if kind=='extra':d['unexpected']=1
                elif kind=='missing':d.pop(next(iter(d)))
                else:d[next(iter(d))]=True
                samples.append(x)
        for x in samples:
            admission.write_text(json.dumps(x));refused('compiled admission mismatch')
        admission.write_bytes(original);case('schema_types',len(samples))
        admission.write_text(original.decode().replace('"schema": 1','"schema": 1, "schema": 1',1));refused('compiled duplicate JSON key')
        admission.write_text(original.decode().replace('"schema": 1','"schema": NaN',1));refused('compiled nonfinite JSON')
        admission.write_bytes(original);case('duplicate_keys',2)
        for name in ('start.s','caller.c','callee.c','link.ld','recipe.json','oracle.json'):
            p=fixture/name;data=p.read_bytes();p.write_bytes(data+b'\n')
            refused('compiled admission mismatch');p.write_bytes(data)
        data=tool.read_bytes();tool.write_bytes(data+b'\n');refused('compiled admission mismatch');tool.write_bytes(data)
        case('source_recipe_drift',7)
        for p in (fixture/'fixture.elf',build/'generated/compiled.elf',build/'generated/compiled_fixture.h'):
            data=p.read_bytes();p.unlink();refused(p.name);p.write_bytes(data)
        case('product_missing',3)
        for p in (fixture/'fixture.elf',build/'generated/compiled.elf',build/'generated/compiled_fixture.h'):
            data=p.read_bytes();p.write_bytes(data[:-1]+bytes([data[-1]^1]));refused('compiled product digest' if p.parent==fixture else 'compiled generated mismatch');p.write_bytes(data)
        # Mutated target/map/entry/zero-fill bytes must all invalidate pinned product.
        p=fixture/'fixture.elf';data=p.read_bytes()
        for offset in (4,5,18,24,60,100,220):
            changed=bytearray(data);changed[offset]^=1;p.write_bytes(changed);refused('compiled product digest')
        p.write_bytes(data);case('product_drift',10)
        for key,value in (('symbols',[]),('libraries',['libgcc']),('text_words',[]),('segments',[]),('sections',[])):
            x=copy.deepcopy(obj);x['product']['inventory'][key]=value;admission.write_text(json.dumps(x));refused('compiled admission mismatch')
        admission.write_bytes(original);case('inventory_drift',5)
        for group in ('rights','oracle'):
            x=copy.deepcopy(obj);x[group][next(iter(x[group]))]='unreviewed';admission.write_text(json.dumps(x));refused('compiled admission mismatch')
        admission.write_bytes(original);case('rights_oracle_drift',2)
        archive=root/'bad.tar.xz';archive.write_bytes(b'not an archive')
        product=(fixture/'fixture.elf').read_bytes();refused('compiled unverified archive size','--rebuild',('--archive',str(archive)))
        require((fixture/'fixture.elf').read_bytes()==product,'compiled rebuild mutated input');case('unverified_rebuild',2)
        case('report_drift',report_controls())
    result={'schema':1,'cases':CASES};b.validate_report(result,True);print(json.dumps(result));return 0
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,OSError,subprocess.TimeoutExpired) as e:print('COMPILED_CONTROLS_FAIL: '+str(e),file=sys.stderr);sys.exit(1)
