from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from app.models.comment import CommentVisibility


class CommentCreate(BaseModel):
    body: str
    visibility: CommentVisibility = CommentVisibility.BOTH


class CommentUpdate(BaseModel):
    body: Optional[str] = None
    visibility: Optional[CommentVisibility] = None


class CommentResponse(BaseModel):
    id: int
    student_id: int
    author_user_id: Optional[int]
    author_name: str
    body: str
    visibility: CommentVisibility
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True