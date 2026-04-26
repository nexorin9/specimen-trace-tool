"""
错误恢复模块

提供错误恢复机制，支持自动重试、降级处理、错误隔离等功能。
"""

import functools
import logging
import time
from typing import Any, Callable, Dict, List, Optional, Type, Union

from .exceptions import SpecimenTraceError, format_error_message, is_recoverable

logger = logging.getLogger(__name__)


# ============================================================================
# 重试机制
# ============================================================================


class RetryConfig:
    """
    重试配置

    Attributes:
        max_retries: 最大重试次数
        retry_delay: 重试延迟（秒）
        exponential_backoff: 是否使用指数退避
        max_delay: 最大延迟（秒）
        retryable_exceptions: 可重试的异常类型
    """

    def __init__(
        self,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        exponential_backoff: bool = True,
        max_delay: float = 60.0,
        retryable_exceptions: Optional[List[Type[Exception]]] = None,
    ):
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.exponential_backoff = exponential_backoff
        self.max_delay = max_delay
        # 只有 None 时才使用默认值，空列表保持为空
        if retryable_exceptions is None:
            self.retryable_exceptions = [Exception]
        else:
            self.retryable_exceptions = retryable_exceptions

    def should_retry(self, error: Exception) -> bool:
        """判断是否应该重试"""
        # 检查是否为可重试异常类型
        for exc_type in self.retryable_exceptions:
            if isinstance(error, exc_type):
                return True
        # 检查是否可恢复
        return is_recoverable(error)

    def get_delay(self, attempt: int) -> float:
        """获取重试延迟"""
        if self.exponential_backoff:
            delay = self.retry_delay * (2**attempt)
            return min(delay, self.max_delay)
        return self.retry_delay


class RetryResult:
    """
    重试结果

    Attributes:
        success: 是否成功
        result: 结果值
        error: 最后一次错误
        attempts: 尝试次数
        total_time: 总耗时
    """

    def __init__(
        self,
        success: bool,
        result: Any = None,
        error: Optional[Exception] = None,
        attempts: int = 1,
        total_time: float = 0.0,
    ):
        self.success = success
        self.result = result
        self.error = error
        self.attempts = attempts
        self.total_time = total_time

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "result": self.result,
            "error": str(self.error) if self.error else None,
            "attempts": self.attempts,
            "total_time": self.total_time,
        }


def retry(
    config: Optional[RetryConfig] = None,
    on_retry: Optional[Callable[[Exception, int], None]] = None,
) -> Callable:
    """
    重试装饰器

    Args:
        config: 重试配置
        on_retry: 重试回调函数

    Returns:
        装饰后的函数

    Example:
        @retry(RetryConfig(max_retries=3))
        def fetch_data():
            return requests.get(url)
    """
    if config is None:
        config = RetryConfig()

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            last_error = None
            start_time = time.time()

            for attempt in range(config.max_retries + 1):
                try:
                    result = func(*args, **kwargs)
                    return result
                except Exception as e:
                    last_error = e

                    # 检查是否应该重试
                    if attempt < config.max_retries and config.should_retry(e):
                        delay = config.get_delay(attempt)
                        logger.warning(
                            f"操作失败，将在 {delay:.1f} 秒后重试 "
                            f"(尝试 {attempt + 1}/{config.max_retries}): {e}"
                        )

                        # 调用重试回调
                        if on_retry:
                            on_retry(e, attempt + 1)

                        time.sleep(delay)
                    else:
                        # 不再重试，抛出异常
                        total_time = time.time() - start_time
                        logger.error(f"操作失败，已尝试 {attempt + 1} 次: {e}")
                        raise

            # 不应该到达这里
            if last_error:
                raise last_error

        return wrapper

    return decorator


def retry_with_result(
    func: Callable,
    *args,
    config: Optional[RetryConfig] = None,
    on_retry: Optional[Callable[[Exception, int], None]] = None,
    **kwargs,
) -> RetryResult:
    """
    带结果的重试执行

    Args:
        func: 要执行的函数
        config: 重试配置
        on_retry: 重试回调函数
        *args, **kwargs: 函数参数

    Returns:
        RetryResult 对象
    """
    if config is None:
        config = RetryConfig()

    last_error = None
    start_time = time.time()

    for attempt in range(config.max_retries + 1):
        try:
            result = func(*args, **kwargs)
            return RetryResult(
                success=True,
                result=result,
                attempts=attempt + 1,
                total_time=time.time() - start_time,
            )
        except Exception as e:
            last_error = e

            if attempt < config.max_retries and config.should_retry(e):
                delay = config.get_delay(attempt)
                logger.warning(
                    f"操作失败，将在 {delay:.1f} 秒后重试 "
                    f"(尝试 {attempt + 1}/{config.max_retries}): {e}"
                )

                if on_retry:
                    on_retry(e, attempt + 1)

                time.sleep(delay)

    return RetryResult(
        success=False,
        error=last_error,
        attempts=config.max_retries + 1,
        total_time=time.time() - start_time,
    )


# ============================================================================
# 降级处理
# ============================================================================


class FallbackStrategy:
    """
    降级策略

    当主操作失败时，尝试降级操作。

    Attributes:
        fallback_func: 降级函数
        fallback_condition: 降级条件判断函数
    """

    def __init__(
        self,
        fallback_func: Optional[Callable] = None,
        fallback_condition: Optional[Callable[[Exception], bool]] = None,
    ):
        self.fallback_func = fallback_func
        self.fallback_condition = fallback_condition or (lambda e: True)

    def should_fallback(self, error: Exception) -> bool:
        """判断是否应该降级"""
        return self.fallback_condition(error)

    def execute_fallback(self, *args, **kwargs) -> Any:
        """执行降级操作"""
        if self.fallback_func:
            return self.fallback_func(*args, **kwargs)
        return None


def with_fallback(
    fallback_func: Optional[Callable] = None,
    fallback_condition: Optional[Callable[[Exception], bool]] = None,
) -> Callable:
    """
    降级装饰器

    Args:
        fallback_func: 降级函数
        fallback_condition: 降级条件判断函数

    Returns:
        装饰后的函数

    Example:
        def get_cached_data():
            return cache.get(key)

        @with_fallback(fallback_func=get_cached_data)
        def fetch_data():
            return requests.get(url).json()
    """
    strategy = FallbackStrategy(fallback_func, fallback_condition)

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            try:
                return func(*args, **kwargs)
            except Exception as e:
                if strategy.should_fallback(e):
                    logger.warning(f"主操作失败，尝试降级: {e}")
                    return strategy.execute_fallback(*args, **kwargs)
                raise

        return wrapper

    return decorator


# ============================================================================
# 错误隔离
# ============================================================================


class ErrorIsolation:
    """
    错误隔离器

    隔离错误，防止一个操作的失败影响其他操作。

    Attributes:
        continue_on_error: 是否在错误时继续
        error_handler: 错误处理函数
        errors: 收集的错误列表
    """

    def __init__(
        self,
        continue_on_error: bool = True,
        error_handler: Optional[Callable[[Exception, Any], None]] = None,
    ):
        self.continue_on_error = continue_on_error
        self.error_handler = error_handler
        self.errors: List[Exception] = []

    def process_batch(
        self,
        items: List[Any],
        process_func: Callable[[Any], Any],
    ) -> Dict[str, Any]:
        """
        批量处理，隔离错误

        Args:
            items: 要处理的项列表
            process_func: 处理函数

        Returns:
            处理结果字典，包含成功结果和错误列表
        """
        results = []
        self.errors = []

        for item in items:
            try:
                result = process_func(item)
                results.append(result)
            except Exception as e:
                self.errors.append(e)
                logger.error(f"处理失败: {e}")

                if self.error_handler:
                    self.error_handler(e, item)

                if not self.continue_on_error:
                    break

        return {
            "results": results,
            "errors": self.errors,
            "success_count": len(results),
            "error_count": len(self.errors),
        }

    def process_dict(
        self,
        items: Dict[str, Any],
        process_func: Callable[[str, Any], Any],
    ) -> Dict[str, Any]:
        """
        字典处理，隔离错误

        Args:
            items: 要处理的字典
            process_func: 处理函数（接收键和值）

        Returns:
            处理结果字典
        """
        results = {}
        self.errors = []

        for key, value in items.items():
            try:
                result = process_func(key, value)
                results[key] = result
            except Exception as e:
                self.errors.append(e)
                logger.error(f"处理 {key} 失败: {e}")

                if self.error_handler:
                    self.error_handler(e, (key, value))

                if not self.continue_on_error:
                    break

        return {
            "results": results,
            "errors": self.errors,
            "success_count": len(results),
            "error_count": len(self.errors),
        }

    def get_error_summary(self) -> Dict[str, Any]:
        """获取错误摘要"""
        from .exceptions import create_error_summary

        return create_error_summary(self.errors)


# ============================================================================
# 错误上下文
# ============================================================================


class ErrorContext:
    """
    错误上下文管理器

    捕获并处理上下文中的错误。

    Attributes:
        error_message: 自定义错误消息
        reraise: 是否重新抛出异常
        default_value: 默认返回值
        on_error: 错误回调函数
    """

    def __init__(
        self,
        error_message: Optional[str] = None,
        reraise: bool = True,
        default_value: Any = None,
        on_error: Optional[Callable[[Exception], None]] = None,
    ):
        self.error_message = error_message
        self.reraise = reraise
        self.default_value = default_value
        self.on_error = on_error
        self.error: Optional[Exception] = None

    def __enter__(self) -> "ErrorContext":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        if exc_val is not None:
            self.error = exc_val

            # 调用错误回调
            if self.on_error:
                self.on_error(exc_val)

            # 记录错误
            if self.error_message:
                logger.error(f"{self.error_message}: {exc_val}")
            else:
                logger.error(f"操作失败: {exc_val}")

            # 是否重新抛出
            if not self.reraise:
                return True  # 抑制异常

        return False  # 继续传播异常

    def get_result(self) -> Any:
        """获取结果（如果没有错误，返回默认值）"""
        if self.error:
            return self.default_value
        return None


# ============================================================================
# 错误恢复管理器
# ============================================================================


class ErrorRecoveryManager:
    """
    错误恢复管理器

    整合重试、降级、隔离等恢复机制。

    Attributes:
        retry_config: 重试配置
        fallback_strategy: 降级策略
        isolation: 错误隔离器
    """

    def __init__(
        self,
        retry_config: Optional[RetryConfig] = None,
        fallback_strategy: Optional[FallbackStrategy] = None,
        continue_on_error: bool = True,
    ):
        self.retry_config = retry_config or RetryConfig()
        self.fallback_strategy = fallback_strategy
        self.isolation = ErrorIsolation(continue_on_error=continue_on_error)

    def execute(
        self,
        func: Callable,
        *args,
        use_retry: bool = True,
        use_fallback: bool = True,
        **kwargs,
    ) -> Any:
        """
        执行函数，应用恢复机制

        Args:
            func: 要执行的函数
            use_retry: 是否使用重试
            use_fallback: 是否使用降级
            *args, **kwargs: 函数参数

        Returns:
            执行结果
        """
        last_error = None

        # 重试循环
        max_attempts = self.retry_config.max_retries + 1 if use_retry else 1

        for attempt in range(max_attempts):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_error = e

                # 检查是否应该重试
                if use_retry and attempt < max_attempts - 1:
                    if self.retry_config.should_retry(e):
                        delay = self.retry_config.get_delay(attempt)
                        logger.warning(f"操作失败，将在 {delay:.1f} 秒后重试: {e}")
                        time.sleep(delay)
                        continue

                # 检查是否应该降级
                if use_fallback and self.fallback_strategy:
                    if self.fallback_strategy.should_fallback(e):
                        logger.warning(f"主操作失败，尝试降级: {e}")
                        try:
                            return self.fallback_strategy.execute_fallback(*args, **kwargs)
                        except Exception as fallback_error:
                            logger.error(f"降级操作也失败: {fallback_error}")
                            raise fallback_error

                # 无法恢复，抛出异常
                raise

        # 不应该到达这里
        if last_error:
            raise last_error

    def execute_batch(
        self,
        items: List[Any],
        process_func: Callable[[Any], Any],
        use_retry: bool = True,
    ) -> Dict[str, Any]:
        """
        批量执行，应用恢复机制

        Args:
            items: 要处理的项列表
            process_func: 处理函数
            use_retry: 是否使用重试

        Returns:
            处理结果字典
        """

        def wrapped_process(item: Any) -> Any:
            return self.execute(
                process_func,
                item,
                use_retry=use_retry,
                use_fallback=False,
            )

        return self.isolation.process_batch(items, wrapped_process)
