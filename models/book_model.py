# file: models/book_model.py
from sqlalchemy import Column, Integer, String, Boolean, Text, ForeignKey, Table, TIMESTAMP, DateTime, func, Float, Date # Import Float and Date
from sqlalchemy.orm import relationship
from database import Base
from datetime import datetime

# --- Association Table (No changes needed) ---
book_subcategory_link = Table(
    'book_subcategory_link',
    Base.metadata,
    Column('book_id', Integer, ForeignKey('books.id', ondelete="CASCADE"), primary_key=True),
    Column('subcategory_id', Integer, ForeignKey('subcategories.id', ondelete="CASCADE"), primary_key=True),
    mysql_engine='InnoDB' # Keep if using MySQL, ignored by PostgreSQL
)

# --- Category Model (No changes needed) ---
class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    subcategories = relationship("Subcategory", back_populates="category", cascade="all, delete-orphan")

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime, nullable=True)

    __table_args__ = {'mysql_engine': 'InnoDB'} # Keep if using MySQL, ignored by PostgreSQL

# --- Subcategory Model (No changes needed) ---
class Subcategory(Base):
    __tablename__ = "subcategories"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=True)
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="CASCADE"), nullable=False)
    category = relationship("Category", back_populates="subcategories")
    books = relationship("Book", secondary=book_subcategory_link, back_populates="subcategories")

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime, nullable=True)

    __table_args__ = {'mysql_engine': 'InnoDB'} # Keep if using MySQL, ignored by PostgreSQL

# --- Book Model (UPDATED) ---
class Book(Base):
    __tablename__ = "books"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), index=True, nullable=False)
    author = Column(String(255), nullable=True) # Author / Compiler
    publisher = Column(String(255), nullable=True) # Publisher / Printing Press
    publication_year = Column(Integer, nullable=True) # Year of Publication
    isbn = Column(String(20), unique=True, index=True, nullable=True)
    # Ensure this ForeignKey points to the correct primary key name in Language model
    language_id = Column(Integer, ForeignKey("languages.LanguageID", ondelete="SET NULL"), nullable=True)
    is_digital = Column(Boolean, default=False)
    cover_image_url = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    is_approved = Column(Boolean, default=False)
    is_restricted = Column(Boolean, default=False)

    # --- NEW FIELDS ADDED HERE ---
    serial_number = Column(String(100), nullable=True, index=True)
    book_number = Column(String(100), nullable=True, index=True)
    parts_or_volumes = Column(String(100), nullable=True) # Parts / Volumes
    pages = Column(Integer, nullable=True)
    subject_number = Column(String(100), nullable=True)
    translator = Column(String(255), nullable=True) # Translator / Editor / Presenter
    price = Column(Float, nullable=True)
    date_of_purchase = Column(Date, nullable=True) # Use Date type
    edition = Column(String(100), nullable=True)
    remarks = Column(Text, nullable=True) # Remarks / Condition
    pdf_url = Column(Text, nullable=True) # For PDF file link
    # --- END NEW FIELDS ---

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime, nullable=True) # For soft deletes

    # Relationships
    # Ensure 'Language' class exists and has 'books' relationship defined
    language = relationship("Language", back_populates="books")
    subcategories = relationship("Subcategory", secondary=book_subcategory_link, back_populates="books")
    # Ensure 'UploadRequest' class exists and has 'book' relationship defined
    upload_request = relationship("UploadRequest", back_populates="book", cascade="all, delete-orphan", uselist=False)

    __table_args__ = {'mysql_engine': 'InnoDB'} # Keep if using MySQL, ignored by PostgreSQL