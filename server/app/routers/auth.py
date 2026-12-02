from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_action
from ..database import get_db
from ..security import create_access_token, get_current_user, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def user_dict(user: models.User, db: Session) -> dict:
    dept = db.get(models.Dept, user.dept_id) if user.dept_id else None
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "email": user.email or "",
        "dept_id": user.dept_id,
        "dept_name": dept.name if dept else "",
        "role": user.role,
        "status": user.status,
    }


@router.post("/login")
def login(data: schemas.LoginIn, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.username == data.username).first()
    if not user or not verify_password(data.password, user.password):
        raise HTTPException(status_code=400, detail="账号或密码不正确")
    if user.status != 1:
        raise HTTPException(status_code=403, detail="账号已停用")
    token = create_access_token({"sub": str(user.id), "role": user.role})
    record_action(db, user, "登录", "登录系统")
    db.commit()
    return {"token": token, "user": user_dict(user, db)}


@router.get("/info")
def info(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    return user_dict(user, db)
