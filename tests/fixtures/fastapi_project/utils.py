"""Utility functions for the application."""

import re
from typing import Any


def validate_email(email: str) -> bool:
    """
    Validate email format.
    
    Args:
        email: Email address to validate
        
    Returns:
        True if valid, False otherwise
    """
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def sanitize_string(value: str, max_length: int = 100) -> str:
    """
    Sanitize string input.
    
    Args:
        value: String to sanitize
        max_length: Maximum allowed length
        
    Returns:
        Sanitized string
    """
    # Remove leading/trailing whitespace
    cleaned = value.strip()
    
    # Truncate to max length
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
    
    return cleaned


def format_response(data: Any, message: str = "") -> dict[str, Any]:
    """
    Format API response.
    
    Args:
        data: Response data
        message: Optional message
        
    Returns:
        Formatted response dictionary
    """
    response = {"success": True, "data": data}
    
    if message:
        response["message"] = message
    
    return response


def calculate_pagination(total: int, page: int = 1, page_size: int = 10) -> dict[str, Any]:
    """
    Calculate pagination metadata.
    
    Args:
        total: Total number of items
        page: Current page number (1-indexed)
        page_size: Items per page
        
    Returns:
        Pagination metadata dictionary
    """
    total_pages = (total + page_size - 1) // page_size
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_prev": page > 1,
    }
