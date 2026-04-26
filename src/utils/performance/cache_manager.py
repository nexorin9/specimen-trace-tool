# -*- coding: utf-8 -*-
"""缓存管理模块。

实现处理结果的缓存功能，避免重复计算。
"""

import hashlib
import json
import logging
import os
import pickle
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, Generic, Optional, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")
R = TypeVar("R")


@dataclass
class CacheConfig:
    """缓存配置。

    Attributes:
        cache_dir: 缓存目录
        max_size_mb: 最大缓存大小（MB）
        ttl_seconds: 缓存过期时间（秒）
        enable_disk_cache: 是否启用磁盘缓存
        enable_memory_cache: 是否启用内存缓存
        hash_algorithm: 哈希算法
    """

    cache_dir: str = ".cache"
    max_size_mb: int = 500
    ttl_seconds: int = 3600  # 1 小时
    enable_disk_cache: bool = True
    enable_memory_cache: bool = True
    hash_algorithm: str = "md5"

    def validate(self) -> bool:
        """验证配置有效性。

        Returns:
            配置是否有效
        """
        if self.max_size_mb <= 0:
            return False
        if self.ttl_seconds <= 0:
            return False
        return True


@dataclass
class CacheEntry(Generic[T]):
    """缓存条目。

    Attributes:
        key: 缓存键
        value: 缓存值
        created_at: 创建时间
        expires_at: 过期时间
        hits: 命中次数
        size_bytes: 大小（字节）
    """

    key: str
    value: T
    created_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    hits: int = 0
    size_bytes: int = 0

    def is_expired(self) -> bool:
        """检查是否过期。

        Returns:
            是否过期
        """
        if self.expires_at is None:
            return False
        return datetime.now() > self.expires_at

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含缓存条目信息的字典
        """
        return {
            "key": self.key,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "hits": self.hits,
            "size_bytes": self.size_bytes,
            "is_expired": self.is_expired(),
        }


class CacheManager(Generic[T]):
    """缓存管理器。

    提供内存缓存和磁盘缓存功能。

    Attributes:
        config: 缓存配置
        _memory_cache: 内存缓存字典
    """

    def __init__(self, config: Optional[CacheConfig] = None):
        """初始化缓存管理器。

        Args:
            config: 缓存配置
        """
        self.config = config or CacheConfig()
        self._memory_cache: Dict[str, CacheEntry[T]] = {}

        if self.config.enable_disk_cache:
            self._ensure_cache_dir()

    def _ensure_cache_dir(self) -> None:
        """确保缓存目录存在。"""
        cache_path = Path(self.config.cache_dir)
        cache_path.mkdir(parents=True, exist_ok=True)

    def _compute_key(self, *args, **kwargs) -> str:
        """计算缓存键。

        Args:
            *args: 位置参数
            **kwargs: 关键字参数

        Returns:
            缓存键
        """
        # 将参数序列化为字符串
        key_data = json.dumps({"args": args, "kwargs": kwargs}, sort_keys=True, default=str)

        # 计算哈希
        if self.config.hash_algorithm == "md5":
            return hashlib.md5(key_data.encode()).hexdigest()
        elif self.config.hash_algorithm == "sha256":
            return hashlib.sha256(key_data.encode()).hexdigest()
        else:
            return hashlib.md5(key_data.encode()).hexdigest()

    def _get_disk_path(self, key: str) -> Path:
        """获取磁盘缓存路径。

        Args:
            key: 缓存键

        Returns:
            缓存文件路径
        """
        return Path(self.config.cache_dir) / f"{key}.cache"

    def get(self, key: str) -> Optional[T]:
        """获取缓存值。

        Args:
            key: 缓存键

        Returns:
            缓存值，不存在或过期返回 None
        """
        # 先检查内存缓存
        if self.config.enable_memory_cache:
            entry = self._memory_cache.get(key)
            if entry is not None:
                if entry.is_expired():
                    del self._memory_cache[key]
                else:
                    entry.hits += 1
                    return entry.value

        # 检查磁盘缓存
        if self.config.enable_disk_cache:
            disk_path = self._get_disk_path(key)
            if disk_path.exists():
                try:
                    with open(disk_path, "rb") as f:
                        entry = pickle.load(f)

                    if entry.is_expired():
                        disk_path.unlink()
                    else:
                        entry.hits += 1

                        # 加载到内存缓存
                        if self.config.enable_memory_cache:
                            self._memory_cache[key] = entry

                        return entry.value

                except Exception as e:
                    logger.warning(f"加载磁盘缓存失败: {e}")
                    disk_path.unlink()

        return None

    def set(
        self,
        key: str,
        value: T,
        ttl_seconds: Optional[int] = None,
    ) -> None:
        """设置缓存值。

        Args:
            key: 缓存键
            value: 缓存值
            ttl_seconds: 过期时间（秒），None 表示使用默认值
        """
        ttl = ttl_seconds or self.config.ttl_seconds
        expires_at = datetime.now() + timedelta(seconds=ttl)

        # 估算大小
        try:
            size_bytes = len(pickle.dumps(value))
        except Exception:
            size_bytes = 0

        entry = CacheEntry(
            key=key,
            value=value,
            expires_at=expires_at,
            size_bytes=size_bytes,
        )

        # 保存到内存缓存
        if self.config.enable_memory_cache:
            self._memory_cache[key] = entry

        # 保存到磁盘缓存
        if self.config.enable_disk_cache:
            disk_path = self._get_disk_path(key)
            try:
                with open(disk_path, "wb") as f:
                    pickle.dump(entry, f)
            except Exception as e:
                logger.warning(f"保存磁盘缓存失败: {e}")

    def delete(self, key: str) -> bool:
        """删除缓存值。

        Args:
            key: 缓存键

        Returns:
            是否成功删除
        """
        deleted = False

        # 从内存缓存删除
        if key in self._memory_cache:
            del self._memory_cache[key]
            deleted = True

        # 从磁盘缓存删除
        if self.config.enable_disk_cache:
            disk_path = self._get_disk_path(key)
            if disk_path.exists():
                disk_path.unlink()
                deleted = True

        return deleted

    def clear(self) -> int:
        """清空所有缓存。

        Returns:
            清理的条目数
        """
        count = len(self._memory_cache)
        self._memory_cache.clear()

        # 清理磁盘缓存
        if self.config.enable_disk_cache:
            cache_path = Path(self.config.cache_dir)
            for cache_file in cache_path.glob("*.cache"):
                cache_file.unlink()
                count += 1

        return count

    def cleanup_expired(self) -> int:
        """清理过期缓存。

        Returns:
            清理的条目数
        """
        count = 0

        # 清理内存缓存
        expired_keys = [key for key, entry in self._memory_cache.items() if entry.is_expired()]
        for key in expired_keys:
            del self._memory_cache[key]
            count += 1

        # 清理磁盘缓存
        if self.config.enable_disk_cache:
            cache_path = Path(self.config.cache_dir)
            for cache_file in cache_path.glob("*.cache"):
                try:
                    with open(cache_file, "rb") as f:
                        entry = pickle.load(f)
                    if entry.is_expired():
                        cache_file.unlink()
                        count += 1
                except Exception:
                    cache_file.unlink()
                    count += 1

        return count

    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息。

        Returns:
            统计信息字典
        """
        memory_count = len(self._memory_cache)
        memory_size = sum(e.size_bytes for e in self._memory_cache.values())
        total_hits = sum(e.hits for e in self._memory_cache.values())

        disk_count = 0
        disk_size = 0

        if self.config.enable_disk_cache:
            cache_path = Path(self.config.cache_dir)
            for cache_file in cache_path.glob("*.cache"):
                disk_count += 1
                disk_size += cache_file.stat().st_size

        return {
            "memory_cache": {
                "count": memory_count,
                "size_bytes": memory_size,
                "size_mb": memory_size / 1024 / 1024,
                "total_hits": total_hits,
            },
            "disk_cache": {
                "count": disk_count,
                "size_bytes": disk_size,
                "size_mb": disk_size / 1024 / 1024,
            },
            "config": {
                "max_size_mb": self.config.max_size_mb,
                "ttl_seconds": self.config.ttl_seconds,
                "enable_memory_cache": self.config.enable_memory_cache,
                "enable_disk_cache": self.config.enable_disk_cache,
            },
        }

    def cached(
        self,
        func: Callable[..., T],
        ttl_seconds: Optional[int] = None,
    ) -> Callable[..., T]:
        """装饰器：缓存函数结果。

        Args:
            func: 被装饰的函数
            ttl_seconds: 过期时间

        Returns:
            装饰后的函数
        """

        def wrapper(*args, **kwargs) -> T:
            key = self._compute_key(func.__name__, *args, **kwargs)

            # 尝试获取缓存
            cached_value = self.get(key)
            if cached_value is not None:
                return cached_value

            # 计算并缓存
            result = func(*args, **kwargs)
            self.set(key, result, ttl_seconds)

            return result

        return wrapper

    def get_or_compute(
        self,
        key: str,
        compute_func: Callable[[], T],
        ttl_seconds: Optional[int] = None,
    ) -> T:
        """获取缓存或计算结果。

        Args:
            key: 缓存键
            compute_func: 计算函数
            ttl_seconds: 过期时间

        Returns:
            缓存值或计算结果
        """
        cached_value = self.get(key)
        if cached_value is not None:
            return cached_value

        result = compute_func()
        self.set(key, result, ttl_seconds)

        return result


def cached_result(
    cache_manager: CacheManager,
    ttl_seconds: Optional[int] = None,
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """缓存装饰器工厂函数。

    Args:
        cache_manager: 缓存管理器
        ttl_seconds: 过期时间

    Returns:
        装饰器函数
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        return cache_manager.cached(func, ttl_seconds)

    return decorator
