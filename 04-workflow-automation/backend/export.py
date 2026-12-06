"""Approved snapshot exports. No spreadsheet formulas or external writes."""
import io,json
from datetime import date
from decimal import Decimal
from reportlab.graphics.shapes import Drawing, Rect, String
from xml.sax.saxutils import escape
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.pagesizes import A4

def safe(v):
    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')):return "'"+v
    return v

def status_counts(r):
    from collections import Counter
    return dict(Counter(e['status'] for e in r['exceptions']))

def guard(r):
    if not r.get('approved') or r['status']!='ready' or r.get('approved_revision')!=r['revision']:raise ValueError('Review and approve this report before export.')

SEVERITIES=('Critical','High','Medium','Low')
PALETTE=('#DC2626','#D97706','#2563EB','#94A3B8')
SCOPES={'full':'Complete operations review','inventory':'Inventory monitoring','procurement':'Procurement monitoring','quality':'Data quality audit'}

def scope(r):return SCOPES.get(r['config']['workflow'],r['config']['workflow'])
def report_date(r):
    d=date.fromisoformat(r['config']['reporting_date']);return f'{d.day} {d:%B %Y}'
def note_label(r):
    label='AI-assisted status note' if r['note_mode']=='ai' else 'Local status note'
    return 'Human-edited '+label.lower() if r.get('note_edited') else label
def finding_label(e):return 'Invalid numerical value' if e['type']=='invalid_number' else e['type'].replace('_',' ').capitalize()
def priority(r):
    by_id={e['id']:e for e in r['exceptions']};return [by_id[i] for i in r['note']['priority_ids']]
def coverage(r):
    selected=priority(r);omitted=sum(e['severity']=='Critical' for e in r['exceptions'])-sum(e['severity']=='Critical' for e in selected)
    return f"{len(selected)} selected of {r['metrics']['exceptions']} findings."+(f" Critical findings not shown: {omitted}." if omitted else "")+" The Excel report contains all findings."
def money(v):return f'{Decimal(str(v)):,.2f}'
def categories(m):return sorted(m['category'].items(),key=lambda kv:(-kv[1],kv[0]))
def sev_counts(m):return [(k,m['severity'].get(k,0)) for k in SEVERITIES]

def markdown(r):
    guard(r);m=r['metrics'];n=r['note']
    lines=['# Inventory & Procurement Status',f"Reporting date: {report_date(r)} | Scope: {scope(r)} | Run: {r['id']}",f"Dataset: {r['dataset']}"+(' (synthetic sample)' if r['synthetic'] else ''),note_label(r),'','## Operational snapshot',f"Records: {m['records']} | Valid: {m['valid']} | Affected: {m['affected']} | Exceptions: {m['exceptions']} | Critical: {m['severity'].get('Critical',0)}",f"Valid-row stock units: {m['stock_units']:,} | Inventory value (input currency): {money(m['inventory_value'])} | Open order records: {m['open_orders']}",'','## Status note',n['summary'],'','## Exception severity']
    lines += [f'- {k}: {v}' for k,v in sev_counts(m)]+['','## Exception categories']+[f'- {k}: {v}' for k,v in categories(m)]+['','## Priority findings',coverage(r)]
    for e in priority(r):lines.append(f"- {e['product']} ({e['sku']}) | Row {e['row']} | {finding_label(e)} | {e['severity']} | {e['status']} | {e['id']}")
    lines+=['','## Recommended actions']+['- '+a for a in n['actions']]+['','## Review status','; '.join(f'{k}: {status_counts(r).get(k,0)}' for k in ('Open','Acknowledged','Resolved','Dismissed')),'Review decisions do not change the source spreadsheet.','',f"Approved revision: {r['revision']} | {r.get('approved_at','')}"]
    return '\n'.join(lines)+'\n'

def xlsx(r):
    guard(r);w=Workbook();w.remove(w.active)
    def sheet(name,headers,rows):
        s=w.create_sheet(name);s.append(headers)
        for row in rows:s.append([safe(v) for v in row])
        for c in s[1]:c.fill=PatternFill('solid',fgColor='2563EB');c.font=Font(bold=True,color='FFFFFF');c.alignment=Alignment(wrap_text=True,vertical='center')
        s.row_dimensions[1].height=28;s.freeze_panes='A2';s.auto_filter.ref=s.dimensions
        for cells in s.columns:
            maxlen=max(len(str(c.value or '')) for c in cells);s.column_dimensions[get_column_letter(cells[0].column)].width=min(55,max(14,maxlen+2))
            for c in cells[1:]:c.alignment=Alignment(vertical='top',wrap_text=True)
        return s
    m=r['metrics'];summary=[('Run',r['id']),('Reporting date',report_date(r)),('Dataset',r['dataset']),('Data origin','Synthetic sample' if r['synthetic'] else 'Imported spreadsheet'),('Scope',scope(r)),('Note origin',note_label(r)),('Status note',r['note']['summary']),('Records inspected',m['records']),('Valid records',m['valid']),('Invalid records',m['invalid']),('Affected records',m['affected']),('Total exceptions',m['exceptions']),('Stock units (valid rows)',m['stock_units']),('Inventory value (input currency)',float(Decimal(m['inventory_value']))),('Open order records',m['open_orders'])]
    summary += [('Severity: '+k,v) for k,v in sev_counts(m)]+[('Category: '+k,v) for k,v in categories(m)]+[('Review status: '+k,status_counts(r).get(k,0)) for k in ('Open','Acknowledged','Resolved','Dismissed')]+[('Priority finding coverage',coverage(r))]
    summary += [(f'Priority finding {i+1}',f"{e['product']} ({e['sku']}) | Row {e['row']} | {finding_label(e)} | {e['severity']} | {e['status']} | {e['id']}") for i,e in enumerate(priority(r))]
    summary += [(f'Recommended action {i+1}',a) for i,a in enumerate(r['note']['actions'])]+[('Approved revision',r['revision']),('Approved at (UTC)',r.get('approved_at',''))]
    s=sheet('Summary',['Metric','Value'],summary);s.column_dimensions['A'].width=34;s.column_dimensions['B'].width=78
    import math
    for row in s.iter_rows(min_row=2):
        a,b=row;label=str(a.value);s.row_dimensions[a.row].height=max(21,15*math.ceil(len(str(b.value or ''))/65)+8)
        if label.startswith(('Severity:','Category:','Review status:','Priority finding','Recommended action')):a.fill=PatternFill('solid',fgColor='EFF6FF');a.font=Font(color='1D4ED8',bold=True)
        if label=='Inventory value (input currency)':b.number_format='#,##0.00'
    fields=['id','row','record_id','sku','product','category','type','severity','field','observed','expected','action','status','reason']
    for name,ex in [('Exceptions',r['exceptions']),('Data quality',[e for e in r['exceptions'] if e['category']=='Data quality'])]:sheet(name,fields,[[e.get(k,'') for k in fields] for e in ex])
    sheet('Rules',['Setting','Value'],[(k,json.dumps(v) if isinstance(v,dict) else v) for k,v in r['config'].items()])
    fields=['tool','origin','status','duration_ms','reused','result_count','error'];sheet('Execution history',fields,[[e.get(k) for k in fields] for e in r['trace']])
    sheet('Review history',['Event','Details'],[(h['action'],json.dumps(h,ensure_ascii=False)) for h in r['history']])
    b=io.BytesIO();w.save(b);w.close();return b.getvalue()

def pdf(r):
    guard(r);b=io.BytesIO();styles=getSampleStyleSheet()
    blue=colors.HexColor('#2563EB');ink=colors.HexColor('#0F172A');muted=colors.HexColor('#475569');line=colors.HexColor('#E2E8F0');tint=colors.HexColor('#EFF6FF')
    styles.add(ParagraphStyle(name='LabelBlue',fontName='Helvetica-Bold',fontSize=8,textColor=blue,spaceAfter=5,leading=11))
    styles.add(ParagraphStyle(name='Meta',fontName='Helvetica',fontSize=8.5,leading=11.5,textColor=muted,spaceAfter=2))
    styles.add(ParagraphStyle(name='KPI',fontName='Helvetica-Bold',fontSize=23,leading=27,textColor=blue,spaceAfter=0))
    styles.add(ParagraphStyle(name='Cell',fontName='Helvetica',fontSize=8.4,leading=11,textColor=ink))
    styles.add(ParagraphStyle(name='CellHead',fontName='Helvetica-Bold',fontSize=8.4,leading=11,textColor=ink))
    styles['Title'].fontSize=23;styles['Title'].leading=27;styles['Title'].textColor=ink;styles['Title'].alignment=0;styles['Title'].spaceAfter=6
    styles['Heading2'].fontSize=12;styles['Heading2'].leading=15;styles['Heading2'].textColor=ink;styles['Heading2'].spaceBefore=9;styles['Heading2'].spaceAfter=4
    styles['BodyText'].fontSize=9.5;styles['BodyText'].leading=13;styles['BodyText'].spaceAfter=3;styles['BodyText'].textColor=ink
    def p(t,s='BodyText'):return Paragraph(escape(str(t)),styles[s])
    m=r['metrics'];n=r['note'];width=A4[0]-84-12
    story=[p('WORKFLOW INTELLIGENCE / OPERATIONS REPORT','LabelBlue'),p('Inventory & Procurement Status','Title'),p(f"{report_date(r)} | {scope(r)} | Run {r['id']}",'Meta'),p(f"{r['dataset']}"+(' | Synthetic sample' if r['synthetic'] else ''),'Meta'),Spacer(1,8)]
    t=Table([[p(f'{v:,}','KPI') for v in [m['records'],m['exceptions'],m['severity'].get('Critical',0)]],[p(x,'Meta') for x in ['Records inspected','Exceptions detected','Critical issues']]],colWidths=[width/3]*3);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),tint),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),12),('TOPPADDING',(0,0),(-1,0),9),('BOTTOMPADDING',(0,-1),(-1,-1),8),('LINEAFTER',(0,0),(1,-1),3,colors.white)]));story+=[t,p('Operational status','Heading2'),p(n['summary'])]
    # Display compact bars with explicit zero values and stable severity order.
    def chart(items,title,palette):
        w=width/2-15;h=20+len(items)*17;d=Drawing(w,h);d.add(String(0,h-10,title,fontName='Helvetica-Bold',fontSize=10,fillColor=ink))
        for i,(label,value) in enumerate(items):
            y=h-25-i*17;d.add(String(0,y,label,fontName='Helvetica',fontSize=8,fillColor=muted));d.add(String(w,y,str(value),fontName='Helvetica-Bold',fontSize=8,fillColor=ink,textAnchor='end'));start=78;barwidth=max(1,w-start-20);d.add(Rect(start,y-1,barwidth,5,fillColor=line,strokeColor=None));
            if m['exceptions'] and value:d.add(Rect(start,y-1,barwidth*value/m['exceptions'],5,fillColor=colors.HexColor(palette[i%len(palette)]),strokeColor=None))
        return d
    charts=Table([[chart(sev_counts(m),'Exception severity',PALETTE),chart(categories(m),'Exception categories',('#2563EB',))]],colWidths=[width/2]*2);charts.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),0)]));story+=[charts,p('Priority findings','Heading2')]
    selected=priority(r)
    if selected:
        rows=[[p(x,'CellHead') for x in ('Product / source record','Finding','Severity / review')]]
        rows += [[p(f"{e['product']} ({e['sku']}) | Row {e['row']}",'Cell'),p(finding_label(e),'Cell'),p(f"{e['severity']} | {e['status']}",'Cell')] for e in selected]
        tbl=Table(rows,colWidths=[width*.48,width*.29,width*.23],repeatRows=1);tbl.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),tint),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F8FAFC')]),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),5),('LINEBELOW',(0,0),(-1,0),.5,line)]));story.extend([tbl,Spacer(1,3),p(coverage(r),'Meta')])
    else:story.append(p('No selected findings in scope.','Meta'))
    story.append(p('Recommended actions','Heading2'));story.extend(p('- '+a) for a in n['actions'])
    story.append(p('Operational totals','Heading2'))
    totals=[('Valid records',f"{m['valid']:,} / {m['records']:,}"),('Affected records',f"{m['affected']:,}"),('Stock units (valid rows)',f"{m['stock_units']:,}"),('Inventory value (input currency)',money(m['inventory_value'])),('Open order records',f"{m['open_orders']:,}"),('Resolved exceptions',f"{status_counts(r).get('Resolved',0)} / {m['exceptions']}")]
    rows=[[p(f'{label}: {value}','Cell') for label,value in totals[i:i+2]] for i in range(0,len(totals),2)];tbl=Table(rows,colWidths=[width/2]*2);tbl.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#F8FAFC')),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]));story.extend([tbl,Spacer(1,5),p('Review status: '+('; '.join(f'{k}: {status_counts(r).get(k,0)}' for k in ('Open','Acknowledged','Resolved','Dismissed'))),'Meta'),p(f"{note_label(r)} | Approved revision: {r['revision']}. Review decisions do not change the source spreadsheet.",'Meta')])
    def footer(c,d):
        c.setFillColor(blue);c.rect(0,A4[1]-5,A4[0],5,fill=1,stroke=0);c.setStrokeColor(line);c.line(42,39,A4[0]-42,39);c.setFillColor(muted);c.setFont('Helvetica',8);c.drawString(42,26,'Workflow Intelligence');c.drawRightString(A4[0]-42,26,f'Page {d.page}')
    SimpleDocTemplate(b,pagesize=A4,rightMargin=42,leftMargin=42,topMargin=33,bottomMargin=49).build(story,onFirstPage=footer,onLaterPages=footer);return b.getvalue()
