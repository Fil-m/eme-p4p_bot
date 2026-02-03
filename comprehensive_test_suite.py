"""
Comprehensive Multi-User Test Suite for EME P4P Bot
Simulates real-world scenarios with organizer and multiple participants
"""
import asyncio
import sys
import os
from datetime import datetime
from unittest.mock import Mock, AsyncMock, MagicMock

sys.path.insert(0, os.path.dirname(__file__))

from database.database import init_database, create_tables, get_session
from database.crud import (
    get_or_create_user, get_user_projects, create_project,
    create_category, create_item, get_project_by_id,
    get_project_categories, get_category_items
)
from database.models import CategoryType, VerificationType, ClaimType


class Color:
    """ANSI color codes for terminal output"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'


class ComprehensiveTestSuite:
    """Complete test suite simulating real multi-user workflows"""
    
    def __init__(self):
        self.results = []
        self.test_project_id = None
        self.test_invite_code = None
        
        # Test users
        self.users = {
            "organizer": {"telegram_id": 100001, "name": "Організатор", "username": "organizer"},
            "participant1": {"telegram_id": 100002, "name": "Учасник 1", "username": "participant1"},
            "participant2": {"telegram_id": 100003, "name": "Учасник 2", "username": "participant2"},
            "participant3": {"telegram_id": 100004, "name": "Учасник 3", "username": "participant3"}
        }
        
    def log(self, message: str, status: str = "INFO", indent: int = 0):
        """Log test progress with colors"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        colors = {
            "PASS": Color.OKGREEN,
            "FAIL": Color.FAIL,
            "ERROR": Color.FAIL,
            "INFO": Color.OKCYAN,
            "TEST": Color.OKBLUE,
            "SECTION": Color.HEADER + Color.BOLD
        }
        
        icons = {
            "PASS": "[PASS]",
            "FAIL": "[FAIL]",
            "ERROR": "[ERROR]",
            "INFO": "[INFO]",
            "TEST": "[TEST]",
            "SECTION": "==="
        }
        
        color = colors.get(status, "")
        icon = icons.get(status, "  ")
        
        indent_str = "  " * indent
        log_msg = f"{color}[{timestamp}] {icon} {indent_str}{message}{Color.ENDC}"
        print(log_msg)
        
        if status in ["PASS", "FAIL", "ERROR"]:
            self.results.append((status, message))
    
    # ========================================================================
    # TEST UTILITIES
    # ========================================================================
    
    async def register_user(self, user_key: str):
        """Register a test user in the database"""
        user_data = self.users[user_key]
        async with get_session() as session:
            user = await get_or_create_user(
                session,
                telegram_id=user_data["telegram_id"],
                first_name=user_data["name"],
                username=user_data["username"]
            )
            await session.commit()
            return user
    
    # ========================================================================
    # SCENARIO 1: ORGANIZER WORKFLOW
    # ========================================================================
    
    async def test_organizer_creates_project(self):
        """Organizer creates a project"""
        self.log("Organizer creates project", "TEST")
        
        try:
            async with get_session() as session:
                user = await get_or_create_user(
                    session,
                    telegram_id=self.users["organizer"]["telegram_id"],
                    first_name=self.users["organizer"]["name"],
                    username=self.users["organizer"]["username"]
                )
                
                project = await create_project(
                    session,
                    creator_id=user.id,
                    title="Шашлики на природі",
                    invite_code=f"TEST{datetime.now().strftime('%H%M%S')}",
                    description="Тестовий проект для перевірки функціоналу"
                )
                await session.commit()
                
                self.test_project_id = project.id
                self.test_invite_code = project.invite_code
                
                assert project.id is not None, "Project ID should be set"
                assert project.creator_id == user.id, "Creator should match"
                
                self.log(f"Project created: ID={project.id}, Code={project.invite_code}", "PASS", 1)
                
        except Exception as e:
            self.log(f"Project creation failed: {e}", "ERROR", 1)
    
    async def test_organizer_adds_categories(self):
        """Organizer adds multiple categories"""
        self.log("Organizer adds categories", "TEST")
        
        categories_to_add = [
            {"name": "Їжа", "type": CategoryType.FOOD, "icon": "🍖"},
            {"name": "Напої", "type": CategoryType.DRINKS, "icon": "🍺"},
            {"name": "Обладнання", "type": CategoryType.EQUIPMENT, "icon": "🔧"},
        ]
        
        try:
            async with get_session() as session:
                for i, cat_data in enumerate(categories_to_add):
                    category = await create_category(
                        session,
                        project_id=self.test_project_id,
                        name=cat_data["name"],
                        category_type=cat_data["type"],
                        icon=cat_data["icon"],
                        order=i
                    )
                    await session.commit()
                    
                    self.log(f"Category added: {cat_data['icon']} {cat_data['name']}", "PASS", 1)
                
                # Verify categories
                categories = await get_project_categories(session, self.test_project_id)
                assert len(categories) == 3, f"Expected 3 categories, got {len(categories)}"
                
        except Exception as e:
            self.log(f"Category addition failed: {e}", "ERROR", 1)
    
    async def test_organizer_adds_items(self):
        """Organizer adds items to categories"""
        self.log("Organizer adds items to categories", "TEST")
        
        items_to_add = [
            {
                "category_name": "Їжа",
                "items": [
                    {"name": "М'ясо для шашлику", "qty": 5.0, "unit": "кг", "cost": 500, "verify": VerificationType.WITNESSES},
                    {"name": "Овочі", "qty": 2.0, "unit": "кг", "cost": 100, "verify": VerificationType.SELF},
                ]
            },
            {
                "category_name": "Напої",
                "items": [
                    {"name": "Вода 1.5л", "qty": 10, "unit": "шт", "cost": 150, "verify": VerificationType.SELF},
                    {"name": "Сік", "qty": 5, "unit": "шт", "cost": 200, "verify": VerificationType.WITNESSES},
                ]
            },
            {
                "category_name": "Обладнання",
                "items": [
                    {"name": "Мангал", "qty": 1, "unit": "шт", "cost": 0, "verify": VerificationType.ORGANIZER},
                ]
            }
        ]
        
        try:
            async with get_session() as session:
                categories = await get_project_categories(session, self.test_project_id)
                category_map = {cat.name: cat for cat in categories}
                
                total_items = 0
                for cat_data in items_to_add:
                    category = category_map.get(cat_data["category_name"])
                    if not category:
                        self.log(f"Category not found: {cat_data['category_name']}", "FAIL", 1)
                        continue
                    
                    for item_data in cat_data["items"]:
                        item = await create_item(
                            session,
                            category_id=category.id,
                            name=item_data["name"],
                            quantity_total=item_data["qty"],
                            quantity_unit=item_data["unit"],
                            estimated_cost=item_data["cost"],
                            verification_type=item_data["verify"]
                        )
                        await session.commit()
                        total_items += 1
                        
                        self.log(
                            f"Item added: {item_data['name']} ({item_data['qty']} {item_data['unit']}) → {cat_data['category_name']}",
                            "PASS", 1
                        )
                
                self.log(f"Total items created: {total_items}", "INFO", 1)
                
        except Exception as e:
            self.log(f"Item addition failed: {e}", "ERROR", 1)
    
    async def test_organizer_views_project(self):
        """Organizer views project structure"""
        self.log("Organizer views project structure", "TEST")
        
        try:
            async with get_session() as session:
                project = await get_project_by_id(session, self.test_project_id)
                
                assert project is not None, "Project should exist"
                assert len(project.categories) == 3, f"Expected 3 categories, got {len(project.categories)}"
                
                total_items = sum(len(cat.items) for cat in project.categories)
                assert total_items == 5, f"Expected 5 items, got {total_items}"
                
                self.log(f"Project has {len(project.categories)} categories and {total_items} items", "PASS", 1)
                
                # Display structure
                for category in project.categories:
                    items = await get_category_items(session, category.id)
                    self.log(f"{category.icon} {category.name}: {len(items)} items", "INFO", 2)
                    for item in items:
                        self.log(f"  • {item.name} ({item.quantity_total} {item.quantity_unit})", "INFO", 3)
                
        except Exception as e:
            self.log(f"Project view failed: {e}", "ERROR", 1)
    
    # ========================================================================
    # SCENARIO 2: PARTICIPANT WORKFLOW
    # ========================================================================
    
    async def test_participant_joins_project(self):
        """Participants join via invite code"""
        self.log("Participants join project via invite", "TEST")
        
        for participant_key in ["participant1", "participant2", "participant3"]:
            try:
                user = await self.register_user(participant_key)
                
                # Simulate joining (normally done via /start {invite_code})
                from database.crud import add_project_participant
                async with get_session() as session:
                    await add_project_participant(session, self.test_project_id, user.id)
                    await session.commit()
                    
                    self.log(f"{self.users[participant_key]['name']} joined project", "PASS", 1)
                    
            except Exception as e:
                self.log(f"Join failed for {participant_key}: {e}", "ERROR", 1)
    
    async def test_participant_views_items(self):
        """Participants view available items"""
        self.log("Participants view available items", "TEST")
        
        try:
            async with get_session() as session:
                project = await get_project_by_id(session, self.test_project_id)
                
                for category in project.categories:
                    items = await get_category_items(session, category.id)
                    
                    for item in items:
                        # Simulate participant viewing item
                        assert item.name is not None, "Item should have name"
                        assert item.status.value == "available", f"Item should be available, got {item.status.value}"
                
                self.log("All items are viewable and available", "PASS", 1)
                
        except Exception as e:
            self.log(f"Item viewing failed: {e}", "ERROR", 1)
    
    async def test_participant_claims_items(self):
        """Participants claim items via basket"""
        self.log("Participants claim items", "TEST")
        
        # Map participants to items they will claim
        claims_plan = [
            ("participant1", "М'ясо для шашлику"),
            ("participant2", "Вода 1.5л"),
            ("participant3", "Мангал"),
        ]
        
        try:
            from database.crud import add_to_basket, get_user_basket, create_claim_from_basket_item, clear_user_basket, get_item_by_id
            from sqlalchemy import select
            from database.models import Item
            
            for participant_key, item_name in claims_plan:
                async with get_session() as session:
                    # Get user
                    user = await get_or_create_user(
                        session,
                        telegram_id=self.users[participant_key]["telegram_id"],
                        first_name=self.users[participant_key]["name"],
                        username=self.users[participant_key]["username"]
                    )
                    
                    # Find item
                    result = await session.execute(
                        select(Item).where(Item.name == item_name)
                    )
                    item = result.scalar_one_or_none()
                    
                    if not item:
                        self.log(f"Item '{item_name}' not found", "FAIL", 1)
                        continue
                    
                    # Add to basket
                    await add_to_basket(
                        session,
                        user_id=user.id,
                        item_id=item.id,
                        quantity=item.quantity_total,
                        claim_type=ClaimType.WILL_BUY,
                        estimated_cost=item.estimated_cost
                    )
                    await session.commit()
                    
                    # Confirm basket (create claims)
                    basket_items = await get_user_basket(session, user.id)
                    for basket_item in basket_items:
                        await create_claim_from_basket_item(session, basket_item)
                    await clear_user_basket(session, user.id)
                    await session.commit()
                    
                    self.log(f"{self.users[participant_key]['name']} claimed '{item_name}'", "PASS", 1)
                    
        except Exception as e:
            self.log(f"Item claiming failed: {e}", "ERROR", 1)
    
    # ========================================================================
    # SCENARIO 3: VERIFICATION WORKFLOW
    # ========================================================================
    
    async def test_claims_completion_and_verification(self):
        """Test claim completion and witness verification"""
        self.log("Testing claim completion and verification", "TEST")
        
        try:
            from database.crud import get_project_claims, update_claim_status, add_verification_confirmation
            from database.models import ClaimStatus
            
            async with get_session() as session:
                claims = await get_project_claims(session, self.test_project_id)
                
                self.log(f"Found {len(claims)} claims to process", "INFO", 1)
                
                for claim in claims:
                    # Mark as completed
                    await update_claim_status(session, claim.id, ClaimStatus.COMPLETED)
                    await session.commit()
                    
                    self.log(f"Claim completed: {claim.item.name} by {claim.user.first_name}", "PASS", 2)
                    
                    # If requires witnesses, add verification
                    if claim.item.verification_type == VerificationType.WITNESSES:
                        # Get a different user to verify
                        verifier_key = "participant2" if claim.user.telegram_id != self.users["participant2"]["telegram_id"] else "participant1"
                        verifier = await get_or_create_user(
                            session,
                            telegram_id=self.users[verifier_key]["telegram_id"],
                            first_name=self.users[verifier_key]["name"],
                            username=self.users[verifier_key]["username"]
                        )
                        
                        await add_verification_confirmation(session, claim.id, verifier.id)
                        await session.commit()
                        
                        # Auto-verify if enough witnesses
                        await update_claim_status(session, claim.id, ClaimStatus.VERIFIED)
                        await session.commit()
                        
                        self.log(f"Claim verified by {verifier.first_name}", "PASS", 2)
                    
                    elif claim.item.verification_type == VerificationType.SELF:
                        # Auto-verify
                        await update_claim_status(session, claim.id, ClaimStatus.VERIFIED)
                        await session.commit()
                        
                        self.log(f"Claim auto-verified (SELF)", "PASS", 2)
                
        except Exception as e:
            self.log(f"Verification failed: {e}", "ERROR", 1)
    
    # ========================================================================
    # SCENARIO 4: EDGE CASES
    # ========================================================================
    
    async def test_edge_cases(self):
        """Test edge cases and error handling"""
        self.log("Testing edge cases", "TEST")
        
        # Test 1: Empty basket confirmation
        try:
            from database.crud import get_user_basket, clear_user_basket
            
            async with get_session() as session:
                user = await get_or_create_user(
                    session,
                    telegram_id=999999,
                    first_name="Test User",
                    username="testuser"
                )
                
                basket = await get_user_basket(session, user.id)
                assert len(basket) == 0, "New user basket should be empty"
                
                self.log("Empty basket handled correctly", "PASS", 1)
                
        except Exception as e:
            self.log(f"Edge case test failed: {e}", "ERROR", 1)
        
        # Test 2: View empty project
        try:
            async with get_session() as session:
                user = await get_or_create_user(
                    session,
                    telegram_id=self.users["organizer"]["telegram_id"],
                    first_name=self.users["organizer"]["name"],
                    username=self.users["organizer"]["username"]
                )
                
                empty_project = await create_project(
                    session,
                    creator_id=user.id,
                    title="Empty Project",
                    invite_code=f"EMPTY{datetime.now().strftime('%H%M%S')}"
                )
                await session.commit()
                
                assert len(empty_project.categories) == 0, "New project should have no categories"
                
                self.log("Empty project created and viewable", "PASS", 1)
                
        except Exception as e:
            self.log(f"Empty project test failed: {e}", "ERROR", 1)
    
    # ========================================================================
    # MAIN TEST RUNNER
    # ========================================================================
    
    async def run_all_tests(self):
        """Run all test scenarios"""
        print("\n" + "="*70)
        print(f"{Color.HEADER}{Color.BOLD}COMPREHENSIVE MULTI-USER TEST SUITE{Color.ENDC}")
        print("="*70)
        print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        
        test_scenarios = [
            ("ORGANIZER WORKFLOW", [
                self.test_organizer_creates_project,
                self.test_organizer_adds_categories,
                self.test_organizer_adds_items,
                self.test_organizer_views_project,
            ]),
            ("PARTICIPANT WORKFLOW", [
                self.test_participant_joins_project,
                self.test_participant_views_items,
                self.test_participant_claims_items,
            ]),
            ("VERIFICATION WORKFLOW", [
                self.test_claims_completion_and_verification,
            ]),
            ("EDGE CASES", [
                self.test_edge_cases,
            ])
        ]
        
        for section_name, tests in test_scenarios:
            self.log(section_name, "SECTION")
            print()
            
            for test in tests:
                try:
                    await test()
                except Exception as e:
                    self.log(f"Unexpected error in {test.__name__}: {e}", "ERROR")
                print()
        
        # Summary
        self.print_summary()
    
    def print_summary(self):
        """Print test results summary"""
        print("="*70)
        print(f"{Color.BOLD}TEST RESULTS SUMMARY{Color.ENDC}")
        print("="*70)
        
        passed = sum(1 for status, _ in self.results if status == "PASS")
        failed = sum(1 for status, _ in self.results if status == "FAIL")
        errors = sum(1 for status, _ in self.results if status == "ERROR")
        total = passed + failed + errors
        
        print(f"Total: {total}")
        print(f"{Color.OKGREEN}[PASS] Passed: {passed}{Color.ENDC}")
        print(f"{Color.FAIL}[FAIL] Failed: {failed}{Color.ENDC}")
        print(f"{Color.FAIL}[ERROR] Errors: {errors}{Color.ENDC}")
        print("="*70)
        
        if failed > 0:
            print(f"\n{Color.FAIL}[FAIL] Failed Tests:{Color.ENDC}")
            for status, msg in self.results:
                if status == "FAIL":
                    print(f"  - {msg}")
        
        if errors > 0:
            print(f"\n{Color.FAIL}[ERROR] Errors:{Color.ENDC}")
            for status, msg in self.results:
                if status == "ERROR":
                    print(f"  - {msg}")
        
        # Save results
        with open("comprehensive_test_results.txt", "w", encoding="utf-8") as f:
            f.write(f"Comprehensive Test Results - {datetime.now()}\n")
            f.write("="*70 + "\n\n")
            f.write(f"Total: {total}\n")
            f.write(f"Passed: {passed}\n")
            f.write(f"Failed: {failed}\n")
            f.write(f"Errors: {errors}\n\n")
            for status, msg in self.results:
                f.write(f"{status}: {msg}\n")
        
        print(f"\nResults saved to: comprehensive_test_results.txt")


async def main():
    """Main entry point"""
    # Initialize database
    init_database()
    await create_tables()
    
    # Run tests
    suite = ComprehensiveTestSuite()
    await suite.run_all_tests()


if __name__ == "__main__":
    asyncio.run(main())
