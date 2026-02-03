"""
CRUD operations for database models.

This module provides Create, Read, Update, Delete operations for all models.
"""

import logging
from typing import Optional, List
from datetime import datetime

from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .models import (
    User, Project, Category, Item, BasketItem, Claim,
    VerificationConfirmation, Contribution,
    ProjectStatus, ItemStatus, ClaimStatus, CategoryType
)

logger = logging.getLogger(__name__)


# ============================================================================
# USER OPERATIONS
# ============================================================================

async def get_user_by_telegram_id(session: AsyncSession, telegram_id: int) -> Optional[User]:
    """Get user by Telegram ID."""
    result = await session.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    return result.scalar_one_or_none()


async def create_user(
    session: AsyncSession,
    telegram_id: int,
    first_name: str,
    username: Optional[str] = None,
    last_name: Optional[str] = None,
    language_code: str = "uk"
) -> User:
    """Create a new user."""
    user = User(
        telegram_id=telegram_id,
        first_name=first_name,
        username=username,
        last_name=last_name,
        language_code=language_code
    )
    session.add(user)
    await session.flush()
    logger.info(f"Created user: {telegram_id} (@{username})")
    return user


async def get_or_create_user(
    session: AsyncSession,
    telegram_id: int,
    first_name: str,
    username: Optional[str] = None,
    last_name: Optional[str] = None,
    language_code: str = "uk"
) -> User:
    """Get existing user or create new one."""
    user = await get_user_by_telegram_id(session, telegram_id)
    if user:
        # Update info if changed
        if username and user.username != username:
            user.username = username
        if first_name and user.first_name != first_name:
            user.first_name = first_name
        if last_name and user.last_name != last_name:
            user.last_name = last_name
        await session.flush()
    else:
        user = await create_user(session, telegram_id, first_name, username, last_name, language_code)
    return user


# ============================================================================
# PROJECT OPERATIONS
# ============================================================================

async def create_project(
    session: AsyncSession,
    creator_id: int,
    title: str,
    invite_code: str,
    description: Optional[str] = None,
    event_date: Optional[datetime] = None,
    telegram_group_id: Optional[int] = None
) -> Project:
    """Create a new project."""
    project = Project(
        creator_id=creator_id,
        title=title,
        description=description,
        event_date=event_date,
        invite_code=invite_code,
        telegram_group_id=telegram_group_id
    )
    session.add(project)
    await session.flush()
    logger.info(f"Created project: {title} (code: {invite_code})")
    return project


async def get_project_by_id(session: AsyncSession, project_id: int) -> Optional[Project]:
    """Get project by ID with all relationships loaded."""
    result = await session.execute(
        select(Project)
        .options(
            selectinload(Project.categories),
            selectinload(Project.creator)
        )
        .where(Project.id == project_id)
    )
    return result.scalar_one_or_none()


async def get_project_by_invite_code(session: AsyncSession, invite_code: str) -> Optional[Project]:
    """Get project by invite code."""
    result = await session.execute(
        select(Project).where(Project.invite_code == invite_code)
    )
    return result.scalar_one_or_none()


async def get_user_projects(
    session: AsyncSession,
    user_id: int,
    status: Optional[ProjectStatus] = None
) -> List[Project]:
    """Get all projects where user is creator or participant."""
    query = select(Project).where(Project.creator_id == user_id)
    
    if status:
        query = query.where(Project.status == status)
    
    query = query.order_by(Project.created_at.desc())
    
    result = await session.execute(query)
    return list(result.scalars().all())


# ============================================================================
# CATEGORY OPERATIONS
# ============================================================================

async def create_category(
    session: AsyncSession,
    project_id: int,
    name: str,
    category_type: CategoryType,
    icon: str = "📦",
    order: int = 0,
    is_custom: bool = False
) -> Category:
    """Create a new category."""
    category = Category(
        project_id=project_id,
        name=name,
        category_type=category_type,
        icon=icon,
        order=order,
        is_custom=is_custom
    )
    session.add(category)
    await session.flush()
    return category


async def get_project_categories(session: AsyncSession, project_id: int) -> List[Category]:
    """Get all categories for a project, ordered."""
    result = await session.execute(
        select(Category)
        .where(Category.project_id == project_id)
        .order_by(Category.order, Category.id)
    )
    return list(result.scalars().all())


# ============================================================================
# ITEM OPERATIONS
# ============================================================================

async def create_item(
    session: AsyncSession,
    category_id: int,
    name: str,
    **kwargs
) -> Item:
    """Create a new item."""
    item = Item(
        category_id=category_id,
        name=name,
        **kwargs
    )
    session.add(item)
    await session.flush()
    return item


async def get_item_by_id(session: AsyncSession, item_id: int) -> Optional[Item]:
    """Get item by ID."""
    result = await session.execute(
        select(Item).where(Item.id == item_id)
    )
    return result.scalar_one_or_none()


async def get_category_items(session: AsyncSession, category_id: int) -> List[Item]:
    """Get all items in a category."""
    result = await session.execute(
        select(Item)
        .where(Item.category_id == category_id)
        .where(Item.parent_item_id.is_(None))  # Only top-level items
        .order_by(Item.id)
    )
    return list(result.scalars().all())


# ============================================================================
# BASKET OPERATIONS
# ============================================================================

async def add_to_basket(
    session: AsyncSession,
    user_id: int,
    item_id: int,
    quantity: float,
    claim_type,
    estimated_cost: float = 0,
    note: Optional[str] = None
) -> BasketItem:
    """Add item to user's basket."""
    basket_item = BasketItem(
        user_id=user_id,
        item_id=item_id,
        quantity=quantity,
        claim_type=claim_type,
        estimated_cost=estimated_cost,
        note=note
    )
    session.add(basket_item)
    await session.flush()
    return basket_item


async def get_user_basket(session: AsyncSession, user_id: int) -> List[BasketItem]:
    """Get all items in user's basket."""
    result = await session.execute(
        select(BasketItem)
        .options(selectinload(BasketItem.item))
        .where(BasketItem.user_id == user_id)
        .order_by(BasketItem.created_at)
    )
    return list(result.scalars().all())


async def clear_user_basket(session: AsyncSession, user_id: int) -> None:
    """Clear all items from user's basket."""
    result = await session.execute(
        select(BasketItem).where(BasketItem.user_id == user_id)
    )
    for basket_item in result.scalars():
        await session.delete(basket_item)
    await session.flush()


# ============================================================================
# CLAIM OPERATIONS
# ============================================================================

async def create_claim_from_basket_item(
    session: AsyncSession,
    basket_item: BasketItem
) -> Claim:
    """Convert basket item to confirmed claim."""
    claim = Claim(
        item_id=basket_item.item_id,
        user_id=basket_item.user_id,
        quantity=basket_item.quantity,
        claim_type=basket_item.claim_type,
        actual_cost=basket_item.estimated_cost,
        note=basket_item.note,
        status=ClaimStatus.PENDING
    )
    session.add(claim)
    await session.flush()
    return claim


async def get_item_claims(session: AsyncSession, item_id: int) -> List[Claim]:
    """Get all claims for an item."""
    result = await session.execute(
        select(Claim)
        .where(Claim.item_id == item_id)
        .where(Claim.status != ClaimStatus.CANCELLED)
        .order_by(Claim.created_at)
    )
    return list(result.scalars().all())


async def get_user_claims(
    session: AsyncSession,
    user_id: int,
    status: Optional[ClaimStatus] = None
) -> List[Claim]:
    """Get all claims by a user."""
    query = select(Claim).where(Claim.user_id == user_id)
    
    if status:
        query = query.where(Claim.status == status)
    
    query = query.order_by(Claim.created_at.desc())
    
    result = await session.execute(query)
    return list(result.scalars().all())


# This is a starting point - more CRUD operations will be added as needed
