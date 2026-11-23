import hmac
import hashlib
import json
import time
from app.main import sync_event
from app.models import Tenant,StripeEvent
from app.config import settings
from unittest.mock import patch
H={'X-API-Key':'test-api-key'}

def test_forged_stripe_webhook_rejected(client,db):
    with patch.object(settings,'stripe_webhook_secret','whsec_dummy'):
        r=client.post('/webhooks/stripe',content=b'{"id":"evt_forged"}',headers={'stripe-signature':'t=1,v1=bad'})
    assert r.status_code==400
    with db() as s: assert s.get(StripeEvent,'evt_forged') is None

def test_signed_checkout_event_is_idempotent_and_upgrades(client,db):
    evt={'id':'evt_1','created':1111111111,'type':'checkout.session.completed','data':{'object':{'mode':'subscription','metadata':{'tenant_id':'demo'},'subscription':'sub_123','customer':'cus_123'}}}
    with db() as s:
        assert sync_event(s,evt)['duplicate'] is False
        assert sync_event(s,evt)['duplicate'] is True
    stats=client.get('/tenants/demo/usage',headers=H).json()
    assert stats['plan']=='pro' and stats['api_calls']['limit']==10000
    with db() as s: assert s.get(Tenant,'demo').plan_id=='pro'

def test_subscription_change_and_cancel(client,db):
    with patch.object(settings,'stripe_pro_price_id','price_pro'):
        with db() as s:
            sync_event(s,{'id':'evt_start','created':50,'type':'checkout.session.completed','data':{'object':{'mode':'subscription','metadata':{'tenant_id':'demo'},'subscription':'sub_xyz'}}})
            sync_event(s,{'id':'evt_update','created':60,'type':'customer.subscription.updated','data':{'object':{'id':'sub_xyz','status':'active','items':{'data':[{'price':{'id':'price_pro'}}]}}}})
            assert s.get(Tenant,'demo').plan_id=='pro'
            sync_event(s,{'id':'evt_deleted','created':70,'type':'customer.subscription.deleted','data':{'object':{'id':'sub_xyz','status':'canceled','items':{'data':[]}}}})
            assert s.get(Tenant,'demo').plan_id=='free'
            # Old event cannot re-upgrade a canceled subscription.
            sync_event(s,{'id':'evt_old','created':65,'type':'customer.subscription.updated','data':{'object':{'id':'sub_xyz','status':'active','items':{'data':[{'price':{'id':'price_pro'}}]}}}})
            assert s.get(Tenant,'demo').plan_id=='free'

def test_valid_signed_webhook_and_replay(client,db):
    evt={'id':'evt_valid_signed','created':int(time.time()),'type':'checkout.session.completed','data':{'object':{'mode':'subscription','metadata':{'tenant_id':'demo'},'subscription':'sub_signed','customer':'cus_signed'}}}
    payload=json.dumps(evt).encode()
    timestamp=int(time.time())
    digest=hmac.new(b'whsec_test',str(timestamp).encode()+b'.'+payload,hashlib.sha256).hexdigest()
    headers={'stripe-signature':f't={timestamp},v1={digest}'}
    with patch.object(settings,'stripe_webhook_secret','whsec_test'):
        first=client.post('/webhooks/stripe',content=payload,headers=headers)
        second=client.post('/webhooks/stripe',content=payload,headers=headers)
    assert first.status_code==200 and first.json()['duplicate'] is False
    assert second.status_code==200 and second.json()['duplicate'] is True
    assert client.get('/tenants/demo/usage',headers=H).json()['plan']=='pro'
