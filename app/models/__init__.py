'''必要文件，导入部分不能省'''
from app.models.user import User, UserProfile
from app.models.captcha import Captcha
from app.models.activity import Activity
from app.models.activity_lap import ActivityLap
from app.models.activity_stream import ActivityStream
from app.models.daily_metrics import DailyMetric
from app.models.ai_report import AiReport
from app.models.chat_message import ChatMessage
from app.models.chat_session import ChatSession
from app.models.coros_account import CorosAccount


# 这里漏掉一个模型，create_all 就不会建那张表，运行时报 "no such table"
__all__ = [
    "User",
    "UserProfile",
    "Captcha",
    "Activity",
    "ActivityLap",
    "ActivityStream",
    "DailyMetric",
    "AiReport",
    "ChatMessage",
    "ChatSession",
    "CorosAccount",
]
