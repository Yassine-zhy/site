# Voix grave FinVeille : Chatterbox imite voix-ref-grave.wav (voix synthétique abaissée, pas une vraie personne).
# Usage : voix_generer.py <dossier> [indices "0,3"] ; écrit <dossier>/l<i>_<graine>.wav (graines 1 et 2).
import sys,json,os,torch,torchaudio as ta
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
O=sys.argv[1]; lines=json.load(open(O+'/script.json'))
idx=[int(x) for x in sys.argv[2].split(',')] if len(sys.argv)>2 else range(len(lines))
ref=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','voix-ref-grave.wav')
m=ChatterboxMultilingualTTS.from_pretrained(device='cpu', t3_model='v3')
for i in idx:
    for s in (1,2):
        torch.manual_seed(s)
        w=m.generate(lines[i],language_id='fr',audio_prompt_path=ref,exaggeration=0.45,cfg_weight=0.55,temperature=0.7)
        ta.save(f'{O}/l{i}_{s}.wav',w,m.sr); print('line',i,s,round(w.shape[-1]/m.sr,2),flush=True)
print('ALLDONE')
