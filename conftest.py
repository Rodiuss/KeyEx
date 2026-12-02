"""Корневой conftest.py.

pytest импортирует этот файл до сбора тестов, поэтому корень проекта
гарантированно попадает в sys.path — и пакеты core / screens / widgets
становятся импортируемыми из тестов.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
