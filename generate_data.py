"""Generate fictional demo data; no real Reliance records are included."""
import argparse
import csv
import random
from datetime import date,timedelta
from pathlib import Path
from preprocess_data import COLUMNS,DROP_COLUMNS


def generate(path, count=120):
    rng=random.Random(42)
    accounts=['Fictional Apex Materials','Fictional Cedar Packaging','Fictional Nova Films','Fictional Orbit Components']
    cities=['Indore','Mumbai','Pune','Ahmedabad']
    people=['Demo Employee A','Demo Employee B','Demo Employee C']
    summaries=['Customer reported stable demand for packaging film and steady capacity utilization.',
               'Customer raised concerns about delivery delays and requested a revised schedule.',
               'Discussed rising demand for protective packaging and possible new orders.',
               'Customer requested technical assistance with material quality and processing.',
               'Discussed pricing pressure and lower demand in the local market.']
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=COLUMNS+DROP_COLUMNS);w.writeheader()
        for i in range(count):
            city=cities[i%len(cities)]; person=people[i%len(people)];day=date(2025,1,1)+timedelta(days=i*2)
            dt=day.isoformat()+' 10:30:00'
            w.writerow(dict(visit_id=i+1,account_name=accounts[(i//4)%4],visit_date=dt,created_by=person,modified_by=person,
                sales_owner=person,accompanied_by='[]',associate='',location=city,sector='Polymer' if i%3 else 'Chemicals',
                division='Poly Vinyl Chloride' if i%3 else 'Specialty Chemicals',territory=city.upper(),visit_outcome=rng.choice(['Potential Customer','Follow Up','Existing Customer']),
                executive_summary=summaries[i%5],title='Customer visit',completion_status=0 if i%4==0 else 1,
                creation_date=dt,modification_date=dt,is_mobile=0,trigger_email_invite=0,is_exported=0))
    print(f'Generated {count} fictional visits at {path}')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',default='data/sample_visits.csv');p.add_argument('--count',type=int,default=120);a=p.parse_args();generate(a.output,a.count)
