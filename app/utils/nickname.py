'''随机昵称生成'''
import random
import string


_CHARS = string.ascii_letters + string.digits

DEFAULT_LENGTH = 8


def random_nickname(length: int = DEFAULT_LENGTH) -> str:
    return "".join(random.choices(_CHARS, k=length))
