"""
自定义 Logger 模块

本模块提供了一个自定义的日志记录器，支持将日志同时输出到终端和文件。

使用方法：
    from vllm.my_logger import get_logger

    # 通过 endpoint 获取 logger
    # endpoint 可以是 "127.0.0.1:8000" 或 "localhost:8080" 等格式
    logger = get_logger("127.0.0.1:8000")

    # 使用标准的 logging 方法
    logger.info("这是一条信息日志")
    logger.debug("这是一条调试日志")
    logger.warning("这是一条警告日志")
    logger.error("这是一条错误日志")
    logger.critical("这是一条严重错误日志")

功能说明：
    1. 通过输入 endpoint 进行初始化，endpoint 会被保存为 ip + 端口的形式
       （例如 "127.0.0.1:8000"）
    2. 日志会同时输出到终端和文件：
       - 终端：使用 StreamHandler 输出到标准输出
       - 文件：保存路径为 VLLM_MY_LOGGER_DIR/VLLM_MY_LOGGER_EXP_NAME/{endpoint}.log
       - 如果环境变量 VLLM_MY_LOGGER_DIR 或 VLLM_MY_LOGGER_EXP_NAME 不存在，
         则保存在脚本所在目录下的 tmp 文件夹中
    3. 如果日志文件目录不存在，会自动创建
    4. 每个 endpoint 对应一个独立的 logger，避免日志混淆

环境变量：
    VLLM_MY_LOGGER_DIR: 日志文件保存的根目录（可选）
    VLLM_MY_LOGGER_EXP_NAME: 实验名称，作为日志文件保存的子目录（可选）

示例：
    # 设置环境变量（可选）
    import os
    os.environ["VLLM_MY_LOGGER_DIR"] = "/path/to/logs"
    os.environ["VLLM_MY_LOGGER_EXP_NAME"] = "experiment_1"

    # 获取 logger
    logger = get_logger("127.0.0.1:8000")
    # 日志文件将保存在: /path/to/logs/experiment_1/127.0.0.1:8000.log

    # 如果不设置环境变量
    logger = get_logger("127.0.0.1:8000")
    # 日志文件将保存在: {脚本所在目录}/tmp/127.0.0.1:8000.log
"""

import logging
import os
from pathlib import Path


# 存储已创建的 logger，避免重复创建
_loggers: dict[str, logging.Logger] = {}


def _normalize_endpoint(endpoint: str) -> str:
    """
    规范化 endpoint 格式，确保是 ip:port 的形式

    任务：将输入的 endpoint 转换为标准的 ip:port 格式
    实现方案：如果 endpoint 已经是 ip:port 格式则直接返回，否则进行必要的转换
    """
    # 移除可能的协议前缀（如 http://, https://）
    endpoint = endpoint.replace("http://", "").replace("https://", "")

    # 如果包含路径，只保留 host:port 部分
    if "/" in endpoint:
        endpoint = endpoint.split("/")[0]

    # 确保格式为 ip:port
    if ":" not in endpoint:
        raise ValueError(f"endpoint 格式不正确，应为 'ip:port' 格式，得到: {endpoint}")

    return endpoint


def _get_log_file_path(endpoint: str) -> Path:
    """
    获取日志文件的保存路径

    任务：根据环境变量或默认路径确定日志文件保存位置
    实现方案：
        1. 优先读取环境变量 VLLM_MY_LOGGER_DIR 和 VLLM_MY_LOGGER_EXP_NAME
        2. 如果环境变量存在，使用
           VLLM_MY_LOGGER_DIR/VLLM_MY_LOGGER_EXP_NAME/{endpoint}.log
        3. 如果环境变量不存在，使用脚本所在目录下的 tmp/{endpoint}.log
        4. 确保目录存在，不存在则创建
    """
    # 规范化 endpoint
    normalized_endpoint = _normalize_endpoint(endpoint)

    # 读取环境变量
    log_dir = os.environ.get("VLLM_MY_LOGGER_DIR")
    exp_name = os.environ.get("VLLM_MY_LOGGER_EXP_NAME")

    if log_dir and exp_name:
        # 使用环境变量指定的路径
        log_path = Path(log_dir) / exp_name / f"{normalized_endpoint}.log"
    else:
        # 使用默认路径：脚本所在目录下的 tmp 文件夹
        # 获取当前脚本所在目录
        script_dir = Path(__file__).parent.absolute()
        log_path = script_dir / "tmp" / f"{normalized_endpoint}.log"

    # 确保目录存在
    log_path.parent.mkdir(parents=True, exist_ok=True)

    return log_path


def _create_logger(endpoint: str) -> logging.Logger:
    """
    创建并配置 logger

    任务：为指定的 endpoint 创建一个新的 logger，配置终端和文件输出
    实现方案：
        1. 创建独立的 logger（使用 endpoint 作为 logger 名称）
        2. 设置日志级别为 DEBUG（允许所有级别的日志）
        3. 添加 StreamHandler 用于终端输出
        4. 添加 FileHandler 用于文件输出
        5. 配置统一的日志格式，包含时间、级别、endpoint 和消息
    """
    normalized_endpoint = _normalize_endpoint(endpoint)
    log_file_path = _get_log_file_path(endpoint)

    # 创建 logger，使用 endpoint 作为名称以确保唯一性
    logger = logging.getLogger(f"vllm.my_logger.{normalized_endpoint}")
    logger.setLevel(logging.DEBUG)

    # 避免重复添加 handler（如果 logger 已经存在 handlers）
    if logger.handlers:
        return logger

    # 定义日志格式
    # 格式：时间戳 [级别] [endpoint] 消息内容
    log_format = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 创建终端输出 handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG)
    console_handler.setFormatter(log_format)
    logger.addHandler(console_handler)

    # 创建文件输出 handler
    file_handler = logging.FileHandler(log_file_path, mode="a", encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(log_format)
    logger.addHandler(file_handler)

    # 防止日志向上传播到根 logger
    logger.propagate = False

    return logger


def get_logger(endpoint: str) -> logging.Logger:
    """
    获取指定 endpoint 的 logger

    任务：提供统一的接口获取 logger，支持缓存已创建的 logger
    实现方案：
        1. 规范化 endpoint 格式
        2. 检查是否已经为该 endpoint 创建过 logger（使用缓存）
        3. 如果不存在则创建新的 logger
        4. 返回可直接使用的 logger 对象

    参数:
        endpoint: 端点地址，格式为 "ip:port"（例如 "127.0.0.1:8000"）

    返回:
        logging.Logger: 配置好的 logger 对象，支持标准的 logging 方法
                        (info, debug, warning, error, critical 等)

    示例:
        >>> logger = get_logger("127.0.0.1:8000")
        >>> logger.info("服务启动")
        >>> logger.error("发生错误")
    """
    normalized_endpoint = _normalize_endpoint(endpoint)

    # 如果已经创建过该 endpoint 的 logger，直接返回
    if normalized_endpoint in _loggers:
        return _loggers[normalized_endpoint]

    # 创建新的 logger
    logger = _create_logger(endpoint)

    # 缓存 logger
    _loggers[normalized_endpoint] = logger

    return logger
