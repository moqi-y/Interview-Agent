"""日志处理工具。

提供统一的日志记录器，支持 UTF-8 编码，确保中文日志能够
正确写入文件并在控制台正常显示。
"""

import logging
import os
import sys

# 日志目录与文件
LOG_DIR = "logs"
LOG_FILE = os.path.join(LOG_DIR, "log_file.log")

# 日志格式：时间 - 名称 - 级别 - 消息
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


def _build_logger(name: str = "interview_agent") -> logging.Logger:
    """构建并配置全局日志记录器。

    - 文件输出使用 UTF-8 编码，避免中文乱码。
    - 控制台输出便于实时观察运行状态。
    - 通过判断已有 handler，避免重复添加导致日志重复打印。
    """
    os.makedirs(LOG_DIR, exist_ok=True)

    log = logging.getLogger(name)
    log.setLevel(logging.INFO)

    # 已配置过则直接复用，防止重复添加 handler
    if log.handlers:
        return log

    # 在 Windows 等非 UTF-8 控制台下，重配置 stdout 编码，避免中文乱码
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    formatter = logging.Formatter(LOG_FORMAT)

    # 文件处理器：UTF-8 编码，确保中文正确保存
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)
    log.addHandler(file_handler)

    # 控制台处理器
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setLevel(logging.INFO)
    stream_handler.setFormatter(formatter)
    log.addHandler(stream_handler)

    # 避免日志向 root logger 传播造成重复输出
    log.propagate = False

    return log


# 全局共享的日志记录器
logger = _build_logger()
