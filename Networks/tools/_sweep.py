import sys,re,json
sys.path.insert(0,'.')
from streamlit.testing.v1 import AppTest
from components.quantum_computing import qc_content
pat=re.compile(r"\['|\('[\w+\-.]|\[\[|\{'|<function|\bNone\b|e\^\{|\\|\bnan\b|\binf\b")
out=[]
for a in range(4):
  for m in range(1,9):
    mid=f"QC{a}-M{m}"
    for s in qc_content.load_mission(mid)['stages']:
        code=f"import sys; sys.path.insert(0,'.')\nfrom components.quantum_computing import qc_content, qc_registry_adapter\nfrom components.quantum_computing.qc_stage_ui import render_stage\nst_=[x for x in qc_content.load_mission('{mid}')['stages'] if x['id']=='{s['id']}'][0]\nrender_stage(st_)"
        at=AppTest.from_string(code,default_timeout=60).run()
        texts=[e.value for e in at.markdown]+[e.value for e in at.caption]+[str(e.value) for e in at.text]+[w.value for w in at.warning]+[w.value for w in at.info]+[w.value for w in at.success]
        for t in texts:
            for mm in pat.finditer(t):
                out.append((s['id'],mm.group(0),t[max(0,mm.start()-40):mm.end()+60].replace('\n',' ')))
        if at.exception: out.append((s['id'],'EXC',str(at.exception[0].value)[:100]))
for o in out: print(o)
print(len(out))
