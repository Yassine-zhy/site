import json,os
D=os.path.dirname(os.path.abspath(__file__))+"/"
open(D+"race.html","w").write(open(D+"tpl.html").read().replace("__DATA__",json.dumps(json.load(open(D+"data.json")),ensure_ascii=False)))
