from app.db import SessionLocal
from app.models import Plan,Tenant,Subscription

def main():
    with SessionLocal.begin() as db:
        for plan_id,calls,tokens in [('free',1000,100_000),('pro',10_000,1_000_000)]:
            if not db.get(Plan,plan_id): db.add(Plan(id=plan_id,api_quota=calls,token_quota=tokens))
        db.flush()
        if not db.get(Tenant,'demo'): db.add(Tenant(id='demo',name='Demo Organization',plan_id='free'))
        db.flush()
        if not db.get(Subscription,'demo'): db.add(Subscription(tenant_id='demo',status='free'))
    print('Seeded plans (free, pro) and demo tenant')
if __name__=='__main__': main()
