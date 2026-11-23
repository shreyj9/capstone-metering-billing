import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.config import PRICING
from app.models import Plan, Tenant, Subscription, UsageEvent, BackgroundJob


def month_window():
    now = datetime.now(timezone.utc)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = start.replace(year=start.year + 1, month=1) if start.month == 12 else start.replace(month=start.month + 1)
    return start, end


def cost_micro_usd(input_tokens, cached_input_tokens, output_tokens):
    # Cached tokens are a SUBSET of total input; reasoning tokens are a SUBSET of output.
    numerator = ((input_tokens - cached_input_tokens) * PRICING['input_per_million']
                 + cached_input_tokens * PRICING['cached_input_per_million']
                 + output_tokens * PRICING['output_per_million'])
    token_price = int((Decimal(numerator) / Decimal(1_000_000)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    return PRICING['api_call'] + token_price


def rollup(db: Session, tenant_id: str):
    start, end = month_window()
    result = db.execute(select(func.coalesce(func.sum(UsageEvent.api_calls),0), func.coalesce(func.sum(UsageEvent.charged_tokens),0), func.coalesce(func.sum(UsageEvent.cost_micro_usd),0)).where(UsageEvent.tenant_id==tenant_id, UsageEvent.occurred_at>=start, UsageEvent.occurred_at<end)).one()
    return tuple(map(int, result))


def usage(db: Session, tenant_id: str):
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise HTTPException(404, 'Unknown tenant')
    plan = db.get(Plan, tenant.plan_id)
    calls,tokens,cost = rollup(db, tenant_id)
    subscription = db.get(Subscription, tenant_id)
    return {'tenant_id': tenant_id, 'month':month_window()[0].strftime('%Y-%m'), 'plan':plan.id,
            'subscription_status': subscription.status if subscription else 'free',
            'api_calls':{'used':calls,'limit':plan.api_quota},
            'ai_tokens':{'used':tokens,'limit':plan.token_quota},
            'cost_micro_usd': cost, 'cost_usd': f'{Decimal(cost)/Decimal(1_000_000):.6f}'}


def _enqueue_threshold_alerts(db, tenant_id, plan, new_calls, new_tokens):
    for threshold in (80,100):
        if (new_calls * 100 >= plan.api_quota*threshold or new_tokens*100 >= plan.token_quota*threshold):
            period = month_window()[0].strftime('%Y-%m')
            existing = db.scalar(select(BackgroundJob.id).where(BackgroundJob.tenant_id==tenant_id,BackgroundJob.period==period,BackgroundJob.threshold==threshold))
            if not existing:
                db.add(BackgroundJob(tenant_id=tenant_id,period=period,threshold=threshold))


def meter(db:Session, tenant_id:str, idem_key:str, data:dict):
    # PostgreSQL tenant row lock serializes reads/updates of this tenant's quota.
    # SQLite's in-memory test path is single-writer; production uses PostgreSQL.
    tenant=db.scalar(select(Tenant).where(Tenant.id==tenant_id).with_for_update())
    if tenant is None: raise HTTPException(404, 'Unknown tenant')
    fingerprint=hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    existing=db.scalar(select(UsageEvent).where(UsageEvent.tenant_id==tenant_id, UsageEvent.idempotency_key==idem_key))
    if existing:
        if existing.request_hash != fingerprint:
            raise HTTPException(409, 'Idempotency key reused with different request body')
        return existing.response
    sub=db.get(Subscription,tenant_id)
    if sub and sub.status in ('past_due','unpaid','incomplete','paused'):
        raise HTTPException(402, {'code':'payment_required','message':'Subscription requires payment or reactivation'})
    plan=db.get(Plan,tenant.plan_id)
    calls,tokens,_=rollup(db,tenant_id)
    requested=data['input_tokens']+data['output_tokens']
    if calls+1>plan.api_quota or tokens+requested>plan.token_quota:
        raise HTTPException(429, {'code':'quota_exceeded','message':'Monthly API-call or token quota exceeded; upgrade or retry next month','used_calls':calls,'limit_calls':plan.api_quota,'used_tokens':tokens,'limit_tokens':plan.token_quota})
    price=cost_micro_usd(data['input_tokens'],data['cached_input_tokens'],data['output_tokens'])
    result={'accepted':True,'tenant_id':tenant_id,'idempotency_key':idem_key,'api_calls_billed':1,'tokens_billed':requested,'cost_micro_usd':price}
    db.add(UsageEvent(tenant_id=tenant_id,idempotency_key=idem_key,request_hash=fingerprint,api_calls=1,
        input_tokens=data['input_tokens'],cached_input_tokens=data['cached_input_tokens'],output_tokens=data['output_tokens'],reasoning_tokens=data['reasoning_tokens'],charged_tokens=requested,cost_micro_usd=price,response=result))
    _enqueue_threshold_alerts(db,tenant_id,plan,calls+1,tokens+requested)
    db.commit()
    return result
