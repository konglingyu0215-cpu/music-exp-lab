import os, sys

# 不生成 __pycache__ / *.pyc：技能目录保持干净（代价是每次多几毫秒编译）
sys.dont_write_bytecode = True

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mxl.cli import main

if __name__ == "__main__":
    sys.exit(main())
