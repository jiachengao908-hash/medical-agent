from fastapi import APIRouter, HTTPException, Security, status
from exceptions.auth import  AuthError
from service.auth import access_security, authenticate, can_upload_common_knowledge, register_user
from pydantic import BaseModel
import logging
from fastapi_jwt import JwtAuthorizationCredentials

router = APIRouter()
# 配置日志记录
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 定义登录请求体的 Pydantic 模型
class LoginRequest(BaseModel):
    username: str
    password: str

# 用户认证接口
@router.post("/login")
async def login(request: LoginRequest):
    try:
        # 调用 authenticate 函数进行认证
        token = authenticate(request.username, request.password)
        return {
            "access_token": token,
            "token_type": "bearer",
            "username": request.username,
            "can_upload_common_knowledge": can_upload_common_knowledge(request.username),
        }
    except AuthError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

# 定义请求体的 Pydantic 模型
class RegisterRequest(BaseModel):
    username: str
    password: str

# 用户注册接口
@router.post("/register")
async def register(request: RegisterRequest):
    try:
        # 调用 register_user 函数进行注册
        register_user(request.username, request.password)
        return {"message": "User registered successfully"}
    except AuthError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/me")
async def me(credentials: JwtAuthorizationCredentials = Security(access_security)):
    subject = credentials.subject or {}
    user_id = subject.get("user_id")
    user_name = subject.get("user_name")
    if not user_id or not user_name:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")

    return {
        "user_id": str(user_id),
        "username": str(user_name),
        "can_upload_common_knowledge": can_upload_common_knowledge(str(user_name)),
    }
