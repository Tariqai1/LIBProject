# file: schemas/issue_schema.py
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime, date

# Import schemas jinki zaroorat padegi
# (Inke path check kar lein)
from .book_schema import Book
from .user_schema import User

# --- BookCopy ke liye ek basic schema (Issue response mein dikhane ke liye) ---
# NOTE: Agar aapke paas pehle se 'copy_schema.py' hai, toh usse import karein
class BookCopyInIssue(BaseModel):
    id: int
    book_id: int
    status: str
    book: Optional[Book] = None # Nested book details

    class Config:
        from_attributes = True

# --- Issue Schemas ---

class IssueBase(BaseModel):
    copy_id: int
    client_id: int
    due_date: date

class IssueCreate(IssueBase):
    pass # Data frontend se form mein aayega

class IssueUpdate(BaseModel):
    status: str # e.g., "Returned"
    return_date: Optional[date] = None

# --- Issue (Response Model) ---
# Yeh schema 'My Profile' page par history dikhane ke liye istemaal hoga
class Issue(IssueBase):
    id: int
    issue_date: datetime
    return_date: Optional[datetime] = None
    status: str = Field(..., examples=["Issued", "Returned"])
    
    # Nested data (taaki frontend ko alag se call na karna pade)
    book_copy: Optional[BookCopyInIssue] = None
    client: Optional[User] = None # User jisne issue ki
    librarian_issuer: Optional[User] = None # Librarian jisne issue ki

    class Config:
        from_attributes = True