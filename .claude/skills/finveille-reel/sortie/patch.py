import json,os
D=os.path.dirname(os.path.abspath(__file__))+"/"
data=json.load(open(D+"data.json"))
CR={"PlayStation 5":"Osh33m (détourage Soberian), CC BY-SA 4.0, Wikimedia Commons","Nintendo Switch":"Evan-Amos, domaine public, Wikimedia Commons",
"ChatGPT":"Geekerwan, CC BY 3.0, Wikimedia Commons (puce Nvidia H100)","Tesla Model 3":"Steve Jurvetson, CC BY 2.0, Wikimedia Commons",
"iPhone":"Carl Berkeley, CC BY-SA 2.0, Wikimedia Commons"}
for d in data: d["cred"]=CR[d["name"]]
open(D+"race.html","w").write(open(D+("tpl.html" if os.path.exists(D+"tpl.html") else "sortie.html")).read().replace("__DATA__",json.dumps(data)))
