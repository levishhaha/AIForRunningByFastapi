import re
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)


# 去掉字符串空格
def _remove_all_whitespace(value):
    if isinstance(value, str):
        return re.sub(r"\s+", "", value)
    return value
# 单独写昵称校验规则       作用：校验数据前县知县这个函数，去除空格     在str上增加的规则，为什么不用field？可能专业一点？我不需要考虑
Nickname = Annotated[str, BeforeValidator(_remove_all_whitespace), StringConstraints(min_length=1, max_length=64),]


'''注册校验'''
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(
        min_length=6,
        max_length=64,
        description="密码",
    )
    # 要用str类型，错误示例：传入001122,校验完->1122
    captcha: str = Field(min_length=6,max_length=6)
    

'''返回数据校验'''
class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # 开启可以校验对象（类）

    id: int
    email: EmailStr
    nickname: str
    createtime: datetime
    auth_limit: int
    auth_super: int


'''获取验证码校验'''
class CaptchaRequest(BaseModel):
    email: EmailStr


'''登录校验'''
class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(
        min_length=6,
        max_length=64,
        description="密码",
    )


'''修改资料的参数'''
class UserUpdate(BaseModel):
    nickname: Nickname


'''修改密码（已登录：要输旧密码）'''
class PasswordChange(BaseModel):
    old_password: str = Field(min_length=6, max_length=64, description="当前密码")
    new_password: str = Field(min_length=6, max_length=64, description="新密码（8 位以上更安全）")


'''忘记密码（未登录：靠邮箱验证码重置）'''
class PasswordReset(BaseModel):
    email: EmailStr
    captcha: str = Field(min_length=6, max_length=6, description="邮箱收到的 6 位验证码")
    new_password: str = Field(min_length=6, max_length=64, description="新密码（8 位以上更安全）")


'''登录成功后的返回:token和用户信息'''
class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


'''性别选项'''
class Gender(StrEnum):
    male = "male"
    female = "female"
    other = "other"


'''用户基本信息的返回结构'''
class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    birthday: date | None
    height_cm: int | None
    gender: Gender | None
    max_hr: int | None
    resting_hr: int | None
    updatetime: datetime


'''修改用户基本信息的入参'''
class ProfileUpdate(BaseModel):
    birthday: date | None = Field(default=None, description="生日，格式 2000-05-20")
    height_cm: int | None = Field(default=None, ge=50, le=250, description="身高(厘米)")
    gender: Gender | None = Field(default=None, description="male / female / other")
    max_hr: int | None = Field(default=None, ge=100, le=250, description="最大心率(bpm)")
    resting_hr: int | None = Field(default=None, ge=30, le=150, description="静息心率(bpm)")

    # 不让用户将字段改为空值
    @field_validator("*", mode="before")
    @classmethod
    def _reject_null(cls, value, info: ValidationInfo):
        if value is None:
            raise ValueError(f"{info.field_name} 不能改成空值")
        return value

    # 单独对生日做校验。为什么不跟前面的_remove_all_whitespace函数一样单独拎出来写？因为_remove_all_whitespace是预处理，在解析前就得完成，而生日是在解析后进行处理的，所以校验要这样写。嗯有点麻烦
    @field_validator("birthday")
    @classmethod
    def _check_birthday(cls, value: date | None) -> date | None:
        if value is None:
            return value
        if value > date.today():
            raise ValueError("生日不能是未来的日期")
        if value.year < 1900:
            raise ValueError("生日太早了，请检查")
        return value
    