"""Seed the database with sample tenants, users, and demo documents."""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.core.security import hash_password
from app.db.session import AsyncSessionLocal, engine
from app.models.base import Base
from app.models.tenant import Tenant
from app.models.user import User, UserRole


async def seed():
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        # Seed tenants
        tenants_data = [
            {"slug": "axa-insurance", "name": "AXA Insurance", "industry": "insurance", "gdpr_scope": True},
            {"slug": "clifford-chance", "name": "Clifford Chance LLP", "industry": "legal", "gdpr_scope": True},
            {"slug": "hsbc-banking", "name": "HSBC Bank", "industry": "banking", "gdpr_scope": True, "hipaa_scope": False},
            {"slug": "nhs-health", "name": "NHS Digital", "industry": "healthcare", "gdpr_scope": True, "hipaa_scope": True},
        ]

        tenants = []
        for t_data in tenants_data:
            tenant = Tenant(**t_data)
            db.add(tenant)
            tenants.append(tenant)
        await db.flush()

        # Seed users for each tenant
        roles = [UserRole.ADMIN, UserRole.OPERATOR, UserRole.REVIEWER, UserRole.READONLY]
        for i, tenant in enumerate(tenants):
            for role in roles:
                user = User(
                    tenant_id=tenant.id,
                    email=f"{role}@{tenant.slug}.com",
                    hashed_password=hash_password("Password123!"),
                    full_name=f"{role.capitalize()} User at {tenant.name}",
                    role=role,
                )
                db.add(user)

        await db.commit()
        print(f"Seeded {len(tenants)} tenants and {len(tenants) * len(roles)} users.")
        for tenant in tenants:
            print(f"  {tenant.slug}: admin@{tenant.slug}.com / Password123!")


if __name__ == "__main__":
    asyncio.run(seed())
