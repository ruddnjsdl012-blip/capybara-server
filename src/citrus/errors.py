# 게임이 알아볼 수 있는 코드와 상태 코드를 함께 담는 오류
class CitrusError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def email_exists():
    return CitrusError(400, "email_exists", "이미 가입한 이메일입니다.")


def invalid_credentials():
    return CitrusError(401, "invalid_credentials", "이메일 또는 비밀번호가 올바르지 않습니다.")


def email_not_confirmed():
    return CitrusError(403, "email_not_confirmed", "가입했습니다. 보내 드린 메일을 확인한 뒤 로그인해 주세요.")


def too_many_signups():
    return CitrusError(429, "too_many_signups", "가입 요청이 너무 많습니다. 잠시 뒤 다시 해 주세요.")


def weak_password():
    return CitrusError(400, "weak_password", "더 안전한 비밀번호로 해 주세요.")


def unauthorized():
    return CitrusError(401, "unauthorized", "로그인이 필요합니다.")


def save_conflict():
    return CitrusError(409, "save_conflict", "다른 곳에서 먼저 저장한 데이터가 있습니다.")


def invalid_save(message: str):
    return CitrusError(422, "invalid_save", message)


def already_claimed():
    return CitrusError(409, "already_claimed", "오늘은 이미 받았습니다.")


def no_spins():
    return CitrusError(409, "no_spins", "오늘 돌릴 수 있는 횟수를 모두 썼습니다.")


def store_unavailable():
    return CitrusError(503, "store_unavailable", "데이터베이스에 연결하지 못했습니다.")
