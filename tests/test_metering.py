from sqlalchemy import select,func
from app.models import UsageEvent,Subscription,Tenant
from app.services import cost_micro_usd
H={'X-API-Key':'test-api-key'}
PAY={'input_tokens':100,'cached_input_tokens':20,'output_tokens':50,'reasoning_tokens':10}

def send(c,key='abc',payload=None,tenant='demo'):
    return c.post(f'/tenants/{tenant}/generate',headers={**H,'Idempotency-Key':key},json=payload or PAY)

def test_idempotent_and_hash_conflict(client,db):
    first=send(client); second=send(client)
    assert first.status_code==200 and first.json()==second.json()
    with db() as s:
        assert s.scalar(select(func.count()).select_from(UsageEvent))==1
    assert send(client,payload={**PAY,'input_tokens':101}).status_code==409

def test_quota_boundary(client,db):
    with db() as s:
        s.get(Tenant,'demo').plan_id='free'
        s.commit()
    # 999 0-token API calls (unique keys); the 1000th succeeds; the 1001st is rejected.
    zero={k:0 for k in PAY}
    for i in range(1000): assert send(client,str(i),zero).status_code==200
    blocked=send(client,'extra',zero)
    assert blocked.status_code==429
    assert blocked.json()['detail']['code']=='quota_exceeded'

def test_token_boundary_and_payment_required(client,db):
    assert send(client,'atlimit',{'input_tokens':100000,'cached_input_tokens':0,'output_tokens':0,'reasoning_tokens':0}).status_code==200
    assert send(client,'overflow',{'input_tokens':1,'cached_input_tokens':0,'output_tokens':0,'reasoning_tokens':0}).status_code==429
    with db() as s:
        s.get(Subscription,'demo').status='past_due';s.commit()
    assert send(client,'unpaid').status_code==402

def test_pricing_and_category_subsets(client):
    # (80*2 + 20*0.5 + 50*8) microUSD + 100 microUSD/API call = 670 microUSD.
    assert cost_micro_usd(100,20,50)==670
    assert send(client).json()['cost_micro_usd']==670
    stats=client.get('/tenants/demo/usage',headers=H).json()
    assert stats['cost_micro_usd']==670 and stats['ai_tokens']['used']==150
    assert send(client,'bad-cache',{'input_tokens':10,'cached_input_tokens':11,'output_tokens':0,'reasoning_tokens':0}).status_code==422
    assert send(client,'bad-reasoning',{'input_tokens':0,'cached_input_tokens':0,'output_tokens':3,'reasoning_tokens':4}).status_code==422

def test_tenant_isolation_and_auth(client):
    assert send(client).status_code==200
    assert client.get('/tenants/demo/usage',headers=H).json()['api_calls']['used']==1
    assert client.get('/tenants/other/usage',headers=H).json()['api_calls']['used']==0
    assert client.get('/tenants/demo/usage').status_code==401
    assert send(client,'x',tenant='doesnotexist').status_code==404
