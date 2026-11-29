
from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


'''邮箱验证码表'''
class Captcha(Base):
    __tablename__ = "captcha"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键"
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
        comment="邮箱",
    )

    code: Mapped[str] = mapped_column(
        String(6),
        nullable=False,
        comment="6位验证码",
    )

    createtime: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.now,
        comment="创建时间",
    )

    expiretime: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        comment="过期时间",
    )

    failcount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="校验失败次数",
    )

    def __repr__(self) -> str:
        return f"<Captcha email={self.email!r} code={self.code!r}>"
