from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, require_role, get_current_school, require_active_subscription
from app.models.user import User, UserRole
from app.models.school import School
from app.models.topic import Topic
from app.models.exam import Question
from app.schemas.exam import TopicCreate, TopicResponse

router = APIRouter()


@router.post("/", response_model=TopicResponse, status_code=status.HTTP_201_CREATED)
def create_topic(
    payload: TopicCreate,
        current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    path = payload.path
    if payload.parent_topic_id:
        parent = db.query(Topic).filter(
            Topic.id == payload.parent_topic_id,
            Topic.school_id == school.id,
            Topic.is_active == 1,
        ).first()
        if not parent:
            raise HTTPException(status_code=404, detail="Parent topic not found")
        path = f"{parent.path}/{payload.name}"
    if not path:
        path = payload.name
    topic = Topic(
        school_id=school.id,
        parent_topic_id=payload.parent_topic_id,
        name=payload.name,
        path=path,
    )
    db.add(topic)
    db.commit()
    db.refresh(topic)
    return topic


@router.get("/", response_model=list[TopicResponse])
def list_topics(
    current_user: User = Depends(get_current_user),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    return db.query(Topic).filter(
        Topic.school_id == school.id, Topic.is_active == 1
    ).order_by(Topic.path).all()


@router.put("/{topic_id}", response_model=TopicResponse)
def update_topic(
    topic_id: int,
    payload: TopicCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    topic = db.query(Topic).filter(
        Topic.id == topic_id, Topic.school_id == school.id, Topic.is_active == 1
    ).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    parent = None
    if payload.parent_topic_id is not None:
        if payload.parent_topic_id == topic.id:
            raise HTTPException(status_code=422, detail="A topic cannot be its own parent")
        parent = db.query(Topic).filter(
            Topic.id == payload.parent_topic_id,
            Topic.school_id == school.id,
            Topic.is_active == 1,
        ).first()
        if not parent:
            raise HTTPException(status_code=404, detail="Parent topic not found")
        if parent.path == topic.path or parent.path.startswith(topic.path + "/"):
            raise HTTPException(status_code=422,
                                detail="Cannot move a topic under its own descendant")

    topic.name = payload.name
    topic.parent_topic_id = payload.parent_topic_id
    if parent is not None:
        topic.path = f"{parent.path}/{payload.name}"
    else:
        topic.path = payload.path or payload.name

    db.commit()
    db.refresh(topic)
    return topic


@router.delete("/{topic_id}")
def delete_topic(
    topic_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    topic = db.query(Topic).filter(
        Topic.id == topic_id, Topic.school_id == school.id, Topic.is_active == 1
    ).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    used = db.query(Question).filter(Question.topic_id == topic.id).count()
    if used:
        raise HTTPException(status_code=409,
                            detail=f"Topic is used by {used} question(s); remove those first")

    children = db.query(Topic).filter(
        Topic.parent_topic_id == topic.id, Topic.is_active == 1
    ).count()
    if children:
        raise HTTPException(status_code=409,
                            detail=f"Topic has {children} child topic(s); remove those first")

    topic.is_active = 0
    db.commit()
    return {"message": "Topic removed"}