"""
常用参数速查：
    primary_key=True    主键（唯一标识一行，自动带索引）
    autoincrement=True  自增（插入时不填 id，数据库自动给 1、2、3...）
    unique=True         值不能重复（重复插入会报错）
    index=True          建索引，查询更快（索引像书的目录，用空间换时间）
    nullable=False      不允许为空
    default=...         插入时由 Python 侧填默认值
    server_default=...  由数据库侧填默认值（连手工写 SQL 插入也生效）
    onupdate=...        每次 UPDATE 时自动刷新（适合"最后修改时间"）
    comment="..."       给列加注释，用数据库工具打开时能看到，方便日后看懂表
    ForeignKey("表.列") 外键：这一列存的是另一张表某行的 id，数据库会帮你保证"它确实存在"
"""
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.utils.nickname import random_nickname  # 随机昵称生成


'''用户表'''
class User(Base):
    __tablename__ = "user"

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
    nickname: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default=random_nickname,
        comment="昵称",
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="密码",
    )
    createtime: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.now,
        comment="注册时间",
    )
    auth_limit: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="权限1",
    )
    auth_super: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
        comment="权限2",
    )

    # 用于链接的键
    profile: Mapped["UserProfile | None"] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
        lazy="selectin",  # 异步里一定要用这个！查询这张表的同时顺便把关联表查出来！！！
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r} nickname={self.nickname!r}>"


'''用户基本信息（一个用户只有一条）'''
class UserProfile(Base):
    __tablename__ = "user_profile"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键"
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user.id"),
        unique=True,
        index=True,
        nullable=False,
        comment="所属用户 id",
    )
    birthday: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        comment="生日",
    )
    height_cm: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="身高(厘米)",
    )
    gender: Mapped[str | None] = mapped_column(
        String(8),
        nullable=True,
        comment="性别:male/female/other",
    )
    max_hr: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="最大心率",
    )
    resting_hr: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="静息心率",
    )

    # ---- 下面三个是"分析用的基准值"，没有它们算不出训练强度 ----
    # 数据来源：能被高驰拿到的就自动同步进来（VO2max、阈值配速），拿不到的让用户自己填（体重）
    weight_kg: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="体重(公斤)，算卡路里和训练冲量要用",
    )
    threshold_pace_s: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="阈值配速(秒/公里)，如 279 表示 4:39/km",
    )
    vo2max: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="最大摄氧量 VO2max",
    )

    updatetime: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="资料最后更新时间",
    )

    # 用于链接的键                                                 一定要选这个！！！
    user: Mapped["User"] = relationship(back_populates="profile", lazy="selectin")

    def __repr__(self) -> str:
        return f"<UserProfile id={self.id} user_id={self.user_id}>"
