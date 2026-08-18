# FastAPI Test Project

A simple FastAPI application for testing the AI-OS codebase workflow.

## Structure

- `main.py` - Main FastAPI application with user CRUD endpoints
- `models.py` - Pydantic models for data validation
- `database.py` - Simple in-memory database
- `utils.py` - Utility functions (validation, sanitization, pagination)
- `config.py` - Application configuration

## Endpoints

- `GET /` - Welcome message
- `GET /health` - Health check
- `GET /users` - List all users
- `GET /users/{user_id}` - Get user by ID
- `POST /users` - Create new user
- `DELETE /users/{user_id}` - Delete user

## Running

```bash
uvicorn main:app --reload
```

## Testing

This project is designed to test:
- Repository validation (Python/FastAPI detection)
- Bounded chunk indexing (files are small enough to stay within limits)
- Code retrieval (semantic search for functions and models)
- Bounded modifications (targeted edits to specific functions)
