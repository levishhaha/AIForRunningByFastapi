
import asyncio
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


'''封装邮件函数'''
def _build_message(to_email: str, code: str) -> EmailMessage:
    # 标题、发件人、收件人、正文
    message = EmailMessage()

    # 邮件标题。注意：验证码放在标题里也是常见做法，手机上不用点开就能看到
    message["Subject"] = f"AIForRunning登录验证码：{code}"

    # 发件人必须是 SMTP 登录的那个邮箱，否则 QQ 服务器会拒绝
    message["From"] = settings.smtp_user
    message["To"] = to_email

    # 正文（纯文本版）。set_content 会自动处理编码问题
    message.set_content(
        f"你的登录验证码是：{code}\n\n"
        f"有效期 {5} 分钟，请勿告诉他人。\n"
        f"如果不是你本人操作，忽略这封邮件即可。\n"
    )
    return message


'''发送邮件函数'''
def _send_sync(to_email: str, code: str) -> None:
    message = _build_message(to_email, code)

    # with 语句：不管成功还是报错，退出时都会自动关闭连接，不用手写 close()
    # timeout=10 很重要：不设的话网络不通时会卡很久很久
    with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=10) as server:
        # login(用户名, 授权码) —— 第二个参数放的是授权码，不是QQ密码
        server.login(settings.smtp_user, settings.smtp_password)
        # send_message 会自动根据 message 里的 From/To 和内容投递
        server.send_message(message)


'''组装和发送邮件'''
async def send_captcha_mail(to_email: str, code: str) -> None:
    if not settings.smtp_configured:
        logger.warning("[开发模式] 当前未配置SMTP，验证码信息：%s -> %s", to_email, code,)
        return

    # to_thread(函数, 参数...) —— 函数名不加括号，参数平铺在后面
    await asyncio.to_thread(_send_sync, to_email, code)
