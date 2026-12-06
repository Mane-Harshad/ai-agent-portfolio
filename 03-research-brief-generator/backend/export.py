from io import BytesIO
from xml.sax.saxutils import escape,quoteattr
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,KeepTogether
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
import fitz
from decimal import Decimal
from collections import defaultdict
from .core import claim_text,verify_claim
from .research import evidence_for,source_for

def checked(p):
    if not p['claims'] or len(p['claims'])!=len(p['verification']) or not all(v['status']=='supported' for v in p['verification']) or not all(verify_claim(c,evidence_for(p))['status']=='matched' for c in p['claims']): raise ValueError('Resolve all verification issues before export')
    if not any(c['kind']!='qualitative' for c in p['claims']): raise ValueError('At least one numerical figure required')

def refs(p):
    es=evidence_for(p); ss=source_for(p); used=list(dict.fromkeys(es[e]['source_id'] for c in p['claims'] for e in c['evidence_ids'])); return es,ss,{s:i+1 for i,s in enumerate(used)}

def chart_claims(p):
    """Only compare explicit, exact, non-negative historical claims with identical scope."""
    groups=defaultdict(list)
    for c in p['claims']:
        if c['kind']=='historical' and c['qualifier']=='exact' and Decimal(c['value'])>=0:
            groups[(c['metric'],c['unit'],c['geography'])].append(c)
    for group in groups.values():
        if len(group)>=2 and len({c['period'] for c in group})==len(group) and max(Decimal(c['value']) for c in group)>0:
            return group[:3]
    return []

def pdf(p):
    checked(p); es,ss,idx=refs(p); buf=BytesIO(); doc=SimpleDocTemplate(buf,pagesize=A4,leftMargin=39,rightMargin=39,topMargin=43,bottomMargin=54)
    navy=colors.HexColor('#0F172A'); blue=colors.HexColor('#2563EB'); slate=colors.HexColor('#475569'); tint=colors.HexColor('#EFF6FF'); line=colors.HexColor('#E2E8F0')
    styles={k:ParagraphStyle(k,fontName=f,fontSize=size,leading=lead,textColor=c,spaceAfter=after) for k,f,size,lead,c,after in [('brand','Helvetica-Bold',10,14,blue,10),('title','Helvetica-Bold',25,30,navy,7),('meta','Helvetica',10,15,slate,10),('section','Helvetica-Bold',13,17,navy,6),('body','Helvetica',11,16,navy,7),('source','Helvetica',9,13,slate,5),('metric','Helvetica-Bold',17,21,blue,5),('label','Helvetica-Bold',10,14,navy,4),('period','Helvetica',9,12,slate,0)]}
    def para(t,k):return Paragraph(t,styles[k])
    def links(c):
        sids=list(dict.fromkeys(es[e]['source_id'] for e in c['evidence_ids']))
        return ' '.join(f'<link href={quoteattr(ss[s]["url"])} color="#2563EB">[{idx[s]}]</link>' for s in sids)
    def panel(c):
        q={'exact':'','approximate':'Approx. ','over':'Over ','under':'Under '}[c['qualifier']]
        return [para(escape(q+c['value']+' '+c['unit']),'metric'),para(escape(c['metric']),'label'),para(escape(c['geography']+' | '+c['period'])+' '+links(c),'period')]
    scope=p['scope']; story=[para('RESEARCH INTELLIGENCE  /  MARKET BRIEF','brand'),para(escape(scope['geography']+' | '+scope['topic']),'title'),para(escape(scope['period']+' | '+scope['objective']+' | '+scope['audience']),'meta'),Spacer(1,7)]
    # Feature historical snapshot and growth numbers without inventing new claims.
    featured=[c for c in p['claims'] if c['kind']=='historical' and c['section'] in ('Market snapshot','Growth')][:3]
    width=doc.width-12
    if featured:
        t=Table([[panel(c) for c in featured]],colWidths=[width/len(featured)]*len(featured));t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),tint),('BOX',(0,0),(-1,-1),.6,line),('INNERGRID',(0,0),(-1,-1),2,colors.white),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),12),('BOTTOMPADDING',(0,0),(-1,-1),12),('LEFTPADDING',(0,0),(-1,-1),11),('RIGHTPADDING',(0,0),(-1,-1),11)]));story.extend([t,Spacer(1,15)])
    chart=chart_claims(p)
    if chart:
        from reportlab.graphics.shapes import Drawing,Rect
        maximum=max(Decimal(c['value']) for c in chart)
        story.append(para('Historical comparison: '+escape(chart[0]['metric']),'section'))
        for c in chart:
            d=Drawing(width,10);d.add(Rect(0,2,width,7,fillColor=line,strokeColor=None));d.add(Rect(0,2,float(Decimal(c['value'])/maximum)*width,7,fillColor=blue,strokeColor=None))
            story.extend([para(escape(c['period']+': '+c['value']+' '+c['unit'])+' '+links(c),'period'),d])
        story.append(Spacer(1,9))
    for sec in ['Market snapshot','Growth','Opportunities','Risks','Outlook']:
        cs=[c for c in p['claims'] if c['section']==sec]
        if not cs:continue
        rows=[para(sec,'section')]+[para(escape(claim_text(c))+' '+links(c),'body') for c in cs]
        if sec=='Outlook':
            t=Table([[rows]],colWidths=[width]);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),tint),('BOX',(0,0),(-1,-1),.6,line),('TOPPADDING',(0,0),(-1,-1),10),('BOTTOMPADDING',(0,0),(-1,-1),6),('LEFTPADDING',(0,0),(-1,-1),12)]));story.extend([t,Spacer(1,10)])
        else: story.extend(rows+[Spacer(1,5)])
    story.append(para('Sources','section'))
    for s,n in idx.items():
        x=ss[s]; story.append(para(f'<link href={quoteattr(x["url"])} color="#2563EB">[{n}] {escape(x["publisher"]+" — "+x["title"]+" ("+x["published"]+")")}</link>','source'))
    story.append(para('Figures refer to the stated periods. Forecasts are not observed outcomes. Review original sources before relying on this brief.','source'))
    def page(canvas,doc):
        w,h=A4;canvas.setFillColor(blue);canvas.rect(0,h-5,w,5,fill=1,stroke=0);canvas.setStrokeColor(line);canvas.line(39,40,w-39,40);canvas.setFillColor(slate);canvas.setFont('Helvetica',8);canvas.drawString(39,27,'Research Intelligence  |  Source-linked market research');canvas.drawRightString(w-39,27,'01 / 01')
    doc.build(story,onFirstPage=page,onLaterPages=page); data=buf.getvalue()
    with fitz.open(stream=data,filetype='pdf') as f:
        if len(f)!=1: raise ValueError('Brief exceeds one page. Remove or shorten claims before approval.')
    return data

def markdown(p):
    checked(p); es,ss,idx=refs(p); q=p['scope']; lines=[f"# {q['geography']} | {q['topic']}",f"{q['period']} | {q['objective']}"]
    for sec in ['Market snapshot','Growth','Opportunities','Risks','Outlook']:
        cs=[c for c in p['claims'] if c['section']==sec]
        if cs:lines.extend(['',f'## {sec}'])
        for c in cs:
            sids=list(dict.fromkeys(es[e]['source_id'] for e in c['evidence_ids'])); links=' '.join(f'[{idx[s]}]({ss[s]["url"]})' for s in sids); lines.append('- '+claim_text(c)+' '+links)
    lines+=['','## Sources']+[f'- [{n}] [{ss[s]["publisher"]}: {ss[s]["title"]}]({ss[s]["url"]}) ({ss[s]["published"]})' for s,n in idx.items()]
    return '\n'.join(lines)+'\n'
