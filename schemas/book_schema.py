# file: schemas/book_schema.py
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime

# --- Import Dependent Schemas ---
# Ensure these files exist in your schemas folder
from .language_schema import Language as LanguageSchema
from .subcategory_schema import Subcategory as SubcategorySchema 

# --- Base Schema (Shared Fields) ---
class BookBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    author: Optional[str] = Field(None, max_length=255)
    publisher: Optional[str] = Field(None, max_length=255)
    publication_year: Optional[int] = Field(None, gt=0, lt=9999)
    isbn: Optional[str] = Field(None, max_length=20)
    is_digital: bool = Field(False)
    description: Optional[str] = None
    language_id: int = Field(...) # Required
    is_restricted: bool = Field(False)
    
    # Additional Fields
    serial_number: Optional[str] = Field(None, max_length=100)
    book_number: Optional[str] = Field(None, max_length=100)
    parts_or_volumes: Optional[str] = Field(None, max_length=100)
    pages: Optional[int] = Field(None, gt=0)
    subject_number: Optional[str] = Field(None, max_length=100)
    translator: Optional[str] = Field(None, max_length=255)
    price: Optional[float] = Field(None, ge=0)
    date_of_purchase: Optional[date] = None
    edition: Optional[str] = Field(None, max_length=100)
    remarks: Optional[str] = None
    
    # URL fields (Now part of the base/JSON payload)
    cover_image_url: Optional[str] = None
    pdf_url: Optional[str] = None

# --- Create Schema (Input) ---
# This matches the JSON sent by React's createBook()
class BookCreate(BookBase):
    subcategory_ids: List[int] = [] 

# --- Update Schema (Input) ---
class BookUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    author: Optional[str] = Field(None, max_length=255)
    publisher: Optional[str] = Field(None, max_length=255)
    publication_year: Optional[int] = Field(None, gt=0, lt=9999)
    isbn: Optional[str] = Field(None, max_length=20)
    is_digital: Optional[bool] = None
    description: Optional[str] = None
    language_id: Optional[int] = None
    is_restricted: Optional[bool] = None
    serial_number: Optional[str] = Field(None, max_length=100)
    book_number: Optional[str] = Field(None, max_length=100)
    parts_or_volumes: Optional[str] = Field(None, max_length=100)
    pages: Optional[int] = Field(None, gt=0)
    subject_number: Optional[str] = Field(None, max_length=100)
    translator: Optional[str] = Field(None, max_length=255)
    price: Optional[float] = Field(None, ge=0)
    date_of_purchase: Optional[date] = None
    edition: Optional[str] = Field(None, max_length=100)
    remarks: Optional[str] = None
    
    subcategory_ids: Optional[List[int]] = None
    cover_image_url: Optional[str] = None
    pdf_url: Optional[str] = None

# --- Response Schema (Output) ---
class Book(BookBase):
    id: int
    is_approved: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None

    # Nested Relationships
    language: Optional[LanguageSchema] = None
    subcategories: List[SubcategorySchema] = []

    class Config:
        from_attributes = True