import json, sys, wave
from piper import PiperVoice
from piper.config import SynthesisConfig
v=PiperVoice.load('/home/user/tts/vits-piper-vi_VN-vais1000-medium/vi_VN-vais1000-medium.onnx')
cfg=SynthesisConfig(length_scale=float(sys.argv[2]))
lines=json.load(open(sys.argv[1],encoding='utf-8')); out={}
for k,txt in lines.items():
    with wave.open(f'vo/{k}.wav','wb') as w:
        v.synthesize_wav(txt,w,syn_config=cfg)
    with wave.open(f'vo/{k}.wav') as w: out[k]=w.getnframes()/w.getframerate(); sr=w.getframerate()
json.dump(out,open('vo/dur.json','w'),indent=1); print(sr, {k:round(x,1) for k,x in out.items()}, round(sum(out.values()),1))
