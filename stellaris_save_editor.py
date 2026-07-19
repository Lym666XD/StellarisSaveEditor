#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Stellaris save editor focused on galaxy system coordinates and achievement flags.

The editor treats .sav files as ZIP archives and rewrites only known value spans
inside gamestate. A timestamped backup is created before overwriting a save.
"""

from __future__ import annotations

import argparse
import codecs
import datetime as _dt
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk


APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "settings.json"
STEAM_APP_ID = "281990"
DEFAULT_SAVE_DIR = Path.home() / "Documents" / "Paradox Interactive" / "Stellaris" / "save games"
DEFAULT_GAME_DIRS = [
    Path(r"C:\SteamLibrary\steamapps\common\Stellaris"),
    Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stellaris"),
]

NUMBER_RE = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)"
INVALID_OBJECT_ID = 4294967295
GAME_LOCALE_BY_UI = {"zh": "simp_chinese", "en": "english"}


UI_TEXT = {
    "zh": {
        "app_title": "Stellaris 存档编辑器",
        "save_dir": "存档目录",
        "game_dir": "本体目录",
        "language": "语言",
        "browse": "浏览",
        "auto_find": "自动搜索",
        "refresh_saves": "刷新存档",
        "reload_data": "读取游戏数据",
        "save_files": "存档文件",
        "modified": "修改时间",
        "size": "大小",
        "path": "路径",
        "load_selected": "载入选中",
        "save_overwrite": "保存覆盖",
        "save_as": "另存为",
        "systems_tab": "星系编辑",
        "system_objects_tab": "星系内部",
        "achievements_tab": "成就 Flag",
        "map_tab": "星盘模式",
        "backups_tab": "备份管理",
        "performance_tab": "性能分析",
        "search": "搜索",
        "search_english": "搜索(英文)",
        "search_match": "命中原因",
        "clear": "清除",
        "id": "ID",
        "save_name": "存档名",
        "localized_name": "语言备注",
        "english_name": "英文备注",
        "x": "X",
        "y": "Y",
        "star_class": "恒星类型",
        "initializer": "Initializer",
        "lanes": "航道",
        "planets": "天体",
        "flags": "Flags",
        "current_system": "当前星系",
        "system_details": "星系详情",
        "object_details": "天体详情",
        "apply_system": "应用到当前星系",
        "apply_object": "应用到当前天体",
        "batch_offset": "批量偏移",
        "offset_selected": "偏移选中星系",
        "offset_all": "偏移全部星系",
        "flags_raw": "Flags 原始内容",
        "details": "详情",
        "canvas_tip": "拖拽星点可直接移动星系坐标。滚轮缩放，点击星点选择。",
        "objects_tip": "选择星系后可在这里拖拽系统内天体。圆环按 orbit/当前位置半径绘制，只写入天体 coordinate 与 orbit。",
        "map_label_mode": "名称显示",
        "label_none": "不显示",
        "label_local": "本地化",
        "label_english": "英语",
        "label_both": "本地化/英语",
        "fit_all": "全图",
        "fit_objects": "适配天体",
        "center_selected": "居中选中",
        "map_pan_tip": "右键或中键拖拽平移，方向键/WASD 平移。",
        "nearest_count": "目标航道数",
        "regenerate_lanes": "重生当前星系航道",
        "confirm_regen_lanes": "这会重写当前星系以及相关邻居的 hyperlane 块。确定为 {name} 生成 {count} 条最近邻航道吗？",
        "no_system_selected": "请先选择一个星系。",
        "ironman_note": "提示：成就列表和 ironman 字段可以写入存档，但不保证 Steam 会接受被修改的成就状态。",
        "cheat_note": "cheated_on_save=no 通常表示未记录控制台/作弊；yes 通常会影响非铁人成就资格。",
        "system_note": "提示：坐标、恒星类型、initializer、flags 属于低风险字段。行星迁移、归属和航道重构仍建议下一阶段再做。",
        "operations": "操作",
        "toggle_selected": "切换选中",
        "select_all_achievements": "全选已定义成就",
        "clear_achievements": "清空成就列表",
        "raw_ids": "原始 ID 列表",
        "cheated_on_save": "用过控制台/作弊",
        "refresh_from_checks": "从勾选刷新文本",
        "apply_from_text": "从文本应用",
        "enabled": "启用",
        "script_key": "脚本名",
        "name_desc": "名称/说明",
        "select_save_first": "请先选择一个 .sav 文件。",
        "select_system_first": "请先选择一个星系。",
        "select_object_first": "请先选择一个天体。",
        "select_some_systems": "请先选择一个或多个星系。",
        "invalid_coordinate": "X/Y 必须是数字。",
        "invalid_orbit": "Orbit 必须是数字。",
        "invalid_offset": "dX/dY 必须是数字。",
        "confirm_offset_all": "确定偏移全部 {count} 个星系吗？",
        "confirm_clear_achievements": "确定清空存档中的 achievement ID 列表吗？",
        "no_save_loaded": "请先载入一个 .sav 文件。",
        "missing_achievement_block": "当前存档没有 achievement={...} 块，本编辑器不会自动插入新块。",
        "load_failed": "载入失败",
        "save_failed": "保存失败",
        "saved": "已保存：{path}{backup}",
        "backup": " 备份：{name}",
        "unsaved": "有未保存修改：{name}",
        "unsaved_prompt": "当前修改尚未保存，确定继续吗？",
        "found_saves": "找到 {count} 个 .sav 文件。",
        "paths_found": "自动搜索完成：存档目录 {save_dir}；本体目录 {game_dir}",
        "achievement_defs_loaded": "已读取 {count} 个成就定义，{loc_count} 条当前语言 localization。",
        "achievement_defs_missing": "未读取到成就定义，请检查本体目录。",
        "loaded_summary": "已载入：{file} | 帝国：{empire} | 日期：{date} | 版本：{version} | 星系：{systems} | 成就 ID：{achievements} | ironman：{ironman}",
        "save_dir_missing": "存档目录不存在：{path}",
        "preview_title": "保存前预览",
        "confirm_save": "确认保存这些修改吗？",
        "no_changes": "没有检测到修改。",
        "backup_file": "备份文件",
        "original_save": "原存档",
        "refresh_backups": "刷新备份",
        "restore_backup": "恢复选中备份",
        "delete_backup": "删除选中备份",
        "no_backup_selected": "请先选择一个备份。",
        "confirm_restore_backup": "确定用这个备份覆盖原存档吗？会先创建恢复前备份。",
        "confirm_delete_backup": "确定删除选中的备份文件吗？",
        "backup_restored": "已恢复备份：{path}",
        "analyze_performance": "分析当前存档",
        "performance_note": "只读统计：按国家汇总 owned_planets、num_sapient_pops、owned_fleets、owned_megastructures。",
        "country": "国家",
        "country_type": "类型",
        "colonies": "殖民地",
        "population": "人口",
        "fleets": "舰队",
        "megastructures": "巨构",
        "performance_details": "国家详情",
        "performance_running": "正在分析国家、殖民地、舰队和巨构...",
        "performance_done": "性能分析完成：国家 {countries}，殖民地 {colonies}，人口 {population}，舰队 {fleets}，巨构 {megastructures}",
        "performance_no_data": "请先点击“分析当前存档”。",
        "performance_failed": "性能分析失败",
        "source_fields": "来源字段",
        "selected_system": "选中星系",
        "selected_object": "选中天体",
        "object_name": "天体",
        "object_class": "类型",
        "orbit": "Orbit",
        "owner": "Owner",
        "controller": "Controller",
        "current_language": "中文",
    },
    "en": {
        "app_title": "Stellaris Save Editor",
        "save_dir": "Save folder",
        "game_dir": "Game folder",
        "language": "Language",
        "browse": "Browse",
        "auto_find": "Auto find",
        "refresh_saves": "Refresh saves",
        "reload_data": "Load game data",
        "save_files": "Save files",
        "modified": "Modified",
        "size": "Size",
        "path": "Path",
        "load_selected": "Load selected",
        "save_overwrite": "Save",
        "save_as": "Save as",
        "systems_tab": "Systems",
        "system_objects_tab": "System objects",
        "achievements_tab": "Achievement flags",
        "map_tab": "Galaxy map",
        "backups_tab": "Backups",
        "performance_tab": "Performance",
        "search": "Search",
        "search_english": "Search",
        "search_match": "Match",
        "clear": "Clear",
        "id": "ID",
        "save_name": "Save name",
        "localized_name": "Localized note",
        "english_name": "English note",
        "x": "X",
        "y": "Y",
        "star_class": "Star class",
        "initializer": "Initializer",
        "lanes": "Lanes",
        "planets": "Bodies",
        "flags": "Flags",
        "current_system": "Current system",
        "system_details": "System details",
        "object_details": "Object details",
        "apply_system": "Apply to system",
        "apply_object": "Apply to object",
        "batch_offset": "Batch offset",
        "offset_selected": "Offset selected",
        "offset_all": "Offset all",
        "flags_raw": "Raw flags",
        "details": "Details",
        "canvas_tip": "Drag star nodes to move system coordinates. Mouse wheel zooms; click a node to select it.",
        "objects_tip": "Select a system, then drag its internal bodies here. Rings use orbit/current radius and only body coordinate/orbit is written.",
        "map_label_mode": "Labels",
        "label_none": "None",
        "label_local": "Local",
        "label_english": "English",
        "label_both": "Local/English",
        "fit_all": "Fit all",
        "fit_objects": "Fit objects",
        "center_selected": "Center selected",
        "map_pan_tip": "Right/middle drag pans. Arrow keys or WASD pan.",
        "nearest_count": "Lane target count",
        "regenerate_lanes": "Regenerate current lanes",
        "confirm_regen_lanes": "This rewrites the hyperlane block for this system and affected neighbors. Generate {count} nearest-neighbor lanes for {name}?",
        "no_system_selected": "Select a system first.",
        "ironman_note": "Note: achievement IDs and ironman can be written to the save, but Steam may not accept modified achievement state.",
        "cheat_note": "cheated_on_save=no usually means no console/cheat use was recorded; yes usually affects non-Ironman achievement eligibility.",
        "system_note": "Note: coordinates, star class, initializer, and flags are low-risk fields. Planet moves, ownership, and lane rewiring are better as a later phase.",
        "operations": "Actions",
        "toggle_selected": "Toggle selected",
        "select_all_achievements": "Select all defined",
        "clear_achievements": "Clear achievement list",
        "raw_ids": "Raw ID list",
        "cheated_on_save": "Console/cheat used",
        "refresh_from_checks": "Refresh from checks",
        "apply_from_text": "Apply from text",
        "enabled": "Enabled",
        "script_key": "Script key",
        "name_desc": "Name/description",
        "select_save_first": "Select a .sav file first.",
        "select_system_first": "Select a system first.",
        "select_object_first": "Select an object first.",
        "select_some_systems": "Select one or more systems first.",
        "invalid_coordinate": "X/Y must be numbers.",
        "invalid_orbit": "Orbit must be a number.",
        "invalid_offset": "dX/dY must be numbers.",
        "confirm_offset_all": "Offset all {count} systems?",
        "confirm_clear_achievements": "Clear the achievement ID list in this save?",
        "no_save_loaded": "Load a .sav file first.",
        "missing_achievement_block": "This save has no achievement={...} block. The editor will not insert a new block automatically.",
        "load_failed": "Load failed",
        "save_failed": "Save failed",
        "saved": "Saved: {path}{backup}",
        "backup": " Backup: {name}",
        "unsaved": "Unsaved changes: {name}",
        "unsaved_prompt": "There are unsaved changes. Continue?",
        "found_saves": "Found {count} .sav files.",
        "paths_found": "Auto search complete: saves {save_dir}; game {game_dir}",
        "achievement_defs_loaded": "Loaded {count} achievement definitions and {loc_count} current-language localization entries.",
        "achievement_defs_missing": "No achievement definitions were loaded. Check the game folder.",
        "loaded_summary": "Loaded: {file} | Empire: {empire} | Date: {date} | Version: {version} | Systems: {systems} | Achievement IDs: {achievements} | ironman: {ironman}",
        "save_dir_missing": "Save folder does not exist: {path}",
        "preview_title": "Save preview",
        "confirm_save": "Save these changes?",
        "no_changes": "No changes detected.",
        "backup_file": "Backup file",
        "original_save": "Original save",
        "refresh_backups": "Refresh backups",
        "restore_backup": "Restore selected",
        "delete_backup": "Delete selected",
        "no_backup_selected": "Select a backup first.",
        "confirm_restore_backup": "Restore this backup over the original save? A pre-restore backup will be created first.",
        "confirm_delete_backup": "Delete the selected backup file?",
        "backup_restored": "Restored backup: {path}",
        "analyze_performance": "Analyze current save",
        "performance_note": "Read-only stats: grouped by country from owned_planets, num_sapient_pops, owned_fleets, and owned_megastructures.",
        "country": "Country",
        "country_type": "Type",
        "colonies": "Colonies",
        "population": "Population",
        "fleets": "Fleets",
        "megastructures": "Megastructures",
        "performance_details": "Country details",
        "performance_running": "Analyzing countries, colonies, fleets, and megastructures...",
        "performance_done": "Performance analysis complete: {countries} countries, {colonies} colonies, {population} population, {fleets} fleets, {megastructures} megastructures",
        "performance_no_data": "Click Analyze current save first.",
        "performance_failed": "Performance analysis failed",
        "source_fields": "Source fields",
        "selected_system": "Selected system",
        "selected_object": "Selected object",
        "object_name": "Object",
        "object_class": "Class",
        "orbit": "Orbit",
        "owner": "Owner",
        "controller": "Controller",
        "current_language": "English",
    },
}


class SaveFormatError(RuntimeError):
    pass


@dataclass
class BlockSpan:
    key_start: int
    open_brace: int
    close_brace: int

    @property
    def content_start(self) -> int:
        return self.open_brace + 1

    @property
    def content_end(self) -> int:
        return self.close_brace


@dataclass
class SystemEntry:
    system_id: int
    name: str
    name_key: str
    star_class: str
    star_class_span: Optional[Tuple[int, int]]
    initializer: str
    initializer_span: Optional[Tuple[int, int]]
    x: float
    y: float
    x_text: str
    y_text: str
    x_span: Tuple[int, int]
    y_span: Tuple[int, int]
    hyperlanes: int
    hyperlane_targets: List[int]
    hyperlane_block_span: Optional[Tuple[int, int]]
    object_close_brace: int
    planets: int
    planet_ids: List[int]
    flags: List[str]
    flags_text: str
    flags_content_span: Optional[Tuple[int, int]]


@dataclass
class PlanetEntry:
    planet_id: int
    name: str
    name_key: str
    planet_class: str
    planet_size: str
    colony_id: Optional[int]
    system_id: Optional[int]
    x: float
    y: float
    x_text: str
    y_text: str
    x_span: Optional[Tuple[int, int]]
    y_span: Optional[Tuple[int, int]]
    orbit: str
    orbit_span: Optional[Tuple[int, int]]
    owner: str
    controller: str
    flags: List[str]
    modifiers: List[str]
    deposits: List[str]


@dataclass
class MegastructureEntry:
    megastructure_id: int
    system_id: int
    megastructure_type: str
    name_key: str


@dataclass
class WormholeEntry:
    wormhole_id: int
    system_id: int
    bypass_id: str


@dataclass
class ColonyEntry:
    colony_id: int
    population: int
    employable_population: int


@dataclass
class CountryPerformanceEntry:
    country_id: int
    name_key: str
    name_candidates: List[str]
    country_type: str
    colony_ids: List[int]
    controlled_planet_count: int
    fleet_ids: List[int]
    megastructure_ids: List[int]
    population: int


@dataclass
class AchievementDef:
    achievement_id: int
    key: str
    display_name: str = ""
    description: str = ""

    @property
    def label(self) -> str:
        if self.display_name:
            return f"{self.display_name} ({self.key})"
        return self.key


def decode_text(data: bytes) -> Tuple[str, bool]:
    has_bom = data.startswith(codecs.BOM_UTF8)
    return data.decode("utf-8-sig", errors="replace"), has_bom


def encode_text(text: str, has_bom: bool) -> bytes:
    return text.encode("utf-8-sig" if has_bom else "utf-8")


def find_matching_brace(text: str, open_index: int) -> int:
    if open_index < 0 or open_index >= len(text) or text[open_index] != "{":
        raise SaveFormatError("invalid opening brace position")

    depth = 0
    in_quote = False
    escaped = False
    in_comment = False

    for idx in range(open_index, len(text)):
        ch = text[idx]

        if in_comment:
            if ch == "\n":
                in_comment = False
            continue

        if in_quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_quote = False
            continue

        if ch == "#":
            in_comment = True
        elif ch == '"':
            in_quote = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return idx

    raise SaveFormatError("matching closing brace not found")


def find_named_block(text: str, name: str, start: int = 0) -> Optional[BlockSpan]:
    pattern = re.compile(r"(?m)(^|\n)[ \t]*" + re.escape(name) + r"[ \t]*=[ \t\r\n]*\{")
    match = pattern.search(text, start)
    if not match:
        return None
    open_brace = text.find("{", match.start(), match.end())
    close_brace = find_matching_brace(text, open_brace)
    key_start = match.start() + (1 if match.group(1) == "\n" else 0)
    return BlockSpan(key_start, open_brace, close_brace)


def find_top_level_block(text: str, name: str, start: int = 0) -> Optional[BlockSpan]:
    pattern = re.compile(r"(?m)^" + re.escape(name) + r"[ \t]*=[ \t\r\n]*\{")
    match = pattern.search(text, start)
    if not match:
        return None
    open_brace = text.find("{", match.start(), match.end())
    close_brace = find_matching_brace(text, open_brace)
    return BlockSpan(match.start(), open_brace, close_brace)


def strip_comments_keep_layout(text: str) -> str:
    chars = list(text)
    in_quote = False
    escaped = False
    in_comment = False

    for idx, ch in enumerate(chars):
        if in_comment:
            if ch == "\n":
                in_comment = False
            else:
                chars[idx] = " "
            continue

        if in_quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_quote = False
            continue

        if ch == '"':
            in_quote = True
        elif ch == "#":
            chars[idx] = " "
            in_comment = True

    return "".join(chars)


def parse_first_quoted_key(block_text: str) -> str:
    match = re.search(r'(?m)(^|\n)[ \t]*key[ \t]*=[ \t]*"((?:\\.|[^"])*)"', block_text)
    if not match:
        return ""
    return match.group(2).replace(r"\"", '"')


def clean_stellaris_name(name_key: str) -> str:
    if not name_key:
        return "(no name)"
    if name_key.startswith("NAME_"):
        return name_key[5:].replace("_", " ")
    if name_key.startswith("SPEC_"):
        return name_key.replace("_", " ")
    return name_key.replace("_", " ")


def parse_float_text(value: str) -> float:
    try:
        return float(value)
    except ValueError as exc:
        raise SaveFormatError(f"invalid coordinate value: {value!r}") from exc


def format_number(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" or not text else text


def format_integer(value: int) -> str:
    return f"{value:,}"


def load_config() -> Dict[str, str]:
    if not CONFIG_PATH.exists():
        return {}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def save_config(data: Dict[str, str]) -> None:
    try:
        CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def unique_existing_paths(paths: Iterable[Path]) -> List[Path]:
    result: List[Path] = []
    seen: Set[str] = set()
    for path in paths:
        try:
            resolved = path.expanduser().resolve()
        except Exception:
            resolved = path.expanduser()
        key = str(resolved).lower()
        if key in seen or not resolved.exists():
            continue
        seen.add(key)
        result.append(resolved)
    return result


def discover_save_dirs() -> List[Path]:
    candidates: List[Path] = [DEFAULT_SAVE_DIR]
    home = Path.home()
    for base in [
        home / "Documents",
        home / "OneDrive" / "Documents",
        Path(os.environ.get("USERPROFILE", "")) / "Documents",
        Path(os.environ.get("USERPROFILE", "")) / "OneDrive" / "Documents",
    ]:
        if str(base):
            candidates.append(base / "Paradox Interactive" / "Stellaris" / "save games")
    candidates.append(Path.cwd() / "save games")
    return unique_existing_paths(candidates)


def steam_install_roots() -> List[Path]:
    roots = [
        Path(r"C:\Program Files (x86)\Steam"),
        Path(r"C:\Program Files\Steam"),
        Path(os.environ.get("STEAM_DIR", "")),
    ]
    return unique_existing_paths(path for path in roots if str(path))


def parse_steam_libraryfolders(path: Path) -> List[Path]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    libraries: List[Path] = []
    for match in re.finditer(r'"path"\s+"((?:\\.|[^"])*)"', text):
        raw = match.group(1).replace(r"\\", "\\")
        libraries.append(Path(raw))
    for match in re.finditer(r'"(\d+)"\s+"((?:\\.|[^"])*)"', text):
        raw = match.group(2).replace(r"\\", "\\")
        if "steamapps" not in raw.lower():
            libraries.append(Path(raw))
    return unique_existing_paths(libraries)


def discover_game_dirs() -> List[Path]:
    candidates: List[Path] = list(DEFAULT_GAME_DIRS)
    for root in steam_install_roots():
        candidates.append(root / "steamapps" / "common" / "Stellaris")
        for library in parse_steam_libraryfolders(root / "steamapps" / "libraryfolders.vdf"):
            candidates.append(library / "steamapps" / "common" / "Stellaris")

    # Fast fallback for common custom Steam libraries without scanning entire drives.
    for drive in [Path("C:/"), Path("D:/"), Path("E:/")]:
        candidates.append(drive / "SteamLibrary" / "steamapps" / "common" / "Stellaris")
    return unique_existing_paths(candidates)


def parse_meta_fields(meta_text: str) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    for key in ("version", "name", "date", "player_portrait", "meta_fleets", "meta_planets"):
        match = re.search(
            r"(?m)^" + re.escape(key) + r"[ \t]*=[ \t]*(?:\"([^\"]*)\"|([^ \t\r\n{}]+))",
            meta_text,
        )
        if match:
            fields[key] = match.group(1) if match.group(1) is not None else match.group(2)
    return fields


def iter_numeric_child_blocks(text: str, parent: BlockSpan) -> Iterable[Tuple[int, int, int, int]]:
    idx = parent.content_start
    end = parent.content_end

    while idx < end:
        while idx < end and text[idx].isspace():
            idx += 1
        if idx >= end:
            break

        key_start = idx
        digit_match = re.match(r"\d+", text[idx:end])
        if not digit_match:
            idx += 1
            continue

        key_text = digit_match.group(0)
        idx += len(key_text)
        while idx < end and text[idx].isspace():
            idx += 1
        if idx >= end or text[idx] != "=":
            idx = key_start + 1
            continue

        idx += 1
        while idx < end and text[idx].isspace():
            idx += 1
        if idx >= end or text[idx] != "{":
            idx = key_start + 1
            continue

        open_brace = idx
        close_brace = find_matching_brace(text, open_brace)
        yield int(key_text), key_start, open_brace, close_brace
        idx = close_brace + 1


def parse_systems(gamestate: str) -> List[SystemEntry]:
    parent = find_named_block(gamestate, "galactic_object")
    if not parent:
        raise SaveFormatError("galactic_object block not found in gamestate")

    systems: List[SystemEntry] = []
    for system_id, _key_start, open_brace, close_brace in iter_numeric_child_blocks(gamestate, parent):
        object_text = gamestate[open_brace + 1 : close_brace]
        object_offset = open_brace + 1

        coord = find_named_block(object_text, "coordinate")
        if not coord:
            continue
        coord_text = object_text[coord.content_start : coord.content_end]
        coord_offset = object_offset + coord.content_start

        x_match = re.search(r"(?m)(^|\n)([ \t]*x[ \t]*=[ \t]*)(" + NUMBER_RE + r")", coord_text)
        y_match = re.search(r"(?m)(^|\n)([ \t]*y[ \t]*=[ \t]*)(" + NUMBER_RE + r")", coord_text)
        if not x_match or not y_match:
            continue

        x_text = x_match.group(3)
        y_text = y_match.group(3)
        x_span = (coord_offset + x_match.start(3), coord_offset + x_match.end(3))
        y_span = (coord_offset + y_match.start(3), coord_offset + y_match.end(3))

        name_key = ""
        name_block = find_named_block(object_text, "name")
        if name_block:
            name_key = parse_first_quoted_key(object_text[name_block.content_start : name_block.content_end])
        name = clean_stellaris_name(name_key)

        star_class_match = re.search(r'(?m)(^|\n)[ \t]*star_class[ \t]*=[ \t]*"([^"]*)"', object_text)
        star_class = star_class_match.group(2) if star_class_match else ""
        star_class_span = (
            (object_offset + star_class_match.start(2), object_offset + star_class_match.end(2))
            if star_class_match
            else None
        )

        initializer_match = re.search(r'(?m)(^|\n)[ \t]*initializer[ \t]*=[ \t]*"([^"]*)"', object_text)
        initializer = initializer_match.group(2) if initializer_match else ""
        initializer_span = (
            (object_offset + initializer_match.start(2), object_offset + initializer_match.end(2))
            if initializer_match
            else None
        )

        hyperlane_targets: List[int] = []
        hyperlane_block_span: Optional[Tuple[int, int]] = None
        hyperlane_block = find_named_block(object_text, "hyperlane")
        if hyperlane_block:
            hyperlane_text = object_text[hyperlane_block.content_start : hyperlane_block.content_end]
            hyperlane_targets = [
                int(match.group(2))
                for match in re.finditer(r"(?m)(^|\n)[ \t]*to[ \t]*=[ \t]*(\d+)\b", hyperlane_text)
            ]
            hyperlane_block_span = (
                object_offset + hyperlane_block.content_start,
                object_offset + hyperlane_block.content_end,
            )
        hyperlanes = len(hyperlane_targets)

        planet_ids = [
            int(match.group(2))
            for match in re.finditer(r"(?m)(^|\n)[ \t]*planet[ \t]*=[ \t]*(\d+)\b", object_text)
        ]
        planets = len(planet_ids)

        flags: List[str] = []
        flags_text = ""
        flags_content_span: Optional[Tuple[int, int]] = None
        flags_block = find_named_block(object_text, "flags")
        if flags_block:
            flags_text = object_text[flags_block.content_start : flags_block.content_end]
            flags = re.findall(r"(?m)^[ \t]*([A-Za-z0-9_.:-]+)[ \t]*=", flags_text)[:6]
            flags_content_span = (
                object_offset + flags_block.content_start,
                object_offset + flags_block.content_end,
            )

        systems.append(
            SystemEntry(
                system_id=system_id,
                name=name,
                name_key=name_key,
                star_class=star_class,
                star_class_span=star_class_span,
                initializer=initializer,
                initializer_span=initializer_span,
                x=parse_float_text(x_text),
                y=parse_float_text(y_text),
                x_text=x_text,
                y_text=y_text,
                x_span=x_span,
                y_span=y_span,
                hyperlanes=hyperlanes,
                hyperlane_targets=hyperlane_targets,
                hyperlane_block_span=hyperlane_block_span,
                object_close_brace=close_brace,
                planets=planets,
                planet_ids=planet_ids,
                flags=flags,
                flags_text=flags_text,
                flags_content_span=flags_content_span,
            )
        )

    systems.sort(key=lambda item: item.system_id)
    return systems


def parse_planets(gamestate: str) -> Dict[int, PlanetEntry]:
    planets_root = find_named_block(gamestate, "planets")
    if not planets_root:
        return {}
    planets_text = gamestate[planets_root.content_start : planets_root.content_end]
    planet_block = find_named_block(planets_text, "planet")
    if not planet_block:
        return {}

    result: Dict[int, PlanetEntry] = {}
    for planet_id, _key_start, open_brace, close_brace in iter_numeric_child_blocks(planets_text, planet_block):
        block_text = planets_text[open_brace + 1 : close_brace]
        block_offset = planets_root.content_start + open_brace + 1
        class_match = re.search(r'(?m)(^|\n)[ \t]*planet_class[ \t]*=[ \t]*"([^"]*)"', block_text)
        size_match = re.search(r"(?m)(^|\n)[ \t]*planet_size[ \t]*=[ \t]*([^\s{}]+)", block_text)
        colony_match = re.search(r"(?m)(^|\n)[ \t]*colony[ \t]*=[ \t]*(\d+)", block_text)
        owner_match = re.search(r"(?m)(^|\n)[ \t]*owner[ \t]*=[ \t]*(\d+)", block_text)
        controller_match = re.search(r"(?m)(^|\n)[ \t]*controller[ \t]*=[ \t]*(\d+)", block_text)
        orbit_match = re.search(r"(?m)(^|\n)([ \t]*orbit[ \t]*=[ \t]*)(" + NUMBER_RE + r")", block_text)

        system_id: Optional[int] = None
        x_value = 0.0
        y_value = 0.0
        x_text = ""
        y_text = ""
        x_span: Optional[Tuple[int, int]] = None
        y_span: Optional[Tuple[int, int]] = None
        coordinate_block = find_named_block(block_text, "coordinate")
        if coordinate_block:
            coordinate_text = block_text[coordinate_block.content_start : coordinate_block.content_end]
            coordinate_offset = block_offset + coordinate_block.content_start
            x_match = re.search(r"(?m)(^|\n)([ \t]*x[ \t]*=[ \t]*)(" + NUMBER_RE + r")", coordinate_text)
            y_match = re.search(r"(?m)(^|\n)([ \t]*y[ \t]*=[ \t]*)(" + NUMBER_RE + r")", coordinate_text)
            origin_match = re.search(r"(?m)(^|\n)[ \t]*origin[ \t]*=[ \t]*(\d+)\b", coordinate_text)
            if x_match:
                x_text = x_match.group(3)
                x_value = parse_float_text(x_text)
                x_span = (coordinate_offset + x_match.start(3), coordinate_offset + x_match.end(3))
            if y_match:
                y_text = y_match.group(3)
                y_value = parse_float_text(y_text)
                y_span = (coordinate_offset + y_match.start(3), coordinate_offset + y_match.end(3))
            if origin_match:
                origin_value = int(origin_match.group(2))
                if origin_value != INVALID_OBJECT_ID:
                    system_id = origin_value

        name_key = ""
        name_block = find_named_block(block_text, "name")
        if name_block:
            name_key = parse_first_quoted_key(block_text[name_block.content_start : name_block.content_end])

        flags: List[str] = []
        flags_block = find_named_block(block_text, "flags")
        if flags_block:
            flags_text = block_text[flags_block.content_start : flags_block.content_end]
            flags = re.findall(r"(?m)^[ \t]*([A-Za-z0-9_.:-]+)[ \t]*=", flags_text)

        modifiers: List[str] = []
        for key in ("modifier", "planet_modifier", "timed_modifier"):
            for match in re.finditer(r'(?m)(^|\n)[ \t]*' + re.escape(key) + r'[ \t]*=[ \t]*"([^"]+)"', block_text):
                modifiers.append(match.group(2))
        for block_name in ("modifiers", "timed_modifiers"):
            modifier_block = find_named_block(block_text, block_name)
            if modifier_block:
                modifier_text = block_text[modifier_block.content_start : modifier_block.content_end]
                modifiers.extend(re.findall(r'(?m)[ \t]*(?:modifier|key|type)[ \t]*=[ \t]*"([^"]+)"', modifier_text))

        deposits: List[str] = []
        deposits_block = find_named_block(block_text, "deposits")
        if deposits_block:
            deposits_text = block_text[deposits_block.content_start : deposits_block.content_end]
            deposits = re.findall(r"\b\d+\b", deposits_text)

        result[planet_id] = PlanetEntry(
            planet_id=planet_id,
            name=clean_stellaris_name(name_key),
            name_key=name_key,
            planet_class=class_match.group(2) if class_match else "",
            planet_size=size_match.group(2) if size_match else "",
            colony_id=int(colony_match.group(2)) if colony_match else None,
            system_id=system_id,
            x=x_value,
            y=y_value,
            x_text=x_text,
            y_text=y_text,
            x_span=x_span,
            y_span=y_span,
            orbit=orbit_match.group(3) if orbit_match else "",
            orbit_span=(block_offset + orbit_match.start(3), block_offset + orbit_match.end(3)) if orbit_match else None,
            owner=owner_match.group(2) if owner_match else "",
            controller=controller_match.group(2) if controller_match else "",
            flags=flags,
            modifiers=sorted(set(modifiers)),
            deposits=deposits,
        )
    return result


def parse_origin_from_block(block_text: str) -> Optional[int]:
    coordinate = find_named_block(block_text, "coordinate")
    if not coordinate:
        return None
    coordinate_text = block_text[coordinate.content_start : coordinate.content_end]
    match = re.search(r"(?m)(^|\n)[ \t]*origin[ \t]*=[ \t]*(\d+)\b", coordinate_text)
    if not match:
        return None
    value = int(match.group(2))
    return None if value == 4294967295 else value


def parse_megastructures(gamestate: str) -> Dict[int, List[MegastructureEntry]]:
    root = find_top_level_block(gamestate, "megastructures")
    if not root:
        return {}

    result: Dict[int, List[MegastructureEntry]] = {}
    for mega_id, _key_start, open_brace, close_brace in iter_numeric_child_blocks(gamestate, root):
        block_text = gamestate[open_brace + 1 : close_brace]
        system_id = parse_origin_from_block(block_text)
        if system_id is None:
            continue
        type_match = re.search(r'(?m)(^|\n)[ \t]*type[ \t]*=[ \t]*"([^"]*)"', block_text)
        name_key = ""
        name_block = find_named_block(block_text, "name")
        if name_block:
            name_key = parse_first_quoted_key(block_text[name_block.content_start : name_block.content_end])
        entry = MegastructureEntry(
            megastructure_id=mega_id,
            system_id=system_id,
            megastructure_type=type_match.group(2) if type_match else "(unknown)",
            name_key=name_key,
        )
        result.setdefault(system_id, []).append(entry)
    return result


def parse_natural_wormholes(gamestate: str) -> Dict[int, List[WormholeEntry]]:
    root = find_top_level_block(gamestate, "natural_wormholes")
    if not root:
        return {}

    result: Dict[int, List[WormholeEntry]] = {}
    for wormhole_id, _key_start, open_brace, close_brace in iter_numeric_child_blocks(gamestate, root):
        block_text = gamestate[open_brace + 1 : close_brace]
        system_id = parse_origin_from_block(block_text)
        if system_id is None:
            continue
        bypass_match = re.search(r"(?m)(^|\n)[ \t]*bypass[ \t]*=[ \t]*([^\s{}]+)", block_text)
        entry = WormholeEntry(
            wormhole_id=wormhole_id,
            system_id=system_id,
            bypass_id=bypass_match.group(2) if bypass_match else "",
        )
        result.setdefault(system_id, []).append(entry)
    return result


def parse_int_value(value: str) -> int:
    try:
        return int(round(float(value)))
    except ValueError:
        return 0


def parse_id_list(text: str) -> List[int]:
    ids: List[int] = []
    for value in re.findall(r"\b\d+\b", text):
        parsed = int(value)
        if parsed != INVALID_OBJECT_ID:
            ids.append(parsed)
    return ids


def parse_quoted_keys(block_text: str) -> List[str]:
    return [
        match.group(2).replace(r"\"", '"')
        for match in re.finditer(r'(?m)(^|\n)[ \t]*key[ \t]*=[ \t]*"((?:\\.|[^"])*)"', block_text)
    ]


def first_scalar_value(block_text: str, name: str) -> str:
    match = re.search(r"(?m)(^|\n)[ \t]*" + re.escape(name) + r"[ \t]*=[ \t]*(?:\"([^\"]*)\"|([^\s{}]+))", block_text)
    if not match:
        return ""
    return match.group(2) if match.group(2) is not None else match.group(3)


def parse_named_id_block(block_text: str, name: str) -> List[int]:
    block = find_named_block(block_text, name)
    if not block:
        return []
    return parse_id_list(block_text[block.content_start : block.content_end])


def parse_owned_fleet_ids(block_text: str) -> List[int]:
    block = find_named_block(block_text, "owned_fleets")
    if not block:
        return []
    content = block_text[block.content_start : block.content_end]
    return [int(match.group(2)) for match in re.finditer(r"(?m)(^|\n)[ \t]*fleet[ \t]*=[ \t]*(\d+)\b", content)]


def parse_colonies(gamestate: str) -> Dict[int, ColonyEntry]:
    root = find_top_level_block(gamestate, "colony")
    if not root:
        return {}

    result: Dict[int, ColonyEntry] = {}
    for colony_id, _key_start, open_brace, close_brace in iter_numeric_child_blocks(gamestate, root):
        block_text = gamestate[open_brace + 1 : close_brace]
        population = parse_int_value(first_scalar_value(block_text, "num_sapient_pops"))
        employable = parse_int_value(first_scalar_value(block_text, "employable_pops"))
        result[colony_id] = ColonyEntry(
            colony_id=colony_id,
            population=population,
            employable_population=employable,
        )
    return result


def parse_country_performance(gamestate: str, colonies: Dict[int, ColonyEntry]) -> List[CountryPerformanceEntry]:
    root = find_top_level_block(gamestate, "country")
    if not root:
        return []

    result: List[CountryPerformanceEntry] = []
    for country_id, _key_start, open_brace, close_brace in iter_numeric_child_blocks(gamestate, root):
        block_text = gamestate[open_brace + 1 : close_brace]
        name_candidates: List[str] = []
        name_block = find_named_block(block_text, "name")
        if name_block:
            name_candidates = parse_quoted_keys(block_text[name_block.content_start : name_block.content_end])
        name_key = name_candidates[0] if name_candidates else ""
        colony_ids = parse_named_id_block(block_text, "owned_planets")
        fleet_ids = parse_owned_fleet_ids(block_text)
        megastructure_ids = parse_named_id_block(block_text, "owned_megastructures")
        controlled_planet_count = len(parse_named_id_block(block_text, "controlled_planets"))
        population = sum(colonies[colony_id].population for colony_id in colony_ids if colony_id in colonies)
        result.append(
            CountryPerformanceEntry(
                country_id=country_id,
                name_key=name_key,
                name_candidates=name_candidates,
                country_type=first_scalar_value(block_text, "type"),
                colony_ids=colony_ids,
                controlled_planet_count=controlled_planet_count,
                fleet_ids=fleet_ids,
                megastructure_ids=megastructure_ids,
                population=population,
            )
        )
    return result


def parse_achievement_ids(gamestate: str) -> Tuple[Set[int], Optional[BlockSpan]]:
    block = find_named_block(gamestate, "achievement")
    if not block:
        return set(), None
    content = gamestate[block.content_start : block.content_end]
    return {int(value) for value in re.findall(r"\b\d+\b", content)}, block


def parse_ironman(gamestate: str) -> Tuple[Optional[str], Optional[Tuple[int, int]]]:
    match = re.search(r"(?m)(^|\n)([ \t]*ironman[ \t]*=[ \t]*)(yes|no)\b", gamestate)
    if not match:
        return None, None
    return match.group(3), (match.start(3), match.end(3))


def parse_boolean_field(gamestate: str, name: str) -> Tuple[Optional[str], Optional[Tuple[int, int]]]:
    match = re.search(r"(?m)(^|\n)([ \t]*" + re.escape(name) + r"[ \t]*=[ \t]*)(yes|no)\b", gamestate)
    if not match:
        return None, None
    return match.group(3), (match.start(3), match.end(3))


def normalize_title(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def humanize_achievement_key(key: str) -> str:
    text = key
    for prefix in ("achievement_", "achieviement_"):
        if text.startswith(prefix):
            text = text[len(prefix) :]
            break
    replacements = {
        "genetailor": "gene tailor",
        "grandadmiral": "grand admiral",
        "winwar": "win war",
        "ringineering": "ringworld engineering",
    }
    text = replacements.get(text, text)
    return " ".join(part.capitalize() for part in text.split("_"))


def load_localisation(path: Path) -> Dict[str, str]:
    if not path.exists():
        return {}

    result: Dict[str, str] = {}
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    pattern = re.compile(r'^\s*([A-Za-z0-9_.:-]+):(?:\d+)?\s*"((?:\\.|[^"])*)"', re.M)
    for match in pattern.finditer(text):
        result[match.group(1)] = match.group(2).replace(r"\"", '"')
    return result


def iter_localisation_files(game_dir: Path, language: str) -> Iterable[Path]:
    direct = game_dir / "localisation" / language
    if direct.exists():
        yield from sorted(direct.rglob("*.yml"))

    dlc_dir = game_dir / "dlc"
    if dlc_dir.exists():
        for loc_dir in sorted(dlc_dir.glob(f"**/localisation/{language}")):
            yield from sorted(loc_dir.rglob("*.yml"))


def load_game_localisation(game_dir: Path, language: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
    for path in iter_localisation_files(game_dir, language):
        result.update(load_localisation(path))
    return result


def resolve_localisation_value(mapping: Dict[str, str], key: str, fallback: str = "") -> str:
    if not key:
        return fallback
    value = mapping.get(key)
    if value is None:
        return fallback or clean_stellaris_name(key)

    # Resolve simple aliases like "$NAME_Sol$" without attempting full script expansion.
    seen = {key}
    for _ in range(3):
        alias = re.fullmatch(r"\$([A-Za-z0-9_.:-]+)\$", value.strip())
        if not alias:
            break
        alias_key = alias.group(1)
        if alias_key in seen or alias_key not in mapping:
            break
        seen.add(alias_key)
        value = mapping[alias_key]
    return value


def load_achievement_defs(game_dir: Path) -> List[AchievementDef]:
    achievements_path = game_dir / "common" / "achievements.txt"
    if not achievements_path.exists():
        return []

    raw_text = achievements_path.read_text(encoding="utf-8-sig", errors="replace")
    clean_text = strip_comments_keep_layout(raw_text)

    chinese_path = game_dir / "localisation" / "simp_chinese" / "achievements_l_simp_chinese.yml"
    english_path = game_dir / "localisation" / "english" / "achievements_l_english.yml"
    zh = load_localisation(chinese_path)
    en = load_localisation(english_path)

    english_to_key: Dict[str, str] = {}
    for loc_key, value in en.items():
        if loc_key.endswith("_NAME"):
            english_to_key[normalize_title(value)] = loc_key

    result: List[AchievementDef] = []
    pattern = re.compile(r"(?m)^([A-Za-z0-9_]+)[ \t]*=[ \t]*\{")
    for match in pattern.finditer(clean_text):
        key = match.group(1)
        open_brace = clean_text.find("{", match.start(), match.end())
        try:
            close_brace = find_matching_brace(clean_text, open_brace)
        except SaveFormatError:
            continue
        body = clean_text[open_brace + 1 : close_brace]
        id_match = re.search(r"(?m)^[ \t]*id[ \t]*=[ \t]*(\d+)\b", body)
        if not id_match:
            continue

        achievement_id = int(id_match.group(1))
        display_name = ""
        description = ""
        loc_key = english_to_key.get(normalize_title(humanize_achievement_key(key)))
        if loc_key:
            display_name = zh.get(loc_key) or en.get(loc_key) or ""
            desc_key = loc_key[:-5] + "_DESC"
            description = zh.get(desc_key) or en.get(desc_key) or ""

        result.append(AchievementDef(achievement_id, key, display_name, description))

    result.sort(key=lambda item: item.achievement_id)
    return result


def format_achievement_ids(ids: Iterable[int]) -> str:
    values = sorted(set(ids))
    if not values:
        return "\n"

    lines = ["\n"]
    for start in range(0, len(values), 12):
        chunk = values[start : start + 12]
        lines.append("\t" + " ".join(str(value) for value in chunk) + " \n")
    return "".join(lines)


def normalize_flags_text(text: str) -> str:
    if not text.strip():
        return "\n\t\t"
    stripped = text.strip("\n")
    return "\n" + stripped + "\n\t\t"


def lane_length(a: Tuple[float, float], b: Tuple[float, float]) -> int:
    distance = ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
    return max(1, int(round(distance)))


def format_hyperlane_content(targets: Sequence[Tuple[int, int]]) -> str:
    if not targets:
        return "\n\t\t"
    lines = ["\n"]
    for target_id, length in sorted(targets):
        lines.extend(
            [
                "\t\t\t\n",
                "\t\t\t{\n",
                f"\t\t\t\tto={target_id}\n",
                f"\t\t\t\tlength={length}\n",
                "\t\t\t}\n",
                " \n",
            ]
        )
    lines.append("\t\t")
    return "".join(lines)


def clone_zip_info(info: zipfile.ZipInfo) -> zipfile.ZipInfo:
    cloned = zipfile.ZipInfo(info.filename, info.date_time)
    cloned.compress_type = info.compress_type
    cloned.comment = info.comment
    cloned.extra = info.extra
    cloned.internal_attr = info.internal_attr
    cloned.external_attr = info.external_attr
    cloned.create_system = info.create_system
    return cloned


class SaveDocument:
    def __init__(self, path: Path):
        self.path = path
        self.zip_infos: List[zipfile.ZipInfo] = []
        self.file_data: Dict[str, bytes] = {}
        self.gamestate = ""
        self.meta = ""
        self.gamestate_bom = False
        self.meta_bom = False
        self.meta_fields: Dict[str, str] = {}
        self.systems: List[SystemEntry] = []
        self.planets: Dict[int, PlanetEntry] = {}
        self.megastructures_by_system: Dict[int, List[MegastructureEntry]] = {}
        self.wormholes_by_system: Dict[int, List[WormholeEntry]] = {}
        self.achievement_ids: Set[int] = set()
        self.achievement_block: Optional[BlockSpan] = None
        self.ironman_value: Optional[str] = None
        self.ironman_span: Optional[Tuple[int, int]] = None
        self.cheated_on_save_value: Optional[str] = None
        self.cheated_on_save_span: Optional[Tuple[int, int]] = None

    @classmethod
    def load(cls, path: Path) -> "SaveDocument":
        if not path.exists():
            raise SaveFormatError(f"save file not found: {path}")
        try:
            with zipfile.ZipFile(path, "r") as archive:
                names = set(archive.namelist())
                if "gamestate" not in names or "meta" not in names:
                    raise SaveFormatError("save archive must contain gamestate and meta")

                doc = cls(path)
                doc.zip_infos = archive.infolist()
                doc.file_data = {info.filename: archive.read(info.filename) for info in doc.zip_infos}
        except zipfile.BadZipFile as exc:
            raise SaveFormatError("save file is not a readable ZIP archive") from exc

        doc.gamestate, doc.gamestate_bom = decode_text(doc.file_data["gamestate"])
        doc.meta, doc.meta_bom = decode_text(doc.file_data["meta"])
        doc.meta_fields = parse_meta_fields(doc.meta)
        doc.systems = parse_systems(doc.gamestate)
        doc.planets = parse_planets(doc.gamestate)
        doc.megastructures_by_system = parse_megastructures(doc.gamestate)
        doc.wormholes_by_system = parse_natural_wormholes(doc.gamestate)
        doc.achievement_ids, doc.achievement_block = parse_achievement_ids(doc.gamestate)
        doc.ironman_value, doc.ironman_span = parse_ironman(doc.gamestate)
        doc.cheated_on_save_value, doc.cheated_on_save_span = parse_boolean_field(doc.gamestate, "cheated_on_save")
        return doc

    def build_gamestate(
        self,
        coordinate_updates: Dict[int, Tuple[float, float]],
        system_updates: Optional[Dict[int, Dict[str, str]]],
        lane_updates: Optional[Dict[int, List[int]]],
        achievement_ids: Set[int],
        ironman_value: Optional[str],
        cheated_on_save_value: Optional[str] = None,
        planet_updates: Optional[Dict[int, Dict[str, str]]] = None,
    ) -> str:
        replacements: List[Tuple[int, int, str]] = []
        by_id = {system.system_id: system for system in self.systems}
        planet_by_id = {planet.planet_id: planet for planet in self.planets.values()}
        coordinate_values = {system.system_id: (system.x, system.y) for system in self.systems}
        coordinate_values.update(coordinate_updates)

        for system_id, (x_value, y_value) in coordinate_updates.items():
            system = by_id.get(system_id)
            if not system:
                continue
            replacements.append((system.x_span[0], system.x_span[1], format_number(x_value)))
            replacements.append((system.y_span[0], system.y_span[1], format_number(y_value)))

        for system_id, updates in (system_updates or {}).items():
            system = by_id.get(system_id)
            if not system:
                continue

            if "star_class" in updates:
                value = updates["star_class"].strip().replace('"', "")
                if system.star_class_span:
                    replacements.append((system.star_class_span[0], system.star_class_span[1], value))
                elif value:
                    replacements.append((system.object_close_brace, system.object_close_brace, f'\n\t\tstar_class="{value}"'))

            if "initializer" in updates:
                value = updates["initializer"].strip().replace('"', "")
                if system.initializer_span:
                    replacements.append((system.initializer_span[0], system.initializer_span[1], value))
                elif value:
                    replacements.append((system.object_close_brace, system.object_close_brace, f'\n\t\tinitializer="{value}"'))

            if "flags_text" in updates:
                flags_text = normalize_flags_text(updates["flags_text"])
                if system.flags_content_span:
                    replacements.append((system.flags_content_span[0], system.flags_content_span[1], flags_text))
                elif updates["flags_text"].strip():
                    replacements.append(
                        (
                            system.object_close_brace,
                            system.object_close_brace,
                            "\n\t\tflags=\n\t\t{" + flags_text + "\n\t\t}",
                        )
                    )

        for system_id, targets in (lane_updates or {}).items():
            system = by_id.get(system_id)
            if not system:
                continue
            source_xy = coordinate_values.get(system_id, (system.x, system.y))
            target_pairs: List[Tuple[int, int]] = []
            for target_id in sorted(set(targets)):
                target_system = by_id.get(target_id)
                if not target_system or target_id == system_id:
                    continue
                target_xy = coordinate_values.get(target_id, (target_system.x, target_system.y))
                target_pairs.append((target_id, lane_length(source_xy, target_xy)))
            content = format_hyperlane_content(target_pairs)
            if system.hyperlane_block_span:
                replacements.append((system.hyperlane_block_span[0], system.hyperlane_block_span[1], content))
            elif target_pairs:
                replacements.append(
                    (
                        system.object_close_brace,
                        system.object_close_brace,
                        "\n\t\thyperlane=\n\t\t{" + content + "\n\t\t}",
                    )
                )

        for planet_id, updates in (planet_updates or {}).items():
            planet = planet_by_id.get(planet_id)
            if not planet:
                continue
            if "x" in updates and planet.x_span:
                replacements.append((planet.x_span[0], planet.x_span[1], format_number(float(updates["x"]))))
            if "y" in updates and planet.y_span:
                replacements.append((planet.y_span[0], planet.y_span[1], format_number(float(updates["y"]))))
            if "orbit" in updates and planet.orbit_span:
                replacements.append((planet.orbit_span[0], planet.orbit_span[1], format_number(float(updates["orbit"]))))

        if self.achievement_block:
            replacements.append(
                (
                    self.achievement_block.content_start,
                    self.achievement_block.content_end,
                    format_achievement_ids(achievement_ids),
                )
            )

        if self.ironman_span and ironman_value in {"yes", "no"}:
            replacements.append((self.ironman_span[0], self.ironman_span[1], ironman_value))

        if self.cheated_on_save_span and cheated_on_save_value in {"yes", "no"}:
            replacements.append((self.cheated_on_save_span[0], self.cheated_on_save_span[1], cheated_on_save_value))

        updated = self.gamestate
        for start, end, value in sorted(replacements, key=lambda item: item[0], reverse=True):
            updated = updated[:start] + value + updated[end:]
        return updated

    def write(
        self,
        gamestate_text: str,
        target_path: Optional[Path] = None,
        make_backup: bool = True,
    ) -> Optional[Path]:
        target = target_path or self.path
        target = target.resolve()
        backup_path: Optional[Path] = None

        if make_backup and target.exists():
            stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = target.with_name(f"{target.name}.bak_{stamp}")
            shutil.copy2(target, backup_path)

        new_data = dict(self.file_data)
        new_data["gamestate"] = encode_text(gamestate_text, self.gamestate_bom)
        new_data["meta"] = encode_text(self.meta, self.meta_bom)

        fd, temp_name = tempfile.mkstemp(prefix=target.stem + "_", suffix=".sav", dir=str(target.parent))
        os.close(fd)
        temp_path = Path(temp_name)
        try:
            with zipfile.ZipFile(temp_path, "w") as archive:
                for info in self.zip_infos:
                    archive.writestr(clone_zip_info(info), new_data[info.filename])
            temp_path.replace(target)
        except Exception:
            try:
                temp_path.unlink(missing_ok=True)
            finally:
                raise

        return backup_path


class _LegacySaveEditorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Stellaris 存档编辑器")
        self.root.geometry("1180x760")
        self.root.minsize(980, 620)

        self.save_dir_var = tk.StringVar(value=str(DEFAULT_SAVE_DIR))
        self.game_dir_var = tk.StringVar(value=str(self.find_default_game_dir()))
        self.status_var = tk.StringVar(value="请选择存档。")
        self.search_system_var = tk.StringVar()
        self.search_achievement_var = tk.StringVar()
        self.ironman_var = tk.StringVar(value="")
        self.cheated_on_save_var = tk.StringVar(value="")
        self.system_x_var = tk.StringVar()
        self.system_y_var = tk.StringVar()
        self.system_name_var = tk.StringVar(value="")
        self.system_id_var = tk.StringVar(value="")
        self.dx_var = tk.StringVar(value="0")
        self.dy_var = tk.StringVar(value="0")

        self.document: Optional[SaveDocument] = None
        self.achievement_defs: List[AchievementDef] = []
        self.achievement_defs_by_id: Dict[int, AchievementDef] = {}
        self.current_achievement_ids: Set[int] = set()
        self.system_values: Dict[int, Tuple[float, float]] = {}
        self.dirty = False

        self.build_ui()
        self.refresh_saves()
        self.reload_achievement_defs()

    def find_default_game_dir(self) -> Path:
        for path in DEFAULT_GAME_DIRS:
            if path.exists():
                return path
        return DEFAULT_GAME_DIRS[0]

    def build_ui(self) -> None:
        root_frame = ttk.Frame(self.root, padding=8)
        root_frame.pack(fill=tk.BOTH, expand=True)

        path_frame = ttk.Frame(root_frame)
        path_frame.pack(fill=tk.X)

        ttk.Label(path_frame, text="存档目录").grid(row=0, column=0, sticky=tk.W, padx=(0, 6), pady=2)
        ttk.Entry(path_frame, textvariable=self.save_dir_var).grid(row=0, column=1, sticky=tk.EW, pady=2)
        ttk.Button(path_frame, text="浏览", command=self.browse_save_dir).grid(row=0, column=2, padx=4, pady=2)
        ttk.Button(path_frame, text="刷新存档", command=self.refresh_saves).grid(row=0, column=3, padx=(0, 4), pady=2)

        ttk.Label(path_frame, text="本体目录").grid(row=1, column=0, sticky=tk.W, padx=(0, 6), pady=2)
        ttk.Entry(path_frame, textvariable=self.game_dir_var).grid(row=1, column=1, sticky=tk.EW, pady=2)
        ttk.Button(path_frame, text="浏览", command=self.browse_game_dir).grid(row=1, column=2, padx=4, pady=2)
        ttk.Button(path_frame, text="读取成就定义", command=self.reload_achievement_defs).grid(
            row=1, column=3, padx=(0, 4), pady=2
        )
        path_frame.columnconfigure(1, weight=1)

        main_pane = ttk.Panedwindow(root_frame, orient=tk.HORIZONTAL)
        main_pane.pack(fill=tk.BOTH, expand=True, pady=(8, 6))

        saves_frame = ttk.Frame(main_pane)
        main_pane.add(saves_frame, weight=1)
        editor_frame = ttk.Frame(main_pane)
        main_pane.add(editor_frame, weight=4)

        ttk.Label(saves_frame, text="存档文件").pack(anchor=tk.W)
        self.saves_tree = ttk.Treeview(
            saves_frame,
            columns=("date", "size", "path"),
            show="headings",
            selectmode="browse",
            height=18,
        )
        self.saves_tree.heading("date", text="修改时间")
        self.saves_tree.heading("size", text="大小")
        self.saves_tree.heading("path", text="路径")
        self.saves_tree.column("date", width=135, anchor=tk.W)
        self.saves_tree.column("size", width=80, anchor=tk.E)
        self.saves_tree.column("path", width=260, anchor=tk.W)
        self.saves_tree.pack(fill=tk.BOTH, expand=True, pady=(4, 6))
        self.saves_tree.bind("<Double-1>", lambda _event: self.load_selected_save())

        save_buttons = ttk.Frame(saves_frame)
        save_buttons.pack(fill=tk.X)
        ttk.Button(save_buttons, text="载入选中", command=self.load_selected_save).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(save_buttons, text="保存覆盖", command=self.save_current).pack(side=tk.LEFT, padx=4)
        ttk.Button(save_buttons, text="另存为", command=self.save_as).pack(side=tk.LEFT, padx=4)

        self.info_label = ttk.Label(saves_frame, textvariable=self.status_var, wraplength=360, justify=tk.LEFT)
        self.info_label.pack(fill=tk.X, pady=(8, 0))

        self.notebook = ttk.Notebook(editor_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        self.build_systems_tab()
        self.build_achievements_tab()

        status_bar = ttk.Label(root_frame, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(fill=tk.X)

    def build_systems_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text="星系坐标")

        top = ttk.Frame(tab)
        top.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(top, text="搜索").pack(side=tk.LEFT)
        search_entry = ttk.Entry(top, textvariable=self.search_system_var, width=30)
        search_entry.pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="清除", command=lambda: self.search_system_var.set("")).pack(side=tk.LEFT)
        self.search_system_var.trace_add("write", lambda *_args: self.populate_systems())

        pane = ttk.Panedwindow(tab, orient=tk.HORIZONTAL)
        pane.pack(fill=tk.BOTH, expand=True)

        tree_frame = ttk.Frame(pane)
        pane.add(tree_frame, weight=4)

        self.systems_tree = ttk.Treeview(
            tree_frame,
            columns=("id", "name", "x", "y", "class", "lanes", "planets", "flags"),
            show="headings",
            selectmode="extended",
        )
        for col, title, width, anchor in [
            ("id", "ID", 60, tk.E),
            ("name", "名称", 180, tk.W),
            ("x", "X", 85, tk.E),
            ("y", "Y", 85, tk.E),
            ("class", "恒星", 80, tk.W),
            ("lanes", "航道", 55, tk.E),
            ("planets", "天体", 55, tk.E),
            ("flags", "Flags", 220, tk.W),
        ]:
            self.systems_tree.heading(col, text=title)
            self.systems_tree.column(col, width=width, anchor=anchor)

        yscroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.systems_tree.yview)
        self.systems_tree.configure(yscrollcommand=yscroll.set)
        self.systems_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        yscroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.systems_tree.bind("<<TreeviewSelect>>", lambda _event: self.on_system_selected())

        edit_frame = ttk.Frame(pane, padding=(10, 0, 0, 0))
        pane.add(edit_frame, weight=2)

        form = ttk.LabelFrame(edit_frame, text="当前星系", padding=8)
        form.pack(fill=tk.X)
        ttk.Label(form, textvariable=self.system_name_var, font=("", 11, "bold")).grid(
            row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 8)
        )
        ttk.Label(form, text="ID").grid(row=1, column=0, sticky=tk.W, pady=2)
        ttk.Label(form, textvariable=self.system_id_var).grid(row=1, column=1, sticky=tk.W, pady=2)
        ttk.Label(form, text="X").grid(row=2, column=0, sticky=tk.W, pady=2)
        ttk.Entry(form, textvariable=self.system_x_var, width=16).grid(row=2, column=1, sticky=tk.W, pady=2)
        ttk.Label(form, text="Y").grid(row=3, column=0, sticky=tk.W, pady=2)
        ttk.Entry(form, textvariable=self.system_y_var, width=16).grid(row=3, column=1, sticky=tk.W, pady=2)
        ttk.Button(form, text="应用到当前星系", command=self.apply_current_system).grid(
            row=4, column=0, columnspan=2, sticky=tk.EW, pady=(8, 2)
        )
        form.columnconfigure(1, weight=1)

        batch = ttk.LabelFrame(edit_frame, text="批量偏移", padding=8)
        batch.pack(fill=tk.X, pady=(10, 0))
        ttk.Label(batch, text="dX").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Entry(batch, textvariable=self.dx_var, width=14).grid(row=0, column=1, sticky=tk.W, pady=2)
        ttk.Label(batch, text="dY").grid(row=1, column=0, sticky=tk.W, pady=2)
        ttk.Entry(batch, textvariable=self.dy_var, width=14).grid(row=1, column=1, sticky=tk.W, pady=2)
        ttk.Button(batch, text="偏移选中星系", command=lambda: self.offset_systems(selected_only=True)).grid(
            row=2, column=0, columnspan=2, sticky=tk.EW, pady=(8, 2)
        )
        ttk.Button(batch, text="偏移全部星系", command=lambda: self.offset_systems(selected_only=False)).grid(
            row=3, column=0, columnspan=2, sticky=tk.EW, pady=2
        )

        note = ttk.Label(
            edit_frame,
            text="提示：星系坐标只影响银河地图位置。超空间航道长度等其他字段不会自动重算。",
            wraplength=300,
            justify=tk.LEFT,
        )
        note.pack(fill=tk.X, pady=(10, 0))

    def build_achievements_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text="成就 Flag")

        top = ttk.Frame(tab)
        top.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(top, text="ironman").pack(side=tk.LEFT)
        self.ironman_combo = ttk.Combobox(
            top,
            textvariable=self.ironman_var,
            values=("yes", "no"),
            width=8,
            state="readonly",
        )
        self.ironman_combo.pack(side=tk.LEFT, padx=6)
        self.ironman_combo.bind("<<ComboboxSelected>>", lambda _event: self.mark_dirty())
        ttk.Label(top, text="搜索").pack(side=tk.LEFT, padx=(16, 0))
        ttk.Entry(top, textvariable=self.search_achievement_var, width=30).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="清除", command=lambda: self.search_achievement_var.set("")).pack(side=tk.LEFT)
        self.search_achievement_var.trace_add("write", lambda *_args: self.populate_achievements())

        pane = ttk.Panedwindow(tab, orient=tk.HORIZONTAL)
        pane.pack(fill=tk.BOTH, expand=True)

        tree_frame = ttk.Frame(pane)
        pane.add(tree_frame, weight=3)
        self.achievements_tree = ttk.Treeview(
            tree_frame,
            columns=("mark", "id", "key", "name"),
            show="headings",
            selectmode="extended",
        )
        for col, title, width, anchor in [
            ("mark", "启用", 55, tk.CENTER),
            ("id", "ID", 65, tk.E),
            ("key", "脚本名", 230, tk.W),
            ("name", "名称/说明", 360, tk.W),
        ]:
            self.achievements_tree.heading(col, text=title)
            self.achievements_tree.column(col, width=width, anchor=anchor)
        ach_scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.achievements_tree.yview)
        self.achievements_tree.configure(yscrollcommand=ach_scroll.set)
        self.achievements_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ach_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.achievements_tree.bind("<Double-1>", lambda _event: self.toggle_selected_achievements())
        self.achievements_tree.bind("<space>", lambda _event: self.toggle_selected_achievements())

        right = ttk.Frame(pane, padding=(10, 0, 0, 0))
        pane.add(right, weight=2)

        buttons = ttk.LabelFrame(right, text="操作", padding=8)
        buttons.pack(fill=tk.X)
        ttk.Button(buttons, text="切换选中", command=self.toggle_selected_achievements).pack(fill=tk.X, pady=2)
        ttk.Button(buttons, text="全选已定义成就", command=self.select_all_achievements).pack(fill=tk.X, pady=2)
        ttk.Button(buttons, text="清空成就列表", command=self.clear_achievements).pack(fill=tk.X, pady=2)

        raw_frame = ttk.LabelFrame(right, text="原始 ID 列表", padding=8)
        raw_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        self.raw_achievements_text = scrolledtext.ScrolledText(raw_frame, height=12, wrap=tk.WORD)
        self.raw_achievements_text.pack(fill=tk.BOTH, expand=True)
        raw_buttons = ttk.Frame(raw_frame)
        raw_buttons.pack(fill=tk.X, pady=(6, 0))
        ttk.Button(raw_buttons, text="从勾选刷新文本", command=self.refresh_raw_achievement_text).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(raw_buttons, text="从文本应用", command=self.apply_raw_achievement_text).pack(side=tk.LEFT, padx=4)

        note = ttk.Label(
            right,
            text="提示：这里编辑的是存档里的 achievement 数字列表和 ironman 字段，不保证 Steam 会接受被修改的成就状态。",
            wraplength=360,
            justify=tk.LEFT,
        )
        note.pack(fill=tk.X, pady=(10, 0))

    def browse_save_dir(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.save_dir_var.get() or str(Path.home()))
        if selected:
            self.save_dir_var.set(selected)
            self.refresh_saves()

    def browse_game_dir(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.game_dir_var.get() or str(Path.home()))
        if selected:
            self.game_dir_var.set(selected)
            self.reload_achievement_defs()

    def refresh_saves(self) -> None:
        self.saves_tree.delete(*self.saves_tree.get_children())
        save_dir = Path(self.save_dir_var.get()).expanduser()
        if not save_dir.exists():
            self.status_var.set(f"存档目录不存在：{save_dir}")
            return

        saves = sorted(save_dir.rglob("*.sav"), key=lambda item: item.stat().st_mtime, reverse=True)
        for path in saves:
            stat = path.stat()
            modified = _dt.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            size = f"{stat.st_size / 1024:.0f} KB"
            rel = str(path.relative_to(save_dir))
            self.saves_tree.insert("", tk.END, iid=str(path), values=(modified, size, rel))
        self.status_var.set(f"找到 {len(saves)} 个 .sav 文件。")

    def reload_achievement_defs(self) -> None:
        game_dir = Path(self.game_dir_var.get()).expanduser()
        try:
            self.achievement_defs = load_achievement_defs(game_dir)
            self.achievement_defs_by_id = {item.achievement_id: item for item in self.achievement_defs}
            self.populate_achievements()
            if self.achievement_defs:
                self.status_var.set(f"已读取 {len(self.achievement_defs)} 个成就定义。")
            else:
                self.status_var.set("未读取到成就定义，请检查本体目录。")
        except Exception as exc:
            messagebox.showerror("读取失败", str(exc))
            self.status_var.set("读取成就定义失败。")

    def load_selected_save(self) -> None:
        selection = self.saves_tree.selection()
        if not selection:
            messagebox.showinfo("请选择存档", "请先在左侧列表选择一个 .sav 文件。")
            return
        self.load_save(Path(selection[0]))

    def load_save(self, path: Path) -> None:
        if self.dirty and not messagebox.askyesno("未保存修改", "当前修改尚未保存，确定载入其他存档吗？"):
            return
        try:
            self.document = SaveDocument.load(path)
        except Exception as exc:
            messagebox.showerror("载入失败", str(exc))
            self.status_var.set("载入失败。")
            return

        self.system_values = {system.system_id: (system.x, system.y) for system in self.document.systems}
        self.current_achievement_ids = set(self.document.achievement_ids)
        self.ironman_var.set(self.document.ironman_value or "")
        self.dirty = False

        self.populate_systems()
        self.populate_achievements()
        self.refresh_raw_achievement_text()

        meta = self.document.meta_fields
        info = [
            f"已载入：{path.name}",
            f"帝国：{meta.get('name', '(unknown)')}",
            f"日期：{meta.get('date', '(unknown)')}",
            f"版本：{meta.get('version', '(unknown)')}",
            f"星系：{len(self.document.systems)}",
            f"成就 ID：{len(self.current_achievement_ids)}",
            f"ironman：{self.document.ironman_value or '(未找到)'}",
        ]
        self.status_var.set(" | ".join(info))

    def populate_systems(self) -> None:
        self.systems_tree.delete(*self.systems_tree.get_children())
        if not self.document:
            return

        query = self.search_system_var.get().strip().lower()
        for system in self.document.systems:
            x_value, y_value = self.system_values.get(system.system_id, (system.x, system.y))
            haystack = f"{system.system_id} {system.name} {system.name_key} {system.star_class} {' '.join(system.flags)}".lower()
            if query and query not in haystack:
                continue
            self.systems_tree.insert(
                "",
                tk.END,
                iid=str(system.system_id),
                values=(
                    system.system_id,
                    system.name,
                    format_number(x_value),
                    format_number(y_value),
                    system.star_class,
                    system.hyperlanes,
                    system.planets,
                    ", ".join(system.flags),
                ),
            )

    def on_system_selected(self) -> None:
        selection = self.systems_tree.selection()
        if not selection or not self.document:
            return
        system_id = int(selection[0])
        system = next((item for item in self.document.systems if item.system_id == system_id), None)
        if not system:
            return
        x_value, y_value = self.system_values.get(system_id, (system.x, system.y))
        self.system_id_var.set(str(system_id))
        self.system_name_var.set(system.name)
        self.system_x_var.set(format_number(x_value))
        self.system_y_var.set(format_number(y_value))

    def parse_coordinate_fields(self) -> Tuple[float, float]:
        try:
            return float(self.system_x_var.get().strip()), float(self.system_y_var.get().strip())
        except ValueError as exc:
            raise ValueError("X/Y 必须是数字。") from exc

    def apply_current_system(self) -> None:
        if not self.document:
            return
        selection = self.systems_tree.selection()
        if not selection:
            messagebox.showinfo("请选择星系", "请先选择一个星系。")
            return
        try:
            x_value, y_value = self.parse_coordinate_fields()
        except ValueError as exc:
            messagebox.showerror("坐标无效", str(exc))
            return

        system_id = int(selection[0])
        self.system_values[system_id] = (x_value, y_value)
        self.mark_dirty()
        self.populate_systems()
        self.systems_tree.selection_set(str(system_id))
        self.systems_tree.see(str(system_id))

    def offset_systems(self, selected_only: bool) -> None:
        if not self.document:
            return
        try:
            dx = float(self.dx_var.get().strip())
            dy = float(self.dy_var.get().strip())
        except ValueError:
            messagebox.showerror("偏移无效", "dX/dY 必须是数字。")
            return

        if selected_only:
            ids = [int(item) for item in self.systems_tree.selection()]
            if not ids:
                messagebox.showinfo("请选择星系", "请先选择一个或多个星系。")
                return
        else:
            ids = [system.system_id for system in self.document.systems]
            if not messagebox.askyesno("确认批量偏移", f"确定偏移全部 {len(ids)} 个星系吗？"):
                return

        for system_id in ids:
            x_value, y_value = self.system_values[system_id]
            self.system_values[system_id] = (x_value + dx, y_value + dy)
        self.mark_dirty()
        self.populate_systems()
        for system_id in ids[:200]:
            if self.systems_tree.exists(str(system_id)):
                self.systems_tree.selection_add(str(system_id))

    def combined_achievement_defs(self) -> List[AchievementDef]:
        known = list(self.achievement_defs)
        known_ids = {item.achievement_id for item in known}
        for achievement_id in sorted(self.current_achievement_ids - known_ids):
            known.append(AchievementDef(achievement_id, f"(unknown_id_{achievement_id})"))
        known.sort(key=lambda item: item.achievement_id)
        return known

    def populate_achievements(self) -> None:
        self.achievements_tree.delete(*self.achievements_tree.get_children())
        query = self.search_achievement_var.get().strip().lower()
        for item in self.combined_achievement_defs():
            desc = item.display_name
            if item.description:
                desc = f"{desc} - {item.description}" if desc else item.description
            haystack = f"{item.achievement_id} {item.key} {desc}".lower()
            if query and query not in haystack:
                continue
            self.achievements_tree.insert(
                "",
                tk.END,
                iid=str(item.achievement_id),
                values=(
                    "[x]" if item.achievement_id in self.current_achievement_ids else "",
                    item.achievement_id,
                    item.key,
                    desc,
                ),
            )

    def toggle_selected_achievements(self) -> None:
        selection = self.achievements_tree.selection()
        if not selection:
            return
        for iid in selection:
            achievement_id = int(iid)
            if achievement_id in self.current_achievement_ids:
                self.current_achievement_ids.remove(achievement_id)
            else:
                self.current_achievement_ids.add(achievement_id)
        self.mark_dirty()
        self.populate_achievements()
        for iid in selection:
            if self.achievements_tree.exists(iid):
                self.achievements_tree.selection_add(iid)
        self.refresh_raw_achievement_text()

    def select_all_achievements(self) -> None:
        if not self.achievement_defs:
            return
        self.current_achievement_ids = {item.achievement_id for item in self.achievement_defs}
        self.mark_dirty()
        self.populate_achievements()
        self.refresh_raw_achievement_text()

    def clear_achievements(self) -> None:
        if not messagebox.askyesno("确认清空", "确定清空存档中的 achievement ID 列表吗？"):
            return
        self.current_achievement_ids.clear()
        self.mark_dirty()
        self.populate_achievements()
        self.refresh_raw_achievement_text()

    def refresh_raw_achievement_text(self) -> None:
        self.raw_achievements_text.delete("1.0", tk.END)
        self.raw_achievements_text.insert(tk.END, " ".join(str(value) for value in sorted(self.current_achievement_ids)))

    def apply_raw_achievement_text(self) -> None:
        raw = self.raw_achievements_text.get("1.0", tk.END)
        try:
            ids = {int(value) for value in re.findall(r"\b\d+\b", raw)}
        except ValueError:
            messagebox.showerror("ID 无效", "成就 ID 必须是整数。")
            return
        self.current_achievement_ids = ids
        self.mark_dirty()
        self.populate_achievements()
        self.refresh_raw_achievement_text()

    def coordinate_updates(self) -> Dict[int, Tuple[float, float]]:
        if not self.document:
            return {}
        updates: Dict[int, Tuple[float, float]] = {}
        original = {system.system_id: (system.x, system.y) for system in self.document.systems}
        for system_id, values in self.system_values.items():
            if values != original.get(system_id):
                updates[system_id] = values
        return updates

    def save_current(self) -> None:
        if not self.document:
            messagebox.showinfo("没有载入存档", "请先载入一个 .sav 文件。")
            return
        self.write_save(self.document.path)

    def save_as(self) -> None:
        if not self.document:
            messagebox.showinfo("没有载入存档", "请先载入一个 .sav 文件。")
            return
        selected = filedialog.asksaveasfilename(
            initialdir=str(self.document.path.parent),
            initialfile=self.document.path.name,
            defaultextension=".sav",
            filetypes=[("Stellaris save", "*.sav"), ("All files", "*.*")],
        )
        if selected:
            self.write_save(Path(selected))

    def write_save(self, target_path: Path) -> None:
        if not self.document:
            return
        if self.document.achievement_block is None:
            if self.current_achievement_ids:
                messagebox.showwarning(
                    "缺少 achievement 块",
                    "当前存档没有 achievement={...} 块，本编辑器不会自动插入新块。",
                )
                return

        try:
            gamestate = self.document.build_gamestate(
                coordinate_updates=self.coordinate_updates(),
                achievement_ids=self.current_achievement_ids,
                ironman_value=self.ironman_var.get().strip() or None,
            )
            backup_path = self.document.write(gamestate, target_path=target_path, make_backup=True)
        except Exception as exc:
            messagebox.showerror("保存失败", str(exc))
            self.status_var.set("保存失败。")
            return

        backup_text = f" 备份：{backup_path.name}" if backup_path else ""
        self.status_var.set(f"已保存：{target_path}{backup_text}")
        self.dirty = False
        self.refresh_saves()
        self.load_save(target_path)

    def mark_dirty(self) -> None:
        self.dirty = True
        if self.document:
            self.status_var.set(f"有未保存修改：{self.document.path.name}")


class SaveEditorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.config = load_config()
        self.ui_language = self.config.get("ui_language", "zh")
        if self.ui_language not in UI_TEXT:
            self.ui_language = "zh"

        save_dirs = discover_save_dirs()
        game_dirs = discover_game_dirs()
        configured_save = Path(self.config["save_dir"]) if self.config.get("save_dir") else None
        configured_game = Path(self.config["game_dir"]) if self.config.get("game_dir") else None

        self.save_dir_var = tk.StringVar(
            value=str(configured_save if configured_save and configured_save.exists() else (save_dirs[0] if save_dirs else DEFAULT_SAVE_DIR))
        )
        self.game_dir_var = tk.StringVar(
            value=str(configured_game if configured_game and configured_game.exists() else (game_dirs[0] if game_dirs else DEFAULT_GAME_DIRS[0]))
        )
        self.language_var = tk.StringVar(value="中文" if self.ui_language == "zh" else "English")
        self.status_var = tk.StringVar(value="")
        self.search_system_var = tk.StringVar()
        self.search_achievement_var = tk.StringVar()
        self.ironman_var = tk.StringVar(value="")
        self.cheated_on_save_var = tk.StringVar(value="")
        self.system_x_var = tk.StringVar()
        self.system_y_var = tk.StringVar()
        self.system_name_var = tk.StringVar(value="")
        self.system_id_var = tk.StringVar(value="")
        self.system_star_class_var = tk.StringVar()
        self.system_initializer_var = tk.StringVar()
        self.dx_var = tk.StringVar(value="0")
        self.dy_var = tk.StringVar(value="0")
        self.nearest_count_var = tk.StringVar(value="3")
        self.map_label_mode_var = tk.StringVar(value=self.t("label_both"))
        self.object_system_var = tk.StringVar(value="")
        self.object_name_var = tk.StringVar(value="")
        self.object_id_var = tk.StringVar(value="")
        self.object_x_var = tk.StringVar()
        self.object_y_var = tk.StringVar()
        self.object_orbit_var = tk.StringVar()

        self.document: Optional[SaveDocument] = None
        self.achievement_defs: List[AchievementDef] = []
        self.achievement_defs_by_id: Dict[int, AchievementDef] = {}
        self.current_achievement_ids: Set[int] = set()
        self.game_localisation: Dict[str, str] = {}
        self.english_localisation: Dict[str, str] = {}
        self.performance_entries: List[CountryPerformanceEntry] = []
        self.colony_entries: Dict[int, ColonyEntry] = {}
        self.performance_sort_column = "population"
        self.performance_sort_reverse = True
        self.system_values: Dict[int, Tuple[float, float]] = {}
        self.system_star_class_values: Dict[int, str] = {}
        self.system_initializer_values: Dict[int, str] = {}
        self.system_flags_text_values: Dict[int, str] = {}
        self.system_lanes: Dict[int, List[int]] = {}
        self.lane_dirty_ids: Set[int] = set()
        self.planet_values: Dict[int, Tuple[float, float]] = {}
        self.planet_orbit_values: Dict[int, str] = {}
        self.selected_system_id: Optional[int] = None
        self.selected_planet_id: Optional[int] = None
        self.dragging_system_id: Optional[int] = None
        self.dragging_planet_id: Optional[int] = None
        self.panning_map = False
        self.last_pan_xy: Optional[Tuple[int, int]] = None
        self.map_pan_x = 0.0
        self.map_pan_y = 0.0
        self.map_zoom = 1.0
        self.map_transform = (1.0, 0.0, 0.0, 0.0, 0.0)
        self.object_zoom = 1.0
        self.object_transform = (1.0, 0.0, 0.0)
        self.hover_after_id: Optional[str] = None
        self.hover_system_id: Optional[int] = None
        self.tooltip_items: List[int] = []
        self.dirty = False
        self.root_frame: Optional[ttk.Frame] = None

        self.load_game_data(show_status=False)
        self.build_ui()
        self.refresh_saves()

    def t(self, key: str, **kwargs: object) -> str:
        text = UI_TEXT.get(self.ui_language, UI_TEXT["zh"]).get(key, key)
        return text.format(**kwargs) if kwargs else text

    def game_language(self) -> str:
        return GAME_LOCALE_BY_UI.get(self.ui_language, "simp_chinese")

    def persist_config(self) -> None:
        self.config.update(
            {
                "ui_language": self.ui_language,
                "save_dir": self.save_dir_var.get(),
                "game_dir": self.game_dir_var.get(),
            }
        )
        save_config(self.config)

    def build_ui(self) -> None:
        if self.root_frame is not None:
            self.root_frame.destroy()
        self.root.title(self.t("app_title"))
        self.root.geometry("1280x820")
        self.root.minsize(1040, 680)

        self.root_frame = ttk.Frame(self.root, padding=8)
        self.root_frame.pack(fill=tk.BOTH, expand=True)

        path_frame = ttk.Frame(self.root_frame)
        path_frame.pack(fill=tk.X)
        ttk.Label(path_frame, text=self.t("save_dir")).grid(row=0, column=0, sticky=tk.W, padx=(0, 6), pady=2)
        ttk.Entry(path_frame, textvariable=self.save_dir_var).grid(row=0, column=1, sticky=tk.EW, pady=2)
        ttk.Button(path_frame, text=self.t("browse"), command=self.browse_save_dir).grid(row=0, column=2, padx=4, pady=2)
        ttk.Button(path_frame, text=self.t("refresh_saves"), command=self.refresh_saves).grid(row=0, column=3, padx=4, pady=2)

        ttk.Label(path_frame, text=self.t("game_dir")).grid(row=1, column=0, sticky=tk.W, padx=(0, 6), pady=2)
        ttk.Entry(path_frame, textvariable=self.game_dir_var).grid(row=1, column=1, sticky=tk.EW, pady=2)
        ttk.Button(path_frame, text=self.t("browse"), command=self.browse_game_dir).grid(row=1, column=2, padx=4, pady=2)
        ttk.Button(path_frame, text=self.t("reload_data"), command=lambda: self.load_game_data(show_status=True)).grid(
            row=1, column=3, padx=4, pady=2
        )

        ttk.Label(path_frame, text=self.t("language")).grid(row=2, column=0, sticky=tk.W, padx=(0, 6), pady=2)
        lang_combo = ttk.Combobox(path_frame, textvariable=self.language_var, values=("中文", "English"), width=12, state="readonly")
        lang_combo.grid(row=2, column=1, sticky=tk.W, pady=2)
        lang_combo.bind("<<ComboboxSelected>>", lambda _event: self.change_language())
        ttk.Button(path_frame, text=self.t("auto_find"), command=self.auto_find_paths).grid(row=2, column=2, padx=4, pady=2)
        path_frame.columnconfigure(1, weight=1)

        main_pane = ttk.Panedwindow(self.root_frame, orient=tk.HORIZONTAL)
        main_pane.pack(fill=tk.BOTH, expand=True, pady=(8, 6))
        saves_frame = ttk.Frame(main_pane)
        main_pane.add(saves_frame, weight=1)
        editor_frame = ttk.Frame(main_pane)
        main_pane.add(editor_frame, weight=4)

        ttk.Label(saves_frame, text=self.t("save_files")).pack(anchor=tk.W)
        self.saves_tree = ttk.Treeview(saves_frame, columns=("date", "size", "path"), show="headings", selectmode="browse", height=18)
        for column, title, width, anchor in [
            ("date", self.t("modified"), 135, tk.W),
            ("size", self.t("size"), 80, tk.E),
            ("path", self.t("path"), 300, tk.W),
        ]:
            self.saves_tree.heading(column, text=title)
            self.saves_tree.column(column, width=width, anchor=anchor)
        self.saves_tree.pack(fill=tk.BOTH, expand=True, pady=(4, 6))
        self.saves_tree.bind("<Double-1>", lambda _event: self.load_selected_save())

        save_buttons = ttk.Frame(saves_frame)
        save_buttons.pack(fill=tk.X)
        ttk.Button(save_buttons, text=self.t("load_selected"), command=self.load_selected_save).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(save_buttons, text=self.t("save_overwrite"), command=self.save_current).pack(side=tk.LEFT, padx=4)
        ttk.Button(save_buttons, text=self.t("save_as"), command=self.save_as).pack(side=tk.LEFT, padx=4)
        self.info_label = ttk.Label(saves_frame, textvariable=self.status_var, wraplength=390, justify=tk.LEFT)
        self.info_label.pack(fill=tk.X, pady=(8, 0))

        self.notebook = ttk.Notebook(editor_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        self.build_systems_tab()
        self.build_system_objects_tab()
        self.build_map_tab()
        self.build_performance_tab()
        self.build_achievements_tab()
        self.build_backups_tab()
        ttk.Label(self.root_frame, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W).pack(fill=tk.X)

        self.refresh_saves()
        self.refresh_backups()
        self.populate_systems()
        self.populate_system_objects()
        self.populate_map()
        self.populate_performance()
        self.populate_achievements()
        self.refresh_raw_achievement_text()

    def build_systems_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text=self.t("systems_tab"))
        top = ttk.Frame(tab)
        top.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(top, text=self.t("search_english")).pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.search_system_var, width=32).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text=self.t("clear"), command=lambda: self.search_system_var.set("")).pack(side=tk.LEFT)
        self.search_system_var.trace_add("write", lambda *_args: self.populate_systems())

        pane = ttk.Panedwindow(tab, orient=tk.HORIZONTAL)
        pane.pack(fill=tk.BOTH, expand=True)
        tree_frame = ttk.Frame(pane)
        pane.add(tree_frame, weight=4)
        self.systems_tree = ttk.Treeview(
            tree_frame,
            columns=("id", "save_name", "localized", "english", "match", "x", "y", "class", "init", "lanes", "planets", "flags"),
            show="headings",
            selectmode="extended",
        )
        for column, title, width, anchor in [
            ("id", self.t("id"), 55, tk.E),
            ("save_name", self.t("save_name"), 150, tk.W),
            ("localized", self.t("localized_name"), 160, tk.W),
            ("english", self.t("english_name"), 150, tk.W),
            ("match", self.t("search_match"), 190, tk.W),
            ("x", self.t("x"), 75, tk.E),
            ("y", self.t("y"), 75, tk.E),
            ("class", self.t("star_class"), 100, tk.W),
            ("init", self.t("initializer"), 120, tk.W),
            ("lanes", self.t("lanes"), 55, tk.E),
            ("planets", self.t("planets"), 55, tk.E),
            ("flags", self.t("flags"), 180, tk.W),
        ]:
            self.systems_tree.heading(column, text=title)
            self.systems_tree.column(column, width=width, anchor=anchor)
        yscroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.systems_tree.yview)
        self.systems_tree.configure(yscrollcommand=yscroll.set)
        self.systems_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        yscroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.systems_tree.bind("<<TreeviewSelect>>", lambda _event: self.on_system_selected())

        edit_frame = ttk.Frame(pane, padding=(10, 0, 0, 0))
        pane.add(edit_frame, weight=2)
        form = ttk.LabelFrame(edit_frame, text=self.t("current_system"), padding=8)
        form.pack(fill=tk.X)
        ttk.Label(form, textvariable=self.system_name_var, font=("", 11, "bold")).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 8))
        for row, (label, var) in enumerate(
            [
                (self.t("id"), self.system_id_var),
                (self.t("x"), self.system_x_var),
                (self.t("y"), self.system_y_var),
                (self.t("star_class"), self.system_star_class_var),
                (self.t("initializer"), self.system_initializer_var),
            ],
            start=1,
        ):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky=tk.W, pady=2)
            ttk.Entry(form, textvariable=var, width=22).grid(row=row, column=1, sticky=tk.EW, pady=2)
        ttk.Button(form, text=self.t("apply_system"), command=self.apply_current_system).grid(row=6, column=0, columnspan=2, sticky=tk.EW, pady=(8, 2))
        form.columnconfigure(1, weight=1)

        flags_frame = ttk.LabelFrame(edit_frame, text=self.t("flags_raw"), padding=8)
        flags_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        self.flags_text = scrolledtext.ScrolledText(flags_frame, height=8, wrap=tk.NONE)
        self.flags_text.pack(fill=tk.BOTH, expand=True)

        detail_frame = ttk.LabelFrame(edit_frame, text=self.t("system_details"), padding=8)
        detail_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        self.system_detail_text = scrolledtext.ScrolledText(detail_frame, height=8, wrap=tk.WORD)
        self.system_detail_text.pack(fill=tk.BOTH, expand=True)
        self.system_detail_text.configure(state=tk.DISABLED)

        batch = ttk.LabelFrame(edit_frame, text=self.t("batch_offset"), padding=8)
        batch.pack(fill=tk.X, pady=(10, 0))
        ttk.Label(batch, text="dX").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Entry(batch, textvariable=self.dx_var, width=12).grid(row=0, column=1, sticky=tk.W, pady=2)
        ttk.Label(batch, text="dY").grid(row=1, column=0, sticky=tk.W, pady=2)
        ttk.Entry(batch, textvariable=self.dy_var, width=12).grid(row=1, column=1, sticky=tk.W, pady=2)
        ttk.Button(batch, text=self.t("offset_selected"), command=lambda: self.offset_systems(selected_only=True)).grid(row=2, column=0, columnspan=2, sticky=tk.EW, pady=(8, 2))
        ttk.Button(batch, text=self.t("offset_all"), command=lambda: self.offset_systems(selected_only=False)).grid(row=3, column=0, columnspan=2, sticky=tk.EW, pady=2)
        ttk.Label(edit_frame, text=self.t("system_note"), wraplength=340, justify=tk.LEFT).pack(fill=tk.X, pady=(10, 0))

    def build_system_objects_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text=self.t("system_objects_tab"))

        controls = ttk.Frame(tab)
        controls.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(controls, text=self.t("selected_system")).pack(side=tk.LEFT)
        ttk.Label(controls, textvariable=self.object_system_var, font=("", 10, "bold")).pack(side=tk.LEFT, padx=(6, 18))
        ttk.Button(controls, text=self.t("fit_objects"), command=self.fit_system_objects).pack(side=tk.LEFT)
        ttk.Label(controls, text=self.t("objects_tip"), wraplength=760, justify=tk.LEFT).pack(side=tk.LEFT, padx=(12, 0), fill=tk.X, expand=True)

        pane = ttk.Panedwindow(tab, orient=tk.HORIZONTAL)
        pane.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(pane)
        pane.add(left, weight=2)
        self.objects_tree = ttk.Treeview(
            left,
            columns=("id", "name", "english", "class", "orbit", "x", "y", "owner"),
            show="headings",
            selectmode="browse",
        )
        for column, title, width, anchor in [
            ("id", self.t("id"), 65, tk.E),
            ("name", self.t("object_name"), 145, tk.W),
            ("english", self.t("english_name"), 145, tk.W),
            ("class", self.t("object_class"), 115, tk.W),
            ("orbit", self.t("orbit"), 70, tk.E),
            ("x", self.t("x"), 75, tk.E),
            ("y", self.t("y"), 75, tk.E),
            ("owner", self.t("owner"), 70, tk.E),
        ]:
            self.objects_tree.heading(column, text=title)
            self.objects_tree.column(column, width=width, anchor=anchor)
        object_scroll = ttk.Scrollbar(left, orient=tk.VERTICAL, command=self.objects_tree.yview)
        self.objects_tree.configure(yscrollcommand=object_scroll.set)
        self.objects_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        object_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.objects_tree.bind("<<TreeviewSelect>>", lambda _event: self.on_object_selected())

        right = ttk.Frame(pane, padding=(10, 0, 0, 0))
        pane.add(right, weight=3)
        self.objects_canvas = tk.Canvas(right, bg="#0d1117", highlightthickness=1, highlightbackground="#30363d")
        self.objects_canvas.pack(fill=tk.BOTH, expand=True)
        self.objects_canvas.bind("<Configure>", lambda _event: self.populate_system_objects_canvas())
        self.objects_canvas.bind("<Enter>", lambda _event: self.objects_canvas.focus_set())
        self.objects_canvas.bind("<ButtonPress-1>", self.on_object_canvas_press)
        self.objects_canvas.bind("<B1-Motion>", self.on_object_canvas_drag)
        self.objects_canvas.bind("<ButtonRelease-1>", self.on_object_canvas_release)
        self.objects_canvas.bind("<MouseWheel>", self.on_object_canvas_zoom)
        self.objects_canvas.configure(takefocus=True)

        form = ttk.LabelFrame(right, text=self.t("selected_object"), padding=8)
        form.pack(fill=tk.X, pady=(8, 0))
        ttk.Label(form, textvariable=self.object_name_var, font=("", 10, "bold")).grid(row=0, column=0, columnspan=4, sticky=tk.W, pady=(0, 6))
        for row, (label, var) in enumerate(
            [
                (self.t("id"), self.object_id_var),
                (self.t("x"), self.object_x_var),
                (self.t("y"), self.object_y_var),
                (self.t("orbit"), self.object_orbit_var),
            ],
            start=1,
        ):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky=tk.W, pady=2)
            ttk.Entry(form, textvariable=var, width=18).grid(row=row, column=1, sticky=tk.EW, pady=2)
        ttk.Button(form, text=self.t("apply_object"), command=self.apply_current_object).grid(row=5, column=0, columnspan=2, sticky=tk.EW, pady=(8, 0))
        form.columnconfigure(1, weight=1)

    def build_map_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text=self.t("map_tab"))
        controls = ttk.Frame(tab)
        controls.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(controls, text=self.t("canvas_tip")).pack(side=tk.LEFT)
        ttk.Label(controls, text=self.t("map_label_mode")).pack(side=tk.LEFT, padx=(18, 4))
        self.map_label_combo = ttk.Combobox(
            controls,
            textvariable=self.map_label_mode_var,
            values=(self.t("label_none"), self.t("label_local"), self.t("label_english"), self.t("label_both")),
            width=14,
            state="readonly",
        )
        if self.map_label_mode_var.get() not in self.map_label_combo["values"]:
            self.map_label_mode_var.set(self.t("label_both"))
        self.map_label_combo.pack(side=tk.LEFT)
        self.map_label_combo.bind("<<ComboboxSelected>>", lambda _event: self.populate_map())
        ttk.Button(controls, text=self.t("fit_all"), command=self.fit_map_all).pack(side=tk.LEFT, padx=(10, 4))
        ttk.Button(controls, text=self.t("center_selected"), command=self.center_map_on_selected).pack(side=tk.LEFT, padx=4)
        ttk.Label(controls, text=self.t("nearest_count")).pack(side=tk.LEFT, padx=(18, 4))
        ttk.Entry(controls, textvariable=self.nearest_count_var, width=5).pack(side=tk.LEFT)
        ttk.Button(controls, text=self.t("regenerate_lanes"), command=self.regenerate_selected_lanes).pack(side=tk.LEFT, padx=8)
        ttk.Label(tab, text=self.t("map_pan_tip")).pack(anchor=tk.W, pady=(0, 4))
        self.system_canvas = tk.Canvas(tab, bg="#0d1117", highlightthickness=1, highlightbackground="#30363d")
        self.system_canvas.pack(fill=tk.BOTH, expand=True)
        self.system_canvas.bind("<Configure>", lambda _event: self.populate_map())
        self.system_canvas.bind("<Enter>", lambda _event: self.system_canvas.focus_set())
        self.system_canvas.bind("<ButtonPress-1>", self.on_map_press)
        self.system_canvas.bind("<B1-Motion>", self.on_map_drag)
        self.system_canvas.bind("<ButtonRelease-1>", self.on_map_release)
        self.system_canvas.bind("<ButtonPress-2>", self.on_map_pan_press)
        self.system_canvas.bind("<B2-Motion>", self.on_map_pan_drag)
        self.system_canvas.bind("<ButtonRelease-2>", self.on_map_pan_release)
        self.system_canvas.bind("<ButtonPress-3>", self.on_map_pan_press)
        self.system_canvas.bind("<B3-Motion>", self.on_map_pan_drag)
        self.system_canvas.bind("<ButtonRelease-3>", self.on_map_pan_release)
        self.system_canvas.bind("<MouseWheel>", self.on_map_zoom)
        self.system_canvas.bind("<Motion>", self.on_map_motion)
        self.system_canvas.bind("<Leave>", self.on_map_leave)
        self.system_canvas.bind("<KeyPress>", self.on_map_key)
        self.system_canvas.configure(takefocus=True)

    def build_performance_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text=self.t("performance_tab"))

        controls = ttk.Frame(tab)
        controls.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(controls, text=self.t("analyze_performance"), command=self.analyze_performance).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(controls, text=self.t("performance_note"), wraplength=760, justify=tk.LEFT).pack(side=tk.LEFT, fill=tk.X, expand=True)

        pane = ttk.Panedwindow(tab, orient=tk.HORIZONTAL)
        pane.pack(fill=tk.BOTH, expand=True)

        tree_frame = ttk.Frame(pane)
        pane.add(tree_frame, weight=4)
        self.performance_tree = ttk.Treeview(
            tree_frame,
            columns=("id", "country", "english", "type", "colonies", "population", "fleets", "megastructures"),
            show="headings",
            selectmode="browse",
        )
        for column, title, width, anchor in [
            ("id", self.t("id"), 70, tk.E),
            ("country", self.t("country"), 190, tk.W),
            ("english", self.t("english_name"), 190, tk.W),
            ("type", self.t("country_type"), 120, tk.W),
            ("colonies", self.t("colonies"), 80, tk.E),
            ("population", self.t("population"), 105, tk.E),
            ("fleets", self.t("fleets"), 80, tk.E),
            ("megastructures", self.t("megastructures"), 90, tk.E),
        ]:
            self.performance_tree.heading(column, text=title, command=lambda col=column: self.sort_performance(col))
            self.performance_tree.column(column, width=width, anchor=anchor)
        scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.performance_tree.yview)
        self.performance_tree.configure(yscrollcommand=scroll.set)
        self.performance_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.performance_tree.bind("<<TreeviewSelect>>", lambda _event: self.on_performance_country_selected())

        detail_frame = ttk.LabelFrame(pane, text=self.t("performance_details"), padding=8)
        pane.add(detail_frame, weight=2)
        self.performance_detail_text = scrolledtext.ScrolledText(detail_frame, height=12, wrap=tk.WORD)
        self.performance_detail_text.pack(fill=tk.BOTH, expand=True)
        self.performance_detail_text.insert(tk.END, self.t("performance_no_data"))
        self.performance_detail_text.configure(state=tk.DISABLED)

    def build_achievements_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text=self.t("achievements_tab"))
        top = ttk.Frame(tab)
        top.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(top, text="ironman").pack(side=tk.LEFT)
        self.ironman_combo = ttk.Combobox(top, textvariable=self.ironman_var, values=("yes", "no"), width=8, state="readonly")
        self.ironman_combo.pack(side=tk.LEFT, padx=6)
        self.ironman_combo.bind("<<ComboboxSelected>>", lambda _event: self.mark_dirty())
        ttk.Label(top, text=self.t("cheated_on_save")).pack(side=tk.LEFT, padx=(16, 0))
        self.cheat_combo = ttk.Combobox(top, textvariable=self.cheated_on_save_var, values=("yes", "no"), width=8, state="readonly")
        self.cheat_combo.pack(side=tk.LEFT, padx=6)
        self.cheat_combo.bind("<<ComboboxSelected>>", lambda _event: self.mark_dirty())
        ttk.Label(top, text=self.t("search")).pack(side=tk.LEFT, padx=(16, 0))
        ttk.Entry(top, textvariable=self.search_achievement_var, width=34).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text=self.t("clear"), command=lambda: self.search_achievement_var.set("")).pack(side=tk.LEFT)
        self.search_achievement_var.trace_add("write", lambda *_args: self.populate_achievements())

        pane = ttk.Panedwindow(tab, orient=tk.HORIZONTAL)
        pane.pack(fill=tk.BOTH, expand=True)
        tree_frame = ttk.Frame(pane)
        pane.add(tree_frame, weight=3)
        self.achievements_tree = ttk.Treeview(tree_frame, columns=("mark", "id", "key", "name"), show="headings", selectmode="extended")
        for column, title, width, anchor in [
            ("mark", self.t("enabled"), 65, tk.CENTER),
            ("id", self.t("id"), 65, tk.E),
            ("key", self.t("script_key"), 250, tk.W),
            ("name", self.t("name_desc"), 420, tk.W),
        ]:
            self.achievements_tree.heading(column, text=title)
            self.achievements_tree.column(column, width=width, anchor=anchor)
        scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.achievements_tree.yview)
        self.achievements_tree.configure(yscrollcommand=scroll.set)
        self.achievements_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.achievements_tree.bind("<Double-1>", lambda _event: self.toggle_selected_achievements())
        self.achievements_tree.bind("<space>", lambda _event: self.toggle_selected_achievements())

        right = ttk.Frame(pane, padding=(10, 0, 0, 0))
        pane.add(right, weight=2)
        buttons = ttk.LabelFrame(right, text=self.t("operations"), padding=8)
        buttons.pack(fill=tk.X)
        ttk.Button(buttons, text=self.t("toggle_selected"), command=self.toggle_selected_achievements).pack(fill=tk.X, pady=2)
        ttk.Button(buttons, text=self.t("select_all_achievements"), command=self.select_all_achievements).pack(fill=tk.X, pady=2)
        ttk.Button(buttons, text=self.t("clear_achievements"), command=self.clear_achievements).pack(fill=tk.X, pady=2)
        raw_frame = ttk.LabelFrame(right, text=self.t("raw_ids"), padding=8)
        raw_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        self.raw_achievements_text = scrolledtext.ScrolledText(raw_frame, height=12, wrap=tk.WORD)
        self.raw_achievements_text.pack(fill=tk.BOTH, expand=True)
        raw_buttons = ttk.Frame(raw_frame)
        raw_buttons.pack(fill=tk.X, pady=(6, 0))
        ttk.Button(raw_buttons, text=self.t("refresh_from_checks"), command=self.refresh_raw_achievement_text).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(raw_buttons, text=self.t("apply_from_text"), command=self.apply_raw_achievement_text).pack(side=tk.LEFT, padx=4)
        ttk.Label(right, text=self.t("ironman_note") + "\n" + self.t("cheat_note"), wraplength=390, justify=tk.LEFT).pack(fill=tk.X, pady=(10, 0))

    def build_backups_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text=self.t("backups_tab"))

        buttons = ttk.Frame(tab)
        buttons.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(buttons, text=self.t("refresh_backups"), command=self.refresh_backups).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(buttons, text=self.t("restore_backup"), command=self.restore_selected_backup).pack(side=tk.LEFT, padx=6)
        ttk.Button(buttons, text=self.t("delete_backup"), command=self.delete_selected_backup).pack(side=tk.LEFT, padx=6)

        self.backup_tree = ttk.Treeview(
            tab,
            columns=("date", "size", "original", "backup"),
            show="headings",
            selectmode="browse",
        )
        for column, title, width, anchor in [
            ("date", self.t("modified"), 150, tk.W),
            ("size", self.t("size"), 90, tk.E),
            ("original", self.t("original_save"), 240, tk.W),
            ("backup", self.t("backup_file"), 520, tk.W),
        ]:
            self.backup_tree.heading(column, text=title)
            self.backup_tree.column(column, width=width, anchor=anchor)
        scroll = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=self.backup_tree.yview)
        self.backup_tree.configure(yscrollcommand=scroll.set)
        self.backup_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def change_language(self) -> None:
        self.ui_language = "zh" if self.language_var.get() == "中文" else "en"
        self.persist_config()
        self.load_game_data(show_status=False)
        self.build_ui()

    def auto_find_paths(self) -> None:
        save_dirs = discover_save_dirs()
        game_dirs = discover_game_dirs()
        if save_dirs:
            self.save_dir_var.set(str(save_dirs[0]))
        if game_dirs:
            self.game_dir_var.set(str(game_dirs[0]))
        self.persist_config()
        self.load_game_data(show_status=False)
        self.refresh_saves()
        self.status_var.set(self.t("paths_found", save_dir=self.save_dir_var.get(), game_dir=self.game_dir_var.get()))

    def browse_save_dir(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.save_dir_var.get() or str(Path.home()))
        if selected:
            self.save_dir_var.set(selected)
            self.persist_config()
            self.refresh_saves()

    def browse_game_dir(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.game_dir_var.get() or str(Path.home()))
        if selected:
            self.game_dir_var.set(selected)
            self.persist_config()
            self.load_game_data(show_status=True)

    def load_game_data(self, show_status: bool) -> None:
        game_dir = Path(self.game_dir_var.get()).expanduser()
        self.game_localisation = load_game_localisation(game_dir, self.game_language())
        self.english_localisation = load_game_localisation(game_dir, "english")
        self.achievement_defs = load_achievement_defs(game_dir)
        self.achievement_defs_by_id = {item.achievement_id: item for item in self.achievement_defs}
        self.persist_config()
        if show_status:
            if self.achievement_defs:
                self.status_var.set(self.t("achievement_defs_loaded", count=len(self.achievement_defs), loc_count=len(self.game_localisation)))
            else:
                self.status_var.set(self.t("achievement_defs_missing"))
        if hasattr(self, "systems_tree"):
            self.populate_systems()
        if hasattr(self, "system_canvas"):
            self.populate_map()
        if hasattr(self, "objects_tree"):
            self.populate_system_objects()
        if hasattr(self, "achievements_tree"):
            self.populate_achievements()
        if hasattr(self, "performance_tree"):
            self.populate_performance()

    def refresh_saves(self) -> None:
        if not hasattr(self, "saves_tree"):
            return
        self.saves_tree.delete(*self.saves_tree.get_children())
        save_dir = Path(self.save_dir_var.get()).expanduser()
        if not save_dir.exists():
            self.status_var.set(self.t("save_dir_missing", path=save_dir))
            return
        saves = sorted(save_dir.rglob("*.sav"), key=lambda item: item.stat().st_mtime, reverse=True)
        for path in saves:
            stat = path.stat()
            modified = _dt.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            size = f"{stat.st_size / 1024:.0f} KB"
            rel = str(path.relative_to(save_dir))
            self.saves_tree.insert("", tk.END, iid=str(path), values=(modified, size, rel))
        self.status_var.set(self.t("found_saves", count=len(saves)))

    def backup_paths(self) -> List[Path]:
        save_dir = Path(self.save_dir_var.get()).expanduser()
        if not save_dir.exists():
            return []
        return sorted(save_dir.rglob("*.sav.bak_*"), key=lambda item: item.stat().st_mtime, reverse=True)

    def original_path_for_backup(self, backup_path: Path) -> Path:
        original_name = backup_path.name.split(".bak_", 1)[0]
        return backup_path.with_name(original_name)

    def refresh_backups(self) -> None:
        if not hasattr(self, "backup_tree"):
            return
        self.backup_tree.delete(*self.backup_tree.get_children())
        save_dir = Path(self.save_dir_var.get()).expanduser()
        for path in self.backup_paths():
            stat = path.stat()
            modified = _dt.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            size = f"{stat.st_size / 1024:.0f} KB"
            original = self.original_path_for_backup(path)
            try:
                rel_backup = str(path.relative_to(save_dir))
            except ValueError:
                rel_backup = str(path)
            self.backup_tree.insert("", tk.END, iid=str(path), values=(modified, size, original.name, rel_backup))

    def selected_backup_path(self) -> Optional[Path]:
        selection = self.backup_tree.selection() if hasattr(self, "backup_tree") else ()
        if not selection:
            messagebox.showinfo(self.t("app_title"), self.t("no_backup_selected"))
            return None
        path = Path(selection[0])
        if not path.exists():
            self.refresh_backups()
            messagebox.showinfo(self.t("app_title"), self.t("no_backup_selected"))
            return None
        return path

    def restore_selected_backup(self) -> None:
        backup_path = self.selected_backup_path()
        if not backup_path:
            return
        original_path = self.original_path_for_backup(backup_path)
        if not messagebox.askyesno(self.t("app_title"), self.t("confirm_restore_backup")):
            return
        if original_path.exists():
            stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            pre_restore = original_path.with_name(f"{original_path.name}.pre_restore_{stamp}")
            shutil.copy2(original_path, pre_restore)
        shutil.copy2(backup_path, original_path)
        self.status_var.set(self.t("backup_restored", path=original_path))
        self.refresh_saves()
        self.refresh_backups()
        if self.document and self.document.path.resolve() == original_path.resolve():
            self.load_save(original_path)

    def delete_selected_backup(self) -> None:
        backup_path = self.selected_backup_path()
        if not backup_path:
            return
        if not messagebox.askyesno(self.t("app_title"), self.t("confirm_delete_backup")):
            return
        backup_path.unlink()
        self.refresh_backups()

    def load_selected_save(self) -> None:
        selection = self.saves_tree.selection()
        if not selection:
            messagebox.showinfo(self.t("app_title"), self.t("select_save_first"))
            return
        self.load_save(Path(selection[0]))

    def load_save(self, path: Path) -> None:
        if self.dirty and not messagebox.askyesno(self.t("app_title"), self.t("unsaved_prompt")):
            return
        try:
            self.document = SaveDocument.load(path)
        except Exception as exc:
            messagebox.showerror(self.t("load_failed"), str(exc))
            return
        self.system_values = {system.system_id: (system.x, system.y) for system in self.document.systems}
        self.system_star_class_values = {system.system_id: system.star_class for system in self.document.systems}
        self.system_initializer_values = {system.system_id: system.initializer for system in self.document.systems}
        self.system_flags_text_values = {system.system_id: system.flags_text for system in self.document.systems}
        self.system_lanes = {system.system_id: list(system.hyperlane_targets) for system in self.document.systems}
        self.planet_values = {planet.planet_id: (planet.x, planet.y) for planet in self.document.planets.values()}
        self.planet_orbit_values = {planet.planet_id: planet.orbit for planet in self.document.planets.values()}
        self.lane_dirty_ids.clear()
        self.current_achievement_ids = set(self.document.achievement_ids)
        self.performance_entries = []
        self.colony_entries = {}
        self.ironman_var.set(self.document.ironman_value or "")
        self.cheated_on_save_var.set(self.document.cheated_on_save_value or "")
        self.selected_system_id = None
        self.selected_planet_id = None
        self.map_zoom = 1.0
        self.object_zoom = 1.0
        self.map_pan_x = 0.0
        self.map_pan_y = 0.0
        self.dirty = False
        self.populate_systems()
        self.populate_system_objects()
        self.populate_map()
        self.populate_performance()
        self.populate_achievements()
        self.refresh_raw_achievement_text()
        meta = self.document.meta_fields
        self.status_var.set(
            self.t(
                "loaded_summary",
                file=path.name,
                empire=meta.get("name", "(unknown)"),
                date=meta.get("date", "(unknown)"),
                version=meta.get("version", "(unknown)"),
                systems=len(self.document.systems),
                achievements=len(self.current_achievement_ids),
                ironman=self.document.ironman_value or "(missing)",
            )
        )

    def country_name_is_placeholder(self, key: str) -> bool:
        stripped = key.strip()
        lowered = stripped.lower()
        return (
            not stripped
            or stripped.isdigit()
            or (stripped.startswith("%") and stripped.endswith("%"))
            or lowered in {"adjective", "name", "root.getname", "prevprev.getname", "prev.getname", "from.getname"}
        )

    def country_display_name(self, entry: CountryPerformanceEntry, english: bool = False) -> str:
        mapping = self.english_localisation if english else self.game_localisation
        if entry.name_key and not self.country_name_is_placeholder(entry.name_key):
            primary = resolve_localisation_value(mapping, entry.name_key, clean_stellaris_name(entry.name_key))
            if primary and not self.country_name_is_placeholder(primary):
                return primary

        parts: List[str] = []
        seen: Set[str] = set()
        for key in entry.name_candidates:
            if self.country_name_is_placeholder(key):
                continue
            value = resolve_localisation_value(mapping, key, clean_stellaris_name(key)).strip()
            if not value or self.country_name_is_placeholder(value):
                continue
            normalized = value.casefold()
            if normalized in seen:
                continue
            seen.add(normalized)
            parts.append(value)
            if len(parts) >= 3:
                break
        if parts:
            return " / ".join(parts)
        return clean_stellaris_name(entry.name_key) if entry.name_key else f"Country {entry.country_id}"

    def analyze_performance(self) -> None:
        if not self.document:
            messagebox.showinfo(self.t("app_title"), self.t("no_save_loaded"))
            return
        self.status_var.set(self.t("performance_running"))
        self.root.update_idletasks()
        try:
            colonies = parse_colonies(self.document.gamestate)
            entries = parse_country_performance(self.document.gamestate, colonies)
        except Exception as exc:
            messagebox.showerror(self.t("performance_failed"), str(exc))
            return

        self.colony_entries = colonies
        self.performance_entries = entries
        self.populate_performance()
        if self.performance_entries and hasattr(self, "performance_tree"):
            first = self.performance_tree.get_children()
            if first:
                self.performance_tree.selection_set(first[0])
                self.performance_tree.see(first[0])
                self.on_performance_country_selected()

        total_colonies = sum(len(entry.colony_ids) for entry in self.performance_entries)
        total_population = sum(entry.population for entry in self.performance_entries)
        total_fleets = sum(len(entry.fleet_ids) for entry in self.performance_entries)
        total_megastructures = sum(len(entry.megastructure_ids) for entry in self.performance_entries)
        self.status_var.set(
            self.t(
                "performance_done",
                countries=len(self.performance_entries),
                colonies=format_integer(total_colonies),
                population=format_integer(total_population),
                fleets=format_integer(total_fleets),
                megastructures=format_integer(total_megastructures),
            )
        )

    def sort_performance(self, column: str) -> None:
        if self.performance_sort_column == column:
            self.performance_sort_reverse = not self.performance_sort_reverse
        else:
            self.performance_sort_column = column
            self.performance_sort_reverse = column in {"colonies", "population", "fleets", "megastructures"}
        self.populate_performance()

    def performance_sort_key(self, entry: CountryPerformanceEntry) -> object:
        column = self.performance_sort_column
        if column == "id":
            return entry.country_id
        if column == "country":
            return self.country_display_name(entry).casefold()
        if column == "english":
            return self.country_display_name(entry, english=True).casefold()
        if column == "type":
            return entry.country_type.casefold()
        if column == "colonies":
            return len(entry.colony_ids)
        if column == "population":
            return entry.population
        if column == "fleets":
            return len(entry.fleet_ids)
        if column == "megastructures":
            return len(entry.megastructure_ids)
        return entry.population

    def populate_performance(self) -> None:
        if not hasattr(self, "performance_tree"):
            return
        self.performance_tree.delete(*self.performance_tree.get_children())
        if not self.performance_entries:
            self.set_performance_detail(self.t("performance_no_data"))
            return

        entries = sorted(self.performance_entries, key=self.performance_sort_key, reverse=self.performance_sort_reverse)
        for entry in entries:
            self.performance_tree.insert(
                "",
                tk.END,
                iid=str(entry.country_id),
                values=(
                    entry.country_id,
                    self.country_display_name(entry),
                    self.country_display_name(entry, english=True),
                    entry.country_type or "(none)",
                    format_integer(len(entry.colony_ids)),
                    format_integer(entry.population),
                    format_integer(len(entry.fleet_ids)),
                    format_integer(len(entry.megastructure_ids)),
                ),
            )

    def set_performance_detail(self, text: str) -> None:
        if not hasattr(self, "performance_detail_text"):
            return
        self.performance_detail_text.configure(state=tk.NORMAL)
        self.performance_detail_text.delete("1.0", tk.END)
        self.performance_detail_text.insert(tk.END, text)
        self.performance_detail_text.configure(state=tk.DISABLED)

    def on_performance_country_selected(self) -> None:
        if not hasattr(self, "performance_tree"):
            return
        selection = self.performance_tree.selection()
        if not selection:
            return
        country_id = int(selection[0])
        entry = next((item for item in self.performance_entries if item.country_id == country_id), None)
        if not entry:
            return

        planet_by_colony = {
            planet.colony_id: planet
            for planet in (self.document.planets.values() if self.document else [])
            if planet.colony_id is not None
        }
        lines = [
            f"{self.t('id')}: {entry.country_id}",
            f"{self.t('country')}: {self.country_display_name(entry)}",
            f"{self.t('english_name')}: {self.country_display_name(entry, english=True)}",
            f"{self.t('country_type')}: {entry.country_type or '(none)'}",
            f"{self.t('colonies')}: {format_integer(len(entry.colony_ids))}",
            f"{self.t('population')}: {format_integer(entry.population)}",
            f"{self.t('fleets')}: {format_integer(len(entry.fleet_ids))}",
            f"{self.t('megastructures')}: {format_integer(len(entry.megastructure_ids))}",
            "",
            f"{self.t('source_fields')}: owned_planets / colony.num_sapient_pops / owned_fleets / owned_megastructures",
            "",
            f"{self.t('colonies')}:",
        ]
        if not entry.colony_ids:
            lines.append("  (none)")
        else:
            for colony_id in entry.colony_ids[:80]:
                colony = self.colony_entries.get(colony_id)
                planet = planet_by_colony.get(colony_id)
                planet_name = "(unknown planet)"
                planet_id = ""
                if planet:
                    planet_name = resolve_localisation_value(self.game_localisation, planet.name_key, planet.name)
                    planet_id = f" planet={planet.planet_id}"
                population = colony.population if colony else 0
                lines.append(f"  colony={colony_id}{planet_id} | {planet_name} | {self.t('population')}={format_integer(population)}")
            if len(entry.colony_ids) > 80:
                lines.append(f"  ... {len(entry.colony_ids) - 80} more")
        self.set_performance_detail("\n".join(lines))

    def system_by_id(self, system_id: int) -> Optional[SystemEntry]:
        if not self.document:
            return None
        return next((system for system in self.document.systems if system.system_id == system_id), None)

    def localized_system_name(self, system: Optional[SystemEntry], english: bool = False) -> str:
        if not system:
            return "(missing)"
        mapping = self.english_localisation if english else self.game_localisation
        return resolve_localisation_value(mapping, system.name_key, system.name)

    def english_planet_name(self, planet: PlanetEntry) -> str:
        return resolve_localisation_value(self.english_localisation, planet.name_key, planet.name)

    def localized_planet_name(self, planet: PlanetEntry, english: bool = False) -> str:
        mapping = self.english_localisation if english else self.game_localisation
        return resolve_localisation_value(mapping, planet.name_key, planet.name)

    def localized_planet_class(self, planet: PlanetEntry) -> str:
        return resolve_localisation_value(self.game_localisation, planet.planet_class, planet.planet_class)

    def system_search_haystack(self, system: SystemEntry) -> str:
        terms: List[str] = [
            str(system.system_id),
            system.name,
            system.name_key,
            self.localized_system_name(system, english=True),
            self.system_star_class_values.get(system.system_id, system.star_class),
            self.system_initializer_values.get(system.system_id, system.initializer),
            " ".join(system.flags),
            self.system_flags_text_values.get(system.system_id, system.flags_text),
        ]
        if self.document:
            for planet_id in system.planet_ids:
                planet = self.document.planets.get(planet_id)
                if not planet:
                    continue
                terms.extend(
                    [
                        str(planet.planet_id),
                        planet.name,
                        planet.name_key,
                        self.english_planet_name(planet),
                        planet.planet_class,
                        resolve_localisation_value(self.english_localisation, planet.planet_class, planet.planet_class),
                        " ".join(planet.flags),
                        " ".join(planet.modifiers),
                        " ".join(planet.deposits),
                    ]
                )
        return " ".join(term for term in terms if term).lower()

    def matches_system_search(self, system: SystemEntry, query: str) -> bool:
        tokens = [token for token in query.lower().split() if token]
        if not tokens:
            return True
        haystack = self.system_search_haystack(system)
        return all(token in haystack for token in tokens)

    def search_hit_reasons(self, system: SystemEntry, query: str) -> List[str]:
        tokens = [token for token in query.lower().split() if token]
        if not tokens or not self.matches_system_search(system, query):
            return []

        reasons: List[str] = []

        def add_if_hit(label: str, value: str) -> None:
            if not value:
                return
            lower = value.lower()
            if any(token in lower for token in tokens):
                clean_value = " ".join(value.split())
                reasons.append(f"{label}: {clean_value[:100]}")

        add_if_hit("System name", system.name)
        add_if_hit("System key", system.name_key)
        add_if_hit("System English", self.localized_system_name(system, english=True))
        add_if_hit("System flags", " ".join(system.flags))
        add_if_hit("System raw flags", self.system_flags_text_values.get(system.system_id, system.flags_text))

        if self.document:
            for planet_id in system.planet_ids:
                planet = self.document.planets.get(planet_id)
                if not planet:
                    continue
                planet_label = f"Planet {planet.planet_id}"
                add_if_hit(f"{planet_label} name", self.english_planet_name(planet))
                add_if_hit(f"{planet_label} key", planet.name_key)
                add_if_hit(f"{planet_label} class", planet.planet_class)
                add_if_hit(
                    f"{planet_label} class name",
                    resolve_localisation_value(self.english_localisation, planet.planet_class, planet.planet_class),
                )
                add_if_hit(f"{planet_label} flags", " ".join(planet.flags))
                add_if_hit(f"{planet_label} modifiers", " ".join(planet.modifiers))
                add_if_hit(f"{planet_label} deposits", " ".join(planet.deposits))

        return reasons[:8]

    def search_hit_summary(self, system: SystemEntry, query: str) -> str:
        reasons = self.search_hit_reasons(system, query)
        if not reasons:
            return ""
        return "; ".join(reasons[:3])

    def populate_systems(self) -> None:
        if not hasattr(self, "systems_tree"):
            return
        self.systems_tree.delete(*self.systems_tree.get_children())
        if not self.document:
            return
        query = self.search_system_var.get().strip().lower()
        for system in self.document.systems:
            x_value, y_value = self.system_values.get(system.system_id, (system.x, system.y))
            star_class = self.system_star_class_values.get(system.system_id, system.star_class)
            initializer = self.system_initializer_values.get(system.system_id, system.initializer)
            local_name = self.localized_system_name(system)
            english_name = self.localized_system_name(system, english=True)
            flags = ", ".join(system.flags)
            if not self.matches_system_search(system, query):
                continue
            match_summary = self.search_hit_summary(system, query)
            self.systems_tree.insert(
                "",
                tk.END,
                iid=str(system.system_id),
                values=(
                    system.system_id,
                    system.name,
                    local_name,
                    english_name,
                    match_summary,
                    format_number(x_value),
                    format_number(y_value),
                    star_class,
                    initializer,
                    len(self.system_lanes.get(system.system_id, [])),
                    system.planets,
                    flags,
                ),
            )
        if self.selected_system_id is not None and self.systems_tree.exists(str(self.selected_system_id)):
            self.systems_tree.selection_set(str(self.selected_system_id))
            self.systems_tree.see(str(self.selected_system_id))

    def select_system(self, system_id: int, update_tree: bool = True) -> None:
        self.selected_system_id = system_id
        if update_tree and hasattr(self, "systems_tree") and self.systems_tree.exists(str(system_id)):
            self.systems_tree.selection_set(str(system_id))
            self.systems_tree.see(str(system_id))
        self.on_system_selected(force_id=system_id)
        self.populate_map()
        self.populate_system_objects()

    def on_system_selected(self, force_id: Optional[int] = None) -> None:
        if not self.document:
            return
        if force_id is not None:
            system_id = force_id
        else:
            selection = self.systems_tree.selection()
            if not selection:
                return
            system_id = int(selection[0])
        system = self.system_by_id(system_id)
        if not system:
            return
        self.selected_system_id = system_id
        x_value, y_value = self.system_values.get(system_id, (system.x, system.y))
        self.system_id_var.set(str(system_id))
        self.system_name_var.set(f"{self.localized_system_name(system)} / {system.name_key or system.name}")
        self.system_x_var.set(format_number(x_value))
        self.system_y_var.set(format_number(y_value))
        self.system_star_class_var.set(self.system_star_class_values.get(system_id, system.star_class))
        self.system_initializer_var.set(self.system_initializer_values.get(system_id, system.initializer))
        if hasattr(self, "flags_text"):
            self.flags_text.delete("1.0", tk.END)
            self.flags_text.insert(tk.END, self.system_flags_text_values.get(system_id, system.flags_text).strip("\n"))
        self.update_system_details(system)
        if hasattr(self, "system_canvas"):
            self.populate_map()
        if hasattr(self, "objects_tree"):
            self.populate_system_objects()

    def update_system_details(self, system: SystemEntry) -> None:
        if not hasattr(self, "system_detail_text"):
            return
        lanes = self.system_lanes.get(system.system_id, system.hyperlane_targets)
        lane_names = []
        for target in lanes:
            target_system = self.system_by_id(target)
            lane_names.append(f"{target}: {self.localized_system_name(target_system)}")
        planet_lines = []
        if self.document:
            for planet_id in system.planet_ids:
                planet = self.document.planets.get(planet_id)
                if not planet:
                    planet_lines.append(f"  {planet_id}: (missing planet data)")
                    continue
                planet_name = resolve_localisation_value(self.game_localisation, planet.name_key, planet.name)
                planet_class = resolve_localisation_value(self.game_localisation, planet.planet_class, planet.planet_class)
                x_value, y_value = self.planet_values.get(planet.planet_id, (planet.x, planet.y))
                parts = [
                    f"  {planet_id}: {planet_name}",
                    f"class={planet_class or planet.planet_class or '(none)'}",
                    f"size={planet.planet_size or '(none)'}",
                    f"orbit={self.planet_orbit_values.get(planet.planet_id, planet.orbit) or '(none)'}",
                    f"pos=({format_number(x_value)}, {format_number(y_value)})",
                ]
                if planet.owner:
                    parts.append(f"owner={planet.owner}")
                if planet.controller:
                    parts.append(f"controller={planet.controller}")
                if planet.flags:
                    parts.append("flags=" + ", ".join(planet.flags))
                if planet.modifiers:
                    parts.append("modifiers=" + ", ".join(planet.modifiers))
                if planet.deposits:
                    parts.append("deposits=" + ", ".join(planet.deposits))
                planet_lines.append(" | ".join(parts))
        details = [
            f"Localization key: {system.name_key or '(none)'}",
            f"English: {self.localized_system_name(system, english=True)}",
            f"Main star: {self.main_star_summary(system)}",
            f"Star class: {self.system_star_class_values.get(system.system_id, system.star_class) or '(none)'}",
            f"Initializer: {self.system_initializer_values.get(system.system_id, system.initializer) or '(none)'}",
            f"Hyperlanes: {', '.join(lane_names) or '(none)'}",
            f"Flags: {', '.join(system.flags) or '(none)'}",
            f"Megastructures: {', '.join(sorted({entry.megastructure_type for entry in self.document.megastructures_by_system.get(system.system_id, [])})) if self.document else '(none)'}",
            f"Wormholes: {len(self.document.wormholes_by_system.get(system.system_id, [])) if self.document else 0}",
            f"Native/pre-FTL: {'yes' if self.system_has_native_life(system) else 'no'}",
        ]
        hits = self.search_hit_reasons(system, self.search_system_var.get().strip())
        if hits:
            details.extend(["Search hits:", "\n".join(f"  {hit}" for hit in hits)])
        details.extend(["Planets:", "\n".join(planet_lines) if planet_lines else "  (none)"])
        self.system_detail_text.configure(state=tk.NORMAL)
        self.system_detail_text.delete("1.0", tk.END)
        self.system_detail_text.insert(tk.END, "\n".join(details))
        self.system_detail_text.configure(state=tk.DISABLED)

    def planets_for_system(self, system_id: Optional[int]) -> List[PlanetEntry]:
        if not self.document or system_id is None:
            return []
        system = self.system_by_id(system_id)
        if not system:
            return []
        planets = [self.document.planets[planet_id] for planet_id in system.planet_ids if planet_id in self.document.planets]
        return sorted(planets, key=lambda item: (self.planet_orbit_radius(item), item.planet_id))

    def planet_orbit_radius(self, planet: PlanetEntry) -> float:
        orbit_value = self.planet_orbit_values.get(planet.planet_id, planet.orbit)
        try:
            value = abs(float(orbit_value))
            if value > 0:
                return value
        except ValueError:
            pass
        x_value, y_value = self.planet_values.get(planet.planet_id, (planet.x, planet.y))
        return (x_value * x_value + y_value * y_value) ** 0.5

    def populate_system_objects(self) -> None:
        if not hasattr(self, "objects_tree"):
            return
        self.objects_tree.delete(*self.objects_tree.get_children())
        if not self.document or self.selected_system_id is None:
            self.object_system_var.set("")
            self.selected_planet_id = None
            self.clear_object_form()
            self.populate_system_objects_canvas()
            return
        system = self.system_by_id(self.selected_system_id)
        self.object_system_var.set(f"{self.localized_system_name(system)} / {self.localized_system_name(system, english=True)}")
        planets = self.planets_for_system(self.selected_system_id)
        planet_ids = {planet.planet_id for planet in planets}
        if self.selected_planet_id not in planet_ids:
            self.selected_planet_id = planets[0].planet_id if planets else None
        for planet in planets:
            x_value, y_value = self.planet_values.get(planet.planet_id, (planet.x, planet.y))
            self.objects_tree.insert(
                "",
                tk.END,
                iid=str(planet.planet_id),
                values=(
                    planet.planet_id,
                    self.localized_planet_name(planet),
                    self.localized_planet_name(planet, english=True),
                    self.localized_planet_class(planet),
                    self.planet_orbit_values.get(planet.planet_id, planet.orbit),
                    format_number(x_value),
                    format_number(y_value),
                    planet.owner,
                ),
            )
        if self.selected_planet_id is not None and self.objects_tree.exists(str(self.selected_planet_id)):
            self.objects_tree.selection_set(str(self.selected_planet_id))
            self.objects_tree.see(str(self.selected_planet_id))
            self.update_object_form(self.document.planets[self.selected_planet_id])
        else:
            self.clear_object_form()
        self.populate_system_objects_canvas()

    def clear_object_form(self) -> None:
        self.object_name_var.set("")
        self.object_id_var.set("")
        self.object_x_var.set("")
        self.object_y_var.set("")
        self.object_orbit_var.set("")

    def update_object_form(self, planet: PlanetEntry) -> None:
        x_value, y_value = self.planet_values.get(planet.planet_id, (planet.x, planet.y))
        self.object_name_var.set(f"{self.localized_planet_name(planet)} / {planet.name_key or planet.name}")
        self.object_id_var.set(str(planet.planet_id))
        self.object_x_var.set(format_number(x_value))
        self.object_y_var.set(format_number(y_value))
        self.object_orbit_var.set(self.planet_orbit_values.get(planet.planet_id, planet.orbit))

    def on_object_selected(self) -> None:
        if not self.document or not hasattr(self, "objects_tree"):
            return
        selection = self.objects_tree.selection()
        if not selection:
            return
        planet_id = int(selection[0])
        self.select_planet(planet_id, update_tree=False)

    def select_planet(self, planet_id: int, update_tree: bool = True) -> None:
        if not self.document or planet_id not in self.document.planets:
            return
        self.selected_planet_id = planet_id
        planet = self.document.planets[planet_id]
        if update_tree and hasattr(self, "objects_tree") and self.objects_tree.exists(str(planet_id)):
            self.objects_tree.selection_set(str(planet_id))
            self.objects_tree.see(str(planet_id))
        self.update_object_form(planet)
        self.populate_system_objects_canvas()

    def apply_current_object(self) -> None:
        if not self.document or self.selected_planet_id is None:
            messagebox.showinfo(self.t("app_title"), self.t("select_object_first"))
            return
        planet = self.document.planets.get(self.selected_planet_id)
        if not planet:
            return
        try:
            x_value = float(self.object_x_var.get().strip())
            y_value = float(self.object_y_var.get().strip())
        except ValueError:
            messagebox.showerror(self.t("app_title"), self.t("invalid_coordinate"))
            return
        orbit_value = self.object_orbit_var.get().strip()
        if orbit_value:
            try:
                float(orbit_value)
            except ValueError:
                messagebox.showerror(self.t("app_title"), self.t("invalid_orbit"))
                return
        self.planet_values[planet.planet_id] = (x_value, y_value)
        if orbit_value:
            self.planet_orbit_values[planet.planet_id] = format_number(float(orbit_value))
        self.mark_dirty()
        self.populate_system_objects()

    def object_max_radius(self) -> float:
        planets = self.planets_for_system(self.selected_system_id)
        max_radius = 1.0
        for planet in planets:
            x_value, y_value = self.planet_values.get(planet.planet_id, (planet.x, planet.y))
            max_radius = max(max_radius, abs(x_value), abs(y_value), self.planet_orbit_radius(planet))
        return max_radius

    def update_object_transform(self) -> None:
        width = max(1, self.objects_canvas.winfo_width())
        height = max(1, self.objects_canvas.winfo_height())
        margin = 34
        radius = self.object_max_radius()
        scale = max(0.1, min((width - margin * 2) / (radius * 2), (height - margin * 2) / (radius * 2)) * self.object_zoom)
        self.object_transform = (scale, width / 2, height / 2)

    def object_world_to_canvas(self, x_value: float, y_value: float) -> Tuple[float, float]:
        scale, center_x, center_y = self.object_transform
        return center_x + x_value * scale, center_y - y_value * scale

    def object_canvas_to_world(self, x_value: float, y_value: float) -> Tuple[float, float]:
        scale, center_x, center_y = self.object_transform
        return (x_value - center_x) / scale, (center_y - y_value) / scale

    def fit_system_objects(self) -> None:
        self.object_zoom = 1.0
        self.populate_system_objects_canvas()

    def populate_system_objects_canvas(self) -> None:
        if not hasattr(self, "objects_canvas"):
            return
        self.objects_canvas.delete("all")
        width = max(1, self.objects_canvas.winfo_width())
        height = max(1, self.objects_canvas.winfo_height())
        if not self.document or self.selected_system_id is None:
            self.objects_canvas.create_text(width / 2, height / 2, text=self.t("select_system_first"), fill="#8b949e")
            return
        planets = self.planets_for_system(self.selected_system_id)
        if not planets:
            self.objects_canvas.create_text(width / 2, height / 2, text="(none)", fill="#8b949e")
            return
        self.update_object_transform()
        scale, center_x, center_y = self.object_transform
        self.objects_canvas.create_line(0, center_y, width, center_y, fill="#21262d")
        self.objects_canvas.create_line(center_x, 0, center_x, height, fill="#21262d")

        rings = sorted({round(self.planet_orbit_radius(planet), 3) for planet in planets if self.planet_orbit_radius(planet) > 0})
        for radius in rings:
            screen_radius = radius * scale
            if screen_radius < 4:
                continue
            self.objects_canvas.create_oval(
                center_x - screen_radius,
                center_y - screen_radius,
                center_x + screen_radius,
                center_y + screen_radius,
                outline="#30363d",
                width=1,
            )
            if screen_radius > 18:
                self.objects_canvas.create_text(center_x + screen_radius + 4, center_y, text=format_number(radius), fill="#6e7681", anchor=tk.W, font=("", 8))

        for planet in planets:
            x_value, y_value = self.planet_values.get(planet.planet_id, (planet.x, planet.y))
            cx, cy = self.object_world_to_canvas(x_value, y_value)
            is_star = planet.planet_class.endswith("_star") or planet.planet_class in {"pc_g_star", "pc_a_star", "pc_b_star", "pc_f_star", "pc_k_star", "pc_m_star"}
            radius = 7 if is_star else 5
            if planet.planet_id == self.selected_planet_id:
                fill = "#ff7b72"
                outline = "#ffffff"
                radius += 2
            elif planet.owner:
                fill = "#3fb950"
                outline = "#0d1117"
            elif is_star:
                fill = "#f2cc60"
                outline = "#0d1117"
            else:
                fill = "#58a6ff"
                outline = "#0d1117"
            self.objects_canvas.create_oval(
                cx - radius,
                cy - radius,
                cx + radius,
                cy + radius,
                fill=fill,
                outline=outline,
                tags=("object", f"object:{planet.planet_id}"),
            )
            self.objects_canvas.create_text(cx + radius + 4, cy - radius - 2, text=self.localized_planet_name(planet), fill="#c9d1d9", anchor=tk.W, font=("", 8))

    def planet_id_at_object_canvas_pos(self, x_value: int, y_value: int, radius: float = 12.0) -> Optional[int]:
        best_id: Optional[int] = None
        best_dist = radius
        for planet in self.planets_for_system(self.selected_system_id):
            cx, cy = self.object_world_to_canvas(*self.planet_values.get(planet.planet_id, (planet.x, planet.y)))
            dist = ((cx - x_value) ** 2 + (cy - y_value) ** 2) ** 0.5
            if dist <= best_dist:
                best_id = planet.planet_id
                best_dist = dist
        return best_id

    def on_object_canvas_press(self, event: tk.Event) -> None:
        if not self.document:
            return
        self.objects_canvas.focus_set()
        planet_id = self.planet_id_at_object_canvas_pos(event.x, event.y)
        if planet_id is None:
            return
        self.dragging_planet_id = planet_id
        self.select_planet(planet_id)

    def on_object_canvas_drag(self, event: tk.Event) -> None:
        if not self.document or self.dragging_planet_id is None:
            return
        x_value, y_value = self.object_canvas_to_world(event.x, event.y)
        self.planet_values[self.dragging_planet_id] = (x_value, y_value)
        planet = self.document.planets.get(self.dragging_planet_id)
        radius = (x_value * x_value + y_value * y_value) ** 0.5
        if planet and planet.orbit_span:
            self.planet_orbit_values[self.dragging_planet_id] = format_number(radius)
            self.object_orbit_var.set(format_number(radius))
        self.object_x_var.set(format_number(x_value))
        self.object_y_var.set(format_number(y_value))
        self.mark_dirty()
        self.populate_system_objects_canvas()

    def on_object_canvas_release(self, _event: tk.Event) -> None:
        if self.dragging_planet_id is not None:
            released_id = self.dragging_planet_id
            self.dragging_planet_id = None
            self.populate_system_objects()
            self.select_planet(released_id)

    def on_object_canvas_zoom(self, event: tk.Event) -> str:
        self.objects_canvas.focus_set()
        factor = 1.15 if event.delta > 0 else 1 / 1.15
        self.object_zoom = min(8.0, max(0.35, self.object_zoom * factor))
        self.populate_system_objects_canvas()
        return "break"

    def apply_current_system(self) -> None:
        if not self.document:
            return
        system_id = self.selected_system_id
        if system_id is None:
            selection = self.systems_tree.selection()
            system_id = int(selection[0]) if selection else None
        if system_id is None:
            messagebox.showinfo(self.t("app_title"), self.t("select_system_first"))
            return
        try:
            x_value = float(self.system_x_var.get().strip())
            y_value = float(self.system_y_var.get().strip())
        except ValueError:
            messagebox.showerror(self.t("app_title"), self.t("invalid_coordinate"))
            return
        self.system_values[system_id] = (x_value, y_value)
        self.system_star_class_values[system_id] = self.system_star_class_var.get().strip()
        self.system_initializer_values[system_id] = self.system_initializer_var.get().strip()
        if hasattr(self, "flags_text"):
            self.system_flags_text_values[system_id] = self.flags_text.get("1.0", tk.END).rstrip("\n")
        self.mark_dirty()
        self.populate_systems()
        self.populate_map()
        self.select_system(system_id)

    def offset_systems(self, selected_only: bool) -> None:
        if not self.document:
            return
        try:
            dx = float(self.dx_var.get().strip())
            dy = float(self.dy_var.get().strip())
        except ValueError:
            messagebox.showerror(self.t("app_title"), self.t("invalid_offset"))
            return
        if selected_only:
            ids = [int(item) for item in self.systems_tree.selection()]
            if not ids:
                messagebox.showinfo(self.t("app_title"), self.t("select_some_systems"))
                return
        else:
            ids = [system.system_id for system in self.document.systems]
            if not messagebox.askyesno(self.t("app_title"), self.t("confirm_offset_all", count=len(ids))):
                return
        for system_id in ids:
            x_value, y_value = self.system_values[system_id]
            self.system_values[system_id] = (x_value + dx, y_value + dy)
        self.mark_dirty()
        self.populate_systems()
        self.populate_map()

    def map_bounds(self) -> Tuple[float, float, float, float]:
        if not self.system_values:
            return (-1.0, 1.0, -1.0, 1.0)
        xs = [value[0] for value in self.system_values.values()]
        ys = [value[1] for value in self.system_values.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        if min_x == max_x:
            min_x -= 1
            max_x += 1
        if min_y == max_y:
            min_y -= 1
            max_y += 1
        return min_x, max_x, min_y, max_y

    def map_label_mode_key(self) -> str:
        value = self.map_label_mode_var.get()
        for key in ("label_none", "label_local", "label_english", "label_both"):
            if value in {UI_TEXT["zh"].get(key), UI_TEXT["en"].get(key), self.t(key)}:
                return key
        return "label_both"

    def map_label_for_system(self, system: SystemEntry) -> str:
        mode = self.map_label_mode_key()
        if mode == "label_none":
            return ""
        local_name = self.localized_system_name(system)
        english_name = self.localized_system_name(system, english=True)
        if mode == "label_local":
            return local_name
        if mode == "label_english":
            return english_name
        return local_name if local_name == english_name else f"{local_name} / {english_name}"

    def fit_map_all(self) -> None:
        self.map_zoom = 1.0
        self.map_pan_x = 0.0
        self.map_pan_y = 0.0
        self.populate_map()

    def center_map_on_selected(self) -> None:
        if self.selected_system_id is None or self.selected_system_id not in self.system_values:
            return
        self.update_map_transform()
        cx, cy = self.world_to_canvas(*self.system_values[self.selected_system_id])
        width = max(1, self.system_canvas.winfo_width())
        height = max(1, self.system_canvas.winfo_height())
        self.map_pan_x += width / 2 - cx
        self.map_pan_y += height / 2 - cy
        self.populate_map()

    def system_has_native_life(self, system: SystemEntry) -> bool:
        native_terms = ("primitive", "pre_ftl", "preftl", "pre_sapient", "presapient", "stone_age")
        text = " ".join([system.initializer, " ".join(system.flags)]).lower()
        if any(term in text for term in native_terms):
            return True
        if not self.document:
            return False
        for planet_id in system.planet_ids:
            planet = self.document.planets.get(planet_id)
            if not planet:
                continue
            planet_text = " ".join([planet.name_key, " ".join(planet.flags), " ".join(planet.modifiers)]).lower()
            if any(term in planet_text for term in native_terms):
                return True
        return False

    def main_star_summary(self, system: SystemEntry) -> str:
        if not self.document:
            return system.star_class or "(unknown)"
        first_planet = self.document.planets.get(system.planet_ids[0]) if system.planet_ids else None
        if not first_planet:
            return system.star_class or "(unknown)"
        star_name = resolve_localisation_value(self.game_localisation, first_planet.name_key, first_planet.name)
        star_class = resolve_localisation_value(self.game_localisation, first_planet.planet_class, first_planet.planet_class)
        generic_names = {"名称", "Name", "NAME", ""}
        if "$" in star_name or first_planet.name_key.startswith("STAR_NAME_") or star_name in generic_names:
            star_name = self.localized_system_name(system)
        return f"{star_name} ({star_class or system.star_class or first_planet.planet_class})"

    def system_tooltip_text(self, system: SystemEntry) -> str:
        local_name = self.localized_system_name(system)
        english_name = self.localized_system_name(system, english=True)
        megastructures = self.document.megastructures_by_system.get(system.system_id, []) if self.document else []
        wormholes = self.document.wormholes_by_system.get(system.system_id, []) if self.document else []
        mega_text = ", ".join(sorted({entry.megastructure_type for entry in megastructures})) or "No"
        wormhole_text = f"Yes ({len(wormholes)})" if wormholes else "No"
        native_text = "Yes" if self.system_has_native_life(system) else "No"
        important_flags = ", ".join(system.flags[:8]) or "None"
        return "\n".join(
            [
                f"{local_name}",
                f"English: {english_name}",
                f"ID/key: {system.system_id} / {system.name_key or system.name}",
                f"Main star: {self.main_star_summary(system)}",
                f"Star class: {self.system_star_class_values.get(system.system_id, system.star_class) or '(none)'}",
                f"Planets: {system.planets} | Hyperlanes: {len(self.system_lanes.get(system.system_id, []))}",
                f"Megastructures: {mega_text}",
                f"Wormhole: {wormhole_text}",
                f"Native/pre-FTL: {native_text}",
                f"Flags: {important_flags}",
            ]
        )

    def update_map_transform(self) -> None:
        width = max(1, self.system_canvas.winfo_width())
        height = max(1, self.system_canvas.winfo_height())
        min_x, max_x, min_y, max_y = self.map_bounds()
        margin = 36
        scale = min((width - margin * 2) / (max_x - min_x), (height - margin * 2) / (max_y - min_y))
        scale = max(0.1, scale * self.map_zoom)
        mid_x = (min_x + max_x) / 2
        mid_y = (min_y + max_y) / 2
        self.map_transform = (scale, mid_x, mid_y, width / 2 + self.map_pan_x, height / 2 + self.map_pan_y)

    def world_to_canvas(self, x_value: float, y_value: float) -> Tuple[float, float]:
        scale, mid_x, mid_y, center_x, center_y = self.map_transform
        return center_x + (x_value - mid_x) * scale, center_y - (y_value - mid_y) * scale

    def canvas_to_world(self, x_value: float, y_value: float) -> Tuple[float, float]:
        scale, mid_x, mid_y, center_x, center_y = self.map_transform
        return mid_x + (x_value - center_x) / scale, mid_y - (y_value - center_y) / scale

    def populate_map(self) -> None:
        if not hasattr(self, "system_canvas"):
            return
        self.clear_map_tooltip()
        self.system_canvas.delete("all")
        if not self.document:
            return
        self.update_map_transform()
        query = self.search_system_var.get().strip()
        has_query = bool(query)
        matching_ids = {
            system.system_id
            for system in self.document.systems
            if not has_query or self.matches_system_search(system, query)
        }
        for source, targets in self.system_lanes.items():
            if source not in self.system_values:
                continue
            sx, sy = self.world_to_canvas(*self.system_values[source])
            for target in targets:
                if target <= source or target not in self.system_values:
                    continue
                tx, ty = self.world_to_canvas(*self.system_values[target])
                lane_fill = "#30363d"
                if has_query and source in matching_ids and target in matching_ids:
                    lane_fill = "#3fb950"
                self.system_canvas.create_line(sx, sy, tx, ty, fill=lane_fill, width=1)
        for system in self.document.systems:
            cx, cy = self.world_to_canvas(*self.system_values.get(system.system_id, (system.x, system.y)))
            radius = 5 if system.system_id != self.selected_system_id else 8
            if system.system_id == self.selected_system_id:
                fill = "#f2cc60"
            elif has_query and system.system_id in matching_ids:
                fill = "#3fb950"
            elif has_query:
                fill = "#30363d"
            else:
                fill = "#58a6ff"
            self.system_canvas.create_oval(
                cx - radius,
                cy - radius,
                cx + radius,
                cy + radius,
                fill=fill,
                outline="#ffffff" if system.system_id == self.selected_system_id else "#0d1117",
                tags=("system", f"system:{system.system_id}"),
            )
            label = self.map_label_for_system(system)
            if label:
                label_fill = "#f0f6fc" if system.system_id == self.selected_system_id else "#c9d1d9"
                if has_query and system.system_id not in matching_ids:
                    label_fill = "#6e7681"
                self.system_canvas.create_text(cx + 9, cy - 9, text=label, fill=label_fill, anchor=tk.W, font=("", 8))

    def system_id_from_canvas_item(self, item: int) -> Optional[int]:
        for tag in self.system_canvas.gettags(item):
            if tag.startswith("system:"):
                try:
                    return int(tag.split(":", 1)[1])
                except ValueError:
                    return None
        return None

    def system_id_at_canvas_pos(self, x_value: int, y_value: int, radius: float = 14.0) -> Optional[int]:
        if not self.document:
            return None
        best_id: Optional[int] = None
        best_dist = radius
        for system in self.document.systems:
            if system.system_id not in self.system_values:
                continue
            cx, cy = self.world_to_canvas(*self.system_values[system.system_id])
            dist = ((cx - x_value) ** 2 + (cy - y_value) ** 2) ** 0.5
            if dist <= best_dist:
                best_id = system.system_id
                best_dist = dist
        return best_id

    def clear_map_tooltip(self) -> None:
        if hasattr(self, "system_canvas"):
            for item in self.tooltip_items:
                try:
                    self.system_canvas.delete(item)
                except tk.TclError:
                    pass
        self.tooltip_items = []

    def show_map_tooltip(self, system_id: int, x_value: int, y_value: int) -> None:
        if not self.document:
            return
        system = self.system_by_id(system_id)
        if not system:
            return
        self.clear_map_tooltip()
        text = self.system_tooltip_text(system)
        width = max(1, self.system_canvas.winfo_width())
        height = max(1, self.system_canvas.winfo_height())
        anchor_x = min(x_value + 16, width - 360)
        anchor_y = min(y_value + 16, height - 190)
        anchor_x = max(8, anchor_x)
        anchor_y = max(8, anchor_y)
        text_item = self.system_canvas.create_text(
            anchor_x + 10,
            anchor_y + 8,
            text=text,
            fill="#f0f6fc",
            anchor=tk.NW,
            font=("", 9),
            width=340,
            tags=("tooltip",),
        )
        bbox = self.system_canvas.bbox(text_item)
        if bbox:
            rect = self.system_canvas.create_rectangle(
                bbox[0] - 8,
                bbox[1] - 6,
                bbox[2] + 8,
                bbox[3] + 6,
                fill="#161b22",
                outline="#8b949e",
                tags=("tooltip",),
            )
            self.system_canvas.tag_raise(text_item, rect)
            self.tooltip_items = [rect, text_item]
        else:
            self.tooltip_items = [text_item]

    def schedule_map_tooltip(self, system_id: Optional[int], x_value: int, y_value: int) -> None:
        if self.hover_after_id is not None:
            self.root.after_cancel(self.hover_after_id)
            self.hover_after_id = None
        self.clear_map_tooltip()
        self.hover_system_id = system_id
        if system_id is None:
            return
        self.hover_after_id = self.root.after(900, lambda: self.show_map_tooltip(system_id, x_value, y_value))

    def on_map_press(self, event: tk.Event) -> None:
        if not self.document:
            return
        self.system_canvas.focus_set()
        self.schedule_map_tooltip(None, event.x, event.y)
        system_id = self.system_id_at_canvas_pos(event.x, event.y)
        if system_id is None:
            self.panning_map = True
            self.last_pan_xy = (event.x, event.y)
            return
        self.dragging_system_id = system_id
        self.select_system(system_id)

    def on_map_drag(self, event: tk.Event) -> None:
        if self.dragging_system_id is None:
            if self.panning_map:
                self.pan_map_to(event.x, event.y)
            return
        x_value, y_value = self.canvas_to_world(event.x, event.y)
        self.system_values[self.dragging_system_id] = (x_value, y_value)
        self.system_x_var.set(format_number(x_value))
        self.system_y_var.set(format_number(y_value))
        self.mark_dirty()
        self.populate_map()

    def on_map_release(self, _event: tk.Event) -> None:
        if self.dragging_system_id is not None:
            self.dragging_system_id = None
            self.populate_systems()
            self.populate_map()
        self.panning_map = False
        self.last_pan_xy = None

    def on_map_zoom(self, event: tk.Event) -> str:
        if not self.document:
            return "break"
        self.system_canvas.focus_set()
        self.update_map_transform()
        anchor_world = self.canvas_to_world(event.x, event.y)
        factor = 1.15 if event.delta > 0 else 1 / 1.15
        old_zoom = self.map_zoom
        self.map_zoom = min(8.0, max(0.25, self.map_zoom * factor))
        if self.map_zoom != old_zoom:
            self.update_map_transform()
            anchor_x, anchor_y = self.world_to_canvas(*anchor_world)
            self.map_pan_x += event.x - anchor_x
            self.map_pan_y += event.y - anchor_y
            self.populate_map()
        return "break"

    def on_map_pan_press(self, event: tk.Event) -> None:
        self.system_canvas.focus_set()
        self.schedule_map_tooltip(None, event.x, event.y)
        self.panning_map = True
        self.last_pan_xy = (event.x, event.y)

    def pan_map_to(self, x_value: int, y_value: int) -> None:
        if self.last_pan_xy is None:
            self.last_pan_xy = (x_value, y_value)
            return
        last_x, last_y = self.last_pan_xy
        self.map_pan_x += x_value - last_x
        self.map_pan_y += y_value - last_y
        self.last_pan_xy = (x_value, y_value)
        self.populate_map()

    def on_map_pan_drag(self, event: tk.Event) -> None:
        self.pan_map_to(event.x, event.y)

    def on_map_pan_release(self, _event: tk.Event) -> None:
        self.panning_map = False
        self.last_pan_xy = None

    def on_map_motion(self, event: tk.Event) -> None:
        if self.dragging_system_id is not None or self.panning_map:
            return
        system_id = self.system_id_at_canvas_pos(event.x, event.y)
        if system_id != self.hover_system_id:
            self.schedule_map_tooltip(system_id, event.x, event.y)

    def on_map_leave(self, _event: tk.Event) -> None:
        self.schedule_map_tooltip(None, 0, 0)

    def on_map_key(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        step = 45
        if key in {"left", "a"}:
            self.map_pan_x += step
        elif key in {"right", "d"}:
            self.map_pan_x -= step
        elif key in {"up", "w"}:
            self.map_pan_y += step
        elif key in {"down", "s"}:
            self.map_pan_y -= step
        elif key in {"home", "f"}:
            self.fit_map_all()
            return
        else:
            return
        self.populate_map()

    def regenerate_selected_lanes(self) -> None:
        if not self.document or self.selected_system_id is None:
            messagebox.showinfo(self.t("app_title"), self.t("no_system_selected"))
            return
        try:
            count = max(1, int(self.nearest_count_var.get().strip()))
        except ValueError:
            count = 3
            self.nearest_count_var.set("3")
        source_id = self.selected_system_id
        source = self.system_by_id(source_id)
        if not source:
            return
        source_xy = self.system_values[source_id]
        candidates = []
        for system_id, xy in self.system_values.items():
            if system_id == source_id:
                continue
            dist = ((source_xy[0] - xy[0]) ** 2 + (source_xy[1] - xy[1]) ** 2) ** 0.5
            candidates.append((dist, system_id))
        new_targets = [system_id for _dist, system_id in sorted(candidates)[:count]]
        if not messagebox.askyesno(
            self.t("app_title"),
            self.t("confirm_regen_lanes", name=self.localized_system_name(source), count=len(new_targets)),
        ):
            return
        old_targets = set(self.system_lanes.get(source_id, []))
        touched = set(old_targets) | set(new_targets) | {source_id}
        for target_id in touched:
            self.system_lanes[target_id] = [item for item in self.system_lanes.get(target_id, []) if item != source_id]
        self.system_lanes[source_id] = sorted(set(new_targets))
        for target_id in new_targets:
            targets = set(self.system_lanes.get(target_id, []))
            targets.add(source_id)
            self.system_lanes[target_id] = sorted(targets)
        self.lane_dirty_ids.update(touched)
        self.mark_dirty()
        self.populate_systems()
        self.populate_map()
        self.on_system_selected(force_id=source_id)

    def combined_achievement_defs(self) -> List[AchievementDef]:
        known = list(self.achievement_defs)
        known_ids = {item.achievement_id for item in known}
        for achievement_id in sorted(self.current_achievement_ids - known_ids):
            known.append(AchievementDef(achievement_id, f"(unknown_id_{achievement_id})"))
        known.sort(key=lambda item: item.achievement_id)
        return known

    def populate_achievements(self) -> None:
        if not hasattr(self, "achievements_tree"):
            return
        self.achievements_tree.delete(*self.achievements_tree.get_children())
        query = self.search_achievement_var.get().strip().lower()
        for item in self.combined_achievement_defs():
            desc = item.display_name
            if item.description:
                desc = f"{desc} - {item.description}" if desc else item.description
            haystack = f"{item.achievement_id} {item.key} {desc}".lower()
            if query and query not in haystack:
                continue
            self.achievements_tree.insert(
                "",
                tk.END,
                iid=str(item.achievement_id),
                values=("[x]" if item.achievement_id in self.current_achievement_ids else "", item.achievement_id, item.key, desc),
            )

    def toggle_selected_achievements(self) -> None:
        selection = self.achievements_tree.selection()
        if not selection:
            return
        for iid in selection:
            achievement_id = int(iid)
            if achievement_id in self.current_achievement_ids:
                self.current_achievement_ids.remove(achievement_id)
            else:
                self.current_achievement_ids.add(achievement_id)
        self.mark_dirty()
        self.populate_achievements()
        for iid in selection:
            if self.achievements_tree.exists(iid):
                self.achievements_tree.selection_add(iid)
        self.refresh_raw_achievement_text()

    def select_all_achievements(self) -> None:
        if self.achievement_defs:
            self.current_achievement_ids = {item.achievement_id for item in self.achievement_defs}
            self.mark_dirty()
            self.populate_achievements()
            self.refresh_raw_achievement_text()

    def clear_achievements(self) -> None:
        if not messagebox.askyesno(self.t("app_title"), self.t("confirm_clear_achievements")):
            return
        self.current_achievement_ids.clear()
        self.mark_dirty()
        self.populate_achievements()
        self.refresh_raw_achievement_text()

    def refresh_raw_achievement_text(self) -> None:
        if hasattr(self, "raw_achievements_text"):
            self.raw_achievements_text.delete("1.0", tk.END)
            self.raw_achievements_text.insert(tk.END, " ".join(str(value) for value in sorted(self.current_achievement_ids)))

    def apply_raw_achievement_text(self) -> None:
        raw = self.raw_achievements_text.get("1.0", tk.END)
        self.current_achievement_ids = {int(value) for value in re.findall(r"\b\d+\b", raw)}
        self.mark_dirty()
        self.populate_achievements()
        self.refresh_raw_achievement_text()

    def coordinate_updates(self) -> Dict[int, Tuple[float, float]]:
        if not self.document:
            return {}
        updates: Dict[int, Tuple[float, float]] = {}
        for system in self.document.systems:
            values = self.system_values.get(system.system_id, (system.x, system.y))
            if values != (system.x, system.y):
                updates[system.system_id] = values
        return updates

    def planet_updates(self) -> Dict[int, Dict[str, str]]:
        if not self.document:
            return {}
        updates: Dict[int, Dict[str, str]] = {}
        for planet in self.document.planets.values():
            changed: Dict[str, str] = {}
            x_value, y_value = self.planet_values.get(planet.planet_id, (planet.x, planet.y))
            if (x_value, y_value) != (planet.x, planet.y):
                if planet.x_span:
                    changed["x"] = format_number(x_value)
                if planet.y_span:
                    changed["y"] = format_number(y_value)
            orbit_value = self.planet_orbit_values.get(planet.planet_id, planet.orbit)
            if orbit_value != planet.orbit and planet.orbit_span and orbit_value:
                changed["orbit"] = format_number(float(orbit_value))
            if changed:
                updates[planet.planet_id] = changed
        return updates

    def system_updates(self) -> Dict[int, Dict[str, str]]:
        if not self.document:
            return {}
        updates: Dict[int, Dict[str, str]] = {}
        for system in self.document.systems:
            changed: Dict[str, str] = {}
            if self.system_star_class_values.get(system.system_id, system.star_class) != system.star_class:
                changed["star_class"] = self.system_star_class_values.get(system.system_id, "")
            if self.system_initializer_values.get(system.system_id, system.initializer) != system.initializer:
                changed["initializer"] = self.system_initializer_values.get(system.system_id, "")
            if self.system_flags_text_values.get(system.system_id, system.flags_text) != system.flags_text:
                changed["flags_text"] = self.system_flags_text_values.get(system.system_id, "")
            if changed:
                updates[system.system_id] = changed
        return updates

    def lane_updates(self) -> Dict[int, List[int]]:
        return {system_id: sorted(set(self.system_lanes.get(system_id, []))) for system_id in self.lane_dirty_ids}

    def save_preview_lines(self) -> List[str]:
        if not self.document:
            return [self.t("no_changes")]

        lines: List[str] = []
        coordinate_updates = self.coordinate_updates()
        if coordinate_updates:
            lines.append(f"Coordinates changed: {len(coordinate_updates)} systems")
            for system_id, (new_x, new_y) in list(sorted(coordinate_updates.items()))[:25]:
                system = self.system_by_id(system_id)
                if system:
                    lines.append(
                        f"  {system_id} {self.localized_system_name(system, english=True)}: "
                        f"({format_number(system.x)}, {format_number(system.y)}) -> "
                        f"({format_number(new_x)}, {format_number(new_y)})"
                    )
            if len(coordinate_updates) > 25:
                lines.append(f"  ... {len(coordinate_updates) - 25} more coordinate changes")

        system_updates = self.system_updates()
        if system_updates:
            lines.append(f"System fields changed: {len(system_updates)} systems")
            for system_id, changes in list(sorted(system_updates.items()))[:25]:
                system = self.system_by_id(system_id)
                name = self.localized_system_name(system, english=True)
                changed_keys = ", ".join(sorted(changes))
                lines.append(f"  {system_id} {name}: {changed_keys}")
            if len(system_updates) > 25:
                lines.append(f"  ... {len(system_updates) - 25} more system field changes")

        lane_updates = self.lane_updates()
        if lane_updates:
            lines.append(f"Hyperlanes regenerated/changed: {len(lane_updates)} systems")
            for system_id, targets in list(sorted(lane_updates.items()))[:25]:
                system = self.system_by_id(system_id)
                name = self.localized_system_name(system, english=True)
                lines.append(f"  {system_id} {name}: {len(targets)} lanes -> {', '.join(str(t) for t in targets)}")
            if len(lane_updates) > 25:
                lines.append(f"  ... {len(lane_updates) - 25} more hyperlane changes")

        planet_updates = self.planet_updates()
        if planet_updates:
            lines.append(f"System object positions changed: {len(planet_updates)} objects")
            for planet_id, changes in list(sorted(planet_updates.items()))[:25]:
                planet = self.document.planets.get(planet_id)
                if not planet:
                    continue
                name = self.localized_planet_name(planet, english=True)
                x_value, y_value = self.planet_values.get(planet_id, (planet.x, planet.y))
                parts = []
                if "x" in changes or "y" in changes:
                    parts.append(
                        f"pos ({format_number(planet.x)}, {format_number(planet.y)}) -> "
                        f"({format_number(x_value)}, {format_number(y_value)})"
                    )
                if "orbit" in changes:
                    parts.append(f"orbit {planet.orbit} -> {self.planet_orbit_values.get(planet_id, planet.orbit)}")
                lines.append(f"  {planet_id} {name}: " + "; ".join(parts))
            if len(planet_updates) > 25:
                lines.append(f"  ... {len(planet_updates) - 25} more object changes")

        added_achievements = sorted(self.current_achievement_ids - self.document.achievement_ids)
        removed_achievements = sorted(self.document.achievement_ids - self.current_achievement_ids)
        if added_achievements or removed_achievements:
            lines.append("Achievement IDs changed")
            if added_achievements:
                lines.append("  Added: " + ", ".join(str(value) for value in added_achievements))
            if removed_achievements:
                lines.append("  Removed: " + ", ".join(str(value) for value in removed_achievements))

        ironman_value = self.ironman_var.get().strip() or None
        if ironman_value and ironman_value != self.document.ironman_value:
            lines.append(f"ironman: {self.document.ironman_value} -> {ironman_value}")

        cheated_value = self.cheated_on_save_var.get().strip() or None
        if cheated_value and cheated_value != self.document.cheated_on_save_value:
            lines.append(f"cheated_on_save: {self.document.cheated_on_save_value} -> {cheated_value}")

        return lines or [self.t("no_changes")]

    def confirm_save_preview(self) -> bool:
        lines = self.save_preview_lines()
        preview = "\n".join(lines[:90])
        if len(lines) > 90:
            preview += f"\n... {len(lines) - 90} more lines"
        return messagebox.askyesno(self.t("preview_title"), self.t("confirm_save") + "\n\n" + preview)

    def save_current(self) -> None:
        if not self.document:
            messagebox.showinfo(self.t("app_title"), self.t("no_save_loaded"))
            return
        self.write_save(self.document.path)

    def save_as(self) -> None:
        if not self.document:
            messagebox.showinfo(self.t("app_title"), self.t("no_save_loaded"))
            return
        selected = filedialog.asksaveasfilename(
            initialdir=str(self.document.path.parent),
            initialfile=self.document.path.name,
            defaultextension=".sav",
            filetypes=[("Stellaris save", "*.sav"), ("All files", "*.*")],
        )
        if selected:
            self.write_save(Path(selected))

    def write_save(self, target_path: Path) -> None:
        if not self.document:
            return
        if self.document.achievement_block is None and self.current_achievement_ids:
            messagebox.showwarning(self.t("app_title"), self.t("missing_achievement_block"))
            return
        if not self.confirm_save_preview():
            return
        try:
            gamestate = self.document.build_gamestate(
                coordinate_updates=self.coordinate_updates(),
                system_updates=self.system_updates(),
                lane_updates=self.lane_updates(),
                achievement_ids=self.current_achievement_ids,
                ironman_value=self.ironman_var.get().strip() or None,
                cheated_on_save_value=self.cheated_on_save_var.get().strip() or None,
                planet_updates=self.planet_updates(),
            )
            backup_path = self.document.write(gamestate, target_path=target_path, make_backup=True)
        except Exception as exc:
            messagebox.showerror(self.t("save_failed"), str(exc))
            return
        backup_text = self.t("backup", name=backup_path.name) if backup_path else ""
        self.status_var.set(self.t("saved", path=target_path, backup=backup_text))
        self.dirty = False
        self.refresh_saves()
        self.refresh_backups()
        self.load_save(target_path)

    def mark_dirty(self) -> None:
        self.dirty = True
        if self.document:
            self.status_var.set(self.t("unsaved", name=self.document.path.name))


def inspect_save(path: Path, game_dir: Optional[Path] = None) -> int:
    doc = SaveDocument.load(path)
    print(f"save: {doc.path}")
    print(f"meta: {doc.meta_fields}")
    print(f"systems: {len(doc.systems)}")
    print(f"planets: {len(doc.planets)}")
    print(f"achievement ids: {sorted(doc.achievement_ids)}")
    print(f"ironman: {doc.ironman_value}")
    print(f"cheated_on_save: {doc.cheated_on_save_value}")
    if doc.systems:
        print("first systems:")
        for system in doc.systems[:8]:
            print(
                f"  {system.system_id:>4} {system.name:<28} x={format_number(system.x):>8} "
                f"y={format_number(system.y):>8} class={system.star_class}"
            )
    if game_dir:
        defs = load_achievement_defs(game_dir)
        print(f"achievement definitions: {len(defs)}")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Stellaris save editor")
    parser.add_argument("--inspect", type=Path, help="parse a save and print a short summary")
    parser.add_argument("--game-dir", type=Path, default=None, help="Stellaris installation directory")
    args = parser.parse_args(argv)

    if args.inspect:
        return inspect_save(args.inspect, args.game_dir)

    root = tk.Tk()
    app = SaveEditorApp(root)
    root.protocol(
        "WM_DELETE_WINDOW",
        lambda: root.destroy()
        if not app.dirty
        or messagebox.askyesno("未保存修改", "当前修改尚未保存，确定退出吗？")
        else None,
    )
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
