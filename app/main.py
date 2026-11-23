import json
import hashlib
import hmac
import time
from typing import Annotated
from fastapi import FastAPI, Depends, Header, HTTPException, Request
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.config import settings
from app.db import get_db
from app.models import Plan,Tenant,Subscription,StripeEvent
from app.services import meter,usage

app=FastAPI(title='FlyRank Usage Metering & Billing Engine',version='1.0.0')

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

def authorized(x_api_key: str | None = Depends(api_key_header)):
    if not x_api_key or x_api_key != settings.api_key:
        raise HTTPException(401, 'Valid X-API-Key required')

class GenerateInput(BaseModel):
    input_tokens: int = Field(ge=0,le=10_000_000)
    cached_input_tokens: int = Field(default=0,ge=0,le=10_000_000)
    output_tokens: int = Field(ge=0,le=10_000_000)
    reasoning_tokens: int = Field(default=0,ge=0,le=10_000_000)

    @model_validator(mode='after')
    def check_subsets(self):
        if self.cached_input_tokens>self.input_tokens: raise ValueError('cached input must be included in input tokens')
        if self.reasoning_tokens>self.output_tokens: raise ValueError('reasoning tokens must be included in output tokens')
        return self

@app.get('/health')
def health(): return {'status':'ok'}

@app.post('/tenants/{tenant_id}/generate',dependencies=[Depends(authorized)])
def generate(tenant_id:str, payload:GenerateInput, idempotency_key:Annotated[str,Header(min_length=1,max_length=128)], db:Session=Depends(get_db)):
    return meter(db,tenant_id,idempotency_key,payload.model_dump())

@app.get('/tenants/{tenant_id}/usage',dependencies=[Depends(authorized)])
def get_usage(tenant_id:str,db:Session=Depends(get_db)):
    return usage(db,tenant_id)

@app.post('/tenants/{tenant_id}/checkout',dependencies=[Depends(authorized)])
def checkout(tenant_id:str,db:Session=Depends(get_db)):
    import stripe
    tenant=db.get(Tenant,tenant_id)
    if not tenant: raise HTTPException(404,'Unknown tenant')
    if not settings.stripe_secret_key or not settings.stripe_pro_price_id: raise HTTPException(503,'Stripe test mode is not configured')
    if not settings.stripe_secret_key.startswith('sk_test_'): raise HTTPException(503,'Only Stripe test mode allowed')
    stripe.api_key=settings.stripe_secret_key
    try:
        session=stripe.checkout.Session.create(mode='subscription',line_items=[{'price':settings.stripe_pro_price_id,'quantity':1}],
            client_reference_id=tenant_id,metadata={'tenant_id':tenant_id},subscription_data={'metadata':{'tenant_id':tenant_id}},
            success_url=f'{settings.public_base_url}/docs?checkout=success',cancel_url=f'{settings.public_base_url}/docs?checkout=cancel')
        return {'checkout_url':session.url,'session_id':session.id}
    except stripe.StripeError:
        raise HTTPException(502,'Stripe checkout could not be created')

def sync_event(db:Session,event:dict):
    event_id=event.get('id')
    if not event_id or not event.get('type'): raise HTTPException(400,'Invalid Stripe event')
    if db.get(StripeEvent,event_id): return {'received':True,'duplicate':True}
    kind=event['type']; obj=event.get('data',{}).get('object',{})
    timestamp=int(event.get('created',0))
    if kind=='checkout.session.completed' and obj.get('mode')=='subscription':
        tenant_id=(obj.get('metadata') or {}).get('tenant_id') or obj.get('client_reference_id')
        tenant=db.get(Tenant,tenant_id) if tenant_id else None
        if tenant and obj.get('subscription'):
            sub=db.get(Subscription,tenant_id) or Subscription(tenant_id=tenant_id)
            if timestamp>=sub.last_event_created:
                sub.stripe_subscription_id=obj.get('subscription')
                sub.stripe_customer_id=obj.get('customer')
                sub.status='active'
                sub.last_event_created=timestamp
                tenant.plan_id='pro'
                db.add(sub)
    elif kind in ('customer.subscription.updated','customer.subscription.deleted','customer.subscription.created'):
        stripe_sub_id=obj.get('id')
        sub=db.scalar(select(Subscription).where(Subscription.stripe_subscription_id==stripe_sub_id)) if stripe_sub_id else None
        tenant_id=(obj.get('metadata') or {}).get('tenant_id')
        if not sub and tenant_id and db.get(Tenant,tenant_id):
            sub=db.get(Subscription,tenant_id) or Subscription(tenant_id=tenant_id)
        if sub and timestamp>=sub.last_event_created:
            tenant=db.get(Tenant,sub.tenant_id)
            status='canceled' if kind=='customer.subscription.deleted' else obj.get('status','incomplete')
            price_ids=[item.get('price',{}).get('id') for item in (obj.get('items',{}).get('data') or [])]
            valid_pro_price=settings.stripe_pro_price_id in price_ids if settings.stripe_pro_price_id else False
            sub.stripe_subscription_id=stripe_sub_id
            sub.stripe_customer_id=obj.get('customer')
            sub.status=status
            sub.last_event_created=timestamp
            tenant.plan_id='pro' if status in ('active','trialing') and valid_pro_price else 'free'
            db.add(sub)
    db.add(StripeEvent(id=event_id,kind=kind))
    db.commit()
    return {'received':True,'duplicate':False}

def verify_stripe_signature(payload: bytes, signature: str, secret: str) -> dict:
    """Stripe's official signed-payload format: HMAC_SHA256(f'{timestamp}.{raw_body}')."""
    try:
        parts = dict(part.split('=', 1) for part in signature.split(',') if '=' in part)
        timestamp = int(parts['t'])
        signatures = [part[3:] for part in signature.split(',') if part.startswith('v1=')]
        if abs(time.time() - timestamp) > 300 or not signatures:
            raise ValueError('Expired timestamp or missing signature')
        signed = str(timestamp).encode() + b'.' + payload
        expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
        if not any(hmac.compare_digest(expected, candidate) for candidate in signatures):
            raise ValueError('Signature mismatch')
        event = json.loads(payload)
        if not isinstance(event, dict): raise ValueError('Invalid event')
        return event
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise HTTPException(400, 'Invalid webhook signature or payload')

@app.post('/webhooks/stripe')
async def stripe_webhook(request:Request,db:Session=Depends(get_db)):
    if not settings.stripe_webhook_secret: raise HTTPException(503,'Stripe webhook secret not configured')
    payload=await request.body()
    event=verify_stripe_signature(payload,request.headers.get('stripe-signature',''),settings.stripe_webhook_secret)
    return sync_event(db,event)
