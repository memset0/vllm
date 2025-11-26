"""
自定义 Logger 模块

本模块提供了一个自定义的日志记录器，支持将日志同时输出到终端和文件。

使用方法：
    from vllm.my_logger import get_logger

    # 直接获取 logger（不需要参数）
    logger = get_logger()

    # 使用标准的 logging 方法
    logger.info("这是一条信息日志")
    logger.debug("这是一条调试日志")
    logger.warning("这是一条警告日志")
    logger.error("这是一条错误日志")
    logger.critical("这是一条严重错误日志")

功能说明：
    1. 第一次调用 get_logger() 时从环境变量
       VLLM_OPENAI_SERVER_ENDPOINT 读取 endpoint
    2. 自动初始化一个根 logger，所有通过 get_logger() 获取的都是同一个 logger
    3. 日志会同时输出到终端和文件：
       - 终端：使用 StreamHandler 输出到标准输出
       - 文件：保存路径为
         VLLM_MY_LOGGER_DIR/VLLM_MY_LOGGER_EXP_NAME/{endpoint}.log
    4. 如果日志文件目录不存在，会自动创建
    5. 环境变量 VLLM_MY_LOGGER_DIR 和 VLLM_MY_LOGGER_EXP_NAME 必须设置，
       如果不存在会报错并退出进程

环境变量（必需）：
    VLLM_OPENAI_SERVER_ENDPOINT: OpenAI server 的 endpoint，
        格式为 "ip:port"（必需）
    VLLM_MY_LOGGER_DIR: 日志文件保存的根目录（必需）
    VLLM_MY_LOGGER_EXP_NAME: 实验名称，作为日志文件保存的子目录（必需）

示例：
    # 设置环境变量（必需）
    import os
    os.environ["VLLM_OPENAI_SERVER_ENDPOINT"] = "127.0.0.1:8000"
    os.environ["VLLM_MY_LOGGER_DIR"] = "/path/to/logs"
    os.environ["VLLM_MY_LOGGER_EXP_NAME"] = "experiment_1"

    # 第一次调用 get_logger() 时会自动初始化根 logger
    from vllm.my_logger import get_logger

    # 获取 logger（第一次调用时会自动初始化）
    logger = get_logger()
    # 日志文件将保存在: /path/to/logs/experiment_1/127.0.0.1:8000.log

    # 注意：如果不设置环境变量，第一次调用 get_logger() 时会报错
"""

import logging
import os
from pathlib import Path


# 根 logger，在第一次调用 get_logger() 时初始化
_root_logger: logging.Logger | None = None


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
        raise ValueError(
            f"endpoint 格式不正确，应为 'ip:port' 格式，得到: {endpoint}"
        )

    return endpoint


def _get_log_file_path(endpoint: str) -> Path:
    """
    获取日志文件的保存路径

    任务：根据环境变量确定日志文件保存位置
    实现方案：
        1. 读取环境变量 VLLM_MY_LOGGER_DIR 和 VLLM_MY_LOGGER_EXP_NAME
        2. 如果环境变量不存在，报错并退出进程
        3. 使用 VLLM_MY_LOGGER_DIR/VLLM_MY_LOGGER_EXP_NAME/{endpoint}.log
        4. 确保目录存在，不存在则创建
    """
    # 规范化 endpoint
    normalized_endpoint = _normalize_endpoint(endpoint)

    # 读取环境变量
    log_dir = os.environ.get("VLLM_MY_LOGGER_DIR")
    exp_name = os.environ.get("VLLM_MY_LOGGER_EXP_NAME")

    # 检查环境变量是否存在
    if not log_dir:
        raise (
            "错误: 环境变量 VLLM_MY_LOGGER_DIR 未设置。"
            + "请设置该环境变量指定日志文件保存的根目录。"
        )

    if not exp_name:
        raise (
            "错误: 环境变量 VLLM_MY_LOGGER_EXP_NAME 未设置。"
            + "请设置该环境变量指定实验名称。"
        )

    # 使用环境变量指定的路径
    log_path = Path(log_dir) / exp_name / f"{normalized_endpoint}.log"

    # 确保目录存在，不存在则创建
    log_path.parent.mkdir(parents=True, exist_ok=True)

    return log_path


def _create_root_logger(endpoint: str) -> logging.Logger:
    """
    创建并配置根 logger

    任务：为指定的 endpoint 创建一个根 logger，配置终端和文件输出
    实现方案：
        1. 创建根 logger（使用固定的名称 "vllm.my_logger"）
        2. 设置日志级别为 DEBUG（允许所有级别的日志）
        3. 添加 StreamHandler 用于终端输出
        4. 添加 FileHandler 用于文件输出
        5. 配置统一的日志格式，包含时间、级别、endpoint 和消息
    """
    log_file_path = _get_log_file_path(endpoint)

    # 创建根 logger，使用固定的名称
    logger = logging.getLogger("vllm.my_logger")
    logger.setLevel(logging.INFO)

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
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(log_format)
    logger.addHandler(console_handler)

    # 创建文件输出 handler
    file_handler = logging.FileHandler(
        log_file_path, mode="a", encoding="utf-8"
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(log_format)
    logger.addHandler(file_handler)

    # 防止日志向上传播到根 logger
    logger.propagate = False

    return logger


def get_logger() -> logging.Logger:
    """
    获取根 logger（第一次调用时自动初始化）

    任务：提供统一的接口获取 logger，第一次调用时自动初始化根 logger
    实现方案：
        1. 检查根 logger 是否已初始化
        2. 如果未初始化，从环境变量读取 endpoint 并初始化根 logger
        3. 返回根 logger

    返回:
        logging.Logger: 配置好的 logger 对象，支持标准的 logging 方法
                        (info, debug, warning, error, critical 等)

    示例:
        >>> logger = get_logger()
        >>> logger.info("服务启动")
        >>> logger.error("发生错误")
    """
    global _root_logger

    # 如果根 logger 未初始化，进行初始化
    if _root_logger is None:
        endpoint = os.environ.get("VLLM_OPENAI_SERVER_ENDPOINT")
        if not endpoint:
            raise RuntimeError(
                "环境变量 VLLM_OPENAI_SERVER_ENDPOINT 未设置。"
                "请设置该环境变量指定 OpenAI server 的 endpoint。"
            )

        try:
            _root_logger = _create_root_logger(endpoint)
            _root_logger.info("Start logging...")
        except Exception as e:
            # 如果初始化失败，抛出异常
            raise RuntimeError(
                f"初始化 my_logger 失败: {e}"
            ) from e

    return _root_logger
