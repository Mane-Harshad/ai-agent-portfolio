"""Pure spreadsheet parsing, validation and operational tools."""
import csv, io, zipfile, re, hashlib, json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from collections import Counter
from openpyxl import load_workbook
from pydantic import BaseModel, Field, ConfigDict

FIELDS='record_id sku product_name category supplier current_stock reorder_level maximum_stock unit_cost purchase_order_id ordered_quantity received_quantity expected_delivery order_status last_updated'.split()
REQUIRED=FIELDS
NUMBERS=['current_stock','reorder_level','maximum_stock','unit_cost','ordered_quantity','received_quantity']
STATUSES=['Pending','In transit','Completed','Cancelled']
RULES={'out_of_stock':True,'low_inventory':True,'overstock':True,'overdue_delivery':True,'order_consistency':True,'stale_record':True}
class Config(BaseModel):
    model_config=ConfigDict(extra='forbid')
    reporting_date: date
    workflow: str='full'
    rules: dict[str,bool]=Field(default_factory=lambda: RULES.copy())
    grace_days:int=Field(0,ge=0,le=90)
    overstock_percent:int=Field(100,ge=100,le=200)
    stale_days:int=Field(30,ge=1,le=365)
    def checked(self):
        if self.workflow not in ('full','inventory','procurement','quality') or set(self.rules)!=set(RULES): raise ValueError('Invalid workflow or rules.')
        return self

def digest(v): return hashlib.sha256(json.dumps(v,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def normal(v):
    if v is None:return ''
    if isinstance(v,datetime):return v.date().isoformat() if v.time()==datetime.min.time() else v.isoformat()
    if isinstance(v,date):return v.isoformat()
    return str(v).strip()
def read_sheet(raw,filename,sheet=None,mapping=None,*,max_rows=5000,max_columns=100,max_expanded=35_000_000):
    if len(raw)>5_000_000:raise ValueError('Maximum upload size is 5 MB.')
    if filename.lower().endswith('.csv'):
        try:
            text=raw.decode('utf-8-sig'); reader=csv.reader(io.StringIO(text,newline=''),strict=True); matrix=[]
            for i,row in enumerate(reader):
                if i>max_rows or len(row)>max_columns:raise ValueError("Spreadsheet exceeds supported dimensions.")
                matrix.append(row)
        except (UnicodeError,csv.Error):raise ValueError('Use a valid UTF-8 CSV file.') from None
        sheets=['CSV']; selected='CSV'
    elif filename.lower().endswith('.xlsx'):
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if len(z.infolist())>2000 or sum(i.file_size for i in z.infolist())>max_expanded:raise ValueError('Workbook expands beyond the permitted size.')
            wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=False,keep_links=False)
            try:
                sheets=wb.sheetnames; selected=sheet or sheets[0]; ws=wb[selected]
                if (ws.max_row or 0)>max_rows+1 or (ws.max_column or 0)>max_columns:raise ValueError(f'Maximum {max_rows:,} rows and {max_columns} columns.')
                matrix=[]
                for i,row in enumerate(ws.iter_rows()):
                    if i>max_rows or len(row)>max_columns:raise ValueError('Spreadsheet exceeds supported dimensions.')
                    matrix.append(['=FORMULA_NOT_ALLOWED' if c.data_type=='f' else normal(c.value) for c in row])
            finally:wb.close()
        except ValueError:raise
        except Exception:raise ValueError('Cannot read workbook or selected worksheet.') from None
    else:raise ValueError('Only .xlsx and .csv are supported.')
    if not matrix:raise ValueError('Spreadsheet is empty.')
    if len(matrix)>max_rows+1 or max(map(len,matrix))>max_columns:raise ValueError(f'Maximum {max_rows:,} rows and {max_columns} columns.')
    headers=[normal(h) for h in matrix[0]]
    if not all(headers) or len(set(headers))!=len(headers):raise ValueError('Column headings must be non-empty and unique.')
    if any(len(normal(v))>1000 for row in matrix for v in row):raise ValueError('Cell text exceeds 1,000 characters.')
    actual={f:(mapping or {}).get(f,next((h for h in headers if re.sub(r'[^a-z0-9]+','_',h.lower()).strip('_')==f),'')) for f in FIELDS}
    missing=[f for f,h in actual.items() if h not in headers]
    if len(set(actual.values())- {''})!=len([h for h in actual.values() if h]):raise ValueError('A source column cannot be mapped twice.')
    out={'filename':filename.split('/')[-1].split('\\')[-1],'sheet':selected,'sheets':sheets,'headers':headers,'mapping':actual,'missing':missing,'preview':[[normal(v) for v in r] for r in matrix[1:6]],'rows':[]}
    if missing:return out
    indices={f:headers.index(h) for f,h in actual.items()}
    for i,row in enumerate(matrix[1:],2):
        if not any(normal(v) for v in row):continue
        if len(row)>len(headers) and any(normal(v) for v in row[len(headers):]):raise ValueError(f'Row {i} contains values beyond the header.')
        out['rows'].append({'row':i,**{f:normal(row[j]) if j<len(row) else '' for f,j in indices.items()}})
    if not out['rows']:raise ValueError('No data records found.')
    return out

def number(s,integer=False):
    try:
        if not re.fullmatch(r'-?\d+(?:\.\d+)?',str(s)):raise ValueError
        d=Decimal(str(s)); assert d.is_finite() and 0<=d<=Decimal('1000000000')
        if integer and d!=d.to_integral_value():raise ValueError
        return int(d) if integer else d
    except (InvalidOperation,ValueError,AssertionError):raise ValueError('Expected a non-negative number' + (' (whole units)' if integer else '')) from None

def exception(r,kind,category,severity,field,observed,expected,action):
    return {'id':f"EX-{r['row']}-{kind}-{field}",'row':r['row'],'record_id':r['record_id'],'sku':r['sku'],'product':r['product_name'],'type':kind,'category':category,'severity':severity,'field':field,'observed':str(observed),'expected':str(expected),'action':action,'status':'Open','reason':'','history':[]}

def validate(rows):
    ex=[]; valid=[]; counts=Counter(r['record_id'] for r in rows if r['record_id'])
    for r in rows:
        errors=[]; parsed={**r}
        def flag(kind,f,expected):errors.append(exception(r,kind,'Data quality','High',f,r.get(f,''),expected,'Correct the source record and import again.'))
        for f in FIELDS:
            if r[f].startswith('='):flag('formula_cell',f,'Literal value; formulas are not evaluated')
        for f in ['record_id','sku','product_name','category','supplier','last_updated']:
            if not r[f]:flag('missing_value',f,'Required value')
        if r['record_id'] and counts[r['record_id']]>1:flag('duplicate_record','record_id','Unique identifier')
        for f in NUMBERS:
            if f in ('ordered_quantity','received_quantity') and not r['purchase_order_id'] and not r[f]:parsed[f]=0;continue
            if not r[f]:flag('missing_value',f,'Required numeric value');continue
            if r[f].startswith('='):continue
            try:parsed[f]=number(r[f],f!='unit_cost')
            except ValueError as e:flag('invalid_number',f,str(e))
        for f in ['expected_delivery','last_updated']:
            if f=='expected_delivery' and not r['purchase_order_id'] and not r[f]:parsed[f]=None;continue
            if not r[f]:
                if f!='last_updated':flag('missing_value',f,'Required date')
                continue
            if r[f].startswith('='):continue
            try:parsed[f]=date.fromisoformat(r[f]); assert len(r[f])==10
            except (ValueError,AssertionError):flag('invalid_date',f,'ISO date YYYY-MM-DD')
        if r['purchase_order_id'] and r['order_status'] not in STATUSES:flag('invalid_status','order_status','Pending, In transit, Completed or Cancelled')
        if not r['purchase_order_id'] and (r['order_status'] or r['expected_delivery'] or any(r[f] not in ('','0','0.0') for f in ('ordered_quantity','received_quantity'))):flag('missing_value','purchase_order_id','Order ID required when order data exists')
        if not errors and parsed['maximum_stock']<parsed['reorder_level']:flag('invalid_threshold','maximum_stock','At least reorder level')
        if errors:ex.extend(errors)
        else:valid.append(parsed)
    return valid,ex

def inventory(rows,c):
    out=[]
    for r in rows:
        q,lo,hi=r['current_stock'],r['reorder_level'],r['maximum_stock']
        def add(k,s,e,a):out.append(exception(r,k,'Inventory',s,'current_stock',q,e,a))
        if q==0 and c.rules['out_of_stock']:add('out_of_stock','Critical','Above zero','Review replenishment requirements.')
        elif 0<q<lo and c.rules['low_inventory']:add('low_inventory','Medium',f'At least {lo}','Review reorder quantity.')
        if q*100>hi*c.overstock_percent and c.rules['overstock']:add('overstock','Medium',f'At most {hi*c.overstock_percent/100:g}','Review purchasing and stock allocation.')
    return out

def deliveries(rows,c):
    out=[]
    for r in rows:
        if not r['purchase_order_id']:continue
        delta=(c.reporting_date-r['expected_delivery']).days
        if c.rules['overdue_delivery'] and r['order_status'] in ('Pending','In transit') and r['received_quantity']<r['ordered_quantity'] and delta>c.grace_days:
            out.append(exception(r,'overdue_delivery','Procurement','High','expected_delivery',r['expected_delivery'],f'No outstanding delivery past {c.grace_days} grace days','Confirm delivery status with the supplier.'))
    return out

def consistency(rows,c):
    out=[]
    if not c.rules['order_consistency']:return out
    for r in rows:
        if not r['purchase_order_id']:continue
        o,q,s=r['ordered_quantity'],r['received_quantity'],r['order_status']
        if q>o:out.append(exception(r,'excess_receipt','Procurement','High','received_quantity',q,f'At most {o}','Reconcile receipt and purchase order.'))
        if s=='Completed' and q<o:out.append(exception(r,'incomplete_delivery','Procurement','High','received_quantity',q,f'At least {o}','Reconcile completed order quantities.'))
        if s=='Cancelled' and q>0:out.append(exception(r,'cancelled_receipt','Procurement','High','received_quantity',q,'Zero','Review cancelled order receipt.'))
        if s in ('Pending','In transit') and o>0 and q==o:out.append(exception(r,'open_fully_received','Procurement','Medium','order_status',s,'Completed or reconcile order','Review order status.'))
    return out

def quality(rows,c):
    return [exception(r,'stale_record','Data quality','Low','last_updated',r['last_updated'],f'Updated within {c.stale_days} days','Review and refresh the source record.') for r in rows if c.rules['stale_record'] and (c.reporting_date-r['last_updated']).days>c.stale_days]

def metrics(rows,valid,ex):
    return {'records':len(rows),'valid':len(valid),'invalid':len(rows)-len(valid),'affected':len({e['row'] for e in ex}),'exceptions':len(ex),'severity':dict(Counter(e['severity'] for e in ex)),'category':dict(Counter(e['category'] for e in ex)),'stock_units':sum(r['current_stock'] for r in valid),'inventory_value':str(sum((r['current_stock']*r['unit_cost'] for r in valid),Decimal(0)).quantize(Decimal('.01'))),'open_orders':sum(bool(r['purchase_order_id']) and r['order_status'] in ('Pending','In transit') for r in valid)}
