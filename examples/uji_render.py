"""Uji mesin tanpa Claude & tanpa TTS: render naskah contoh (aturan 1%) dengan file suara apa pun + Kartu Gaya acak.
   .venv/bin/python -m examples.uji_render suara.mp3   → data/uji/video.mp4"""
import json, os, random, shutil, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from engine import selaras as S, gaya as G, audio as A
from engine.motion import render as R

def main(audio):
    job = os.path.join(ROOT, "data", "uji"); shutil.rmtree(job, ignore_errors=True); os.makedirs(job)
    plan = json.load(open(os.path.join(ROOT, "examples", "contoh_plan.json")))
    wav = S.ke_wav(audio, os.path.join(job, "suara.wav"))
    lines = [l["text"] for l in plan["lines"]]
    words, how = S.waktu_audio(lines, wav)
    print("sinkron:", how)
    json.dump(plan, open(os.path.join(job, "plan.json"), "w"))
    json.dump({"words": words, "durasi": S.durasi(wav)}, open(os.path.join(job, "waktu.json"), "w"))
    k = G.buat_kartu("uji", ["motivasi"], rnd=random.Random()); json.dump(k, open(os.path.join(job, "kartu.json"), "w")); print(G.ringkas(k))
    v, tl = R.render_video(job, os.path.join(job, "visual.mp4"), progress=print)
    out = A.gabung(v, wav, os.path.join(job, "video.mp4"), tl["sfx"], tl["end"], musik=A.pilih_musik())
    print("selesai:", out)

if __name__ == "__main__":
    main(sys.argv[1])
