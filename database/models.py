"""
SQLAlchemy models for EME P4P Bot.

This module defines the database schema for the event organization bot.
Key features:
- Projects with categories and items
- Basket system for collecting commitments before confirmation
- Partial quantities support (e.g., 1.5 kg of 5 kg)
- Verification system (self, verifier, witnesses, organizer)
- Role-based permissions
- Financial contributions tracking
"""

from datetime import datetime
from decimal import Decimal
from enum import Enum as PyEnum
from typing import Optional, List

from sqlalchemy import (
    BigInteger, String, Text, DateTime, Boolean, Numeric,
    ForeignKey, Integer, Enum, Index, UniqueConstraint
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all models."""
    pass


# ============================================================================
# ENUMS
# ============================================================================

class CategoryType(str, PyEnum):
    """Types of categories."""
    FOOD = "food"                      # Їжа
    DRINKS = "drinks"                  # Напої
    EQUIPMENT = "equipment"            # Обладнання (багаторазове)
    CONSUMABLES = "consumables"        # Витратні матеріали
    ENTERTAINMENT = "entertainment"     # Розваги
    ROLES = "roles"                    # Ролі
    TASKS = "tasks"                    # Завдання
    LOGISTICS = "logistics"            # Логістика
    FINANCES = "finances"              # Додаткові витрати
    CUSTOM = "custom"                  # Кастомна категорія


class ItemStatus(str, PyEnum):
    """Status of an item."""
    AVAILABLE = "available"     # Нікого не взяв
    PARTIAL = "partial"         # Частково зайнято
    CLAIMED = "claimed"         # Повністю зайнято
    COMPLETED = "completed"     # Виконано та підтверджено


class ClaimType(str, PyEnum):
    """How the user will fulfill the commitment."""
    HAVE = "have"           # Є вдома
    WILL_BUY = "will_buy"   # Куплю
    WILL_DO = "will_do"     # Зроблю (для ролей/завдань)


class ClaimStatus(str, PyEnum):
    """Status of a claim."""
    PENDING = "pending"                 # Очікує виконання
    COMPLETED = "completed"             # Виконано, чекає підтвердження
    VERIFIED = "verified"               # Підтверджено
    CANCELLED = "cancelled"             # Відмінено


class VerificationType(str, PyEnum):
    """Type of verification required."""
    SELF = "self"               # Самопідтвердження
    VERIFIER = "verifier"       # Призначений перевіряючий
    WITNESSES = "witnesses"     # N свідків
    ORGANIZER = "organizer"     # Тільки організатор


class ProjectStatus(str, PyEnum):
    """Status of a project."""
    PLANNING = "planning"       # Планування
    ACTIVE = "active"           # Активний
    COMPLETED = "completed"     # Завершено
    CANCELLED = "cancelled"     # Скасовано


class UserRole(str, PyEnum):
    """User role in the bot (system-wide)."""
    USER = "user"
    ADMIN = "admin"


# ============================================================================
# MODELS
# ============================================================================

class User(Base):
    """Telegram user."""
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(255), nullable=False)
    last_name: Mapped[Optional[str]] = mapped_column(String(255))
    language_code: Mapped[str] = mapped_column(String(10), default="uk")
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.USER)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    created_projects: Mapped[List["Project"]] = relationship(
        "Project", back_populates="creator", foreign_keys="Project.creator_id"
    )
    basket_items: Mapped[List["BasketItem"]] = relationship(
        "BasketItem", back_populates="user", cascade="all, delete-orphan"
    )
    claims: Mapped[List["Claim"]] = relationship(
        "Claim", back_populates="user", cascade="all, delete-orphan"
    )
    contributions: Mapped[List["Contribution"]] = relationship(
        "Contribution", back_populates="user", cascade="all, delete-orphan"
    )
    verification_confirmations: Mapped[List["VerificationConfirmation"]] = relationship(
        "VerificationConfirmation", back_populates="witness", cascade="all, delete-orphan"
    )
    participated_projects: Mapped[List["ProjectParticipant"]] = relationship(
        "ProjectParticipant", back_populates="user", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User {self.telegram_id} (@{self.username})>"


class ProjectParticipant(Base):
    """Explicit link between an user and a project they joined."""
    __tablename__ = "project_participants"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="participants")
    user: Mapped["User"] = relationship("User", back_populates="participated_projects")
    
    __table_args__ = (
        Index("ix_project_participants_user_proj", "user_id", "project_id", unique=True),
    )


class Project(Base):
    """Event project."""
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    event_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    location: Mapped[Optional[str]] = mapped_column(String(500))
    status: Mapped[ProjectStatus] = mapped_column(
        Enum(ProjectStatus), default=ProjectStatus.PLANNING
    )
    invite_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    telegram_group_id: Mapped[Optional[int]] = mapped_column(BigInteger)  # For group chats
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    
    # Relationships
    creator: Mapped["User"] = relationship("User", back_populates="created_projects")
    categories: Mapped[List["Category"]] = relationship(
        "Category", back_populates="project", cascade="all, delete-orphan"
    )
    contributions: Mapped[List["Contribution"]] = relationship(
        "Contribution", back_populates="project", cascade="all, delete-orphan"
    )
    participants: Mapped[List["ProjectParticipant"]] = relationship(
        "ProjectParticipant", back_populates="project", cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        Index("ix_projects_status_created", "status", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Project {self.id}: {self.title}>"


class Category(Base):
    """Category of items (e.g., Food, Equipment)."""
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    icon: Mapped[str] = mapped_column(String(10), default="📦")  # Emoji
    category_type: Mapped[CategoryType] = mapped_column(Enum(CategoryType), nullable=False)
    order: Mapped[int] = mapped_column(Integer, default=0)  # Display order
    is_custom: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="categories")
    items: Mapped[List["Item"]] = relationship(
        "Item", back_populates="category", cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        Index("ix_categories_project_order", "project_id", "order"),
    )

    def __repr__(self) -> str:
        return f"<Category {self.id}: {self.name}>"


class Item(Base):
    """Item, task, or role in a category."""
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"), nullable=False)
    parent_item_id: Mapped[Optional[int]] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"))
    
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)  # Required for roles
    
    # Quantity
    quantity_total: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=1)
    quantity_unit: Mapped[str] = mapped_column(String(20), default="шт")
    
    # Cost
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    
    # Role-specific
    is_role: Mapped[bool] = mapped_column(Boolean, default=False)
    can_be_split: Mapped[bool] = mapped_column(Boolean, default=True)  # Can split into sub-items
    
    # Status
    status: Mapped[ItemStatus] = mapped_column(Enum(ItemStatus), default=ItemStatus.AVAILABLE)
    
    # Verification settings
    verification_type: Mapped[VerificationType] = mapped_column(
        Enum(VerificationType), default=VerificationType.SELF
    )
    verification_count: Mapped[int] = mapped_column(Integer, default=1)  # Number of witnesses needed
    verifier_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    category: Mapped["Category"] = relationship("Category", back_populates="items")
    parent_item: Mapped[Optional["Item"]] = relationship(
        "Item", remote_side=[id], back_populates="sub_items"
    )
    sub_items: Mapped[List["Item"]] = relationship(
        "Item", back_populates="parent_item", cascade="all, delete-orphan"
    )
    basket_items: Mapped[List["BasketItem"]] = relationship(
        "BasketItem", back_populates="item", cascade="all, delete-orphan"
    )
    claims: Mapped[List["Claim"]] = relationship(
        "Claim", back_populates="item", cascade="all, delete-orphan"
    )
    verifier: Mapped[Optional["User"]] = relationship("User", foreign_keys=[verifier_user_id])
    
    __table_args__ = (
        Index("ix_items_category_status", "category_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Item {self.id}: {self.name}>"


class BasketItem(Base):
    """Temporary basket for collecting commitments before confirmation."""
    __tablename__ = "basket_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), nullable=False)
    
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    claim_type: Mapped[ClaimType] = mapped_column(Enum(ClaimType), nullable=False)
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    note: Mapped[Optional[str]] = mapped_column(Text)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="basket_items")
    item: Mapped["Item"] = relationship("Item", back_populates="basket_items")
    
    __table_args__ = (
        UniqueConstraint("user_id", "item_id", name="uq_basket_user_item"),
        Index("ix_basket_user_created", "user_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<BasketItem {self.id}: User {self.user_id} -> Item {self.item_id}>"


class Claim(Base):
    """User's commitment to fulfill an item."""
    __tablename__ = "claims"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    claim_type: Mapped[ClaimType] = mapped_column(Enum(ClaimType), nullable=False)
    actual_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    status: Mapped[ClaimStatus] = mapped_column(Enum(ClaimStatus), default=ClaimStatus.PENDING)
    note: Mapped[Optional[str]] = mapped_column(Text)
    
    # Photo proof
    photo_path: Mapped[Optional[str]] = mapped_column(String(500))
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text)
    
    # Relationships
    item: Mapped["Item"] = relationship("Item", back_populates="claims")
    user: Mapped["User"] = relationship("User", back_populates="claims")
    verification_confirmations: Mapped[List["VerificationConfirmation"]] = relationship(
        "VerificationConfirmation", back_populates="claim", cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        Index("ix_claims_item_status", "item_id", "status"),
        Index("ix_claims_user_status", "user_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Claim {self.id}: User {self.user_id} -> Item {self.item_id}>"


class VerificationConfirmation(Base):
    """Witness confirmation for a claim."""
    __tablename__ = "verification_confirmations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), nullable=False)
    witness_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    note: Mapped[Optional[str]] = mapped_column(Text)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    claim: Mapped["Claim"] = relationship("Claim", back_populates="verification_confirmations")
    witness: Mapped["User"] = relationship("User", back_populates="verification_confirmations")
    
    __table_args__ = (
        UniqueConstraint("claim_id", "witness_id", name="uq_verification_claim_witness"),
        Index("ix_verification_claim", "claim_id"),
    )

    def __repr__(self) -> str:
        return f"<VerificationConfirmation {self.id}: Claim {self.claim_id} by Witness {self.witness_id}>"


class Contribution(Base):
    """Financial contribution (money without specific item)."""
    __tablename__ = "contributions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="contributions")
    user: Mapped["User"] = relationship("User", back_populates="contributions")
    
    __table_args__ = (
        Index("ix_contributions_project_user", "project_id", "user_id"),
    )

    def __repr__(self) -> str:
        return f"<Contribution {self.id}: {self.amount} грн from User {self.user_id}>"
