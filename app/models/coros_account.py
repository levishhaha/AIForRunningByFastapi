"""高驰授权表。

一个用户对应一条记录：他把自己的高驰账号授权给我们之后，
这里存着他专属的 access_token / refresh_token。

为什么单独一张表，不塞进 user 表：
    1. 没连高驰的用户，这张表里就没有他的行，逻辑更干净
    2. token 会频繁刷新（写操作多），分开放不容易和用户资料互相干扰
    3. 以后想支持"一个人连两个高驰账号"，把 unique 去掉就行
"""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


'''高驰授权信息（token 都是加密后存的，见 utils/crypto.py）'''
class CorosAccount(Base):
    __tablename__ = "coros_account"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user.id"),
        unique=True,  # 一个用户只能绑一个高驰账号
        index=True,
        nullable=False,
        comment="所属用户 id",
    )
    coros_user_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="高驰那边的用户 id（排查问题用）"
    )

    access_token: Mapped[str] = mapped_column(
        Text, nullable=False, comment="访问令牌（加密存储）"
    )
    refresh_token: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="刷新令牌（加密存储），过期时用它换新的"
    )
    scope: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="授权范围，如 openid mcp.tools offline_access"
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="access_token 过期时间（本地时间）"
    )

    updatetime: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="最后更新时间",
    )

    def __repr__(self) -> str:
        return f"<CorosAccount user_id={self.user_id} expires_at={self.expires_at}>"
