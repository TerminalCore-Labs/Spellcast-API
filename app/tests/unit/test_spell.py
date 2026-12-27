from app.tests.unit.conftest import client, db, make_spell, make_user, make_grimoire, make_spell_grimoire, make_subscription
from uuid import uuid4
from app.models.spell import SpellReview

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

def test_spell_true(client, db):
    test_user= make_user()
    db.add(test_user)
    db.commit()
    test_user_subscription= make_subscription(test_user.id, 'subscriber')
    db.add(test_user_subscription)

    test_spell = make_spell('public', 'approved', new_spell_id )
    db.add(test_spell)
    db.commit()

    response = client.post("/spells/", json={'name':'new_spell_trascribed', 'type':"audio/mpeg", 'transcribed_from':str(test_spell.id)})
    assert response.status_code== 200

def test_spell_desapproved(client, db):
    test_user= make_user()
    db.add(test_user)
    db.commit()

    test_user_subscription= make_subscription(test_user.id, 'subscriber')
    db.add(test_user_subscription)

    test_spell = make_spell('public', 'pending', new_spell_id )
    db.add(test_spell)
    db.commit()

    response = client.post("/spells/", json={'name':'new_spell_trascribed', 'type':"audio/mpeg", 'transcribed_from':str(test_spell.id)})
    assert response.status_code== 403

def test_set_visibility(client, db):
    test_user= make_user()
    db.add(test_user)
    db.commit()
    test_spell = make_spell('private', 'none', new_spell_id )
    db.add(test_spell)
    db.commit()
    test_grimoire= make_grimoire(test_user.id)
    db.add(test_grimoire)
    db.commit()
    test_spellgrimoire= make_spell_grimoire(test_spell.id, test_grimoire.id)
    db.add(test_spellgrimoire)
    db.commit()
    response = client.patch(f"/spells/{test_spell.id}/visibility",json={'visibility': 'public'})
    assert response.status_code== 200
    assert response.json() == {'visibility': 'public', 'review_status': 'pending'}
    assert db.query(SpellReview).filter(SpellReview.spell_id == test_spell.id).first()
    response = client.patch(f"/spells/{test_spell.id}/visibility", json={'visibility': 'private'})
    assert response.status_code == 200
    assert response.json() == {'visibility': 'private', 'review_status': 'none'}
    assert db.query(SpellReview).filter(SpellReview.spell_id == test_spell.id, SpellReview.status=='withdrawn').first()

def test_set_visibility_withdraw_no_review(client, db):
    test_user= make_user()
    db.add(test_user)
    db.commit()
    test_spell = make_spell('public', 'pending', new_spell_id )
    db.add(test_spell)
    db.commit()
    test_grimoire= make_grimoire(test_user.id)
    db.add(test_grimoire)
    db.commit()
    test_spellgrimoire= make_spell_grimoire(test_spell.id, test_grimoire.id)
    db.add(test_spellgrimoire)
    db.commit()
    response = client.patch(f"/spells/{test_spell.id}/visibility",json={'visibility': 'private'})
    assert response.status_code == 403