from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.models.grimoire import Grimoire, SpellGrimoire
from app.models.spell import Spell, SpellReview
from app.integrations.alchemy import get_db
from fastapi import APIRouter, Depends, Request, HTTPException
from app.models.user import Users
from uuid import uuid4, UUID
from app.integrations.boto3 import generate_presigned_post, get_presigned_url
from app.config import AWS_S3_BUCKET
from urllib.parse import urlparse


router = APIRouter(prefix="/spells", tags=["spells"])

@router.get("/")
def get_spells(request: Request, db: Session = Depends(get_db)):
    user_id = request.state.user.get('id')
    user= db.query(Users).filter(Users.id == user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    grimoire = db.query(Grimoire).filter(Grimoire.user_id == user_id).first()
    if not grimoire:
        return []
    spell_grimoire = db.query(SpellGrimoire).filter(SpellGrimoire.grimoire_id == grimoire.id).all() 

    return db.query(Spell).filter(Spell.id.in_([spell.spell_id for spell in spell_grimoire])).all()

@router.post("/")
async def create_spell(request: Request, db: Session = Depends(get_db)):
    user_id = request.state.user.get('id')
    user= db.query(Users).filter(Users.id == user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.subscription is not None and user.subscription.plan == 'subscriber':
        body = await request.json()
        name = body.get('name')
        type = body.get('type')
        transcribed_from = body.get('transcribed_from')

        # key = f"{type}/{uuid4()}-{name}"
        new_spell_id = uuid4()
        key= f"caster/{user_id}/{new_spell_id}"

        grimoire = db.query(Grimoire).filter(Grimoire.user_id == user_id).first()
        if transcribed_from:
            spell = db.query(Spell).filter(Spell.id == transcribed_from).first()
            if not spell:
                raise HTTPException(status_code=404, detail="Spell doesn't exist")
            if spell.visibility == 'public' and spell.review_status == 'approved':
                spell_id = spell.root_spell_id
            else:
                raise HTTPException(status_code=403, detail="Cannot transcribe this spell")
        else:
            spell_id = new_spell_id
        try:
            url = generate_presigned_post(key, content_type=type)
            new_spell = Spell(
                id = new_spell_id,
                name = name,
                type = type,
                file_path = f"https://{AWS_S3_BUCKET}.s3.amazonaws.com/{key}",
                visibility = "private",
                review_status = "none",
                root_spell_id = spell_id,
                transcribed_from = transcribed_from
            )

            if not grimoire:
                grimoire = Grimoire(user_id=user_id)
                db.add(grimoire)
                db.flush()
                db.refresh(grimoire)
        
            spell_grimoire = SpellGrimoire(
                spell_id = new_spell_id,
                grimoire_id = grimoire.id
            )

            db.add(spell_grimoire)
            db.add(new_spell)
            db.commit()
            db.refresh(new_spell)
            return({'spell': new_spell,'uurl_fields': url})

        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    else:
        raise HTTPException(status_code=403, detail="Cannot create spells")


@router.post("/{spell_id}/transcribe")
async def transcribe(spell_id: UUID, request: Request, db: Session = Depends(get_db)):
    user_id = request.state.user.get('id')
    user= db.query(Users).filter(Users.id == user_id).first()
    if not user:    
        raise HTTPException(status_code=404, detail="User not found")

    spell = db.query(Spell).filter(Spell.id == spell_id).first()
    if not spell:
        raise HTTPException(status_code=404, detail="Spell doesn't exist")

    if spell.visibility == 'public' and spell.review_status == 'approved':
        try:
            key_path = urlparse(spell.file_path).path.lstrip('/')
            presigned_url= get_presigned_url(key_path)
            return({'presigned_url': presigned_url})

        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    else:
        raise HTTPException(status_code=403, detail="Cannot transcribe this spell")

@router.patch("/{spell_id}/visibility")
async def set_visibility(spell_id: UUID, request: Request, db: Session = Depends(get_db)):
    user_id = request.state.user.get('id')
    user= db.query(Users).filter(Users.id == user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    body = await request.json()
    visibility = body.get('visibility')

    if not (visibility=="private" or visibility=='public'):
        raise HTTPException(status_code=400, detail="Shared not supported yet")
    
    spell = db.query(Spell).filter(Spell.id == spell_id).first()
    if not spell:
        raise HTTPException(status_code=404, detail="Spell doesn't exist")
    grimoire = db.query(Grimoire).filter(Grimoire.user_id == user_id).first()
    if grimoire:
        spell_grimoire = db.query(SpellGrimoire).filter(SpellGrimoire.grimoire_id == grimoire.id, SpellGrimoire.spell_id == spell.id).first()
    else:
        spell_grimoire = None
    if spell_grimoire:
        if visibility == 'private' and spell.visibility == 'public' and spell.review_status == 'pending':
            spell.visibility = visibility
            spell.review_status= 'none'
            
            spell_review = db.query(SpellReview).filter(SpellReview.spell_id == spell.id, SpellReview.status == 'pending').first()
            if spell_review:
                spell_review.status = 'withdrawn'
            else:
                raise HTTPException(status_code=403, detail="The revision from this spell has been revoked")
        elif visibility=="public" and spell.review_status == "none":
            spell.visibility= 'public'
            spell.review_status='pending'
            new_review = SpellReview(
                spell_id = spell.id,
                submitted_by=user.id,
            )
            db.add(new_review)
        else:
            raise HTTPException(status_code=403, detail="Not allowed to modify this spell")
        db.commit()
    else:
        raise HTTPException(status_code=403, detail="Not allowed to modify this spell")
    return({'visibility': spell.visibility,'review_status': spell.review_status})