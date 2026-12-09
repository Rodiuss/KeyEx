"""Корневой conftest.py.

pytest импортирует этот файл до сбора тестов, поэтому корень проекта
гарантированно попадает в sys.path — и пакеты core / screens / widgets
становятся импортируемыми из тестов.

Без этого запуск `pytest` из корня падал бы на ModuleNotFoundError, если
пакеты не установлены в окружение (в проекте нет pyproject/setup.py).
"""

import sys
from pathlib import Path

# .../project/conftest.py -> .../project
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
