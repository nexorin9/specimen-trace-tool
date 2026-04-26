"""
错误恢复模块测试
"""

import pytest
import time
from unittest.mock import Mock, patch

from src.utils.error_recovery import (
    RetryConfig,
    RetryResult,
    retry,
    retry_with_result,
    FallbackStrategy,
    with_fallback,
    ErrorIsolation,
    ErrorContext,
    ErrorRecoveryManager,
)
from src.utils.exceptions import (
    DataConnectionError,
    ConfigError,
    SystemError,
)


class TestRetryConfig:
    """重试配置测试"""

    def test_init_default(self):
        """测试默认初始化"""
        config = RetryConfig()
        assert config.max_retries == 3
        assert config.retry_delay == 1.0
        assert config.exponential_backoff is True
        assert config.max_delay == 60.0
        assert config.retryable_exceptions == [Exception]

    def test_init_custom(self):
        """测试自定义初始化"""
        config = RetryConfig(
            max_retries=5,
            retry_delay=2.0,
            exponential_backoff=False,
            max_delay=30.0,
            retryable_exceptions=[ValueError, TypeError],
        )
        assert config.max_retries == 5
        assert config.retry_delay == 2.0
        assert config.exponential_backoff is False
        assert config.max_delay == 30.0
        assert config.retryable_exceptions == [ValueError, TypeError]

    def test_should_retry_exception_type(self):
        """测试根据异常类型判断是否重试"""
        config = RetryConfig(retryable_exceptions=[ValueError])
        assert config.should_retry(ValueError("错误")) is True
        assert config.should_retry(TypeError("错误")) is False

    def test_should_retry_recoverable(self):
        """测试根据可恢复性判断是否重试"""
        from src.utils.exceptions import SystemError as CustomSystemError
        config = RetryConfig()
        error = DataConnectionError("LIS", "database", "连接失败")
        assert config.should_retry(error) is True  # 可恢复

        # 使用自定义 SystemError，它不可恢复
        system_error = CustomSystemError("系统错误")
        # 由于默认 retryable_exceptions 包含 Exception，所以会返回 True
        # 需要使用更严格的配置来测试
        strict_config = RetryConfig(retryable_exceptions=[])
        assert strict_config.should_retry(error) is True  # DataConnectionError 可恢复
        assert strict_config.should_retry(system_error) is False  # SystemError 不可恢复

    def test_get_delay_exponential(self):
        """测试指数退避延迟"""
        config = RetryConfig(
            retry_delay=1.0,
            exponential_backoff=True,
            max_delay=10.0,
        )
        assert config.get_delay(0) == 1.0
        assert config.get_delay(1) == 2.0
        assert config.get_delay(2) == 4.0
        assert config.get_delay(3) == 8.0
        assert config.get_delay(4) == 10.0  # 达到最大延迟

    def test_get_delay_fixed(self):
        """测试固定延迟"""
        config = RetryConfig(
            retry_delay=2.0,
            exponential_backoff=False,
        )
        assert config.get_delay(0) == 2.0
        assert config.get_delay(1) == 2.0
        assert config.get_delay(10) == 2.0


class TestRetryResult:
    """重试结果测试"""

    def test_init_success(self):
        """测试成功结果初始化"""
        result = RetryResult(
            success=True,
            result="数据",
            attempts=1,
            total_time=0.5,
        )
        assert result.success is True
        assert result.result == "数据"
        assert result.error is None
        assert result.attempts == 1

    def test_init_failure(self):
        """测试失败结果初始化"""
        error = ValueError("错误")
        result = RetryResult(
            success=False,
            error=error,
            attempts=3,
            total_time=5.0,
        )
        assert result.success is False
        assert result.result is None
        assert result.error == error
        assert result.attempts == 3

    def test_to_dict(self):
        """测试转换为字典"""
        result = RetryResult(
            success=True,
            result="数据",
            attempts=2,
            total_time=1.5,
        )
        d = result.to_dict()
        assert d["success"] is True
        assert d["result"] == "数据"
        assert d["attempts"] == 2
        assert d["total_time"] == 1.5


class TestRetryDecorator:
    """重试装饰器测试"""

    def test_retry_success_first_attempt(self):
        """测试第一次尝试成功"""
        call_count = 0

        @retry(RetryConfig(max_retries=3))
        def func():
            nonlocal call_count
            call_count += 1
            return "成功"

        result = func()
        assert result == "成功"
        assert call_count == 1

    def test_retry_success_after_failures(self):
        """测试失败后重试成功"""
        call_count = 0

        @retry(RetryConfig(max_retries=3, retry_delay=0.1))
        def func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("临时错误")
            return "成功"

        result = func()
        assert result == "成功"
        assert call_count == 3

    def test_retry_all_attempts_failed(self):
        """测试所有尝试都失败"""
        call_count = 0

        @retry(RetryConfig(max_retries=2, retry_delay=0.1))
        def func():
            nonlocal call_count
            call_count += 1
            raise ValueError("持续错误")

        with pytest.raises(ValueError, match="持续错误"):
            func()
        assert call_count == 3  # 初始 + 2 次重试

    def test_retry_non_retryable_exception(self):
        """测试不可重试的异常"""
        call_count = 0

        @retry(RetryConfig(max_retries=3, retryable_exceptions=[TypeError]))
        def func():
            nonlocal call_count
            call_count += 1
            raise ValueError("不可重试错误")

        with pytest.raises(ValueError, match="不可重试错误"):
            func()
        assert call_count == 1  # 不重试

    def test_retry_with_callback(self):
        """测试带回调的重试"""
        retry_calls = []

        def on_retry(error, attempt):
            retry_calls.append((str(error), attempt))

        call_count = 0

        @retry(RetryConfig(max_retries=2, retry_delay=0.1), on_retry=on_retry)
        def func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("错误")
            return "成功"

        result = func()
        assert result == "成功"
        assert len(retry_calls) == 2


class TestRetryWithResult:
    """带结果的重试执行测试"""

    def test_retry_with_result_success(self):
        """测试成功执行"""
        result = retry_with_result(
            lambda x: x * 2,
            5,
            config=RetryConfig(max_retries=3),
        )
        assert result.success is True
        assert result.result == 10
        assert result.attempts == 1

    def test_retry_with_result_failure(self):
        """测试失败执行"""
        result = retry_with_result(
            lambda: 1 / 0,
            config=RetryConfig(max_retries=2, retry_delay=0.1),
        )
        assert result.success is False
        assert result.error is not None
        assert result.attempts == 3

    def test_retry_with_result_eventual_success(self):
        """测试最终成功"""
        call_count = 0

        def func():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("临时错误")
            return "成功"

        result = retry_with_result(
            func,
            config=RetryConfig(max_retries=3, retry_delay=0.1),
        )
        assert result.success is True
        assert result.result == "成功"
        assert result.attempts == 2


class TestFallbackStrategy:
    """降级策略测试"""

    def test_init(self):
        """测试初始化"""
        strategy = FallbackStrategy(
            fallback_func=lambda: "降级结果",
            fallback_condition=lambda e: True,
        )
        assert strategy.fallback_func is not None
        assert strategy.fallback_condition is not None

    def test_should_fallback(self):
        """测试是否应该降级"""
        strategy = FallbackStrategy(
            fallback_condition=lambda e: isinstance(e, ValueError)
        )
        assert strategy.should_fallback(ValueError("错误")) is True
        assert strategy.should_fallback(TypeError("错误")) is False

    def test_execute_fallback(self):
        """测试执行降级"""
        strategy = FallbackStrategy(fallback_func=lambda x: x * 2)
        result = strategy.execute_fallback(5)
        assert result == 10

    def test_execute_fallback_none(self):
        """测试无降级函数"""
        strategy = FallbackStrategy()
        result = strategy.execute_fallback()
        assert result is None


class TestWithFallback:
    """降级装饰器测试"""

    def test_fallback_not_needed(self):
        """测试不需要降级"""
        @with_fallback(fallback_func=lambda: "降级结果")
        def func():
            return "主结果"

        result = func()
        assert result == "主结果"

    def test_fallback_triggered(self):
        """测试触发降级"""
        @with_fallback(fallback_func=lambda: "降级结果")
        def func():
            raise ValueError("主操作失败")

        result = func()
        assert result == "降级结果"

    def test_fallback_with_condition(self):
        """测试带条件的降级"""
        @with_fallback(
            fallback_func=lambda should_fail: "降级结果",  # 接受相同参数
            fallback_condition=lambda e: isinstance(e, ValueError),
        )
        def func(should_fail):
            if should_fail:
                raise ValueError("值错误")
            return "主结果"

        assert func(False) == "主结果"
        assert func(True) == "降级结果"

    def test_fallback_condition_not_met(self):
        """测试降级条件不满足"""
        @with_fallback(
            fallback_func=lambda: "降级结果",
            fallback_condition=lambda e: isinstance(e, TypeError),
        )
        def func():
            raise ValueError("值错误")

        with pytest.raises(ValueError):
            func()


class TestErrorIsolation:
    """错误隔离器测试"""

    def test_process_batch_all_success(self):
        """测试批量处理全部成功"""
        isolation = ErrorIsolation()
        result = isolation.process_batch(
            [1, 2, 3, 4, 5],
            lambda x: x * 2,
        )
        assert result["success_count"] == 5
        assert result["error_count"] == 0
        assert result["results"] == [2, 4, 6, 8, 10]

    def test_process_batch_some_failures(self):
        """测试批量处理部分失败"""
        isolation = ErrorIsolation()

        def process(x):
            if x == 3:
                raise ValueError("处理失败")
            return x * 2

        result = isolation.process_batch([1, 2, 3, 4, 5], process)
        assert result["success_count"] == 4
        assert result["error_count"] == 1
        assert 6 not in result["results"]

    def test_process_batch_stop_on_error(self):
        """测试遇到错误停止"""
        isolation = ErrorIsolation(continue_on_error=False)

        def process(x):
            if x == 3:
                raise ValueError("处理失败")
            return x * 2

        result = isolation.process_batch([1, 2, 3, 4, 5], process)
        assert result["success_count"] == 2
        assert result["error_count"] == 1

    def test_process_batch_with_error_handler(self):
        """测试带错误处理器的批量处理"""
        handled_errors = []

        def error_handler(error, item):
            handled_errors.append((str(error), item))

        isolation = ErrorIsolation(error_handler=error_handler)

        def process(x):
            if x > 2:
                raise ValueError(f"错误: {x}")
            return x

        isolation.process_batch([1, 2, 3, 4], process)
        assert len(handled_errors) == 2

    def test_process_dict_all_success(self):
        """测试字典处理全部成功"""
        isolation = ErrorIsolation()
        result = isolation.process_dict(
            {"a": 1, "b": 2, "c": 3},
            lambda k, v: v * 2,
        )
        assert result["success_count"] == 3
        assert result["results"] == {"a": 2, "b": 4, "c": 6}

    def test_process_dict_some_failures(self):
        """测试字典处理部分失败"""
        isolation = ErrorIsolation()

        def process(k, v):
            if k == "b":
                raise ValueError("处理失败")
            return v * 2

        result = isolation.process_dict({"a": 1, "b": 2, "c": 3}, process)
        assert result["success_count"] == 2
        assert result["error_count"] == 1
        assert "b" not in result["results"]

    def test_get_error_summary(self):
        """测试获取错误摘要"""
        isolation = ErrorIsolation()

        def process(x):
            if x > 2:
                raise ValueError(f"错误: {x}")
            return x

        isolation.process_batch([1, 2, 3, 4], process)
        summary = isolation.get_error_summary()
        assert summary["total_errors"] == 2
        assert "by_type" in summary


class TestErrorContext:
    """错误上下文管理器测试"""

    def test_context_no_error(self):
        """测试无错误上下文"""
        with ErrorContext() as ctx:
            result = 1 + 1

        assert ctx.error is None

    def test_context_with_error_reraise(self):
        """测试有错误上下文（重新抛出）"""
        with pytest.raises(ValueError, match="测试错误"):
            with ErrorContext(error_message="操作失败"):
                raise ValueError("测试错误")

    def test_context_with_error_suppress(self):
        """测试有错误上下文（抑制异常）"""
        with ErrorContext(reraise=False, default_value="默认值") as ctx:
            raise ValueError("测试错误")

        assert ctx.error is not None
        assert ctx.get_result() == "默认值"

    def test_context_with_callback(self):
        """测试带回调的上下文"""
        errors = []

        def on_error(e):
            errors.append(str(e))

        with ErrorContext(on_error=on_error, reraise=False):
            raise ValueError("测试错误")

        assert len(errors) == 1
        assert "测试错误" in errors[0]


class TestErrorRecoveryManager:
    """错误恢复管理器测试"""

    def test_execute_success(self):
        """测试成功执行"""
        manager = ErrorRecoveryManager()
        result = manager.execute(lambda x: x * 2, 5)
        assert result == 10

    def test_execute_with_retry(self):
        """测试带重试的执行"""
        call_count = 0

        def func():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("临时错误")
            return "成功"

        manager = ErrorRecoveryManager(
            retry_config=RetryConfig(max_retries=3, retry_delay=0.1)
        )
        result = manager.execute(func, use_retry=True, use_fallback=False)
        assert result == "成功"
        assert call_count == 2

    def test_execute_with_fallback(self):
        """测试带降级的执行"""
        def main_func():
            raise ValueError("主操作失败")

        manager = ErrorRecoveryManager(
            fallback_strategy=FallbackStrategy(fallback_func=lambda: "降级结果")
        )
        result = manager.execute(main_func, use_retry=False, use_fallback=True)
        assert result == "降级结果"

    def test_execute_batch(self):
        """测试批量执行"""
        manager = ErrorRecoveryManager(
            retry_config=RetryConfig(max_retries=1, retry_delay=0.1)
        )

        def process(x):
            if x == 3:
                raise ValueError("处理失败")
            return x * 2

        result = manager.execute_batch([1, 2, 3, 4, 5], process)
        assert result["success_count"] == 4
        assert result["error_count"] == 1


class TestIntegration:
    """集成测试"""

    def test_retry_with_fallback_integration(self):
        """测试重试与降级集成"""
        call_count = 0

        def main_func():
            nonlocal call_count
            call_count += 1
            raise ValueError("持续失败")

        manager = ErrorRecoveryManager(
            retry_config=RetryConfig(max_retries=2, retry_delay=0.1),
            fallback_strategy=FallbackStrategy(fallback_func=lambda: "降级结果"),
        )
        result = manager.execute(main_func)
        assert result == "降级结果"
        assert call_count == 3  # 初始 + 2 次重试

    def test_full_recovery_workflow(self):
        """测试完整恢复工作流"""
        results = []

        def process(item):
            if item == "fail":
                raise ValueError("处理失败")
            results.append(item)
            return item

        manager = ErrorRecoveryManager(
            retry_config=RetryConfig(max_retries=1, retry_delay=0.1),
            continue_on_error=True,
        )

        batch_result = manager.execute_batch(
            ["a", "b", "fail", "c"],
            process,
            use_retry=False,
        )

        assert batch_result["success_count"] == 3
        assert batch_result["error_count"] == 1


class TestEdgeCases:
    """边界情况测试"""

    def test_retry_config_zero_retries(self):
        """测试零次重试"""
        call_count = 0

        @retry(RetryConfig(max_retries=0))
        def func():
            nonlocal call_count
            call_count += 1
            raise ValueError("错误")

        with pytest.raises(ValueError):
            func()
        assert call_count == 1

    def test_fallback_with_exception(self):
        """测试降级函数抛出异常"""
        @with_fallback(fallback_func=lambda: 1 / 0)
        def func():
            raise ValueError("主操作失败")

        with pytest.raises(ZeroDivisionError):
            func()

    def test_isolation_empty_list(self):
        """测试空列表处理"""
        isolation = ErrorIsolation()
        result = isolation.process_batch([], lambda x: x)
        assert result["success_count"] == 0
        assert result["error_count"] == 0

    def test_isolation_empty_dict(self):
        """测试空字典处理"""
        isolation = ErrorIsolation()
        result = isolation.process_dict({}, lambda k, v: v)
        assert result["success_count"] == 0

    def test_context_nested(self):
        """测试嵌套上下文"""
        with ErrorContext(reraise=False) as outer_ctx:
            with ErrorContext(reraise=False) as inner_ctx:
                raise ValueError("内部错误")
            assert inner_ctx.error is not None
            raise TypeError("外部错误")

        assert outer_ctx.error is not None
        assert isinstance(outer_ctx.error, TypeError)

    def test_unicode_in_error(self):
        """测试 Unicode 错误消息"""
        isolation = ErrorIsolation()

        def process(x):
            raise ValueError(f"错误：{x}")

        result = isolation.process_batch(["测试"], process)
        assert result["error_count"] == 1
        assert "测试" in str(result["errors"][0])
