"""Reproducible synthetic records; no real business or personal data."""
from datetime import date,timedelta
import random
from backend.core import FIELDS

def rows():
    rng=random.Random(42); products=['Wireless mouse','USB-C hub','Keyboard','Monitor stand','Laptop charger','Webcam','Headset','Desk lamp','Ethernet adapter','HDMI cable']
    out=[]
    for i in range(1,101):
        lo=rng.randint(12,25); hi=100; stock=rng.randint(lo,hi); order=40; recv=0; status='In transit'; delivery='2026-12-15'; updated='2026-12-01'; rid=f'INV{i:03}'
        if 1<=i<=5:stock=0
        if 6<=i<=13:stock=lo-5
        if 14<=i<=19:stock=hi+20
        if 20<=i<=27:delivery='2026-11-25'
        if 28<=i<=31:status='Completed';recv=20
        if 32<=i<=34:recv=45
        if 35<=i<=38:updated='2026-10-01'
        if i==39:stock=-5
        if i==40:delivery='not-a-date'
        if i==41:rid='INV042'
        if i==43:lo=''
        if i==44:hi=5
        if i==45:stock=0;delivery='2026-11-25'
        out.append([rid,f'SKU{i:03}',products[(i-1)%len(products)]+f' / {i:03}','Accessories' if i%2 else 'Electronics',f'Fictional Supplier {1+(i%5)}',stock,lo,hi,round(rng.uniform(8,90),2),f'PO{i:03}',order,recv,delivery,status,updated])
    return out
