"""비밀번호·세션 토큰 처리 (TTJ070, F-A1~A3).

여기 있는 함수들이 이 서비스에서 가장 조용히 틀리기 쉬운 부분이다.
바꾸기 전에 `docs/spec/functional-spec.md` F-A1~A3 를 읽을 것.
"""

import hashlib
import secrets

import bcrypt

# 임시 비밀번호에 쓰는 문자. 사람이 읽고 옮겨 적어야 하므로
# 헷갈리는 0/O, 1/l/I 를 뺀다 (F-A3)
_TEMP_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"

# 아이디가 없을 때도 검증에 같은 시간을 쓰기 위한 더미 해시.
# 이게 없으면 "없는 아이디"는 해시 비교를 건너뛰어 응답이 빨라지고,
# 그 시간 차이만으로 계정 존재 여부가 드러난다 (F-A1)
_DUMMY_HASH = bcrypt.hashpw(b"dummy-password-for-timing", bcrypt.gensalt()).decode()


def hash_password(raw: str) -> str:
    # bcrypt 는 72바이트를 넘는 입력을 조용히 잘라낸다. 미리 자르고 넘긴다
    return bcrypt.hashpw(raw.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(raw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(raw.encode()[:72], hashed.encode())
    except ValueError:
        # 손상된 해시 문자열 — 검증 실패로 처리한다
        return False


def waste_password_time() -> None:
    """계정을 못 찾았을 때 호출한다. 응답 시간을 맞추는 것이 유일한 목적이다."""
    bcrypt.checkpw(b"dummy-password-for-timing", _DUMMY_HASH.encode())


def make_temporary_password(length: int = 8) -> str:
    """관리자가 직원에게 구두·메신저로 전달할 값. 읽어 옮기기 쉬워야 한다."""
    body = "".join(secrets.choice(_TEMP_ALPHABET) for _ in range(length))
    return f"{body[: length // 2]}-{body[length // 2 :]}"


def make_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """세션 토큰은 원문 대신 해시로 저장한다.

    비밀번호와 달리 매 요청 조회해야 해서 bcrypt 는 너무 느리다.
    토큰 자체가 256비트 난수라 추측이 불가능하므로 sha256 로 충분하다.
    """
    return hashlib.sha256(token.encode()).hexdigest()


def normalize_org_code(code: str) -> str:
    """회사코드는 대소문자를 구분하지 않는다 — 저장·비교 모두 대문자."""
    return code.strip().upper()
