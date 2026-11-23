import os
os.environ['DATABASE_URL']='sqlite://'
os.environ['API_KEY']='test-api-key'
import pytest
from sqlalchemy.pool import StaticPool
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from app.db import Base,get_db
import app.models
from app.main import app
from app.models import Plan,Tenant,Subscription

@pytest.fixture
def db():
    engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session=sessionmaker(bind=engine,expire_on_commit=False)
    with Session() as s:
        s.add_all([Plan(id='free',api_quota=1000,token_quota=100000),Plan(id='pro',api_quota=10000,token_quota=1000000)])
        s.add_all([Tenant(id='demo',name='Test Demo',plan_id='free'),Tenant(id='other',name='Other',plan_id='free')])
        s.add_all([Subscription(tenant_id='demo',status='free'),Subscription(tenant_id='other',status='free')])
        s.commit()
    yield Session
    engine.dispose()

@pytest.fixture
def client(db):
    def override():
        with db() as session:yield session
    app.dependency_overrides[get_db]=override
    with TestClient(app) as c:yield c
    app.dependency_overrides.clear()
