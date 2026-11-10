#!/usr/bin/env python3
"""Build one original mnemonic fixture; this is not a general PPC toolchain."""
import argparse
import hashlib
import json
import platform
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "fixtures/original-dol.s"
GOLD = ROOT / "fixtures/original-dol-golden.json"
ADMISSION = ROOT / "fixtures/original-dol.json"
ORACLE = "Original independent arithmetic/path: sum(1..6)=21; 32 steps to idle; no hardware oracle."
RIGHTS = {
    "source": "Project-authored mnemonic source; no external firmware, games, SDK or runtime.",
    "tool": "Project-authored standard-library assembler and container writer; no copied tool source.",
    "expectations": "Separately authored literal instruction words, map and arithmetic/native assertions.",
    "bytes": "Generated solely from original project source for local validation.",
    "distribution": "Local validation only; no license, redistribution or publication grant inferred.",
}
COMMANDS = {"generate": "python3 tools/build_dol.py --build-dir build --generate",
            "check": "python3 tools/build_dol.py --build-dir build --check"}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def integer(text, lo, hi):
    if not re.fullmatch(r"-?(?:0x[0-9a-fA-F]+|[0-9]+)", text):
        raise ValueError("invalid literal")
    n = int(text, 0)
    if not lo <= n <= hi:
        raise ValueError("operand outside range")
    return n

def register(text):
    if not re.fullmatch(r"r(?:[0-9]|[12][0-9]|3[01])", text):
        raise ValueError("invalid register")
    return int(text[1:])

def assemble(text):
    if len(text.encode()) > 16384 or len(text.splitlines()) > 256:
        raise ValueError("fixture source cap exceeded")
    sections, labels, entry, bss = {}, {}, None, None
    section = None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        fields = line.split()
        if fields[0] in (".text", ".data") and len(fields) == 2:
            section = fields[0][1:]
            if section in sections:
                raise ValueError("duplicate section")
            sections[section] = [integer(fields[1], 0x80000000, 0x817fffff), []]
        elif fields[0] == ".entry" and len(fields) == 2 and entry is None:
            entry = fields[1]
        elif fields[0] == ".bss" and len(fields) == 3 and bss is None:
            bss = [integer(fields[1], 0x80000000, 0x817fffff), integer(fields[2], 1, 4096)]
        elif re.fullmatch(r"[a-z][a-z0-9_]*:", line) and section == "text":
            name = line[:-1]
            if name in labels:
                raise ValueError("duplicate label")
            labels[name] = sections[section][0] + len(sections[section][1])*4
        elif section and (not line.startswith(".") or line.startswith(".word ")):
            sections[section][1].append(line)
            if len(sections[section][1]) > 64:
                raise ValueError("fixture word cap exceeded")
        else:
            raise ValueError("unknown directive or layout")
    if set(sections) != {"text", "data"} or entry not in labels or bss is None:
        raise ValueError("incomplete fixture layout")
    result = {}
    for name, (address, lines) in sections.items():
        words = []
        for index, line in enumerate(lines):
            fields = line.replace(",", " ").split()
            op, args = fields[0], fields[1:]
            if op == ".word" and len(args) == 1:
                word = integer(args[0], 0, 0xffffffff)
            elif name != "text":
                raise ValueError("data requires .word")
            elif op in ("addi", "addis", "ori") and len(args) == 3:
                rt, ra = register(args[0]), register(args[1])
                imm = integer(args[2], -32768 if op == "addi" else 0, 65535 if op != "addi" else 32767)
                if op == "ori": rt, ra = ra, rt
                word = {"addi": 14, "addis": 15, "ori": 24}[op]<<26 | rt<<21 | ra<<16 | (imm & 65535)
            elif op == "add" and len(args) == 3:
                word = 31<<26 | register(args[0])<<21 | register(args[1])<<16 | register(args[2])<<11 | 266<<1
            elif op == "cmpwi" and len(args) == 2:
                word = 11<<26 | register(args[0])<<16 | (integer(args[1], -32768, 32767) & 65535)
            elif op in ("lwz", "stw") and len(args) == 2:
                match = re.fullmatch(r"(-?[0-9]+)\((r[0-9]+)\)", args[1])
                if not match: raise ValueError("invalid memory operand")
                word = (32 if op == "lwz" else 36)<<26 | register(args[0])<<21 | register(match[2])<<16 | (integer(match[1], -32768, 32767) & 65535)
            elif op in ("b", "bne") and len(args) == 1 and args[0] in labels:
                delta = labels[args[0]] - (address + index*4)
                bits = 26 if op == "b" else 16
                if delta % 4 or not -(1<<(bits-1)) <= delta < (1<<(bits-1)):
                    raise ValueError("branch range")
                word = (18<<26 if op == "b" else 16<<26 | 4<<21 | 2<<16) | (delta & ((1<<bits)-4))
            else:
                raise ValueError("unknown instruction or operand shape")
            words.append(word)
        if not words:
            raise ValueError("empty section")
        result[name] = (address, words)
    return result, labels[entry], bss

def product(text=None, format="dol"):
    sections, entry, bss = assemble(SOURCE.read_text() if text is None else text)
    code_addr, code = sections["text"]
    data_addr, data = sections["data"]
    code_bytes = b"".join(struct.pack(">I", w) for w in code)
    data_bytes = b"".join(struct.pack(">I", w) for w in data)
    if len(code_bytes) > 128:
        raise ValueError("fixed text payload extent exceeded")
    image = bytearray(384 + len(data_bytes))
    if format == "dol":
        for offset, value in {0:256, 0x1c:384, 0x48:code_addr, 0x64:data_addr,
                              0x90:len(code_bytes), 0xac:len(data_bytes),
                              0xd8:bss[0], 0xdc:bss[1], 0xe0:entry}.items():
            struct.pack_into(">I", image, offset, value)
    elif format == "elf":
        identity = b"\x7fELF\x01\x02\x01" + bytes(9)
        struct.pack_into(">16sHHIIIIIHHHHHH", image, 0, identity,2,20,1,entry,52,0,0,52,32,2,0,0,0)
        struct.pack_into(">IIIIIIII",image,52,1,256,code_addr,code_addr-0x80000000,len(code_bytes),len(code_bytes),5,4)
        struct.pack_into(">IIIIIIII",image,84,1,384,data_addr,data_addr-0x80000000,len(data_bytes),bss[0]+bss[1]-data_addr,6,4)
    else:
        raise ValueError("unknown fixture container")
    image[256:256+len(code_bytes)] = code_bytes
    image[384:] = data_bytes
    return bytes(image)

def validate_golden(image, golden=None):
    g = json.loads(GOLD.read_text()) if golden is None else golden
    layout = g["layout"]
    fields = {"text_offset":0, "text_address":0x48, "text_size":0x90,
              "data_offset":0x1c, "data_address":0x64, "data_size":0xac,
              "bss_address":0xd8, "bss_size":0xdc, "entry":0xe0}
    actual = {k:struct.unpack_from(">I", image, offset)[0] for k, offset in fields.items()}
    actual["size"] = len(image)
    if actual != layout:
        raise ValueError("independent layout mismatch")
    words = ["%08X" % struct.unpack_from(">I", image, i)[0] for i in range(256,316,4)]
    if words != g["words"] or list(struct.unpack_from(">III", image,384)) != g["data_words"]:
        raise ValueError("independent instruction/data golden mismatch")
    expected = {"mailbox_address":0x80004004,"mailbox":[21,21],"r3":0,"r4":21,
                "r6":21,"r7":0,"cr":0x20000000,"steps_to_idle":32,"idle_pc":0x80003138}
    if g["semantic"] != expected or not g.get("ancestry"):
        raise ValueError("independent semantic ancestry mismatch")

def validate_elf_golden(image, golden=None):
    g = json.loads(GOLD.read_text()) if golden is None else golden
    header = struct.unpack_from(">16sHHIIIIIHHHHHH",image)
    actual = {"identity":header[0].hex(),"type":header[1],"machine":header[2],
              "version":header[3],"entry":header[4],"phoff":header[5],"shoff":header[6],
              "flags":header[7],"ehsize":header[8],"phentsize":header[9],"phnum":header[10],
              "shentsize":header[11],"shnum":header[12],"shstrndx":header[13],
              "program_headers":[list(struct.unpack_from(">IIIIIIII",image,i)) for i in (52,84)],
              "size":len(image)}
    if actual != g["elf_layout"]:
        raise ValueError("independent ELF header/map mismatch")
    code = b"".join(struct.pack(">I",int(w,16)) for w in g["words"])
    data = b"".join(struct.pack(">I",w) for w in g["data_words"])
    if image[256:316]!=code or image[384:]!=data:
        raise ValueError("independent ELF payload mismatch")

def outputs(build):
    image = product()
    validate_golden(image)
    header = ("/* Original project-assembled fixture; generated bytes only. */\n"
              "static const unsigned char original_dol_bytes[] = {\n" +
              ",".join("0x%02x" % b for b in image) + "\n};\n").encode()
    elf = product(format="elf")
    validate_elf_golden(elf)
    elf_header = ("/* Original project-assembled ELF; generated bytes only. */\n"
                  "static const unsigned char original_elf_bytes[] = {\n" +
                  ",".join("0x%02x" % b for b in elf) + "\n};\n").encode()
    return {build/"generated/original-dol.dol":image,build/"generated/original_dol.h":header,
            build/"generated/original-homebrew.elf":elf,build/"generated/original_elf.h":elf_header}

def generation(build, write=False):
    for path, data in outputs(build).items():
        if write:
            path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(data)
        elif not path.is_file() or path.read_bytes()!=data:
            raise ValueError("homebrew artifact missing or changed: "+path.name)

def admission():
    return {"schema":1,"profile":"homebrew-flat-mem1-1",
            "sources":{str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (SOURCE,Path(__file__),GOLD)},
            "products":{"original-dol.dol":sha(product()),"original-homebrew.elf":sha(product(format="elf"))},
            "oracle":ORACLE,"rights":RIGHTS,"commands":COMMANDS,
            "reference_tools":{"python":platform.python_version(),"host":platform.system()+" "+platform.machine()}}

def validate_provenance(obj):
    if not isinstance(obj, dict): raise ValueError("malformed homebrew admission")
    current=admission()
    for field in ("schema","profile","sources","products","oracle","rights","commands"):
        if obj.get(field)!=current[field] or type(obj.get("schema")) is not int:
            raise ValueError("homebrew admission mismatch: "+field)
    tools=obj.get("reference_tools",{})
    if not isinstance(tools,dict) or set(tools)!={"python","host"} or any(not isinstance(v,str) for v in tools.values()) or not re.fullmatch(r"\d+\.\d+\.\d+",tools["python"]) or not re.fullmatch(r"(?:Darwin|Linux|Windows) (?:arm64|aarch64|x86_64|AMD64)",tools["host"]):
        raise ValueError("homebrew reference tool metadata")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir",type=Path,default=ROOT/"build")
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--generate",action="store_true")
    group.add_argument("--check",action="store_true")
    group.add_argument("--admit",action="store_true")
    args=parser.parse_args()
    if args.admit:
        validate_golden(product())
        validate_elf_golden(product(format="elf"))
        ADMISSION.write_text(json.dumps(admission(),indent=2)+"\n")
        print("Recorded homebrew fixture admission; review source/rights/oracle diff.")
    else:
        generation(args.build_dir.resolve(),args.generate)
        if args.check: validate_provenance(json.loads(ADMISSION.read_text()))
        print("PASS: original project-assembled DOL/ELF"+(" generation" if args.generate else " read-only admission"))

if __name__=="__main__":
    try: main()
    except (ValueError,OSError,KeyError,TypeError,struct.error) as exc:
        print("FAIL: "+str(exc),file=sys.stderr);sys.exit(1)
