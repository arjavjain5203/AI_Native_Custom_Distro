"""Simple FastAPI application for testing."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Test API", version="1.0.0")


class User(BaseModel):
    """User model."""
    id: int
    name: str
    email: str


class CreateUserRequest(BaseModel):
    """Request model for creating a user."""
    name: str
    email: str


# In-memory storage for testing
users_db: dict[int, User] = {}
next_user_id = 1


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {"message": "Welcome to Test API"}


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy"}


@app.get("/users/{user_id}")
async def get_user(user_id: int) -> User:
    """Get a user by ID."""
    if user_id not in users_db:
        raise HTTPException(status_code=404, detail="User not found")
    return users_db[user_id]


@app.get("/users")
async def list_users() -> list[User]:
    """List all users."""
    return list(users_db.values())


@app.post("/users")
async def create_user(request: CreateUserRequest) -> User:
    """Create a new user."""
    global next_user_id
    
    user = User(
        id=next_user_id,
        name=request.name,
        email=request.email,
    )
    users_db[next_user_id] = user
    next_user_id += 1
    
    return user


@app.delete("/users/{user_id}")
async def delete_user(user_id: int) -> dict[str, str]:
    """Delete a user by ID."""
    if user_id not in users_db:
        raise HTTPException(status_code=404, detail="User not found")
    
    del users_db[user_id]
    return {"message": "User deleted successfully"}
