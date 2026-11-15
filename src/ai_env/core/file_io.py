"""여러 core 모듈이 함께 쓰는 파일 저장 유틸리티."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def atomic_write(path: Path, data: bytes) -> None:
    """같은 디렉터리의 임시 파일에서 완전한 내용만 원자적으로 공개한다.

    Args:
        path: 저장할 대상 경로. 부모 디렉터리가 없으면 만든다.
        data: 저장할 전체 바이트.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
