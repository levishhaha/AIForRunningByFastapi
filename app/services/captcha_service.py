'''验证码相关业务'''
import hmac
import logging
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.captcha import Captcha
from app.services import user_service
from app.utils.captcha import generate_code
from app.utils.mail import send_captcha_mail
from app.core.config import settings

logger = logging.getLogger(__name__)


CODE_EXPIRE_MINUTES = settings.code_expire_minutes  # 验证码有效期（分钟）
RESEND_INTERVAL_SECONDS = settings.resend_interval_swconds  # 同一邮箱两次发送的最小间隔（秒）
MAX_FAIL_COUNT = settings.max_fail_count  # 最多允许错几次，超过就作废


'''验证码相关的业务异常'''
class CaptchaError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        self.detail = detail  # 给前端看的提示文字
        self.status_code = status_code  # 建议用的 HTTP 状态码
        super().__init__(detail)


'''按邮箱取出验证码记录'''
async def _get_by_email(db: AsyncSession, email: str) -> Captcha | None:
    result = await db.execute(select(Captcha).where(Captcha.email == email))
    return result.scalar_one_or_none()


'''删掉所有已经过期的记录，返回删了几行'''
async def cleanup_expired(db: AsyncSession) -> int:
    result = await db.execute(delete(Captcha).where(Captcha.expiretime < datetime.now()))
    # 也可以不提交，等待后续数据库操作一起提交，但是我是新手
    await db.commit()
    # rowcount 是这次删掉的行数，调试时打日志很有用
    return result.rowcount or 0


'''发送验证码+限流'''
async def create_and_send(db: AsyncSession, email: str) -> None:
    # 统一小写
    email = email.strip().lower()

    # 清理过时的验证码
    removed = await cleanup_expired(db)
    if removed:
        logger.info("清理了 %d 条过期验证码", removed)

    # 限流：距离上次发送不足60秒就拒绝
    row = await _get_by_email(db, email)
    now = datetime.now()
    if row is not None:
        waited = (now - row.createtime).total_seconds()  # 验证码存在时间，需要用total_seconds()
        if waited < RESEND_INTERVAL_SECONDS:
            # int(...) + 1 是为了"向上取整"，让提示更保守（还剩 0.3 秒时也说 1 秒）
            left = int(RESEND_INTERVAL_SECONDS - waited) + 1
            raise CaptchaError(f"发送太频繁，请 {left} 秒后再试", status_code=429)

    # 生成验证码和过期时间
    code = generate_code()
    expiretime = now + timedelta(minutes=CODE_EXPIRE_MINUTES)

    # 先发信。小细节：避免邮件没有发送出去却将验证码储存到数据库的情况
    try:
        await send_captcha_mail(email, code)
    except Exception as exc:
        logger.exception("验证码邮件发送失败：%s", email)
        raise CaptchaError("验证码发送失败，请稍后再试", status_code=503) from exc

    # 写库：有记录就改，没记录就新增
    if row is None:
        db.add(
            Captcha(
                email=email,
                code=code,
                createtime=now,
                expiretime=expiretime,
                failcount=0,
            )
        )
    else:
        row.code = code
        row.createtime = now
        row.expiretime = expiretime
        row.failcount = 0

    await db.commit()


'''校验验证码'''
async def verify(db: AsyncSession, email: str, code: str) -> None:
    email = email.strip().lower()
    row = await _get_by_email(db, email)
    now = datetime.now()

    # 没有记录
    if row is None:
        raise CaptchaError("请先获取邮箱验证码")

    # 过期了
    if row.expiretime < now:
        await db.delete(row)
        await db.commit()
        raise CaptchaError("验证码已过期，请重新获取")

    # 验证码错误
    if not hmac.compare_digest(row.code, code):
        row.failcount += 1  # 累计错误次数
        if row.failcount >= MAX_FAIL_COUNT:
            await db.delete(row)
            await db.commit()
            raise CaptchaError("验证码错误次数过多，请重新获取")
        left = MAX_FAIL_COUNT - row.failcount
        await db.commit()
        raise CaptchaError(f"验证码错误，还可以尝试 {left} 次")

    # 验证通过
    await db.delete(row)
    await db.commit()
