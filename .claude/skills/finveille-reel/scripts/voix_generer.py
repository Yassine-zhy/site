import json, sys, torchaudio as ta, torch
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
O=sys.argv[1]
m=ChatterboxMultilingualTTS.from_pretrained(device='cpu', t3_model='v3')
for i,t in enumerate(json.load(open(O+'/script.json'))):
    torch.manual_seed(7)
    w=m.generate(t, language_id='fr', exaggeration=0.6, cfg_weight=0.4)
    ta.save(f'{O}/l{i}.wav', w, m.sr); print('line',i,w.shape[-1]/m.sr, flush=True)
print('ALLDONE')
