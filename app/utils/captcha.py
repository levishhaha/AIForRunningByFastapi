import secrets


CODE_LENGTH = 6

'''验证码生成工具'''
def generate_code(length: int = CODE_LENGTH) -> str:
    return "".join(str(secrets.randbelow(10)) for _ in range(length))
