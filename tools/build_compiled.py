#!/usr/bin/env python3
"""Check admitted external compiler bytes offline, or explicitly reproduce them.

Verification never writes admission or fixture inputs and never downloads a tool.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'fixtures/compiled'
PRODUCT_SHA = '0007a716e9a126c116d30835f262d93c4c2f4886f324dfe483d97b4cc40e53a1'
ARCHIVE_SHA = '75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d'
COMPILER_SHA = 'bb6397b497438ce9e9d0d668fbfb42e777082f2b0af87ab06dec5ec928e19df5'
SOURCE_NAMES = ('start.s','caller.c','callee.c','link.ld','recipe.json','oracle.json')
FLAGS = 'cc -target powerpc-freestanding -mcpu=750 -mno-altivec -O2 -g0 -ffreestanding -fno-builtin -fno-stack-protector -fno-unwind-tables -fno-asynchronous-unwind-tables -fno-pic -fno-pie -fomit-frame-pointer -fno-lto -fno-optimize-sibling-calls -nostdlib -Wl,-T,link.ld -Wl,--build-id=none -Wl,--no-undefined -Wl,-z,max-page-size=4 -o fixture.elf start.s caller.c callee.c'.split()
RECIPE = {'schema':1,'argv':FLAGS,'environment':{'ZIG_GLOBAL_CACHE_DIR':'isolated/global','ZIG_LOCAL_CACHE_DIR':'isolated/local'},'libraries':[]}
ORACLE = {'schema':1,'ancestry':'Original source-level unsigned arithmetic, independent of producer and emulator: (x+5)+7+11 modulo 2^32. Literal inputs/results reviewed before execution.','cases':[{'input':6,'result':29},{'input':17,'result':40}],'entry':0x80003100,'idle':0x80003114,'mailbox':0x80004004,'retired':25,'initial_sp':0x80010000,'stack_reservation':[0x8000f000,0x80010010],'final_lr':0x8000310c}
RIGHTS = {
    'c_sources':'Original project-authored caller and callee; no external source or assets.',
    'startup_linker':'Original project-authored startup and linker script; no SDK/CRT/libogc.',
    'oracle':'Original independently reviewed source arithmetic and literal architectural expectations.',
    'producer':'Official Zig 0.17.1 development tool only; Zig MIT, bundled LLVM/Clang/LLD Apache-2.0 WITH LLVM-exception; archive retains component notices. Tool is not redistributed or installed by tests.',
    'linked_inputs':'Only start.s, caller.c and callee.c. No CRT, libc, compiler runtime, libraries or external assets; exact symbols and ELF records checked.',
    'output':'Generated from original inputs with no linked third-party runtime. Admitted solely for local validation; no project license, redistribution grant or publication selected.'}
TOOLCHAIN = {'release':'0.17.1','frontend':'clang version 22.1.8','host':'aarch64-macos','archive_url':'https://ziglang.org/download/0.17.1/zig-aarch64-macos-0.17.1.tar.xz','archive_size':54001240,'archive_sha256':ARCHIVE_SHA,'compiler_sha256':COMPILER_SHA,'authentication':'Official Zig published key; archive BLAKE2b-512 primary Ed25519 signature and trusted-comment signature verified with OpenSSL 3.6.3, tampered digest rejected. Reference minisign CLI unavailable. Historical acquisition evidence, not re-executed by offline checks.','key':'RWSGOq2NVecA2UPNdBUZykf1CCb147pkmdtYxgb3Ti+JO/wCYvhbAb/U'}

def sha(data): return hashlib.sha256(data).hexdigest()
def require(ok, reason):
    if not ok: raise ValueError(reason)
def strict(text):
    require(len(text)<=1024*1024,'compiled JSON size')
    def pairs(rows):
        d={}
        for k,v in rows:
            require(k not in d,'compiled duplicate JSON key'); d[k]=v
        return d
    def bad(_): raise ValueError('compiled nonfinite JSON')
    return json.loads(text,object_pairs_hook=pairs,parse_constant=bad)
def equal(a,b):
    return type(a) is type(b) and (set(a)==set(b) and all(equal(a[k],v) for k,v in b.items()) if isinstance(b,dict) else len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b)) if isinstance(b,list) else a==b)
def read(path, limit=1024*1024):
    with path.open('rb') as f: data=f.read(limit+1)
    require(len(data)<=limit,'compiled excessive file: '+path.name); return data

def elf_inventory(b):
    require(len(b)==796 and b[:16]==bytes.fromhex('7f454c46010201000000000000000000'),'compiled ELF identity')
    h=struct.unpack_from('>HHIIIIIHHHHHH',b,16)
    require(h==(2,20,1,0x80003100,52,516,0,52,32,2,40,7,5),'compiled ELF header')
    segments=[list(struct.unpack_from('>8I',b,52+i*32)) for i in range(2)]
    require(segments==[[1,116,0x80003100,0x80003100,104,104,5,4],[1,220,0x80004000,0x80004000,4,8,6,4]],'compiled ELF map')
    sections=[list(struct.unpack_from('>10I',b,h[5]+i*40)) for i in range(h[11])]
    # No runtime/dynamic/relocation sections; exact product hash additionally pins every byte.
    require([s[1] for s in sections]==[0,1,1,8,2,3,3],'compiled ELF section inventory')
    sym=sections[4]; strings=sections[sym[6]]
    require(sym[9]==16 and sym[5]%16==0,'compiled symbol table')
    table=b[strings[4]:strings[4]+strings[5]]; symbols=[]
    for off in range(sym[4],sym[4]+sym[5],16):
        n,v,z,info,other,index=struct.unpack_from('>IIIBBH',b,off)
        end=table.find(b'\0',n); require(0<=n<len(table) and end>=n,'compiled symbol name')
        name=table[n:end].decode('ascii'); symbols.append([name,v,z,info,other,index])
        require(index or not any((n,v,z,info,other)),'compiled undefined symbol')
    require([s[0] for s in symbols]==['','caller.c','callee.c','_start','compiled_caller','compiled_mailbox','compiled_idle','compiled_input','compiled_callee'],'compiled symbol inventory')
    words=list(struct.unpack_from('>26I',b,116))
    return {'segments':segments,'sections':sections,'symbols':symbols,'text_words':['%08x'%w for w in words],'libraries':[]}

NATIVE_REQUIRED = {'compiled_semantics','compiled_call_stack','compiled_runtime_input','compiled_lr_vectors','compiled_stack_vectors','compiled_invalid_forms','compiled_profile_compatibility','compiled_initial_reset','compiled_branch_edges','compiled_lr_fetch_sequence','compiled_stwu_boundaries','compiled_fault_atomicity','compiled_partial_reset','compiled_terminal_reset','compiled_refused_load_state','compiled_invalid_api_outputs','compiled_instance_isolation'}
CONTROL_REQUIRED = {'offline_identity','schema_types','duplicate_keys','source_recipe_drift','product_missing','product_drift','inventory_drift','rights_oracle_drift','unverified_rebuild','report_drift'}
def validate_report(obj, controls=False):
    required=CONTROL_REQUIRED if controls else NATIVE_REQUIRED
    require(type(obj) is dict and set(obj)==({'schema','cases'} if controls else {'ndebug','cases'}),'compiled report shape')
    require(type(obj['schema']) is int and obj['schema']==1 if controls else obj['ndebug'] is True,'compiled report mode')
    rows=obj['cases'];require(type(rows) is list and len(rows)==len(required),'compiled report inventory')
    names=[]
    for row in rows:
        require(type(row) is dict and set(row)=={'name','checks','status'},'compiled report case shape')
        require(type(row['name']) is str and row['name'] in required and row['name'] not in names,'compiled report case name')
        require(type(row['checks']) is int and row['checks']>0 and row['status']=='passed','compiled report case failed')
        names.append(row['name'])
    require(set(names)==required,'compiled report missing case')

def expected():
    b=read(FIXTURE/'fixture.elf')
    require(sha(b)==PRODUCT_SHA,'compiled product digest')
    require(equal(strict(read(FIXTURE/'recipe.json').decode()),RECIPE),'compiled recipe contract')
    require(equal(strict(read(FIXTURE/'oracle.json').decode()),ORACLE),'compiled oracle contract')
    return {'schema':1,'profile':'homebrew-flat-mem1-1','sources':{n:sha(read(FIXTURE/n)) for n in SOURCE_NAMES},'tool_script_sha256':sha(read(ROOT/'tools/build_compiled.py')),'toolchain':TOOLCHAIN,'recipe':RECIPE,'oracle':ORACLE,'rights':RIGHTS,'product':{'name':'fixture.elf','size':796,'sha256':PRODUCT_SHA,'inventory':elf_inventory(b)}}

def validate():
    require(equal(strict(read(FIXTURE/'admission.json').decode()),expected()),'compiled admission mismatch')
    return read(FIXTURE/'fixture.elf')
def generated(build): return build/'generated/compiled.elf',build/'generated/compiled_fixture.h'
def header(b):
    return ('/* Exact admitted external compiler bytes; no guest compilation here. */\nstatic const unsigned char compiled_fixture[] = {'+','.join('0x%02x'%x for x in b)+'};\n').encode()
def generation(build, create=False):
    (build/"compiled-proof.json").unlink(missing_ok=True)
    b=validate(); paths=generated(build)
    for p,data in zip(paths,(b,header(b))):
        if create:
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        else: require(read(p)==data,'compiled generated mismatch: '+p.name)

def prepare(build):
    paths=generated(build)
    fresh=not (build/'CMakeCache.txt').exists()
    if not fresh and not any(p.exists() for p in paths):
        # Enroll only a genuinely pre-compiled-target configured build. Once
        # the target exists, missing both outputs remains a missing-evidence error.
        rows=strict(read(build/'compile_commands.json').decode())
        require(type(rows) is list and all(type(row) is dict and type(row.get('file')) is str for row in rows),'compiled configured inventory')
        fresh=not any(Path(row['file']).name=='compiled_api.c' for row in rows)
    generation(build, fresh and not any(p.exists() for p in paths))

def run(argv,cwd,env):
    # Redirect output to a bounded-on-read file, avoiding unbounded captured pipes.
    with tempfile.TemporaryFile() as output:
        r=subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=output,stderr=subprocess.STDOUT,timeout=30)
        output.seek(0); text=output.read(65537)
    require(len(text)<=65536,'compiled producer excessive output')
    require(r.returncode==0,'compiled producer failed: '+text.decode(errors='replace'))
    return text.decode(errors='replace')
def rebuild(build,archive):
    validate(); started=time.perf_counter()
    require(archive.stat().st_size==54001240,'compiled unverified archive size')
    require(sha(read(archive,54001240))==ARCHIVE_SHA,'compiled unverified archive digest')
    with tempfile.TemporaryDirectory(prefix='gamecubicle-producer-') as tmp:
        work=Path(tmp); tool=work/'tool';tool.mkdir()
        with tarfile.open(archive,'r:xz') as tar:
            members=tar.getmembers()
            require(len(members)<=25000 and sum(m.size for m in members)<=600*1024*1024,'compiled archive resource limit')
            for m in members:
                p=Path(m.name)
                require(not p.is_absolute() and '..' not in p.parts and (m.isfile() or m.isdir()),'compiled unsafe archive member')
            tar.extractall(tool,members=members,filter='data')
        zig=tool/'zig-aarch64-macos-0.17.1/zig'
        require(sha(read(zig,400*1024*1024))==COMPILER_SHA,'compiled compiler identity')
        env={k:v for k,v in os.environ.items() if k not in ('CPATH','C_INCLUDE_PATH','CPLUS_INCLUDE_PATH','LIBRARY_PATH','CFLAGS','LDFLAGS','SDKROOT','MACOSX_DEPLOYMENT_TARGET')}
        env.update(ZIG_GLOBAL_CACHE_DIR=str(work/'global'),ZIG_LOCAL_CACHE_DIR=str(work/'local'))
        require(run([zig,'version'],work,env).strip()=='0.17.1','compiled compiler version')
        for n in ('start.s','caller.c','callee.c','link.ld'): shutil.copy2(FIXTURE/n,work/n)
        run([zig]+FLAGS,work,env)
        require(read(work/'fixture.elf')==read(FIXTURE/'fixture.elf'),'compiled rebuild byte mismatch')
    return {'status':'passed','archive_sha256':ARCHIVE_SHA,'product_sha256':PRODUCT_SHA,'seconds':time.perf_counter()-started,'guest_producer_invocations':1}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build-dir',type=Path,default=ROOT/'build')
    g=p.add_mutually_exclusive_group(required=True)
    for mode in ('check','generate','rebuild'):g.add_argument('--'+mode,action='store_true')
    p.add_argument('--archive',type=Path);a=p.parse_args();build=a.build_dir.resolve();receipt=build/('compiled-rebuild-proof.json' if a.rebuild else 'compiled-proof.json')
    (build/'compiled-proof.json').unlink(missing_ok=True)
    receipt.unlink(missing_ok=True)
    result={'status':'passed','mode':'offline','product_sha256':PRODUCT_SHA,'guest_producer_invocations':0}
    validate()
    if a.rebuild:
        require(a.archive is not None,'compiled explicit archive required');result=rebuild(build,a.archive)
    elif a.generate:generation(build,True)
    else:
        if any(x.exists() for x in generated(build)):generation(build)
    build.mkdir(parents=True,exist_ok=True);receipt.write_text(json.dumps(result,indent=2)+'\n')
    print('COMPILED_PROOF_PASS '+json.dumps(result,sort_keys=True))
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,subprocess.TimeoutExpired,tarfile.TarError,struct.error) as e:
        print('COMPILED_PROOF_FAIL: '+str(e),file=sys.stderr);sys.exit(1)
