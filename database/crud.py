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


async def delete_project(session: AsyncSession, project_id: int) -> bool:
    """Delete a project and all associated data."""
    project = await get_project_by_id(session, project_id)
    if project:
        await session.delete(project)
        await session.flush()
        return True
    return False


async def get_project_by_id(session: AsyncSession, project_id: int) -> Optional[Project]:
    """Get project by ID with all relationships loaded."""
    result = await session.execute(
        select(Project)
        .options(
            selectinload(Project.categories).selectinload(Category.items),
            selectinload(Project.creator)
        )
        .where(Project.id == project_id)
    )
    return result.scalar_one_or_none()


async def get_project_by_invite_code(session: AsyncSession, invite_code: str) -> Optional[Project]:
    """Get project by invite code with relationships loaded."""
    result = await session.execute(
        select(Project)
        .options(
            selectinload(Project.categories).selectinload(Category.items),
            selectinload(Project.creator)
        )
        .where(Project.invite_code == invite_code)
    )
    return result.scalar_one_or_none()


async def get_user_projects(
    session: AsyncSession,
    user_id: int,
    status: Optional[ProjectStatus] = None
) -> List[Project]:
    """Get all projects where user is creator, explicit participant, or has active commitments."""
    from .models import ProjectParticipant, Claim, Category, Item, Contribution
    
    # Use a simpler approach with EXISTS or multiple queries combined
    # Here we'll use 4 separate selects for clarity and union them
    q1 = select(Project.id).where(Project.creator_id == user_id)
    q2 = select(ProjectParticipant.project_id).where(ProjectParticipant.user_id == user_id)
    q3 = select(Category.project_id).join(Item).join(Claim).where(Claim.user_id == user_id)
    q4 = select(Contribution.project_id).where(Contribution.user_id == user_id)
    
    # Combine project IDs
    combined_ids_query = q1.union(q2, q3, q4)
    
    # Final query to get Project objects
    query = select(Project).where(Project.id.in_(combined_ids_query))
    
    if status:
        query = query.where(Project.status == status)
    
    query = query.order_by(Project.created_at.desc())
    
    result = await session.execute(query)
    return list(result.scalars().all())


async def get_all_projects(
    session: AsyncSession,
    status: Optional[ProjectStatus] = None
) -> List[Project]:
    """Get all projects in the database, optionally filtered by status."""
    query = select(Project)
    
    if status:
        query = query.where(Project.status == status)
    
    query = query.order_by(Project.created_at.desc())
    
    result = await session.execute(query)
    return list(result.scalars().all())


async def is_user_participant(session: AsyncSession, project_id: int, user_id: int) -> bool:
    """Check if a user is a creator or an explicit participant of a project."""
    from .models import ProjectParticipant
    
    # Check creator first (fast)
    project = await session.get(Project, project_id)
    if not project:
        return False
        
    if project.creator_id == user_id:
        return True
    
    # Check explicit participants
    result = await session.execute(
        select(ProjectParticipant).where(
            ProjectParticipant.project_id == project_id,
            ProjectParticipant.user_id == user_id
        )
    )
    return result.scalar_one_or_none() is not None


async def add_project_participant(session: AsyncSession, project_id: int, user_id: int) -> None:
    """Adds a user as a participant to a project if not already present."""
    from .models import ProjectParticipant
    
    # Check if already participant
    result = await session.execute(
        select(ProjectParticipant).where(
            ProjectParticipant.project_id == project_id,
            ProjectParticipant.user_id == user_id
        )
    )
    if not result.scalar_one_or_none():
        participant = ProjectParticipant(project_id=project_id, user_id=user_id)
        session.add(participant)
        await session.flush()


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


async def delete_item(session: AsyncSession, item_id: int) -> bool:
    """Delete an item by ID."""
    item = await get_item_by_id(session, item_id)
    if item:
        await session.delete(item)
        await session.flush()
        return True
    return False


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
        .options(selectinload(Claim.user))
        .where(Claim.item_id == item_id)
        .where(Claim.status != ClaimStatus.CANCELLED)
        .order_by(Claim.created_at)
    )
    return list(result.scalars().all())


async def get_claim_by_id(session: AsyncSession, claim_id: int) -> Optional[Claim]:
    """Get claim by ID with relationships."""
    result = await session.execute(
        select(Claim)
        .options(
            selectinload(Claim.item),
            selectinload(Claim.user),
            selectinload(Claim.verification_confirmations)
        )
        .where(Claim.id == claim_id)
    )
    return result.scalar_one_or_none()


async def update_claim_status(
    session: AsyncSession, 
    claim_id: int, 
    status: ClaimStatus
) -> Optional[Claim]:
    """Update status of a claim."""
    claim = await get_claim_by_id(session, claim_id)
    if not claim:
        return None
        
    claim.status = status
    if status == ClaimStatus.COMPLETED:
        claim.completed_at = datetime.utcnow()
    elif status == ClaimStatus.CANCELLED:
        claim.cancelled_at = datetime.utcnow()
        
    await session.flush()
    return claim


async def add_verification_confirmation(
    session: AsyncSession,
    claim_id: int,
    witness_id: int,
    note: Optional[str] = None
) -> VerificationConfirmation:
    """Add a witness confirmation to a claim."""
    conf = VerificationConfirmation(
        claim_id=claim_id,
        witness_id=witness_id,
        note=note
    )
    session.add(conf)
    await session.flush()
    return conf


async def get_user_claims(
    session: AsyncSession,
    user_id: int,
    project_id: Optional[int] = None,
    status: Optional[ClaimStatus] = None
) -> List[Claim]:
    """Get all claims by a user, optionally filtered by project and status."""
    query = select(Claim).join(Item).join(Category).where(Claim.user_id == user_id)
    
    if project_id:
        query = query.where(Category.project_id == project_id)
        
    if status:
        query = query.where(Claim.status == status)
    
    query = query.options(selectinload(Claim.item)).order_by(Claim.created_at.desc())
    
    result = await session.execute(query)
    return list(result.scalars().all())


async def get_project_claims(
    session: AsyncSession,
    project_id: int,
    status: Optional[ClaimStatus] = None
) -> List[Claim]:
    """Get all claims for a project."""
    query = select(Claim).join(Item).join(Category).where(Category.project_id == project_id)
    
    if status:
        query = query.where(Claim.status == status)
        
    query = query.options(
        selectinload(Claim.item),
        selectinload(Claim.user)
    ).order_by(Claim.created_at.desc())
    
    result = await session.execute(query)
    return list(result.scalars().all())


async def create_contribution(
    session: AsyncSession,
    project_id: int,
    user_id: int,
    amount: float,
    note: Optional[str] = None
) -> Contribution:
    """Create a new financial contribution."""
    contribution = Contribution(
        project_id=project_id,
        user_id=user_id,
        amount=amount,
        note=note
    )
    session.add(contribution)
    await session.flush()
    return contribution


async def get_project_contributions(
    session: AsyncSession,
    project_id: int
) -> List[Contribution]:
    """Get all financial contributions for a project."""
    result = await session.execute(
        select(Contribution)
        .options(selectinload(Contribution.user))
        .where(Contribution.project_id == project_id)
        .order_by(Contribution.created_at.desc())
    )
    return list(result.scalars().all())


async def get_project_financial_stats(
    session: AsyncSession,
    project_id: int
) -> dict:
    """Calculate financial statistics for a project."""
    # Sum of direct contributions
    contrib_result = await session.execute(
        select(func.sum(Contribution.amount)).where(Contribution.project_id == project_id)
    )
    total_contributions = contrib_result.scalar() or 0
    
    # Sum of verified from claims (purchases)
    # We join with Item to filter by project
    claims_result = await session.execute(
        select(func.sum(Claim.actual_cost))
        .join(Item).join(Category)
        .where(Category.project_id == project_id)
        .where(Claim.status == ClaimStatus.VERIFIED)
    )
    total_verified_purchases = claims_result.scalar() or 0
    
    # Sum of pending purchases (PENDING + COMPLETED claims)
    # Use Item.estimated_cost * Claim.quantity since claims don't have estimated_cost
    pending_result = await session.execute(
        select(func.sum(Item.estimated_cost * Claim.quantity))
        .join(Category)
        .join(Claim)
        .where(Category.project_id == project_id)
        .where(or_(Claim.status == ClaimStatus.PENDING, Claim.status == ClaimStatus.COMPLETED))
    )
    total_pending_purchases = pending_result.scalar() or 0
    
    return {
        "total_contributions": float(total_contributions),
        "total_verified_purchases": float(total_verified_purchases),
        "total_pending_purchases": float(total_pending_purchases),
        "total_budget": float(total_contributions)
    }


async def get_project_participants(session: AsyncSession, project_id: int) -> List[User]:
    """Get all unique users participating in a project (creators, claimers, contributors)."""
    # User IDs from project creator
    p_result = await session.execute(select(Project.creator_id).where(Project.id == project_id))
    creator_id = p_result.scalar()
    
    from .models import Claim, Item, Category
    # User IDs from claims
    c_result = await session.execute(
        select(Claim.user_id).join(Item).join(Category).where(Category.project_id == project_id)
    )
    claim_user_ids = c_result.scalars().all()
    
    # User IDs from contributions
    con_result = await session.execute(
        select(Contribution.user_id).where(Contribution.project_id == project_id)
    )
    contrib_user_ids = con_result.scalars().all()
    
    all_user_ids = set([creator_id] + list(claim_user_ids) + list(contrib_user_ids))
    
    if None in all_user_ids:
        all_user_ids.remove(None)
        
    if not all_user_ids:
        return []
        
    u_result = await session.execute(
        select(User).where(User.id.in_(list(all_user_ids)))
    )
    return list(u_result.scalars().all())
