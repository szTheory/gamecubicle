#!/usr/bin/env python3
"""Independent source-only oracle for the full authored GX stage and audio."""
import argparse
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))
import game_inputs
import game_reference
import game_gx_reference as gx

ROOT = game_inputs.ROOT
CONTRACT, EXPECTED, FREEZE = "fixtures/game-gx/contract.json", "fixtures/game-gx-stage/oracle.json", "fixtures/game-gx-stage/freeze.json"
PRE_OBSERVATION_FREEZE_SHA256 = "a3961a6bdc039c5da9577d85b27a9a816c509490e9bb3a8ab9a5613235f34d5e"
PRE_OBSERVATION_REFERENCE_SHA256 = "18094c9c88729a6201c9ae8274879993c1f0b231fdd9cd96ba223d0b44fcd02d"
FROZEN_ORACLE_SHA256 = "a58cc47acfc8a41cfb4b42cf924f6f616e247c2ae610513241d86bf3a399a101"
ROLES = [
 ("admitted_dol_identity", "fixtures/game-gx/fixture.dol"),
 ("admission", "fixtures/game-gx/admission.json"), ("rights", "fixtures/game-gx/rights.json"),
 ("gx_contract", CONTRACT), ("authored_guest", gx.SOURCE),
 ("game_contract", game_reference.CONTRACT_PATH), ("literal_tape", game_reference.TAPE_PATH),
 ("game_reference", "tools/game_reference.py"), ("game_inputs", "tools/game_inputs.py"),
 ("phase31_oracle", gx.EXPECTED), ("phase31_freeze", gx.FREEZE),
 ("phase31_reference", gx.REFERENCE), ("phase32_reference", "tools/game_gx_stage_reference.py"),
 ("phase32_oracle", EXPECTED),
]

def read(path, root=ROOT):
    return game_inputs.read_regular(path, game_inputs.MAX_JSON_BYTES, root=root)

def digest(data):
    return {"size_bytes":len(data), "sha256":hashlib.sha256(data).hexdigest()}

def derive(root=ROOT):
    # Keep the admitted prefix and all Phase31 identities under their existing checks.
    gx.check(root)
    contract = game_inputs.strict_json(read(CONTRACT, root))
    rules, tape = game_reference._load_inputs(root)
    # Reuse Phase31's checked prefix, then continue its pure iteration seam.
    prefix = gx.derive(root)
    setup, copy = gx._state_and_copy(contract)
    setup_bytes, copy_bytes = b"".join(setup), b"".join(copy)
    palette = {name:gx.gray_for_luma(value) for name,value in contract["palette"]["luma"].items()}
    renders = prefix["renders"][:]
    previous_xfb = bytes.fromhex(renders[-1]["xfb_yuyv_hex"])
    previous_vi = renders[-1]["vi"]
    state = game_reference._initial(rules)
    for event in tape["events"][:4]: state = game_reference._step(state,event,rules)
    vi, sic = rules["vi"],rules["si"]
    for index, cut in enumerate(tape["checkpoints"][5:], start=5):
        event=tape["events"][index-1]; state=game_reference._step(state,event,rules)
        field_start=vi["first_field_tick"]+(index-1)*vi["later_field_ticks"]
        si={"input_tick":event["tick"],"poll_tick":field_start+sic["poll_offset"],"port":event["port"],"connected":event["connected"],"stick_x":event["stick_x"],"a_pressed":event["a_pressed"],"rdst_mask":sic["rdst_mask"],"high_word":int.from_bytes(bytes((int(event["a_pressed"]),128,event["stick_x"]+128,128)),"big"),"low_word":0x80800000}
        args=[state[k] for k in ("paddle_x","ball_x","ball_y","score")]
        draws=list(gx._draw_regions(rules["board"],contract,palette,*args)); encoded=[gx._draw_packet(bounds,g) for _,bounds,g in draws]
        fifo=setup_bytes+b"".join(encoded)+copy_bytes
        rgb=gx._paint(draws,contract["geometry"]["width"],contract["geometry"]["height"]); xfb=gx._pack_xfb(rgb)
        tick=vi["first_field_tick"]+index*vi["later_field_ticks"]; latch=gx._vi(index,tick,contract)
        renders.append({"name":cut["name"],"args":args,"fifo_bytes_hex":fifo.hex(),"fifo_store_width":contract["fifo"]["access_bytes"],"fifo_command_count":len(setup)+len(draws)+len(copy),"mailbox":game_reference._mailbox(state),"si":si,"efb_rgb_hex":rgb.hex(),"xfb_yuyv_hex":xfb.hex(),"vi":latch,"before_copy":{"xfb_yuyv_hex":previous_xfb.hex(),"retained_vi":previous_vi},"after_copy":{"retained_vi":previous_vi,"efb_unchanged":True}})
        previous_xfb,previous_vi=xfb,latch
    game=game_reference.derive(rules,tape)
    audio=game["audio"]
    require(len(bytes.fromhex(audio["pcm_be_hex"]))==7296 and audio["end_serial"]==1824,"PCM source derivation length")
    require(renders[12]["name"]=="complete" and renders[12]["vi"]["latch_tick"]==17003844 and renders[12]["mailbox"]["words"][2:4]==[2,4],"sample 12 complete anchor")
    require(renders[14]["name"]=="complete_settled" and renders[14]["vi"]["latch_tick"]==18486468 and renders[14]["mailbox"]["words"][1]==14,"sample 14 settled anchor")
    require(sum(1 for row in renders if row["mailbox"]["words"][3] in (3,4))==3,"three successful returns")
    pcm=bytes.fromhex(audio["pcm_be_hex"])
    segments=[]
    for name,start,end in (("complete",0,1680),("complete_settled",1680,1824)):
        block=next(b for b in audio["blocks"] if b["serial_start"]<=start<b["serial_end"])
        offset=(start-block["serial_start"])*4
        data=pcm[start*4:end*4]
        segments.append({"checkpoint":name,"generation":audio["generation"],"source_kind":rules["audio"]["source_kind"],"rate_numerator":rules["audio"]["rate_numerator"],"serial_start":start,"serial_end":end,"first_frame_tick":block["first_frame_tick"]+(start-block["serial_start"])*audio["ticks_per_frame"],"frame_count":end-start,"pcm_be_hex":data.hex()})
    require(segments[0]["pcm_be_hex"]+segments[1]["pcm_be_hex"]==audio["pcm_be_hex"],"segment PCM continuity")
    require(any(int.from_bytes(pcm[i:i+2],"big",signed=True) for i in range(0,len(pcm),4)),"PCM tone is nonzero")
    return {**prefix,"schema":"gamecubicle.game-gx-stage.expected.v1","renders":renders,"public_checkpoints":["boot","return_one","complete","complete_settled"],"audio":audio,"capture":{"source_kind":rules["audio"]["source_kind"],"generation":audio["generation"],"rate_numerator":audio["rate_numerator"],"ticks_per_frame":audio["ticks_per_frame"],"capacity_frames":16384,"oldest_serial":0,"end_serial":1824,"refusals":0,"loss":0,"segments":segments}}

def require(ok,msg):
    if not ok: raise game_reference.ReferenceError(msg)

def _freeze(root, expected):
    rows=[]
    for role,path in ROLES:
        data=expected if path==EXPECTED else read(path,root)
        rows.append({"role":role,"path":path,**digest(data)})
    return game_inputs.canonical_json({"schema":"gamecubicle.game-gx-stage.freeze.v1","inputs":rows,"chronology":{"phase31_prior_observations":["boot","return_one"],"phase32_new_observation_scope":["complete","complete_settled","audio_segments"],"model_observation_before_freeze":False,"freeze_metadata_refreshed_after_observation":True},"maintenance":{"prior_freeze_sha256":PRE_OBSERVATION_FREEZE_SHA256,"prior_reference_sha256":PRE_OBSERVATION_REFERENCE_SHA256,"oracle_sha256_unchanged":FROZEN_ORACLE_SHA256,"change":"The self-test temporary directory now uses tempfile.gettempdir().resolve(); source derivation and frozen oracle bytes are unchanged."},"rights":{"use":"local verification and storage","redistribution":"not authorized","publication":"not authorized","dol_bytes":"identity binding only"},"excluded_observations":["hardware output","third-party compatibility","host playback"]})

def check(root=ROOT):
    value=derive(root); raw=read(EXPECTED,root); require(raw==game_inputs.canonical_json(value),"oracle canonical bytes or derivation mismatch")
    freeze=read(FREEZE,root); require(freeze==_freeze(root,raw),"freeze identity or chronology mismatch")
    return value

def freeze_source():
    value=game_inputs.canonical_json(derive()); game_inputs.write_new(EXPECTED,value)
    try: game_inputs.write_new(FREEZE,_freeze(ROOT,value))
    except BaseException:
        (ROOT/EXPECTED).unlink()
        raise

class Controls(unittest.TestCase):
    def test_terminal_and_prefix(self):
        value=derive(); self.assertEqual(len(value["renders"]),15); self.assertEqual(value["renders"][:5],gx.check()["renders"])
        self.assertEqual(value["renders"][12]["mailbox"]["words"][2:4],[2,4]); self.assertEqual(value["renders"][14]["name"],"complete_settled")
        self.assertEqual(len(bytes.fromhex(value["audio"]["pcm_be_hex"])),7296)
        self.assertNotEqual(set(value["capture"]["segments"][0]["pcm_be_hex"]), {"0"})
        self.assertEqual([(x["checkpoint"],x["serial_start"],x["serial_end"]) for x in value["capture"]["segments"]], [("complete",0,1680),("complete_settled",1680,1824)])
    def test_bounded_identity_refusals(self):
        paths=set(path for _,path in ROLES); paths.add(FREEZE)
        paths.update(path for _,path,*_ in gx.SOURCE_ROLES)
        with tempfile.TemporaryDirectory(prefix="game-gx-stage-controls-",dir=Path(tempfile.gettempdir()).resolve()) as directory:
            root=Path(directory)
            for path in paths:
                target=root/path; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(read(path))
            self.assertEqual(check(root),check())
            target=root/EXPECTED; target.write_bytes(target.read_bytes()+b" ")
            with self.assertRaises(game_reference.ReferenceError): check(root)
            target.write_bytes(read(EXPECTED))
            (root/"fixtures/game-gx-stage/link.json").symlink_to(target)
            with self.assertRaises(game_inputs.InputError): read("fixtures/game-gx-stage/link.json",root)
            prior=root/"fixtures/game-gx/admission.json"; prior.write_bytes(prior.read_bytes()+b" ")
            with self.assertRaises(game_reference.ReferenceError): check(root)

if __name__=="__main__":
    parser=argparse.ArgumentParser(); group=parser.add_mutually_exclusive_group(required=True); group.add_argument("--check",action="store_true");group.add_argument("--self-test",action="store_true");group.add_argument("--freeze",action="store_true");args=parser.parse_args()
    if args.self_test:
        result=unittest.main(argv=[__file__,"-v"], exit=False)
        if not result.result.wasSuccessful(): sys.exit(1)
        print("GAME_GX_STAGE_REFERENCE_CONTROLS_PASS")
    else:
        if args.freeze: freeze_source()
        result=check(); print("GAME_GX_STAGE_REFERENCE_PASS renders=15 pcm_bytes=7296")
