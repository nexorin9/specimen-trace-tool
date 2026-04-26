# -*- coding: utf-8 -*-
"""标本编码对齐模块。

实现不同系统标本编码的对齐和匹配功能，包括：
- 编码映射：处理不同系统的编码差异（如 LIS 用 A001，生物库用 BIO-A001）
- 编码匹配：使用模糊匹配或规则匹配对齐编码
- 编码冲突检测：发现无法对齐的编码
"""

import logging
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Set, Tuple

from ..models import BiobankSpecimen, LISSpecimen, Specimen

logger = logging.getLogger(__name__)


@dataclass
class AlignmentResult:
    """单个标本的对齐结果。

    Attributes:
        specimen_id: 原始标本编号
        source_system: 来源系统
        aligned_id: 对齐后的标准编号
        matched_systems: 匹配到的其他系统
        match_confidence: 匹配置信度（0-1）
        alignment_method: 对齐方法（exact/prefix/fuzzy/rule）
        is_aligned: 是否成功对齐
        conflicts: 冲突信息列表
    """

    specimen_id: str
    source_system: str
    aligned_id: str
    matched_systems: List[str] = field(default_factory=list)
    match_confidence: float = 0.0
    alignment_method: str = "none"
    is_aligned: bool = False
    conflicts: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含对齐结果的字典
        """
        return {
            "specimen_id": self.specimen_id,
            "source_system": self.source_system,
            "aligned_id": self.aligned_id,
            "matched_systems": self.matched_systems,
            "match_confidence": self.match_confidence,
            "alignment_method": self.alignment_method,
            "is_aligned": self.is_aligned,
            "conflicts": self.conflicts,
        }


@dataclass
class AlignmentStats:
    """对齐统计信息。

    Attributes:
        total_specimens: 标本总数
        aligned_specimens: 成功对齐的标本数
        unaligned_specimens: 未对齐的标本数
        exact_matches: 精确匹配数
        prefix_matches: 前缀匹配数
        fuzzy_matches: 模糊匹配数
        rule_matches: 规则匹配数
        conflicts: 冲突数
    """

    total_specimens: int = 0
    aligned_specimens: int = 0
    unaligned_specimens: int = 0
    exact_matches: int = 0
    prefix_matches: int = 0
    fuzzy_matches: int = 0
    rule_matches: int = 0
    conflicts: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含统计信息的字典
        """
        return {
            "total_specimens": self.total_specimens,
            "aligned_specimens": self.aligned_specimens,
            "unaligned_specimens": self.unaligned_specimens,
            "exact_matches": self.exact_matches,
            "prefix_matches": self.prefix_matches,
            "fuzzy_matches": self.fuzzy_matches,
            "rule_matches": self.rule_matches,
            "conflicts": self.conflicts,
        }


@dataclass
class AlignmentMapping:
    """编码映射关系。

    Attributes:
        standard_id: 标准编号
        system_ids: 各系统的原始编号映射 {system: id}
        confidence: 映射置信度
    """

    standard_id: str
    system_ids: Dict[str, str] = field(default_factory=dict)
    confidence: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含映射关系的字典
        """
        return {
            "standard_id": self.standard_id,
            "system_ids": self.system_ids,
            "confidence": self.confidence,
        }


class SpecimenAligner:
    """标本编码对齐器。

    对不同系统的标本编码进行对齐和匹配。

    Attributes:
        prefix_rules: 前缀转换规则
        suffix_rules: 后缀转换规则
        fuzzy_threshold: 模糊匹配置信度阈值
        enable_fuzzy: 是否启用模糊匹配
    """

    # 默认前缀转换规则
    DEFAULT_PREFIX_RULES = {
        # 生物库前缀 -> 标准前缀
        "BIO-": "",
        "BIO_": "",
        "BB-": "",
        "BB_": "",
        # LIS 前缀 -> 标准前缀
        "LIS-": "",
        "LIS_": "",
        "L-": "",
        "L_": "",
        # 科研项目前缀
        "PRJ-": "",
        "PRJ_": "",
        "P-": "",
        "P_": "",
        # 标本前缀
        "SPC-": "",
        "SPC_": "",
        "SMP-": "",
        "SMP_": "",
    }

    # 默认后缀转换规则
    DEFAULT_SUFFIX_RULES = {
        # 常见后缀
        "-BB": "",
        "-BIO": "",
        "-LIS": "",
        "-SPC": "",
        "_BB": "",
        "_BIO": "",
        "_LIS": "",
        "_SPC": "",
    }

    def __init__(
        self,
        prefix_rules: Optional[Dict[str, str]] = None,
        suffix_rules: Optional[Dict[str, str]] = None,
        fuzzy_threshold: float = 0.85,
        enable_fuzzy: bool = True,
        custom_rules: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """初始化标本编码对齐器。

        Args:
            prefix_rules: 自定义前缀转换规则
            suffix_rules: 自定义后缀转换规则
            fuzzy_threshold: 模糊匹配置信度阈值（0-1）
            enable_fuzzy: 是否启用模糊匹配
            custom_rules: 自定义匹配规则列表
        """
        self.prefix_rules = {**self.DEFAULT_PREFIX_RULES, **(prefix_rules or {})}
        self.suffix_rules = {**self.DEFAULT_SUFFIX_RULES, **(suffix_rules or {})}
        self.fuzzy_threshold = fuzzy_threshold
        self.enable_fuzzy = enable_fuzzy
        self.custom_rules = custom_rules or []

        # 编码索引（用于快速查找）
        self._id_index: Dict[str, Dict[str, Specimen]] = {}
        self._normalized_index: Dict[str, Dict[str, Specimen]] = {}

    def normalize_id(self, specimen_id: str) -> str:
        """标准化标本编号。

        应用前缀和后缀转换规则，生成标准化的编号。

        Args:
            specimen_id: 原始标本编号

        Returns:
            标准化后的编号
        """
        if not specimen_id:
            return specimen_id

        normalized = specimen_id.strip().upper()

        # 应用前缀规则
        for prefix, replacement in self.prefix_rules.items():
            if normalized.startswith(prefix.upper()):
                normalized = replacement.upper() + normalized[len(prefix) :]
                break

        # 应用后缀规则
        for suffix, replacement in self.suffix_rules.items():
            if normalized.endswith(suffix.upper()):
                normalized = normalized[: -len(suffix)] + replacement.upper()
                break

        # 去除多余的分隔符
        normalized = re.sub(r"^[-_]+", "", normalized)
        normalized = re.sub(r"[-_]+$", "", normalized)

        return normalized

    def extract_core_id(self, specimen_id: str) -> str:
        """提取标本编号的核心部分。

        去除所有前缀和后缀，只保留核心编号部分。

        Args:
            specimen_id: 原始标本编号

        Returns:
            核心编号部分
        """
        if not specimen_id:
            return specimen_id

        # 标准化
        normalized = self.normalize_id(specimen_id)

        # 提取数字部分（假设核心编号包含数字）
        match = re.search(r"[A-Z]*\d+[A-Z0-9]*", normalized)
        if match:
            return match.group(0)

        return normalized

    def exact_match(
        self, specimen_id: str, specimens: List[Specimen]
    ) -> Optional[Tuple[Specimen, str]]:
        """精确匹配标本编号。

        Args:
            specimen_id: 待匹配的标本编号
            specimens: 标本列表

        Returns:
            (匹配的标本, 匹配方法) 或 None
        """
        normalized = self.normalize_id(specimen_id)

        for specimen in specimens:
            specimen_normalized = self.normalize_id(specimen.specimen_id)

            # 完全匹配
            if normalized == specimen_normalized:
                return specimen, "exact"

            # 核心编号匹配
            core = self.extract_core_id(specimen_id)
            specimen_core = self.extract_core_id(specimen.specimen_id)
            if core and specimen_core and core == specimen_core:
                return specimen, "core"

        return None

    def prefix_match(
        self, specimen_id: str, specimens: List[Specimen]
    ) -> Optional[Tuple[Specimen, str]]:
        """前缀匹配标本编号。

        检查去除前缀后是否能匹配。

        Args:
            specimen_id: 待匹配的标本编号
            specimens: 标本列表

        Returns:
            (匹配的标本, 匹配方法) 或 None
        """
        normalized = self.normalize_id(specimen_id)
        core = self.extract_core_id(specimen_id)

        for specimen in specimens:
            specimen_normalized = self.normalize_id(specimen.specimen_id)
            specimen_core = self.extract_core_id(specimen.specimen_id)

            # 标准化后匹配
            if normalized == specimen_normalized:
                return specimen, "prefix_normalized"

            # 核心编号匹配
            if core and specimen_core and core == specimen_core:
                return specimen, "prefix_core"

        return None

    def fuzzy_match(
        self, specimen_id: str, specimens: List[Specimen]
    ) -> Optional[Tuple[Specimen, float, str]]:
        """模糊匹配标本编号。

        使用字符串相似度进行匹配。

        Args:
            specimen_id: 待匹配的标本编号
            specimens: 标本列表

        Returns:
            (匹配的标本, 置信度, 匹配方法) 或 None
        """
        if not self.enable_fuzzy:
            return None

        normalized = self.normalize_id(specimen_id)
        best_match = None
        best_confidence = 0.0

        for specimen in specimens:
            specimen_normalized = self.normalize_id(specimen.specimen_id)

            # 计算相似度
            confidence = SequenceMatcher(None, normalized, specimen_normalized).ratio()

            if confidence >= self.fuzzy_threshold and confidence > best_confidence:
                best_match = specimen
                best_confidence = confidence

        if best_match:
            return best_match, best_confidence, "fuzzy"

        return None

    def rule_match(
        self, specimen_id: str, specimens: List[Specimen]
    ) -> Optional[Tuple[Specimen, str]]:
        """规则匹配标本编号。

        应用自定义规则进行匹配。

        Args:
            specimen_id: 待匹配的标本编号
            specimens: 标本列表

        Returns:
            (匹配的标本, 匹配方法) 或 None
        """
        for rule in self.custom_rules:
            rule_name = rule.get("name", "unknown")
            pattern = rule.get("pattern")
            replacement = rule.get("replacement", "")

            if not pattern:
                continue

            try:
                # 应用规则转换
                transformed = re.sub(pattern, replacement, specimen_id)

                for specimen in specimens:
                    specimen_transformed = re.sub(pattern, replacement, specimen.specimen_id)

                    if transformed and specimen_transformed:
                        if transformed.upper() == specimen_transformed.upper():
                            return specimen, f"rule_{rule_name}"

            except re.error:
                continue

        return None

    def align_specimen(
        self,
        specimen: Specimen,
        other_specimens: List[Specimen],
        other_system: str,
    ) -> AlignmentResult:
        """对齐单个标本。

        尝试在另一个系统中找到匹配的标本。

        Args:
            specimen: 待对齐的标本
            other_specimens: 另一个系统的标本列表
            other_system: 另一个系统的名称

        Returns:
            对齐结果
        """
        result = AlignmentResult(
            specimen_id=specimen.specimen_id,
            source_system=specimen.source_system,
            aligned_id=self.normalize_id(specimen.specimen_id),
        )

        # 1. 精确匹配
        match = self.exact_match(specimen.specimen_id, other_specimens)
        if match:
            matched_specimen, method = match
            result.matched_systems.append(other_system)
            result.match_confidence = 1.0
            result.alignment_method = method
            result.is_aligned = True
            return result

        # 2. 前缀匹配
        match = self.prefix_match(specimen.specimen_id, other_specimens)
        if match:
            matched_specimen, method = match
            result.matched_systems.append(other_system)
            result.match_confidence = 0.95
            result.alignment_method = method
            result.is_aligned = True
            return result

        # 3. 规则匹配
        match = self.rule_match(specimen.specimen_id, other_specimens)
        if match:
            matched_specimen, method = match
            result.matched_systems.append(other_system)
            result.match_confidence = 0.9
            result.alignment_method = method
            result.is_aligned = True
            return result

        # 4. 模糊匹配
        match = self.fuzzy_match(specimen.specimen_id, other_specimens)
        if match:
            matched_specimen, confidence, method = match
            result.matched_systems.append(other_system)
            result.match_confidence = confidence
            result.alignment_method = method
            result.is_aligned = True
            return result

        # 未找到匹配
        result.conflicts.append(f"在 {other_system} 中未找到匹配")
        return result

    def align_specimens(
        self,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
    ) -> Tuple[List[AlignmentResult], List[AlignmentMapping], AlignmentStats]:
        """对齐 LIS 和生物库标本。

        执行完整的跨系统标本编码对齐。

        Args:
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表

        Returns:
            (对齐结果列表, 映射关系列表, 统计信息)
        """
        results = []
        mappings: Dict[str, AlignmentMapping] = {}
        stats = AlignmentStats()

        # 对齐 LIS 标本
        for specimen in lis_specimens:
            result = self.align_specimen(specimen, biobank_specimens, "Biobank")
            results.append(result)
            stats.total_specimens += 1

            if result.is_aligned:
                stats.aligned_specimens += 1
                self._update_stats(stats, result.alignment_method)

                # 更新映射
                self._update_mapping(mappings, result.aligned_id, "LIS", specimen.specimen_id)
            else:
                stats.unaligned_specimens += 1
                if result.conflicts:
                    stats.conflicts += 1

        # 对齐生物库标本
        for specimen in biobank_specimens:
            result = self.align_specimen(specimen, lis_specimens, "LIS")
            results.append(result)
            stats.total_specimens += 1

            if result.is_aligned:
                stats.aligned_specimens += 1
                self._update_stats(stats, result.alignment_method)

                # 更新映射
                self._update_mapping(mappings, result.aligned_id, "Biobank", specimen.specimen_id)
            else:
                stats.unaligned_specimens += 1
                if result.conflicts:
                    stats.conflicts += 1

        # 转换映射为列表
        mapping_list = list(mappings.values())

        logger.info(
            f"标本对齐完成: {stats.aligned_specimens}/{stats.total_specimens} 成功对齐, "
            f"{stats.conflicts} 个冲突"
        )

        return results, mapping_list, stats

    def _update_stats(self, stats: AlignmentStats, method: str) -> None:
        """更新统计信息。

        Args:
            stats: 统计对象
            method: 匹配方法
        """
        if method == "exact" or method == "core":
            stats.exact_matches += 1
        elif method.startswith("prefix"):
            stats.prefix_matches += 1
        elif method == "fuzzy":
            stats.fuzzy_matches += 1
        elif method.startswith("rule"):
            stats.rule_matches += 1

    def _update_mapping(
        self,
        mappings: Dict[str, AlignmentMapping],
        aligned_id: str,
        system: str,
        specimen_id: str,
    ) -> None:
        """更新映射关系。

        Args:
            mappings: 映射字典
            aligned_id: 对齐后的标准编号
            system: 系统名称
            specimen_id: 原始标本编号
        """
        if aligned_id not in mappings:
            mappings[aligned_id] = AlignmentMapping(standard_id=aligned_id)

        mappings[aligned_id].system_ids[system] = specimen_id

    def detect_conflicts(
        self,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
    ) -> List[Dict[str, Any]]:
        """检测编码冲突。

        发现无法对齐或存在矛盾的编码。

        Args:
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表

        Returns:
            冲突列表
        """
        conflicts = []

        # 检测 LIS 独有标本（在生物库中不存在）
        for specimen in lis_specimens:
            result = self.align_specimen(specimen, biobank_specimens, "Biobank")
            if not result.is_aligned:
                conflicts.append(
                    {
                        "type": "lis_only",
                        "specimen_id": specimen.specimen_id,
                        "source_system": "LIS",
                        "description": f"LIS 标本 {specimen.specimen_id} 在生物库中不存在",
                        "severity": "medium",
                    }
                )

        # 检测生物库独有标本（在 LIS 中不存在）
        for specimen in biobank_specimens:
            result = self.align_specimen(specimen, lis_specimens, "LIS")
            if not result.is_aligned:
                conflicts.append(
                    {
                        "type": "biobank_only",
                        "specimen_id": specimen.specimen_id,
                        "source_system": "Biobank",
                        "description": f"生物库标本 {specimen.specimen_id} 在 LIS 中不存在",
                        "severity": "high",  # 可能是科研标本来源不明
                    }
                )

        # 检测重复编号（同一系统内）
        lis_ids = [self.normalize_id(s.specimen_id) for s in lis_specimens]
        biobank_ids = [self.normalize_id(s.specimen_id) for s in biobank_specimens]

        for id_set, system in [(lis_ids, "LIS"), (biobank_ids, "Biobank")]:
            seen: Set[str] = set()
            for spec_id in id_set:
                if spec_id in seen:
                    conflicts.append(
                        {
                            "type": "duplicate",
                            "specimen_id": spec_id,
                            "source_system": system,
                            "description": f"{system} 中存在重复编号: {spec_id}",
                            "severity": "high",
                        }
                    )
                seen.add(spec_id)

        logger.info(f"检测到 {len(conflicts)} 个编码冲突")
        return conflicts

    def get_alignment_summary(
        self,
        results: List[AlignmentResult],
    ) -> Dict[str, Any]:
        """获取对齐摘要。

        Args:
            results: 对齐结果列表

        Returns:
            摘要信息字典
        """
        summary = {
            "total": len(results),
            "aligned": sum(1 for r in results if r.is_aligned),
            "unaligned": sum(1 for r in results if not r.is_aligned),
            "by_method": {},
            "by_system": {},
            "avg_confidence": 0.0,
        }

        # 按方法统计
        for result in results:
            method = result.alignment_method
            if method not in summary["by_method"]:
                summary["by_method"][method] = 0
            summary["by_method"][method] += 1

        # 按系统统计
        for result in results:
            system = result.source_system
            if system not in summary["by_system"]:
                summary["by_system"][system] = {"aligned": 0, "unaligned": 0}
            if result.is_aligned:
                summary["by_system"][system]["aligned"] += 1
            else:
                summary["by_system"][system]["unaligned"] += 1

        # 计算平均置信度
        confidences = [r.match_confidence for r in results if r.is_aligned]
        if confidences:
            summary["avg_confidence"] = sum(confidences) / len(confidences)

        return summary

    def build_index(
        self,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
    ) -> None:
        """构建编码索引。

        用于加速后续查询。

        Args:
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表
        """
        self._id_index = {"LIS": {}, "Biobank": {}}
        self._normalized_index = {"LIS": {}, "Biobank": {}}

        for specimen in lis_specimens:
            self._id_index["LIS"][specimen.specimen_id] = specimen
            normalized = self.normalize_id(specimen.specimen_id)
            self._normalized_index["LIS"][normalized] = specimen

        for specimen in biobank_specimens:
            self._id_index["Biobank"][specimen.specimen_id] = specimen
            normalized = self.normalize_id(specimen.specimen_id)
            self._normalized_index["Biobank"][normalized] = specimen

        logger.info(
            f"索引构建完成: LIS {len(self._id_index['LIS'])} 条, "
            f"Biobank {len(self._id_index['Biobank'])} 条"
        )

    def quick_lookup(self, specimen_id: str, system: str) -> Optional[Specimen]:
        """快速查找标本。

        使用索引进行快速查找。

        Args:
            specimen_id: 标本编号
            system: 系统名称

        Returns:
            找到的标本或 None
        """
        if system not in self._id_index:
            return None

        # 精确查找
        if specimen_id in self._id_index[system]:
            return self._id_index[system][specimen_id]

        # 标准化查找
        normalized = self.normalize_id(specimen_id)
        if normalized in self._normalized_index[system]:
            return self._normalized_index[system][normalized]

        return None
