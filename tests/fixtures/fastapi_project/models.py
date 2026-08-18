"""Database models for the application."""

from pydantic import BaseModel, EmailStr


class UserBase(BaseModel):
    """Base user model with shared attributes."""
    name: str
    email: EmailStr


class UserCreate(UserBase):
    """User creation model."""
    pass


class UserUpdate(BaseModel):
    """User update model with optional fields."""
    name: str | None = None
    email: EmailStr | None = None


class UserInDB(UserBase):
    """User model as stored in database."""
    id: int
    is_active: bool = True

    class Config:
        """Pydantic configuration."""
        from_attributes = True
