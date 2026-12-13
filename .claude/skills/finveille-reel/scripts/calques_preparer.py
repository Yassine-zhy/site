# Écrit <dossier>/ov.html à partir du modèle calques.html : injecte timing.json (__TIMING__) et le début de
# chaque plan tiré de plans.json (__CUTS__). Usage : calques_preparer.py <dossier> <modele.html>
import sys,json
O=sys.argv[1].rstrip('/')+'/'; s=open(sys.argv[2]).read()
T=json.load(open(O+'timing.json')); P=json.load(open(O+'plans.json')); c=0; cuts=[]
for p in P: cuts.append(round(c,3)); c+=p[2]
open(O+'ov.html','w').write(s.replace('__TIMING__',json.dumps(T,ensure_ascii=False)).replace('__CUTS__',json.dumps(cuts)))
print('ov.html', len(T['words']),'mots', T['dur'],'s', len(cuts),'plans')
