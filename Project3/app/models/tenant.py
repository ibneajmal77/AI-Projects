from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Tenant(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "tenants"

    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # insurance|legal|banking|healthcare
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    monthly_doc_limit: Mapped[int] = mapped_column(Integer, default=10_000, nullable=False)
    gdpr_scope: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    hipaa_scope: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    users: Mapped[list["User"]] = relationship("User", back_populates="tenant")  # noqa: F821
    documents: Mapped[list["Document"]] = relationship("Document", back_populates="tenant")  # noqa: F821
