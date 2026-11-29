from sqlalchemy.orm import DeclarativeBase

# 所有表的父类，Base.metadata 里装着全部表结构。
class Base(DeclarativeBase):
    pass