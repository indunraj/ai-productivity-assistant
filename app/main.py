import os
from datetime import datetime, timedelta, timezone
from typing import Annotated
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy.orm import Session
from openai import OpenAI
from .database import Base, engine, get_db
from .models import Task, User

Base.metadata.create_all(bind=engine)
app = FastAPI(title="AI Productivity Assistant", version="1.0.0")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")
SECRET_KEY = os.getenv("SECRET_KEY", "local-dev-only-change-me")
ALGORITHM = "HS256"
TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "60"))
Db = Annotated[Session, Depends(get_db)]

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
class UserOut(BaseModel):
    id: int
    email: EmailStr
    model_config = ConfigDict(from_attributes=True)
class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    completed: bool | None = None
class TaskOut(BaseModel):
    id: int
    title: str
    description: str
    completed: bool
    model_config = ConfigDict(from_attributes=True)
class BreakdownRequest(BaseModel):
    task: str = Field(min_length=5, max_length=2000)

def make_token(user_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    return jwt.encode({"sub": str(user_id), "exp": expires}, SECRET_KEY, algorithm=ALGORITHM)

def current_user(token: Annotated[str, Depends(oauth2_scheme)], db: Db) -> User:
    error = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token", headers={"WWW-Authenticate":"Bearer"})
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (JWTError, KeyError, TypeError, ValueError):
        raise error
    user = db.get(User, user_id)
    if not user:
        raise error
    return user

CurrentUser = Annotated[User, Depends(current_user)]

@app.get("/health")
def health():
    return {"status":"ok"}

@app.post("/auth/register", response_model=UserOut, status_code=201)
def register(data: UserCreate, db: Db):
    email = data.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "Email already registered")
    user = User(email=email, hashed_password=pwd_context.hash(data.password))
    db.add(user); db.commit(); db.refresh(user)
    return user

@app.post("/auth/token")
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: Db):
    user = db.query(User).filter(User.email == form.username.lower()).first()
    if not user or not pwd_context.verify(form.password, user.hashed_password):
        raise HTTPException(401, "Incorrect email or password")
    return {"access_token":make_token(user.id), "token_type":"bearer"}

@app.get("/tasks", response_model=list[TaskOut])
def list_tasks(db: Db, user: CurrentUser):
    return db.query(Task).filter(Task.owner_id == user.id).order_by(Task.id.desc()).all()

@app.post("/tasks", response_model=TaskOut, status_code=201)
def create_task(data: TaskCreate, db: Db, user: CurrentUser):
    task = Task(**data.model_dump(), owner_id=user.id)
    db.add(task); db.commit(); db.refresh(task)
    return task

@app.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(task_id: int, data: TaskUpdate, db: Db, user: CurrentUser):
    task = db.query(Task).filter(Task.id == task_id, Task.owner_id == user.id).first()
    if not task: raise HTTPException(404, "Task not found")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(task, key, value)
    db.commit(); db.refresh(task)
    return task

@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, db: Db, user: CurrentUser):
    task = db.query(Task).filter(Task.id == task_id, Task.owner_id == user.id).first()
    if not task: raise HTTPException(404, "Task not found")
    db.delete(task); db.commit()

@app.post("/ai/breakdown")
def breakdown(data: BreakdownRequest, user: CurrentUser):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key: raise HTTPException(503, "Configure OPENAI_API_KEY to enable AI features")
    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[
            {"role":"system","content":"Break a task into 3-7 small, actionable steps. Return a concise numbered list. Do not claim to perform the work."},
            {"role":"user","content":data.task}
        ],
        temperature=0.3
    )
    return {"steps":response.choices[0].message.content}
