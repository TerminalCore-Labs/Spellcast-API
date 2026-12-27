import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.pool import StaticPool
from app.integrations.alchemy import Base, get_db
from app.main import app
from fastapi.testclient import TestClient
from dev_utils.test_token import crer_token
import uuid as uuid_module
from uuid import uuid4  
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from app.config import AWS_S3_BUCKET
from app.models.spell import Spell, SpellGrimoire
from app.models.user import Users, UserSubscription
from app.models.user import Grimoire

@compiles(JSONB, 'sqlite')
def compile_jsonb_sqlite(type_, compiler, **kw):
    return 'JSON'

@compiles(ARRAY, 'sqlite')
def compile_array_sqlite(type_, compiler, **kw):
    return 'JSON'

test_user_id = uuid_module.uuid4()
test_grimoire_id= uuid_module.uuid4()

@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:",
                           connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    for table in Base.metadata.tables.values():
        table.schema = None
        for column in table.columns:
            if column.name=='role' and table.name=='users':
                column.server_default = None
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine)
    session = TestSession()
    yield session
    session.close()

@pytest.fixture
def client(db):
    def override_get_db():
        session = db
        try:
            yield session
        finally:
            session.close()
    app.dependency_overrides[get_db] = override_get_db
    test_client =TestClient(app)
    token = crer_token({'data': {'id':str(test_user_id)}})
    test_client.cookies.set('accessToken', token)
    yield test_client
    app.dependency_overrides.clear()

_original_bind_processor = PGUUID.bind_processor
_original_result_processor = PGUUID.result_processor

def _lenient_bind_processor(self, dialect):
    if dialect.name != 'sqlite':
        return _original_bind_processor(self, dialect)
    def process(value):
        return str(value) if value is not None else None
    return process

def _lenient_result_processor(self, dialect, coltype):
    if dialect.name != 'sqlite':
        return _original_result_processor(self, dialect, coltype)
    def process(value):
        if value is None:
            return None
        return uuid_module.UUID(value) if self.as_uuid else value
    return process

PGUUID.bind_processor = _lenient_bind_processor
PGUUID.result_processor = _lenient_result_processor

def make_spell(visibility, review_status, new_spell_id):
    test_spell = Spell(
        id = new_spell_id,
        name = 'test_spell',
        type = "audio/mpeg",
        file_path = f"https://{AWS_S3_BUCKET}.s3.amazonaws.com/{'test_key'}",
        visibility = visibility,
        review_status = review_status,
        root_spell_id = new_spell_id,
        transcribed_from= None,
        tags=[]
        )
    return test_spell

def make_user():
    test_user = Users(
    id= test_user_id,
    username= "tester",
    email="tester@example.com",
    method="local",
    role="user",
    twoFactorEnabled=False
    )
    return test_user

def make_transcribed_spell(visibility, review_status, new_spell_id, transcribed_from):
    test_spell = Spell(
        id = new_spell_id,
        name = 'test_spell',
        type = "audio/mpeg",
        file_path = f"https://{AWS_S3_BUCKET}.s3.amazonaws.com/{'test_key'}",
        visibility = visibility,
        review_status = review_status,
        root_spell_id = new_spell_id,
        transcribed_from= transcribed_from,
        tags=[]
        )
    return test_spell

def make_grimoire(userId):
    test_grimoire= Grimoire(
            id= test_grimoire_id,
            user_id= userId
        )
    
    return test_grimoire

def make_spell_grimoire(spellId, grimoireId):
    test_spell_grimoire= SpellGrimoire(
        id=test_grimoire_id,
        spell_id= spellId,
        grimoire_id= grimoireId
    )
    return test_spell_grimoire

def make_subscription(userId, plan):
    test_user_subscription= UserSubscription(
        user_id=userId,
        plan= plan
    )
    return test_user_subscription

