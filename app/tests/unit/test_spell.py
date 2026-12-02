from app.tests.unit.conftest import client, db, make_spell, make_user
from uuid import uuid4
from app.config import AWS_S3_BUCKET

key = f"{type}/{uuid4()}-{'test_spell'}"
new_spell_id = uuid4()

def test_transcribe_error_spellid(client, db):
    test_user= make_user()
    db.add(test_user)
    db.commit()

    response = client.post(f"/spells/{uuid4()}/transcribe")
    assert response.status_code == 404

def test_transcribe_public_approved(client, db):
    test_user=make_user()
    db.add(test_user)
    db.commit()

    test_spell = make_spell('public', 'approved', new_spell_id )
    db.add(test_spell)
    db.commit()

    response = client.post(f"/spells/{new_spell_id}/transcribe")
    assert response.status_code== 200

def test_transcribe_private(client, db):
    test_user=make_user()
    db.add(test_user)
    db.commit()

    test_spell= make_spell('private', 'pending', new_spell_id)
    db.add(test_spell)
    db.commit()

    response = client.post(f"/spells/{new_spell_id}/transcribe")
    assert response.status_code== 403