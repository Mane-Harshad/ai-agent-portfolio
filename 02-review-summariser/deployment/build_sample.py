"""Build a fictional, manually annotated starter collection (not AI evaluation evidence)."""
import csv,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.preprocessing import normalize_row,fingerprint
from backend.analyser import aggregate,validate_draft
samples=[
('Friendly reception and a clean room.',9,[('Staff & service','positive','Friendly reception'),('Cleanliness & hygiene','positive','clean room')]),
('The room was noisy at night and the mattress was uncomfortable.',3,[('Room comfort','negative','noisy at night'),('Room comfort','negative','mattress was uncomfortable')]),
('Excellent breakfast but the check-in queue was slow.',7,[('Food & beverages','positive','Excellent breakfast'),('Booking & check-in','negative','check-in queue was slow')]),
('Convenient location near public transport.',9,[('Location & accessibility','positive','Convenient location near public transport')]),
('The bathroom was not clean.',3,[('Cleanliness & hygiene','negative','bathroom was not clean')]),
('Good value for the price and comfortable beds.',9,[('Price & value','positive','Good value for the price'),('Room comfort','positive','comfortable beds')]),
('The wireless internet disconnected frequently.',4,[('Facilities & amenities','negative','wireless internet disconnected frequently')]),
('Helpful staff but the room felt cramped.',6,[('Staff & service','positive','Helpful staff'),('Room comfort','negative','room felt cramped')]),
('Breakfast was served in the dining room.',5,[('Food & beverages','neutral','Breakfast was served in the dining room')]),
('Quick check-in and spotless bathroom.',10,[('Booking & check-in','positive','Quick check-in'),('Cleanliness & hygiene','positive','spotless bathroom')]),
('The price felt high for the facilities provided.',4,[('Price & value','negative','price felt high for the facilities provided')]),
('The pool was pleasant and the staff were attentive.',9,[('Facilities & amenities','positive','pool was pleasant'),('Staff & service','positive','staff were attentive')]),
]
rows=[]
for i,(txt,rating,aspects) in enumerate(samples,1):
    r=normalize_row({'review_text':txt,'rating':rating,'rating_scale':10,'property':'Fictional hotel sample'},i)
    labels={a[1] for a in aspects};s='mixed' if {'positive','negative'}<=labels else next(iter(labels))
    r.update(analysis={'sentiment':s,'aspects':[dict(theme=t,sentiment=v,evidence=e) for t,v,e in aspects]},draft=None,status='not drafted',revision=0);rows.append(r)
for i,draft in [(0,'Thank you for your feedback. We appreciate your kind comments about the reception and cleanliness.'),(1,'Thank you for sharing your experience. We are sorry that the noise and mattress comfort affected your stay.'),(2,'Thank you for your feedback. We appreciate your comments about breakfast and apologize for the wait at check-in.')]:
    rows[i].update(draft=validate_draft(draft),status='pending',revision=1)
insights={'summary':'The fictional reviews illustrate strengths in service and cleanliness alongside concerns about comfort and facilities. Mixed feedback shows why individual aspects matter.', 'strengths':[{'text':'Guests describe friendly or helpful staff.','review_ids':['R001','R008','R012']}], 'improvements':[{'text':'Room comfort deserves attention, including noise and mattress comfort.','review_ids':['R002','R008']}], 'actions':[{'text':'Consider inspecting room comfort and wireless connectivity.','review_ids':['R002','R007','R008']}]}
state={'reviews':rows,'metrics':aggregate(rows),'insights':insights,'privacy_confirmed':False,'fingerprint':fingerprint(rows),'property':rows[0]['property']}
(ROOT/'deployment/sample.json').write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
with (ROOT/'deployment/sample.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['review_text','rating','rating_scale','property'],extrasaction='ignore');w.writeheader();w.writerows(rows)
