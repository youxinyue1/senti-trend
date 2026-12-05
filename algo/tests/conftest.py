"""测试路径设置：让 tests 目录下的用例可以直接导入 algo 顶层模块。

仓库中算法服务以 `uvicorn main:app` 平铺启动，模块之间用绝对导入；
因此测试也按同样的方式导入（`import cluster`），不构造包。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
