from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from app.api.v1.deps import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.core.limiter import limiter
from app.db.database import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, SignupRequest, NicknameUpdateRequest, TokenResponse, UserMeResponse

router = APIRouter()


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def signup(request: Request, payload: SignupRequest, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.username == payload.username).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="이미 사용 중인 아이디입니다.",
        )

    new_user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        nickname=payload.username,  # 가입 시 아이디를 기본 닉네임으로 자동 설정
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    access_token = create_access_token(subject=str(new_user.id))
    return TokenResponse(
        access_token=access_token,
        username=new_user.username,
        nickname=new_user.nickname,
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="아이디 또는 비밀번호가 올바르지 않습니다.",
        )

    access_token = create_access_token(subject=str(user.id))
    return TokenResponse(
        access_token=access_token,
        username=user.username,
        nickname=user.nickname,
    )


@router.patch("/nickname")
def update_nickname(
    payload: NicknameUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user.nickname = payload.nickname
    db.commit()
    db.refresh(current_user)
    return {
        "username": current_user.username,
        "nickname": current_user.nickname,
    }


@router.get("/me", response_model=UserMeResponse)
def get_my_profile(current_user: User = Depends(get_current_user)):
    return current_user