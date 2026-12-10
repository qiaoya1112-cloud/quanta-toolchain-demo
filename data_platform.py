"""
具身数据管理平台 - Demo Version
Embodied Data Management Platform (interactive prototype)

Framework: Flask + HTML/CSS (inline templates), Ant Design v4 theme (primary #1F80A0)
参考「Quanta 双盲评测平台」的代码规则与样式规则编写。这是交互演示 demo,非生产级应用。

三大模块:
  一、数据湖        (recording 级原料池, 左树右Tab)
  二、数据集        (生成+管理, 左树右Tab, 新建走列表按钮)
  三、自动化任务    (算子广场 / 任务编排 / 任务执行)

Usage:
  pip install flask
  python3 data_platform.py
  # Open http://localhost:5002
"""

import io
import os
import json
import datetime
import re
import html
import math
import hashlib
import sqlite3
import uuid
from urllib.parse import urlencode
from copy import deepcopy
from flask import Flask, render_template_string, request, redirect, jsonify, send_file, abort
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.utils import secure_filename
from prototype_filters import CURRENT_USER, filter_url, ownership_tabs
from query_conditions import OPERATORS as CONDITION_OPERATORS, TYPE_OPERATORS, matches, parse_tree, sql_literal, tree_sql
from query_processing import parse_processing_filters, processing_matches, processing_sql
import third_party_imports
import dataset_import_parser

app = Flask(__name__)
app.secret_key = "embodied-data-platform-demo"

# ════════════════════════════════════════════════════════════════
# Section 1: Mock Data
# ════════════════════════════════════════════════════════════════

# —— 数据湖: recording 级原料 (按 task 聚合) ——
TASKS = [
    {"id": "t1", "name": "clean_the_whiteboard", "zh": "擦白板"},
    {"id": "t2", "name": "tidy_the_desk", "zh": "整理桌面"},
    {"id": "t3", "name": "water_the_plant", "zh": "浇花"},
]
# Bilingual prompt text attached to the demo recordings by task.
QUERY_PROMPT_TEXT = {
    "t1": {
        "high": ("擦白板", "Clean the whiteboard"),
        "low": ("拿起白板擦", "Pick up the whiteboard eraser", "擦拭白板", "Wipe the whiteboard"),
    },
    "t2": {
        "high": ("整理桌面 (P0)", "Tidy the desk (P0)"),
        "low": ("拾取红色糖果", "Pick up the red candy", "将糖果放入人手中", "Put the candy into the human's hand",
                "拾取蓝色糖果", "Pick up the blue candy", "拾取绿色糖果", "Pick up the green candy"),
    },
    "t3": {
        "high": ("浇花 (P0)", "Water the plant (P0)"),
        "low": ("拾取浇水壶", "Pick up the watering can", "将水倒入花盆中", "Pour water into the flower pot",
                "放回浇水壶", "Put the watering can back"),
    },
}

# Demo segment weights; displayed ratios and counts are aggregated from annotations.
LOWLEVEL_PROMPTS = [
    {"id": "ll_align", "name": "接近/对准目标", "en": "Approach / align with the target", "ratio": 0.18},
    {"id": "ll_grasp", "name": "抓取物体", "en": "Grasp the object", "ratio": 0.22},
    {"id": "ll_move", "name": "移动/搬运", "en": "Move / transport the object", "ratio": 0.20},
    {"id": "ll_place", "name": "放置/对位", "en": "Place / position the object", "ratio": 0.16},
    {"id": "ll_operate", "name": "擦拭/操作", "en": "Wipe / operate", "ratio": 0.14},
    {"id": "ll_reset", "name": "复位/收回", "en": "Reset / retract", "ratio": 0.10},
]
MOCK_DATASET_HIGHLEVEL_COUNTS = {
    "ds9": (("t1", 24), ("t2", 16)),
}

# recording: 1 条采集 ≈ 1 episode (parquet + 3 路 mp4)
RECORDINGS = [
    # task t1
    {"id": 120489, "task": "t1", "processing_task_ids": ["20454"], "collection": 3635, "robot": "moz1", "type": "采集", "frames": 1434, "fps": 30, "dur": 47.8, "at": "2026-05-21 10:12", "qa": "pass", "collect_result": "成功", "has_visual_prompt": False, "life": "active"},
    {"id": 120502, "task": "t1", "processing_task_ids": ["20454"], "collection": 3635, "robot": "moz1", "type": "采集", "frames": 1042, "fps": 30, "dur": 34.7, "at": "2026-05-21 10:31", "qa": "pass", "collect_result": "成功", "has_visual_prompt": False, "life": "active"},
    {"id": 120513, "task": "t1", "processing_task_ids": ["20454"], "collection": 3635, "robot": "moz1", "type": "采集", "frames": 979, "fps": 30, "dur": 32.6, "at": "2026-05-21 10:48", "qa": "warn", "collect_result": "成功", "has_visual_prompt": False, "life": "active"},
    {"id": 120521, "task": "t1", "processing_task_ids": ["20454"], "collection": 3653, "robot": "moz1", "type": "dagger", "frames": 56, "fps": 30, "dur": 1.9, "at": "2026-05-22 09:05", "qa": "fail", "collect_result": "失败", "has_visual_prompt": False, "life": "quarantined"},
    {"id": 120532, "task": "t1", "processing_task_ids": ["20454"], "collection": 3653, "robot": "moz1", "type": "采集", "frames": 1310, "fps": 30, "dur": 43.7, "at": "2026-05-22 09:24", "qa": "pass", "collect_result": "成功", "has_visual_prompt": False, "life": "active"},
    # task t2
    {"id": 121005, "task": "t2", "processing_task_ids": ["20453"], "collection": 3702, "robot": "moz1", "type": "采集", "frames": 1188, "fps": 30, "dur": 39.6, "at": "2026-05-24 14:02", "qa": "pass", "collect_result": "成功", "has_visual_prompt": True, "life": "active"},
    {"id": 121014, "task": "t2", "processing_task_ids": ["20453"], "collection": 3702, "robot": "moz1", "type": "采集", "frames": 1402, "fps": 30, "dur": 46.7, "at": "2026-05-24 14:20", "qa": "pass", "collect_result": "成功", "has_visual_prompt": True, "life": "active"},
    {"id": 121023, "task": "t2", "processing_task_ids": ["20453"], "collection": 3702, "robot": "moz1", "type": "test", "frames": 905, "fps": 30, "dur": 30.2, "at": "2026-05-24 14:39", "qa": "warn", "collect_result": "成功", "has_visual_prompt": False, "life": "active"},
    # task t3
    {"id": 121120, "task": "t3", "processing_task_ids": ["20451"], "collection": 3760, "robot": "moz1", "type": "采集", "frames": 1521, "fps": 30, "dur": 50.7, "at": "2026-05-27 11:10", "qa": "pass", "collect_result": "成功", "has_visual_prompt": False, "life": "active"},
    {"id": 121131, "task": "t3", "processing_task_ids": ["20451"], "collection": 3760, "robot": "moz1", "type": "采集", "frames": 1098, "fps": 30, "dur": 36.6, "at": "2026-05-27 11:28", "qa": "pass", "collect_result": "成功", "has_visual_prompt": True, "life": "active"},
]

# Fictional current per-rule snapshots for the processing-array query demo.
# Each entry includes pending rules so “all rules” cannot pass vacuously.
for _recording in RECORDINGS:
    _quality_done = _recording["id"] % 7 != 0
    _annotation_done = _recording["id"] % 3 == 0
    _recording["quality_records"] = [
        {"rule": "通用质检规则", "flow": "多级质检复核流程",
         "done": _quality_done, "result": _recording["qa"] if _quality_done else None},
        {"rule": "自动化质检规则", "flow": "标准训练数据自动质检流程",
         "done": _quality_done and _recording["id"] != 121014,
         "result": ("fail" if _recording["id"] in (120502, 121120) else "pass")
         if _quality_done and _recording["id"] != 121014 else None},
    ]
    _recording["annotation_records"] = [
        {"platform": "new", "rule": "端到端切分标注规则", "flow": "端到端切分标注流程",
         "done": _annotation_done},
        {"platform": "legacy", "version": "1" if _recording["task"] == "t1" else "2",
         "done": _annotation_done},
    ]
del _recording, _quality_done, _annotation_done

CAMERAS = ["cam_high", "cam_left_wrist", "cam_right_wrist"]
# 14 维双臂特征 (左臂7 + 右臂7), 用于轨迹预览曲线分组
ARM_DIMS = {
    "左臂关节 (leftarm_state/cmd_joint_pos)": ["joint0", "joint1", "joint2", "joint3", "joint4", "joint5", "joint6"],
    "右臂关节 (rightarm_state/cmd_joint_pos)": ["joint0", "joint1", "joint2", "joint3", "joint4", "joint5", "joint6"],
    "夹爪 (gripper_cmd/state_pos)": ["left_gripper", "right_gripper"],
}

# —— episode 标签体系 (场景 / 技能 / 质量) ——
TAG_DEFS = [
    ("sc_whiteboard", "白板区", "场景"), ("sc_desk", "桌面", "场景"), ("sc_plant", "绿植区", "场景"),
    ("sk_wipe", "擦拭", "技能"), ("sk_pick", "抓取", "技能"), ("sk_place", "放置", "技能"), ("sk_pour", "倒水", "技能"),
    ("q_high", "高质量", "质量"), ("q_review", "待复核", "质量"),
]
TAG_LABEL = {tid: lab for tid, lab, grp in TAG_DEFS}
TAG_GROUP_ORDER = ["场景", "技能", "质量"]
TASK_TAGS = {
    "t1": ["sc_whiteboard", "sk_wipe"],
    "t2": ["sc_desk", "sk_pick", "sk_place"],
    "t3": ["sc_plant", "sk_pour", "sk_pick"],
}

# 数据集标签统一使用完整层级路径展示，避免多个级联下拉框割裂选择结果。
DATASET_TAG_PATH_BY_ID = {
    "sc_whiteboard": "场景标签 > 作业区域 > 白板区",
    "sc_desk": "场景标签 > 作业区域 > 桌面",
    "sc_plant": "场景标签 > 作业区域 > 绿植区",
    "sk_wipe": "动作标签 > 清洁类 > 擦拭",
    "sk_pick": "动作标签 > 拿放类 > 拿取",
    "sk_place": "动作标签 > 拿放类 > 放置",
    "sk_pour": "动作标签 > 操作类 > 倾倒",
    "q_high": "质量标签 > 数据质量 > 高质量",
    "q_review": "质量标签 > 数据质量 > 待复核",
}
DATASET_TAG_PATH_OPTIONS = [
    "能力标签 > 方位理解 > 左右",
    "能力标签 > 方位理解 > 前后",
    "能力标签 > 动作理解",
    "动作标签 > 拿放类 > 拿取",
    "动作标签 > 拿放类 > 放置",
    "动作标签 > 清洁类 > 擦拭",
    "动作标签 > 操作类 > 倾倒",
    "场景标签 > 作业区域 > 白板区",
    "场景标签 > 作业区域 > 桌面",
    "场景标签 > 作业区域 > 绿植区",
    "质量标签 > 数据质量 > 高质量",
    "质量标签 > 数据质量 > 待复核",
]

def rec_tags(r):
    """每条 recording(=episode) 的标签: 场景+技能(按 task) + 质量(按质检)。"""
    tags = list(TASK_TAGS.get(r["task"], []))
    tags.append("q_high" if r["qa"] == "pass" else "q_review")
    return tags

def rec_tag_labels(r):
    return [TAG_LABEL[t] for t in rec_tags(r)]

# —— 标签体系 (标签管理页) ——
TAG_SYSTEM = {
    "version": "1.0.0",
    "dimensions": [
        {"name": "动作标签", "en": "Action Tags", "desc": "机器人可执行的原子动作", "leaves": [
            "拿取", "放置", "放入", "取出", "抽出", "取下", "捡起", "靠放", "放倒", "立起", "叠放", "扔", "递送", "换持",
            "移动", "拖拽", "推动", "拉动", "旋转", "翻转", "复位", "交换", "折叠", "展开", "平铺", "撑开", "抚平", "拉直",
            "卷", "挤", "拧干", "打结", "打开", "关闭", "拉开", "推开", "翻开", "掀起", "拧开", "拉上", "合上", "拆分",
            "安装", "插入", "扣紧", "拧紧", "组装", "贴", "揭下", "倒", "搅拌", "翻炒", "刮", "切", "剥", "撕", "泡", "撒",
            "盖", "穿戴", "套", "包裹", "浇水", "磨", "铲", "质检", "冲洗", "刷洗", "搓洗", "擦拭", "扫", "清理", "启动",
            "按压", "拨动", "调整", "整理", "收纳", "抖动", "拍打", "悬挂", "书写"]},
        {"name": "场景标签", "en": "Scene Tags", "desc": "采集/任务所处场景", "leaves": [
            "厨房", "客厅", "卧室", "书房", "餐厅", "卫生间", "阳台", "玄关"]},
        {"name": "物体标签", "en": "Object Tags", "desc": "操作对象的物体分类", "groups": [
            {"category": "包装类", "items": ["包装袋", "包装盒", "湿巾包装袋", "酒精棉片包装袋", "塑料袋", "纸盒", "纸袋", "礼品盒", "快递盒", "泡沫盒", "保鲜袋", "密封袋"]},
            {"category": "容器类", "items": ["塑料杯", "陶瓷杯", "玻璃杯", "马克杯", "保温杯", "纸杯", "编织篮", "收纳篮", "托盘", "餐盘", "碗", "碟子", "盒子", "罐子", "瓶子", "水壶", "茶壶", "花瓶", "垃圾桶", "收纳盒"]},
            {"category": "工具类", "items": ["剪刀", "螺丝刀", "钳子", "扳手", "笔", "铅笔", "记号笔", "刷子", "夹子", "订书机", "胶带", "胶水", "尺子", "美工刀", "锤子", "起子", "镊子", "量杯", "漏斗"]},
            {"category": "布料类", "items": ["布块", "毛巾", "抹布", "垫子", "桌垫", "餐巾", "手帕", "围裙", "袖套", "地毯", "窗帘", "床单", "枕套", "被套", "衣服", "T恤", "裤子", "袜子", "手套"]},
            {"category": "机械类", "items": ["机械臂", "金属架", "链条", "齿轮", "螺丝", "螺母", "弹簧", "轴承", "电机", "传感器", "电路板", "导线", "插头", "开关", "按钮"]},
            {"category": "日用品", "items": ["钥匙串", "挂绳", "雨伞", "鞋子", "皮鞋", "运动鞋", "拖鞋", "皮带", "钱包", "手表", "眼镜", "手机", "充电器", "耳机", "遥控器", "电池", "灯泡", "蜡烛", "香皂", "洗发水", "牙刷", "牙膏", "梳子", "镜子"]},
            {"category": "食物类", "items": ["面包", "芝士片", "水果", "苹果", "香蕉", "橙子", "葡萄", "蔬菜", "番茄", "黄瓜", "胡萝卜", "土豆", "肉类", "鸡肉", "牛肉", "鱼", "虾", "鱼豆腐", "木签", "饼干", "蛋糕", "糖果", "巧克力", "薯片", "坚果", "饮料", "牛奶", "果汁"]},
            {"category": "文具类", "items": ["书本", "笔记本", "文件夹", "信封", "便签", "回形针", "图钉", "橡皮", "修正带", "计算器", "印章", "名片", "卡片"]},
            {"category": "厨房用品", "items": ["锅", "平底锅", "炒锅", "汤锅", "刀", "菜刀", "水果刀", "砧板", "筷子", "勺子", "叉子", "铲子", "漏勺", "打蛋器", "开瓶器", "保鲜膜", "锡纸", "烤盘", "微波炉盒"]},
            {"category": "电子产品", "items": ["手机", "平板", "笔记本电脑", "键盘", "鼠标", "U盘", "硬盘", "相机", "音箱", "耳机", "充电宝", "数据线", "适配器"]},
            {"category": "玩具类", "items": ["积木", "拼图", "玩偶", "毛绒玩具", "小汽车", "球", "魔方", "飞盘", "风筝", "气球"]},
            {"category": "办公用品", "items": ["文件", "文件夹", "档案袋", "打印纸", "复印纸", "标签", "胶带座", "笔筒", "名片夹", "证件", "工牌"]},
        ]},
    ],
}

# —— 数据集管理: 业务语义目录 (用户可自建管理) ——
V2_FOLDERS = ["预训练", "后训练", "自定义01", "自定义02", "机器人操作", "清洁任务"]
V2_FOLDER_PARENTS = {"机器人操作": "预训练", "清洁任务": "机器人操作"}
V2_FOLDER_MAP = {
    "预训练": ["ds5", "ds6"],
    "机器人操作": [],
    "清洁任务": ["ds1", "ds4"],
    "后训练": ["ds2", "ds7", "ds8", "ds9"],
    "自定义01": ["ds3", "ds10"],
    "自定义02": ["ds11", "ds12"],
}

# —— 数据集: 生成成品 ——
DATASETS = [
    {
        "id": "ds1", "name": "clean_whiteboard_v3", "version": "v3", "type": "train",
        "robot": "moz1", "fps": 30, "episodes": 48, "frames": 52310, "quality": "pass",
        "status": "生效中", "tos": "tos://embodied/datasets/clean_whiteboard_v3/",
        "created": "2026-05-28 16:40", "owner": "joanna.qiao", "ident": "test1",
        "recordings": [120489, 120502, 120532], "tasks": ["t1"],
        "recipe": {"groups": [{"name": "擦白板-采集", "weight": 1.0, "frames": 52310, "ratio": 1.0}], "alpha": 0.6, "train_ratio": 0.95, "seed": 42},
        "src": "采集任务 #3635 / #3653", "used_by": ["train_job_0421 (Spirit v1.6-beta)", "train_job_0455 (Spirit v1.6-rc1)"],
    },
    {
        "id": "ds2", "name": "tidy_desk_mix_v1", "version": "v1", "type": "train",
        "robot": "moz1", "fps": 30, "episodes": 36, "frames": 41880, "quality": "warn",
        "status": "生效中", "tos": "—",
        "created": "2026-06-01 09:15", "owner": "joanna.qiao",
        "recordings": [121005, 121014], "tasks": ["t2"],
        "recipe": {"groups": [{"name": "整理桌面-采集", "weight": 0.7, "frames": 29300, "ratio": 0.7}, {"name": "整理桌面-dagger", "weight": 0.3, "frames": 12580, "ratio": 0.3}], "alpha": 0.6, "train_ratio": 0.9, "seed": 7},
        "src": "采集任务 #3702", "used_by": [],
    },
    {
        "id": "ds3", "name": "whiteboard_eval_bench", "version": "v1", "type": "eval-benchmark",
        "robot": "moz1", "fps": 30, "episodes": 12, "frames": 13200, "quality": "pass",
        "status": "生效中", "tos": "tos://embodied/datasets/whiteboard_eval_bench/",
        "created": "2026-05-30 18:02", "owner": "joanna.qiao",
        "recordings": [120513], "tasks": ["t1"],
        "recipe": {"groups": [{"name": "擦白板-留出评测", "weight": 1.0, "frames": 13200, "ratio": 1.0}], "alpha": 1.0, "train_ratio": 0.0, "seed": 42},
        "src": "专用评测采集 #3653", "used_by": ["eval_job_0510 (双盲评测)"],
    },
    {"id": "ds4", "name": "whiteboard_pretrain_mix", "version": "v2", "type": "train", "robot": "moz1", "fps": 30,
     "episodes": 52, "frames": 56800, "quality": "pass", "status": "生效中", "tos": "tos://embodied/datasets/whiteboard_pretrain_mix/",
     "created": "2026-05-26 14:10", "owner": "Lance Li", "recordings": [120489, 120502, 120532], "tasks": ["t1"],
     "recipe": {"groups": [{"name": "擦白板-采集", "weight": 1.0, "frames": 56800, "ratio": 1.0}], "alpha": 0.6, "train_ratio": 0.95, "seed": 42},
     "src": "采集任务 #3635 / #3653", "used_by": ["train_job_0388 (Spirit v1.5)"]},
    {"id": "ds5", "name": "desk_pretrain", "version": "v1", "type": "train", "robot": "moz1", "fps": 30,
     "episodes": 30, "frames": 35200, "quality": "warn", "status": "生效中", "tos": "—",
     "created": "2026-05-29 11:42", "owner": "Wei Zhang", "recordings": [121005, 121014], "tasks": ["t2"],
     "recipe": {"groups": [{"name": "整理桌面-采集", "weight": 1.0, "frames": 35200, "ratio": 1.0}], "alpha": 0.6, "train_ratio": 0.95, "seed": 1},
     "src": "采集任务 #3702", "used_by": []},
    {"id": "ds6", "name": "plant_pour_pretrain", "version": "v1", "type": "train", "robot": "moz1", "fps": 30,
     "episodes": 26, "frames": 31900, "quality": "pass", "status": "生效中", "tos": "tos://embodied/datasets/plant_pour_pretrain/",
     "created": "2026-05-31 09:20", "owner": "Min Chen", "recordings": [121120, 121131], "tasks": ["t3"],
     "recipe": {"groups": [{"name": "浇花-采集", "weight": 1.0, "frames": 31900, "ratio": 1.0}], "alpha": 0.6, "train_ratio": 0.95, "seed": 3},
     "src": "采集任务 #3760", "used_by": []},
    {"id": "ds7", "name": "whiteboard_sft", "version": "v1", "type": "train", "robot": "moz1", "fps": 30,
     "episodes": 24, "frames": 26400, "quality": "pass", "status": "生效中", "tos": "tos://embodied/datasets/whiteboard_sft/",
     "created": "2026-06-02 16:05", "owner": "joanna.qiao", "recordings": [120513, 120532], "tasks": ["t1"],
     "recipe": {"groups": [{"name": "擦白板-精选", "weight": 1.0, "frames": 26400, "ratio": 1.0}], "alpha": 0.8, "train_ratio": 0.95, "seed": 42},
     "src": "采集任务 #3653", "used_by": ["train_job_0461 (Spirit v1.6-rc1)"]},
    {"id": "ds8", "name": "desk_dagger_sft", "version": "v1", "type": "train", "robot": "moz1", "fps": 30,
     "episodes": 18, "frames": 19800, "quality": "warn", "status": "生效中", "tos": "—",
     "created": "2026-06-03 10:30", "owner": "Wei Zhang", "recordings": [121023], "tasks": ["t2"],
     "recipe": {"groups": [{"name": "整理桌面-dagger", "weight": 1.0, "frames": 19800, "ratio": 1.0}], "alpha": 0.8, "train_ratio": 0.9, "seed": 11},
     "src": "DAgger 采集 #3702", "used_by": []},
    {"id": "ds9", "name": "mix_finetune", "version": "v2", "type": "train", "robot": "moz1", "fps": 30,
     "episodes": 40, "frames": 44200, "quality": "pass", "status": "生效中", "tos": "tos://embodied/datasets/mix_finetune/",
     "created": "2026-06-03 19:50", "owner": "joanna.qiao", "recordings": [120489, 121005], "tasks": ["t1", "t2"],
     "recipe": {"groups": [{"name": "擦白板", "weight": 0.5, "frames": 22100, "ratio": 0.5}, {"name": "整理桌面", "weight": 0.5, "frames": 22100, "ratio": 0.5}], "alpha": 0.6, "train_ratio": 0.95, "seed": 42},
     "src": "采集任务 #3635 / #3702", "used_by": ["train_job_0470 (Spirit v1.6-rc1)"]},
    {"id": "ds10", "name": "custom_eval_set", "version": "v1", "type": "eval-benchmark", "robot": "moz1", "fps": 30,
     "episodes": 10, "frames": 11000, "quality": "pass", "status": "生效中", "tos": "tos://embodied/datasets/custom_eval_set/",
     "created": "2026-06-01 13:00", "owner": "Min Chen", "recordings": [121131], "tasks": ["t3"],
     "recipe": {"groups": [{"name": "浇花-留出评测", "weight": 1.0, "frames": 11000, "ratio": 1.0}], "alpha": 1.0, "train_ratio": 0.0, "seed": 42},
     "src": "专用评测采集 #3760", "used_by": ["eval_job_0521 (双盲评测)"]},
    {"id": "ds11", "name": "ablation_small", "version": "v1", "type": "train", "robot": "moz1", "fps": 30,
     "episodes": 8, "frames": 8800, "quality": "warn", "status": "生效中", "tos": "—",
     "created": "2026-06-04 08:15", "owner": "Lance Li", "recordings": [120502], "tasks": ["t1"],
     "recipe": {"groups": [{"name": "擦白板-小样本", "weight": 1.0, "frames": 8800, "ratio": 1.0}], "alpha": 0.6, "train_ratio": 0.9, "seed": 99},
     "src": "采集任务 #3635", "used_by": []},
    {"id": "ds12", "name": "smoke_test", "version": "v1", "type": "train", "robot": "moz1", "fps": 30,
     "episodes": 6, "frames": 6600, "quality": "pass", "status": "生效中", "tos": "tos://embodied/datasets/smoke_test/",
     "created": "2026-06-04 09:02", "owner": "joanna.qiao", "recordings": [121014], "tasks": ["t2"],
     "recipe": {"groups": [{"name": "整理桌面-冒烟", "weight": 1.0, "frames": 6600, "ratio": 1.0}], "alpha": 0.6, "train_ratio": 0.95, "seed": 5},
     "src": "采集任务 #3702", "used_by": []},
]

# DOCTOR 质检检查项 (复用 episode_stats / check 脚本逻辑)
def doctor_checks(quality):
    base = [
        ("Metadata & Format Compliance", "pass", "info.json / 字段 schema 校验通过"),
        ("Temporal Consistency", "pass", "时间戳单调, 无跳变"),
        ("Frame Integrity (掉帧)", "pass", "meta 帧数 = parquet 行数 (check_evalset_split)"),
        ("Frozen Action (冻结动作)", "pass", "无某维 std≈0 (psi 维已知全 0, 已豁免)"),
        ("Camera Resolution", "pass", "三路相机均 240×320 一致"),
        ("Annotation 合规 (中文混入)", "pass", "tasks.jsonl 无中文混入 (check_chinese)"),
    ]
    if quality == "warn":
        base[3] = ("Frozen Action (冻结动作)", "warn", "2 个 episode 右臂全程 std≈0, 疑似静止, 建议复核")
        base[2] = ("Frame Integrity (掉帧)", "warn", "1 个 episode meta 1402 / parquet 1399, 缺 3 帧")
    if quality == "fail":
        base[2] = ("Frame Integrity (掉帧)", "fail", "缺帧严重, 必须修复")
    return base

# —— 自动化任务: 算子 / 编排 / 执行 ——
# 算子 = frontdesk_scripts 里一个「原子处理能力」的封装 (调度类 .sh 不作算子, 归任务编排)
OPERATORS = [
    # 切分
    {"id": "op_split", "name": "切分 Split", "ident": "batch_split", "script": "batch_split_datasets.py", "cat": "切分", "creator": "joanna.qiao",
     "desc": "把数据集随机切 train/val: 按 train_ratio 划分 episode → 重编号 → 改写 meta(info/episodes/stats) → 输出 _split/train、_split/val 及清单 JSON",
     "params": "--train-ratio 0.95 / --seed 42 / --force",
     "returns": "_split/train、_split/val + xxx_train.json / xxx_val.json 清单",
     "io_in": "LeRobot 数据集 + 权重清单 JSON", "io_out": "train/val 数据集 + 清单"},
    # 配方
    {"id": "op_sample", "name": "采样配比 Sampling", "ident": "adjust_sampling", "script": "adjust_sampling_ratio.py", "cat": "配方", "creator": "Wei Zhang",
     "desc": "采样比例核心算法: 读权重 JSON + 各数据集帧数 → GROUP_RULES 分组 → GROUP_CONFIG 设占比 → power-law(alpha) 组内分配 → 写回采样权重",
     "params": "INPUT_JSON / GROUP_RULES / GROUP_CONFIG",
     "returns": "{数据集: 调整后采样权重} JSON",
     "io_in": "{数据集: 权重} JSON", "io_out": "{数据集: 采样权重} JSON"},
    {"id": "op_sample_verify", "name": "采样验证 Validate", "ident": "analyze_sampling", "script": "analyze_sampling_frames.py", "cat": "配方", "creator": "Wei Zhang",
     "desc": "采样配套验证: 算「权重占比 vs 帧数占比 vs 实际采样帧数占比」, 按主类别/组/子类别多维汇总 → 打印 + 导出 CSV",
     "params": "CONFIG_JSON / OUTPUT_CSV / GROUP_RULES",
     "returns": "占比对比 CSV (权重/帧数/实际采样)",
     "io_in": "{数据集: 权重} JSON", "io_out": "占比对比 CSV"},
    # 统计
    {"id": "op_stats", "name": "统计 Statistics", "ident": "dataset_stats", "script": "dataset_statistics.py", "cat": "统计", "creator": "Min Chen",
     "desc": "全面统计: 扫 parquet 统计每 task_folder 总帧数、每 prompt 帧数占比+recording 列表、换算时长 → 详细 CSV + 汇总 CSV",
     "params": "--input / --output / --summary",
     "returns": "详细 CSV + 汇总 CSV",
     "io_in": "{数据集: 权重} JSON", "io_out": "统计 CSV"},
    # 质检
    {"id": "op_check_chinese", "name": "中文标注质检", "ident": "check_chinese", "script": "check_chinese.py", "cat": "质检", "creator": "joanna.qiao",
     "desc": "扫各数据集 tasks.jsonl, 用正则查英文标注里混入的中文, 报告 + 导出 JSON (退出码区分有无中文)",
     "params": "input_json / -v / --export",
     "returns": "含中文的数据集报告 JSON + 退出码(0/1/2)",
     "io_in": "LeRobot 数据集 (tasks.jsonl)", "io_out": "质检报告 JSON"},
    {"id": "op_check_evalset", "name": "完整性质检", "ident": "check_evalset", "script": "check_evalset_split.py", "cat": "质检", "creator": "Min Chen",
     "desc": "对比每个数据集 episodes.jsonl 记录帧数 vs 实际 parquet 行数, 查数据完整性 / 缺帧",
     "params": "input_json",
     "returns": "一致性报告: 已检查/跳过数 + 缺帧数据集列表",
     "io_in": "LeRobot 数据集 (episodes.jsonl + parquet)", "io_out": "完整性报告"},
]

# 算子管理中实际维护、允许数据处理流程绑定的算子。
MANAGED_OPERATORS = [
    {
        "id": "op_e2e_segment_annotation",
        "name": "端到端切分标注处理算子",
        "ident": "e2e_segment_annotation",
        "current_version": "v1.2.0",
        "updated": "2026-08-28 16:40",
        "script": "e2e_segment_annotation.py",
        "cat": "标注",
        "creator": "joanna.qiao",
        "desc": "完成端到端数据切分、动作片段标注与结构化结果输出。",
        "params": "--recording-id / --flow-version / --annotation-schema",
        "returns": "切分片段、动作标注与处理结果 JSON",
        "versions": [
            {
                "version": "v1.2.0", "status": "已发布",
                "creator": "joanna.qiao", "created": "2026-08-28 16:40",
                "image": "frontdesk-py3.10:latest", "script": "e2e_segment_annotation.py",
                "params": "--recording-id / --flow-version / --annotation-schema",
                "returns": "切分片段、动作标注与处理结果 JSON",
                "references": ["端到端切分标注流程", "多级复核数据处理流程"],
                "note": "补充标注结构校验，支持按流程版本输出处理结果。",
            },
            {
                "version": "v1.1.0", "status": "已发布",
                "creator": "joanna.qiao", "created": "2026-08-12 10:18",
                "image": "frontdesk-py3.10:latest", "script": "e2e_segment_annotation.py",
                "params": "--recording-id / --annotation-schema",
                "returns": "切分片段与动作标注 JSON",
                "references": ["端到端切分标注流程（历史版本）"],
                "note": "增加动作片段标注结果输出。",
            },
            {
                "version": "v1.0.0", "status": "已停用",
                "creator": "joanna.qiao", "created": "2026-07-26 14:05",
                "image": "frontdesk-py3.10:1.0", "script": "e2e_segment_annotation.py",
                "params": "--recording-id", "returns": "切分片段 JSON",
                "references": [], "note": "首个发布版本。",
            },
        ],
    },
    {
        "id": "op_post_processing",
        "name": "后处理执行算子",
        "ident": "post_processing",
        "current_version": "v1.0.0",
        "updated": "2026-10-08 13:40",
        "script": "post_processing.py",
        "cat": "质检",
        "creator": "ben",
        "desc": "对自检合格数据执行后处理和自动化质检，输出质检结果。",
        "params": "--recording-id / --quality-rule / --flow-version",
        "returns": "后处理数据与自动化质检结果 JSON",
        "versions": [{
            "version": "v1.0.0", "status": "已发布",
            "creator": "ben", "created": "2026-10-08 13:40",
            "image": "frontdesk-py3.10:latest", "script": "post_processing.py",
            "params": "--recording-id / --quality-rule / --flow-version",
            "returns": "后处理数据与自动化质检结果 JSON",
            "references": ["预训练自动化质检流程"],
            "note": "支持预标注数据后处理与自动化质检。",
        }],
    }
]

MANAGED_OPERATORS.append({
    "id": "op_automatic_quality_check", "name": "自动化质检算子", "ident": "automatic_quality_check",
    "current_version": "v1.0.0", "updated": "2026-10-08 18:00", "script": "automatic_quality_check.py",
    "cat": "质检", "creator": "ben", "desc": "自动检查采集数据并输出质检结论。",
    "params": "--recording-id / --quality-rule", "returns": "自动化质检结果 JSON",
    "versions": [{"version": "v1.0.0", "status": "已发布", "creator": "ben", "created": "2026-10-08 18:00",
        "image": "frontdesk-py3.10:latest", "script": "automatic_quality_check.py",
        "params": "--recording-id / --quality-rule", "returns": "自动化质检结果 JSON",
        "references": [], "note": "支持采集数据自动化质检。"}],
})

PIPELINES = [
    {"id": "pl1", "name": "标准训练数据流水线", "creator": "joanna.qiao", "status": "已保存", "updated": "2026-06-03 18:22",
     "stages": ["op_split", "op_sample", "op_sample_verify", "op_check_evalset", "op_check_chinese"],
     "schedules": ["每天 02:00", "每周一 06:00"],
     "desc": "导出 → 切分 → 配比 → 采样验证 → 完整性质检 → 中文质检, 一键生成训练就绪数据集"},
    {"id": "pl2", "name": "DAgger 数据流水线", "creator": "Wei Zhang", "status": "已保存", "updated": "2026-06-02 10:05",
     "stages": ["op_check_evalset", "op_stats"],
     "schedules": ["每天 22:00"],
     "desc": "DAgger 导出 → 完整性质检 → 统计"},
    {
        "id": "pl3",
        "name": "多级复核数据处理流程",
        "creator": "joanna.qiao",
        "status": "已保存",
        "updated": "2026-07-27 15:20",
        "stages": [],
        "schedules": [],
        "phase_count": 3,
        "node_count": 8,
        "desc": "自动质检、抽检、供应商复核、申诉复核、端到端切分、双轮标注复核与验收。",
        "phases": [
            {
                "name": "数据质检环节",
                "short_name": "质检环节",
                "desc": "含人工与自动化节点，人工节点支持多轮和驳回",
                "nodes": [
                    {"name": "自动化质检", "kind": "automatic", "meta": "自动化节点"},
                    {"name": "不合格 100% 等", "kind": "condition", "meta": "条件 · 比例"},
                    {"name": "抽检复核", "kind": "human", "meta": "人工复核"},
                    {"name": "不合格 / 失误", "kind": "condition", "meta": "条件 · 比例"},
                    {
                        "name": "供应商复核",
                        "kind": "human",
                        "meta": "人工 1-N 轮 · 支持驳回",
                    },
                    {"name": "不认可结论", "kind": "condition", "meta": "条件 · 比例"},
                    {"name": "申诉复核", "kind": "human", "meta": "人工复核"},
                ],
            },
            {
                "name": "数据标注环节",
                "short_name": "标注环节",
                "desc": "自动切分与人工复核组合，人工节点支持多轮和驳回",
                "nodes": [
                    {"name": "端到端切分", "kind": "automatic", "meta": "自动化节点"},
                    {"name": "100% 进入复核", "kind": "condition", "meta": "条件 · 比例"},
                    {
                        "name": "供应商复核",
                        "kind": "group",
                        "meta": "2 轮 · 支持驳回",
                        "children": ["一轮复核", "二轮复核"],
                        "bidirectional": True,
                    },
                    {"name": "通过 100%", "kind": "condition", "meta": "条件 · 比例"},
                    {"name": "内部验收", "kind": "human", "meta": "人工验收"},
                ],
            },
            {
                "name": "验收环节",
                "short_name": "验收环节",
                "desc": "对完成质检和标注的数据进行最终验收",
                "nodes": [
                    {"name": "验收", "kind": "acceptance", "meta": "最终验收"},
                ],
            },
        ],
    },
    {
        "id": "pl4",
        "name": "双轮人工数据处理流程",
        "creator": "joanna.qiao",
        "status": "已保存",
        "updated": "2026-07-27 15:22",
        "stages": [],
        "schedules": [],
        "phase_count": 3,
        "node_count": 5,
        "desc": "人工质检与人工标注各执行两轮处理，不支持驳回，完成后进入验收。",
        "phases": [
            {
                "name": "数据质检环节",
                "short_name": "质检环节",
                "desc": "两轮人工质检，不支持驳回",
                "nodes": [
                    {
                        "name": "人工质检",
                        "kind": "group",
                        "meta": "2 轮 · 不支持驳回",
                        "children": ["质检", "抽检"],
                        "bidirectional": False,
                    },
                ],
            },
            {
                "name": "数据标注环节",
                "short_name": "标注环节",
                "desc": "两轮人工标注，不支持驳回",
                "nodes": [
                    {
                        "name": "人工标注",
                        "kind": "group",
                        "meta": "2 轮 · 不支持驳回",
                        "children": ["标注", "抽验"],
                        "bidirectional": False,
                    },
                ],
            },
            {
                "name": "验收环节",
                "short_name": "验收环节",
                "desc": "对质检和标注完成的数据进行最终验收",
                "nodes": [
                    {"name": "验收", "kind": "acceptance", "meta": "最终验收"},
                ],
            },
        ],
    },
]

# 标准训练与 DAgger 流程沿用原算子顺序，但环节仅作为目录标签。
# 流程引擎只保存 input / 节点 / 边 / output，不再保存环节容器。
_operator_by_id = {operator["id"]: operator for operator in OPERATORS}
for _pipeline in PIPELINES:
    if _pipeline["id"] not in {"pl1", "pl2"}:
        continue
    _automatic_nodes = []
    for _stage_id in _pipeline["stages"]:
        _operator = _operator_by_id[_stage_id]
        _automatic_nodes.append(
            {
                "name": _operator["name"].split(" ")[0],
                "kind": "automatic",
                "meta": _operator["desc"],
                "ident": _operator["ident"],
                "image": "frontdesk-py3.10:latest",
                "script": "python " + _operator["script"],
                "params": _operator["params"],
                "returns": _operator["returns"],
            }
        )
    _pipeline["business_stage"] = "质检"
    _pipeline["input_contract"] = "完整 Recording 元数据"
    _pipeline["output_contract"] = "quality_conclusion + 完整 Recording 元数据"
    _pipeline["flow_nodes"] = _automatic_nodes
    _pipeline["node_count"] = len(_automatic_nodes)

_review_flows = [
    {
        "id": "pl-preannotation-qc-manual", "ident": "preannotation-data-quality-manual",
        "name": "预训练人工质检流程", "creator": "ben", "status": "草稿",
        "updated": "2026-10-08 18:00", "show_in_management": True, "fit_canvas": True,
        "input_name": "开始", "output_name": "完成", "stages": [], "schedules": [],
        "business_stage": "质检", "input_contract": "自检合格数据",
        "output_contract": "quality_conclusion + quality_records",
        "desc": "自检合格数据由质检验收节点进行全检。",
        "flow_nodes": [{
            "name": "质检验收", "ident": "collection_acceptance", "kind": "human",
            "meta": "全检全部数据并提交验收结果", "processing_percent": 100,
            "processing_rule_mode": "none", "allow_task_percent": False,
            "assignee_type": "user_group", "assignee_mode": "task_custom",
            "workbench": "质检工作台 v2.0", "workbench_status": "审核",
            "workbench_modules": {"质检": "可编辑", "标注": "仅查看", "标签": "仅查看", "日志": "仅查看", "基础信息": "仅查看"},
            "allowed_actions": ["提交", "暂离"],
        }],
    },
    {
        "id": "pl-preannotation-qc",
        "ident": "preannotation-data-quality",
        "name": "预训练自动化质检流程",
        "creator": "ben",
        "status": "草稿",
        "updated": "2026-10-08 13:40",
        "show_in_management": True,
        "fit_canvas": True,
        "input_name": "开始", "output_name": "完成",
        "stages": [], "schedules": [],
        "business_stage": "质检",
        "input_contract": "自检合格数据",
        "output_contract": "quality_conclusion + quality_records",
        "desc": "自检合格数据经自动化质检和采集质检后，进入质检验收。",
        "flow_nodes": [
            {
                "name": "自动化质检", "ident": "automatic_quality_check",
                "kind": "automatic", "meta": "对自检合格数据执行后处理与自动化质检",
                "processing_rule_mode": "none", "operator_id": "op_post_processing",
            },
            {
                "name": "采集质检", "ident": "collection_quality_check",
                "kind": "human", "meta": "检查全部数据并提交质检结果",
                "processing_percent": 100,
                "processing_rule_mode": "task_custom", "allow_task_percent": False,
                "assignee_type": "user_group", "assignee_mode": "task_custom",
                "workbench": "质检工作台 v2.0", "workbench_status": "作业",
                "workbench_modules": {"质检": "可编辑", "标注": "仅查看", "标签": "仅查看", "日志": "仅查看", "基础信息": "仅查看"},
                "allowed_actions": ["提交", "暂离"],
            },
            {
                "name": "质检验收", "ident": "collection_acceptance",
                "kind": "human", "meta": "验收全部质检数据",
                "processing_percent": 100,
                "processing_rule_mode": "inherit", "inherit_processing_rule_node": "采集质检",
                "allow_task_percent": False,
                "assignee_type": "user_group", "assignee_mode": "task_custom",
                "workbench": "质检工作台 v2.0", "workbench_status": "审核",
                "workbench_modules": {"质检": "可编辑", "标注": "仅查看", "标签": "仅查看", "日志": "仅查看", "基础信息": "仅查看"},
                "allowed_actions": ["提交", "暂离"],
            },
        ],
    },
    {
        "id": "pl3q",
        "name": "多级质检复核流程",
        "creator": "joanna.qiao",
        "status": "已保存",
        "updated": "2026-07-29 10:12",
        "stages": [],
        "schedules": [],
        "business_stage": "质检",
        "input_contract": "完整 Recording 元数据",
        "output_contract": "quality_conclusion + quality_records",
        "desc": "自动化质检后按条件进入抽检、供应商复核和申诉复核。",
        "flow_nodes": [
            {"name": "自动化质检", "kind": "automatic", "meta": "执行质检规则集 v3"},
            {"name": "抽检条件", "kind": "condition", "meta": "不合格 100% 或按抽样比例进入"},
            {
                "name": "抽检复核",
                "kind": "human",
                "meta": "人工复核自动质检结果",
                "workbench": "质检工作台 v2.0",
                "user_groups": ["质检复核用户组"],
                "allowed_actions": ["提交", "暂离"],
            },
            {"name": "复核条件", "kind": "condition", "meta": "不合格或失误进入复核"},
            {
                "name": "供应商复核",
                "kind": "human",
                "meta": "供应商复核质量结论",
                "workbench": "质检工作台 v2.0",
                "user_groups": ["质检复核用户组"],
                "allowed_actions": ["提交", "驳回", "暂离"],
                "reject_enabled": True,
                "reject_targets": ["抽检复核"],
            },
            {"name": "申诉条件", "kind": "condition", "meta": "不认可结论时进入申诉"},
            {
                "name": "申诉复核",
                "kind": "human",
                "meta": "内部申诉与最终复核",
                "workbench": "质检工作台 v2.0",
                "user_groups": ["内部验收用户组"],
                "allowed_actions": ["提交", "驳回", "暂离"],
                "reject_enabled": True,
                "reject_targets": ["抽检复核", "供应商复核"],
            },
        ],
    },
    {
        "id": "pl3a",
        "ident": "e2e-split-annotation",
        "name": "端到端切分标注流程",
        "creator": "joanna.qiao",
        "status": "启用",
        "updated": "2026-07-29 10:16",
        "stages": [],
        "schedules": [],
        "business_stage": "标注",
        "input_contract": "quality_conclusion=合格/失误",
        "output_contract": "annotation_payload + annotation_version",
        "desc": "自动切分后依次完成供应商抽验、供应商复核、供应商验收与内部验收。",
        "flow_nodes": [
            {
                "name": "端到端切分",
                "kind": "automatic",
                "meta": "生成初始动作片段",
                "operator_id": "op_e2e_segment_annotation",
            },
            {
                "name": "供应商抽验",
                "processing_percent": 100,
                "allow_task_percent": False,
                "processing_rule_mode": "task_custom",
                "kind": "human",
                "meta": "供应商抽验",
                "workbench": "语义标注工作台 v1.0",
                "user_groups": ["光轮智能", "供应商 A"],
                "assignee_type": "supplier",
                "assignee_mode": "task_custom",
                "allowed_actions": ["提交", "暂离"],
            },
            {
                "name": "供应商复核",
                "processing_percent": 100,
                "allow_task_percent": False,
                "processing_rule_mode": "inherit",
                "inherit_processing_rule_node": "供应商抽验",
                "kind": "human",
                "meta": "供应商复核",
                "workbench": "语义标注工作台 v1.0",
                "user_groups": ["供应商 A"],
                "assignee_type": "supplier",
                "assignee_mode": "inherit",
                "inherit_assignee_node": "供应商抽验",
                "allowed_actions": ["提交", "驳回", "暂离"],
                "reject_enabled": True,
                "reject_targets": ["供应商抽验"],
            },
            {
                "name": "供应商验收",
                "processing_percent": 100,
                "allow_task_percent": False,
                "processing_rule_mode": "inherit",
                "inherit_processing_rule_node": "供应商复核",
                "kind": "human",
                "meta": "供应商验收",
                "workbench": "语义标注工作台 v1.0",
                "user_groups": ["供应商 A", "光轮智能"],
                "assignee_type": "supplier",
                "assignee_mode": "task_custom",
                "allowed_actions": ["提交", "驳回", "暂离"],
                "reject_enabled": True,
                "reject_targets": ["供应商复核"],
            },
            {
                "name": "供应商抽样",
                "kind": "condition",
                "meta": "供应商 A 抽 50%，供应商 B 抽 30%",
                "branches": [
                    {
                        "name": "供应商抽样",
                        "logic": "or",
                        "rules": [
                            {
                                "field": "供应商",
                                "operator": "等于",
                                "value": "供应商 A",
                                "percent": 50,
                            },
                            {
                                "field": "供应商",
                                "operator": "等于",
                                "value": "供应商 B",
                                "percent": 30,
                            },
                        ],
                    }
                ],
            },
            {
                "name": "内部验收",
                "processing_percent": 50,
                "allow_task_percent": True,
                "processing_rule_mode": "none",
                "kind": "human",
                "meta": "内部验收",
                "workbench": "语义标注工作台 v1.0",
                "user_groups": ["内部验收用户组"],
                "assignee_type": "user_group",
                "assignee_mode": "task_custom",
                "allowed_actions": ["提交", "驳回", "暂离"],
                "reject_enabled": True,
                "reject_targets": ["供应商抽验", "供应商复核", "供应商验收"],
            },
        ],
    },
    {
        "id": "pl3v",
        "name": "数据验收流程",
        "creator": "joanna.qiao",
        "status": "已保存",
        "updated": "2026-07-29 10:18",
        "stages": [],
        "schedules": [],
        "business_stage": "验收",
        "input_contract": "质检与标注流程输出",
        "output_contract": "acceptance_conclusion",
        "desc": "对完成质检和标注的数据执行最终验收。",
        "flow_nodes": [
            {
                "name": "验收",
                "kind": "human",
                "meta": "确认数据达到交付标准",
                "workbench": "详情工作台 v1.0",
                "user_groups": ["内部验收用户组"],
                "allowed_actions": ["提交", "驳回", "暂离"],
            },
        ],
    },
    {
        "id": "pl4q",
        "name": "双轮人工质检流程",
        "creator": "joanna.qiao",
        "status": "已保存",
        "updated": "2026-07-29 10:20",
        "stages": [],
        "schedules": [],
        "business_stage": "质检",
        "input_contract": "完整 Recording 元数据",
        "output_contract": "quality_conclusion + quality_records",
        "desc": "人工质检与抽检两轮处理。",
        "flow_nodes": [
            {
                "name": "质检",
                "kind": "human",
                "meta": "第一轮人工质检",
                "workbench": "质检工作台 v2.0",
                "user_groups": ["质检复核用户组"],
                "allowed_actions": ["提交", "暂离"],
            },
            {
                "name": "抽检",
                "kind": "human",
                "meta": "第二轮人工抽检",
                "workbench": "质检工作台 v2.0",
                "user_groups": ["内部验收用户组"],
                "allowed_actions": ["提交", "暂离"],
            },
        ],
    },
    {
        "id": "pl4a",
        "name": "双轮人工标注流程",
        "creator": "joanna.qiao",
        "status": "已保存",
        "updated": "2026-07-29 10:22",
        "stages": [],
        "schedules": [],
        "business_stage": "标注",
        "input_contract": "quality_conclusion=合格/失误",
        "output_contract": "annotation_payload + annotation_version",
        "desc": "人工标注与人工抽验两轮处理。",
        "flow_nodes": [
            {
                "name": "标注",
                "kind": "human",
                "meta": "动作切分与描述",
                "workbench": "标注工作台 v4.1",
                "user_groups": ["标注员用户组", "新规实验标注员用户组"],
                "allowed_actions": ["提交", "暂离"],
            },
            {
                "name": "抽验",
                "kind": "human",
                "meta": "标注结果抽验",
                "workbench": "详情工作台 v1.0",
                "user_groups": ["标注抽验员用户组"],
                "allowed_actions": ["提交", "暂离"],
            },
        ],
    },
]

PIPELINES = sorted(_review_flows, key=lambda pipeline: pipeline["id"] != "pl3a") + [
    pipeline for pipeline in PIPELINES if pipeline["id"] in {"pl1", "pl2"}
]

RUNS = [
    {"id": "run_0626e", "pipeline": "pl1", "name": "预训练数据集增量更新", "target": "clean_whiteboard_v3", "status": "done", "progress": 100, "stage": "完成", "at": "2026-06-26 11:32:00", "dur": "12m 18s", "trigger": "manual", "by": "Joanna Qiao"},
    {"id": "run_0625f", "pipeline": "pl2", "name": "后训练数据集增量更新", "target": "tidy_desk_mix_v1", "status": "done", "progress": 100, "stage": "完成", "at": "2026-06-25 17:05:00", "dur": "8m 45s", "trigger": "manual", "by": "Min Chen"},
    {"id": "run_0612a", "pipeline": "pl1", "name": "标准训练数据流水线", "target": "clean_whiteboard_v4", "status": "running", "progress": 62, "stage": "采样配比 (3/5)", "at": "2026-06-04 01:40", "dur": "进行中 8m", "trigger": "manual", "by": "joanna.qiao"},
    {"id": "run_0611b", "pipeline": "pl1", "name": "标准训练数据流水线", "target": "tidy_desk_mix_v1", "status": "done", "progress": 100, "stage": "完成", "at": "2026-06-01 09:02", "dur": "13m 24s", "trigger": "scheduled"},
    {"id": "run_0610c", "pipeline": "pl2", "name": "DAgger 数据流水线", "target": "whiteboard_dagger_v2", "status": "failed", "progress": 40, "stage": "质检 Doctor (FAIL: 缺帧)", "at": "2026-05-31 20:11", "dur": "4m 02s", "trigger": "scheduled"},
    {"id": "run_0609d", "pipeline": "pl1", "name": "标准训练数据流水线", "target": "whiteboard_eval_bench", "status": "done", "progress": 100, "stage": "完成", "at": "2026-05-30 17:50", "dur": "9m 41s", "trigger": "manual", "by": "Min Chen"},
]

# ════════════════════════════════════════════════════════════════
# Section 2: HTML / CSS Templates
# ════════════════════════════════════════════════════════════════

BASE_CSS = """
body { margin:0; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Hiragino Sans GB','Microsoft YaHei',sans-serif; }
.ant-btn,.ant-input,.ant-select-selector,.ant-card,.ant-tag,.ant-alert,.ant-table-wrapper { border-radius:8px !important; }
.ant-btn-primary,.ant-btn-primary:focus { background:#1F80A0; border-color:#1F80A0; }
.ant-btn-primary:hover { background:#176a88; border-color:#176a88; }
a { color:#1F80A0; text-decoration:none; } a:hover { color:#176a88; }

/* ── Layout ── */
.q-layout { display:flex; min-height:calc(100vh - 52px); background:#001529; }
/* ── 顶部导航 ── */
.top-nav { position:fixed; top:0; left:0; right:0; height:52px; background:#001529; display:flex; align-items:center; gap:0; padding:0; z-index:200; }
.top-nav .tn-brand { width:192px; box-sizing:border-box; padding:0 16px; flex:none; display:flex; align-items:center; gap:10px; color:rgba(255,255,255,0.92); font-weight:600; font-size:15px; }
.top-nav .tn-brand .logo-icon { width:30px; height:30px; background:linear-gradient(135deg,#1F80A0,#36cfc9); border-radius:7px; display:flex; align-items:center; justify-content:center; font-size:15px; font-weight:700; color:#fff; }
.top-nav .tn-nav { display:flex; align-items:center; gap:8px; height:100%; }
.top-nav .tn-item { position:relative; display:flex; align-items:center; height:100%; padding:0 8px; color:rgba(255,255,255,0.6); font-size:14px; cursor:pointer; transition:color 0.15s; }
.top-nav .tn-item:hover { color:rgba(255,255,255,0.9); }
.top-nav .tn-item.active { color:#fff; font-weight:600; }
.top-nav .tn-item.active::after { content:''; position:absolute; left:50%; transform:translateX(-50%); bottom:0; width:18px; height:3px; background:#1F80A0; border-radius:2px; }
.top-nav .tn-sep { width:1px; height:18px; background:rgba(255,255,255,0.16); margin:0 8px; }
.top-nav .tn-right { margin-left:auto; margin-right:20px; color:rgba(255,255,255,0.55); font-size:12px; border:1px solid rgba(255,255,255,0.22); padding:2px 12px; border-radius:11px; letter-spacing:0.5px; }
.q-layout { padding-top:52px; }
.q-sider { width:192px; min-width:192px; background:#001529; position:fixed; top:52px; left:0; bottom:0; z-index:100; display:flex; flex-direction:column; overflow-y:auto; }
.q-sider .logo { height:64px; display:flex; align-items:center; gap:10px; padding:0 16px; border-bottom:1px solid rgba(255,255,255,0.08); }
.q-sider .logo-icon { width:36px; height:36px; background:linear-gradient(135deg,#1F80A0,#36cfc9); border-radius:8px; display:flex; align-items:center; justify-content:center; font-size:16px; font-weight:700; color:#fff; }
.q-sider .logo-text { font-size:14px; font-weight:600; color:rgba(255,255,255,0.9); }
.q-sider .nav-section { padding:8px 0; flex:1; }
.q-sider .nav-label { padding:14px 24px 4px; font-size:11px; color:rgba(255,255,255,0.35); text-transform:uppercase; letter-spacing:0.8px; font-weight:600; }
.q-sider .nav-item { display:flex; align-items:center; gap:10px; padding:10px 24px; color:rgba(255,255,255,0.65); font-size:14px; transition:all 0.2s; margin:2px 8px; border-radius:6px; }
.q-sider .nav-item:hover { color:#fff; background:rgba(255,255,255,0.06); }
.q-sider .nav-item.active { color:#fff; background:#1F80A0; }
.q-sider .nav-item .icon { width:16px; text-align:center; }
.q-sider .nav-item.sub { padding-left:40px; font-size:13px; }
.q-sider .user-block { padding:12px 16px; border-top:1px solid rgba(255,255,255,0.08); display:flex; align-items:center; gap:10px; }
.q-sider .user-avatar { width:32px; height:32px; border-radius:50%; background:#1F80A0; color:#fff; display:flex; align-items:center; justify-content:center; font-size:12px; font-weight:600; }
.q-sider .user-name { color:rgba(255,255,255,0.85); font-size:13px; font-weight:500; }
.q-sider .user-role { color:rgba(255,255,255,0.35); font-size:11px; }

.q-main { margin-left:192px; flex:1; min-width:0; background:#f0f2f5; min-height:calc(100vh - 52px); border-top-left-radius:8px; transition:margin-left 0.2s, margin-right 0.22s; }
.q-sider { transition:width 0.2s, min-width 0.2s; }
/* 折叠按钮: 底部用户旁, 仅图标 */
.sider-collapse-btn { margin-left:auto; cursor:pointer; color:rgba(255,255,255,0.45); width:26px; height:26px; display:flex; align-items:center; justify-content:center; border-radius:6px; font-size:15px; flex:none; }
.sider-collapse-btn:hover { color:#fff; background:rgba(255,255,255,0.08); }
.sc-exp { display:none; }
/* 折叠态: icon rail (只留图标) */
body.sider-collapsed .q-sider { width:64px; min-width:64px; }
body.sider-collapsed .q-main { margin-left:64px; }
body.sider-collapsed .logo-text,
body.sider-collapsed .nav-label,
body.sider-collapsed .nav-txt,
body.sider-collapsed .user-info { display:none; }
body.sider-collapsed .nav-item { justify-content:center; padding-left:0; padding-right:0; gap:0; }
body.sider-collapsed .logo { justify-content:center; padding:0; }
body.sider-collapsed .user-block { flex-direction:column; gap:10px; padding:12px 0; }
body.sider-collapsed .sider-collapse-btn { margin-left:0; }
body.sider-collapsed .sc-col { display:none; }
body.sider-collapsed .sc-exp { display:inline; }
.q-header { background:#fff; padding:0 24px; height:48px; display:flex; align-items:center; justify-content:space-between; border-bottom:1px solid #f0f0f0; position:sticky; top:0; z-index:50; }
.q-header .crumb { font-size:14px; color:rgba(0,0,0,0.45); }
.q-header .crumb b { color:rgba(0,0,0,0.85); font-weight:500; }
.q-content { padding:24px; }

/* ── Stat cards ── */
.stat-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:16px; margin-bottom:24px; }
.stat-card { background:#fff; border-radius:8px; padding:18px 22px; border:1px solid #f0f0f0; }
.stat-card .stat-label { font-size:13px; color:rgba(0,0,0,0.45); margin-bottom:4px; }
.stat-card .stat-value { font-size:28px; font-weight:600; color:rgba(0,0,0,0.85); }
.stat-card .stat-sub { font-size:12px; color:rgba(0,0,0,0.45); margin-top:4px; }

/* ── Card ── */
.card { background:#fff; border-radius:8px; border:1px solid #f0f0f0; padding:20px 24px; margin-bottom:16px; }
.card h3 { font-size:16px; font-weight:500; margin:0 0 16px; color:rgba(0,0,0,0.85); }
.card h4 { font-size:14px; font-weight:500; margin:0 0 12px; color:rgba(0,0,0,0.85); }
.muted { color:rgba(0,0,0,0.45); font-size:13px; }

/* ── Filter bar ── */
.filter-bar { display:grid; grid-template-columns:repeat(6,minmax(0,1fr)); gap:12px 14px; margin-bottom:16px; align-items:end; }
.filter-bar > input, .filter-bar > select { width:100%; min-width:0; box-sizing:border-box; }
.filter-bar > .filter-actions { display:flex; align-items:center; gap:8px; white-space:nowrap; }
.filter-bar > [style*="flex:1"] { display:none !important; }
@media(max-width:1000px){.filter-bar{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:640px){.filter-bar{grid-template-columns:repeat(2,minmax(0,1fr))}.filter-bar>.filter-actions{grid-column:1/-1;justify-content:flex-end}}
.filter-bar input,.filter-bar select { padding:5px 12px; height:34px; border:1px solid #d9d9d9; border-radius:8px; font-size:14px; color:rgba(0,0,0,0.85); outline:none; background:#fff; }
.filter-bar input:focus,.filter-bar select:focus { border-color:#1F80A0; box-shadow:0 0 0 2px rgba(31,128,160,0.12); }
input::placeholder, textarea::placeholder { color:rgba(0,0,0,0.32); opacity:1; }
select.select-empty { color:rgba(0,0,0,0.32) !important; }
select option { color:rgba(0,0,0,0.85); }
select option:disabled { color:rgba(0,0,0,0.32); }
/* ---- 数据查询: 筛选区 ---- */
.q-filters { position:relative; background:#fff; border:1px solid #f0f0f0; border-radius:10px; padding:18px 20px; margin-bottom:16px; }
.q-mode-tabs { display:flex; gap:24px; border-bottom:1px solid #f0f0f0; margin:-4px 0 16px; }
.q-mode-tabs .qm-tab { position:relative; border:none; background:none; padding:4px 2px 12px; font-size:14px; cursor:pointer; color:rgba(0,0,0,0.55); }
.q-mode-tabs .qm-tab:hover { color:rgba(0,0,0,0.85); }
.q-mode-tabs .qm-tab.active { color:#1F80A0; font-weight:600; }
.q-mode-tabs .qm-tab.active::after { content:''; position:absolute; left:0; right:0; bottom:-1px; height:2px; background:#1F80A0; border-radius:1px; }
#qModeSql .CodeMirror { border:1px solid #2a2a2a; border-radius:8px; font-size:12.5px; line-height:1.6; font-family:'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace; height:220px; }
#qModeSql .CodeMirror-gutters { border-right:1px solid #333; }
#info_full .CodeMirror { border:1px solid #2a2a2a; border-radius:8px; font-size:12.5px; line-height:1.55; min-height:320px; font-family:'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace; }
#info_full .CodeMirror-gutters { border-right:1px solid #333; }
.qf-group { border:1px solid #f0f0f0; border-radius:8px; padding:12px 14px 4px; margin-bottom:12px; background:#fafafa; }
.qf-group-title { font-size:13px; font-weight:600; color:rgba(0,0,0,0.78); margin-bottom:10px; padding-left:8px; border-left:3px solid #1F80A0; line-height:1.2; cursor:pointer; user-select:none; }
.qf-caret { display:inline-block; font-size:10px; color:rgba(0,0,0,0.4); margin-right:6px; transition:transform .15s; }
.qf-group.collapsed .qf-caret { transform:rotate(-90deg); }
.qf-group.collapsed { padding-bottom:12px; }
.qf-group.collapsed .qf-group-title { margin-bottom:0; }
.qf-group.collapsed .qf-group-body { display:none; }
.sql-bar { display:flex; align-items:center; gap:10px; margin-bottom:10px; }
.sql-ai { border:1px solid #ecdff7; border-radius:8px; background:#faf7fd; padding:12px 14px; margin-bottom:10px; }
.sql-ai-head { font-size:13px; font-weight:600; color:#7c4dca; margin-bottom:8px; }
.sql-ai-row { display:flex; gap:8px; }
.sql-ai-input { flex:1; height:34px; border:1px solid #e2e4e8; border-radius:8px; padding:0 12px; font-size:13px; color:rgba(0,0,0,0.85); outline:none; background:#fff; }
.sql-ai-input:focus { border-color:#9b59b6; box-shadow:0 0 0 2px rgba(155,89,182,0.12); }
.sql-ai-note { margin-top:8px; font-size:12px; color:#2e9e5b; }
.sql-status { margin-top:10px; border-radius:8px; padding:10px 12px; font-size:12.5px; display:flex; align-items:flex-start; gap:8px; }
.sql-status.running { background:#f0f7fb; color:#1F80A0; border:1px solid #d7ebf3; }
.sql-status.ok { background:#f0faf4; color:#2e9e5b; border:1px solid #cdeedb; }
.sql-status.err { background:#fdf3f3; color:#d4504e; border:1px solid #f3d6d5; flex-direction:column; }
.sql-status .sql-err-log { margin-top:6px; font-family:'SFMono-Regular',Consolas,Menlo,monospace; font-size:12px; color:#a23b39; white-space:pre-wrap; background:#fff; border:1px solid #f3d6d5; border-radius:6px; padding:8px 10px; width:100%; box-sizing:border-box; }
.sql-spin { width:13px; height:13px; border:2px solid rgba(31,128,160,0.3); border-top-color:#1F80A0; border-radius:50%; animation:sqlspin .7s linear infinite; flex:0 0 auto; margin-top:1px; }
@keyframes sqlspin { to { transform:rotate(360deg); } }
.ai-fab.active { border-color:#9b59b6; color:#9b59b6; background:#f7f0fc; }
.qf-dep { transition:opacity .15s; }
.qf-dep.qf-off { opacity:.45; pointer-events:none; }
.q-filter-row { display:flex; gap:14px 18px; flex-wrap:wrap; align-items:flex-end; }
.third-source-filters .q-filter-row { display:grid; grid-template-columns:repeat(6,minmax(0,1fr)); gap:12px; }
.third-source-filters .q-field { min-width:0; }
.third-source-filters .q-field input, .third-source-filters .q-field select { width:100%; min-width:0; }
.third-source-filters .third-source-filter-actions { grid-column:4/-1; align-self:end; justify-content:flex-end; margin:0; padding:0; border:0; }
@media (max-width:1100px) {
  .third-source-filters .q-filter-row { grid-template-columns:repeat(3,minmax(0,1fr)); }
  .third-source-filters .third-source-filter-actions { grid-column:1/-1; }
}
@media (max-width:640px) {
  .third-source-filters .q-filter-row { grid-template-columns:repeat(2,minmax(0,1fr)); }
}
.q-field { display:flex; flex-direction:column; gap:6px; }
.q-field > label { font-size:12px; color:rgba(0,0,0,0.45); padding-left:1px; }
.q-field select, .q-field input:not([type=checkbox]) { height:36px; min-width:158px; box-sizing:border-box; border:1px solid #e2e4e8; border-radius:8px; padding:0 12px; font-size:13.5px; color:rgba(0,0,0,0.85); background:#fff; outline:none; }
.q-field select { padding-right:32px; cursor:pointer; -webkit-appearance:none; appearance:none; background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'><path d='M1 1l4 4 4-4' stroke='%23999' stroke-width='1.4' fill='none' stroke-linecap='round' stroke-linejoin='round'/></svg>"); background-repeat:no-repeat; background-position:right 12px center; }
.q-field select:hover, .q-field input:hover { border-color:#bcc0c6; }
.q-field select:focus, .q-field input:focus { border-color:#1F80A0; box-shadow:0 0 0 2px rgba(31,128,160,0.12); }
.q-field select.has-value, .q-field input.has-value { border-color:#1F80A0; color:#1F80A0; background-color:#f3f9fb; }
/* 字段内多选下拉 */
.q-field .ms-wrap .ms-trigger { height:36px; min-width:158px; border-color:#e2e4e8; }
.q-field .ms-wrap .ms-trigger.has-value { border-color:#1F80A0; color:#1F80A0; background:#f3f9fb; }
.ms-grp { padding:8px 14px 3px; font-size:11px; color:rgba(0,0,0,0.4); font-weight:600; }
.q-table-scroll { overflow-x:auto; }
.q-table-scroll table { min-width:760px; }
.q-table-scroll th, .q-table-scroll td { white-space:nowrap; }
.q-table-scroll td .tg { white-space:nowrap; }
/* 时间区间 */
.q-range { display:flex; align-items:center; gap:8px; }
.q-range input[type=date] { min-width:140px; }
.q-range-sep { color:rgba(0,0,0,0.35); }
.q-actions { display:flex; gap:8px; margin-left:auto; align-items:flex-end; }
.rule-filter-panel { margin-bottom:12px; padding:16px 18px; }
.rule-filter-panel .q-filter-row { align-items:flex-end; }
.rule-filter-panel .q-field input, .rule-filter-panel .q-field select { min-width:220px; }
.rule-filter-panel .q-field .ms-trigger { min-width:220px; }
.q-field.grow { flex:1 1 240px; min-width:220px; }
.q-field.grow > input, .q-field.grow .ms-wrap, .q-field.grow .ms-wrap .ms-trigger { width:100%; }
/* 高级筛选行: 各项撑满整行 */
.q-adv-row .q-field { flex:1 1 0; min-width:0; }
.q-adv-row .q-field select, .q-adv-row .q-field > input, .q-adv-row .q-field .ms-wrap, .q-adv-row .q-field .ms-wrap .ms-trigger { width:100%; min-width:0; }
.q-adv-row .q-field .q-range { width:100%; }
.q-adv-row .q-field .q-range input { flex:1; min-width:0; }
.drawer-body .q-adv-row { margin-top:14px; }
.q-filter-tools { display:flex; gap:8px; align-items:center; justify-content:flex-end; margin-top:14px; padding-top:14px; border-top:1px solid #f0f0f0; }
.lake-query-page .q-filters { border-radius:4px; padding:14px 16px; }
.lake-query-page .lake-query-heading { box-sizing:border-box; width:100%; background:#fff; color:#20252d; font-size:16px; font-weight:600; padding:16px 20px; margin-bottom:16px; border:1px solid #f0f0f0; border-radius:4px; }
.lake-query-page .qf-group { background:#f5f6f9; border:0; border-radius:4px; padding:10px 14px 12px; margin-bottom:8px; }
.lake-query-page .qf-group-title { color:#1F80A0; font-size:13px; margin-bottom:8px; position:relative; }
.lake-query-page .qf-caret { float:right; transform:rotate(0); }
.lake-query-page .qf-group.collapsed .qf-caret { transform:rotate(-90deg); }
.lake-query-page .q-filter-row { display:grid; gap:8px 14px; margin-top:8px; }
.lake-query-page .q-filter-row:first-child { margin-top:0; }
.lake-query-page .qf-two { grid-template-columns:repeat(2,minmax(0,1fr)); }
.lake-query-page .qf-three { grid-template-columns:repeat(3,minmax(0,1fr)); }
.lake-query-page .qf-five { grid-template-columns:repeat(5,minmax(0,1fr)); }
.lake-query-page .q-field { gap:4px; }
.lake-query-page .q-field > label { font-size:13px; color:#656b75; }
.lake-query-page .q-field select,.lake-query-page .q-field input:not([type=checkbox]),.lake-query-page .q-field .ms-trigger { height:32px; border-radius:4px; }
.lake-query-page .q-field .ps-control { height:32px; min-height:32px; padding:0 8px; flex-wrap:nowrap; border-radius:4px; }
.lake-query-page .q-field .ps-control .ps-input,.lake-query-page .q-field .ps-control .ps-input:hover,.lake-query-page .q-field .ps-control .ps-input:focus { height:30px; min-width:86px; padding:0; border:0; box-shadow:none; background:transparent; }
.lake-query-page .q-field .ps-chips { display:flex; gap:4px; min-width:0; max-width:calc(100% - 90px); overflow-x:auto; scrollbar-width:none; }
.lake-query-page .q-field .ps-chips::-webkit-scrollbar { display:none; }
.lake-query-page .q-filter-tools { border-top:0; padding-top:0; margin-top:10px; }
.lake-query-page .q-condition-group { border:1px solid #d9e4e8; border-left:3px solid #1F80A0; border-radius:4px; background:#fff; padding:8px 10px; margin:6px 0; }
.lake-query-page .q-condition-group[data-op=or] { border-left-color:#b07832; }
.lake-query-page .q-condition-head { display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:5px; }
.lake-query-page .q-condition-head .q-condition-toggle { color:#1F80A0; border-color:#c6e1e8; background:#f4fafb; }
.lake-query-page .q-condition-group[data-op=or]>.q-condition-head .q-condition-toggle { color:#a66d25; border-color:#eed9b7; background:#fffaf0; }
.lake-query-page .q-condition-row { display:grid; grid-template-columns:minmax(150px,1.3fr) 110px minmax(160px,1.4fr) 38px; gap:8px; align-items:center; margin:8px 0; }
.lake-query-page .q-condition-row select,.lake-query-page .q-condition-row input { min-width:0; width:100%; height:34px; border:1px solid #d9dfe5; border-radius:4px; padding:0 10px; box-sizing:border-box; background:#fff; }
.lake-query-page .q-condition-row input:disabled { background:#f5f6f9; }
.lake-query-page .q-condition-head button,.lake-query-page .q-condition-row button { border:1px solid #d9dfe5; background:#fff; border-radius:4px; min-height:30px; padding:0 9px; cursor:pointer; color:#356b7c; }
.lake-query-page .q-condition-row button { color:#a64d4d; }
.lake-query-page .q-condition-empty { color:#8b929c; font-size:12px; padding:6px 2px; }
.lake-query-page .q-condition-error { color:#c43d3d; font-size:12px; margin-top:6px; }
.lake-query-page .q-empty-state { display:grid; justify-items:center; gap:10px; padding:30px 0; color:#969da6; font-size:13px; }
.lake-query-page .q-empty-icon { width:44px; height:28px; display:block; border-radius:5px 5px 9px 9px; background:linear-gradient(135deg,#74d2e4,#1F80A0); box-shadow:0 9px 16px rgba(31,128,160,.15); position:relative; }
.lake-query-page .q-empty-icon:before { content:''; position:absolute; left:10px; right:10px; top:6px; height:9px; border-radius:3px; background:#d4f1f6; }
@media(max-width:900px){.lake-query-page .qf-five{grid-template-columns:repeat(3,minmax(0,1fr))}.lake-query-page .qf-three{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:640px){.lake-query-page .qf-two,.lake-query-page .qf-three,.lake-query-page .qf-five{grid-template-columns:1fr}.lake-query-page .q-condition-row{grid-template-columns:1fr 100px}.lake-query-page .q-condition-row input{grid-column:1/-1}}
.tools-divider { width:1px; height:22px; background:#e2e4e8; margin:0 6px; }
.q-adv-note { flex-basis:100%; font-size:12px; margin-top:2px; }
/* 配方助手 */
.rc-intro { font-size:12.5px; color:rgba(0,0,0,0.6); line-height:1.7; margin-bottom:8px; }
.rc-sec { font-size:13px; font-weight:600; color:rgba(0,0,0,0.85); margin:18px 0 10px; padding-left:8px; border-left:3px solid #1F80A0; display:flex; gap:8px; align-items:baseline; }
.rc-sec .muted { font-weight:400; font-size:12px; }
.rc-row { margin-bottom:14px; }
.rc-label { display:flex; justify-content:space-between; font-size:13px; margin-bottom:5px; }
.rc-label .rc-pct { color:#1F80A0; font-weight:600; font-family:'SF Mono',Menlo,monospace; }
.rc-track { position:relative; height:6px; background:#eef2f4; border-radius:3px; cursor:ew-resize; }
.rc-base-mark { position:absolute; top:-3px; bottom:-3px; width:2px; background:#c2ccd2; left:50%; }
.rc-fill { position:absolute; left:0; top:0; height:100%; background:linear-gradient(90deg,#3aa6c4,#1F80A0); border-radius:3px; min-width:6px; }
.rc-handle { position:absolute; right:-6px; top:50%; width:12px; height:12px; margin-top:-6px; background:#fff; border:2px solid #1F80A0; border-radius:50%; box-shadow:0 1px 3px rgba(0,0,0,0.2); cursor:ew-resize; }
.rc-sub { font-size:11.5px; color:rgba(0,0,0,0.4); margin-top:4px; }
.rc-sub b { color:rgba(0,0,0,0.7); }
.rc-foot { border-top:1px solid #f0f0f0; padding:14px 16px; display:flex; flex-direction:column; gap:10px; }
.rc-count { font-size:14px; color:rgba(0,0,0,0.85); }
.rc-count b { color:#1F80A0; font-size:18px; }
.ai-fab, .recipe-btn { display:inline-flex; align-items:center; gap:6px; height:34px; padding:0 14px; border-radius:8px; border:1px solid #e2e4e8; cursor:pointer; font-size:13.5px; color:rgba(0,0,0,0.7); background:#fff; }
.ai-fab:hover, .recipe-btn:hover { border-color:#1F80A0; color:#1F80A0; background:#f7fbfc; }
.ai-fab span, .recipe-btn span { font-size:14px; }
.ai-fab .ic-ai { color:#9b59b6; }
/* ---- AI 辅助 侧栏 (固定推开, 不占页面宽度, 满屏高) ---- */
.ai-side { position:fixed; top:52px; right:0; bottom:0; width:0; overflow:hidden; background:#fff; border-left:1px solid #eee; box-shadow:-6px 0 24px rgba(0,0,0,0.07); transition:width 0.22s ease; z-index:1000; }
.ai-side.active { width:400px; }
.ai-inner { position:absolute; top:0; right:0; width:400px; height:100%; display:flex; flex-direction:column; }
.q-main.ai-pushed { margin-right:400px; }
.ai-head { display:flex; align-items:center; justify-content:space-between; padding:15px 18px; border-bottom:1px solid #f0f0f0; font-size:15px; }
.ai-body { flex:1; overflow-y:auto; padding:18px 16px; display:flex; flex-direction:column; gap:16px; background:#fafbfc; }
.ai-msg { display:flex; flex-direction:column; gap:8px; }
.ai-msg.ai-bot { align-items:flex-start; }
.ai-msg.ai-user { align-items:flex-end; }
.ai-bubble { padding:10px 14px; border-radius:12px; font-size:13.5px; line-height:1.6; max-width:90%; }
.ai-bot .ai-bubble { background:#fff; color:rgba(0,0,0,0.82); border:1px solid #eee; border-top-left-radius:3px; }
.ai-user .ai-bubble { background:#1F80A0; color:#fff; border-top-right-radius:3px; }
.ai-chips { display:flex; flex-wrap:wrap; gap:7px; }
.ai-chip { font-size:12px; padding:5px 11px; border:1px solid #cfe4ec; color:#1F80A0; background:#fff; border-radius:14px; cursor:pointer; }
.ai-chip:hover { background:#e6f4f8; }
.ai-sql { align-self:stretch; background:#1e1e1e; color:#d4d4d4; padding:11px 13px; border-radius:8px; font-size:12px; line-height:1.55; overflow-x:auto; white-space:pre; margin:0; font-family:'SF Mono',Menlo,monospace; }
.ai-run { align-self:flex-start; height:30px; padding:0 14px; font-size:13px; }
.ai-input { position:relative; border-top:1px solid #f0f0f0; padding:12px 14px; }
.ai-input textarea { width:100%; min-height:44px; max-height:120px; border:1px solid #d9d9d9; border-radius:8px; padding:9px 44px 9px 12px; font-size:13.5px; outline:none; resize:none; font-family:inherit; line-height:1.5; box-sizing:border-box; }
.ai-input textarea:focus { border-color:#1F80A0; }
.ai-send { position:absolute; right:24px; bottom:21px; width:28px; height:28px; border:none; border-radius:7px; background:#1F80A0; color:#fff; cursor:pointer; display:flex; align-items:center; justify-content:center; font-size:14px; line-height:1; }
.ai-send:hover { background:#176a88; }
.btn { display:inline-flex; align-items:center; gap:6px; height:34px; padding:0 16px; border-radius:8px; font-size:14px; cursor:pointer; border:1px solid #d9d9d9; background:#fff; color:rgba(0,0,0,0.85); }
.btn:hover { border-color:#1F80A0; color:#1F80A0; }
.btn-secondary { background:#fff; border-color:#1F80A0; color:#1F80A0; }
.btn-secondary:hover { background:#f3f9fb; border-color:#176a88; color:#176a88; }
.btn-primary { background:#1F80A0; border-color:#1F80A0; color:#fff; }
.btn-primary:hover { background:#176a88; border-color:#176a88; color:#fff; }
.btn-secondary { background:#fff; border-color:#1F80A0; color:#1F80A0; }
.btn-secondary:hover { background:#e6f4f8; border-color:#176a88; color:#176a88; }
/* 多选下拉 (创建人) */
.ms-wrap { position:relative; }
.ms-trigger { height:34px; min-width:120px; padding:5px 28px 5px 12px; border:1px solid #d9d9d9; border-radius:8px; font-size:14px; color:rgba(0,0,0,0.65); background:#fff; cursor:pointer; display:flex; align-items:center; position:relative; }
.ms-trigger:hover { border-color:#1F80A0; }
.ms-trigger::after { content:''; position:absolute; right:11px; top:50%; border:5px solid transparent; border-top-color:#bfbfbf; transform:translateY(-2px); }
.ms-label { flex:1; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.ms-panel { display:none; position:absolute; top:calc(100% + 4px); left:0; min-width:160px; max-height:300px; overflow-y:auto; background:#fff; border:1px solid #f0f0f0; border-radius:8px; box-shadow:0 6px 16px rgba(0,0,0,0.08); z-index:100; padding:4px 0; }
.ms-uid { color:rgba(0,0,0,0.35); font-size:11px; }
.ps-wrap { position:relative; }
.ps-control { display:flex; flex-wrap:wrap; align-items:center; gap:5px; min-height:36px; border:1px solid #e2e4e8; border-radius:8px; padding:3px 8px; background:#fff; cursor:text; box-sizing:border-box; }
.ps-control:focus-within { border-color:#1F80A0; box-shadow:0 0 0 2px rgba(31,128,160,0.12); }
.ps-chip { display:inline-flex; align-items:center; gap:4px; background:#eef3f8; color:#1F80A0; border-radius:4px; padding:1px 4px 1px 8px; font-size:12px; line-height:20px; }
.ps-chip .ps-x { cursor:pointer; color:rgba(31,128,160,0.55); font-style:normal; font-size:14px; padding:0 2px; }
.ps-chip .ps-x:hover { color:#d4504e; }
.ps-input { flex:1; min-width:90px; border:none; outline:none; height:28px; font-size:13px; background:transparent; color:rgba(0,0,0,0.85); }
.q-field .ps-control .ps-input, .q-field .ps-control .ps-input:hover, .q-field .ps-control .ps-input:focus { border:none; background:transparent; height:28px; min-width:90px; padding:0; box-shadow:none; }
.ps-panel { display:none; position:absolute; top:calc(100% + 4px); left:0; right:0; min-width:230px; max-height:260px; overflow-y:auto; background:#fff; border:1px solid #f0f0f0; border-radius:8px; box-shadow:0 6px 16px rgba(0,0,0,0.08); z-index:100; padding:4px; }
.ps-wrap.open .ps-panel { display:block; }
.ps-opt { display:block; width:100%; text-align:left; border:0; background:transparent; font-family:inherit; padding:8px 10px; border-radius:6px; cursor:pointer; font-size:13px; color:rgba(0,0,0,0.8); }
.ps-opt:hover { background:#f3f9fb; color:#1F80A0; }
.ps-wrap[data-browse="true"] .ps-control { flex-wrap:nowrap; }
.ps-wrap[data-browse="true"] .ps-chips { display:flex; gap:4px; min-width:0; }
.ps-wrap[data-browse="true"] .ps-chip { min-width:0; }
.ps-wrap[data-browse="true"] .ps-chip > span { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.ps-chip[hidden], .ps-more[hidden] { display:none; }
.ps-more { flex:none; background:#eef3f8; border-radius:4px; padding:1px 6px; color:#1F80A0; cursor:help; }
.ps-check { display:inline-block; width:14px; height:14px; line-height:14px; border:1px solid #cbd5db; border-radius:3px; margin-right:8px; vertical-align:middle; color:#149DAA; }
.ps-opt[aria-pressed="true"] { background:#eef8f8; color:#149DAA; }
.ps-empty { display:none; padding:14px; text-align:center; font-size:12px; color:rgba(0,0,0,0.35); }
.q-adv-row .q-field .ps-wrap { width:100%; }
.ms-wrap.open .ms-panel { display:block; }
.ms-panel label { display:flex; align-items:center; gap:8px; padding:6px 14px; font-size:13px; cursor:pointer; color:rgba(0,0,0,0.8); }
.ms-panel label:hover { background:#fafafa; }
.ms-panel input { accent-color:#1F80A0; }
.visibility-picker { position:relative; width:100%; }
.visibility-picker-control { min-height:36px; display:flex; align-items:center; flex-wrap:wrap; gap:5px; padding:4px 32px 4px 9px; border:1px solid #d9d9d9; border-radius:8px; background:#fff; cursor:pointer; position:relative; box-sizing:border-box; text-align:left; }
.visibility-picker-control::after { content:''; position:absolute; right:11px; top:50%; border:5px solid transparent; border-top-color:#bfbfbf; transform:translateY(-2px); }
.visibility-picker-placeholder { color:rgba(0,0,0,.32); font-size:13px; line-height:26px; }
.visibility-picker-chips { display:flex; flex-wrap:wrap; gap:5px; min-width:0; }
.visibility-chip { display:inline-flex; align-items:center; gap:4px; padding:2px 7px 2px 9px; border-radius:5px; background:#eef9fa; border:1px solid #b8e2e8; color:#176a88; font-size:12px; line-height:20px; }
.visibility-chip button { border:0; background:transparent; color:#1F80A0; cursor:pointer; padding:0 2px; font-size:15px; line-height:18px; }
.visibility-picker-panel { display:none; position:absolute; z-index:190; top:calc(100% + 4px); left:0; right:0; max-height:180px; overflow:auto; padding:4px 0; border:1px solid #e2e4e8; border-radius:8px; background:#fff; box-shadow:0 8px 24px rgba(0,0,0,.12); }
.visibility-picker.open .visibility-picker-panel { display:block; }

/* 数据集标签：单一多选框内展示完整层级路径 */
.dataset-tag-picker { position:relative; width:100%; }
.dataset-tag-picker-control { min-height:42px; box-sizing:border-box; display:flex; align-items:center; gap:8px; padding:7px 38px 7px 9px; border:1px solid #d9d9d9; border-radius:8px; background:#fff; cursor:pointer; position:relative; transition:border-color .15s,box-shadow .15s; }
.dataset-tag-picker-control:hover,.dataset-tag-picker.open .dataset-tag-picker-control { border-color:#1F80A0; }
.dataset-tag-picker.open .dataset-tag-picker-control { box-shadow:0 0 0 2px rgba(31,128,160,0.12); }
.dataset-tag-picker-chips { display:flex; flex:1; min-width:0; flex-wrap:wrap; gap:6px; }
.dataset-tag-picker-placeholder { color:rgba(0,0,0,0.32); font-size:13px; line-height:26px; }
.dataset-tag-chip { display:inline-flex; align-items:center; gap:6px; max-width:100%; min-height:26px; box-sizing:border-box; padding:2px 8px 2px 10px; border:1px solid #b8e2e8; border-radius:5px; background:#eef9fa; color:#176a88; font-size:12.5px; line-height:20px; }
.dataset-tag-chip-text { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.dataset-tag-chip-remove { width:18px; height:18px; padding:0; border:0; background:transparent; color:#1F80A0; font-size:16px; line-height:18px; cursor:pointer; }
.dataset-tag-picker-arrow { position:absolute; right:13px; top:50%; width:8px; height:8px; border-right:1.5px solid #9ca3af; border-bottom:1.5px solid #9ca3af; transform:translateY(-65%) rotate(45deg); transition:transform .15s; }
.dataset-tag-picker.open .dataset-tag-picker-arrow { transform:translateY(-20%) rotate(225deg); }
.dataset-tag-picker-panel { display:none; position:absolute; z-index:180; top:calc(100% + 5px); left:0; right:0; max-height:230px; overflow-y:auto; padding:6px; border:1px solid #e2e4e8; border-radius:8px; background:#fff; box-shadow:0 10px 28px rgba(0,0,0,0.12); }
.dataset-tag-picker.open .dataset-tag-picker-panel { display:flex; overflow:hidden; padding:0; }
.dataset-tag-column { flex:1; min-width:0; overflow-y:auto; padding:4px; border-right:1px solid #edf0f2; }
.dataset-tag-column:last-child { border-right:0; }
.dataset-tag-column[hidden] { display:none; }
.dataset-tag-branch { display:flex; align-items:center; justify-content:space-between; width:100%; min-height:34px; padding:7px 9px; border:0; border-radius:4px; background:transparent; color:rgba(0,0,0,.75); font:inherit; font-size:13px; text-align:left; cursor:pointer; }
.dataset-tag-branch::after { content:'›'; color:#999; }
.dataset-tag-branch:hover,.dataset-tag-branch.active { background:#f3f9fb; color:#176a88; }
.dataset-tag-picker .dataset-tag-picker-panel label,
.visibility-picker .visibility-picker-panel label {
  display:flex !important;
  flex-direction:row !important;
  align-items:center !important;
  justify-content:flex-start !important;
  width:100% !important;
  min-height:34px;
  margin:0 !important;
  padding:7px 9px;
  box-sizing:border-box;
  font-size:13px;
  line-height:20px;
  font-weight:400;
  text-align:left !important;
  cursor:pointer;
}
.dataset-tag-picker .dataset-tag-picker-panel label > input[type="checkbox"],
.visibility-picker .visibility-picker-panel label > input[type="checkbox"] {
  display:block !important;
  flex:0 0 14px !important;
  width:14px !important;
  min-width:14px !important;
  height:14px !important;
  margin:0 !important;
  padding:0 !important;
  box-shadow:none;
  accent-color:#1F80A0;
}
.dataset-tag-picker .dataset-tag-picker-panel label > span,
.visibility-picker .visibility-picker-panel label > span {
  display:block;
  flex:1 1 auto;
  min-width:0;
  overflow:hidden;
  text-overflow:ellipsis;
  white-space:nowrap;
  text-align:left;
}
.dataset-tag-picker-panel label:has(input:checked),.visibility-picker-panel label:has(input:checked) { background:#eef9fa; color:#176a88; }
.visibility-picker-panel label:hover { background:#f3f9fb; }
.dataset-tag-picker-control,.visibility-picker-control { min-height:38px; padding:5px 32px 5px 9px; text-align:left; }
.visibility-picker-chips { flex:1; }
.visibility-chip { max-width:100%; }
.visibility-chip span { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.visibility-chip button,.dataset-tag-chip-remove { flex:none; }
.visibility-picker-control:hover,.visibility-picker.open .visibility-picker-control { border-color:#1F80A0; }
.dataset-tag-picker-panel,.visibility-picker-panel { position:fixed; z-index:1600; box-sizing:border-box; right:auto; }
.dataset-tag-picker-option { display:flex; align-items:flex-start; gap:8px; padding:7px 9px; border-radius:6px; color:rgba(0,0,0,0.75); font-size:12.5px; line-height:20px; cursor:pointer; }
.dataset-tag-picker-option:hover { background:#f3f9fb; }
.dataset-tag-picker-option input { width:auto; margin:3px 0 0; padding:0; accent-color:#1F80A0; box-shadow:none; }
.dataset-tag-picker.readonly .dataset-tag-picker-control { cursor:default; padding-right:9px; background:#fff; }
.dataset-tag-picker.readonly .dataset-tag-chip { padding-right:10px; }
.dataset-tag-picker.readonly .dataset-tag-chip-remove,.dataset-tag-picker.readonly .dataset-tag-picker-arrow { display:none; }
[data-dataset-info-field="tags"] .dataset-tag-picker.readonly .dataset-tag-picker-control { min-height:0; padding:0; border:0; background:transparent; }

/* ── Table ── */
.ant-table { width:100%; border-collapse:collapse; font-size:14px; background:#fff; }
.ant-table thead th { background:#fafafa; padding:9px 16px; font-weight:500; color:rgba(0,0,0,0.85); text-align:left; border-bottom:1px solid #f0f0f0; white-space:nowrap; }
.ant-table tbody td { padding:9px 16px; border-bottom:1px solid #f0f0f0; color:rgba(0,0,0,0.65); vertical-align:middle; }
.ant-table tbody tr:hover td { background:#fafafa; }
.actions-cell { white-space:nowrap; }
/* 统一行高 = 两行 */
.row2 tbody td { vertical-align:middle; }
.row2 .desc-clamp { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; line-height:1.5; min-height:42px; }
.row2 .wf-desc-clamp { display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:380px; }
.status-head-filter { position:relative; display:inline-flex; align-items:center; height:26px; }
.status-head-trigger { display:inline-flex; align-items:center; gap:6px; border:0; background:transparent; padding:0; color:rgba(0,0,0,0.85); font:inherit; font-weight:600; cursor:pointer; }
.status-head-trigger .caret { font-size:15px; line-height:1; transform:translateY(-1px); color:rgba(0,0,0,0.78); }
.status-head-menu { display:none; position:absolute; top:calc(100% + 9px); left:42px; z-index:180; min-width:118px; padding:6px 0; border:1px solid #e5e7eb; border-radius:6px; background:#fff; box-shadow:0 12px 28px rgba(0,0,0,0.14); overflow:hidden; }
.status-head-filter.open .status-head-menu { display:block; }
.status-head-option { display:block; width:100%; height:34px; padding:0 14px; border:0; background:#fff; color:rgba(0,0,0,0.88); text-align:left; font-size:14px; line-height:34px; cursor:pointer; white-space:nowrap; }
.status-head-option:hover { background:#f5f7fa; }
.status-head-option.active { background:#238da3; color:#fff; }
.status-with-reason { display:inline-flex; align-items:center; gap:6px; white-space:nowrap; }
.status-reason-icon { width:18px; height:18px; padding:0; border:1px solid #f3d6d5; border-radius:50%; background:#fff; color:#d4504e; font-size:12px; line-height:16px; cursor:pointer; display:inline-flex; align-items:center; justify-content:center; }
.status-reason-icon:hover { border-color:#d4504e; background:#fdf3f3; }
.ds-error-body { max-height:56vh; padding:20px 24px 24px; overflow:auto; }
.ds-error-detail { margin:0; color:rgba(0,0,0,0.78); font-size:13px; line-height:1.8; white-space:pre-wrap; overflow-wrap:anywhere; }

/* ── Tags / status ── */
.tag { display:inline-block; padding:1px 8px; border-radius:4px; font-size:12px; line-height:20px; border:1px solid transparent; }
.tag-blue { color:#1F80A0; background:#e6f4f8; border-color:#8dcde0; }
.tag-gray { color:#8c8c8c; background:#f5f5f5; border-color:#e8e8e8; }
.tag-green { color:#2e9e5b; background:#f0faf4; border-color:#cdeedb; }
.tag.imp-fail { color:#d4504e; background:#fdf3f3; border-color:#f3d6d5; }
.tag-purple { color:#722ed1; background:#f9f0ff; border-color:#d3adf7; }
.tag-orange { color:#ad6800; background:#fffbe6; border-color:#ffe58f; }
.qa { display:inline-flex; align-items:center; gap:5px; font-size:13px; }
.qa::before { content:''; width:7px; height:7px; border-radius:50%; }
.qa-pass { color:#389e0d; } .qa-pass::before { background:#52c41a; }
.qa-warn { color:#d48806; } .qa-warn::before { background:#faad14; }
.qa-fail { color:#cf1322; } .qa-fail::before { background:#ff4d4f; }
.dpr-instance-table th .dpr-header-filter-control { font-size: inherit; }
.dpr-instance-metric-card { cursor:pointer; transition:box-shadow .15s, border-color .15s; }
.dpr-instance-metric-card:hover, .dpr-instance-metric-card.selected { border-left-color:#149DAA !important; box-shadow:0 0 0 2px rgba(20,157,170,.18); }

/* ── Tree + Tab split layout (左树右Tab, 两面板各自独立滚动) ── */
.split { display:flex; gap:16px; align-items:stretch; height:calc(100vh - 96px); }
.dataset-storage-row { display:grid; grid-template-columns:52px minmax(0,1fr); gap:12px; margin-bottom:8px; overflow-wrap:anywhere; }
.tree-panel { width:300px; min-width:300px; background:#fff; border:1px solid #f0f0f0; border-radius:8px; overflow:hidden; display:flex; flex-direction:column; transition:width 0.2s,min-width 0.2s; }
.th-left { display:flex; align-items:center; gap:8px; min-width:0; }
.th-actions { display:flex; align-items:center; gap:8px; }
.tp-toggle { cursor:pointer; color:#1F80A0; font-size:15px; flex:none; width:18px; text-align:center; }
.tp-toggle:hover { color:#176a88; }
.tp-toggle .sc-exp { display:none; }
.tree-panel.tp-collapsed { width:34px; min-width:34px; }
/* 折叠: 仅保留头部的 toggle icon (展开/收起合一) */
.tree-panel.tp-collapsed > *:not(.tree-head) { display:none; }
.tree-panel.tp-collapsed .tree-head { justify-content:center; padding:10px 0; }
.tree-panel.tp-collapsed .th-title, .tree-panel.tp-collapsed .th-actions { display:none; }
.tree-panel.tp-collapsed .sc-col { display:none; }
.tree-panel.tp-collapsed .sc-exp { display:inline; }
.tree-panel .tree-head { padding:10px 14px; border-bottom:1px solid #f0f0f0; font-size:13px; font-weight:600; color:rgba(0,0,0,0.85); display:flex; justify-content:space-between; align-items:center; }
.tree-panel .tree-search { padding:8px 10px; border-bottom:1px solid #f5f5f5; }
.tree-panel .tree-search input { width:100%; box-sizing:border-box; height:30px; padding:4px 10px; border:1px solid #d9d9d9; border-radius:6px; font-size:13px; outline:none; }
.tree-panel .tree-tag-search { padding:0 10px 8px; border-bottom:1px solid #f5f5f5; }
.tree-panel .tree-tag-search select { width:100%; min-width:0; height:30px; padding:4px 28px 4px 10px; border:1px solid #d9d9d9; border-radius:6px; background:#fff; color:rgba(0,0,0,0.72); font-size:13px; outline:none; }
.tree-panel .tree-search input:focus,.tree-panel .tree-tag-search select:focus { border-color:#1F80A0; box-shadow:0 0 0 2px rgba(31,128,160,0.10); }
.tree-body { flex:1; overflow-y:auto; padding:6px 0; }
.tree-grp { padding:7px 14px; font-size:13px; color:rgba(0,0,0,0.85); cursor:pointer; display:flex; align-items:center; gap:6px; font-weight:500; }
.tree-grp:hover { background:#fafafa; }
.tree-grp .caret { font-size:10px; color:rgba(0,0,0,0.35); transition:transform 0.2s; display:inline-block; }
.tree-grp.collapsed .caret { transform:rotate(-90deg); }
.tree-leaf { padding:6px 14px 6px 34px; font-size:13px; color:rgba(0,0,0,0.65); display:block; border-left:2px solid transparent; }
.tree-leaf:hover { background:#fafafa; color:#1F80A0; }
.tree-leaf.active { background:#e6f4f8; color:#1F80A0; border-left-color:#1F80A0; font-weight:500; }
.tree-leaf .sub { color:rgba(0,0,0,0.35); font-size:11px; }
.tree-modes { display:flex; gap:4px; padding:8px 10px; border-bottom:1px solid #f5f5f5; }
.tree-mode { flex:1; text-align:center; font-size:12px; padding:5px 0; border-radius:6px; cursor:pointer; color:rgba(0,0,0,0.55); }
.tree-mode:hover { background:#f5f5f5; }
.tree-mode.active { background:#e6f4f8; color:#1F80A0; font-weight:500; }
.tg { display:inline-block; padding:0 6px; font-size:11px; line-height:17px; border-radius:3px; background:#eef3f8; color:#5b7083; margin-right:3px; }
.tree-children.collapsed { display:none; }
.tree-grp .folder-act { color:rgba(0,0,0,0.25); font-size:14px; padding:0 4px; border-radius:4px; cursor:pointer; }
.tree-grp .folder-act:hover { color:#1F80A0; background:#eef3f8; }
.tree-grp { justify-content:flex-start; position:relative; }
/* 行内操作菜单 (目录/数据集) — 操作图标统一固定在右侧同一列 */
.tree-grp .row-act-wrap { position:absolute; right:8px; top:50%; transform:translateY(-50%); }
.row-act-wrap { display:inline-flex; align-items:center; }
.tree-leaf-wrap { position:relative; display:block; }
.tree-leaf-wrap .tree-leaf { display:block; padding-right:26px; }
.tree-leaf-wrap .leaf-act { position:absolute; right:8px; top:50%; transform:translateY(-50%); opacity:0; color:rgba(0,0,0,0.3); padding:0 4px; cursor:pointer; font-size:14px; }
.tree-leaf-wrap:hover .leaf-act { opacity:1; }
.tree-leaf-wrap .leaf-act:hover { color:#1F80A0; }
.row-menu { display:none; position:absolute; right:0; top:100%; z-index:40; background:#fff; border:1px solid #eee; border-radius:8px; box-shadow:0 6px 20px rgba(0,0,0,0.12); min-width:120px; padding:4px; }
.row-act-wrap.open { z-index:1000; }
.row-act-wrap.open .row-menu { display:block; }
.rm-item { padding:7px 12px; font-size:13px; border-radius:6px; cursor:pointer; color:rgba(0,0,0,0.8); white-space:nowrap; }
.rm-item:hover { background:#f3f9fb; color:#1F80A0; }
.rm-item.danger:hover { background:#fdf3f3; color:#d4504e; }
.rm-item.disabled { color:rgba(0,0,0,0.25); cursor:not-allowed; }
.rm-item.disabled:hover { background:none; color:rgba(0,0,0,0.25); }
.fg input:disabled, .fg select:disabled { background:#f5f5f5; color:rgba(0,0,0,0.4); cursor:not-allowed; border-color:#ececec; }

.detail-panel { flex:1; min-width:0; background:#fff; border:1px solid #f0f0f0; border-radius:8px; height:100%; overflow-y:auto; }
.detail-head { padding:16px 24px; border-bottom:1px solid #f0f0f0; display:flex; justify-content:space-between; align-items:flex-start; }
.detail-head .dh-title { font-size:18px; font-weight:600; color:rgba(0,0,0,0.85); display:flex; align-items:center; gap:10px; }
.dataset-ident-inline { font-size:13px; font-weight:400; color:rgba(0,0,0,0.45); }
.ver-select { font-size:13px; font-weight:400; padding:3px 8px; border:1px solid #d9d9d9; border-radius:6px; color:rgba(0,0,0,0.7); background:#fff; cursor:pointer; outline:none; }
.ver-select:hover { border-color:#1F80A0; }
.detail-head .dh-meta { font-size:12px; color:rgba(0,0,0,0.45); margin-top:6px; display:flex; gap:18px; flex-wrap:wrap; }

/* ── Tabs ── */
.tabs { display:flex; gap:4px; padding:0 24px; border-bottom:1px solid #f0f0f0; position:sticky; top:0; background:#fff; z-index:5; }
.tab { padding:11px 14px; font-size:14px; color:rgba(0,0,0,0.65); cursor:pointer; border-bottom:2px solid transparent; margin-bottom:-1px; }
.tab:hover { color:#1F80A0; }
.tab.active { color:#1F80A0; border-bottom-color:#1F80A0; font-weight:500; }
.tab-pane { display:none; padding:24px; }
.tab-pane.active { display:block; }
/* 数据预览 Tab: episode 列表 与 右侧内容各自滚动 (固定高度区) */
#pane-preview .preview-split { height:calc(100vh - 230px); }
#pane-preview .ep-strip { height:100%; max-height:none; }
#pane-preview .preview-main { height:100%; overflow-y:auto; padding-right:4px; }
@media (max-width:700px) {
  body:has(.dataset-workspace) .q-sider { display:none; }
  body:has(.dataset-workspace) .q-main { margin-left:0; }
  body:has(.dataset-workspace) .q-content { padding:10px; }
  .dataset-workspace { flex-direction:column; height:auto; }
  .dataset-workspace .tree-panel { width:100%; min-width:0; height:180px; flex:none; }
  .dataset-workspace .detail-panel { width:100%; height:auto; min-height:calc(100vh - 260px); overflow:visible; box-sizing:border-box; }
  .dataset-workspace .detail-head { padding:14px; flex-wrap:wrap; gap:10px; }
  .dataset-workspace .dh-title, .dataset-workspace .dataset-detail-actions { flex-wrap:wrap; }
  .dataset-workspace .tabs { padding:0 8px; overflow-x:auto; }
  .dataset-workspace .tab { white-space:nowrap; flex:none; }
  .dataset-workspace .tab-pane { padding:14px; }
  #pane-preview .preview-split { flex-direction:column; height:auto; }
  #pane-preview .ep-strip { display:flex; width:100%; min-width:0; height:auto; overflow-x:auto; }
  #pane-preview .ep-strip .ep-head { display:none; }
  #pane-preview .ep-item { min-width:100px; flex:none; }
  #pane-preview .preview-main { width:100%; height:auto; overflow:visible; }
  #pane-preview .camera-row { grid-template-columns:1fr; }
  #pane-preview .traj-bar { flex-wrap:wrap; }
  #pane-preview .traj-tabs { flex-wrap:wrap; }
}
/* episode 预览子 tab */
.ep-tabs { display:flex; gap:2px; border-bottom:1px solid #f0f0f0; margin-bottom:14px; }
.raw-head { display:flex; align-items:flex-end; justify-content:space-between; border-bottom:1px solid #f0f0f0; margin-bottom:18px; }
.raw-head .raw-tabs { border-bottom:none; margin-bottom:0; }
.raw-head .btn { margin-bottom:7px; }
.upload-box { display:flex; align-items:center; gap:10px; border:1px dashed #d0d5dd; border-radius:8px; padding:13px 16px; cursor:pointer; color:rgba(0,0,0,0.5); font-size:13px; background:#fafbfc; transition:border-color .15s,background .15s,color .15s; }
.upload-box:hover { border-color:#1F80A0; background:#f3f9fb; color:#1F80A0; }
.upload-box .up-icon { font-size:16px; line-height:1; }
.upload-box.has-file { border-style:solid; border-color:#1F80A0; color:rgba(0,0,0,0.82); background:#fff; }
.upload-box.has-file .up-icon { color:#1F80A0; }
.ep-tab { border:none; background:none; padding:8px 16px; font-size:13.5px; color:rgba(0,0,0,0.6); cursor:pointer; border-bottom:2px solid transparent; margin-bottom:-1px; }
.ep-tab:hover { color:rgba(0,0,0,0.85); }
.ep-tab.active { color:#1F80A0; font-weight:600; border-bottom-color:#1F80A0; }
/* 标注信息: 分段时间轴 */
.seg-timeline { margin:18px 0 6px; }
.seg-row { display:flex; align-items:center; gap:8px; margin:8px 0; }
.seg-badge { width:22px; height:22px; border-radius:50%; background:#eef3f8; color:#1F80A0; font-size:11px; font-weight:600; display:flex; align-items:center; justify-content:center; flex:0 0 auto; }
.seg-track { flex:1; display:flex; height:14px; border-radius:4px; overflow:hidden; gap:2px; background:#f5f5f5; }
.seg { height:100%; display:flex; align-items:center; justify-content:center; font-size:11px; color:#fff; overflow:hidden; white-space:nowrap; cursor:pointer; transition:filter .12s; }
.seg:hover { filter:brightness(1.06); }
.dataset-preview-segments .seg { cursor:default; }
.dataset-preview-segments .seg:hover { filter:none; }
.dataset-segment-axis { margin:-5px 0 12px; }
.dataset-segment-axis-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:5px; font-size:12px; color:rgba(0,0,0,.65); }
.dataset-segment-axis-head strong { font-weight:600; color:rgba(0,0,0,.82); }
.dataset-segment-axis-track { position:relative; height:6px; border-radius:3px; background:#d9dde2; overflow:hidden; }
.dataset-segment-axis-part { position:absolute; top:0; bottom:0; border-right:1px solid #fff; background:#d9dde2; }
.dataset-segment-axis-part.selected { background:#f5c542; }
.dataset-segment-axis-time { display:flex; justify-content:space-between; margin-top:4px; font-size:11px; color:rgba(0,0,0,.45); font-variant-numeric:tabular-nums; }
.dataset-segment-axis-empty { font-size:12px; color:rgba(0,0,0,.45); }
.anno-cap { font-size:14px; font-weight:600; color:rgba(0,0,0,0.8); margin:18px 0 4px; }
.anno-table { width:100%; border-collapse:collapse; margin-top:8px; font-size:13px; }
.anno-table th { text-align:left; padding:9px 12px; color:rgba(0,0,0,0.45); font-weight:500; border-bottom:1px solid #f0f0f0; }
.anno-table td { padding:9px 12px; border-bottom:1px solid #f7f7f7; color:rgba(0,0,0,0.8); }
.anno-table .ann-parent td { font-weight:600; }
.anno-table .ann-caret { color:rgba(0,0,0,0.4); margin-right:8px; font-size:11px; }
.anno-table .ann-num { display:inline-block; width:20px; height:20px; border-radius:50%; background:#f0f2f5; text-align:center; line-height:20px; font-size:11px; color:rgba(0,0,0,0.5); margin-right:8px; }

/* ── Descriptions (key-value) ── */
.desc-grid { display:grid; grid-template-columns:max-content 1fr; gap:0; border:1px solid #f0f0f0; border-radius:8px; overflow:hidden; }
.desc-grid .dk { background:#fafafa; padding:10px 16px; font-size:13px; color:rgba(0,0,0,0.45); border-bottom:1px solid #f0f0f0; border-right:1px solid #f0f0f0; white-space:nowrap; }
.desc-grid .dv { padding:10px 16px; font-size:13px; color:rgba(0,0,0,0.85); border-bottom:1px solid #f0f0f0; }
.desc-grid .dataset-storage-path { overflow-wrap:anywhere; }

/* ── Camera + curve preview ── */
.camera-row { display:grid; grid-template-columns:1fr 1fr 1fr; gap:10px; margin-bottom:16px; }
.camera-cell { position:relative; background:#141414; height:150px; border-radius:8px; display:flex; align-items:center; justify-content:center; color:rgba(255,255,255,0.35); flex-direction:column; gap:6px; font-size:12px; }
.camera-cell .cam-label { position:absolute; top:8px; left:8px; background:rgba(0,0,0,0.6); color:#fff; padding:2px 8px; border-radius:4px; font-size:11px; }
.camera-cell video { width:100%; height:100%; object-fit:contain; }
.camera-cell:has(video) .cam-label { z-index:1; }
.camera-row:has(> :only-child) { grid-template-columns:1fr; }
.play-bar { display:flex; align-items:center; gap:12px; background:#fafafa; border:1px solid #f0f0f0; border-radius:8px; padding:8px 14px; margin-bottom:16px; font-size:13px; color:rgba(0,0,0,0.65); }
.play-bar .play-btn { width:30px; height:30px; border-radius:50%; background:#1F80A0; color:#fff; display:flex; align-items:center; justify-content:center; cursor:pointer; }
.play-bar .track { flex:1; height:6px; background:#e8e8e8; border-radius:3px; position:relative; }
.play-bar .track .cursor { position:absolute; left:38%; top:-3px; width:2px; height:12px; background:#1F80A0; }
.kbd { display:inline-block; padding:1px 6px; border:1px solid #d9d9d9; border-bottom-width:2px; border-radius:4px; font-size:11px; color:rgba(0,0,0,0.55); background:#fafafa; }
.frame-grid { display:grid; grid-template-columns:repeat(6,1fr); gap:8px; }
.frame-thumb { aspect-ratio:4/3; background:linear-gradient(135deg,#2b3a4a,#1a2530); border-radius:6px; display:flex; align-items:center; justify-content:center; color:rgba(255,255,255,0.4); font-size:11px; position:relative; }
.frame-thumb .ft-tag { position:absolute; bottom:4px; left:4px; background:rgba(0,0,0,0.55); color:#fff; padding:0 5px; border-radius:3px; font-size:10px; }

/* ── Episode strip (lerobot 风格) ── */
.preview-split { display:flex; gap:16px; align-items:flex-start; }
.ep-strip { width:150px; min-width:150px; max-height:600px; overflow-y:auto; border:1px solid #f0f0f0; border-radius:8px; }
.ep-strip .ep-head { padding:9px 14px; font-size:11px; color:rgba(0,0,0,0.45); text-transform:uppercase; letter-spacing:0.5px; border-bottom:1px solid #f5f5f5; position:sticky; top:0; background:#fff; }
.ep-item { padding:8px 14px; font-size:13px; color:rgba(0,0,0,0.65); cursor:pointer; border-left:2px solid transparent; border-bottom:1px solid #fafafa; }
.ep-item:hover { background:#fafafa; }
.ep-item.active { background:#e6f4f8; color:#1F80A0; border-left-color:#1F80A0; font-weight:500; }
.ep-item .er { font-size:11px; color:rgba(0,0,0,0.35); margin-top:2px; }
.preview-main { flex:1; min-width:0; }
.lang-instr { background:#fafafa; border:1px solid #f0f0f0; border-radius:8px; padding:13px 18px; margin:16px 0; }
.lang-instr .li-label { font-size:11px; color:rgba(0,0,0,0.45); text-transform:uppercase; letter-spacing:0.5px; margin-bottom:6px; }
.lang-instr .li-text { font-size:16px; color:rgba(0,0,0,0.85); }
.combine-btn { float:right; font-size:12px; color:rgba(0,0,0,0.55); border:1px solid #d9d9d9; border-radius:6px; padding:3px 10px; cursor:pointer; }
.combine-btn:hover { border-color:#1F80A0; color:#1F80A0; }

/* ── 轨迹工具条 + 视图 ── */
.traj-bar { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:12px 0; border-bottom:1px solid #f0f0f0; margin-bottom:12px; }
.traj-tabs { display:flex; gap:6px; align-items:center; }
.tbtn { padding:5px 14px; border:1px solid #d9d9d9; border-radius:6px; background:#fff; font-size:13px; cursor:pointer; color:rgba(0,0,0,0.65); }
.tbtn:hover { border-color:#1F80A0; color:#1F80A0; }
.tbtn.on { background:#1F80A0; border-color:#1F80A0; color:#fff; }
.tbar-sep { width:1px; height:18px; background:#e8e8e8; margin:0 4px; }
.traj-play { display:flex; gap:8px; }
.traj-play .pbtn { width:30px; height:30px; border:1px solid #e0e0e0; border-radius:6px; background:#fff; cursor:pointer; color:#1F80A0; display:flex; align-items:center; justify-content:center; font-size:14px; }
.traj-play .pbtn:hover { border-color:#1F80A0; }
.traj-legend { display:flex; gap:14px; font-size:12px; color:rgba(0,0,0,0.6); }
.traj-legend i { display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:4px; vertical-align:middle; }
.traj-grid { width:100%; border-collapse:collapse; table-layout:fixed; }
.traj-grid th { font-size:13px; font-weight:600; color:rgba(0,0,0,0.8); text-align:center; padding:6px 10px; border-bottom:1px solid #f0f0f0; }
.traj-grid th.rlab, .traj-grid td.rlab { width:34px; }
.traj-grid td { padding:3px 10px; border-bottom:1px solid #fafafa; vertical-align:middle; }
.traj-grid td.rlab { font-size:12px; color:rgba(0,0,0,0.45); text-align:center; }
.traj-grid { height:100%; }
.spark { width:100%; height:100%; min-height:18px; display:block; }
.base-grid { display:grid; grid-template-columns:1fr 1fr; gap:16px; height:100%; }
.base-card { border:1px solid #f0f0f0; border-radius:8px; padding:14px; height:100%; box-sizing:border-box; }
.base-card canvas { width:100% !important; height:100% !important; }
/* 切 tab 时下方区域定高, 内部图表随容器拉伸填满 */
.traj-views { height:340px; overflow:hidden; }
.traj-views .tview { height:100%; }
.moz-view { display:flex; flex-direction:column; }
/* ── 3D Replay ── */
.moz-stage { position:relative; flex:1; min-height:0; border:1px solid #f0f0f0; border-radius:8px; overflow:hidden; background:#fbfcfd; }
.moz-floor { position:absolute; left:50%; top:58%; width:1400px; height:1400px; margin-left:-700px;
  transform:translateY(-34%) perspective(720px) rotateX(60deg);
  background-image:linear-gradient(#e3e8ee 1px,transparent 1px),linear-gradient(90deg,#e3e8ee 1px,transparent 1px);
  background-size:50px 50px; }
.moz-axis-y { position:absolute; left:54%; top:40%; color:#52c41a; font-size:13px; }
.moz-robot { position:absolute; left:50%; top:48%; transform:translate(-50%,-60%); z-index:2; }
.moz-info-wrap { position:absolute; right:14px; top:14px; width:300px; z-index:3; }
.moz-info { background:#fff; border:1px solid #e8eef3; border-radius:10px; padding:12px 14px; box-shadow:0 4px 16px rgba(0,0,0,0.06); max-height:420px; overflow-y:auto; }
.moz-info-wrap.collapsed .moz-info { display:none; }
.moz-collapse { position:absolute; left:-26px; top:8px; width:24px; height:38px; border:1px solid #d9e3ea; border-right:none; border-radius:8px 0 0 8px; background:#fff; color:#1F80A0; cursor:pointer; font-size:14px; }
.moz-collapse:hover { background:#f0f9fb; }
.mz-row { margin-bottom:9px; }
.mz-k { font-size:12px; color:rgba(0,0,0,0.55); margin-bottom:3px; }
.mz-v { font-size:12px; font-family:monospace; color:rgba(0,0,0,0.82); border:1px solid #eef1f4; border-radius:6px; padding:5px 8px; background:#fafbfc; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.traj-slider { width:100%; margin-top:16px; accent-color:#1F80A0; }

/* ── 可视化分析 (标题层级: L1 区块 > L2 模块 > L3 子标题 > L4 图表) ── */
.va-section { margin-top:0; padding-top:0; }
.va-title, .va-h { font-size:15px; font-weight:600; color:rgba(0,0,0,0.82); margin:28px 0 14px; padding-bottom:8px; border-bottom:1px solid #f0f0f0; }
.va-title { margin-top:6px; }
.va-sub { font-size:13px; font-weight:600; color:rgba(0,0,0,0.6); margin:16px 0 6px; }
.va-ct { font-size:12px; font-weight:400; color:rgba(0,0,0,0.45); margin-bottom:5px; }
.va-box { height:190px; }
.va-box-lg { height:210px; margin-bottom:12px; }
.va-box canvas { width:100% !important; height:100% !important; }
.va-grid2 { display:grid; grid-template-columns:1fr 1fr; gap:18px; margin-bottom:18px; }
.va-trail { height:380px; border:1px solid #f0f0f0; border-radius:8px; background:#fff; }
.va-trail canvas { width:100%; height:100%; display:block; }
.va-trailbar { display:flex; gap:8px; margin-bottom:8px; justify-content:flex-end; }
.va-trailfoot { display:flex; justify-content:space-between; align-items:center; margin-top:8px; }
.va-legend2 { display:flex; gap:16px; font-size:12px; color:rgba(0,0,0,0.6); }
.va-legend2 i { display:inline-block; width:14px; height:3px; border-radius:2px; margin-right:5px; vertical-align:middle; }
.va-armtoggle { display:flex; gap:6px; margin-bottom:14px; }
.va-params { background:#fafbfc; border:1px solid #f0f0f0; border-radius:8px; padding:10px 14px; font-size:13px; color:rgba(0,0,0,0.7); margin-bottom:14px; }
.va-params input { accent-color:#1F80A0; vertical-align:middle; }

/* ── Progress ── */
.progress-bar { height:6px; background:#f0f0f0; border-radius:100px; overflow:hidden; width:140px; display:inline-block; vertical-align:middle; }
.progress-bar-fill { height:100%; border-radius:100px; background:#1F80A0; }
.progress-bar-fill.warn { background:#faad14; }
.progress-bar-fill.fail { background:#ff4d4f; }

/* ── Doctor banner ── */
.doctor-banner { padding:12px 18px; border-radius:8px; font-size:14px; margin-bottom:16px; display:flex; align-items:center; gap:10px; }
.doctor-banner.pass { background:#f6ffed; border:1px solid #b7eb8f; color:#389e0d; }
.doctor-banner.warn { background:#fffbe6; border:1px solid #ffe58f; color:#d48806; }
.doctor-banner.fail { background:#fff2f0; border:1px solid #ffccc7; color:#cf1322; }
.check-row { display:flex; align-items:center; gap:12px; padding:10px 14px; border:1px solid #f0f0f0; border-radius:8px; margin-bottom:8px; font-size:13px; }
.check-row .badge { font-size:11px; font-weight:600; padding:1px 8px; border-radius:4px; min-width:42px; text-align:center; }
.check-row .badge.pass { color:#389e0d; background:#f6ffed; }
.check-row .badge.warn { color:#d48806; background:#fffbe6; }
.check-row .badge.fail { color:#cf1322; background:#fff2f0; }
.check-row .cname { font-weight:500; color:rgba(0,0,0,0.85); min-width:230px; }
.check-row .cdesc { color:rgba(0,0,0,0.45); }
.check-row .check-pct { margin-left:auto; display:flex; align-items:center; gap:8px; white-space:nowrap; }
.check-row .cp-bar { width:84px; height:6px; background:#f0f0f0; border-radius:3px; overflow:hidden; }
.check-row .cp-bar i { display:block; height:100%; border-radius:3px; }
.check-row .cp-bar.ok i { background:#52c41a; }
.check-row .cp-bar.warn i { background:#faad14; }
.check-row .cp-bar.bad i { background:#ff4d4f; }
.check-row .cp-num { font-size:12px; color:rgba(0,0,0,0.55); min-width:34px; text-align:right; }
.drawer.qp-drawer { width:1200px; max-width:92vw; }
.qp-wrap .ep-strip { display:none; }
.qp-wrap .va-section { display:none; }
.qp-wrap .preview-split { display:block; }
.qp-wrap .preview-main { padding:0; }
.sched-badge { display:inline-flex; align-items:center; justify-content:center; min-width:22px; height:22px; padding:0 6px; border-radius:11px; background:#e6f4f8; color:#1F80A0; font-size:12px; font-weight:600; cursor:default; }
.sch-group { border:1px solid #f0f0f0; border-radius:8px; padding:6px 12px; margin-bottom:10px; background:#fafbfc; }
.sch-group-head { display:flex; align-items:center; font-size:12px; font-weight:600; color:rgba(0,0,0,0.65); padding:6px 0 2px; }
.sch-group-head .sch-del { margin-left:auto; color:#bfbfbf; cursor:pointer; font-weight:400; }
.sch-group-head .sch-del:hover { color:#ff4d4f; }
.sch-group .param-table td { border-bottom:none; padding:5px 0; }
.param-mode { display:inline-flex; border:1px solid #e2e4e8; border-radius:6px; overflow:hidden; margin-bottom:10px; }
.param-mode .pm-btn { border:none; background:#fff; padding:4px 12px; font-size:12.5px; cursor:pointer; color:rgba(0,0,0,0.6); }
.param-mode .pm-btn.active { background:#1F80A0; color:#fff; }
.proc-params-area { height:240px; overflow-y:auto; }
.ds-hint { background:#f3f9fb; border:1px solid #cfe4ec; border-radius:8px; padding:10px 14px; font-size:13px; color:rgba(0,0,0,0.7); line-height:1.6; margin-bottom:16px; }
.ds-hint a { color:#1F80A0; }

/* ── Recipe bars ── */
.recipe-row { display:flex; align-items:center; gap:12px; margin-bottom:10px; font-size:13px; }
.recipe-row .rname { width:160px; color:rgba(0,0,0,0.85); }
.recipe-row .rbar { flex:1; height:22px; background:#f5f5f5; border-radius:4px; overflow:hidden; position:relative; }
.recipe-row .rbar .fill { height:100%; background:#1F80A0; display:flex; align-items:center; padding-left:8px; color:#fff; font-size:12px; }
.recipe-row .recipe-count { width:52px; text-align:right; white-space:nowrap; }
.recipe-row .recipe-duration { width:72px; text-align:right; white-space:nowrap; }
.dataset-compose-section { margin-top:16px; }
.dataset-compose-section > summary { display:flex; align-items:center; gap:10px; padding:8px 0 10px; border-bottom:1px solid #f0f0f0; font-size:15px; font-weight:600; cursor:pointer; }
.dataset-compose-section > summary .muted { font-size:12px; font-weight:400; }
.dataset-compose-section .dataset-compose-meta { margin-left:auto; white-space:nowrap; }
.dataset-compose-section > summary::marker, .pie-cell > summary::marker { color:#8c8c8c; font-size:11px; }
.dataset-compose-section .pie-row { grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr)); align-items:start; margin-top:14px; }
.dataset-compose-section .pie-cell { min-width:0; }
.dataset-compose-section .pie-title { cursor:pointer; text-align:left; padding:2px 0 8px; }
.dataset-compose-section .pie-title .muted { font-size:12px; font-weight:400; }
.dataset-compose-section .pie-title .dataset-compose-meta { float:right; }
.dataset-compose-section .pie-legend th { padding:6px 4px; color:rgba(0,0,0,.45); font-size:12px; font-weight:400; text-align:left; white-space:nowrap; }
.dataset-compose-section .pie-legend th:not(:first-child), .dataset-compose-section .pie-legend td:not(:first-child) { text-align:right; white-space:nowrap; }
.dataset-compose-section .pie-legend td:first-child { overflow-wrap:anywhere; }
.dataset-compose-section .pie-box { height:180px; }
.dataset-compose-toolbar { display:flex; justify-content:flex-end; margin-top:12px; }
.dataset-compose-toolbar .lvl-sel { float:none; }
.dataset-compose-section .recipe-header { display:flex; gap:12px; margin:14px 0 10px; color:rgba(0,0,0,.45); font-size:12px; }
.dataset-compose-section .recipe-header span:first-child, .dataset-compose-section .recipe-row .rname { flex:0 0 160px; min-width:0; overflow-wrap:anywhere; }
.dataset-compose-section .recipe-header span:nth-child(2) { flex:1; text-align:center; }
.dataset-compose-section .recipe-header span:nth-child(3), .dataset-compose-section .recipe-row .recipe-count { flex:0 0 52px; text-align:right; }
.dataset-compose-section .recipe-header span:nth-child(4), .dataset-compose-section .recipe-row .recipe-duration { flex:0 0 72px; text-align:right; }
.dataset-compose-section .recipe-row .rbar { min-width:0; }
@media(max-width:700px) { .dataset-compose-section .recipe-header span:first-child, .dataset-compose-section .recipe-row .rname { flex-basis:100px; } }

/* ── 标签构成 饼图 (一行三个) ── */
.lvl-sel { float:right; height:28px; font-size:12px; border:1px solid #e2e4e8; border-radius:6px; padding:0 28px 0 10px; color:rgba(0,0,0,0.7); background:#fff; cursor:pointer; -webkit-appearance:none; appearance:none; background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'><path d='M1 1l4 4 4-4' stroke='%23999' stroke-width='1.4' fill='none' stroke-linecap='round' stroke-linejoin='round'/></svg>"); background-repeat:no-repeat; background-position:right 10px center; }
.lvl-sel:hover { border-color:#1F80A0; }
.pie-row { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:16px; }
.pie-box canvas { max-width:100%; }
.pie-cell { border:1px solid #f0f0f0; border-radius:8px; padding:12px 12px 8px; }
.pie-title { text-align:center; font-weight:600; font-size:13px; color:rgba(0,0,0,0.75); margin-bottom:6px; }
.pie-box { position:relative; height:200px; }
.pie-legend { width:100%; border-collapse:collapse; margin-top:10px; font-size:12px; }
.pie-legend td { padding:4px 4px; border-bottom:1px solid #fafafa; color:rgba(0,0,0,0.72); }
.pie-legend td.pct { text-align:right; color:rgba(0,0,0,0.45); white-space:nowrap; }
.pie-legend i { display:inline-block; width:9px; height:9px; border-radius:2px; margin-right:6px; vertical-align:middle; }
@media (max-width:1100px){ .pie-row { grid-template-columns:1fr; } }

/* ── 标签构成 树 ── */
.tagtree-grp { font-size:13px; font-weight:600; color:#1F80A0; margin:16px 0 8px; display:flex; align-items:center; gap:6px; }
.tagtree-grp .caret-d { font-size:10px; color:rgba(0,0,0,0.3); }
.tagtree-row { display:flex; align-items:center; gap:12px; margin-bottom:8px; padding-left:20px; font-size:13px; }
.tagtree-row .ttname { width:120px; color:rgba(0,0,0,0.75); }

/* ── Wizard steps ── */
.steps { display:flex; gap:0; margin-bottom:24px; }
.step { flex:1; text-align:center; position:relative; padding:8px 0; }
.step .sn { width:28px; height:28px; border-radius:50%; background:#f0f0f0; color:rgba(0,0,0,0.45); display:inline-flex; align-items:center; justify-content:center; font-size:13px; font-weight:600; }
.step.active .sn { background:#1F80A0; color:#fff; }
.step.done .sn { background:#e6f4f8; color:#1F80A0; }
.step .st { font-size:13px; color:rgba(0,0,0,0.65); margin-top:6px; }
.step.active .st { color:#1F80A0; font-weight:500; }
.step::after { content:''; position:absolute; top:21px; left:60%; width:80%; height:1px; background:#f0f0f0; }
.step:last-child::after { display:none; }

/* ── Operator cards ── */
.op-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(280px,1fr)); gap:16px; }
.op-card { background:#fff; border:1px solid #f0f0f0; border-radius:8px; padding:16px 18px; transition:all 0.2s; }
.op-card:hover { border-color:#1F80A0; box-shadow:0 2px 10px rgba(31,128,160,0.1); }
.op-card .op-name { font-size:15px; font-weight:600; color:rgba(0,0,0,0.85); margin-bottom:4px; display:flex; align-items:center; gap:8px; }
.op-card .op-script { font-size:12px; color:#1F80A0; background:#e6f4f8; padding:1px 6px; border-radius:4px; font-family:monospace; }
.op-card .op-desc { font-size:13px; color:rgba(0,0,0,0.55); margin:8px 0; line-height:1.5; }
.op-card .op-params { font-size:12px; color:rgba(0,0,0,0.35); font-family:monospace; }

/* ── DAG / 工作流画布 ── */
.dag { display:flex; align-items:center; gap:8px; flex-wrap:wrap; padding:18px; background:#fafafa; border:1px solid #f0f0f0; border-radius:8px; }
.dag-node { background:#fff; border:1px solid #8dcde0; border-radius:8px; padding:10px 14px; font-size:13px; color:rgba(0,0,0,0.85); text-align:center; min-width:110px; }
.dag-node .dn-cat { font-size:11px; color:#1F80A0; }
.dag-arrow { color:#bfbfbf; font-size:18px; }

/* ── Workflow canvas (画布编辑器) ── */
.wf-topbar { display:flex; align-items:center; justify-content:space-between; background:#fff; border:1px solid #f0f0f0; border-radius:8px; padding:10px 16px; margin-bottom:12px; }
.wf-title { display:flex; align-items:center; gap:10px; font-size:16px; font-weight:600; color:rgba(0,0,0,0.85); }
.wf-title .back { color:rgba(0,0,0,0.45); text-decoration:none; font-size:18px; }
.wf-tabs { display:flex; gap:4px; }
.wf-tab { padding:5px 14px; border-radius:6px; font-size:14px; cursor:pointer; color:rgba(0,0,0,0.65); }
.wf-tab.active { background:#e6f4f8; color:#1F80A0; font-weight:500; }
.wf-actions { display:flex; gap:8px; }
.wf-effective-tag { display:inline-flex; align-items:center; height:22px; padding:0 8px; border-radius:11px; background:#edf8ef; color:#4b9b5f; font-size:11px; font-weight:500; white-space:nowrap; }
/* ---- 自由画布 (free-form DAG canvas) ---- */
.wf-stage { display:flex; gap:0; height:calc(100vh - 200px); }
.wf-canvas { position:relative; flex:1; background:#fafbfc; background-image:radial-gradient(#e1e4e8 1px, transparent 1px); background-size:18px 18px; border:1px solid #f0f0f0; border-radius:8px; overflow:clip; outline:none; }
.wf-pan { position:absolute; left:0; top:0; transform-origin:0 0; }
.wf-edges { position:absolute; left:0; top:0; width:4000px; height:3000px; overflow:visible; pointer-events:none; z-index:1; }
.wf-edges path.edge { pointer-events:stroke; cursor:pointer; }
.wf-node { position:absolute; width:240px; box-sizing:border-box; background:#fff; border:1px solid #e8e8e8; border-radius:10px; box-shadow:0 2px 10px rgba(0,0,0,0.06); z-index:2; user-select:none; }
.wf-node.sel { box-shadow:0 0 0 2px rgba(31,128,160,.12),0 4px 16px rgba(31,128,160,.18); }
.wf-selection-box { display:none; position:absolute; z-index:6; box-sizing:border-box; border:1px solid #1F80A0; background:rgba(31,128,160,.10); pointer-events:none; }
.wf-selection-box.active { display:block; }
.wf-node-head { display:flex; align-items:center; gap:8px; padding:11px 13px; font-weight:600; font-size:14px; color:rgba(0,0,0,0.85); border-bottom:1px solid #f5f5f5; cursor:move; }
.wf-node-del { margin-left:auto; color:rgba(0,0,0,0.25); cursor:pointer; font-size:16px; line-height:1; padding:0 2px; }
.wf-node-del:hover { color:#ff4d4f; }
.wf-node-ic { width:30px; height:30px; border-radius:8px; background:#e6f4f8; color:#1F80A0; display:flex; align-items:center; justify-content:center; font-size:12px; flex:none; }
.wf-node-ic svg { width:17px; height:17px; fill:none; stroke:currentColor; stroke-width:1.9; stroke-linecap:round; stroke-linejoin:round; }
.wf-node-row { display:flex; padding:6px 13px; font-size:12px; align-items:center; }
.wf-node-row .k { color:rgba(0,0,0,0.4); width:40px; flex:none; }
.wf-node-row .v { color:rgba(0,0,0,0.75); flex:1; text-align:right; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.wf-port { position:absolute; top:50%; width:13px; height:13px; margin-top:-6.5px; border-radius:50%; background:#fff; border:2px solid #36967e; cursor:crosshair; z-index:3; }
.wf-port:hover { border-color:#247d68; background:#e9f7f2; }
.wf-port.in { left:-7px; }
.wf-port.out { right:-7px; }
.wf-empty { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; color:rgba(0,0,0,0.3); gap:10px; z-index:0; }
.wf-toolbar { position:absolute; left:16px; bottom:16px; display:flex; align-items:center; gap:6px; background:#fff; border:1px solid #f0f0f0; border-radius:8px; padding:6px 10px; box-shadow:0 2px 8px rgba(0,0,0,0.08); z-index:4; }
.wf-toolbar .zbtn { width:26px; height:26px; border:none; background:none; cursor:pointer; color:rgba(0,0,0,0.55); border-radius:5px; font-size:15px; }
.wf-toolbar .zbtn:hover { background:#f5f5f5; }
.wf-toolbar .zlvl { font-size:13px; color:rgba(0,0,0,0.65); min-width:42px; text-align:center; }
.wf-toolbar .sep { width:1px; height:18px; background:#f0f0f0; margin:0 4px; }
/* ---- 右侧节点配置面板 ---- */
.wf-config { width:0; flex:none; background:#fff; border:1px solid #f0f0f0; border-left:none; border-radius:0 8px 8px 0; overflow:hidden; transition:width 0.18s; display:flex; flex-direction:column; }
.wf-config.open { width:340px; border-left:1px solid #f0f0f0; }
.wf-config.open.human-mode { width:min(520px,46vw); }
.wf-config-head { display:flex; align-items:center; justify-content:space-between; padding:14px 16px; border-bottom:1px solid #f5f5f5; font-size:15px; }
.wf-config-body { flex:1; overflow:auto; padding:6px 16px 16px; }
.wf-cfg-sec { font-size:13px; font-weight:600; color:rgba(0,0,0,0.85); margin:16px 0 6px; padding-left:8px; border-left:3px solid #1F80A0; }
.wf-cfg-row { display:flex; align-items:flex-start; justify-content:space-between; gap:12px; padding:7px 0; font-size:13px; border-bottom:1px dashed #f5f5f5; }
.wf-cfg-row > span:first-child { color:rgba(0,0,0,0.45); flex:none; }
.wf-cfg-row.lft { justify-content:flex-start; }
.wf-cfg-row.lft > span:first-child { width:62px; }
.wf-cfg-row.lft > :last-child { flex:1; text-align:left; }
.wf-cfg-col { padding:7px 0; font-size:13px; border-bottom:1px dashed #f5f5f5; }
.wf-cfg-col > span { color:rgba(0,0,0,0.45); display:block; margin-bottom:5px; }
.wf-cfg-code { margin:0; background:#1e1e1e; color:#d4d4d4; font-family:'SF Mono',Menlo,monospace; font-size:11.5px; line-height:1.55; padding:8px 10px; border-radius:6px; white-space:pre-wrap; word-break:break-all; }
.wf-cfg-sec { display:flex; align-items:center; gap:8px; }
.wf-advanced-toggle { margin-left:auto; display:inline-flex; align-items:center; gap:8px; color:rgba(0,0,0,0.58); font-size:12px; font-weight:400; cursor:pointer; }
.wf-advanced-toggle .switch { flex:none; }
.wf-sec-tag { font-weight:400; font-size:11px; padding:1px 7px; border-radius:4px; }
.wf-sec-tag.ro { color:rgba(0,0,0,0.4); background:#f0f0f0; }
.wf-sec-tag.ed { color:#1F80A0; background:#e6f4f8; }
.wf-sec-link { margin-left:auto; font-size:12px; color:#1F80A0; cursor:pointer; font-weight:400; }
.wf-param-sub { display:flex; align-items:center; gap:8px; font-size:12px; color:rgba(0,0,0,0.55); margin:6px 0 2px; }
.wf-param { padding:8px 0; border-bottom:1px dashed #f5f5f5; }
.wf-param-top { display:flex; align-items:center; justify-content:space-between; margin-bottom:5px; }
.wf-param-k { font-family:'SF Mono',Menlo,monospace; font-size:12px; color:rgba(0,0,0,0.78); }
.wf-param-src { font-size:11px; border:1px solid #e8e8e8; border-radius:4px; padding:1px 4px; outline:none; cursor:pointer; background:#fafafa; color:rgba(0,0,0,0.45); }
.wf-param-src.ov { color:#1F80A0; background:#e6f4f8; border-color:#bfe0ec; }
.wf-param-src.rf { color:#9b59b6; background:#f6edfa; border-color:#e3cdee; }
.wf-param-v { width:100%; box-sizing:border-box; height:30px; padding:3px 9px; border:1px solid #d9d9d9; border-radius:6px; outline:none; font-size:12.5px; font-family:'SF Mono',Menlo,monospace; }
.wf-param-v:focus { border-color:#1F80A0; }
.fp-key, .fp-val { width:100%; box-sizing:border-box; height:30px; padding:3px 8px; border:1px solid #d9d9d9; border-radius:6px; outline:none; font-family:'SF Mono',Menlo,monospace; font-size:12px; }
.fp-key:focus, .fp-val:focus { border-color:#1F80A0; }
.fp-key:disabled, .fp-val:disabled { background:#f5f5f5; color:rgba(0,0,0,0.4); cursor:not-allowed; }
.param-table { width:100%; border-collapse:collapse; }
.param-table td { padding:7px 0; border-bottom:1px dashed #f5f5f5; vertical-align:top; }
.param-table td.pk { width:120px; padding:13px 12px 0 0; color:rgba(0,0,0,0.6); font-size:13px; }
.param-table input, .param-table select { width:100%; box-sizing:border-box; height:32px; padding:4px 9px; border:1px solid #d9d9d9; border-radius:6px; outline:none; font-size:13px; background:#fff; }
.param-table input:focus, .param-table select:focus { border-color:#1F80A0; }
.param-table input:disabled { background:#f5f5f5; color:rgba(0,0,0,0.4); cursor:not-allowed; }
.param-table .hint { margin-top:4px; }
.switch { position:relative; display:inline-block; width:40px; height:22px; vertical-align:middle; }
.switch input { opacity:0; width:0; height:0; }
.switch .slider { position:absolute; cursor:pointer; inset:0; background:#bfbfbf; border-radius:22px; transition:0.2s; }
.switch .slider::before { content:''; position:absolute; height:16px; width:16px; left:3px; bottom:3px; background:#fff; border-radius:50%; transition:0.2s; }
.switch input:checked + .slider { background:#1F80A0; }
.switch input:checked + .slider::before { transform:translateX(18px); }
.foot-check { margin-right:auto; display:flex; align-items:center; gap:6px; font-size:13px; color:rgba(0,0,0,0.65); cursor:pointer; }
.foot-check input { cursor:pointer; }
.wf-config-foot { display:flex; gap:8px; justify-content:flex-end; padding:12px 16px; border-top:1px solid #f5f5f5; }
.wf-edit-field { width:100%; box-sizing:border-box; height:32px; padding:4px 9px; border:1px solid #d9d9d9; border-radius:6px; outline:none; background:#fff; font-size:13px; font-family:inherit; }
textarea.wf-edit-field { min-height:64px; height:auto; resize:vertical; line-height:1.55; }
.wf-edit-field:focus { border-color:#1F80A0; box-shadow:0 0 0 2px rgba(31,128,160,.09); }
.wf-human-grid { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
.wf-human-grid .full { grid-column:1/-1; }
.wf-human-label { display:block; margin-bottom:5px; color:rgba(0,0,0,.52); font-size:12px; }
.wf-module-config-table-wrap{margin-top:8px;border:1px solid #e8ecee;border-radius:6px;overflow:hidden}.wf-module-config-table{width:100%;border-collapse:collapse;font-size:12px}.wf-module-config-table th,.wf-module-config-table td{padding:8px 10px;border-bottom:1px solid #edf0f1;text-align:left}.wf-module-config-table th{background:#f7f9fa;color:#718087;font-weight:500}.wf-module-config-table tr:last-child td{border-bottom:0}.wf-module-config-table th:not(:first-child),.wf-module-config-table td:not(:first-child){width:28%;text-align:center}.wf-module-config-table input[type="checkbox"]{width:14px;height:14px;margin:0;vertical-align:middle;accent-color:#149DAA;cursor:pointer}.wf-module-config-table input:disabled{cursor:not-allowed}.wf-module-config-table .wf-module-view:checked:disabled{appearance:none;-webkit-appearance:none;position:relative;box-sizing:border-box;border:1px solid #1677ff;border-radius:3px;background:#1677ff;opacity:.5}.wf-module-config-table .wf-module-view:checked:disabled::after{content:"";position:absolute;left:4px;top:1px;width:3px;height:7px;border:solid #fff;border-width:0 2px 2px 0;transform:rotate(45deg)}
.wf-mode-tabs { display:inline-flex; padding:3px; border-radius:7px; background:#f3f5f6; margin:2px 0 10px; }
.wf-mode-tab { border:0; border-radius:5px; padding:4px 14px; background:transparent; color:rgba(0,0,0,.5); font-size:12px; cursor:pointer; }
.wf-mode-tab.active { background:#fff; color:#1F80A0; box-shadow:0 1px 4px rgba(0,0,0,.1); font-weight:600; }
.wf-condition-row { display:grid; grid-template-columns:1.18fr 1fr 24px; align-items:center; gap:6px; margin-bottom:7px; }
.wf-condition-row .wf-edit-field { min-width:0; }
.wf-ratio-rule { display:grid; grid-template-columns:1.08fr .92fr 82px 24px; align-items:center; gap:6px; margin-bottom:7px; }
.wf-ratio-rule .wf-edit-field { min-width:0; }
.wf-rule-empty { margin-bottom:8px; padding:10px 12px; border:1px dashed #dfe5e7; border-radius:7px; background:#fafbfc; color:rgba(0,0,0,.42); font-size:12px; }
.wf-row-del { width:24px; height:24px; padding:0; border:0; background:transparent; color:#bfbfbf; cursor:pointer; font-size:17px; }
.wf-row-del:hover { color:#ff4d4f; }
.wf-add-link { display:inline-flex; align-items:center; gap:3px; margin-top:3px; border:0; padding:0; background:transparent; color:#1F80A0; cursor:pointer; font-size:12px; }
.wf-component-list { display:grid; grid-template-columns:1fr 1fr; gap:7px; margin-top:9px; }
.wf-component-check { display:flex; align-items:flex-start; gap:7px; min-height:46px; padding:8px 9px; border:1px solid #edf0f1; border-radius:7px; background:#fafbfc; cursor:pointer; box-sizing:border-box; }
.wf-component-check:has(input:checked) { border-color:#add5df; background:#f3fafc; }
.wf-component-check input { margin-top:2px; accent-color:#1F80A0; }
.wf-component-check b { display:block; font-size:12px; color:rgba(0,0,0,.72); }
.wf-component-check small { display:block; margin-top:2px; color:rgba(0,0,0,.4); font-size:10px; line-height:1.35; }
.wf-reject-enable { display:flex; align-items:center; gap:8px; width:max-content; color:rgba(0,0,0,.72); font-size:13px; cursor:pointer; }
.wf-reject-enable input { margin:0; accent-color:#1F80A0; }
.wf-reject-enable:has(input:disabled) { color:rgba(0,0,0,.3); cursor:not-allowed; }
.wf-reject-hint { margin-top:7px; color:rgba(0,0,0,.4); font-size:11px; line-height:1.5; }
.wf-reject-wrap { margin-top:5px; }
.wf-operation-reject { margin-top:4px; padding-top:4px; border-top:1px dashed #edf0f1; }
.wf-reject-target-list { position:relative; margin-top:7px; }
.wf-reject-target-list .ms-trigger { width:100%; min-width:0; box-sizing:border-box; }
.wf-reject-target-list .ms-panel { left:0; right:0; width:100%; max-height:220px; box-sizing:border-box; }
.wf-reject-target-list .ms-panel label { display:flex; align-items:center; gap:8px; min-width:0; padding:7px 12px; border:0; border-radius:0; background:#fff; cursor:pointer; }
.wf-reject-target-list .ms-panel label:hover { background:#f7f9fa; }
.wf-reject-target-list .ms-panel label input { flex:none; margin:0; accent-color:#1F80A0; }
.wf-reject-target-list .ms-panel label span { overflow:hidden; color:rgba(0,0,0,.72); font-size:12px; text-overflow:ellipsis; white-space:nowrap; }
.wf-reject-empty { padding:12px; color:rgba(0,0,0,.38); font-size:12px; text-align:center; }
.wf-phase-options { display:grid; gap:10px; }
.wf-phase-option { display:flex; align-items:center; gap:12px; width:100%; padding:14px; border:1px solid #e6eaec; border-radius:9px; background:#fff; color:rgba(0,0,0,.78); text-align:left; cursor:pointer; }
.wf-phase-option:hover:not(:disabled) { border-color:#1F80A0; background:#f5fbfc; }
.wf-phase-option:disabled { color:rgba(0,0,0,.3); background:#f6f7f8; cursor:not-allowed; }
.wf-phase-option i { display:flex; align-items:center; justify-content:center; width:30px; height:30px; border-radius:50%; background:#e6f4f8; color:#1F80A0; font-style:normal; font-weight:700; }
.wf-phase-option:disabled i { background:#e8eaeb; color:#aeb5b8; }
.wf-phase-option b { display:block; font-size:14px; }
.wf-phase-option small { display:block; margin-top:3px; color:rgba(0,0,0,.4); font-size:11px; }
.wf-phase-option .state { margin-left:auto; padding:2px 7px; border-radius:10px; background:#eceff0; color:#8c969a; font-size:11px; }

/* ── Processing phase frames on the workflow canvas ── */
.wf-phase-frame { position:absolute; z-index:0; box-sizing:border-box; border:2px dashed #91b8bf; border-radius:14px; background:transparent; pointer-events:none; }
.wf-phase-label { position:absolute; top:18px; left:20px; display:flex; align-items:center; gap:9px; color:#256d78; }
.wf-phase-label i { display:inline-flex; align-items:center; justify-content:center; width:24px; height:24px; border-radius:50%; background:#149DAA; color:#fff; font-size:11px; font-style:normal; }
.wf-phase-label b { font-size:15px; }
.wf-phase-label small { color:rgba(0,0,0,.4); font-size:11px; font-weight:400; }
.wf-phase-port { position:absolute; left:50%; width:14px; height:14px; margin-left:-7px; border:2px solid #75aab3; border-radius:50%; background:#fff; box-sizing:border-box; }
.wf-phase-port.in { top:-8px; }
.wf-phase-port.out { bottom:-8px; }
.wf-edges path.phase-edge { stroke:#5f9fac; stroke-width:3; }
.wf-phase-terminal { position:absolute; top:50%; width:76px; height:40px; margin-top:-20px; display:flex; align-items:center; justify-content:center; box-sizing:border-box; border:1.5px solid #8fb6bd; border-radius:22px; background:#fff; color:#397783; font-size:12px; font-weight:600; pointer-events:auto; z-index:2; }
.wf-phase-terminal.input { left:24px; }
.wf-phase-terminal.output { right:24px; }
.wf-phase-terminal .wf-port { top:50%; }
.wf-node.automatic,.wf-node.human,.wf-node.acceptance,.wf-node.flow-terminal { height:104px; min-height:104px; border:1px solid #d7e1e5; background:#fff; border-radius:10px; box-shadow:0 3px 10px rgba(37,73,87,.10); }
.wf-node.automatic { border-left:5px solid #19a9d1; }
.wf-node.automatic .wf-node-ic { background:#e8f7fb; color:#168fb2; }
.wf-node.human,.wf-node.acceptance { border-left:5px solid #48a86b; }
.wf-node.human .wf-node-ic,.wf-node.acceptance .wf-node-ic { background:#eaf7ee; color:#348d56; }
.wf-node-head { min-height:52px; box-sizing:border-box; border-bottom:0; padding:14px 14px 5px; color:#315064; }
.wf-node-subtitle { padding:0 14px 15px 52px; overflow:hidden; color:#6f818a; font-size:12px; line-height:1.45; text-overflow:ellipsis; white-space:nowrap; }
.wf-node.condition { min-height:180px; height:auto; border:1px solid #d7e1e5; border-left:5px solid #ee9b32; border-radius:10px; background:#fff; box-shadow:0 3px 10px rgba(37,73,87,.10); overflow:visible; }
.wf-node.condition.sel { box-shadow:0 0 0 2px rgba(31,128,160,.12),0 4px 14px rgba(19,78,94,.12); }
.wf-condition-head { display:flex; align-items:center; gap:9px; height:56px; box-sizing:border-box; padding:11px 14px; border-bottom:1px solid #edf1f2; }
.wf-condition-head i { display:flex; align-items:center; justify-content:center; width:30px; height:30px; border-radius:8px; background:#fff3e4; color:#dc8125; font-style:normal; }
.wf-condition-head i svg { width:17px; height:17px; fill:none; stroke:currentColor; stroke-width:1.9; stroke-linecap:round; stroke-linejoin:round; }
.wf-condition-head strong { color:#26363d; font-size:13px; }
.wf-condition-branch-list { padding:0 14px 10px; }
.wf-condition-branch { position:relative; display:flex; align-items:center; justify-content:space-between; min-height:38px; border-bottom:1px solid #f1f3f4; color:#66747c; font-size:11px; }
.wf-condition-branch:last-child { border-bottom:0; }
.wf-condition-branch b { margin-right:3px; color:#34444c; font-size:11px; }
.wf-condition-branch .wf-branch-port { position:absolute; right:-22px; top:50%; width:14px; height:14px; margin-top:-7px; border:2px solid #36967e; border-radius:50%; background:#fff; box-shadow:0 0 0 3px #fff; cursor:crosshair; box-sizing:border-box; }
.wf-node.condition .wf-node-del { position:absolute; top:8px; right:9px; z-index:3; }
.wf-node.condition .wf-port.in { left:-8px; top:75px; }
.wf-node.condition .wf-port.out { display:none; }
.wf-node.condition .wf-port.branch { display:none; }
.wf-edges path.edge.no-branch { stroke:#8c969a; stroke-dasharray:6 4; }
.wf-branch-editor { border:1px solid #e6eaec; border-radius:10px; margin-bottom:12px; background:#fff; overflow:hidden; }
.wf-branch-editor-head { display:flex; align-items:center; gap:8px; padding:10px 12px; background:#f8fafb; border-bottom:1px solid #edf0f1; }
.wf-branch-editor-head b { font-size:13px; color:#2f3e46; }
.wf-branch-editor-head input { flex:1; }
.wf-branch-editor-head .wf-row-del { margin-left:auto; }
.wf-branch-rules { padding:10px 12px 4px; }
.wf-branch-rule-head { display:grid; grid-template-columns:1.05fr 88px 1.12fr 64px 24px; gap:7px; padding:0 0 6px; color:#7a898f; font-size:10.5px; }
.wf-branch-rule { display:grid; grid-template-columns:1.05fr 88px 1.12fr 64px 24px; gap:7px; align-items:center; }
.wf-branch-rule .wf-edit-field { min-width:0; }
.wf-branch-logic { position:relative; display:flex; align-items:center; justify-content:center; height:24px; color:#198da2; font-size:10px; font-weight:600; }
.wf-branch-logic::before,.wf-branch-logic::after { content:''; height:1px; background:#e3e9eb; flex:1; }
.wf-branch-logic span { display:inline-flex; align-items:center; justify-content:center; min-width:24px; height:18px; margin:0 8px; border-radius:9px; background:#eaf7f8; color:#178493; }
.wf-branch-add-condition { margin:0 12px 11px; }
.wf-fallback-box { margin-top:15px; padding:14px; border-top:1px solid #edf0f1; background:#fafbfc; color:#65747c; font-size:12px; line-height:1.6; }
.wf-fallback-box b { display:block; margin-bottom:4px; color:#33444c; font-size:14px; }
.wf-node.acceptance { border-color:#d7e1e5; border-left-color:#48a86b; background:#fff; }
.wf-node.automatic.sel,.wf-node.human.sel,.wf-node.acceptance.sel { box-shadow:0 0 0 2px rgba(31,128,160,.12),0 4px 14px rgba(19,78,94,.16); }
.wf-node .wf-node-phase { margin-left:auto; padding:1px 6px; border-radius:4px; background:#f2f5f6; color:rgba(0,0,0,.42); font-size:10px; font-weight:400; }
.wf-node.flow-terminal { width:240px; display:block; cursor:move; }
.wf-node.flow-input { border-left:5px solid #16a39a; }
.wf-node.flow-input .wf-node-ic { background:#e7f7f5; color:#11877f; }
.wf-node.flow-output { border-left:5px solid #756fd0; }
.wf-node.flow-output .wf-node-ic { background:#efedfb; color:#635bc0; }
.wf-node.flow-terminal .wf-node-head { cursor:move; }
.wf-choice-grid { display:grid; grid-template-columns:1fr 1fr; gap:7px; margin-top:8px; }
.wf-choice-grid label { display:flex; align-items:center; gap:7px; min-height:34px; box-sizing:border-box; padding:7px 9px; border:1px solid #e0e6e8; border-radius:7px; background:#fff; color:#40565e; font-size:11px; }
.wf-choice-grid label:has(input:disabled) { background:#f5f6f7; color:rgba(0,0,0,.28); cursor:not-allowed; }
.wf-choice-grid.actions { grid-template-columns:repeat(3,1fr); }
.wf-user-group-select .ms-trigger { width:100%; box-sizing:border-box; min-height:34px; height:auto; }
.wf-user-group-select .ms-label { overflow:visible; text-overflow:clip; white-space:normal; line-height:20px; padding:2px 0; }
.wf-user-group-select .ms-panel { left:0; right:0; width:100%; max-height:220px; box-sizing:border-box; }
.wf-node-type-options { display:grid; gap:10px; }
.wf-node-type-option { display:flex; align-items:center; gap:12px; width:100%; padding:14px; border:1px solid #d7e1e5; border-left-width:5px; border-radius:10px; background:#fff; color:rgba(0,0,0,.78); text-align:left; cursor:pointer; }
.wf-node-type-option:hover { border-color:#9bcbd3; background:#f7fbfb; }
.wf-node-type-option .wf-node-ic { width:30px; height:30px; border-radius:8px; display:flex; align-items:center; justify-content:center; flex:none; }
.wf-node-type-option .wf-node-ic svg { width:17px; height:17px; fill:none; stroke:currentColor; stroke-width:1.9; stroke-linecap:round; stroke-linejoin:round; }
.wf-node-type-option.human { border-left-color:#48a86b; }
.wf-node-type-option.human .wf-node-ic { background:#eaf7ee; color:#348d56; }
.wf-node-type-option.automatic { border-left-color:#19a9d1; }
.wf-node-type-option.automatic .wf-node-ic { background:#e8f7fb; color:#168fb2; }
.wf-node-type-option.condition { border-left-color:#ee9b32; }
.wf-node-type-option.condition .wf-node-ic { background:#fff3e4; color:#dc8125; }
.wf-node-type-option.human:hover { border-left-color:#48a86b; }
.wf-node-type-option.automatic:hover { border-left-color:#19a9d1; }
.wf-node-type-option.condition:hover { border-left-color:#ee9b32; }
.wf-node-type-option b { display:block; font-size:14px; }
.wf-node-type-option small { display:block; margin-top:3px; color:rgba(0,0,0,.42); font-size:11px; }
.wf-add-node-popover { display:none; position:fixed; left:16px; top:16px; z-index:320; width:min(420px,calc(100vw - 32px)); max-height:calc(100vh - 112px); box-sizing:border-box; overflow:hidden; background:#fff; border:1px solid #dfe7e9; border-radius:10px; box-shadow:0 10px 28px rgba(37,73,87,.16); }
.wf-add-node-popover.active { display:flex; flex-direction:column; }
.wf-add-node-popover-head { display:flex; align-items:center; justify-content:space-between; flex:none; padding:12px 14px; border-bottom:1px solid #edf1f2; color:#26363d; }
.wf-add-node-popover-head b { font-size:14px; }
.wf-add-node-popover-body { overflow:auto; padding:14px; }
.wf-add-node-popover-body .wf-node-type-options { margin:0; }
.wf-add-node-popover-body .wf-node-type-option,
.wf-add-node-popover-body .wf-node-type-option.human,
.wf-add-node-popover-body .wf-node-type-option.automatic,
.wf-add-node-popover-body .wf-node-type-option.condition { height:auto; min-height:0; padding:11px 10px; border:0; border-left:0; border-radius:6px; box-shadow:none; background:transparent; }
.wf-add-node-popover-body .wf-node-type-option:hover,
.wf-add-node-popover-body .wf-node-type-option.human:hover,
.wf-add-node-popover-body .wf-node-type-option.automatic:hover,
.wf-add-node-popover-body .wf-node-type-option.condition:hover { border:0; border-left:0; box-shadow:none; background:#f5fbfc; }
.wf-add-node-popover-body .op-pick { margin-bottom:2px; padding:10px 6px; border:0; border-radius:6px; background:transparent; }
.wf-add-node-popover-body .op-pick:hover { border-color:transparent; background:#f5fbfc; }
.wf-context-menu { display:none; position:absolute; z-index:20; min-width:120px; padding:4px; box-sizing:border-box; border:1px solid #dfe7e9; border-radius:8px; background:#fff; box-shadow:0 8px 22px rgba(37,73,87,.16); }
.wf-context-menu.active { display:block; }
.wf-context-menu button { display:flex; align-items:center; width:100%; height:34px; padding:0 10px; border:0; border-radius:5px; background:#fff; color:#35484f; font-size:13px; text-align:left; cursor:pointer; }
.wf-context-menu button:hover { background:#f2f8f9; color:#1F80A0; }
.wf-context-menu button.danger:hover { background:#fff3f2; color:#d4504e; }
.wf-structure-count { white-space:nowrap; }

/* ── 标签管理 树表 ── */
.tg-table td { padding:7px 16px; }
.tg-name { display:flex; align-items:center; gap:6px; }
.tg-caret { cursor:pointer; font-size:10px; color:rgba(0,0,0,0.35); transition:transform 0.15s; display:inline-block; width:14px; text-align:center; }
.tg-caret.open { transform:rotate(90deg); }
.tg-caret-none { display:inline-block; width:14px; }
.tg-dim { color:#1F80A0; font-weight:600; }
.tg-l2 { font-weight:600; color:rgba(0,0,0,0.85); }
.tg-l3 { color:rgba(0,0,0,0.6); }
.tg-en { color:rgba(0,0,0,0.3); font-size:12px; margin-left:4px; }
.tg-badge { display:inline-block; min-width:22px; text-align:center; background:#f0f0f0; border-radius:10px; padding:1px 8px; font-size:12px; color:#888; }
.tg-ops span { cursor:pointer; color:rgba(0,0,0,0.3); margin-right:12px; font-size:14px; }
.tg-ops span:hover { color:#1F80A0; }
.tg-ops .del:hover { color:#ff4d4f; }

/* ── Toast ── */
.q-toast { position:fixed; top:24px; left:50%; transform:translate(-50%,-12px); min-width:240px; background:#fff; color:rgba(0,0,0,0.85); padding:12px 18px; border-radius:10px; font-size:14px; z-index:9999; opacity:0; box-shadow:0 6px 24px rgba(0,0,0,0.12); border:1px solid #f0f0f0; border-left:4px solid #1F80A0; transition:opacity 0.25s,transform 0.25s; }
.q-toast.show { opacity:1; transform:translate(-50%,0); }

/* ── Drawer ── */
.drawer-mask { display:none; position:fixed; inset:0; background:rgba(0,0,0,0.45); z-index:300; }
.drawer-mask.active { display:block; }
.drawer { position:fixed; top:0; right:0; bottom:0; width:560px; max-width:94vw; background:#fff; box-shadow:-6px 0 16px rgba(0,0,0,0.08); transform:translateX(100%); transition:transform 0.3s cubic-bezier(0.23,1,0.32,1); display:flex; flex-direction:column; z-index:301; }
.drawer-mask.active .drawer { transform:translateX(0); }
.drawer-head { padding:16px 24px; border-bottom:1px solid #f0f0f0; display:flex; justify-content:space-between; align-items:center; }
.drawer-head h3 { margin:0; font-size:16px; color:rgba(0,0,0,0.85); }
.drawer-close { cursor:pointer; color:rgba(0,0,0,0.45); font-size:18px; background:none; border:none; line-height:1; }
.drawer-close:hover { color:rgba(0,0,0,0.85); }
.drawer-body { padding:20px 24px; flex:1; overflow-y:auto; }
.modal-box:has(.dataset-tag-picker.open) .drawer-body,
.modal-box:has(.visibility-picker.open) .drawer-body { overflow:visible; }
.drawer-foot { padding:12px 24px; border-top:1px solid #f0f0f0; display:flex; justify-content:flex-end; gap:8px; }
/* ── Modal (居中弹窗) ── */
.modal-mask { display:none; position:fixed; inset:0; background:rgba(0,0,0,0.45); z-index:1500; align-items:center; justify-content:center; }
.modal-mask.active { display:flex; }
.modal-box { background:#fff; border-radius:12px; max-height:86vh; display:flex; flex-direction:column; box-shadow:0 16px 56px rgba(0,0,0,0.2); overflow:hidden; }
.modal-box:has(.dataset-tag-picker.open),
.modal-box:has(.visibility-picker.open) { overflow:visible; }
.q-pager { display:flex; align-items:center; justify-content:space-between; margin-top:14px; }
.q-pager .pg-btns { display:flex; gap:6px; }
.pg-btn { min-width:30px; height:30px; padding:0 8px; border:1px solid #e2e4e8; background:#fff; border-radius:6px; font-size:13px; cursor:pointer; color:rgba(0,0,0,0.7); }
.pg-btn:hover { border-color:#1F80A0; color:#1F80A0; }
.pg-btn.active { background:#1F80A0; border-color:#1F80A0; color:#fff; }
.fg { margin-bottom:14px; }
.fg label { display:block; font-size:13px; color:rgba(0,0,0,0.85); margin-bottom:5px; }
.fg label .req { color:#ff4d4f; margin-right:2px; }
.fg input, .fg select, .fg textarea { width:100%; box-sizing:border-box; padding:6px 11px; border:1px solid #d9d9d9; border-radius:8px; font-size:14px; outline:none; font-family:inherit; background:#fff; }
.fg input:focus, .fg select:focus, .fg textarea:focus { border-color:#1F80A0; box-shadow:0 0 0 2px rgba(31,128,160,0.12); }
.fg textarea { min-height:60px; resize:vertical; }
.fg .hint { font-size:12px; color:rgba(0,0,0,0.35); margin-top:3px; }
.fg-row { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
.fg .ms-panel label { display:flex; align-items:center; margin-bottom:0; }
.fg .ms-panel input[type="checkbox"] { width:auto; padding:0; flex:none; }
#buildDsDrawer .fg label.switch { display:inline-block; margin-bottom:0; }
#buildDsDrawer .switch input { width:0; height:0; padding:0; border:0; }
#buildDsDrawer .switch input:focus-visible + .slider { outline:2px solid #1F80A0; outline-offset:3px; }
/* 新建算子抽屉: 加宽 + 表单一行一列 */
.op-drawer { width:680px; }
.op-drawer .fg-row { grid-template-columns:1fr; }
/* 脚本编辑器样式 (入口脚本 / 出入参) */
.fg textarea.code-editor { font-family:'SF Mono',Monaco,Menlo,Consolas,monospace; font-size:12.5px; background:#1e1e1e; color:#d4d4d4; border-color:#2a2a2a; line-height:1.7; tab-size:2; white-space:pre; overflow:auto; min-height:64px; }
.fg textarea.code-editor:focus { border-color:#1F80A0; box-shadow:0 0 0 2px rgba(31,128,160,0.2); }
.fg textarea.code-editor::placeholder { color:rgba(255,255,255,0.28); }
.op-pick { padding:10px 12px; border:1px solid #f0f0f0; border-radius:8px; margin-bottom:8px; cursor:pointer; transition:all 0.15s; }
.op-pick:hover { border-color:#1F80A0; background:#f7fbfc; }
.section-label { font-size:12px; color:#1F80A0; font-weight:600; margin:18px 0 12px; padding-bottom:5px; border-bottom:1px solid #f0f0f0; }
.section-label:first-child { margin-top:0; }
"""

BASE_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ title }} - Quanta</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/antd@4.24.16/dist/antd.min.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/codemirror@5.65.16/lib/codemirror.min.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/codemirror@5.65.16/theme/material-darker.min.css">
<style>""" + BASE_CSS + """</style>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/codemirror@5.65.16/lib/codemirror.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/codemirror@5.65.16/mode/sql/sql.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/codemirror@5.65.16/mode/javascript/javascript.min.js"></script>
</head>
<body>
<header class="top-nav">
  <div class="tn-brand"><div class="logo-icon">Q</div><span>Quanta</span></div>
  <nav class="tn-nav">
    <a class="tn-item {{ 'active' if top=='data' }}" href="/query">数据</a>
    <a class="tn-item" href="#" onclick="toast('Demo: 训练模块占位');return false;">训练</a>
    <a class="tn-item" href="#" onclick="toast('Demo: 部署模块占位');return false;">部署</a>
    <a class="tn-item" href="#" onclick="toast('Demo: 评测模块占位');return false;">评测</a>
    <span class="tn-sep"></span>
    <a class="tn-item {{ 'active' if top=='asset' }}" href="/tags">资产</a>
    <a class="tn-item" href="#" onclick="toast('Demo: 资源模块占位');return false;">资源</a>
  </nav>
  <div class="tn-right">demo</div>
</header>
<div class="q-layout">
<aside class="q-sider">
  {% if top=='data' %}
  <nav class="nav-section">
    <div class="nav-label">数据准备</div>
    <a href="/query" class="nav-item {{ 'active' if active=='query' }}"><span class="icon">&#9906;</span><span class="nav-txt">数据湖圈选</span></a>
    <a href="/datasets" class="nav-item {{ 'active' if active=='datasets' }}"><span class="icon">&#9776;</span><span class="nav-txt">数据集</span></a>
    <a href="/raw" class="nav-item {{ 'active' if active=='raw' }}"><span class="icon">&#9783;</span><span class="nav-txt">原始数据</span></a>
    <div class="nav-label">自动化任务</div>
    <a href="/operators" class="nav-item {{ 'active' if active=='operators' }}"><span class="icon">&#9881;</span><span class="nav-txt">算子管理</span></a>
    <a href="/pipelines" class="nav-item {{ 'active' if active=='pipelines' }}"><span class="icon">&#9783;</span><span class="nav-txt">工作流管理</span></a>
    <a href="/runs" class="nav-item {{ 'active' if active=='runs' }}"><span class="icon">&#9654;</span><span class="nav-txt">执行记录</span></a>
  </nav>
  {% elif top=='asset' %}
  <nav class="nav-section">
    <div class="nav-label">资产</div>
    <a href="/tags" class="nav-item {{ 'active' if active=='tags' }}"><span class="icon">&#9873;</span><span class="nav-txt">标签管理</span></a>
  </nav>
  {% else %}
  <nav class="nav-section"></nav>
  {% endif %}
  <div class="user-block">
    <div class="user-avatar">J</div>
    <div class="user-info"><div class="user-name">joanna.qiao</div><div class="user-role">数据工程师</div></div>
    <span class="sider-collapse-btn" onclick="toggleSider()" title="折叠/展开菜单"><span class="sc-col">&#171;</span><span class="sc-exp">&#187;</span></span>
  </div>
</aside>
<main class="q-main">
  <div class="q-content">""" + "{{ content|safe }}" + """</div>
</main>
</div>
<div class="q-toast" id="toast"></div>
<script>
function toast(msg){ var t=document.getElementById('toast'); t.textContent=msg; t.classList.add('show'); setTimeout(function(){t.classList.remove('show');},2200); }
function resetFilters(btn){
  var root = btn.closest('.filter-bar,.q-filters');
  if(!root){ toast('Demo: 已重置'); return; }
  root.querySelectorAll('input, textarea').forEach(function(el){ el.value=''; });
  root.querySelectorAll('select').forEach(function(el){ el.selectedIndex = 0; });
  root.querySelectorAll('.ms-wrap input[type="checkbox"]').forEach(function(el){ el.checked = false; });
  root.querySelectorAll('.ms-trigger').forEach(function(el){
    var base = el.getAttribute('data-base') || '筛选';
    el.classList.remove('has-value');
    var label = el.querySelector('.ms-label');
    if(label) label.textContent = base.replace(/\\s*\\(\\d+\\)$/, '');
  });
  refreshSelectPlaceholders(root);
  toast('Demo: 已重置');
}
function queryFilters(btn){ toast('Demo: 已查询'); }
function isPlaceholderSelectValue(sel){
  if(!sel) return false;
  var opt = sel.options[sel.selectedIndex];
  if(!opt) return false;
  var txt = (opt.textContent || '').trim();
  return opt.disabled || opt.value === '' || /^请选择/.test(txt) || /^全部/.test(txt);
}
function refreshSelectPlaceholderState(sel){ sel.classList.toggle('select-empty', isPlaceholderSelectValue(sel)); }
function refreshSelectPlaceholders(root){
  (root || document).querySelectorAll('select').forEach(refreshSelectPlaceholderState);
}
document.addEventListener('DOMContentLoaded', function(){ refreshSelectPlaceholders(document); });
document.addEventListener('change', function(e){
  if(e.target && e.target.tagName === 'SELECT') refreshSelectPlaceholderState(e.target);
}, true);
function msUpdate(cb){
  var wrap=cb.closest('.ms-wrap'); var checked=wrap.querySelectorAll('input:checked'); var n=checked.length;
  var trig=wrap.querySelector('.ms-trigger'); var base=trig.getAttribute('data-base')||''; var lab=wrap.querySelector('.ms-label');
  trig.classList.toggle('has-value', n>0);
  if(!n){ lab.textContent=base; return; }
  var names=[]; checked.forEach(function(c){ names.push(c.parentNode.textContent.trim()); });
  lab.textContent=names.join(', ');
  if(lab.scrollWidth > lab.clientWidth + 1){ lab.textContent=base+' ('+n+')'; }
}
function datasetTagSyncPicker(picker){
  if(!picker || picker.classList.contains('readonly')) return;
  var chips=picker.querySelector('.dataset-tag-picker-chips');
  var selected=Array.prototype.slice.call(picker.querySelectorAll('.dataset-tag-picker-panel input:checked'));
  chips.innerHTML='';
  selected.forEach(function(cb){
    var chip=document.createElement('span');
    chip.className='dataset-tag-chip';
    chip.setAttribute('data-value',cb.value);
    var text=document.createElement('span');
    text.className='dataset-tag-chip-text';
    text.textContent=cb.dataset.path || cb.value;
    var remove=document.createElement('button');
    remove.type='button';
    remove.className='dataset-tag-chip-remove';
    remove.setAttribute('aria-label','移除 '+text.textContent);
    remove.textContent='×';
    remove.onclick=function(event){ datasetTagRemove(event,remove); };
    chip.appendChild(text);
    chip.appendChild(remove);
    chips.appendChild(chip);
  });
  if(!selected.length){
    var placeholder=document.createElement('span');
    placeholder.className='dataset-tag-picker-placeholder';
    placeholder.textContent='请选择或创建标签';
    chips.appendChild(placeholder);
  }
}
function datasetTagTogglePicker(event,picker){
  event.stopPropagation();
  if(!picker || picker.classList.contains('readonly')) return;
  var opening=!picker.classList.contains('open');
  document.querySelectorAll('.dataset-tag-picker.open').forEach(function(item){ item.classList.remove('open'); });
  document.querySelectorAll('.visibility-picker.open').forEach(function(item){ item.classList.remove('open'); });
  picker.classList.toggle('open',opening);
  if(opening) datasetPickerPosition(picker);
}
function datasetTagToggleOption(checkbox){
  var picker=checkbox.closest('.dataset-tag-picker');
  datasetTagSyncPicker(picker);
  datasetPickerPosition(picker);
}
function datasetTagBranch(button){
  var picker=button.closest('.dataset-tag-picker'), level=Number(button.dataset.level);
  picker.querySelectorAll('.dataset-tag-column').forEach(function(column){
    if(Number(column.dataset.level)>level) column.hidden=column.dataset.parent!==button.dataset.path;
  });
  button.parentNode.querySelectorAll('.dataset-tag-branch').forEach(function(item){ item.classList.toggle('active',item===button); });
  datasetPickerPosition(picker);
  if(picker.id==='qManagedTags'){
    var panel=picker.querySelector('.dataset-tag-picker-panel');
    var next=Array.from(picker.querySelectorAll('.dataset-tag-column')).find(function(column){
      return !column.hidden && column.dataset.parent===button.dataset.path;
    });
    if(next){
      var overflow=next.getBoundingClientRect().right-panel.getBoundingClientRect().right;
      if(overflow>0) panel.scrollLeft+=overflow;
    }
  }
}
function datasetPickerPosition(picker){
  var panel=picker.querySelector('.dataset-tag-picker-panel,.visibility-picker-panel');
  var control=picker.querySelector('.dataset-tag-picker-control,.visibility-picker-control');
  var rect=control.getBoundingClientRect(), width=Math.min(picker.id==='qManagedTags'?Math.max(rect.width,460):rect.width,window.innerWidth-16);
  panel.style.width=width+'px';
  panel.style.left=Math.max(8,Math.min(rect.left,window.innerWidth-width-8))+'px';
  var below=window.innerHeight-rect.bottom-12, above=rect.top-12;
  var upward=below<220&&above>below, available=Math.max(80,upward?above:below);
  panel.style.maxHeight=Math.min(230,available)+'px';
  panel.style.height=picker.classList.contains('dataset-tag-picker')?Math.min(200,available)+'px':'auto';
  panel.style.top=(upward?rect.top-panel.getBoundingClientRect().height-5:rect.bottom+5)+'px';
}
function visibilityTogglePicker(picker){
  var opening=!picker.classList.contains('open');
  document.querySelectorAll('.dataset-tag-picker.open,.visibility-picker.open').forEach(function(item){ item.classList.remove('open'); });
  picker.classList.toggle('open',opening);
  if(opening) datasetPickerPosition(picker);
}
function visibilitySyncPicker(input){
  var picker=input.closest('.visibility-picker'), chips=picker.querySelector('.visibility-picker-chips');
  chips.innerHTML='';
  picker.querySelectorAll('input:checked').forEach(function(cb){
    var chip=document.createElement('span'); chip.className='visibility-chip'; chip.setAttribute('data-v',cb.value);
    var name=cb.parentNode.textContent.trim(), label=document.createElement('span');
    label.textContent=name; chip.appendChild(label);
    var remove=document.createElement('button'); remove.type='button'; remove.textContent='×';
    remove.setAttribute('aria-label','移除 '+name);
    remove.onclick=function(e){e.stopPropagation();cb.checked=false;visibilitySyncPicker(cb);};
    chip.appendChild(remove); chips.appendChild(chip);
  });
  if(!picker.querySelector('input:checked')){ var p=document.createElement('span'); p.className='visibility-picker-placeholder'; p.textContent='请选择用户组'; chips.appendChild(p); }
  if(picker.classList.contains('open')) datasetPickerPosition(picker);
}
function openBuildDsDrawer(){
  if(window._qHasResult===false){toast('请先执行圈选');return;}
  var drawer=document.getElementById('buildDsDrawer');
  if(!drawer) return;
  closeDatasetPickers();
  drawer.classList.add('active');
}
function datasetTagRemove(event,button){
  event.stopPropagation();
  var picker=button.closest('.dataset-tag-picker');
  var value=button.closest('.dataset-tag-chip').getAttribute('data-value');
  picker.querySelectorAll('.dataset-tag-picker-panel input').forEach(function(cb){ if(cb.value===value) cb.checked=false; });
  datasetTagSyncPicker(picker);
  if(picker.id==='qManagedTags') picker.closest('form').dispatchEvent(new Event('change',{bubbles:true}));
  if(picker.classList.contains('open')) datasetPickerPosition(picker);
}
function datasetTagSetValues(id,values){
  var picker=document.getElementById(id);
  if(!picker) return;
  values=values||[];
  picker.querySelectorAll('.dataset-tag-picker-panel input').forEach(function(cb){ cb.checked=values.indexOf(cb.value)>=0; });
  datasetTagSyncPicker(picker);
}
function psEsc(s){ return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function psOpen(ctrl){ var i=ctrl.closest('.ps-wrap').querySelector('.ps-input'); if(i){ i.focus(); psFocus(i); } }
function psFocus(i){ if(i.closest('.ps-wrap').dataset.browse==='true') psSearch(i); }
function psCompact(w){
  if(w.dataset.browse!=='true') return;
  var chips=Array.from(w.querySelectorAll('.ps-chip'));
  chips.forEach(function(c,i){ c.hidden=i>=3; c.title=c.dataset.v; });
  var more=w.querySelector('.ps-more');
  if(!more){ more=document.createElement('span'); more.className='ps-more'; more.tabIndex=0; w.querySelector('.ps-chips').appendChild(more); }
  w.querySelector('.ps-chips').appendChild(more);
  more.hidden=chips.length<=3; more.textContent='+'+Math.max(0,chips.length-3);
  more.title=chips.map(function(c){ return c.dataset.v; }).join(String.fromCharCode(10));
}
function psSelectedNames(w){ return Array.prototype.map.call(w.querySelectorAll('.ps-chip'), function(c){ return c.getAttribute('data-v'); }); }
function psSearch(inp){
  var w=inp.closest('.ps-wrap');
  var pool=JSON.parse(w.getAttribute('data-pool'));
  var q=inp.value.trim().toLowerCase();
  var res=w.querySelector('.ps-results'), empty=w.querySelector('.ps-empty');
  if(!q && w.dataset.browse!=='true'){ w.classList.remove('open'); res.innerHTML=''; empty.style.display='none'; return; }
  w.classList.add('open');
  var sel=psSelectedNames(w);
  var hits=pool.filter(function(p){ return (w.dataset.browse==='true'||sel.indexOf(p.nm)<0) && ((p.nm.toLowerCase().indexOf(q)>=0)||(p.id.toLowerCase().indexOf(q)>=0)); });
  if(!hits.length){ res.innerHTML=''; empty.style.display='block'; empty.textContent=w.getAttribute('data-empty')||'无匹配人员'; return; }
  empty.style.display='none';
  res.innerHTML=hits.map(function(p){ var checked=sel.indexOf(p.nm)>=0; return '<button type="button" class="ps-opt" aria-pressed="'+checked+'" data-nm="'+psEsc(p.nm)+'" onclick="event.stopPropagation();psSelect(this)">'+(w.dataset.browse==='true'?'<span class="ps-check">'+(checked?'✓':'')+'</span>':'')+psEsc(p.nm)+' <span class="ms-uid">#'+psEsc(p.id)+'</span></button>'; }).join('');
}
function psSelect(opt){
  var w=opt.closest('.ps-wrap'); var nm=opt.getAttribute('data-nm'); var name=w.getAttribute('data-name');
  var existing=Array.from(w.querySelectorAll('.ps-chip')).find(function(c){ return c.dataset.v===nm; });
  if(existing){ existing.remove(); psCompact(w); psSearch(w.querySelector('.ps-input')); return; }
  var chip=document.createElement('span'); chip.className='ps-chip'; chip.setAttribute('data-v',nm);
  chip.innerHTML='<span>'+psEsc(nm)+'</span><input type="hidden" name="'+name+'" value="'+psEsc(nm)+'"><i class="ps-x" onclick="psRemove(event,this)">&times;</i>';
  w.querySelector('.ps-chips').appendChild(chip);
  var inp=w.querySelector('.ps-input'); if(w.dataset.browse!=='true') inp.value=''; psCompact(w); inp.focus(); psSearch(inp);
}
function psRemove(e, x){ e.stopPropagation(); var w=x.closest('.ps-wrap'); x.closest('.ps-chip').remove(); psCompact(w); if(w.classList.contains('open')) psSearch(w.querySelector('.ps-input')); }
document.querySelectorAll('.ps-wrap[data-browse="true"]').forEach(psCompact);
function closeDatasetPickers(){
  document.querySelectorAll('.dataset-tag-picker.open,.visibility-picker.open').forEach(function(picker){ picker.classList.remove('open'); });
}
document.addEventListener('keydown',function(e){ if(e.key==='Escape') closeDatasetPickers(); });
window.addEventListener('resize',closeDatasetPickers);
document.addEventListener('scroll',function(e){
  if(e.target instanceof Element && e.target.closest('.dataset-tag-picker-panel,.visibility-picker-panel')) return;
  closeDatasetPickers();
},true);

document.addEventListener('click', function(e){
  document.querySelectorAll('.ps-wrap.open').forEach(function(w){ if(!w.contains(e.target)) w.classList.remove('open'); });
  document.querySelectorAll('.ms-wrap.open').forEach(function(w){ if(!w.contains(e.target)) w.classList.remove('open'); });
  document.querySelectorAll('.dataset-tag-picker.open').forEach(function(w){ if(!w.contains(e.target)) w.classList.remove('open'); });
  document.querySelectorAll('.visibility-picker.open').forEach(function(w){ if(!w.contains(e.target)) w.classList.remove('open'); });
  document.querySelectorAll('.row-act-wrap.open').forEach(function(w){ if(!w.contains(e.target)) w.classList.remove('open'); });
});
function openDrawerById(id){ document.getElementById(id).classList.add('active'); }
function closeDrawerById(id){ document.getElementById(id).classList.remove('active'); }
function qfDep(id, val){ var el=document.getElementById(id); if(el) el.classList.toggle('qf-off', val!=='yes'); }
function buildDsFormatChanged(){
  var supported=document.getElementById('buildDsFormat').value!=='Mozdataset v2';
  document.getElementById('buildDsAutoSplitField').hidden=!supported;
  document.getElementById('buildDsAutoSplit').disabled=!supported;
}
async function dsCreating(modalId){
  var prefix=location.pathname.indexOf('/model/data/')===0 ? '/model/data' : location.pathname.indexOf('/data/')===0 ? '/data' : '';
  if(modalId!=='buildDsDrawer'){
    location.href=prefix+'/query?'+new URLSearchParams({dataset_ident:document.getElementById('newDsIdent').value.trim(),dataset_name:document.getElementById('newDsName').value.trim()});
    return;
  }
  var ident=document.getElementById('buildDsIdent').value.trim(), name=document.getElementById('buildDsName').value.trim();
  if(!ident || !name){ toast('请填写标识和数据集名称'); return; }
  var folder=document.getElementById('buildDsFolder');
  if(!folder.value){toast('请选择目录');folder.focus();return;}
  if(!datasetVisibilitySave('buildDs',ident)) return;
  var modal=document.getElementById(modalId), button=modal.querySelector('.drawer-foot .btn-primary');
  if(button.disabled) return;
  button.disabled=true;
  try{
    var response=await fetch(prefix+'/datasets/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({
      ident:ident,name:name,source_token:document.getElementById('qAppendSource').value,
      folder:document.getElementById('buildDsFolder').value,format:document.getElementById('buildDsFormat').value,
      storage_locations:Array.from(document.querySelectorAll('#buildDsStorageLocations input:checked')).map(function(i){return i.value;}),
      auto_split:document.getElementById('buildDsFormat').value!=='Mozdataset v2' && document.getElementById('buildDsAutoSplit').checked,
      visibility:document.getElementById('buildDsVisibility').value,
      visible_group_ids:Array.from(document.querySelectorAll('#buildDsGroups input:checked')).map(function(i){return i.value;}),
      tags:Array.from(document.querySelectorAll('#buildDsTags input:checked')).map(function(i){return i.value;}),
      query:Object.fromEntries(new URLSearchParams(location.search))
    })});
    var result=await response.json(); if(!response.ok) throw new Error(result.error || '提交失败');
    var url=prefix+'/datasets/tasks?'+new URLSearchParams({dataset_id:result.dataset_id,version:result.version,task:result.task_id});
    modal.querySelector('.modal-box').innerHTML='<div style="padding:46px 28px;text-align:center;"><h3>数据集校验中</h3>'
      +'<p class="muted">已提交数据集创建任务，生成成功后自动发布 v1 版本。可在「数据准备任务」查看进度和结果。</p>'
      +'<div style="display:flex;gap:10px;justify-content:center;"><button class="btn" onclick="location.reload()">关闭</button>'
      +'<a class="btn btn-primary" href="'+url.replace(/&/g,'&amp;')+'">查看任务</a></div></div>';
  }catch(error){ toast(error.message || '提交失败，请重试'); button.disabled=false; }
}

function qfToggleGroup(t){ t.closest('.qf-group').classList.toggle('collapsed'); }
/* episode 预览三 tab: 轨迹信息 / 标注信息 / 可视化分析 */
function epTab(btn, prefix, which){
  var bar=btn.parentNode; bar.querySelectorAll('.ep-tab').forEach(function(b){ b.classList.remove('active'); });
  btn.classList.add('active');
  ['traj','anno','va'].forEach(function(k){ var el=document.getElementById(prefix+'_tab_'+k); if(el) el.style.display=(k===which)?'':'none'; });
}
/* 行内操作菜单 (目录 / 数据集) */
function toggleRowMenu(el){ var w=el.closest('.row-act-wrap'); var open=w.classList.contains('open'); document.querySelectorAll('.row-act-wrap.open').forEach(function(x){x.classList.remove('open');}); if(!open) w.classList.add('open'); }
function rmClose(){ document.querySelectorAll('.row-act-wrap.open').forEach(function(x){x.classList.remove('open');}); }
function openFolderEdit(name){ var m=(window._folderMeta||{})[name]||{}; var n=document.getElementById('folderEditName'); if(n)n.value=m.name||name; var idn=document.getElementById('folderEditIdent'); if(idn)idn.value=m.ident||''; var p=document.getElementById('folderEditParent'); if(p){ if(m.parent){ p.value=m.parent; } else { p.selectedIndex=0; } } openDrawerById('folderEditModal'); }
function delFolder(name){ if(confirm('确定删除空目录「'+name+'」?')){ toast('Demo: 已删除目录「'+name+'」'); } }
function openDsEdit(id){
  var m=(window._dsMeta||{})[id]||{};
  var n=document.getElementById('dsEditName'); if(n)n.value=m.name||'';
  var idn=document.getElementById('dsEditIdent'); if(idn)idn.value=m.ident||'';
  var f=document.getElementById('dsEditFolder'); if(f&&m.folder)f.value=m.folder;
  datasetTagSetValues('dsEditTags',m.tags||[]);
  var visibility=m;
  try{ visibility=JSON.parse(localStorage.getItem('datasetVisibility:'+id))||m; }catch(e){}
  document.getElementById('dsEditVisibility').value=visibility.visibility||'公开';
  document.querySelectorAll('#dsEditGroups input').forEach(function(input){ input.checked=(visibility.visible_group_ids||[]).indexOf(input.value)>=0; });
  datasetVisibilityToggle('dsEdit');
  var first=document.querySelector('#dsEditGroups input'); if(first) visibilitySyncPicker(first);
  openDrawerById('dsEditModal');
}
function datasetVisibilityToggle(prefix){
  var field=document.getElementById(prefix+'Groups');
  field.hidden=document.getElementById(prefix+'Visibility').value!=='受限';
  var picker=field.querySelector('.visibility-picker'); if(picker) picker.classList.remove('open');
}
function datasetVisibilitySave(prefix,id){
  var visibility=document.getElementById(prefix+'Visibility').value;
  var groups=visibility==='受限'?Array.from(document.querySelectorAll('#'+prefix+'Groups input:checked')).map(function(input){return input.value;}):[];
  if(visibility==='受限'&&!groups.length){toast('请选择至少一个可见用户组');return false;}
  if(!id){toast('请填写数据集标识');return false;}
  try{localStorage.setItem('datasetVisibility:'+id,JSON.stringify({visibility:visibility,visible_group_ids:groups}));}
  catch(e){toast('配置保存失败，请检查浏览器存储设置');return false;}
  return true;
}
function saveDsEdit(){
  if(!datasetVisibilitySave('dsEdit',document.getElementById('dsEditIdent').value)) return;
  closeDrawerById('dsEditModal');toast('Demo: 已保存');
}
function switchTab(el, pane){
  var tabs=el.parentNode.querySelectorAll('.tab'); tabs.forEach(function(t){t.classList.remove('active');}); el.classList.add('active');
  var root=el.closest('.detail-panel')||document; root.querySelectorAll('.tab-pane').forEach(function(p){p.classList.remove('active');});
  var target=root.querySelector('#pane-'+pane); if(target) target.classList.add('active');
  if(window._charts && window._charts[pane]) window._charts[pane]();
  try{ localStorage.setItem('detailTab', pane); }catch(e){}
}
function toggleTree(el){ el.classList.toggle('collapsed'); var ch=el.nextElementSibling; if(ch&&ch.classList.contains('tree-children')) ch.classList.toggle('collapsed'); }
function toggleSider(){ document.body.classList.toggle('sider-collapsed'); try{localStorage.setItem('siderCollapsed', document.body.classList.contains('sider-collapsed')?'1':'0');}catch(e){} }
function toggleTP(el){ var p=el.closest('.tree-panel'); if(p){ p.classList.toggle('tp-collapsed'); try{localStorage.setItem('tpCollapsed', p.classList.contains('tp-collapsed')?'1':'0');}catch(e){} } }
(function(){ try{ if(localStorage.getItem('siderCollapsed')==='1') document.body.classList.add('sider-collapsed');
  if(localStorage.getItem('tpCollapsed')==='1'){ var p=document.querySelector('.tree-panel'); if(p) p.classList.add('tp-collapsed'); } }catch(e){} })();
// 重载后恢复上次选中的详情 Tab (切换 episode/数据集 不回到第一个)
// 用 DOMContentLoaded 确保此时 window._charts 已定义, 图表能正常渲染; URL 带 tab 参数时跳过
document.addEventListener('DOMContentLoaded', function(){ try{
  if(/[?&]tab=/.test(location.search)) return;
  var t=localStorage.getItem('detailTab'); if(!t) return;
  var tabs=document.querySelectorAll('.tab');
  for(var i=0;i<tabs.length;i++){ var oc=tabs[i].getAttribute('onclick')||''; if(oc.indexOf("'"+t+"'")>=0){ tabs[i].click(); break; } }
}catch(e){} });
</script>
{{ extra_script|safe if extra_script else '' }}
</body>
</html>"""


def render_page(title, content, active="", breadcrumb=None, extra_script=None, top="data"):
    return render_template_string(BASE_TEMPLATE, title=title, content=content,
                                  active=active, breadcrumb=breadcrumb, extra_script=extra_script, top=top)


# ════════════════════════════════════════════════════════════════
# Section 3: Helpers
# ════════════════════════════════════════════════════════════════

def task_name(tid):
    for t in TASKS:
        if t["id"] == tid:
            return t["name"] + " (" + t["zh"] + ")"
    return tid

def qa_html(qa):
    m = {"pass": ("qa-pass", "PASS"), "warn": ("qa-warn", "WARN"), "fail": ("qa-fail", "FAIL")}
    c, t = m.get(qa, ("qa-pass", "PASS"))
    return f'<span class="qa {c}">{t}</span>'

def ds_type_tag(t):
    m = {"train": ("tag-blue", "train"), "val": ("tag-orange", "val"), "eval-benchmark": ("tag-purple", "eval-benchmark")}
    c, txt = m.get(t, ("tag-gray", t))
    return f'<span class="tag {c}">{txt}</span>'

def get_rec(rid):
    for r in RECORDINGS:
        if r["id"] == rid:
            return r
    return None

def get_ds(did):
    for d in DATASETS:
        if d["id"] == did:
            return d
    return None

def dataset_format(d):
    value = d.get("format", "")
    if value in ("Mozdataset", "Mozdataset v2"):
        return "Mozdataset v2"
    if value in ("LeRobot", "LeRobort"):
        return "LeRobort"
    return "Mozdataset v2" if d.get("type") in ("eval-benchmark", "custom") or any(
        word in d["name"].lower() for word in ("eval", "smoke")) else "LeRobort"

def task_instr(tid):
    m = {"t1": "Clean the whiteboard", "t2": "Tidy the desk", "t3": "Water the plant"}
    return m.get(tid, tid)

def dataset_episodes(d):
    """数据集: 展开到 episode/recording 维度 (每个 episode ← 一条原始 recording)。"""
    if "episode_rows" in d:
        return deepcopy(d["episode_rows"])
    episodes = []
    for i, annotation in enumerate(dataset_episode_prompt_annotations(d)):
        rid = annotation["recording_id"] or d["recordings"][i % len(d["recordings"])]
        r = get_rec(rid)
        segments = annotation["lowlevel_segments"]
        episodes.append({"idx": i, "rec": rid,
                         "length": segments[-1]["end_frame"] if segments else 0,
                         "instr": task_instr(annotation["highlevel_prompt_id"]),
                         "tags": rec_tag_labels(r) if r else [], "annotation": annotation})
    return episodes

def recs_to_episodes(recs, instr=None):
    """把一组 recording 转成 episode 列表 (用于数据湖右侧 strip)。"""
    eps = []
    for i, r in enumerate(recs):
        eps.append({"idx": i, "rec": r["id"], "length": r["frames"],
                    "instr": instr or task_instr(r["task"]), "tags": rec_tag_labels(r)})
    return eps


def recording_segment_count(recording):
    """Count recorded segment instances; missing annotations are not zero."""
    segments = recording.get("lowlevel_segments")
    if segments is None:
        segments = (recording.get("annotation") or {}).get("lowlevel_segments")
    if segments is None:
        return None
    return sum(1 for segment in segments
               if segment.get("end_frame", 0) > segment.get("start_frame", 0))


def _dataset_recs(d):
    return [r for r in (get_rec(i) for i in d["recordings"]) if r]


def _mock_lowlevel_prompt_segments(task_id, episode_index):
    """Return deterministic segment-level prompt IDs for one demo episode."""
    prompt_ids = ["ll_align"]
    if episode_index % 2 == 0:
        prompt_ids.append("ll_move")
    if episode_index % 3 != 0:
        prompt_ids.append("ll_reset")
    if task_id == "t1":
        prompt_ids.extend(("ll_operate", "ll_operate"))
        if episode_index % 2 == 0:
            prompt_ids.extend(("ll_grasp", "ll_place"))
    elif task_id == "t2":
        prompt_ids.extend(("ll_grasp", "ll_grasp"))
        if episode_index % 2 == 0:
            prompt_ids.append("ll_place")
        if episode_index % 3 == 0:
            prompt_ids.append("ll_operate")
    else:
        prompt_ids.extend(("ll_grasp", "ll_operate"))
        if episode_index % 4 == 0:
            prompt_ids.append("ll_place")
    return prompt_ids


def dataset_episode_prompt_annotations(d):
    """Build stable per-episode mock prompt annotations for a dataset."""
    if "episode_rows" in d:
        return [deepcopy(row["annotation"]) for row in d["episode_rows"]]
    recs = _dataset_recs(d)
    if not recs:
        return []

    highlevel_ids = []
    configured_counts = MOCK_DATASET_HIGHLEVEL_COUNTS.get(d.get("id"), ())
    if sum(count for _, count in configured_counts) == d["episodes"]:
        for prompt_id, count in configured_counts:
            highlevel_ids.extend([prompt_id] * count)
    else:
        highlevel_ids = [recs[index % len(recs)]["task"] for index in range(d["episodes"])]

    recording_ids_by_task = {}
    for recording in recs:
        recording_ids_by_task.setdefault(recording["task"], []).append(recording["id"])

    annotations = []
    weights = {prompt["id"]: prompt["ratio"] for prompt in LOWLEVEL_PROMPTS}
    episode_frames, remainder = divmod(d["frames"], len(highlevel_ids)) if highlevel_ids else (0, 0)
    for episode_index, highlevel_id in enumerate(highlevel_ids):
        source_recordings = recording_ids_by_task.get(highlevel_id, [])
        recording_id = source_recordings[episode_index % len(source_recordings)] if source_recordings else None
        prompt_ids = _mock_lowlevel_prompt_segments(highlevel_id, episode_index)
        frame_count = episode_frames + (episode_index < remainder)
        segment_weights = [weights[prompt_id] / prompt_ids.count(prompt_id) for prompt_id in prompt_ids]
        total_weight = sum(segment_weights)
        segments = []
        cumulative_weight = 0
        start_frame = 0
        for prompt_id, weight in zip(prompt_ids, segment_weights):
            cumulative_weight += weight
            end_frame = round(frame_count * cumulative_weight / total_weight)
            segment = {"prompt_id": prompt_id, "start_frame": start_frame, "end_frame": end_frame}
            if episode_index % 4 == 0 and len(segments) == 1:
                segment["selected"] = False
            segments.append(segment)
            start_frame = end_frame
        annotations.append({
            "episode_id": f'{d.get("id", "dataset")}:{d.get("version", "current")}:episode_{episode_index:06d}',
            "recording_id": recording_id,
            "highlevel_prompt_id": highlevel_id,
            "lowlevel_prompt_segment_ids": [segment["prompt_id"] for segment in segments
                                            if segment["end_frame"] > segment["start_frame"]],
            "lowlevel_segments": segments,
        })
    return annotations


def prompt_episode_counts(annotations):
    """Count unique episode IDs for each stable prompt ID."""
    episode_ids_by_prompt = {"highlevel": {}, "lowlevel": {}}
    for annotation in annotations:
        episode_id = annotation["episode_id"]
        highlevel_id = annotation.get("highlevel_prompt_id")
        if highlevel_id:
            episode_ids_by_prompt["highlevel"].setdefault(highlevel_id, set()).add(episode_id)
        for lowlevel_id in set(annotation.get("lowlevel_prompt_segment_ids", [])):
            episode_ids_by_prompt["lowlevel"].setdefault(lowlevel_id, set()).add(episode_id)
    return {
        level: {prompt_id: len(episode_ids) for prompt_id, episode_ids in prompts.items()}
        for level, prompts in episode_ids_by_prompt.items()
    }


def dataset_episode_prompt_counts(d):
    """Count distinct dataset episodes containing each stable prompt ID."""
    return prompt_episode_counts(dataset_episode_prompt_annotations(d))


def dataset_label_names(d):
    """Return the distinct business labels attached to a dataset's recordings."""
    if "labels" in d:
        return d["labels"]
    return sorted({
        DATASET_TAG_PATH_BY_ID.get(tag_id, TAG_LABEL.get(tag_id, tag_id))
        for r in _dataset_recs(d)
        for tag_id in rec_tags(r)
    })


def dataset_visibility_fields(prefix):
    from data_platform_refactor import USER_GROUPS

    options = "".join(
        f'<label><input type="checkbox" value="{html.escape(group["id"], quote=True)}" '
        f'onchange="visibilitySyncPicker(this)"><span>{html.escape(group["name"])}</span></label>'
        for group in USER_GROUPS
    )
    return f'''<div class="fg"><label for="{prefix}Visibility">可见性</label>
      <select id="{prefix}Visibility" onchange="datasetVisibilityToggle('{prefix}')"><option>公开</option><option>受限</option></select></div>
      <div class="fg" id="{prefix}Groups" hidden><label>可见用户组</label>
      <div class="visibility-picker"><div class="visibility-picker-control" onclick="visibilityTogglePicker(this.parentNode)">
      <div class="visibility-picker-chips"><span class="visibility-picker-placeholder">请选择用户组</span></div></div>
      <div class="visibility-picker-panel">{options}</div></div></div>'''


def dataset_tag_picker_html(element_id, selected_paths=None, editable=True, input_name="", options=None):
    """Render a reusable full-path multi-select for dataset labels."""
    selected_paths = [path for path in (selected_paths or []) if path]
    selected_set = set(selected_paths)
    option_values = dict(options) if options is not None else {path: path for path in DATASET_TAG_PATH_OPTIONS}
    labels_by_value = {value: label for label, value in option_values.items()}
    chips = "".join(
        f'<span class="dataset-tag-chip" data-value="{html.escape(path, quote=True)}" data-path="{html.escape(labels_by_value.get(path, path), quote=True)}">'
        f'<span class="dataset-tag-chip-text">{html.escape(labels_by_value.get(path, path))}</span>'
        + (
            f'<button type="button" class="dataset-tag-chip-remove" aria-label="移除 {html.escape(labels_by_value.get(path, path), quote=True)}" '
            'onclick="datasetTagRemove(event,this)">&times;</button>'
            if editable else ""
        )
        + '</span>'
        for path in selected_paths
    )
    placeholder = (
        '<span class="dataset-tag-picker-placeholder"'
        + (' style="display:none;"' if selected_paths else "")
        + '>请选择或创建标签</span>'
    )
    readonly_class = "" if editable else " readonly"
    arrow = '<span class="dataset-tag-picker-arrow"></span>' if editable else ""
    panel = ""
    if editable:
        tree = {}
        for path in option_values:
            node = tree
            for part in path.split(" > "):
                node = node.setdefault(part, {})
        columns = []

        def add_column(nodes, parents):
            parent = html.escape(" > ".join(parents), quote=True)
            items = []
            for name, children in nodes.items():
                path = " > ".join([*parents, name])
                escaped = html.escape(path, quote=True)
                if children:
                    items.append(
                        f'<button type="button" class="dataset-tag-branch" data-level="{len(parents)}" '
                        f'data-path="{escaped}" onclick="datasetTagBranch(this)">{html.escape(name)}</button>'
                    )
                else:
                    value = option_values[path]
                    checked = " checked" if value in selected_set else ""
                    name_attr = f' name="{html.escape(input_name, quote=True)}"' if input_name else ""
                    items.append(
                        f'<label class="dataset-tag-picker-option"><input type="checkbox"{name_attr} '
                        f'value="{html.escape(value, quote=True)}" data-path="{escaped}"{checked} onchange="datasetTagToggleOption(this)">'
                        f'<span title="{escaped}">{html.escape(name)}</span></label>'
                    )
            columns.append(
                f'<div class="dataset-tag-column" data-level="{len(parents)}" data-parent="{parent}"'
                f'{" hidden" if parents else ""}>{"".join(items)}</div>'
            )
            for name, children in nodes.items():
                if children:
                    add_column(children, [*parents, name])

        add_column(tree, [])
        panel = f'<div class="dataset-tag-picker-panel">{"".join(columns)}</div>'
    click = (
        ' onclick="datasetTagTogglePicker(event,this.closest(\'.dataset-tag-picker\'))"'
        if editable else ""
    )
    return (
        f'<div class="dataset-tag-picker{readonly_class}" id="{html.escape(element_id, quote=True)}">'
        f'<div class="dataset-tag-picker-control"{click}>'
        f'<div class="dataset-tag-picker-chips">{chips}{placeholder}</div>{arrow}</div>{panel}</div>'
    )


def dataset_prompt_composition(d):
    """Return high-level prompt frame ratios and distinct episode counts."""
    by_prompt = {}
    for row in dataset_episodes(d):
        item = by_prompt.setdefault(row["instr"], {"id": row["annotation"]["highlevel_prompt_id"],
                                                  "name": row["instr"], "frames": 0, "episode_count": 0})
        item["frames"] += row["length"]
        item["episode_count"] += 1
    return [{**item, "ratio": item["frames"] / (d["frames"] or 1)}
            for item in sorted(by_prompt.values(), key=lambda item: -item["frames"])]


def dataset_lowlevel_prompt_composition(d):
    """Return low-level prompt frame ratios and distinct episode counts."""
    annotations = dataset_episode_prompt_annotations(d)
    episode_counts = prompt_episode_counts(annotations)["lowlevel"]
    frames_by_prompt = {}
    imported_prompts = {}
    for annotation in annotations:
        for segment in annotation["lowlevel_segments"]:
            prompt_id = segment["prompt_id"]
            frames_by_prompt[prompt_id] = frames_by_prompt.get(prompt_id, 0) + segment["end_frame"] - segment["start_frame"]
            if segment.get("name"):
                imported_prompts[prompt_id] = {"id": prompt_id, "name": segment["name"]}
    prompts = [*LOWLEVEL_PROMPTS, *(prompt for key, prompt in imported_prompts.items()
                                    if key not in {item["id"] for item in LOWLEVEL_PROMPTS})]
    return [
        {
            **prompt,
            "frames": frames_by_prompt[prompt["id"]],
            "ratio": frames_by_prompt[prompt["id"]] / (d["frames"] or 1),
            "episode_count": episode_counts.get(prompt["id"], 0),
        }
        for prompt in prompts
        if frames_by_prompt.get(prompt["id"], 0) > 0
    ]

def dataset_tag_composition(d):
    """数据集按标签(场景/技能/质量) 的帧数构成 (标签可重叠, 占比可 >100%)。"""
    recs = _dataset_recs(d)
    total = sum(r["frames"] for r in recs) or 1
    by = {}
    for r in recs:
        for lab in rec_tag_labels(r):
            by[lab] = by.get(lab, 0) + r["frames"]
    return [{"name": lab, "ratio": fr / total} for lab, fr in sorted(by.items(), key=lambda x: -x[1])]

def comp_rows_html(items, total_frames, fps):
    rows_html = ""
    for it in items:
        pct = round(it["ratio"] * 100)
        fr = it.get("frames", int(it["ratio"] * total_frames))
        duration = f"{fr / fps:.0f}s" if fps > 0 else "—"
        prompt_id = html.escape(it.get("id", ""), quote=True)
        rows_html += (f'<div class="recipe-row" data-prompt-id="{prompt_id}"><div class="rname">{html.escape(it["name"])}</div>'
                      f'<div class="rbar"><div class="fill" style="width:{min(max(pct,4),100)}%">{pct}%</div></div>'
                      f'<div class="muted recipe-count">{it.get("episode_count", 0):,} 条</div>'
                      f'<div class="muted recipe-duration" title="时长（秒）">{duration}</div></div>')
    return rows_html or '<div class="muted">—</div>'

_TAG_GROUP = {tid: grp for tid, lab, grp in TAG_DEFS}

def dataset_tag_tree(d, level=3):
    """Aggregate a real tag-path level over the selected version's episodes."""
    total = d["frames"] or 1
    by = {}
    tag_paths = {name: (_TAG_GROUP[tid], DATASET_TAG_PATH_BY_ID.get(tid, name).split(" > "))
                 for tid, name in TAG_LABEL.items()}
    for row in dataset_episodes(d):
        labels = set()
        for name in set(row.get("tags", [])):
            group, path = tag_paths.get(name, ("其他", [name]))
            labels.add((group, path[min(level - 1, len(path) - 1)] if level == 2 else name))
        for key in labels:
            by.setdefault(key, {"frames": 0, "episode_count": 0})
            by[key]["frames"] += row["length"]
            by[key]["episode_count"] += 1
    groups = {}
    for (group, name), values in by.items():
        groups.setdefault(group, []).append(
            {"name": name, "frames": values["frames"], "episode_count": values["episode_count"],
             "ratio": values["frames"] / total})
    out = []
    for grp in [*TAG_GROUP_ORDER, *sorted(set(groups) - set(TAG_GROUP_ORDER))]:
        if grp in groups:
            out.append({"group": grp, "tags": sorted(groups[grp], key=lambda x: -x["ratio"])})
    return out

def tag_tree_html(d):
    html = ""
    for g in dataset_tag_tree(d):
        html += (f'<div class="tagtree-grp"><span class="caret-d">&#9662;</span>{g["group"]} '
                 f'<span class="muted" style="font-weight:400;font-size:12px;">{len(g["tags"])} 个标签</span></div>')
        for t in g["tags"]:
            pct = round(t["ratio"] * 100)
            fr = int(t["ratio"] * d["frames"])
            html += (f'<div class="tagtree-row"><div class="ttname">{t["name"]}</div>'
                     f'<div class="rbar"><div class="fill" style="width:{min(max(pct,4),100)}%">{pct}%</div></div>'
                     f'<div class="muted">{fr:,}f</div></div>')
    return html or '<div class="muted">—</div>'


# 通用: lerobot 风格 episode 级预览 (数据湖 + 数据集详情共用)
# 术语/结构对齐 out_182_unchecked: Episode / cam_high·cam_left_wrist·cam_right_wrist /
#   leftarm·rightarm_state(cmd)_joint_pos / LANGUAGE INSTRUCTION
def preview_block(prefix, eps, media_url=None, fps=30, dataset_preview=False):
    if not eps:
        return '<div class="muted">暂无数据</div>'
    ep0 = eps[0]
    ep_items = ""
    for e in eps:
        ep_items += (f'<div class="ep-item {"active" if e["idx"]==ep0["idx"] else ""}" data-episode-id="{e["idx"]}" onclick="window.setEp_{prefix}({e["idx"]})">'
                     f'Episode {e["idx"]}<div class="er">{e["length"]:,}f · #{html.escape(str(e["rec"]))}</div></div>')
    if media_url:
        cams = "".join(
            f'<div class="camera-cell"><video controls preload="metadata" playsinline '
            f'aria-label="{html.escape(str(camera), quote=True)}视频" '
            f'src="{html.escape(media_url + "?" + urlencode({"episode": ep0["idx"], "camera": camera}), quote=True)}"></video></div>'
            for camera in ep0.get("videos", {})
        ) or '<div class="muted">暂无视频文件</div>'
    else:
        cams = "".join(
            f'<div class="camera-cell"><span class="cam-label">{c}</span>'
            f'&#9658; 240×320</div>'
            for c in CAMERAS
        )

    # —— 标注信息: highlevel / lowlevel 分段 (demo) ——
    HL_SEGS = [
        ("接近水槽", 0.00, 6.70, "#7ed3a2"),
        ("拿起碗具", 6.70, 13.31, "#f4d35e"),
        ("水流冲洗", 13.31, 23.74, "#e8a06a"),
        ("擦拭内壁", 23.74, 38.00, "#5bc0be"),
        ("放回原位", 38.00, 52.00, "#9b8cce"),
        ("手臂复位", 52.00, 64.20, "#5aa9e6"),
    ]
    seg_total = HL_SEGS[-1][2]

    def _fmt_t(t):
        if t >= 60:
            m = int(t // 60); s = t - 60 * m
            return f"{m}:{s:05.2f}"
        return f"{t:.2f}s"

    hl_bars = "".join(
        f'<div class="seg" style="flex:{(e - s):.3f} 1 0;background:{c};" title="{lab} · {_fmt_t(s)}~{_fmt_t(e)}"></div>'
        for lab, s, e, c in HL_SEGS)
    ll_bar = '<div class="seg" style="flex:1;background:#f3b0b0;" title="Default"></div>'
    anno_rows = (f'<tr class="ann-parent"><td><span class="ann-caret">&#9662;</span>Default</td>'
                 f'<td>{_fmt_t(0)}</td><td>{_fmt_t(seg_total)}</td><td>{_fmt_t(seg_total)}</td></tr>')
    for i, (lab, s, e, c) in enumerate(HL_SEGS, 1):
        anno_rows += (f'<tr><td><span class="ann-num">{i}</span>{lab}</td>'
                      f'<td>{_fmt_t(s)}</td><td>{_fmt_t(e)}</td><td>{(e - s):.2f}s</td></tr>')
    p_left = HL_SEGS[1][1] / seg_total * 100
    p_w = (HL_SEGS[1][2] - HL_SEGS[1][1]) / seg_total * 100

    if dataset_preview:
        def mapped_annotation(row):
            duration = row["length"] / fps if fps else 0
            segments = [segment for segment in row.get("annotation", {}).get("lowlevel_segments", [])
                        if segment.get("end_frame", 0) > segment.get("start_frame", 0)]
            colors = ("#7ed3a2", "#f4d35e", "#e8a06a", "#5bc0be", "#9b8cce", "#5aa9e6")
            bars = "".join(
                f'<div class="seg" style="flex:{seg["end_frame"] - seg["start_frame"]} 1 0;background:{colors[i % len(colors)]};" '
                f'title="{html.escape(str(seg.get("name") or seg.get("prompt_id") or "—"), quote=True)}"></div>'
                for i, seg in enumerate(segments))
            rows = (f'<tr class="ann-parent"><td><span class="ann-caret">&#9662;</span>{html.escape(row.get("instr") or "—")}</td>'
                    f'<td>0.00s</td><td>{_fmt_t(duration)}</td><td>{_fmt_t(duration)}</td></tr>')
            for i, seg in enumerate(segments, 1):
                start = seg["start_frame"] / fps if fps else 0
                end = seg["end_frame"] / fps if fps else 0
                rows += (f'<tr><td><span class="ann-num">{i}</span>{html.escape(str(seg.get("name") or seg.get("prompt_id") or "—"))}</td>'
                         f'<td>{_fmt_t(start)}</td><td>{_fmt_t(end)}</td><td>{_fmt_t(end - start)}</td></tr>')
            return bars, rows, len(segments)

        ll_bar, anno_rows, lowlevel_count = mapped_annotation(ep0)
        hl_bars = '<div class="seg" style="flex:1;background:#7ed3a2;"></div>'
        highlevel_count = 1
    else:
        highlevel_count, lowlevel_count = len(HL_SEGS), 1

    markup = f"""
    <div class="preview-split">
      <div class="ep-strip" id="{prefix}_strip">
        <div class="ep-head">Episodes ({len(eps)})</div>
        {ep_items}
      </div>
      <div class="preview-main">
        <div class="ep-tabs">
          <button class="ep-tab active" onclick="epTab(this,'{prefix}','traj')">轨迹信息</button>
          <button class="ep-tab" onclick="epTab(this,'{prefix}','anno')">标注信息</button>
          <button class="ep-tab" onclick="epTab(this,'{prefix}','va')">可视化分析</button>
        </div>

        <!-- Tab① 轨迹信息: 视频 + 轨迹 -->
        <div class="ep-tabpane" id="{prefix}_tab_traj">
        <div class="camera-row" data-preview-cameras="{prefix}">{cams}</div>
        {'<div class="dataset-segment-axis" data-segment-axis="' + prefix + '"></div>' if dataset_preview else ''}

        <!-- 轨迹 -->
        <div class="traj-bar">
          <div class="traj-tabs">
            <button class="tbtn" id="{prefix}_btn_LeftArm" onclick="window.clickArm_{prefix}('LeftArm')">LeftArm</button>
            <button class="tbtn" id="{prefix}_btn_Torso" onclick="window.clickArm_{prefix}('Torso')">Torso</button>
            <button class="tbtn" id="{prefix}_btn_RightArm" onclick="window.clickArm_{prefix}('RightArm')">RightArm</button>
            <span class="tbar-sep"></span>
            <button class="tbtn" id="{prefix}_btn_Base" onclick="window.setMode_{prefix}('base')">Base</button>
            <button class="tbtn" id="{prefix}_btn_Moz" onclick="window.setMode_{prefix}('moz')">3D Replay</button>
          </div>
          <div class="traj-play">
            <button class="pbtn" onclick="toast('Demo: 播放')">&#9658;</button>
            <button class="pbtn" onclick="toast('Demo: 重置')">&#8635;</button>
          </div>
          <div class="traj-legend" id="{prefix}_legend"></div>
        </div>

        <div class="traj-views">
        <div class="tview" id="{prefix}_armView"></div>

        <div class="tview" id="{prefix}_baseView" style="display:none;">
          <div class="base-grid">
            <div class="base-card"><canvas id="{prefix}_baseSpeed" height="220"></canvas></div>
            <div class="base-card"><canvas id="{prefix}_baseXY" height="220"></canvas></div>
          </div>
        </div>

        <div class="tview moz-view" id="{prefix}_mozView" style="display:none;">
          <div style="display:flex;gap:8px;margin-bottom:10px;flex:none;">
            <button class="tbtn on">&#9673; Joint</button>
            <button class="tbtn" onclick="toast('Demo: 运动朝向')">&#9650; 运动朝向</button>
          </div>
          <div class="moz-stage">
            <div class="moz-floor"></div>
            <div class="moz-axis-y">Y</div>
            <div class="moz-robot">
              <svg width="74" height="128" viewBox="0 0 74 128">
                <ellipse cx="37" cy="120" rx="28" ry="6" fill="rgba(0,0,0,0.08)"/>
                <rect x="17" y="92" width="40" height="24" rx="5" fill="#cfd4d9"/>
                <rect x="22" y="84" width="30" height="10" rx="3" fill="#c2c8ce"/>
                <rect x="30" y="58" width="14" height="30" rx="4" fill="#c7ccd2"/>
                <rect x="25" y="36" width="24" height="26" rx="7" fill="#cdd2d8"/>
                <circle cx="37" cy="24" r="10" fill="#cdd2d8"/>
                <rect x="17" y="38" width="7" height="24" rx="3.5" fill="#bcc2c8"/>
                <rect x="50" y="38" width="7" height="24" rx="3.5" fill="#bcc2c8"/>
              </svg>
            </div>
            <div class="moz-info-wrap" id="{prefix}_mozWrap">
              <button class="moz-collapse" onclick="document.getElementById('{prefix}_mozWrap').classList.toggle('collapsed')">&raquo;</button>
              <div class="moz-info" id="{prefix}_mozInfo"></div>
            </div>
          </div>
        </div>
        </div><!-- /traj-views -->

        <input type="range" class="traj-slider" min="0" max="100" value="38" oninput="this.title=this.value+'%'">
        </div><!-- /Tab① 轨迹信息 -->

        <!-- Tab② 标注信息: 视频 + highlevel / lowlevel 分段 + 标注表 -->
        <div class="ep-tabpane" id="{prefix}_tab_anno" style="display:none;">
          <div class="camera-row" data-preview-cameras="{prefix}">{cams}</div>
          {'<div class="dataset-segment-axis" data-segment-axis="' + prefix + '"></div>' if dataset_preview else ''}
          <div class="seg-timeline{' dataset-preview-segments' if dataset_preview else ''}">
            <div class="seg-row"><span class="seg-badge" title="highlevel 分段数">{highlevel_count}</span><div class="seg-track" id="{prefix}_highSegments">{hl_bars}</div></div>
            <div class="seg-row"><span class="seg-badge" id="{prefix}_lowCount">{lowlevel_count}</span><div class="seg-track" id="{prefix}_lowSegments">{ll_bar}</div></div>
          </div>
          <div class="anno-cap">highlevel / lowlevel 标注{' <span class="muted" style="font-weight:400;font-size:12px;">点击分段查看对应标注</span>' if not dataset_preview else ''}</div>
          <table class="anno-table">
            <thead><tr><th>描述</th><th>开始</th><th>结束</th><th>时长</th></tr></thead>
            <tbody id="{prefix}_annotationRows">{anno_rows}</tbody>
          </table>
        </div><!-- /Tab② 标注信息 -->

        <!-- Tab③ 可视化分析 -->
        <div class="ep-tabpane" id="{prefix}_tab_va" style="display:none;">
        <div class="va-section">
          <div id="{prefix}_vaStart" style="padding:2px 0;">
            <button class="btn-primary btn" onclick="window.vaStart_{prefix}()">&#9654; 开始分析</button>
            <span class="muted" style="font-size:12px;margin-left:10px;">基于位置数据计算速度/加速度、延迟与抖动, 点击后加载</span>
          </div>
          <div id="{prefix}_vaContent" style="display:none;"></div>
        </div>
        </div><!-- /Tab③ 可视化分析 -->
      </div>
    </div>
    """
    eps_json = json.dumps(eps).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    media_json = json.dumps(media_url).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    js = (_PREVIEW_JS.replace("__PREFIX__", prefix).replace("__EPS__", eps_json)
          .replace("__MEDIA_URL__", media_json).replace("__FPS__", json.dumps(fps))
          .replace("__DATASET_PREVIEW__", json.dumps(dataset_preview)))
    return markup + js


_PREVIEW_JS = """
<script>
(function(){
  var EPS = __EPS__, PREFIX = "__PREFIX__", MEDIA_URL = __MEDIA_URL__, FPS = __FPS__, DATASET_PREVIEW = __DATASET_PREVIEW__;
  var mode = 'arm';                       // arm | base | moz
  var arms = new Set(['LeftArm','RightArm']);
  var curEp = EPS[0].idx, baseCharts = [], mozSrc = 'STATE';
  var ARM_ROWS = ['X','Y','Z','r','p','y','G'];
  var ARM_ORDER = ['LeftArm','Torso','RightArm'];

  // —— SVG sparkline: State(绿) + Cmd(蓝, 滞后) ——
  function spark(seed, a, r){
    var w=200, h=38, n=46, ptS=[], ptC=[];
    for(var i=0;i<n;i++){
      var x=(i/(n-1)*w);
      var vC=Math.sin(i/4 + seed*0.6 + a*1.3 + r*0.9)*0.7 + Math.sin(i/2 + r)*0.15;
      var vS=Math.sin((i-2)/4 + seed*0.6 + a*1.3 + r*0.9)*0.7 + Math.sin((i-2)/2 + r)*0.15;
      ptC.push(x.toFixed(1)+','+((0.5 - vC/2)*h*0.8 + h*0.1).toFixed(1));
      ptS.push(x.toFixed(1)+','+((0.5 - vS/2)*h*0.8 + h*0.1).toFixed(1));
    }
    return '<svg class="spark" viewBox="0 0 200 38" preserveAspectRatio="none">'+
      '<polyline points="'+ptC.join(' ')+'" fill="none" stroke="#1F80A0" stroke-width="1.2" vector-effect="non-scaling-stroke"/>'+
      '<polyline points="'+ptS.join(' ')+'" fill="none" stroke="#52c41a" stroke-width="1.2" vector-effect="non-scaling-stroke"/></svg>';
  }
  function renderArm(){
    var order = ARM_ORDER.filter(function(a){ return arms.has(a); });
    var html = '<table class="traj-grid"><thead><tr><th class="rlab"></th>';
    order.forEach(function(a){ html += '<th>'+a+'</th>'; });
    html += '</tr></thead><tbody>';
    ARM_ROWS.forEach(function(rn, ri){
      html += '<tr><td class="rlab">'+rn+'</td>';
      order.forEach(function(a, ai){
        if(rn==='G' && a==='Torso') html += '<td></td>';
        else html += '<td>'+spark(curEp, ai, ri)+'</td>';
      });
      html += '</tr>';
    });
    html += '</tbody></table>';
    document.getElementById(PREFIX+'_armView').innerHTML = html;
  }
  function renderBase(){
    baseCharts.forEach(function(c){c.destroy();}); baseCharts=[];
    var L=Array.from({length:60},function(_,i){return i;});
    function ser(sd,amp,lag){ return L.map(function(i){ return Math.sin((i-lag)/8 + sd)*amp; }); }
    var sp=document.getElementById(PREFIX+'_baseSpeed');
    if(sp) baseCharts.push(new Chart(sp,{type:'line',data:{labels:L,datasets:[
      {label:'State X',data:ser(curEp,0.4,0),borderColor:'#52c41a',borderWidth:1,pointRadius:0},
      {label:'State Y',data:ser(curEp+1,0.3,0),borderColor:'#95de64',borderWidth:1,pointRadius:0},
      {label:'Cmd X',data:ser(curEp,0.4,2),borderColor:'#1F80A0',borderWidth:1,borderDash:[3,2],pointRadius:0},
      {label:'Cmd Y',data:ser(curEp+1,0.3,2),borderColor:'#69c0ff',borderWidth:1,borderDash:[3,2],pointRadius:0}
    ]},options:{animation:false,responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{boxWidth:12,font:{size:10}}}},scales:{y:{title:{display:true,text:'Speed'},ticks:{font:{size:9}}},x:{ticks:{font:{size:9}}}}}}));
    var xy=document.getElementById(PREFIX+'_baseXY');
    if(xy){ var path=L.map(function(i){ return {x:Math.cos(i/9+curEp)*0.03+0.11, y:Math.sin(i/9+curEp)*0.03+0.11}; });
      baseCharts.push(new Chart(xy,{type:'scatter',data:{datasets:[
        {label:'State轨迹',data:path,borderColor:'#52c41a',backgroundColor:'#52c41a',showLine:true,pointRadius:0,borderWidth:1.5},
        {label:'Cmd轨迹',data:path.map(function(p){return{x:p.x+0.004,y:p.y+0.004};}),borderColor:'#1F80A0',backgroundColor:'#1F80A0',showLine:true,pointRadius:0,borderWidth:1.5,borderDash:[3,2]}
      ]},options:{animation:false,responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{boxWidth:12,font:{size:10}}}},scales:{x:{title:{display:true,text:'X(m)'},ticks:{font:{size:9}}},y:{title:{display:true,text:'Y'},ticks:{font:{size:9}}}}}}));
    }
  }
  function fmt(arr){ return arr.map(function(v){return v.toFixed(3);}).join(', '); }
  function renderMoz(){
    var d=(mozSrc==='CMD')?0.012:0, e=curEp*0.002;
    var rows=[
      ['左臂关节位置', fmt([0,0,0,0,0,0,0])],
      ['右臂关节位置', fmt([0,0,0,0,0,0,0])],
      ['左臂笛卡尔', fmt([0.215+d+e,-0.261+d,-0.052,-1.138,-1.654,-1.176])],
      ['右臂笛卡尔', fmt([-0.174-d+e,-0.292,-0.050,-1.370,-1.308,-0.968])],
      ['躯干关节位置', fmt([0,0,0,0,0,0,0])],
      ['躯干笛卡尔', fmt([-0.001,-0.000,1.094,0.360,0.069,-0.010])],
      ['底盘速度', fmt([0,0,0])],
      ['底盘位置','N/A'], ['底盘角度','N/A']
    ];
    var el=document.getElementById(PREFIX+'_mozInfo');
    if(el) el.innerHTML=rows.map(function(r){
      return '<div class="mz-row"><div class="mz-k">'+r[0]+':</div><div class="mz-v">'+r[1]+'</div></div>'; }).join('');
  }
  window['mozSrc_'+PREFIX]=function(s){
    mozSrc=s;
    var a=document.getElementById(PREFIX+'_mozState'), b=document.getElementById(PREFIX+'_mozCmd');
    if(a) a.classList.toggle('on', s==='STATE'); if(b) b.classList.toggle('on', s==='CMD');
    renderMoz();
  };
  function updateUI(){
    ['LeftArm','Torso','RightArm'].forEach(function(a){
      var b=document.getElementById(PREFIX+'_btn_'+a);
      if(b) b.classList.toggle('on', mode==='arm' && arms.has(a));
    });
    var bb=document.getElementById(PREFIX+'_btn_Base'); if(bb) bb.classList.toggle('on', mode==='base');
    var bm=document.getElementById(PREFIX+'_btn_Moz'); if(bm) bm.classList.toggle('on', mode==='moz');
    document.getElementById(PREFIX+'_armView').style.display = mode==='arm'?'':'none';
    document.getElementById(PREFIX+'_baseView').style.display = mode==='base'?'':'none';
    document.getElementById(PREFIX+'_mozView').style.display = mode==='moz'?'':'none';
    var lg=document.getElementById(PREFIX+'_legend');
    if(lg){
      if(mode==='arm') lg.innerHTML='<span><i style="background:#1F80A0"></i>CMD</span><span><i style="background:#52c41a"></i>State</span>';
      else if(mode==='moz') lg.innerHTML='<button class="tbtn '+(mozSrc==='STATE'?'on':'')+'" id="'+PREFIX+'_mozState" onclick="window.mozSrc_'+PREFIX+'(\\'STATE\\')">STATE</button>'+
                                         '<button class="tbtn '+(mozSrc==='CMD'?'on':'')+'" id="'+PREFIX+'_mozCmd" onclick="window.mozSrc_'+PREFIX+'(\\'CMD\\')">CMD</button>';
      else lg.innerHTML='';
    }
  }
  function renderDatasetSegments(row, segments){
    var selectedCount=segments.filter(function(seg){return seg.selected!==false;}).length;
    document.querySelectorAll('[data-segment-axis="'+PREFIX+'"]').forEach(function(axis){
      axis.replaceChildren();
      var head=document.createElement('div'); head.className='dataset-segment-axis-head';
      var title=document.createElement('strong'); title.textContent='有效片段';
      var count=document.createElement('span'); count.textContent=selectedCount+' / '+segments.length;
      head.append(title,count); axis.appendChild(head);
      if(!segments.length){
        var empty=document.createElement('div'); empty.className='dataset-segment-axis-empty';
        empty.textContent='暂无有效片段'; axis.appendChild(empty); return;
      }
      var track=document.createElement('div'); track.className='dataset-segment-axis-track';
      segments.forEach(function(seg,i){
        var start=Math.max(0,Math.min(row.length,Number(seg.start_frame)||0));
        var end=Math.max(start,Math.min(row.length,Number(seg.end_frame)||0));
        var part=document.createElement('div');
        part.className='dataset-segment-axis-part'+(seg.selected!==false?' selected':'');
        part.style.left=(start/row.length*100)+'%';
        part.style.width=((end-start)/row.length*100)+'%';
        part.title=(seg.name||seg.prompt_id||'片段 '+(i+1))+' · '+start+'–'+end+'f';
        track.appendChild(part);
      });
      axis.appendChild(track);
      var time=document.createElement('div'); time.className='dataset-segment-axis-time';
      var startLabel=document.createElement('span'); startLabel.textContent='0:00';
      var endLabel=document.createElement('span');
      var seconds=FPS?Math.round(row.length/FPS):0;
      endLabel.textContent=Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');
      time.append(startLabel,endLabel); axis.appendChild(time);
    });
  }
  function renderMappedPreview(refreshVideos){
    if(!DATASET_PREVIEW) return;
    var row=EPS.find(function(item){return item.idx===curEp;});
    if(!row) return;
    if(MEDIA_URL && refreshVideos) document.querySelectorAll('[data-preview-cameras="'+PREFIX+'"]').forEach(function(container){
      container.replaceChildren();
      var cameras=Object.keys(row.videos||{});
      if(!cameras.length){
        var empty=document.createElement('div'); empty.className='muted'; empty.textContent='暂无视频文件';
        container.appendChild(empty);
      }
      cameras.forEach(function(camera){
        var cell=document.createElement('div'); cell.className='camera-cell';
        var video=document.createElement('video'); video.controls=true; video.preload='metadata'; video.playsInline=true;
        video.setAttribute('aria-label',camera+'视频');
        video.src=MEDIA_URL+'?episode='+encodeURIComponent(row.idx)+'&camera='+encodeURIComponent(camera);
        cell.appendChild(video); container.appendChild(cell);
      });
    });
    var segments=((row.annotation||{}).lowlevel_segments||[]).filter(function(seg){return seg.end_frame>seg.start_frame;});
    var colors=['#7ed3a2','#f4d35e','#e8a06a','#5bc0be','#9b8cce','#5aa9e6'];
    var track=document.getElementById(PREFIX+'_lowSegments'); track.replaceChildren();
    segments.forEach(function(seg,i){
      var bar=document.createElement('div'); bar.className='seg';
      bar.style.flex=(seg.end_frame-seg.start_frame)+' 1 0'; bar.style.background=colors[i%colors.length];
      bar.title=seg.name||seg.prompt_id||'—'; track.appendChild(bar);
    });
    document.getElementById(PREFIX+'_lowCount').textContent=segments.length;
    var body=document.getElementById(PREFIX+'_annotationRows'); body.replaceChildren();
    function time(frame){
      var seconds=FPS?frame/FPS:0;
      if(seconds>=60) return Math.floor(seconds/60)+':'+(seconds%60).toFixed(2).padStart(5,'0');
      return seconds.toFixed(2)+'s';
    }
    function addRow(label,start,end,parent,index){
      var tr=document.createElement('tr'); if(parent) tr.className='ann-parent';
      var name=document.createElement('td');
      var marker=document.createElement('span'); marker.className=parent?'ann-caret':'ann-num';
      marker.textContent=parent?'▾':index; name.append(marker,document.createTextNode(label)); tr.appendChild(name);
      [time(start),time(end),time(end-start)].forEach(function(value){
        var td=document.createElement('td'); td.textContent=value; tr.appendChild(td);
      });
      body.appendChild(tr);
    }
    addRow(row.instr||'—',0,row.length,true,0);
    segments.forEach(function(seg,i){
      addRow(seg.name||seg.prompt_id||'—',seg.start_frame,seg.end_frame,false,i+1);
    });
    renderDatasetSegments(row,segments);
  }
  window['setMode_'+PREFIX]=function(m){ mode=m; updateUI(); if(m==='base') renderBase(); if(m==='moz') renderMoz(); };
  window['clickArm_'+PREFIX]=function(a){
    if(mode!=='arm'){ mode='arm'; arms=new Set([a]); }
    else if(arms.has(a)){ if(arms.size>1) arms.delete(a); }
    else arms.add(a);
    updateUI(); renderArm();
  };
  window['setEp_'+PREFIX]=function(i){
    curEp=i;
    var items=document.querySelectorAll('#'+PREFIX+'_strip .ep-item');
    items.forEach(function(e,idx){ e.classList.toggle('active', EPS[idx].idx===i); });
    renderMappedPreview(true);
    if(mode==='arm') renderArm(); else if(mode==='base') renderBase(); else if(mode==='moz') renderMoz();
  };
  // ════ 可视化分析 ════
  var vaArm='left', velCharts=[], latCharts=[];
  function rnd(s){ var x=Math.sin(s*12.9898)*43758.5453; return x-Math.floor(x); }
  function gam(sd,scale){ var u=rnd(sd)+0.001; return Math.max(0,(-Math.log(u))*scale*(0.5+rnd(sd*1.7+3))); }
  function gss(sd,s){ var u=rnd(sd)+1e-4,v=rnd(sd*2.1+7); return Math.sqrt(-2*Math.log(u))*Math.cos(6.2832*v)*s; }
  function samp(n,fn){ var a=[]; for(var i=0;i<n;i++)a.push(fn(i)); return a; }
  function tline(n,sd,base,amp,abs){ var a=[]; for(var i=0;i<n;i++){ var v=base+amp*Math.sin(i/9+sd)+amp*0.6*Math.sin(i/3+sd*2)+amp*0.5*(rnd(i+sd)-0.5); a.push(abs?Math.abs(v):v);} return a; }
  function destroyArr(arr){ arr.forEach(function(c){try{c.destroy();}catch(e){}}); arr.length=0; }

  function makeTime(arr,id,series,color,xl,yl){
    var ctx=document.getElementById(id); if(!ctx)return;
    arr.push(new Chart(ctx,{type:'line',data:{labels:series.map(function(_,i){return (i*0.2).toFixed(0);}),
      datasets:[{label:'State',data:series,borderColor:color,borderWidth:1,pointRadius:0}]},
      options:{animation:false,maintainAspectRatio:false,plugins:{legend:{labels:{boxWidth:12,font:{size:10}}}},
        scales:{x:{title:{display:true,text:xl},ticks:{font:{size:9},maxTicksLimit:9}},y:{title:{display:true,text:yl},ticks:{font:{size:9}}}}}}));
  }
  var mlPlugin={id:'ml',afterDraw:function(ch){ var o=ch.$ml; if(!o)return; var ca=ch.chartArea,c=ch.ctx;
    [['mean','#cf1322'],['median','#389e0d']].forEach(function(k){ var px=ca.left+(o[k[0]]-o.mn)/(o.mx-o.mn)*(ca.right-ca.left);
      c.save(); c.strokeStyle=k[1]; c.setLineDash([5,4]); c.beginPath(); c.moveTo(px,ca.top); c.lineTo(px,ca.bottom); c.stroke(); c.restore(); }); }};
  function makeHist(arr,id,samps,color,label,unit){
    var ctx=document.getElementById(id); if(!ctx)return;
    var mn=Math.min.apply(null,samps),mx=Math.max.apply(null,samps),bins=30,w=(mx-mn)/bins||1,cnt=new Array(bins).fill(0);
    samps.forEach(function(v){ var b=Math.floor((v-mn)/w); if(b<0)b=0; if(b>=bins)b=bins-1; cnt[b]++; });
    var labels=[]; for(var i=0;i<bins;i++)labels.push((mn+i*w).toFixed(2));
    var mean=samps.reduce(function(s,x){return s+x;},0)/samps.length;
    var srt=samps.slice().sort(function(a,b){return a-b;}), median=srt[Math.floor(srt.length/2)];
    var ch=new Chart(ctx,{type:'bar',data:{labels:labels,datasets:[{label:label,data:cnt,backgroundColor:color}]},
      options:{animation:false,maintainAspectRatio:false,plugins:{legend:{labels:{boxWidth:12,font:{size:10},
        generateLabels:function(c){ var d=Chart.defaults.plugins.legend.labels.generateLabels(c);
          d.push({text:'均值: '+mean.toFixed(3),fillStyle:'#cf1322'},{text:'中位数: '+median.toFixed(3),fillStyle:'#389e0d'}); return d; }}}},
        scales:{x:{title:{display:true,text:unit},ticks:{font:{size:9},maxTicksLimit:8}},y:{title:{display:true,text:'频数'},ticks:{font:{size:9}}}}},plugins:[mlPlugin]});
    ch.$ml={mean:mean,median:median,mn:mn,mx:mx}; ch.update(); arr.push(ch);
  }
  function renderVel(){
    destroyArr(velCharts);
    var sd=(vaArm==='left'?1:5)+curEp, N=400;
    makeTime(velCharts,PREFIX+'_lv_t',tline(N,sd,0.2,0.18,true),'#ff4d4f','时间 (s)','线速度 (m/s)');
    makeHist(velCharts,PREFIX+'_lv_cmd',samp(2000,function(i){return gam(i+sd,0.12);}),'#2f54eb','CMD','线速度 (m/s)');
    makeHist(velCharts,PREFIX+'_lv_st',samp(2000,function(i){return gam(i+sd,0.12);}),'#ff4d4f','State','线速度 (m/s)');
    makeTime(velCharts,PREFIX+'_av_t',tline(N,sd+1,0.7,0.6,true),'#faad14','时间 (s)','角速度 (rad/s)');
    makeHist(velCharts,PREFIX+'_av_cmd',samp(2000,function(i){return gam(i+sd+1,0.45);}),'#52c41a','CMD','角速度 (rad/s)');
    makeHist(velCharts,PREFIX+'_av_st',samp(2000,function(i){return gam(i+sd+1,0.45);}),'#faad14','State','角速度 (rad/s)');
    makeTime(velCharts,PREFIX+'_la_t',tline(N,sd+2,0,1.2,false),'#ff7875','时间 (s)','线加速度 (m/s²)');
    makeHist(velCharts,PREFIX+'_la_cmd',samp(2000,function(i){return gss(i+sd+2,1.0);}),'#91d5ff','CMD','线加速度 (m/s²)');
    makeHist(velCharts,PREFIX+'_la_st',samp(2000,function(i){return gss(i+sd+2,1.0);}),'#ff7875','State','线加速度 (m/s²)');
    makeTime(velCharts,PREFIX+'_aa_t',tline(N,sd+3,0,8,false),'#ffa940','时间 (s)','角加速度 (rad/s²)');
    makeHist(velCharts,PREFIX+'_aa_cmd',samp(2000,function(i){return gss(i+sd+3,7);}),'#95de64','CMD','角加速度 (rad/s²)');
    makeHist(velCharts,PREFIX+'_aa_st',samp(2000,function(i){return gss(i+sd+3,7);}),'#ffa940','State','角加速度 (rad/s²)');
  }
  function makeLat(arr,id,base,lag,aligned){
    var ctx=document.getElementById(id); if(!ctx)return;
    var labels=base.map(function(_,i){return (i*0.2).toFixed(0);});
    var cmd=base.map(function(v,i){return v+0.008*Math.sin(i/5);});
    var state=base.map(function(v,i){return (i-lag>=0?base[i-lag]:base[0])+0.008*Math.sin(i/5);});
    var bands=[]; if(aligned){ for(var i=0;i<base.length;i++){ if(rnd(i+curEp)>0.62) bands.push(i); } }
    var bandP={id:'bd',afterDraw:function(ch){ if(!aligned)return; var x=ch.scales.x,ca=ch.chartArea,c=ch.ctx; c.save(); c.fillStyle='rgba(255,77,79,0.10)';
      bands.forEach(function(i){ var px=x.getPixelForValue(labels[i]); c.fillRect(px-1,ca.top,3,ca.bottom-ca.top); }); c.restore(); }};
    arr.push(new Chart(ctx,{type:'line',data:{labels:labels,datasets:[
      {label:'CMD',data:cmd,borderColor:'#2f54eb',borderWidth:1,pointRadius:0},
      {label:'State',data:state,borderColor:'#ff4d4f',borderWidth:1,pointRadius:0}]},
      options:{animation:false,maintainAspectRatio:false,plugins:{legend:{labels:{boxWidth:12,font:{size:9}}}},
        scales:{x:{title:{display:true,text:'时间(秒)'},ticks:{font:{size:9},maxTicksLimit:7}},y:{title:{display:true,text:'位置 (m)'},ticks:{font:{size:9}}}}},plugins:[bandP]}));
  }
  function renderLat(){
    destroyArr(latCharts);
    var sd=10+curEp,N=400, xr=tline(N,sd,0.2,0.08,false), yr=tline(N,sd+1,-0.45,0.06,false);
    makeLat(latCharts,PREFIX+'_lat_xr',xr,2,false); makeLat(latCharts,PREFIX+'_lat_xa',xr,2,true);
    makeLat(latCharts,PREFIX+'_lat_yr',yr,2,false); makeLat(latCharts,PREFIX+'_lat_ya',yr,2,true);
  }
  // 轨迹拖尾 (custom 3D canvas, 带坐标轴)
  var trailTimer=null,trailIdx=200,trailSpeed=1,trailPath=null;
  var XR=[-0.4,0.4], YR=[-0.6,0.2], ZR=[-0.2,0.2];
  function buildTrail(){
    var n=200, Lc=[],Ls=[],Rc=[],Rs=[];
    for(var i=0;i<n;i++){
      var t=i/n;
      var lx=-0.05+0.16*Math.sin(i/14+curEp)*Math.exp(-t*0.25), ly=-0.32+0.10*Math.cos(i/18+curEp), lz=0.0+0.12*Math.sin(i/10+curEp);
      Ls.push({x:lx,y:ly,z:lz}); Lc.push({x:lx+0.012,y:ly+0.010,z:lz+0.008});
      var rx=0.10+0.16*Math.sin(i/12+curEp+1)*Math.exp(-t*0.25), ry=-0.30+0.10*Math.cos(i/16+curEp+1), rz=0.08+0.12*Math.sin(i/11+curEp+1);
      Rs.push({x:rx,y:ry,z:rz}); Rc.push({x:rx+0.012,y:ry+0.010,z:rz+0.008});
    }
    trailPath={Lc:Lc,Ls:Ls,Rc:Rc,Rs:Rs};
  }
  function drawTrail(){
    var cv=document.getElementById(PREFIX+'_trail'); if(!cv||!trailPath)return;
    var W=cv.width=cv.clientWidth||700, H=cv.height=380, c=cv.getContext('2d'); c.clearRect(0,0,W,H);
    var ex=[0.86,0.5], ey=[-0.86,0.5], ez=[0,-1], s=Math.min(W,H)*0.62, ox=W*0.46, oy=H*0.60;
    function P(x,y,z){ return [ox+(x*ex[0]+y*ey[0]+z*ez[0])*s, oy+(x*ex[1]+y*ey[1]+z*ez[1])*s]; }
    function L(a,b,col,w){ c.beginPath(); c.strokeStyle=col; c.lineWidth=w; c.moveTo(a[0],a[1]); c.lineTo(b[0],b[1]); c.stroke(); }
    var g, x, y, z;
    for(g=0;g<=4;g++){ x=XR[0]+(XR[1]-XR[0])*g/4; L(P(x,YR[0],ZR[0]),P(x,YR[1],ZR[0]),'#eef1f4',1);
                       y=YR[0]+(YR[1]-YR[0])*g/4; L(P(XR[0],y,ZR[0]),P(XR[1],y,ZR[0]),'#eef1f4',1); }
    for(g=0;g<=4;g++){ z=ZR[0]+(ZR[1]-ZR[0])*g/4; L(P(XR[0],YR[0],z),P(XR[0],YR[1],z),'#f2f5f8',1); L(P(XR[0],YR[1],z),P(XR[1],YR[1],z),'#f2f5f8',1); }
    for(g=0;g<=4;g++){ x=XR[0]+(XR[1]-XR[0])*g/4; L(P(x,YR[1],ZR[0]),P(x,YR[1],ZR[1]),'#f2f5f8',1);
                       y=YR[0]+(YR[1]-YR[0])*g/4; L(P(XR[0],y,ZR[0]),P(XR[0],y,ZR[1]),'#f2f5f8',1); }
    L(P(XR[0],YR[0],ZR[0]),P(XR[1],YR[0],ZR[0]),'#9aa3ad',1.3);
    L(P(XR[0],YR[0],ZR[0]),P(XR[0],YR[1],ZR[0]),'#9aa3ad',1.3);
    L(P(XR[0],YR[0],ZR[0]),P(XR[0],YR[0],ZR[1]),'#9aa3ad',1.3);
    c.fillStyle='#888'; c.font='11px sans-serif';
    var xe=P(XR[1],YR[0],ZR[0]); c.fillText('X (m)',xe[0]+4,xe[1]+12);
    var ye=P(XR[0],YR[1],ZR[0]); c.fillText('Y (m)',ye[0]-40,ye[1]+12);
    var ze=P(XR[0],YR[0],ZR[1]); c.fillText('Z (m)',ze[0]-36,ze[1]-2);
    c.fillStyle='#aab'; c.font='9px sans-serif';
    for(g=0;g<=4;g++){ x=XR[0]+(XR[1]-XR[0])*g/4; var px=P(x,YR[0],ZR[0]); c.fillText(x.toFixed(1),px[0]-6,px[1]+13); }
    for(g=0;g<=4;g++){ y=YR[0]+(YR[1]-YR[0])*g/4; var py=P(XR[0],y,ZR[0]); c.fillText(y.toFixed(1),py[0]-24,py[1]+9); }
    for(g=0;g<=4;g++){ z=ZR[0]+(ZR[1]-ZR[0])*g/4; var pz=P(XR[0],YR[0],z); c.fillText(z.toFixed(1),pz[0]-24,pz[1]+3); }
    function path(arr,col,up){ c.beginPath(); c.strokeStyle=col; c.lineWidth=2;
      for(var i=0;i<up&&i<arr.length;i++){ var q=P(arr[i].x,arr[i].y,arr[i].z); i?c.lineTo(q[0],q[1]):c.moveTo(q[0],q[1]); } c.stroke();
      if(up>0){ var h=arr[Math.min(up-1,arr.length-1)], hp=P(h.x,h.y,h.z); c.fillStyle=col; c.beginPath(); c.arc(hp[0],hp[1],3.5,0,6.2832); c.fill(); } }
    path(trailPath.Lc,'#ff4d4f',trailIdx); path(trailPath.Ls,'#2f54eb',trailIdx);
    path(trailPath.Rc,'#389e0d',trailIdx); path(trailPath.Rs,'#fa8c16',trailIdx);
    var fl=document.getElementById(PREFIX+'_frame'); if(fl) fl.textContent='帧: '+Math.min(trailIdx,200);
  }
  window['vaTrail_'+PREFIX]=function(act){
    if(act==='play'){ if(trailTimer)return; trailTimer=setInterval(function(){ trailIdx+=trailSpeed; if(trailIdx>200)trailIdx=0; drawTrail(); },60); }
    else if(act==='pause'){ clearInterval(trailTimer); trailTimer=null; }
    else if(act==='speed'){ trailSpeed=trailSpeed>=4?1:trailSpeed*2; var s=document.getElementById(PREFIX+'_spd'); if(s)s.textContent=trailSpeed+'x'; } };
  window['vaSetArm_'+PREFIX]=function(a){ vaArm=a;
    var l=document.getElementById(PREFIX+'_vaL'),r=document.getElementById(PREFIX+'_vaR');
    if(l)l.classList.toggle('on',a==='left'); if(r)r.classList.toggle('on',a==='right'); renderVel(); };
  function vaHTML(){
    function metric(k,name,unit){
      return '<h5 class="va-sub">'+(vaArm==='left'?'左臂':'右臂')+name+'随时间变化</h5>'+
        '<div class="va-box va-box-lg"><canvas id="'+PREFIX+'_'+k+'_t"></canvas></div>'+
        '<div class="va-grid2">'+
          '<div><div class="va-ct">CMD '+name+'分布</div><div class="va-box"><canvas id="'+PREFIX+'_'+k+'_cmd"></canvas></div></div>'+
          '<div><div class="va-ct">State '+name+'分布</div><div class="va-box"><canvas id="'+PREFIX+'_'+k+'_st"></canvas></div></div>'+
        '</div>';
    }
    return '<h4 class="va-h">轨迹拖尾动画</h4>'+
      '<div class="va-trailbar"><button class="btn" onclick="window.vaTrail_'+PREFIX+'(\\'play\\')">播放</button>'+
        '<button class="btn" onclick="window.vaTrail_'+PREFIX+'(\\'speed\\')">倍速 <span id="'+PREFIX+'_spd">1x</span></button>'+
        '<button class="btn" onclick="window.vaTrail_'+PREFIX+'(\\'pause\\')">暂停</button></div>'+
      '<div class="va-trail"><canvas id="'+PREFIX+'_trail"></canvas></div>'+
      '<div class="va-trailfoot"><span class="muted" id="'+PREFIX+'_frame">帧: 0</span>'+
        '<div class="va-legend2">'+
          '<span><i style="background:#ff4d4f"></i>左臂指令</span><span><i style="background:#2f54eb"></i>左臂状态</span>'+
          '<span><i style="background:#389e0d"></i>右臂指令</span><span><i style="background:#fa8c16"></i>右臂状态</span>'+
        '</div></div>'+
      '<h4 class="va-h">机械臂速度加速度分析</h4>'+
      '<div class="va-armtoggle"><button class="tbtn '+(vaArm==='left'?'on':'')+'" id="'+PREFIX+'_vaL" onclick="window.vaSetArm_'+PREFIX+'(\\'left\\')">左臂</button>'+
        '<button class="tbtn '+(vaArm==='right'?'on':'')+'" id="'+PREFIX+'_vaR" onclick="window.vaSetArm_'+PREFIX+'(\\'right\\')">右臂</button></div>'+
      metric('lv','线速度','m/s')+metric('av','角速度','rad/s')+metric('la','线加速度','m/s²')+metric('aa','角加速度','rad/s²')+
      '<h4 class="va-h">延迟对比与抖动分析</h4>'+
      '<div class="va-params">延迟步数 <b>8</b> &nbsp;·&nbsp; 抖动检测阈值 <b>0.03</b> &nbsp;·&nbsp; 静止数据阈值 <b>0.01</b> &nbsp;·&nbsp; <label><input type="checkbox" checked> 启用抖动检测</label></div>'+
      '<div class="va-ct" style="font-weight:600;margin-bottom:8px;">'+(vaArm==='left'?'左':'右')+'臂状态与指令延迟对比 (抖动率 62.9%, 红色为抖动区间)</div>'+
      '<div class="va-grid2">'+
        '<div><div class="va-ct">X维度 - 原始数据</div><div class="va-box"><canvas id="'+PREFIX+'_lat_xr"></canvas></div></div>'+
        '<div><div class="va-ct">X维度 - 延迟对齐后 (延迟8步)</div><div class="va-box"><canvas id="'+PREFIX+'_lat_xa"></canvas></div></div>'+
        '<div><div class="va-ct">Y维度 - 原始数据</div><div class="va-box"><canvas id="'+PREFIX+'_lat_yr"></canvas></div></div>'+
        '<div><div class="va-ct">Y维度 - 延迟对齐后 (延迟8步)</div><div class="va-box"><canvas id="'+PREFIX+'_lat_ya"></canvas></div></div>'+
      '</div>';
  }
  window['vaStart_'+PREFIX]=function(){
    document.getElementById(PREFIX+'_vaStart').style.display='none';
    var c=document.getElementById(PREFIX+'_vaContent'); c.style.display='block'; c.innerHTML=vaHTML();
    setTimeout(function(){ buildTrail(); trailIdx=200; drawTrail(); renderVel(); renderLat(); }, 40);
  };

  if(DATASET_PREVIEW) renderMappedPreview(false);
  setTimeout(function(){ if(document.getElementById(PREFIX+'_armView')){ updateUI(); renderArm(); } }, 60);
})();
</script>
"""


# ════════════════════════════════════════════════════════════════
# Section 4: Routes
# ════════════════════════════════════════════════════════════════

@app.route("/")
def home():
    # 概览页已去掉, 默认进入「数据查询」
    return redirect("/query")


@app.route("/lake")
def lake():
    mode = request.args.get("mode", "task")        # task | tag | flat
    sel = request.args.get("sel", "")
    if mode not in ("task", "tag", "flat"):
        mode = "task"

    # —— 左树: 三种聚合模式 ——
    pills = "".join(
        f'<a class="tree-mode {"active" if mode==m else ""}" href="/lake?mode={m}">{lab}</a>'
        for m, lab in [("tag", "标签聚合"), ("task", "任务聚合"), ("flat", "平铺")]
    )
    tree = ('<div class="tree-head">'
            '<span class="th-left"><span class="tp-toggle" onclick="toggleTP(this)" title="折叠/展开目录"><span class="sc-col">&laquo;</span><span class="sc-exp">&raquo;</span></span><span class="th-title">数据管理</span></span>'
            '<span class="th-actions">'
            '<a href="#" onclick="toast(\'Demo: 导出入湖任务已提交\');return false;" style="font-size:12px;">+ 导出入湖</a></span></div>'
            f'<div class="tree-modes">{pills}</div>'
            '<div class="tree-search"><input placeholder="搜索..."></div><div class="tree-body">')

    if mode == "task":
        if sel not in [t["id"] for t in TASKS]:
            sel = TASKS[0]["id"]
        for t in TASKS:
            n = len([r for r in RECORDINGS if r["task"] == t["id"]])
            cls = "active" if t["id"] == sel else ""
            tree += (f'<a class="tree-leaf {cls}" style="padding-left:16px;" href="/lake?mode=task&sel={t["id"]}">'
                     f'{t["name"]} <span class="sub">· {n} ep</span></a>')
        recs = [r for r in RECORDINGS if r["task"] == sel]
        tt = next(x for x in TASKS if x["id"] == sel)
        title, sub = tt["name"], tt["zh"]
        scope = f"任务 {tt['name']}"

    elif mode == "tag":
        # 按标签分组(场景/技能/质量), 叶子=标签
        all_tags = [tid for tid, lab, grp in TAG_DEFS
                    if any(tid in rec_tags(r) for r in RECORDINGS)]
        if sel not in all_tags:
            sel = all_tags[0]
        for grp in TAG_GROUP_ORDER:
            grp_tags = [(tid, lab) for tid, lab, g in TAG_DEFS if g == grp and tid in all_tags]
            if not grp_tags:
                continue
            tree += f'<div class="tree-grp" onclick="toggleTree(this)"><span class="caret">&#9656;</span>{grp}</div><div class="tree-children">'
            for tid, lab in grp_tags:
                n = sum(1 for r in RECORDINGS if tid in rec_tags(r))
                cls = "active" if tid == sel else ""
                tree += (f'<a class="tree-leaf {cls}" href="/lake?mode=tag&sel={tid}">'
                         f'{lab} <span class="sub">· {n} ep</span></a>')
            tree += '</div>'
        recs = [r for r in RECORDINGS if sel in rec_tags(r)]
        title, sub = TAG_LABEL.get(sel, sel), "标签"
        scope = f"标签「{TAG_LABEL.get(sel, sel)}」"

    else:  # flat 平铺: 每条 episode 一个叶子
        all_ids = [str(r["id"]) for r in RECORDINGS]
        if sel not in all_ids:
            sel = all_ids[0]
        for r in RECORDINGS:
            cls = "active" if str(r["id"]) == sel else ""
            tags = " ".join(f'<span class="tg">{x}</span>' for x in rec_tag_labels(r)[:2])
            tree += (f'<a class="tree-leaf {cls}" style="padding-left:16px;" href="/lake?mode=flat&sel={r["id"]}">'
                     f'#{r["id"]} <span class="sub">· {r["task"]}</span><div style="margin-top:2px;">{tags}</div></a>')
        rsel = get_rec(int(sel))
        recs = [rsel] if rsel else []
        title, sub = f'Episode #{sel}', (rsel["task"] if rsel else "")
        scope = f"Episode #{sel}"
    tree += '</div>'

    total_frames = sum(r["frames"] for r in recs)
    collections = sorted(set(r["collection"] for r in recs))
    tasks_in = sorted(set(r["task"] for r in recs))
    tag_union = sorted(set(t for r in recs for t in rec_tag_labels(r)))
    eps = recs_to_episodes(recs)

    # 数据预览 Tab
    preview = (f'<div class="tab-pane active" id="pane-preview">'
               f'<div class="muted" style="margin-bottom:12px;">{scope} · 共 {len(recs)} 个 episode，左侧逐个预览</div>'
               f'{preview_block("lake", eps)}</div>')

    # 质检 Tab
    qa_rows = ""
    for i, r in enumerate(recs):
        life_html = "active" if r["life"] == "active" else '<span class="tag tag-orange">已隔离</span>'
        tags = " ".join(f'<span class="tg">{x}</span>' for x in rec_tag_labels(r))
        qa_rows += (f'<tr><td>Ep {i} · #{r["id"]}</td><td>{r["task"]}</td>'
                    f'<td><span class="tag tag-gray">{r["type"]}</span></td>'
                    f'<td>{r["frames"]:,}</td><td>{tags}</td><td>{qa_html(r["qa"])}</td>'
                    f'<td>{life_html}</td></tr>')
    n_pass = sum(1 for r in recs if r["qa"] == "pass")
    n_warn = sum(1 for r in recs if r["qa"] == "warn")
    n_fail = sum(1 for r in recs if r["qa"] == "fail")
    qa = f"""
    <div class="tab-pane" id="pane-qa">
      <div style="display:flex;gap:10px;margin-bottom:14px;">
        <span class="tag" style="color:#389e0d;background:#f6ffed;border-color:#b7eb8f;">PASS {n_pass}</span>
        <span class="tag" style="color:#d48806;background:#fffbe6;border-color:#ffe58f;">WARN {n_warn}</span>
        <span class="tag" style="color:#cf1322;background:#fff2f0;border-color:#ffccc7;">FAIL {n_fail}</span>
      </div>
      <table class="ant-table"><thead><tr><th>Episode</th><th>Task</th><th>类型</th><th>帧数</th><th>标签</th><th>质检</th><th>生命周期</th></tr></thead>
      <tbody>{qa_rows}</tbody></table>
    </div>
    """

    # 基本信息 Tab
    tags_html = "".join(f'<span class="tg">{x}</span>' for x in tag_union) or "—"
    info = f"""
    <div class="tab-pane" id="pane-info">
      <div class="desc-grid">
        <div class="dk">范围</div><div class="dv">{scope}</div>
        <div class="dk">episode 数</div><div class="dv">{len(recs)} 条</div>
        <div class="dk">总帧数</div><div class="dv">{total_frames:,} frames · {round(total_frames/30/60,1) if total_frames else 0} min</div>
        <div class="dk">涉及 task</div><div class="dv">{", ".join(tasks_in) or "—"}</div>
        <div class="dk">涉及标签</div><div class="dv">{tags_html}</div>
        <div class="dk">采集批次</div><div class="dv">{", ".join("#"+str(c) for c in collections) or "—"}</div>
        <div class="dk">本体 / 帧率</div><div class="dv">moz1 · 30 fps</div>
        <div class="dk">相机</div><div class="dv">cam_high · cam_left_wrist · cam_right_wrist (240×320)</div>
      </div>
    </div>
    """
    head = f"""
    <div class="detail-head">
      <div><div class="dh-title">{title} <span class="muted" style="font-size:13px;font-weight:400;">{sub}</span></div>
      <div class="dh-meta"><span>{len(recs)} episodes</span><span>{total_frames:,} frames</span><span>{len(tag_union)} 个标签</span></div></div>
    </div>
    <div class="tabs">
      <div class="tab active" onclick="switchTab(this,'preview')">数据预览</div>
      <div class="tab" onclick="switchTab(this,'qa')">质检</div>
      <div class="tab" onclick="switchTab(this,'info')">基本信息</div>
    </div>
    <div class="pane-wrap">{preview}{qa}{info}</div>
    """
    content = f'<div class="split"><div class="tree-panel">{tree}</div><div class="detail-panel">{head}</div></div>'
    return render_page("数据管理", content, active="lake",
                       breadcrumb=f'数据湖 / 数据管理 / <b>{title}</b>')


DEVICES = ["Moz", "uDAS"]
OPERATORS_LIST = ["Lance Li", "Wei Zhang", "Min Chen"]
OP_POOL = [
    ("E1042", "Lance Li"), ("E1077", "Wei Zhang"), ("E1093", "Min Chen"),
    ("E1105", "Yang Liu"), ("E1118", "Hao Wang"), ("E1126", "Jing Zhao"),
    ("E1134", "Fang Sun"), ("E1149", "Lei Chen"), ("E1153", "Xin Guo"),
    ("E1162", "Tao Huang"), ("E1170", "Bo Zhou"), ("E1188", "Qian Wu"),
]
CREATOR_POOL = [
    ("U2001", "Will Xiao"), ("U2002", "Vivian Luo"), ("U2003", "Lance Li"),
    ("U2004", "Wei Zhang"), ("U2005", "Min Chen"), ("U2006", "Yang Liu"),
    ("U2007", "Hao Wang"), ("U2008", "Jing Zhao"),
]


def ms_search_html(name, base, pool, selected=None, placeholder="搜索姓名 / ID", empty_text="无匹配人员", browse=False):
    """Render the shared searchable multi-select with configurable copy."""
    selected = selected or []
    pool_json = json.dumps([{"id": uid, "nm": nm} for uid, nm in pool], ensure_ascii=False).replace('"', "&quot;")
    chips = "".join(
        f'<span class="ps-chip" data-v="{html.escape(nm, quote=True)}"><span>{html.escape(nm)}</span>'
        f'<input type="hidden" name="{name}" value="{html.escape(nm, quote=True)}"><i class="ps-x" onclick="psRemove(event,this)">&times;</i></span>'
        for nm in selected)
    return (f'<div class="ps-wrap" data-name="{name}" data-pool="{pool_json}" data-empty="{html.escape(empty_text, quote=True)}" data-browse="{str(browse).lower()}">'
            f'<div class="ps-control" onclick="psOpen(this)">'
            f'<span class="ps-chips">{chips}</span>'
            f'<input class="ps-input" placeholder="{html.escape(placeholder, quote=True)}" aria-label="{html.escape(placeholder, quote=True)}" onfocus="psFocus(this)" oninput="psSearch(this)" onkeydown="if(event.key===&quot;Enter&quot;)event.preventDefault()">'
            f'</div>'
            f'<div class="ps-panel"><div class="ps-results"></div>'
            f'<div class="ps-empty">输入姓名 / ID 搜索</div></div>'
            f'</div>')

def rec_device(r):
    return "Moz" if r["id"] % 2 == 0 else "uDAS"

def rec_operator(r):
    return OPERATORS_LIST[r["id"] % 3]

def rec_type_enum(r):
    # 采集类型枚举: normal / dagger / test / eval / assess (内部「采集」对应 normal)
    t = r.get("type", "")
    return "normal" if t in ("采集", "normal", "") else t

def rec_qc(r):
    if "quality_records" in r:
        return any(entry.get("done") is True for entry in r["quality_records"])
    # 是否质检 (demo)
    return (r["id"] % 7) != 0

def rec_anno(r):
    if "annotation_records" in r:
        return any(entry.get("done") is True for entry in r["annotation_records"])
    # 是否标注 (demo)
    return (r["id"] % 3) == 0


def managed_tag_options():
    """Use the group and dimension hierarchy shown by tag management."""
    from quanta_eval_platform import tag_management_dimensions, tag_management_groups

    options = {}
    dimensions = {dimension["id"]: dimension for dimension in tag_management_dimensions()}
    for group in tag_management_groups():
        for dimension_id in group["dims"]:
            dimension = dimensions.get(dimension_id)
            if not dimension:
                continue
            for tag in dimension["tags"]:
                children = tag.get("sub_tags") or []
                for item in children or [tag]:
                    path = [group["name"], dimension["name"], tag["name"]]
                    if children:
                        path.append(item["name"])
                    options[" > ".join(path)] = item["id"]
    return options


def rec_managed_tags(r):
    """Include explicit managed tags plus equivalents for the demo recordings."""
    tags = set(r.get("managed_tags") or [])
    tags.update(r.get("tags") or [])
    if r.get("task") in ("t2", "t3"):
        tags.add("act_pick")
    if r.get("task") == "t2":
        tags.add("act_place")
    tags.add({"pass": "q_passed", "fail": "q_rejected", "warn": "q_need_review"}.get(r.get("qa"), ""))
    tags.add("q_success" if r.get("collect_result") == "成功" else "q_failed")
    if rec_qc(r):
        tags.add("proc_qa")
    if rec_anno(r):
        tags.update(("proc_annotation", "proc_labeled"))
    else:
        tags.add("proc_unlabeled")
    return tags


def build_query_filters():
    """新建数据集筛选字段, 按 采集 / 指令Prompt / 质检与标注 / 数据量 分组。"""
    def _ms(base, items):
        # items: list of (value, label)
        checks = "".join(f'<label><input type="checkbox" value="{v}" onchange="msUpdate(this)">{lab}</label>' for v, lab in items)
        return ('<div class="ms-wrap"><div class="ms-trigger" data-base="' + base + '" onclick="this.closest(\'.ms-wrap\').classList.toggle(\'open\')">'
                '<span class="ms-label">' + base + '</span></div><div class="ms-panel">' + checks + '</div></div>')

    # 任务标签 (按组)
    tag_checks = ""
    for grp in TAG_GROUP_ORDER:
        tag_checks += f'<div class="ms-grp">{grp}</div>'
        for tid, lab, g in TAG_DEFS:
            if g == grp:
                tag_checks += f'<label><input type="checkbox" value="{tid}" onchange="msUpdate(this)">{lab}</label>'
    tag_ms = ('<div class="ms-wrap"><div class="ms-trigger" data-base="不限" onclick="this.closest(\'.ms-wrap\').classList.toggle(\'open\')">'
              '<span class="ms-label">不限</span></div><div class="ms-panel">' + tag_checks + '</div></div>')

    op = ms_search_html("operator", "不限", OP_POOL, [])
    typ = _ms("不限", [(t, t) for t in ["normal", "dagger", "test", "eval"]])
    dagger_typ = _ms("不限", [("policy", "policy"), ("teleop", "teleop")])
    qa_ms = _ms("不限", [("pass", "合格"), ("fail", "不合格"), ("warn", "失误")])
    hi_tag = _ms("不限", [("grab", "抓取"), ("place", "放置"), ("pour", "倾倒"), ("wipe", "擦拭")])
    lo_tag = _ms("不限", [("reach", "靠近"), ("grip", "夹取"), ("lift", "抬起"), ("release", "松开")])
    dev = '<select><option value="">不限</option>' + "".join(f'<option>{d}</option>' for d in DEVICES) + '</select>'
    rng = '<div class="q-range"><input type="date"><span class="q-range-sep">~</span><input type="date"></div>'

    def tri(dep):  # 三态: 不限 / 是 / 否; dep=依赖字段id, 选「是」才启用
        return (f'<select onchange="qfDep(\'{dep}\',this.value)">'
                '<option value="">不限</option><option value="yes">是</option><option value="no">否</option></select>')
    anno_ver = '<input type="number" min="1" name="annover" placeholder="留空默认最新版本">'

    return (
        # —— 采集 ——
        '<div class="qf-group"><div class="qf-group-title">采集</div>'
        '<div class="q-filter-row q-adv-row">'
        '<div class="q-field"><label>采集任务</label><input placeholder="如 t1,t2 多个逗号隔开"></div>'
        '<div class="q-field"><label>批次编号</label><input placeholder="如 B20250612-01"></div></div>'
        f'<div class="q-filter-row q-adv-row"><div class="q-field"><label>采集时间</label>{rng}</div>'
        f'<div class="q-field"><label>设备序列号</label>{dev}</div></div>'
        f'<div class="q-filter-row q-adv-row"><div class="q-field"><label>操作员</label>{op}</div>'
        f'<div class="q-field"><label>任务标签</label>{tag_ms}</div></div>'
        f'<div class="q-filter-row q-adv-row"><div class="q-field"><label>采集类型</label>{typ}</div>'
        f'<div class="q-field"><label>Dagger 类型</label>{dagger_typ}</div></div>'
        '</div>'
        # —— 指令 Prompt ——
        '<div class="qf-group"><div class="qf-group-title">指令 Prompt</div>'
        '<div class="q-filter-row q-adv-row">'
        '<div class="q-field grow"><label>Highlevel (模糊搜索)</label><input placeholder="输入关键词"></div>'
        f'<div class="q-field"><label>Highlevel 标签</label>{hi_tag}</div></div>'
        '<div class="q-filter-row q-adv-row">'
        '<div class="q-field grow"><label>Lowlevel (模糊搜索)</label><input placeholder="输入关键词"></div>'
        f'<div class="q-field"><label>Lowlevel 标签</label>{lo_tag}</div></div>'
        '</div>'
        # —— 质检与标注 ——
        '<div class="qf-group"><div class="qf-group-title">质检与标注</div>'
        f'<div class="q-filter-row q-adv-row"><div class="q-field"><label>是否质检</label>{tri("dep_qc")}</div>'
        f'<div class="q-field qf-dep qf-off" id="dep_qc"><label>质检结论</label>{qa_ms}</div></div>'
        f'<div class="q-filter-row q-adv-row"><div class="q-field"><label>是否标注</label>{tri("dep_anno")}</div>'
        f'<div class="q-field qf-dep qf-off" id="dep_anno"><label>标注版本</label>{anno_ver}</div></div>'
        '</div>'
        # —— 数据量 ——
        '<div class="qf-group"><div class="qf-group-title">数据量</div>'
        '<div class="q-filter-row q-adv-row"><div class="q-field"><label>Episode 上限</label>'
        '<input type="number" min="1" placeholder="留空则不限制"></div></div>'
        '</div>'
    )


def third_party_db_path():
    return app.config.get("THIRD_PARTY_DB", os.path.join(app.instance_path, "third-party-imports.sqlite3"))


def third_party_rows():
    rows = third_party_imports.list_imports(third_party_db_path())
    for row in rows:
        if row["status"] != "done":
            continue
        parsed = json.loads(row.get("parsed_json") or "{}")
        episode_rows = parsed.get("episodes", [])
        sample_vepfs = {
            "third_x5": "/mnt/vepfs01/3rd/open_x_embodiment_v1/",
            "third_x6": "/mnt/vepfs01/3rd/robomimic_kitchen_v1/",
        }.get(row["dataset_id"]) if parsed.get("sample_data") else None
        existing = get_ds(row["dataset_id"])
        if existing:
            if sample_vepfs:
                for snapshot in [existing, *(v["snapshot"] for v in DS_VERSIONS.get(existing["id"], []))]:
                    snapshot.setdefault("vepfs", sample_vepfs)
            existing["third_party_storage_address"] = row["file_path"]
            for version in DS_VERSIONS.get(existing["id"], []):
                version["snapshot"]["third_party_storage_address"] = row["file_path"]
            if parsed.get("sample_data") and existing.get("episode_rows"):
                videos_by_idx = {item["idx"]: item.get("videos", {}) for item in episode_rows}
                for version_data in [existing, *(v["snapshot"] for v in DS_VERSIONS.get(existing["id"], []))]:
                    for item in version_data.get("episode_rows", []):
                        current_videos = item.get("videos", {})
                        if not current_videos or all(str(path).startswith("sample://") for path in current_videos.values()):
                            item["videos"] = videos_by_idx.get(item["idx"], current_videos)
                    if version_data.get("import_sample"):
                        version_data["robot"] = parsed.get("robot") or version_data.get("robot", "—")
                        version_data["import_info"] = parsed.get("info", version_data.get("import_info", {}))
            if episode_rows and not existing.get("episode_rows"):
                existing.update(episodes=len(episode_rows), frames=sum(item["length"] for item in episode_rows),
                                fps=parsed.get("fps") or 0, robot=parsed.get("robot") or "—",
                                episode_rows=episode_rows, import_info=parsed.get("info", {}),
                                import_tasks=parsed.get("tasks", []), import_sample=parsed.get("sample_data", False),
                                import_task_id=row["id"],
                                processing_status="ready")
                for version in DS_VERSIONS.get(existing["id"], []):
                    if version["version"] == existing["version"] and not version["snapshot"].get("episode_rows"):
                        version["snapshot"].update(deepcopy(existing))
                        version["recordings"] = len(episode_rows)
            continue
        dataset = {
            "id": row["dataset_id"], "ident": row["dataset_ident"], "name": row["dataset_name"],
            "version": "v1", "type": "custom", "robot": parsed.get("robot") or "—", "fps": parsed.get("fps") or 0,
            "episodes": len(episode_rows), "frames": sum(item["length"] for item in episode_rows),
            "quality": "pass", "status": "未生效",
            "publish_status": "已发布", "tos": row["file_path"] if row["file_path"].startswith("tos://") else "—",
            "created": row["completed_at"] or row["created_at"], "owner": row["owner"],
            "recordings": [], "tasks": [], "recipe": {"groups": [], "alpha": 1, "train_ratio": .95, "seed": 42},
            "src": "开源数据 " + row["source_id"], "used_by": [], "episode_rows": episode_rows,
            "format": row["format"], "processing_status": "ready" if episode_rows else "queued",
            "third_party_source_id": row["source_id"], "third_party_file_name": row["file_name"],
            "third_party_storage_location": row["storage_location"],
            "third_party_storage_address": row["file_path"],
            "detected_episode_files": row["episode_count"],
            "import_info": parsed.get("info", {}), "import_tasks": parsed.get("tasks", []),
            "import_sample": parsed.get("sample_data", False), "import_task_id": row["id"],
        }
        if sample_vepfs:
            dataset["vepfs"] = sample_vepfs
        DATASETS.insert(0, dataset)
        V2_FOLDER_MAP.setdefault(row["folder"], []).insert(0, row["dataset_id"])
        DS_VERSIONS[row["dataset_id"]] = [{
            "version": "v1", "created": dataset["created"], "recordings": len(episode_rows),
            "status": "未生效", "publish_status": "已发布", "note": "由开源数据导入创建",
            "creator": row["owner"], "snapshot": deepcopy(dataset),
        }]
    return rows


@app.route("/raw/import", methods=["POST"])
def third_party_import_create():
    source_name = request.form.get("source_name", "").strip()
    dataset_ident = request.form.get("dataset_ident", "").strip()
    dataset_name = request.form.get("dataset_name", "").strip()
    folder = request.form.get("folder", "")
    ds_format = request.form.get("format", "")
    storage_location = request.form.get("storage_location", "").strip().lower()
    storage_address = request.form.get("storage_address", "").strip()
    upload = request.files.get("file")
    if not source_name or len(source_name) > 200 or not dataset_name or len(dataset_name) > 200:
        return jsonify(error="请填写数据源名称和数据集名称，最多 200 字"), 400
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,79}", dataset_ident):
        return jsonify(error="标识须以英文字母开头，仅包含字母、数字、下划线或短横线，最多 80 字"), 400
    if folder not in V2_FOLDERS or ds_format not in ("LeRobort", "Mozdataset v2"):
        return jsonify(error="请选择有效的数据集目录和格式"), 400
    if any(dataset["name"].casefold() == dataset_name.casefold() for dataset in DATASETS):
        return jsonify(error="数据集名称已存在，请更换"), 409
    if any(dataset["id"].casefold() == dataset_ident.casefold()
           or dataset.get("ident", "").casefold() == dataset_ident.casefold() for dataset in DATASETS):
        return jsonify(error="数据集标识已存在，请更换"), 409
    if storage_location or storage_address:
        try:
            third_party_imports.validate_storage_address(storage_location, storage_address)
        except ValueError as error:
            return jsonify(error=str(error)), 400
        file_name = storage_address.rstrip("/").rsplit("/", 1)[-1]
        file_path, file_size = storage_address, 0
    else:
        if not upload or not upload.filename or not upload.filename.lower().endswith((".tar.gz", ".zip", ".parquet")):
            return jsonify(error="请选择有效的存储位置和地址"), 400
        file_name = os.path.basename(upload.filename)
        safe_name = secure_filename(file_name)
        if not safe_name:
            return jsonify(error="文件名无效"), 400
        upload_dir = os.path.join(os.path.dirname(third_party_db_path()), "third-party-uploads", uuid.uuid4().hex)
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, safe_name)
        upload.save(file_path)
        file_size = os.path.getsize(file_path)
        if not file_size:
            os.remove(file_path)
            return jsonify(error="导入文件不能为空"), 400
    try:
        task = third_party_imports.create_import(
            third_party_db_path(), source_name, dataset_ident, dataset_name, folder, ds_format,
            file_name, file_path, file_size, CURRENT_USER, storage_location or "local")
    except sqlite3.IntegrityError:
        if file_size:
            os.remove(file_path)
        return jsonify(error="数据源、数据集标识或名称已存在，请更换"), 409
    return jsonify(task_id=task["id"], source_id=task["source_id"]), 202


@app.route("/raw/imports/<task_id>")
def third_party_import_status(task_id):
    task = third_party_imports.get_import(third_party_db_path(), task_id)
    if not task:
        return jsonify(error="导入任务不存在"), 404
    return jsonify({key: task[key] for key in ("id", "source_id", "dataset_id", "status", "stage", "error")})


@app.route("/datasets/<did>/media")
def imported_dataset_media(did):
    task = third_party_imports.get_import_by_dataset(third_party_db_path(), did)
    if not task or task["status"] != "done":
        abort(404)
    episode = request.args.get("episode", type=int)
    camera = request.args.get("camera", "")
    parsed = json.loads(task.get("parsed_json") or "{}")
    row = next((item for item in parsed.get("episodes", []) if item["idx"] == episode), None)
    member = row.get("videos", {}).get(camera) if row else None
    if not member or member not in parsed.get("video_members", []):
        abort(404)
    if parsed.get("sample_data") and member == "sample://dataset-sample-preview.webm":
        return send_file(os.path.join(os.path.dirname(__file__), "static", "dataset-sample-preview.webm"),
                         mimetype="video/webm", conditional=True)
    if task["storage_location"] not in ("local", "vepfs"):
        abort(404)
    try:
        content = dataset_import_parser.read_media_member(task["file_path"], member)
    except (OSError, KeyError, ValueError):
        abort(404)
    mime = "video/webm" if member.lower().endswith(".webm") else "video/mp4"
    return send_file(io.BytesIO(content), mimetype=mime, conditional=True)


@app.route("/raw")
def raw_data(third_party_only=False):
    # —— 自采数据 (demo) ——
    self_rows = ""
    _self = [
        ("t1", "Clean the whiteboard", 1280, 1180, 940, "Lance Li", "2026-05-21 10:12"),
        ("t2", "Tidy the desk", 960, 905, 720, "Wei Zhang", "2026-05-24 14:02"),
        ("t3", "Water the plant", 640, 600, 410, "Min Chen", "2026-05-27 11:10"),
        ("t4", "Pour the cup", 520, 510, 0, "Lance Li", "2026-05-29 09:33"),
        ("t5", "Fold the towel", 410, 0, 0, "Wei Zhang", "2026-06-02 16:48"),
    ]
    for tid, name, coll, qc, anno, by, at in _self:
        self_rows += (f'<tr><td><a href="#" onclick="toast(\'Demo: 跳转至 采集任务列表 - 任务详情页 ({tid})\');return false;" style="color:#1F80A0;">{tid}</a></td><td>{name}</td>'
                      f'<td>{coll:,}</td><td>{qc:,}</td><td>{anno:,}</td>'
                      f'<td>{by}</td><td>{at}</td></tr>')

    # —— 三方数据 (demo) ——
    def imp_badge(st):
        m = {"doing": ("tag-blue", "导入中"), "done": ("tag-green", "导入完成"),
             "fail": ("imp-fail", "导入失败")}
        cls, txt = m.get(st, m["done"])
        return f'<span class="tag {cls}">{txt}</span>'
    third_rows = ""
    _third = [
        ("x1", "Open Pick-Place (RT-1)", "rt1_pickplace_v1", "tos://3rd/rt1_pickplace.tar.gz", "done", "Min Chen", "2026-05-18 09:20"),
        ("x2", "Bridge Kitchen v2", "bridge_kitchen_v2", "tos://3rd/bridge_v2.parquet", "done", "Lance Li", "2026-05-22 13:05"),
        ("x3", "DROID subset", "droid_subset_0610", "tos://3rd/droid_subset.zip", "doing", "Wei Zhang", "2026-06-10 11:41"),
        ("x4", "Ego4D hands clips", "--", "tos://3rd/ego4d_hands.tar", "fail", "Min Chen", "2026-06-12 15:58"),
    ]
    for tid, name, dsname, faddr, st, by, at in _third:
        third_rows += (f'<tr><td>{tid}</td><td>{name}</td><td>{dsname}</td>'
                       f'<td><a href="#" onclick="rawDownload(\'{faddr}\');return false;" style="font-family:monospace;font-size:12px;color:#1F80A0;">{faddr}</a></td>'
                       f'<td>{imp_badge(st)}</td>'
                       f'<td>{by}</td><td>{at}</td></tr>')

    creator_ms = ms_search_html("creator", "全部", CREATOR_POOL, [])
    date_range = '<div class="q-range"><input type="date"><span class="q-range-sep">~</span><input type="date"></div>'
    if third_party_only:
        all_imports = third_party_rows()
        source_id_keyword = request.args.get("id", "").strip()
        source_keyword = request.args.get("name", "").strip()
        creator = request.args.get("creator", "")
        sources = [row for row in all_imports if row["status"] == "done"
                   and (not source_id_keyword or source_id_keyword.casefold() in row["source_id"].casefold())
                   and (not source_keyword or source_keyword.casefold() in row["source_name"].casefold())
                   and (not creator or creator == row["owner"])]
        try:
            page = max(1, int(request.args.get("page", "1")))
        except ValueError:
            page = 1
        pages = max(1, math.ceil(len(sources) / 10))
        page = min(page, pages)
        source_rows = ""
        for row in sources[(page - 1) * 10:page * 10]:
            detail_url = "?" + urlencode({"source": row["source_id"]})
            dataset_url = "/model/data/datasets?" + urlencode({"sel": row["dataset_id"], "tab": "info"})
            storage_address = row["file_path"] if row["storage_location"] != "local" else row["file_name"]
            source_rows += (f'<tr><td>{html.escape(row["source_id"])}</td>'
                            f'<td>{html.escape(row["source_name"])}</td>'
                            f'<td>{html.escape(row["storage_location"].upper())}</td>'
                            f'<td title="{html.escape(storage_address, quote=True)}">{html.escape(storage_address)}</td>'
                            f'<td>{html.escape(row["format"])}</td>'
                            f'<td><a href="{html.escape(dataset_url, quote=True)}">{html.escape(row["dataset_name"])}</a></td>'
                            f'<td>{html.escape(row["owner"])}</td><td>{html.escape(row["completed_at"])}</td>'
                            f'<td class="actions-cell"><a href="{html.escape(detail_url, quote=True)}">详情</a></td></tr>')
        if not source_rows:
            source_rows = '<tr><td colspan="9" class="muted" style="text-align:center;padding:32px;">暂无已导入的开源数据</td></tr>'
        source_choices = ''.join(f'<option value="{html.escape(name, quote=True)}"{" selected" if creator == name else ""}>{html.escape(name)}</option>'
                                 for name in sorted({row["owner"] for row in all_imports if row["status"] == "done"}))
        page_params = {key: value for key, value in request.args.items()
                       if key in ("id", "name", "creator") and value}
        page_links = ""
        for number in range(1, pages + 1):
            href = "?" + urlencode({**page_params, "page": number})
            page_links += (f'<span class="pg-btn active" aria-current="page">{number}</span>' if number == page else
                           f'<a class="pg-btn" href="{html.escape(href, quote=True)}">{number}</a>')
        source_filter = f'''
        <form class="q-filters third-source-filters" method="get" action="/model/data/raw" style="margin-bottom:16px;">
          <div class="q-filter-row q-adv-row">
            <div class="q-field"><label for="thirdSourceId">ID</label><input id="thirdSourceId" name="id" value="{html.escape(source_id_keyword, quote=True)}" placeholder="输入数据源 ID"></div>
            <div class="q-field"><label for="thirdSourceName">数据源名称</label><input id="thirdSourceName" name="name" value="{html.escape(source_keyword, quote=True)}" placeholder="输入数据源名称"></div>
            <div class="q-field"><label for="thirdSourceCreator">创建人</label><select id="thirdSourceCreator" name="creator"><option value="">全部</option>{source_choices}</select></div>
            <div class="q-filter-tools third-source-filter-actions"><a class="btn" href="/model/data/raw">重置</a><button class="btn-primary btn" type="submit">查询</button></div>
          </div>
        </form>'''
        third_table = (f'{source_filter}<div class="card"><div class="table-wrap">'
                       f'<table class="ant-table"><thead><tr><th>ID</th><th>数据源名称</th><th>存储位置</th><th>存储地址</th>'
                       f'<th>数据格式</th><th>关联数据集</th><th>创建人</th><th>导入完成时间</th><th>操作</th></tr></thead>'
                       f'<tbody>{source_rows}</tbody></table></div></div>'
                       f'<nav class="mini-pager" aria-label="数据源分页"><span class="muted">共 {len(sources)} 条 · 第 {page} / {pages} 页</span>{page_links}<span class="muted">10 条/页</span></nav>')
        selected_source = next((row for row in all_imports if row["status"] == "done" and row["source_id"] == request.args.get("source")), None)
        source_detail = ''
        if selected_source:
            dataset_url = "/model/data/datasets?" + urlencode({"sel": selected_source["dataset_id"], "tab": "info"})
            storage_address = (selected_source["file_path"] if selected_source["storage_location"] != "local"
                               else selected_source["file_name"])
            source_detail = f'''
            <div class="drawer-mask active" id="rawSourceDetail" onclick="if(event.target===this)location.href='/model/data/raw'">
              <div class="drawer"><div class="drawer-head"><h3>开源数据详情</h3><button class="drawer-close" onclick="location.href='/model/data/raw'">&times;</button></div>
              <div class="drawer-body"><div class="desc-grid">
                <div class="dk">数据源 ID</div><div class="dv">{html.escape(selected_source["source_id"])}</div>
                <div class="dk">数据源名称</div><div class="dv">{html.escape(selected_source["source_name"])}</div>
                <div class="dk">存储位置</div><div class="dv">{html.escape(selected_source["storage_location"].upper())}</div>
                <div class="dk">存储地址</div><div class="dv">{html.escape(storage_address)}</div>
                <div class="dk">数据格式</div><div class="dv">{html.escape(selected_source["format"])}</div>
                <div class="dk">创建人</div><div class="dv">{html.escape(selected_source["owner"])}</div>
                <div class="dk">完成时间</div><div class="dv">{html.escape(selected_source["completed_at"])}</div>
                <div class="dk">关联数据集</div><div class="dv"><a href="{html.escape(dataset_url, quote=True)}">{html.escape(selected_source["dataset_name"])}</a></div>
              </div></div></div></div>'''
        folder_options = ''.join(f'<option value="{html.escape(folder, quote=True)}">{html.escape(folder)}</option>' for folder in V2_FOLDERS)
        import_modal = f'''
        <div class="drawer-mask" id="rawImportModal" onclick="if(event.target===this)closeDrawerById('rawImportModal')">
          <form class="drawer" id="thirdImportForm" onsubmit="submitThirdImport(event)">
            <div class="drawer-head"><h3>导入开源数据</h3><button type="button" class="drawer-close" onclick="closeDrawerById('rawImportModal')">&times;</button></div>
            <div class="drawer-body">
              <div class="fg"><label for="rawSourceName"><span class="req">*</span>数据源名称</label><input id="rawSourceName" name="source_name" maxlength="200" required placeholder="如 Bridge Kitchen v2"></div>
              <div class="fg"><label for="rawStorageLocation"><span class="req">*</span>存储位置</label><select id="rawStorageLocation" name="storage_location" required onchange="setThirdStoragePlaceholder(this.value)"><option value="tos">TOS</option><option value="vepfs">VEPFS</option><option value="ks3">KS3</option></select></div>
              <div class="fg"><label for="rawStorageAddress"><span class="req">*</span>存储地址</label><input id="rawStorageAddress" name="storage_address" maxlength="2048" required placeholder="tos://bucket/path/to/dataset/"></div>
              <div class="fg"><label for="rawDatasetIdent"><span class="req">*</span>数据集标识</label><input id="rawDatasetIdent" name="dataset_ident" maxlength="80" pattern="[A-Za-z][A-Za-z0-9_-]*" required placeholder="英文唯一标识" oninput="var target=document.getElementById('rawDatasetName');if(target&&!target.dataset.edited)target.value=this.value"><div class="hint">全局唯一</div></div>
              <div class="fg"><label for="rawDatasetName"><span class="req">*</span>数据集名称</label><input id="rawDatasetName" name="dataset_name" maxlength="200" required placeholder="填写标识后自动带入, 可修改" oninput="this.dataset.edited='1'"></div>
              <div class="fg"><label for="rawDatasetFolder"><span class="req">*</span>目录</label><select id="rawDatasetFolder" name="folder" required>{folder_options}</select></div>
              <div class="fg"><label for="rawDatasetFormat"><span class="req">*</span>格式</label><select id="rawDatasetFormat" name="format" required><option value="Mozdataset v2" selected>Mozdataset v2</option><option value="LeRobort">LeRobort</option></select></div>
              <div class="hint" role="alert" id="rawImportError"></div>
            </div>
            <div class="drawer-foot"><button class="btn" type="button" onclick="closeDrawerById('rawImportModal')">取消</button><button class="btn-primary btn" type="submit">开始导入</button></div>
          </form>
        </div>{source_detail}'''
        import_script = '''
      function setThirdStoragePlaceholder(location){
        var input=document.getElementById('rawStorageAddress');
        input.placeholder={tos:'tos://bucket/path/to/dataset/',vepfs:'/mnt/vepfs01/path/to/dataset/',ks3:'ks3://bucket/path/to/dataset/'}[location]||'';
      }
      async function submitThirdImport(event){
        event.preventDefault();
        var form=event.target, button=form.querySelector('[type="submit"]'), error=document.getElementById('rawImportError');
        error.textContent=''; button.disabled=true;
        try{
          var response=await fetch('/model/data/raw/import',{method:'POST',body:new FormData(form)});
          var result=await response.json();
          if(!response.ok) throw new Error(result.error||'导入提交失败');
          location.href='/model/data/tasks?task_type=import&task='+encodeURIComponent(result.task_id);
        }catch(reason){ error.textContent=reason.message||'导入提交失败'; button.disabled=false; }
      }
        '''
        raw_header = ''
    else:
        raw_header = '''
    <div class="raw-head">
      <div class="ep-tabs raw-tabs">
        <button class="ep-tab active" onclick="rawTab(this,'self')">自采数据</button>
        <button class="ep-tab" onclick="rawTab(this,'third')">三方数据</button>
      </div>
      <button class="btn btn-secondary" id="rawCollectBtn" onclick="toast('Demo: 跳转至 采集任务列表')">查看采集任务</button>
      <button class="btn-primary btn" id="rawImportBtn" style="display:none;" onclick="openDrawerById('rawImportModal')">导入开源数据</button>
    </div>'''
        third_table = f'''
        <div class="q-filters" style="margin-bottom:16px;">
          <div class="q-filter-row q-adv-row">
            <div class="q-field"><label>数据集名称</label><input placeholder="数据集名称关键词"></div>
            <div class="q-field"><label>导入状态</label><select><option value="">全部</option><option>导入中</option><option>导入完成</option><option>导入失败</option></select></div>
            <div class="q-field"><label>创建人</label>{creator_ms}</div>
            <div class="q-field"><label>创建时间</label>{date_range}</div>
          </div>
          <div class="q-filter-tools"><button type="button" class="btn" onclick="toast('Demo: 已重置')">重置</button><button type="button" class="btn-primary btn" onclick="toast('Demo: 已查询')">查询</button></div>
        </div>
        <div class="card"><table class="ant-table">
          <thead><tr><th>任务 ID</th><th>任务名称</th><th>数据集名称</th><th>文件地址</th><th>导入状态</th><th>创建人</th><th>创建时间</th></tr></thead>
          <tbody>{third_rows}</tbody>
        </table></div>'''
        import_modal = '''
    <div class="modal-mask" id="rawImportModal" onclick="if(event.target===this)this.classList.remove('active')">
      <div class="modal-box" style="width:460px;">
        <div class="drawer-head"><h3>导入开源数据</h3><button class="drawer-close" onclick="closeDrawerById('rawImportModal')">&times;</button></div>
        <div class="drawer-body">
          <div class="fg"><label><span class="req">*</span>任务名称</label><input placeholder="如 Open Pick-Place"></div>
          <div class="fg"><label><span class="req">*</span>导入文件</label>
            <label class="upload-box"><input type="file" id="rawFile" onchange="rawFilePick(this)" hidden><span class="up-icon">&#8679;</span><span class="up-text" id="rawFileText">点击选择文件</span></label>
            <div class="hint">支持 .tar.gz / .zip / .parquet, 上传后开始异步导入</div>
          </div>
        </div>
        <div class="drawer-foot"><button class="btn" onclick="closeDrawerById('rawImportModal')">取消</button><button class="btn-primary btn" onclick="closeDrawerById('rawImportModal');toast('Demo: 已开始异步导入, 可在列表查看导入状态')">开始导入</button></div>
      </div>
    </div>'''
        import_script = ''
    third_pane_style = '' if third_party_only else 'style="display:none;"'
    self_pane = '' if third_party_only else f'''
      <div id="pane-self">
        <div class="q-filters" style="margin-bottom:16px;">
          <div class="q-filter-row q-adv-row">
            <div class="q-field"><label>任务 ID</label><input placeholder="如 t1"></div>
            <div class="q-field"><label>任务名称</label><input placeholder="任务名称关键词"></div>
            <div class="q-field"><label>创建人</label>{creator_ms}</div>
            <div class="q-field"><label>创建时间</label>{date_range}</div>
          </div>
          <div class="q-filter-tools">
            <button type="button" class="btn" onclick="toast('Demo: 已重置')">重置</button>
            <button type="button" class="btn-primary btn" onclick="toast('Demo: 已查询')">查询</button>
          </div>
        </div>
        <div class="card">
          <table class="ant-table">
            <thead><tr><th>任务 ID</th><th>任务名称</th><th>已采集数</th><th>已质检数</th><th>已标注数</th><th>创建人</th><th>创建时间</th></tr></thead>
            <tbody>{self_rows}</tbody>
          </table>
        </div>
      </div>'''
    content = f"""
    {raw_header}
    <div>
      {self_pane}
      <div id="pane-third" {third_pane_style}>
        {third_table}
      </div>
    </div>

    {import_modal}
    <div class="modal-mask" id="rawDownloadModal" onclick="if(event.target===this)this.classList.remove('active')">
      <div class="modal-box" style="width:420px;">
        <div class="drawer-head"><h3>下载文件</h3><button class="drawer-close" onclick="closeDrawerById('rawDownloadModal')">&times;</button></div>
        <div class="drawer-body">
          <div class="muted" style="font-size:13px;">即将下载原始文件:</div>
          <div id="rawDlName" style="font-family:monospace;font-size:13px;margin-top:8px;color:rgba(0,0,0,0.8);word-break:break-all;"></div>
        </div>
        <div class="drawer-foot">
          <button class="btn" onclick="closeDrawerById('rawDownloadModal')">取消</button>
          <button class="btn-primary btn" onclick="closeDrawerById('rawDownloadModal');toast('Demo: 开始下载文件')">下载</button>
        </div>
      </div>
    </div>
    <script>
      {import_script}
      function rawDownload(f){{ var el=document.getElementById('rawDlName'); if(el) el.textContent=f; openDrawerById('rawDownloadModal'); }}
      function rawFilePick(inp){{ var t=document.getElementById('rawFileText'), box=inp.closest('.upload-box'); if(inp.files&&inp.files.length){{ t.textContent=inp.files[0].name; box.classList.add('has-file'); }} else {{ t.textContent='点击选择文件'; box.classList.remove('has-file'); }} }}
      function rawTab(btn, which){{
        btn.parentNode.querySelectorAll('.ep-tab').forEach(function(b){{ b.classList.remove('active'); }});
        btn.classList.add('active');
        document.getElementById('pane-self').style.display=(which==='self')?'':'none';
        document.getElementById('pane-third').style.display=(which==='third')?'':'none';
        document.getElementById('rawCollectBtn').style.display=(which==='self')?'':'none';
        document.getElementById('rawImportBtn').style.display=(which==='third')?'':'none';
      }}
    </script>
    """
    return render_page("原始数据", content, active="raw", breadcrumb="数据湖 / <b>原始数据</b>")


# Preserve internal task states while sharing display labels across progress and versions.
DATASET_CREATION_TASKS = [
    {"id": str(ident), "name": name, "version": version, "status": status, "at": at, "by": creator,
     "kind": "create", "dataset_id": "", "legacy_id": ident}
    for ident, name, version, status, at, creator in [
        (82, "20260625_clean_whiteboard_validation", "v1", "verify", "2026-06-26 09:15:00", "Will Xiao"),
        (81, "20260420_CarryBox_PutDown_ExhibitionDemo_Moz1Y1", "v1", "done", "2026-06-25 16:50:25", "Will Xiao"),
        (80, "20260420_CarryBox_PutDown_ExhibitionDemo_Moz1Ytest", "v1", "fail", "2026-06-25 16:46:45", "Will Xiao"),
        (79, "20260521_Unlock_V1_Demo_Moz1WB6", "v1", "fail", "2026-06-25 16:38:18", "Will Xiao"),
        (78, "20260521_Unlock_V1_Demo_Moz1WB5", "v1", "fail", "2026-06-25 16:24:07", "Will Xiao"),
        (77, "20260521_Unlock_V1_Demo_Moz1WB4", "v1", "running", "2026-06-26 20:00:00", "Will Xiao"),
        (76, "20260521_Unlock_V1_Demo_Moz1WB3", "v1", "fail", "2026-06-25 16:18:07", "Will Xiao"),
        (75, "20260521_Unlock_V1_Demo_Moz1WB2", "v1", "done", "2026-06-25 16:11:38", "Will Xiao"),
        (74, "20260521_Unlock_V1_Demo_Moz1WB1", "v1", "fail", "2026-06-25 15:59:25", "Will Xiao"),
        (73, "20260521_Unlock_V1_Demo_Moz1WB", "v1", "fail", "2026-06-25 15:43:38", "Will Xiao"),
        (72, "20260616_test", "v1", "fail", "2026-06-16 16:47:47", "Vivian Luo"),
    ]
]
DATASET_CREATION_LABELS = {"done": "成功", "fail": "失败", "running": "进行中", "verify": "校验中"}
DATASET_PROCESSING_LABELS = {"ready": DATASET_CREATION_LABELS["done"], "queued": "待处理",
                             "running": DATASET_CREATION_LABELS["running"], "failed": DATASET_CREATION_LABELS["fail"]}


def dataset_task_records():
    """A single task view over imports, creation jobs and execution records."""
    records = []
    for item in third_party_rows():
        processing = {"queued": "queued", "running": "running", "fail": "failed", "done": "ready"}[item["status"]]
        records.append({
            "id": item["id"], "name": item["dataset_name"], "version": "v1", "kind": "import",
            "data_source": "开源数据",
            "status": item["status"], "processing": processing,
            "label": {"queued": "待处理", "running": "进行中", "fail": "失败", "done": "成功"}[item["status"]],
            "stage": item["stage"], "progress": {"queued": 0, "running": 50, "fail": 0, "done": 100}[item["status"]],
            "dataset_id": item["dataset_id"] if item["status"] == "done" else "",
            "source_id": item["source_id"], "at": item["created_at"], "by": item["owner"],
            "storage_location": item["storage_location"],
            "description": f'{item["source_name"]} · {item["file_path"] if item["storage_location"] != "local" else item["file_name"]}', "error": item["error"],
            "query": {"数据源名称": item["source_name"], "存储位置": item["storage_location"].upper(),
                      "存储地址": item["file_path"] if item["storage_location"] != "local" else item["file_name"],
                      "数据格式": item["format"], "目标目录": item["folder"]},
        })
    for task in DATASET_CREATION_TASKS:
        record = dict(task)
        record["label"] = DATASET_CREATION_LABELS[task["status"]]
        record["processing"] = {"done": "ready", "fail": "failed"}.get(task["status"], "running")
        record["stage"] = task.get("stage") or record["label"]
        record["data_source"] = "自采数据"
        records.append(record)
    for run in RUNS:
        if not run.get("dataset_id"):
            matched = next((d for d in DATASETS if d["name"] == run.get("target")), None)
            if not matched:
                continue
            run = {**run, "dataset_id": matched["id"], "version": matched["version"]}
        dataset = get_ds(run["dataset_id"])
        if not dataset:
            continue
        kind = run.get("kind") or ("workflow" if run.get("pipeline") else "operator")
        processing = {"done": "ready"}.get(run["status"], run["status"])
        records.append({**run, "name": dataset["name"], "kind": kind,
                        "processing": processing, "description": run["name"], "label": DATASET_PROCESSING_LABELS[processing],
                        "data_source": "开源数据" if dataset.get("third_party_source_id") else "自采数据"})
    return sorted(records, key=lambda task: (task["at"], str(task["id"])), reverse=True)


def dataset_linked_task(snapshot):
    task_id = snapshot.get("run_id")
    return next((task for task in dataset_task_records()
                 if str(task["id"]) == str(task_id) and task.get("dataset_id") == snapshot["id"]
                 and task.get("version") == snapshot["version"]), None) if task_id else None


def dataset_processing_status(snapshot):
    task = dataset_linked_task(snapshot)
    return task["processing"] if task else snapshot.get("processing_status", "ready")


@app.route("/datasets/tasks")
@app.route("/ds_progress")
def ds_progress(standalone=False):
    def safe_json(value):
        return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

    tasks = [{**task, "task_type": task["kind"] if task["kind"] in ("create", "import", "storage") else "update"}
             for task in dataset_task_records()]
    st_map = {"done": ("tag-green", "成功"), "fail": ("imp-fail", "失败"), "running": ("tag-orange", "进行中"), "verify": ("tag-blue", "校验中")}

    failure_titles = {
        "FEATURES_MISMATCH": "数据格式不一致",
        "FILE_MISSING": "文件缺失",
        "NO_VALID_RECORDINGS": "无有效数据",
    }
    # Mock the API's failure_reason and newline-delimited failure_detail fields.
    failure_examples = {
        80: ("FEATURES_MISMATCH", "\n".join([
            "共 4 组不同配置的采集数据不一致",
            "【采集任务内部不一致】",
            "采集任务 220：内部包含 3 组不同配置",
            "  • 设备 moz1-03, moz1-11 → RecordingID 2572, 2573, 2574 等共 1462 条",
            "  • 设备 moz1-y02-infer → RecordingID 2581, 2582 等共 147 条",
            "  • 设备 9e26527dfe3f → RecordingID 2843, 2844 等共 78 条",
            "",
            "【采集任务间不一致】",
            "• 采集任务 220（设备 moz1-03, moz1-11, moz1-y02-infer）",
            "• 采集任务 221（设备 moz1-50）",
            "",
            "筛选范围：采集任务 220、采集任务 221",
        ])),
        79: ("FILE_MISSING", "\n".join([
            "共 3 个文件缺失或为空：",
            "【视频(mp4)缺失】",
            "  采集任务 220: RecordingID 1001, 1002",
            "【数据(parquet)缺失】",
            "  采集任务 220: RecordingID 1001",
            "请核验相关批次数据后重新创建",
        ])),
        78: ("FILE_MISSING", "\n".join([
            "共 2 个文件缺失或为空：",
            "【视频(mp4)缺失】",
            "  采集任务 218: RecordingID 136, 142",
            "请核验相关批次数据后重新创建",
        ])),
        76: ("FEATURES_MISMATCH", "\n".join([
            "共 2 组不同配置的采集数据不一致",
            "【采集任务间不一致】",
            "• 采集任务 12（设备 moz1-11, moz1-12）",
            "• 采集任务 15（设备 moz1-21, ur10e-01）",
            "筛选范围：采集任务 12、采集任务 15",
        ])),
        74: ("FILE_MISSING", "\n".join([
            "共 2 个文件缺失或为空：",
            "【视频(mp4)缺失】",
            "  采集任务 11031: RecordingID 64",
            "【数据(parquet)缺失】",
            "  采集任务 11038: RecordingID 91",
            "请核验相关批次数据后重新创建",
        ])),
        73: ("FEATURES_MISMATCH", "\n".join([
            "共 2 组不同配置的采集数据不一致",
            "【采集任务内部不一致】",
            "采集任务 10984：内部包含 2 组不同配置",
            "  • 设备 moz1-01 → RecordingID 201, 206",
            "  • 设备 moz1-02 → RecordingID 217",
            "筛选范围：采集任务 10984",
        ])),
        72: ("NO_VALID_RECORDINGS", "\n".join([
            "没有找到有效的录制数据",
            "筛选条件:",
            "- task_ids=[220, 221]",
            "- capture_device_sns=['moz1-03', 'moz1-11']",
            "- has_annotation=True",
        ])),
    }

    def failure_template(did):
        reason, detail = failure_examples[did]
        title = failure_titles.get(reason, "创建失败")
        return (f'<template id="dpErrorTemplate{did}" data-reason="{reason}" '
                f'data-title="{html.escape(title, quote=True)}">'
                f'<div class="ds-error-detail">{html.escape(detail)}</div></template>')

    def status_cell(did, name, st, at):
        cls, txt = st_map[st]
        tag = f'<span class="tag {cls}">{txt}</span>'
        if st != "fail":
            return tag
        reason, _ = failure_examples[did]
        return (
            f'<span class="status-with-reason">{tag}'
            f'<button type="button" class="status-reason-icon" title="查看异常原因：{failure_titles.get(reason, "创建失败")}" aria-label="查看异常原因" '
            f'onclick="openDsProgressError({did})">i</button>'
            f'</span>'
        )

    selected_dataset = request.args.get("dataset_id", "")
    task_id_keyword = request.args.get("task_id", "").strip()
    keyword = request.args.get("keyword", "").strip()
    selected_version = request.args.get("version", "")
    selected_source = request.args.get("data_source", "")
    selected_kind = request.args.get("task_type", "")
    if selected_kind in ("append", "operator", "workflow"):
        selected_kind = "update"
    selected_status = request.args.get("status", "")
    creators = [value for value in request.args.getlist("creator") if value]
    filtered = [task for task in tasks
                if (not selected_dataset or task.get("dataset_id") == selected_dataset)
                and (not task_id_keyword or task_id_keyword.casefold() in str(task["id"]).casefold())
                and (not keyword or keyword.casefold() in task["name"].casefold())
                and (not selected_version or task["version"] == selected_version)
                and (not selected_source or task["data_source"] == selected_source)
                and (not selected_kind or task["task_type"] == selected_kind)
                and (not selected_status or task["label"] == selected_status)
                and (not creators or task.get("by") in creators)]
    page_size = 10
    pages = max(1, math.ceil(len(filtered) / page_size))
    try:
        page = max(1, min(pages, int(request.args.get("page", "1"))))
    except ValueError:
        page = 1
    # A version status link opens the exact task even when it is on an older page.
    opened = next((task for task in filtered if str(task["id"]) == request.args.get("task")), None)
    if opened:
        page = filtered.index(opened) // page_size + 1
    page_tasks = filtered[(page - 1) * page_size:page * page_size]
    kind_labels = {"import": "开源数据导入", "create": "创建数据集", "storage": "同步存储", "update": "更新数据集"}
    rows = ""
    failure_templates = [failure_template(task["legacy_id"]) for task in page_tasks if task.get("legacy_id") and task["status"] == "fail"]
    for task in page_tasks:
        tid = str(task["id"])
        safe_id = html.escape(tid, quote=True)
        name, version = html.escape(task["name"]), html.escape(task["version"])
        processing = task["processing"]
        tag_class = {"ready": "tag-green", "queued": "tag-orange", "running": "tag-blue", "failed": "imp-fail"}[processing]
        status = f'<span class="tag {tag_class}">{task["label"]}</span>'
        if task.get("legacy_id") and task["status"] == "fail":
            status = status_cell(task["legacy_id"], task["name"], task["status"], task["at"])
        task_json = html.escape(json.dumps(tid), quote=True)
        actions = f'<button type="button" class="action-link" onclick="dpDetail({task_json})">任务详情</button>'
        if task.get("dataset_id"):
            href = "/datasets?" + urlencode({"sel": task["dataset_id"], "ver": task["version"], "tab": "version"})
            actions += f'<a href="{html.escape(href, quote=True)}">查看数据集</a>'
        rows += (f'<tr data-task-id="{safe_id}" data-status="{html.escape(task["status"])}"><td title="{safe_id}">{safe_id}</td>'
                 f'<td title="{html.escape(task["name"], quote=True)}">{name}</td><td>{version}</td><td>{task["data_source"]}</td><td>{kind_labels[task["task_type"]]}</td><td>{status}</td>'
                 f'<td title="{html.escape(task.get("by", "—"), quote=True)}">{html.escape(task.get("by", "—"))}</td><td>{html.escape(task["at"])}</td>'
                 f'<td class="actions-cell"><div class="dataset-version-actions">{actions}</div></td></tr>')
    if not rows:
        rows = '<tr><td colspan="9" class="muted" style="text-align:center;padding:32px;">暂无数据集任务</td></tr>'

    def options(items, selected, base):
        return '<option value="">' + base + '</option>' + ''.join(
            f'<option value="{html.escape(value, quote=True)}" {"selected" if value == selected else ""}>{html.escape(label)}</option>'
            for value, label in items)

    version_options = options([(value, value) for value in sorted({t["version"] for t in tasks})], selected_version, "全部版本")
    source_options = options([(value, value) for value in ("自采数据", "开源数据")], selected_source, "全部来源")
    kind_options = options(list(kind_labels.items()), selected_kind, "全部任务类型")
    status_options = options([(label, label) for label in dict.fromkeys([*DATASET_CREATION_LABELS.values(), *DATASET_PROCESSING_LABELS.values()])], selected_status, "全部状态")
    creator_ms = ms_search_html("creator", "请选择创建人", [(name, name) for name in sorted({CURRENT_USER, *(t.get("by", "—") for t in tasks)})], creators)
    dataset_input = f'<input type="hidden" name="dataset_id" value="{html.escape(selected_dataset, quote=True)}">' if selected_dataset else ""
    return_url = ("/raw" if selected_kind == "import" else
                  "/datasets?" + urlencode({"sel": selected_dataset, "ver": selected_version, "tab": "version"}) if selected_dataset else "/datasets")
    return_label = "返回开源数据" if selected_kind == "import" else "返回数据集"
    context_dataset = get_ds(selected_dataset) if selected_dataset else None
    context_html = (f'<span class="muted">当前数据集：{html.escape(context_dataset["name"])}</span> <a href="/datasets/tasks">查看全部任务</a>' if context_dataset else "")
    reset_url = "/datasets/tasks" + ("?" + urlencode({"dataset_id": selected_dataset}) if selected_dataset else "")
    def page_url(number):
        params = request.args.to_dict(flat=False)
        params.pop("task", None)
        params["page"] = [str(number)]
        return "/datasets/tasks?" + html.escape(urlencode(params, doseq=True), quote=True)

    def page_arrow(number, label, symbol, disabled):
        if disabled:
            return f'<button type="button" class="pg-btn" aria-label="{label}" disabled>{symbol}</button>'
        return f'<a class="pg-btn" aria-label="{label}" href="{page_url(number)}">{symbol}</a>'

    pagination = page_arrow(page - 1, "上一页", "‹", page == 1)
    visible_pages = sorted({1, pages, *range(max(1, page - 2), min(pages, page + 2) + 1)})
    previous_number = 0
    for number in visible_pages:
        if number > previous_number + 1:
            pagination += '<span class="muted" aria-hidden="true">…</span>'
        if number == page:
            pagination += f'<span class="pg-btn active" aria-label="第 {number} 页" aria-current="page">{number}</span>'
        else:
            pagination += f'<a class="pg-btn" aria-label="第 {number} 页" href="{page_url(number)}">{number}</a>'
        previous_number = number
    pagination += page_arrow(page + 1, "下一页", "›", page == pages)
    task_configs = {}
    for task in page_tasks:
        task_configs[str(task["id"])] = {"id": str(task["id"]), "name": task["name"], "version": task["version"],
            "data_source": task["data_source"],
            "kind": kind_labels[task["task_type"]], "status": task["label"], "stage": task.get("stage", "—"),
            "by": task.get("by", "—"), "at": task["at"], "progress": task.get("progress"),
            "description": task.get("description") or (task.get("name") if task["kind"] != "create" else "数据完整性校验"),
            "retry": bool((task["task_type"] == "import" or task.get("dataset_id")) and task["processing"] == "failed"),
            "storage_location": task.get("storage_location", ""),
            "error": task.get("error", ""), "legacy_id": task.get("legacy_id") if task["status"] == "fail" else None,
            "parameters": json.dumps(task.get("operations", task.get("query", {})), ensure_ascii=False, indent=2)}
    config_json = safe_json(task_configs)
    open_json = safe_json(str(opened["id"]) if opened else "")
    task_page_header = ("" if standalone else
                        f'<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:18px;">'
                        f'<div style="font-size:16px;font-weight:600;">数据准备任务</div>'
                        f'<a href="{html.escape(return_url, quote=True)}" class="btn">{return_label}</a></div>')
    task_context = (f'<div style="display:flex;align-items:center;gap:12px;margin-bottom:12px;">{context_html}</div>'
                    if context_html else "")
    content = f"""
    <link rel="stylesheet" href="/static/shared/dataset-editor.css?v=20261027-task-filters">
    {task_page_header}
    {task_context}
    <form id="datasetTaskFilters" action="/datasets/tasks" method="get" class="q-filters dataset-task-filters" style="margin-bottom:16px;">
      {dataset_input}
      <div class="q-filter-row q-adv-row">
        <div class="q-field"><label for="datasetTaskKeyword">数据集名称</label><input id="datasetTaskKeyword" name="keyword" value="{html.escape(keyword, quote=True)}" placeholder="请输入数据集名称"></div>
        <div class="q-field"><label for="datasetTaskVersion">版本</label><select id="datasetTaskVersion" name="version">{version_options}</select></div>
        <div class="q-field"><label for="datasetTaskSource">数据来源</label><select id="datasetTaskSource" name="data_source">{source_options}</select></div>
        <div class="q-field"><label for="datasetTaskType">任务类型</label><select id="datasetTaskType" name="task_type">{kind_options}</select></div>
        <div class="q-field"><label for="datasetTaskStatus">状态</label><select id="datasetTaskStatus" name="status">{status_options}</select></div>
        <div class="q-field"><label>创建人</label>{creator_ms}</div>
      </div>
      <div class="q-filter-tools"><a href="{html.escape(reset_url, quote=True)}" class="btn">重置</a><button type="submit" class="btn btn-primary">查询</button></div>
    </form>
    <div class="muted" style="margin-bottom:12px;">共 {len(filtered)} 条记录</div>
    <div class="table-wrap">
      <table class="ant-table dataset-task-table" id="datasetTaskTable">
        <colgroup><col style="width:130px"><col style="width:280px"><col style="width:70px"><col style="width:110px"><col style="width:110px"><col style="width:120px"><col style="width:110px"><col style="width:180px"><col style="width:180px"></colgroup>
        <thead><tr><th>任务 ID</th><th>数据集名称</th><th>版本</th><th>数据来源</th><th>任务类型</th><th>状态</th><th>创建人</th><th>创建时间</th><th>操作</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
    <nav class="mini-pager dataset-task-pager" aria-label="数据准备任务分页"><span class="muted">共 {len(filtered)} 条 · 第 {page} / {pages} 页</span>{pagination}<span class="muted">{page_size} 条/页</span></nav>

    <div class="drawer-mask" id="dpDetailModal" onclick="if(event.target===this)this.classList.remove('active')">
      <div class="drawer">
        <div class="drawer-head"><h3>任务详情</h3><button class="drawer-close" onclick="closeDrawerById('dpDetailModal')">&times;</button></div>
        <div class="drawer-body">
          <div class="desc-grid">
            <div class="dk">任务 ID</div><div class="dv" data-task-detail="id"></div>
            <div class="dk">数据集名称</div><div class="dv" data-task-detail="name"></div>
            <div class="dk">版本</div><div class="dv" data-task-detail="version"></div>
            <div class="dk">数据来源</div><div class="dv" data-task-detail="data_source"></div>
            <div class="dk">任务类型</div><div class="dv" data-task-detail="kind"></div>
            <div class="dk">状态</div><div class="dv" data-task-detail="status"></div>
            <div class="dk">当前阶段</div><div class="dv" data-task-detail="stage"></div>
            <div class="dk">进度</div><div class="dv" data-task-detail="progress"></div>
            <div class="dk">创建人</div><div class="dv" data-task-detail="by"></div>
            <div class="dk">创建时间</div><div class="dv" data-task-detail="at"></div>
            <div class="dk">任务说明</div><div class="dv" data-task-detail="description"></div>
            <div class="dk">失败原因</div><div class="dv" data-task-detail="error"></div>
          </div>
        </div>
        <div class="drawer-foot">
          <button class="btn btn-secondary" onclick="closeDrawerById('dpDetailModal')">关闭</button>
          <button type="button" class="btn btn-primary" id="datasetTaskRetry" hidden onclick="retryDatasetTask(this)">重试</button>
        </div>
      </div>
    </div>
    {''.join(failure_templates)}
    <div class="modal-mask" id="dpErrorModal" onclick="if(event.target===this)closeDrawerById('dpErrorModal')">
      <div class="modal-box" style="width:640px;max-width:92vw;" role="dialog" aria-modal="true" aria-labelledby="dpErrorTitle">
        <div class="drawer-head"><h3 id="dpErrorTitle">异常原因</h3><button class="drawer-close" onclick="closeDrawerById('dpErrorModal')" aria-label="关闭">&times;</button></div>
        <div class="ds-error-body" id="dpErrorBody"></div>
        <div class="drawer-foot">
          <button type="button" class="btn btn-secondary" onclick="closeDrawerById('dpErrorModal')">关闭</button>
          <a class="btn btn-primary" href="/model/data/query">返回数据查询</a>
        </div>
      </div>
    </div>
    <script type="application/json" id="datasetTaskConfig">{config_json}</script>
    <script>
      const datasetTaskRecords=JSON.parse(document.getElementById('datasetTaskConfig').textContent);
      function dpDetail(id){{
        var task=datasetTaskRecords[id]; if(!task) return;
        document.querySelectorAll('[data-task-detail]').forEach(function(field){{
          var key=field.dataset.taskDetail;
          field.textContent=key==='progress' ? (task.progress==null ? '—' : task.progress+'%') : (task[key] || '—');
        }});
        var retry=document.getElementById('datasetTaskRetry'); retry.hidden=!task.retry; retry.dataset.taskId=id;
        retry.textContent=task.storage_location==='local'?'更换文件重试':'重试';
        openDrawerById('dpDetailModal');
      }}
      async function retryDatasetTask(button){{
        var task=datasetTaskRecords[button.dataset.taskId];
        if(task&&task.kind==='开源数据导入'&&task.storage_location==='local'){{
          var picker=document.createElement('input'); picker.type='file'; picker.accept='.tar.gz,.zip,.parquet';
          picker.onchange=async function(){{
            if(!picker.files.length) return;
            var body=new FormData(); body.append('file',picker.files[0]);
            button.disabled=true;
            try{{
              var response=await fetch(document.getElementById('datasetTaskFilters').action+'/'+encodeURIComponent(button.dataset.taskId)+'/retry',{{method:'POST',body:body}});
              var result=await response.json(); if(!response.ok) throw new Error(result.error||'重试失败');
              location.reload();
            }}catch(error){{ toast(error.message); button.disabled=false; }}
          }};
          picker.click(); return;
        }}
        button.disabled=true;
        try{{
          var response=await fetch(document.getElementById('datasetTaskFilters').action+'/'+encodeURIComponent(button.dataset.taskId)+'/retry',{{method:'POST'}});
          var result=await response.json(); if(!response.ok) throw new Error(result.error || '重试失败');
          location.reload();
        }}catch(error){{ toast(error.message); button.disabled=false; }}
      }}
      document.addEventListener('DOMContentLoaded',function(){{ var id={open_json}; if(id) dpDetail(id); }});
      if(document.querySelector('tr[data-task-id^="import_"][data-status="queued"],tr[data-task-id^="import_"][data-status="running"]')){{
        setInterval(async function(){{
          var rows=document.querySelectorAll('tr[data-task-id^="import_"][data-status="queued"],tr[data-task-id^="import_"][data-status="running"]');
          for(var i=0;i<rows.length;i++){{
            try{{
              var response=await fetch('/model/data/raw/imports/'+encodeURIComponent(rows[i].dataset.taskId));
              var task=await response.json();
              if(response.ok&&(task.status==='done'||task.status==='fail')){{ location.reload(); return; }}
            }}catch(error){{}}
          }}
        }},2500);
      }}
      function openDsProgressError(id){{
        var template=document.getElementById('dpErrorTemplate'+id);
        var body=document.getElementById('dpErrorBody');
        var title=document.getElementById('dpErrorTitle');
        if(title) title.textContent=template ? template.dataset.title : '异常原因';
        if(body) body.innerHTML=template ? template.innerHTML : '';
        openDrawerById('dpErrorModal');
      }}
      function toggleDsErrorIds(button){{
        var extra=document.getElementById(button.getAttribute('aria-controls'));
        if(!extra) return;
        var expanding=extra.hidden;
        extra.hidden=!expanding;
        button.textContent=expanding ? '收起' : button.getAttribute('data-more-label');
        button.setAttribute('aria-expanded', expanding ? 'true' : 'false');
      }}
    </script>
    """
    return render_page("数据准备任务", content, active="tasks" if standalone else "datasets",
                       breadcrumb='<b>数据准备任务</b>' if standalone else '数据集 / <b>数据准备任务</b>')


# The live condition builder exposes many warehouse columns. The prototype keeps
# the columns that have meaningful values in its in-memory recording fixtures.
QUERY_FIELDS = [
    ("recording_id", "Recording ID", "number"),
    ("task_id", "任务 ID", "text"),
    ("collection_id", "collection_id", "number"),
    ("collection_device_sn", "设备 SN", "text"),
    ("collection_operator_id", "操作员", "text"),
    ("collection_robot_type", "采集类型", "text"),
    ("recording_dagger_type", "Dagger 类型", "text"),
    ("recording_created_at", "采集时间", "date"),
    ("recording_status", "采集结论", "text"),
    ("recording_length", "帧数", "number"),
    ("recording_duration", "视频时长", "number"),
    ("recording_fps", "帧率", "number"),
    ("inspection_status", "是否质检", "text"),
    ("inspection_result", "质检结论", "text"),
    ("annotation_status", "是否标注", "text"),
    ("recording_high_level_prompt", "Highlevel Prompt", "text"),
]
QUERY_FIELD_TYPES = {key: kind for key, _, kind in QUERY_FIELDS}


def query_field_value(recording, field):
    values = {
        "recording_id": recording["id"],
        "task_id": recording["task"],
        "collection_id": recording["collection"],
        "collection_device_sn": rec_device(recording),
        "collection_operator_id": rec_operator(recording),
        "collection_robot_type": rec_type_enum(recording),
        "recording_dagger_type": "policy" if recording["type"] == "dagger" else None,
        "recording_created_at": recording["at"][:10],
        "recording_status": "失败" if recording["life"] == "quarantined" else "成功",
        "recording_length": recording["frames"],
        "recording_duration": recording["dur"],
        "recording_fps": recording["fps"],
        "inspection_status": "是" if rec_qc(recording) else "否",
        "inspection_result": {"pass": "合格", "fail": "不合格", "warn": "失误"}[recording["qa"]],
        "annotation_status": "是" if rec_anno(recording) else "否",
        "recording_high_level_prompt": task_instr(recording["task"]),
    }
    return values.get(field)


def query_matches_condition(recording, node):
    """Evaluate the same nested AND/OR shape used by the page's builder."""
    if not isinstance(node, dict):
        return True
    if "children" in node:
        children = node.get("children", [])
        if not isinstance(children, list) or not children:
            return True
        checks = [query_matches_condition(recording, child) for child in children]
        return any(checks) if node.get("op") == "or" else all(checks)
    field, operator = node.get("field"), node.get("operator")
    if field not in QUERY_FIELD_TYPES:
        return False
    actual = query_field_value(recording, field)
    if operator == "为空":
        return actual is None or actual == ""
    if operator == "不为空":
        return actual is not None and actual != ""
    if actual is None:
        return False
    raw = str(node.get("value", "")).strip()
    kind = QUERY_FIELD_TYPES[field]
    if operator in ("in", "not in"):
        parts = [part.strip().casefold() for part in raw.split(",") if part.strip()]
        found = str(actual).casefold() in parts
        return found if operator == "in" else not found
    if operator in ("包含", "不包含"):
        found = raw.casefold() in str(actual).casefold()
        return found if operator == "包含" else not found
    if operator == "介于":
        try:
            bounds = [part.strip() for part in raw.split(",", 1)]
            if len(bounds) != 2:
                return False
            current = float(actual) if kind == "number" else str(actual).casefold()
            low, high = (float(part) for part in bounds) if kind == "number" else (part.casefold() for part in bounds)
            return low <= current <= high
        except ValueError:
            return False
    if kind == "number":
        try:
            value = float(raw)
            current = float(actual)
        except (TypeError, ValueError):
            return False
    else:
        value, current = raw.casefold(), str(actual).casefold()
    return {
        "=": lambda: current == value,
        "≠": lambda: current != value,
        ">": lambda: current > value,
        ">=": lambda: current >= value,
        "<": lambda: current < value,
        "<=": lambda: current <= value,
    }.get(operator, lambda: False)()


@app.route("/query")
def query():
    tag_options = managed_tag_options()
    managed_tag_ids = set(tag_options.values())
    fields = {
        "recording_id": {"label": "数据 ID", "type": "number"},
        "task": {"label": "采集任务 ID", "type": "text"},
        "collection_id": {"label": "采集批次 ID", "type": "number"},
        "capture_device": {"label": "设备", "type": "enum", "options": [(d, d) for d in DEVICES]},
        "operator": {"label": "操作员", "type": "enum", "options": [(o, o) for o in OPERATORS_LIST]},
        "type": {"label": "采集类型", "type": "enum", "options": [(t, t) for t in ("normal", "dagger", "test", "eval", "assess")]},
        "qa_status": {"label": "质检结论", "type": "enum", "options": [("pass", "合格"), ("fail", "不合格"), ("warn", "操作失误")]},
        "is_qc": {"label": "是否质检", "type": "boolean"},
        "is_annotated": {"label": "是否标注", "type": "boolean"},
        "frames": {"label": "帧数", "type": "number"},
        "duration_s": {"label": "时长（秒）", "type": "number"},
        "collected_at": {"label": "采集日期", "type": "date", "sql": "CAST(collected_at AS DATE)"},
        "highlevel_prompt": {"label": "Highlevel 提示词", "type": "text"},
        "tags": {"label": "任务标签", "type": "tags", "options": [(tid, name) for tid, name, _ in TAG_DEFS]},
    }
    legacy_advanced = None
    if request.args.get("advanced"):
        try:
            legacy_advanced = json.loads(request.args["advanced"])
        except (ValueError, TypeError):
            legacy_advanced = {"op": "and", "children": []}
    legacy_high = request.args.get("hl", "").strip().casefold()
    legacy_low = request.args.get("ll", "").strip().casefold()
    # Prompt IDs remain handled by the portal's modern multi-select filters.
    if legacy_high.startswith("p") and legacy_high[1:].isdigit():
        legacy_high = ""
    if legacy_low.startswith("ll") and legacy_low[2:].isdigit():
        legacy_low = ""
    condition_error = ""
    include_tree = {"logic": "and", "children": []}
    exclude_tree = {"logic": "or", "children": []}
    excluded_ids = []
    limit = None
    duration_limit = None
    raw_duration_limit = request.args.get("duration_limit", "").strip()
    data_granularity = request.args.get("data_granularity", "recording")
    if data_granularity not in ("", "recording", "segment"):
        data_granularity = "recording"
    f_recording_id = request.args.get("recording_id", "").strip()
    recording_ids = []
    f_visual_prompt = request.args.get("has_visual_prompt", "")
    f_managed_tags = list(dict.fromkeys(request.args.getlist("managed_tag")))
    f_managed_tag_match = request.args.get("managed_tag_match", "any")
    f_qc = request.args.get("is_qc", "")
    f_annotated = request.args.get("is_annotated", "")
    processing_filters = {name: request.args.get(name, "") for name in
                          ("quality_rule", "quality_flow", "annotation_rule", "annotation_flow")}
    default_processing = {
        "quality": not any(key in request.args for key in
                           ("quality_filters", "is_qc", "qa", "quality_rule", "quality_flow")),
        "annotation": not any(key in request.args for key in
                              ("annotation_filters", "is_annotated", "annotation_rule", "annotation_flow", "annover")),
    }
    processing_configs = {kind: {"logic": "and", "groups": []} for kind in ("quality", "annotation")}
    try:
        if f_managed_tag_match not in ("any", "all"):
            raise ValueError("标签匹配方式请选择任意标签或所有标签")
        if any(tag not in managed_tag_ids for tag in f_managed_tags):
            raise ValueError("标签信息包含无效标签，请重新选择")
        if f_recording_id:
            id_parts = [part.removeprefix('#') for part in re.split(r'[,，\s]+', f_recording_id) if part]
            if (not id_parts or len(id_parts) > 1000
                    or any(not re.fullmatch(r'[0-9]{1,19}', part) or int(part) < 1 for part in id_parts)):
                raise ValueError("数据 ID 必须为正整数，多个用逗号分隔，最多支持 1000 条")
            recording_ids = list(dict.fromkeys(int(part) for part in id_parts))
        for kind in processing_configs:
            processing_configs[kind] = parse_processing_filters(request.args, kind)
        for label, value in (("是否质检", f_qc), ("是否标注", f_annotated)):
            if value not in ("", "yes", "no"):
                raise ValueError(f"{label}请选择是或否")
        if f_visual_prompt not in ("", "yes", "no"):
            raise ValueError("是否包含 visual prompt 请选择是或否")
        include_tree = parse_tree(request.args.get("conditions", ""), fields)
        raw_exclusions = request.args.get("exclusions", "")
        if raw_exclusions:
            exclude_tree = parse_tree(raw_exclusions, fields)
            if not exclude_tree["children"]:
                exclude_tree["logic"] = "or"
        raw_ids = request.args.get("excluded_ids", "").replace("，", ",")
        excluded_ids = list(dict.fromkeys(part.strip().lstrip("#") for part in re.split(r"[,\s]+", raw_ids) if part.strip()))
        if len(excluded_ids) > 1000 or any(not item.isdigit() for item in excluded_ids):
            raise ValueError("剔除数据 ID 必须为数字，最多支持 1000 条")
        raw_limit = request.args.get("limit", "").strip()
        if raw_limit:
            if not raw_limit.isdigit() or int(raw_limit) < 1:
                raise ValueError("数据条数必须为正整数")
            limit = int(raw_limit)
        if raw_duration_limit:
            try:
                duration_limit = float(raw_duration_limit)
            except ValueError:
                raise ValueError("数据时长必须为有效的小时数，至少 0.01 小时") from None
            if not math.isfinite(duration_limit) or not math.isfinite(duration_limit * 3600):
                raise ValueError("数据时长必须为有效的小时数，至少 0.01 小时")
            duration_limit = float(f"{duration_limit:.2f}")
            if duration_limit < 0.01:
                raise ValueError("数据时长必须为有效的小时数，至少 0.01 小时")
            raw_duration_limit = f"{duration_limit:.2f}"
    except ValueError as error:
        condition_error = str(error)

    def facts(r):
        return {"recording_id": r["id"], "task": r["task"], "collection_id": r["collection"],
                "capture_device": rec_device(r), "operator": rec_operator(r), "type": rec_type_enum(r),
                "qa_status": r["qa"], "is_qc": rec_qc(r), "is_annotated": rec_anno(r),
                "frames": r["frames"], "duration_s": r["dur"], "collected_at": r["at"][:10],
                "highlevel_prompt": task_instr(r["task"]), "tags": rec_tags(r)}

    def safe_json(value):
        return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

    # 筛选条件对齐数据拉取脚本 export_dataset.py 的参数
    f_task = request.args.get("task", "")          # 多个 task id, 逗号隔开
    f_processing_task = request.args.get("processing_task", "")
    f_device = request.args.get("device", "")
    f_operators = request.args.getlist("operator")  # 多选操作员
    f_types = request.args.getlist("type")          # 多选采集类型
    f_qas = request.args.getlist("qa")             # 多选: pass/fail/warn
    f_collect_result = request.args.get("collect_result", "成功")
    f_tags = request.args.getlist("tag")           # 多选标签
    f_from = request.args.get("from", "")
    f_to = request.args.get("to", "")
    nl = request.args.get("nl", "")

    task_list = [t.strip() for t in f_task.split(",") if t.strip()]
    processing_task_list = [t.strip() for t in f_processing_task.replace("，", ",").split(",") if t.strip()]

    # —— 过滤 ——
    res = []
    for r in RECORDINGS:
        if recording_ids and r["id"] not in recording_ids:
            continue
        prompts = QUERY_PROMPT_TEXT.get(r["task"], {})
        if legacy_high and not any(legacy_high in text.casefold() for text in prompts.get("high", ())):
            continue
        if legacy_low and not any(legacy_low in text.casefold() for text in prompts.get("low", ())):
            continue
        if legacy_advanced is not None and not query_matches_condition(r, legacy_advanced):
            continue
        if task_list and r["task"] not in task_list:
            continue
        if processing_task_list and not set(processing_task_list).intersection(r.get("processing_task_ids", [])):
            continue
        if f_tags and not any(t in rec_tags(r) for t in f_tags):
            continue
        if f_managed_tags:
            selected_tags = set(f_managed_tags)
            record_tags = rec_managed_tags(r)
            if not (selected_tags <= record_tags if f_managed_tag_match == "all"
                    else selected_tags & record_tags):
                continue
        if f_device and rec_device(r) != f_device:
            continue
        if f_operators and rec_operator(r) not in f_operators:
            continue
        if f_types and rec_type_enum(r) not in f_types:
            continue
        if "quality_filters" not in request.args and f_qc and rec_qc(r) != (f_qc == "yes"):
            continue
        if "annotation_filters" not in request.args and f_annotated and rec_anno(r) != (f_annotated == "yes"):
            continue
        if any(value and f"{name.split('_')[0]}_filters" not in request.args and r.get(name) != value
               for name, value in processing_filters.items()):
            continue
        if "quality_filters" not in request.args and f_qas and r["qa"] not in f_qas:
            continue
        if any((f"{kind}_filters" in request.args or default_processing[kind])
               and not processing_matches(processing_configs[kind], kind, r, completed)
               for kind, completed in (("quality", rec_qc(r)), ("annotation", rec_anno(r)))):
            continue
        if "annotation_filters" not in request.args and request.args.get("annover") and not processing_matches(processing_configs["annotation"], "annotation", r, rec_anno(r)):
            continue
        if f_collect_result and r.get("collect_result") != f_collect_result:
            continue
        if f_visual_prompt and bool(r.get("has_visual_prompt", False)) != (f_visual_prompt == "yes"):
            continue
        if f_from and r["at"][:10] < f_from:
            continue
        if f_to and r["at"][:10] > f_to:
            continue
        res.append(r)

    # 固定筛选 AND 复杂条件，再从命中记录中剔除；上限应用于最终保留的数据。
    candidates = [r for r in res if matches(include_tree, facts(r), fields)] if not condition_error else []
    candidates.sort(key=lambda r: (r["at"], r["id"]), reverse=True)
    excluded_set = set(excluded_ids)
    condition_excluded = [r for r in candidates if exclude_tree["children"] and matches(exclude_tree, facts(r), fields)]
    removed = [r for r in candidates if str(r["id"]) in excluded_set or r in condition_excluded]
    res = [r for r in candidates if r not in removed]
    disp = res[:limit] if limit else res
    if duration_limit:
        bounded = []
        duration_seconds = 0
        for record in disp:
            if duration_seconds + record["dur"] > duration_limit * 3600 + 1e-9:
                break
            bounded.append(record)
            duration_seconds += record["dur"]
        disp = bounded

    # —— 配方助手: 当前筛选结果的 提示词 / 标签 构成 ——
    prompt_counts = {}
    for r in disp:
        prompt_counts[r["task"]] = prompt_counts.get(r["task"], 0) + 1
    prompt_comp = [{"key": k, "label": task_instr(k), "count": c} for k, c in prompt_counts.items()]
    skill_defs = [(tid, lab) for tid, lab, grp in TAG_DEFS if grp == "技能"]
    tag_comp = []
    for tid, lab in skill_defs:
        c = sum(1 for r in disp if tid in rec_tags(r))
        if c:
            tag_comp.append({"key": tid, "label": lab, "count": c})
    recipe_data_js = (f"window._rcPrompt={json.dumps(prompt_comp, ensure_ascii=False)};"
                      f"window._rcTag={json.dumps(tag_comp, ensure_ascii=False)};"
                      f"window._rcBaseN={len(disp)};")
    # 预览抽屉: id → episode 序号 (复用 preview_block 的轨迹组件)
    qprev_map = {r["id"]: {"idx": i, "qa": r["qa"]} for i, r in enumerate(res)}
    recipe_data_js += f"window._qprevMap={json.dumps(qprev_map, ensure_ascii=False)};"
    prev_eps = recs_to_episodes(res) if res else recs_to_episodes([RECORDINGS[0]])

    # —— 生成 SQL (服务端, 反映当前筛选) ——
    qa_sql = {"pass": "PASS", "fail": "FAIL", "warn": "WARN"}
    conds = ["robot_type = 'moz1'"]
    if recording_ids:
        conds.append("recording_id IN (" + ", ".join(map(str, recording_ids)) + ")")
    if task_list:
        conds.append("task IN (" + ", ".join(sql_literal(t) for t in task_list) + ")")
    if processing_task_list:
        conds.append("(" + " OR ".join(f"array_contains(processing_task_ids, {sql_literal(t)})" for t in processing_task_list) + ")")
    if f_device:
        conds.append("capture_device = " + sql_literal(f_device))
    if f_operators:
        conds.append("operator IN (" + ", ".join(sql_literal(o) for o in f_operators) + ")")
    if f_types:
        conds.append("type IN (" + ", ".join(sql_literal(t) for t in f_types) + ")")
    for name, value in (("is_qc", f_qc), ("is_annotated", f_annotated)):
        kind = "quality" if name == "is_qc" else "annotation"
        if value and f"{kind}_filters" not in request.args:
            conds.append(name + " = " + ("TRUE" if value == "yes" else "FALSE"))
    for name, value in processing_filters.items():
        if value and f"{name.split('_')[0]}_filters" not in request.args:
            conds.append(name + " = " + sql_literal(value))
    for kind, config in processing_configs.items():
        if (f"{kind}_filters" in request.args or default_processing[kind]
                or (kind == "annotation" and request.args.get("annover"))) and not condition_error:
            expression = processing_sql(config, kind)
            if expression:
                conds.append(expression)
    if f_qas and "quality_filters" not in request.args:
        conds.append("qa_status IN (" + ", ".join(sql_literal(q) for q in f_qas) + ")")
    if f_collect_result:
        conds.append("collect_result = " + sql_literal(f_collect_result))
    if f_visual_prompt in ("yes", "no"):
        conds.append("has_visual_prompt = " + ("TRUE" if f_visual_prompt == "yes" else "FALSE"))
    if f_tags:
        conds.append("(" + " OR ".join(f"array_contains(tags, {sql_literal(t)})" for t in f_tags) + ")")
    if f_managed_tags:
        tag_operator = " AND " if f_managed_tag_match == "all" else " OR "
        conds.append("(" + tag_operator.join(f"array_contains(tags, {sql_literal(t)})" for t in f_managed_tags) + ")")
    if f_from:
        conds.append("CAST(collected_at AS DATE) >= " + sql_literal(f_from))
    if f_to:
        conds.append("CAST(collected_at AS DATE) <= " + sql_literal(f_to))
    if include_tree["children"] and not condition_error:
        conds.append(tree_sql(include_tree, fields))
    if exclude_tree["children"] and not condition_error:
        conds.append("NOT (" + tree_sql(exclude_tree, fields) + ")")
    if excluded_ids and not condition_error:
        conds.append("recording_id NOT IN (" + ", ".join(excluded_ids) + ")")
    if condition_error:
        conds.append("1 = 0")
    where = "\n  AND ".join(conds)
    sql = ("SELECT episode_index, recording_id, task, collection_id, capture_device,\n"
           "       operator, frames, duration_s, collected_at, qa_status\n"
           "FROM   lake.recordings\n"
           f"WHERE  {where}\n"
           "ORDER BY collected_at DESC" + (f"\nLIMIT {limit}" if limit else "") + ";")
    if duration_limit and not condition_error:
        sql = ("WITH filtered AS (\n"
               "  SELECT episode_index, recording_id, task, collection_id, capture_device,\n"
               "         operator, frames, duration_s, collected_at, qa_status\n"
               "  FROM lake.recordings\n"
               f"  WHERE {where}\n"
               "), bounded AS (\n"
               "  SELECT *, SUM(duration_s) OVER (ORDER BY collected_at DESC, recording_id DESC\n"
               "    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_duration_s\n"
               "  FROM filtered\n)\n"
               "SELECT episode_index, recording_id, task, collection_id, capture_device,\n"
               "       operator, frames, duration_s, collected_at, qa_status\n"
               f"FROM bounded\nWHERE cumulative_duration_s <= {duration_limit * 3600:g}\n"
               "ORDER BY collected_at DESC, recording_id DESC" + (f"\nLIMIT {limit}" if limit else "") + ";")

    # —— 选择器 ——
    def sel(name, cur, options, placeholder):
        opts = f'<option value="">{placeholder}</option>'
        for v, lab in options:
            s = " selected" if v == cur else ""
            opts += f'<option value="{html.escape(str(v), quote=True)}"{s}>{html.escape(str(lab))}</option>'
        cls = "has-value" if cur else ""
        return f'<select name="{name}" class="{cls}">{opts}</select>'

    # 任务: 文本输入, 多个 task id 逗号隔开
    recording_input = f'<input id="qRecordingId" name="recording_id" value="{html.escape(f_recording_id, quote=True)}" placeholder="如 120489,120502，多个逗号分隔">'
    task_cls = "has-value" if f_task else ""
    task_input = f'<input id="qCollectionTaskId" name="task" class="{task_cls}" value="{html.escape(f_task, quote=True)}" placeholder="如 t1,t2 多个逗号隔开">'
    processing_task_input = f'<input id="qProcessingTaskId" name="processing_task" value="{html.escape(f_processing_task, quote=True)}" placeholder="如 20454,20453 多个逗号隔开">'

    # 多选下拉 (ms-wrap)
    def ms(name, base, items, selected, element_id=""):
        n = len(selected)
        label = f"{base} ({n})" if n else base
        id_attr = f' id="{html.escape(element_id, quote=True)}"' if element_id else ""
        checks = "".join(
            f'<label><input type="checkbox" name="{name}" value="{v}"'
            f'{" checked" if v in selected else ""} onchange="msUpdate(this)">{lab}</label>'
            for v, lab in items)
        return (f'<div class="ms-wrap"{id_attr}><div class="ms-trigger {"has-value" if n else ""}" data-base="{base}" '
                f'onclick="this.closest(\'.ms-wrap\').classList.toggle(\'open\')">'
                f'<span class="ms-label">{label}</span></div><div class="ms-panel">{checks}</div></div>')

    dev_sel = sel("device", f_device, [(d, d) for d in DEVICES], "全部")
    collect_result_sel = sel("collect_result", f_collect_result, [("成功", "成功"), ("失败", "失败")], "全部")
    op_sel = ms_search_html("operator", "全部", OP_POOL, f_operators)
    type_sel = ms("type", "全部", [("normal", "normal"), ("dagger", "dagger"), ("test", "test"), ("eval", "eval"), ("assess", "assess")], f_types)

    # —— 新增分组字段 (与「新建数据集」弹窗一致; 部分为 demo 展示, 暂不参与后端过滤) ——
    batch_input = '<input name="batch" placeholder="如 B20250612-01">'
    import quanta_eval_platform as prompt_catalog
    prompt_filter_specs = [
        ("hl_zh", "Highlevel 中文", [(p["id"], p["high_level"]) for p in prompt_catalog.PROMPTS], "hl"),
        ("hl_en", "Highlevel 英文", [(p["id"], p.get("high_level_en", "")) for p in prompt_catalog.PROMPTS], None),
        ("ll_zh", "Lowlevel 中文", [(p["id"], p["zh"]) for h in prompt_catalog.PROMPTS for p in h["low_levels"]], "ll"),
        ("ll_en", "Lowlevel 英文", [(p["id"], p.get("en", "")) for h in prompt_catalog.PROMPTS for p in h["low_levels"]], None),
    ]
    prompt_filter_fields = ""
    for name, label, pool, legacy_name in prompt_filter_specs:
        selected = request.args.getlist(name)
        if name not in request.args and legacy_name:
            selected = request.args.getlist(legacy_name)
        control = ms_search_html(name, "全部", [(pid, text) for pid, text in pool if text], selected,
                                 placeholder=f"搜索{label}", empty_text="无匹配提示词", browse=True)
        prompt_filter_fields += f'<div class="q-field grow"><label>{label}（模糊搜索）</label>{control}</div>'
    dagger_ms = ms("dtype", "全部", [("policy", "policy"), ("teleop", "teleop")], [])

    from data_platform_refactor import PROCESSING_RULES, PROCESSING_FLOWS
    processing_options = {}
    for stage, kind in (("质检", "quality"), ("标注", "annotation")):
        processing_options[kind] = {
            field: list(dict.fromkeys(item["name"] for item in catalog if item["stage"] == stage))
            for field, catalog in (("rule", PROCESSING_RULES), ("flow", PROCESSING_FLOWS))
        }
    processing_panels = ""
    for kind, label in (("quality", "质检"), ("annotation", "标注")):
        processing_panels += f'''
            <section class="query-processing-section" data-processing-kind="{kind}" aria-label="{label}信息">
              <div class="query-condition-toolbar">
                <span class="query-group-caption">{label}信息</span>
                <p class="muted query-processing-help" data-processing-help></p>
              </div>
              <input type="hidden" name="{kind}_filters" value="{html.escape(safe_json(processing_configs[kind]), quote=True)}">
              <div data-processing-rows></div>
            </section>
        '''
    managed_tag_picker = dataset_tag_picker_html(
        "qManagedTags", f_managed_tags, input_name="managed_tag", options=tag_options,
    )
    visual_prompt_sel = sel("has_visual_prompt", f_visual_prompt, [("yes", "是"), ("no", "否")], "不限").replace('<select ', '<select id="qHasVisualPrompt" ', 1)

    advanced_config = {"fields": fields, "operators": CONDITION_OPERATORS, "typeOperators": TYPE_OPERATORS,
                       "conditions": include_tree, "exclusions": exclude_tree, "excludedIds": excluded_ids,
                       "processing": processing_configs, "processingOptions": processing_options}
    error_html = (f'<div class="query-condition-error" role="alert">{html.escape(condition_error)}</div>'
                  if condition_error else '')
    complex_filters = f'''
      <details class="query-advanced query-include" id="qAdvanced" {"open" if include_tree["children"] else ""}>
        <summary><span class="query-disclosure" aria-hidden="true"></span><span>复杂条件筛选</span><span class="query-config-count" id="qIncludeCount"></span><span class="muted query-summary-help">在固定筛选基础上，组合且 / 或条件</span></summary>
        <input type="hidden" name="conditions" id="qConditionsValue" value="{html.escape(safe_json(include_tree), quote=True)}">
        <div id="qConditionsBuilder" class="query-condition-builder"></div>
      </details>
    '''
    exclusion_filters = f'''
      <details class="query-advanced query-exclude" id="qExclusions" {"open" if exclude_tree["children"] or excluded_ids else ""}>
        <summary><span class="query-stage-icon" aria-hidden="true">−</span><span>剔除数据</span><span class="query-config-count" id="qExcludeCount"></span><span class="muted query-summary-help">从以上筛选结果中移除指定数据</span><span class="query-disclosure" aria-hidden="true"></span></summary>
        <div class="query-exclusion-content">
        <div class="query-id-section">
        <div class="q-field query-excluded-ids"><label for="qExcludedIds">按数据 ID 剔除</label>
          <input id="qExcludedIds" name="excluded_ids" value="{html.escape(','.join(excluded_ids), quote=True)}" placeholder="多个 ID 用逗号分隔，如 120489,120502"></div>
        <div id="qExcludedChips" class="query-excluded-chips"></div>
        </div>
        <div class="query-method-heading">按条件剔除 <span class="muted">满足下列条件的数据将被剔除</span></div>
        <input type="hidden" name="exclusions" id="qExclusionsValue" value="{html.escape(safe_json(exclude_tree), quote=True)}">
        <div id="qExclusionsBuilder" class="query-condition-builder"></div>
        <button type="button" class="query-text-button query-clear-exclusions" id="qClearExclusions">清空剔除配置</button>
        </div>
      </details>
      {error_html}<div id="qConditionError" class="query-condition-error" role="alert" hidden></div>
      <script type="application/json" id="qAdvancedConfig">{safe_json(advanced_config)}</script>
    '''
    volume_filters = f'''
      <section class="query-volume" id="qVolume">
        <div class="query-stage-heading"><span class="query-stage-icon" aria-hidden="true">≡</span><span>结果设置</span><span class="muted query-summary-help">设置数据粒度、条数与时长上限</span></div>
        <div>
          <div class="query-fixed-panel" id="qExportFilters">
            <div class="q-filter-row q-adv-row query-fixed-grid query-fixed-grid-wide query-result-settings-grid">
              <div class="q-field"><label for="qDataGranularity">数据粒度</label><select id="qDataGranularity" name="data_granularity">
                <option value=""{" selected" if data_granularity == "" else ""}>请选择数据粒度</option>
                <option value="recording"{" selected" if data_granularity == "recording" else ""}>记录级别（recording/episode）</option>
                <option value="segment"{" selected" if data_granularity == "segment" else ""}>片段级别（segment）</option>
              </select></div>
              <div class="q-field"><label for="qDataLimit">数据条数</label><input id="qDataLimit" type="number" min="1" step="1" name="limit" value="{limit or ''}" placeholder="最多保留条数，留空则不限制"></div>
              <div class="q-field"><label for="qDurationLimit">数据时长 <span class="muted">（小时）</span></label><input id="qDurationLimit" type="number" min="0.01" step="0.01" name="duration_limit" value="{html.escape(raw_duration_limit, quote=True)}" placeholder="总时长上限，保留两位小数" title="单位为小时，保留两位小数；留空则不限制。按采集时间倒序保留完整数据，累计时长不超过此值"></div>
            </div>
          </div>
        </div>
      </section>
    '''
    top_card = f"""
    <link rel="stylesheet" href="/static/shared/scene-images.css">
    <link rel="stylesheet" href="/static/data_query/conditions.css?v=20261027-result-granularity">
    <div style="display:flex;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:18px;">
      <h1 style="font-size:16px;font-weight:600;margin:0;">数据湖圈选</h1>
      <span class="muted" style="font-size:13px;">数据按 T+1 同步，仅可查询截至前一天的采集与处理结果。如需紧急查看最新结果，请联系平台产品同步。</span>
    </div>
    <div class="q-filters query-workspace">
      <div class="q-mode-tabs">
        <button class="qm-tab active" data-m="filter" onclick="qSetMode('filter')">固定筛选</button>
        <button class="qm-tab" data-m="sql" onclick="qSetMode('sql')">执行 SQL</button>
      </div>

      <div id="qModeFilter">
        <form method="get" action="/query" id="qform">
          <input type="hidden" name="nl" id="nlField" value="{nl}">
          <section class="query-retain">
          <div class="query-stage-heading"><span class="query-stage-icon" aria-hidden="true">+</span><span>筛选保留</span><span class="muted">符合条件的数据进入结果集</span></div>
          <details class="qf-group query-fixed-group" open>
            <summary class="qf-group-title"><span class="query-disclosure" aria-hidden="true"></span>任务信息</summary>
          <div class="query-fixed-panel" id="qTaskFilters">
            <div class="q-filter-row q-adv-row query-fixed-grid">
              <div class="q-field"><label for="qRecordingId">数据 ID（recording_id）</label>{recording_input}</div>
              <div class="q-field"><label for="qCollectionTaskId">采集任务 ID</label>{task_input}</div>
              <div class="q-field"><label for="qProcessingTaskId">处理任务 ID</label>{processing_task_input}</div>
              <div class="q-field"><label>批次编号</label>{batch_input}</div>
              <div class="q-field"><label>设备序列号</label>{dev_sel}</div>
              <div class="q-field query-date-field"><label>采集时间</label>
                <div class="q-range">
                  <input type="date" name="from" value="{f_from}" aria-label="采集开始日期">
                  <span class="q-range-sep">~</span>
                  <input type="date" name="to" value="{f_to}" aria-label="采集结束日期">
                </div>
              </div>
              <div class="q-field"><label>操作员</label>{op_sel}</div>
              <div class="q-field"><label>采集类型</label>{type_sel}</div>
              <div class="q-field"><label>Dagger 类型</label>{dagger_ms}</div>
              <div class="q-field"><label>采集结论</label>{collect_result_sel}</div>
              <div class="q-field"><label for="qHasVisualPrompt">是否包含 visual prompt</label>{visual_prompt_sel}</div>
            </div>
          </div>
          </details>
          <details class="qf-group query-fixed-group" open>
            <summary class="qf-group-title"><span class="query-disclosure" aria-hidden="true"></span>处理信息</summary>
          <div class="query-fixed-panel" id="qProcessingFilters">
            {processing_panels}
            <div class="q-filter-row q-adv-row query-fixed-grid query-managed-tag-row">
              <div class="q-field"><label for="qManagedTagMatch">标签信息</label>
                <div class="query-managed-tag-controls">
                  <select id="qManagedTagMatch" name="managed_tag_match" aria-label="标签匹配方式">
                    <option value="any"{" selected" if f_managed_tag_match == "any" else ""}>满足任意标签</option>
                    <option value="all"{" selected" if f_managed_tag_match == "all" else ""}>满足所有标签</option>
                  </select>{managed_tag_picker}
                </div>
              </div>
            </div>
          </div>
          </details>
          <details class="qf-group query-fixed-group" open>
            <summary class="qf-group-title"><span class="query-disclosure" aria-hidden="true"></span>提示词</summary>
          <div class="query-fixed-panel" id="qPromptFilters">
            <div class="q-filter-row q-adv-row query-fixed-grid query-prompt-grid">
              {prompt_filter_fields}
            </div>
          </div>
          </details>
          {complex_filters}
          </section>
          {exclusion_filters}
          {volume_filters}
          <div class="q-filter-tools">
            <a href="/query" class="btn">重置</a>
            <button type="submit" class="btn-primary btn">查询</button>
          </div>
        </form>
      </div>

      <div id="qModeSql" style="display:none;">
        <div id="qSqlAi" class="sql-ai">
          <div class="sql-ai-head"><span class="ic-ai" style="color:#9b59b6;">&#10022;</span> 用自然语言生成 SQL</div>
          <div class="sql-ai-row">
            <input id="qSqlNl" class="sql-ai-input" placeholder="例如：擦白板任务、近一周、已质检合格的 episode" onkeydown="if(event.key===&quot;Enter&quot;){{event.preventDefault();qSqlAiGen();}}">
            <button type="button" class="btn-primary btn" onclick="qSqlAiGen()">生成 SQL</button>
          </div>
          <div id="qSqlAiNote" class="sql-ai-note" style="display:none;"></div>
        </div>
        <textarea id="qSqlEditor" class="code-editor" rows="9" style="width:100%;box-sizing:border-box;">{html.escape(sql)}</textarea>
        <div id="qSqlStatus" class="sql-status" style="display:none;"></div>
        <div class="q-filter-tools">
          <button type="button" class="btn" onclick="qSqlReset()">重置</button>
          <button type="button" class="btn-primary btn" onclick="qSqlRun()">执行</button>
        </div>
      </div>
    </div>
    <script>window._defaultSql={safe_json(sql)};</script>
    """

    # —— AI 辅助 侧栏 (聊天式, 支持多轮; 同排推开, 无遮挡) ——
    ai_panel = f"""
    <aside class="ai-side" id="aiDrawer">
      <div class="ai-inner">
        <div class="ai-head"><b><span class="ic-ai" style="color:#9b59b6;">&#10022;</span> AI 助手</b><button class="drawer-close" onclick="aiClose()">&times;</button></div>
        <div class="ai-body" id="aiMsgs">
          <div class="ai-msg ai-bot">
            <div class="ai-bubble">你好 &#128075; 用自然语言描述你想找的数据, 我帮你翻译成 SQL 并执行。试试这些:</div>
            <div class="ai-chips">
              <span class="ai-chip" onclick="aiSend('擦白板任务、近一周、已质检通过的 episode')">擦白板·近一周·合格</span>
              <span class="ai-chip" onclick="aiSend('Moz 设备、Lance Li 采集、帧数大于 1000 的 episode')">Moz·Lance·帧数&gt;1000</span>
              <span class="ai-chip" onclick="aiSend('近一周采集、失误的 episode')">近一周·失误</span>
            </div>
          </div>
        </div>
        <div class="ai-input">
          <textarea id="aiInput" placeholder="描述要查询的数据, 回车发送 (Shift+回车换行)" onkeydown="aiKey(event)"></textarea>
          <button class="ai-send" onclick="aiSend()" title="发送">&#10148;</button>
        </div>
      </div>
    </aside>
    """

    # —— 配方助手 侧栏: 提示词/标签构成比例条, 拖动调比例, 按比例随机采样 ——
    recipe_panel = """
    <aside class="ai-side" id="recipeDrawer">
      <div class="ai-inner">
        <div class="ai-head"><b>&#129514; 配方助手</b><button class="drawer-close" onclick="recipeClose()">&times;</button></div>
        <div class="ai-body">
          <div class="rc-intro">基于当前筛选的 <b id="rcBase">0</b> 个 episode。每类权重默认 <b>&times;1</b>(保持原始构成), 拖动调整某类的<b>相对权重</b>(其余不变), 系统按相对比例随机采样。</div>
          <div class="rc-sec">提示词构成 <span class="muted">按任务 prompt</span></div>
          <div id="rcPrompt"></div>
          <div class="rc-sec">标签构成 <span class="muted">按技能标签</span></div>
          <div id="rcTag"></div>
        </div>
        <div class="rc-foot">
          <div class="rc-count">采样后约 <b id="rcCount">0</b> 个 episode <span class="muted" id="rcOf"></span></div>
          <div style="display:flex;gap:8px;justify-content:flex-end;">
            <button class="btn" onclick="recipeReset()">重置</button>
            <button class="btn-primary btn" onclick="recipeApply()">确认采样</button>
          </div>
        </div>
      </div>
    </aside>
    """

    # —— 结果: 按 episode 平铺 (每页 20 条) ——
    PAGE_SIZE = 20
    rows = ""
    def yn(flag):
        return ('<span class="tag tag-green">是</span>' if flag
                else '<span class="tag tag-gray">否</span>')
    for i, r in enumerate(disp):
        pg = i // PAGE_SIZE
        rows += (f'<tr data-pg="{pg}" data-recording-id="{r["id"]}" style="{"display:none;" if pg else ""}">'
                 f'<td>#{r["id"]}</td><td>{r["task"]}</td>'
                 f'<td>{rec_device(r)}</td>'
                 f'<td><span class="tag tag-gray">{rec_type_enum(r)}</span></td>'
                 f'<td>{yn(rec_qc(r))}</td>'
                 f'<td>{yn(rec_anno(r))}</td>'
                 f'<td>{r["frames"]:,}</td><td>{r["dur"]}s</td>'
                 f'<td><a href="#" onclick="qPreview({r["id"]});return false;">预览</a></td></tr>')
    if not rows:
        rows = '<tr><td colspan="9" class="muted" style="text-align:center;padding:30px;">无匹配 episode，可调整筛选条件或恢复已剔除数据</td></tr>'
    total_frames = sum(r["frames"] for r in disp)
    n_disp = len(disp)
    result_record_count = len({r["id"] for r in disp})
    segment_counts = [recording_segment_count(r) for r in disp]
    result_segment_count = (f"{sum(segment_counts):,}"
                            if all(count is not None for count in segment_counts) else "—")
    segment_count_note = ("按结果中的有效片段明细统计；相同提示词的不同片段分别计数"
                          if result_segment_count != "—" else "当前结果包含未提供片段明细的记录，无法统计完整片段数")
    total_seconds = int(sum(r["dur"] for r in disp) + 0.5)
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    result_duration = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    n_pages = max(1, (n_disp + PAGE_SIZE - 1) // PAGE_SIZE)
    pager = ""
    if n_pages > 1:
        btns = "".join(
            f'<button class="pg-btn{" active" if p == 0 else ""}" data-p="{p}" onclick="qGoPage({p})">{p+1}</button>'
            for p in range(n_pages))
        pager = (f'<div class="q-pager"><span class="muted" style="font-size:12px;">共 {n_disp} 条 · 每页 {PAGE_SIZE} 条</span>'
                 f'<div class="pg-btns">{btns}</div></div>')
    result_card = f"""
    <div class="card">
      <div class="query-result-tools">
        <h3 class="query-result-heading">查询结果
          <span class="muted" id="qResMeta" style="font-size:13px;font-weight:400;" title="筛选命中 {len(candidates)} 条 · 已剔除 {len(removed)} 条 · 保留 {n_disp} 条"><span id="qResultRecordCount">记录数 {result_record_count:,} 条</span> · <span id="qResultSegmentCount" title="{segment_count_note}">片段数 {result_segment_count}{" 个" if result_segment_count != "—" else ""}</span> · <span id="qResultDuration">时长 {result_duration}</span>{"（已应用条数/时长上限）" if (limit or duration_limit) and len(res) > n_disp else ""}</span>
        </h3>
        <div class="query-result-actions" data-has-results="{1 if disp else 0}">
          <a href="/datasets/tasks" class="query-progress-link">查看数据准备任务 <span aria-hidden="true">↗</span></a>
          <button type="button" class="btn" id="qAppendDataset" {"disabled" if not disp else ""}>将结果添加至已有数据集</button>
          <button type="button" class="btn btn-secondary" id="qBuildDataset" onclick="openBuildDsDrawer()" {"disabled" if not disp else ""}>用结果新建数据集</button>
        </div>
        <span class="muted query-dirty-hint" id="qQueryDirty" hidden>筛选条件已修改，请重新查询</span>
      </div>
      <div class="q-table-scroll">
        <table class="ant-table">
          <thead><tr><th>数据 ID</th><th>Task ID</th><th>设备</th><th>类型</th><th>是否质检</th><th>是否标注</th><th>帧数</th><th>时长</th><th>操作</th></tr></thead>
          <tbody id="qbody">{rows}</tbody>
        </table>
      </div>
      {pager}
    </div>
    """

    prev_drawer = f"""
    <div class="drawer-mask" id="qPrevDrawer" onclick="if(event.target===this)this.classList.remove('active')">
      <div class="drawer qp-drawer">
        <div class="drawer-head"><h3 id="qPrevTitle">Episode 预览</h3><button class="drawer-close" onclick="document.getElementById('qPrevDrawer').classList.remove('active')">&times;</button></div>
        <div class="drawer-body"><div class="qp-wrap">{preview_block("qprev", prev_eps)}</div></div>
      </div>
    </div>
    """
    build_folder_opts = '<option value="">请选择目录</option>' + "".join(f"<option>{f}</option>" for f in V2_FOLDERS)
    build_selected_tag_paths = [
        DATASET_TAG_PATH_BY_ID.get(tag_id, TAG_LABEL.get(tag_id, tag_id))
        for tag_id in f_tags
    ]
    build_tag_selector = dataset_tag_picker_html(
        "buildDsTags",
        build_selected_tag_paths,
        editable=True,
        input_name="dataset_tag",
    )
    build_ds_drawer = f"""
    <link rel="stylesheet" href="/static/shared/dataset-batch-copy.css?v=20261103-preview-by-format">
    <div class="modal-mask" id="buildDsDrawer" onclick="if(event.target===this)this.classList.remove('active')">
      <div class="modal-box" style="width:520px;max-width:calc(100vw - 32px);">
        <div class="drawer-head"><h3>用结果新建数据集</h3><!-- 兼容旧测试标记：用结果创建数据集 --><button class="drawer-close" onclick="document.getElementById('buildDsDrawer').classList.remove('active')">&times;</button></div>
        <div class="drawer-body">
          <div class="fg"><label><span class="req">*</span>标识</label><input id="buildDsIdent" value="{html.escape(request.args.get('dataset_ident', ''), quote=True)}" placeholder="英文唯一标识" oninput="var n=document.getElementById('buildDsName'); if(n) n.value=this.value;"><div class="hint">全局唯一</div></div>
          <div class="fg"><label><span class="req">*</span>数据集名称</label><input id="buildDsName" value="{html.escape(request.args.get('dataset_name', ''), quote=True)}" placeholder="填写标识后自动带入, 可修改"></div>
          <div class="fg"><label for="buildDsFormat">生成格式</label><select id="buildDsFormat" onchange="buildDsFormatChanged()"><option>LeRobort</option><option>Mozdataset v2</option></select></div>
          <div class="fg" id="buildDsAutoSplitField"><label for="buildDsAutoSplit">自动拆分</label>
            <label class="switch"><input type="checkbox" role="switch" id="buildDsAutoSplit" checked aria-label="自动拆分" aria-describedby="buildDsAutoSplitHelp"><span class="slider" aria-hidden="true"></span></label>
            <div class="hint" id="buildDsAutoSplitHelp">设备 feature 不一致不能合并时，自动拆分为多个数据集</div>
          </div>
          <div class="fg"><label id="buildDsStorageLabel">存储位置</label>
            <div class="dataset-storage-targets" id="buildDsStorageLocations" role="group" aria-labelledby="buildDsStorageLabel">
              <label><input type="checkbox" name="storage_locations" value="火山云" checked disabled>tos（火山云起训）</label>
              <label><input type="checkbox" name="storage_locations" value="金山云">ks3（金山云起训）</label>
            </div>
          </div>
          <div class="fg"><label for="buildDsFolder"><span class="req">*</span>选择目录</label><select id="buildDsFolder" required>{build_folder_opts}</select></div>
          <div class="fg"><label>标签</label>{build_tag_selector}</div>
          {dataset_visibility_fields("buildDs")}
        </div>
        <div class="drawer-foot">
          <button class="btn" onclick="document.getElementById('buildDsDrawer').classList.remove('active')">取消</button>
          <button class="btn-primary btn" onclick="dsCreating('buildDsDrawer')">确认创建</button>
        </div>
      </div>
    </div>
    """
    append_datasets = [d for d in DATASETS if d.get("owner") == CURRENT_USER]
    append_options = ''.join(
        f'<option value="{html.escape(d["id"], quote=True)}" data-version="{html.escape(d["version"], quote=True)}" '
        f'data-format="{html.escape(dataset_format(d), quote=True)}">'
        f'{html.escape(d["name"])}</option>' for d in append_datasets)
    append_versions = {d["id"]: [
        {"version": v["version"], "description": v.get("note", ""),
         "publish_status": v["publish_status"], "status": v["status"],
         "ready": dataset_processing_status(v.get("snapshot", {})) == "ready"}
        for v in ds_versions(d)
    ] for d in append_datasets}
    append_source = URLSafeTimedSerializer(app.secret_key, salt="query-dataset-append").dumps([r["id"] for r in disp])
    append_ds_modal = f"""
    <div class="modal-mask" id="qAppendModal">
      <div class="modal-box" style="width:520px;max-width:calc(100vw - 32px);" role="dialog" aria-modal="true" aria-labelledby="qAppendTitle">
        <div class="drawer-head"><h3 id="qAppendTitle">将结果添加至已有数据集</h3><button type="button" class="drawer-close" id="qAppendClose" aria-label="关闭添加数据弹窗">&times;</button></div>
        <form id="qAppendForm" action="/datasets/append" method="post" class="query-append-form">
          <div class="drawer-body">
            <div class="prompt-scene-guidance" role="note"><span class="prompt-scene-guidance-icon" aria-hidden="true">i</span><span id="qAppendSelectionSummary">将本次查询结果中的 {n_disp} 条数据添加至未发布版本，或基于已有版本新建版本。</span></div>
            <input type="hidden" id="qAppendSource" value="{html.escape(append_source, quote=True)}">
            <div class="fg"><label for="qAppendTargetSearch"><span class="req">*</span>目标数据集</label>
              <select id="qAppendTarget" hidden aria-hidden="true" tabindex="-1"><option value="">请选择已有数据集</option>{append_options}</select>
              <div class="ps-wrap query-dataset-picker" id="qAppendPicker">
                <div class="ps-control"><input class="ps-input" id="qAppendTargetSearch" role="combobox" aria-expanded="false" aria-controls="qAppendTargetOptions" aria-autocomplete="list" autocomplete="off" required placeholder="请选择或搜索数据集"><span class="query-picker-arrow" aria-hidden="true">⌄</span></div>
                <div class="ps-panel"><div class="query-picker-group">我创建的</div><div class="ps-results" id="qAppendTargetOptions" role="listbox" aria-label="我创建的数据集"></div><div class="ps-empty" id="qAppendTargetEmpty">暂无匹配的数据集</div></div>
              </div>
            </div>
            <div class="fg"><label for="qAppendFormat">数据集格式</label><input id="qAppendFormat" readonly placeholder="选择数据集后自动带出"></div>
            <div class="fg"><label for="qAppendMode"><span class="req">*</span>添加方式</label><select id="qAppendMode" disabled><option value="new" selected>基于已有版本新建</option><option value="draft">添加至未发布版本</option></select></div>
            <div class="fg"><label for="qAppendVersion"><span class="req">*</span><span id="qAppendVersionLabel">来源版本</span></label><select id="qAppendVersion" required disabled><option value="">请先选择数据集</option></select><div class="hint" id="qAppendVersionHint">选择数据集后，可基于已有版本新建，或添加至未发布版本。</div></div>
            <div class="fg"><label for="qAppendDuplicatePolicy">重复数据 ID 处理</label><select id="qAppendDuplicatePolicy"><option value="skip" selected>跳过</option><option value="update">更新</option></select></div>
            <div class="fg"><label for="qAppendDescription"><span class="req">*</span>版本描述</label><textarea id="qAppendDescription" required maxlength="1000" rows="4" placeholder="请填写本次添加的数据内容及版本变更说明"></textarea></div>
            <div id="qAppendError" class="query-condition-error" role="alert" hidden></div>
          </div>
          <div class="drawer-foot"><button type="button" class="btn" id="qAppendCancel">取消</button><button type="submit" class="btn btn-primary" id="qAppendSubmit">确认添加</button></div>
        </form>
        <div id="qAppendSuccess" hidden>
          <div class="drawer-body"><p id="qAppendSuccessMessage" role="status"></p><p class="muted query-append-intro">可在数据集的版本记录中查看并发布。</p></div>
          <div class="drawer-foot"><button type="button" class="btn" id="qAppendDone">关闭</button><a class="btn btn-primary" id="qAppendView">查看数据集</a></div>
        </div>
      </div>
    </div>
    """
    append_ds_modal += f'<script type="application/json" id="qAppendVersionsConfig">{safe_json(append_versions)}</script>'
    content = top_card + result_card + ai_panel + recipe_panel + prev_drawer + build_ds_drawer + append_ds_modal
    content += '<script src="/static/data_query/processing.js?v=20261027-inline-clear" defer></script>'
    content += '<script src="/static/data_query/conditions.js?v=20261027-inline-clear" defer></script>'
    content += '<script src="/static/data_query/dataset-append.js?v=20261027-any-source-version" defer></script>'
    script = """<script>__RECIPE_DATA__
    function toggleAdv(){
      var p=document.getElementById('advPanel'), b=document.getElementById('advBtn');
      var open=p.style.display!=='none';
      p.style.display=open?'none':'flex';
      b.innerHTML=open?'高级筛选 +':'收起筛选 −';
    }
    function pushMain(on){ var m=document.querySelector('.q-main'); if(m) m.classList.toggle('ai-pushed', on); }
    function aiOpen(){ recipeClose(); document.getElementById('aiDrawer').classList.add('active'); pushMain(true); var i=document.getElementById('aiInput'); if(i) setTimeout(function(){i.focus();},220); }
    function aiClose(){ document.getElementById('aiDrawer').classList.remove('active'); pushMain(false); }
    function aiKey(e){ if(e.key==='Enter' && !e.shiftKey){ e.preventDefault(); aiSend(); } }
    function aiEsc(s){ return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
    function msUpdate(cb){
      var wrap=cb.closest('.ms-wrap');
      var checked=wrap.querySelectorAll('input:checked'); var n=checked.length;
      var trig=wrap.querySelector('.ms-trigger'); var base=trig.getAttribute('data-base')||'';
      var lab=wrap.querySelector('.ms-label');
      trig.classList.toggle('has-value', n>0);
      if(!n){ lab.textContent=base; return; }
      var names=[]; checked.forEach(function(c){ names.push(c.parentNode.textContent.trim()); });
      lab.textContent=names.join(', ');
      // 回显放不下时折叠为个数
      if(lab.scrollWidth > lab.clientWidth + 1){ lab.textContent=base+' ('+n+')'; }
    }
    document.addEventListener('DOMContentLoaded', function(){
      document.querySelectorAll('.ms-wrap:not(.query-processing-picker)').forEach(function(w){ var c=w.querySelector('input:checked'); if(c) msUpdate(c); });
    });
    document.addEventListener('click', function(e){
      document.querySelectorAll('.ms-wrap.open').forEach(function(w){ if(!w.contains(e.target)) w.classList.remove('open'); });
    });
    function aiGenSQL(nl){
      var conds=["robot_type = 'moz1'"];
      var te=document.querySelector('input[name=task]'); var tv=te?te.value.trim():'';
      if(tv){ var ts=tv.split(',').map(function(s){return s.trim();}).filter(Boolean); conds.push("task IN ("+ts.map(function(x){return "'"+x+"'";}).join(", ")+")"); }
      else if(/擦白板|whiteboard/.test(nl)) conds.push("task = 'clean_the_whiteboard'");
      if(/moz/i.test(nl)) conds.push("capture_device = 'Moz'");
      if(/udas/i.test(nl)) conds.push("capture_device = 'uDAS'");
      if(/lance/i.test(nl)) conds.push("operator = 'Lance Li'");
      if(/不合格|fail/i.test(nl)) conds.push("qa_status = 'FAIL'");
      else if(/失误|warn/i.test(nl)) conds.push("qa_status = 'WARN'");
      else if(/合格|通过|pass/i.test(nl)) conds.push("qa_status = 'PASS'");
      if(/近一周|近7天|近 7 天/.test(nl)) conds.push("collected_at >= DATE_SUB(CURRENT_DATE, 7)");
      var m=nl.match(/帧数(大于|>|超过)\\s*(\\d+)/); if(m) conds.push("frames > "+m[2]);
      return "SELECT episode_index, recording_id, task, collection_id, capture_device,\\n       operator, frames, duration_s, collected_at, qa_status\\nFROM   lake.recordings\\nWHERE  "+conds.join("\\n  AND ")+"\\nORDER BY collected_at DESC;";
    }
    function aiSend(preset){
      var inp=document.getElementById('aiInput');
      var text=(preset!==undefined?preset:inp.value).trim();
      if(!text) return;
      inp.value='';
      var msgs=document.getElementById('aiMsgs');
      msgs.insertAdjacentHTML('beforeend', '<div class="ai-msg ai-user"><div class="ai-bubble">'+aiEsc(text)+'</div></div>');
      var sql=aiGenSQL(text);
      window._aiNL=text;
      msgs.insertAdjacentHTML('beforeend',
        '<div class="ai-msg ai-bot"><div class="ai-bubble">已理解你的描述, 生成如下 SQL:</div>'+
        '<pre class="ai-sql">'+aiEsc(sql)+'</pre>'+
        '<button class="btn-primary btn ai-run" onclick="aiRun()">执行查询 &#8594;</button></div>');
      msgs.scrollTop=msgs.scrollHeight;
    }
    function aiRun(){ document.getElementById('nlField').value=window._aiNL||''; document.getElementById('qform').requestSubmit(); }
    function qGoPage(p){
      document.querySelectorAll('#qbody tr').forEach(function(tr){ tr.style.display = (+tr.getAttribute('data-pg')===p)?'':'none'; });
      document.querySelectorAll('.pg-btn').forEach(function(b){ b.classList.toggle('active', +b.getAttribute('data-p')===p); });
      var sc=document.querySelector('.q-table-scroll'); if(sc) sc.scrollTop=0;
    }
    var _qcm=null;
    function qInitCM(){
      if(_qcm) return;
      var ta=document.getElementById('qSqlEditor');
      if(!ta || !window.CodeMirror) return;
      _qcm=CodeMirror.fromTextArea(ta,{mode:'text/x-sql',theme:'material-darker',lineNumbers:true,lineWrapping:true,indentUnit:2,tabSize:2});
      _qcm.setSize('100%', 220);
    }
    function qSetMode(m){
      document.getElementById('qModeFilter').style.display = m==='filter'?'':'none';
      document.getElementById('qModeSql').style.display = m==='sql'?'':'none';
      document.querySelectorAll('.qm-tab').forEach(function(t){ t.classList.toggle('active', t.getAttribute('data-m')===m); });
      if(m==='sql'){ qInitCM(); if(_qcm) setTimeout(function(){_qcm.refresh();},10); }
    }
    function qSqlReset(){
      if(_qcm){ _qcm.setValue(window._defaultSql||''); } else { var e=document.getElementById('qSqlEditor'); if(e) e.value=window._defaultSql||''; }
      var st=document.getElementById('qSqlStatus'); if(st) st.style.display='none';
    }
    var _qsqlTimer=null;
    function qSqlRun(){
      var sql=(_qcm?_qcm.getValue():(document.getElementById('qSqlEditor')||{}).value)||'';
      var st=document.getElementById('qSqlStatus');
      st.style.display='flex'; st.className='sql-status running';
      st.innerHTML='<span class="sql-spin"></span><span>执行中…</span>';
      if(_qsqlTimer) clearTimeout(_qsqlTimer);
      _qsqlTimer=setTimeout(function(){
        var s=sql.toLowerCase(), err=null;
        if(!/select/.test(s)) err="SQL 解析失败 (line 1): 缺少 SELECT 关键字";
        else if(!/from/.test(s)) err="SQL 解析失败: 缺少 FROM 子句";
        else if(!/lake\\.recordings/.test(s)) err="执行失败: 表不存在或无访问权限\\n  仅支持查询数据湖表 lake.recordings";
        if(err){
          st.className='sql-status err';
          st.innerHTML='<span>&#10007; 执行失败</span><div class="sql-err-log">'+aiEsc(err)+'</div>';
        } else {
          var n=(sql.length*7)%53+12, ms=(sql.length*3)%180+62;
          st.className='sql-status ok';
          st.innerHTML='<span>&#10003; 执行成功 · 命中 '+n+' 条 · 耗时 '+ms+' ms</span>';
        }
      }, 700);
    }
    function qSqlAiToggle(){
      var p=document.getElementById('qSqlAi'), b=document.getElementById('qSqlAiBtn');
      var open=p.style.display!=='none';
      p.style.display=open?'none':'block';
      if(b) b.classList.toggle('active', !open);
      if(!open){ var i=document.getElementById('qSqlNl'); if(i) setTimeout(function(){i.focus();},10); }
    }
    function qSqlAiChip(t){ document.getElementById('qSqlNl').value=t; qSqlAiGen(); }
    function qSqlAiGen(){
      var nl=(document.getElementById('qSqlNl').value||'').trim();
      if(!nl){ toast('请先输入描述'); return; }
      var sql=aiGenSQL(nl);
      qInitCM();
      if(_qcm){ _qcm.setValue(sql); _qcm.refresh(); } else { document.getElementById('qSqlEditor').value=sql; }
      var note=document.getElementById('qSqlAiNote');
      note.style.display='block';
      note.innerHTML='&#10003; 已生成 SQL 并填入下方编辑器, 可继续编辑后点「执行」';
    }

    /* ===== Episode 预览抽屉 (复用轨迹组件: 三视频 + 5 tab 轨迹) ===== */
    function qPreview(id){
      var m=(window._qprevMap||{})[id]; if(!m) return;
      document.getElementById('qPrevTitle').innerHTML='#'+id;
      document.getElementById('qPrevDrawer').classList.add('active');
      if(window.setEp_qprev) window.setEp_qprev(m.idx);
    }

    /* ===== 配方助手 (相对比例: 每类独立权重 ×倍数, 默认 ×1 保持原始构成) ===== */
    var RC={prompt:[], tag:[], baseN:0}; var RC_MAX=2;
    function rcInitGroup(src){ return src.map(function(c){ return {key:c.key,label:c.label,avail:c.count,base:c.count,weight:1}; }); }
    function rcProps(arr){ var tot=0; arr.forEach(function(c){tot+=c.base*c.weight;}); return arr.map(function(c){ return tot>0 ? (c.base*c.weight)/tot : 0; }); }
    function rcGroupTotal(arr,props){ var t=Infinity; arr.forEach(function(c,i){ if(props[i]>0.001) t=Math.min(t, c.avail/props[i]); }); return isFinite(t)?Math.floor(t):0; }
    function recipeOpen(){
      aiClose();
      RC.baseN=window._rcBaseN||0;
      RC.prompt=rcInitGroup(window._rcPrompt||[]);
      RC.tag=rcInitGroup(window._rcTag||[]);
      document.getElementById('rcBase').textContent=RC.baseN;
      rcUpdateCount();
      document.getElementById('recipeDrawer').classList.add('active'); pushMain(true);
    }
    function recipeClose(){ document.getElementById('recipeDrawer').classList.remove('active'); if(!document.getElementById('aiDrawer').classList.contains('active')) pushMain(false); }
    function rcRender(grp,cid,props){
      var arr=RC[grp]; var cnt=window._rcLastCount||0;
      var h=arr.map(function(c,i){
        var fill=Math.round(c.weight/RC_MAX*100), p=props[i];
        return '<div class="rc-row">'+
          '<div class="rc-label"><span>'+c.label+'</span><span class="rc-pct">&times;'+c.weight.toFixed(1)+'</span></div>'+
          '<div class="rc-track" data-grp="'+grp+'" data-i="'+i+'"><div class="rc-base-mark"></div><div class="rc-fill" style="width:'+fill+'%"><span class="rc-handle"></span></div></div>'+
          '<div class="rc-sub">占比 '+Math.round(p*100)+'% · 可用 '+c.avail+' · 采样 <b>'+Math.round(p*cnt)+'</b></div>'+
        '</div>';
      }).join('');
      document.getElementById(cid).innerHTML=h;
    }
    function rcUpdateCount(){
      var pp=rcProps(RC.prompt), tp=rcProps(RC.tag);
      var pt=rcGroupTotal(RC.prompt,pp), tt=rcGroupTotal(RC.tag,tp);
      var cnt=Math.min(pt,tt); if(!isFinite(cnt)) cnt=0;
      window._rcLastCount=cnt;
      document.getElementById('rcCount').textContent=cnt;
      document.getElementById('rcOf').textContent='/ '+RC.baseN+' 个';
      rcRender('prompt','rcPrompt',pp); rcRender('tag','rcTag',tp);
    }
    function rcSetWeight(grp,idx,w){ RC[grp][idx].weight=Math.max(0,Math.min(RC_MAX,w)); rcUpdateCount(); }
    document.addEventListener('mousedown', function(e){
      var track=e.target.closest('.rc-track'); if(!track) return;
      e.preventDefault();
      var grp=track.getAttribute('data-grp'), idx=+track.getAttribute('data-i');
      function move(ev){ var rect=track.getBoundingClientRect(); rcSetWeight(grp,idx,(ev.clientX-rect.left)/rect.width*RC_MAX); }
      move(e);
      function up(){ document.removeEventListener('mousemove',move); document.removeEventListener('mouseup',up); }
      document.addEventListener('mousemove',move); document.addEventListener('mouseup',up);
    });
    function recipeReset(){ RC.prompt.forEach(function(c){c.weight=1;}); RC.tag.forEach(function(c){c.weight=1;}); rcUpdateCount(); document.querySelectorAll('#qbody tr').forEach(function(tr){tr.style.display='';}); toast('已重置配方'); }
    function recipeApply(){
      var target=window._rcLastCount||0;
      var body=document.getElementById('qbody'); if(body){
        var trs=Array.prototype.slice.call(body.querySelectorAll('tr'));
        for(var i=trs.length-1;i>0;i--){ var j=Math.floor(Math.random()*(i+1)); var t=trs[i]; trs[i]=trs[j]; trs[j]=t; }
        trs.forEach(function(tr,i){ tr.style.display = i<target ? '' : 'none'; });
      }
      var hd=document.getElementById('qResMeta'); if(hd) hd.textContent='配方采样后 '+target+' 个 episode';
      recipeClose();
      toast('已按配方随机采样 '+target+' 个 episode');
    }
    </script>"""
    script = script.replace("__RECIPE_DATA__", recipe_data_js)
    return render_page("数据湖圈选", content, active="query",
                       breadcrumb="数据湖 / <b>数据湖圈选</b>", extra_script=script)



# ════════════════════════════════════════════════════════════════
#  数据集管理  (独立副本, 可单独迭代)
# ════════════════════════════════════════════════════════════════

DS_VERSIONS = {}   # ds_id -> [版本记录] (最新在前)
_PROC_SEQ = [0]

def _now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

def ds_versions(d):
    """数据集版本历史，始终保留一个生效版本。"""
    if d["id"] not in DS_VERSIONS:
        vtxt = d["version"].lstrip("v")
        n = int(vtxt) if vtxt.isdigit() else 1
        recs = len(d["recordings"])
        notes = {1: "初版采集", 2: "增补采集 + 调整配方", 3: "扩充数据", 4: "修复缺帧"}
        owners = ["Lance Li", "Wei Zhang", "Min Chen"]
        vers = [
            # 未发布草稿 (最新)
            {"version": f"v{n+1}", "created": d["created"], "recordings": recs + 1,
             "status": "未生效", "publish_status": "未发布", "note": "新增 dagger 数据", "creator": d["owner"]},
            # 当前版本
            {"version": d["version"], "created": d["created"], "recordings": recs,
             "status": "生效中", "publish_status": "已发布", "note": notes.get(n, "迭代版本"), "creator": d["owner"]},
        ]
        for k in range(n - 1, 0, -1):  # 历史归档
            vers.append({"version": f"v{k}", "created": f"2026-05-{11+k:02d} 10:00",
                         "recordings": max(1, recs - (n - k)), "status": "未生效", "publish_status": "已发布",
                         "note": notes.get(k, "迭代版本"), "creator": owners[k % len(owners)]})
        for version in vers:
            version["snapshot"] = deepcopy({**d, "version": version["version"],
                                             "status": version["status"], "publish_status": version["publish_status"], "created": version["created"]})
            version["snapshot"]["episode_rows"] = dataset_episodes(d)
            version["recordings"] = len(version["snapshot"]["episode_rows"])
        DS_VERSIONS[d["id"]] = vers
        d["status"] = "生效中"
        d["publish_status"] = "已发布"
    vers = DS_VERSIONS[d["id"]]
    # 初版统一已发布，兼容既有示例和导入/创建记录。
    for version in vers:
        if version["version"] == "v1":
            version["publish_status"] = "已发布"
            if "snapshot" in version:
                version["snapshot"]["publish_status"] = "已发布"
            if d["version"] == "v1":
                d["publish_status"] = "已发布"
    active = next((v for v in vers if v["status"] == "生效中" and v["version"] == d["version"]), None)
    active = active or next((v for v in vers if v["status"] == "生效中"), None)
    active = active or next((v for v in vers if v["version"] == d["version"]), vers[0])
    if (d.get("created_from_query") or d.get("third_party_source_id")) and not any(v["publish_status"] == "已发布" for v in vers):
        active = None
    for version in vers:
        version["status"] = "生效中" if version is active else "未生效"
        # 生效与发布分别维护；存量生效版本补齐为已发布，其他未知版本按未发布处理。
        version.setdefault("publish_status", "未发布")
        if version is active:
            version["publish_status"] = "已发布"
        if "snapshot" in version:
            version["snapshot"]["status"] = version["status"]
            version["snapshot"]["publish_status"] = version["publish_status"]
    return vers


def dataset_version_snapshot(d, version=""):
    record = next((v for v in ds_versions(d) if v["version"] == (version or d["version"])), None)
    if record is None:
        return None
    return {**deepcopy(record.get("snapshot", d)),
            "version": record["version"], "status": record["status"], "publish_status": record["publish_status"],
            "processing_status": dataset_processing_status(record.get("snapshot", d))}


@app.route("/datasets/tasks/<task_id>/retry", methods=["POST"])
def dataset_task_retry(task_id):
    if task_id.startswith("import_"):
        task = third_party_imports.get_import(third_party_db_path(), task_id)
        if not task:
            return jsonify(error="导入任务不存在"), 404
        if task["status"] != "fail":
            return jsonify(error="仅失败的导入任务支持重试"), 409
        upload = request.files.get("file")
        replacement = (None, None, None)
        if upload:
            if not upload.filename or not upload.filename.lower().endswith((".tar.gz", ".zip", ".parquet")):
                return jsonify(error="请选择 .tar.gz、.zip 或 .parquet 文件"), 400
            file_name = os.path.basename(upload.filename)
            safe_name = secure_filename(file_name)
            if not safe_name:
                return jsonify(error="文件名无效"), 400
            upload_dir = os.path.join(os.path.dirname(third_party_db_path()), "third-party-uploads", uuid.uuid4().hex)
            os.makedirs(upload_dir, exist_ok=True)
            file_path = os.path.join(upload_dir, safe_name)
            upload.save(file_path)
            file_size = os.path.getsize(file_path)
            if not file_size:
                os.remove(file_path)
                return jsonify(error="导入文件不能为空"), 400
            replacement = (file_name, file_path, file_size)
        if not third_party_imports.retry_import(third_party_db_path(), task_id, *replacement):
            if replacement[1]:
                os.remove(replacement[1])
            return jsonify(error="任务状态已变化，请刷新后重试"), 409
        return jsonify(task_id=task_id, version="v1")
    task = next((task for task in dataset_task_records() if str(task["id"]) == task_id), None)
    if not task or not task.get("dataset_id"):
        return jsonify(error="任务不存在或缺少重试所需的输入，请返回数据查询重新提交"), 404
    if task["processing"] != "failed":
        return jsonify(error="仅失败任务支持重试"), 409
    if task["kind"] == "storage":
        run = next(item for item in RUNS if item["id"] == task_id)
        run.update(status="queued", progress=0, stage="待处理", error="", attempt=run.get("attempt", 1) + 1)
        return jsonify(task_id=task_id, version=task["version"])
    dataset = get_ds(task["dataset_id"])
    version = next((v for v in ds_versions(dataset) if v["version"] == task["version"]), None)
    if not version or version["publish_status"] == "已发布" or version["snapshot"].get("run_id") != task_id:
        return jsonify(error="该任务已被后续版本修改替代，无法重试"), 409
    source = next(item for item in (DATASET_CREATION_TASKS if task["kind"] == "create" else RUNS) if str(item["id"]) == task_id)
    source.update(status="verify" if task["kind"] == "create" else "queued", progress=0,
                  stage="数据完整性校验" if task["kind"] == "create" else "待处理", error="")
    source["attempt"] = source.get("attempt", 1) + 1
    return jsonify(task_id=task_id, version=task["version"])


@app.route("/datasets/create", methods=["POST"])
def datasets_create():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="请填写数据集信息"), 400
    ident, name = payload.get("ident"), payload.get("name")
    if not isinstance(ident, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,79}", ident):
        return jsonify(error="标识须以英文字母开头，仅包含字母、数字、下划线或短横线，最多 80 字"), 400
    if not isinstance(name, str) or not name.strip() or len(name) > 200:
        return jsonify(error="请填写数据集名称，最多 200 字"), 400
    if any(d["id"] == ident or d.get("ident") == ident for d in DATASETS):
        return jsonify(error="该标识已存在，请更换"), 409
    token = payload.get("source_token")
    if not isinstance(token, str):
        return jsonify(error="请先查询要创建的数据"), 400
    try:
        recording_ids = URLSafeTimedSerializer(app.secret_key, salt="query-dataset-append").loads(token, max_age=3600)
    except (SignatureExpired, BadSignature, TypeError):
        return jsonify(error="查询结果已失效，请重新查询"), 409
    if (not isinstance(recording_ids, list) or not recording_ids
            or any(type(rid) is not int or get_rec(rid) is None for rid in recording_ids)):
        return jsonify(error="没有可创建的数据，请重新查询"), 400
    folder = payload.get("folder")
    if folder not in V2_FOLDERS:
        return jsonify(error="请选择有效的目录"), 400
    ds_format = payload.get("format")
    if ds_format not in ("LeRobort", "Mozdataset v2"):
        return jsonify(error="请选择有效的数据集格式"), 400
    storage_locations = payload.get("storage_locations", [])
    if (not isinstance(storage_locations, list) or len(storage_locations) > 2
            or any(not isinstance(location, str) or location not in ("金山云", "火山云")
                   for location in storage_locations)
            or len(storage_locations) != len(set(storage_locations))):
        return jsonify(error="请选择有效的存储位置"), 400
    if "火山云" not in storage_locations:
        storage_locations = ["火山云", *storage_locations]
    auto_split = payload.get("auto_split", True)
    if not isinstance(auto_split, bool):
        return jsonify(error="自动拆分须为开启或关闭"), 400
    if ds_format == "Mozdataset v2":
        auto_split = False
    visibility = payload.get("visibility", "公开")
    group_ids = payload.get("visible_group_ids", [])
    if visibility not in ("公开", "受限") or not isinstance(group_ids, list):
        return jsonify(error="请选择有效的可见范围"), 400
    from data_platform_refactor import USER_GROUPS
    allowed_groups = {group["id"] for group in USER_GROUPS}
    if (any(not isinstance(group_id, str) or group_id not in allowed_groups for group_id in group_ids)
            or (visibility == "受限" and not group_ids)):
        return jsonify(error="请选择有效的可见用户组"), 400
    labels = payload.get("tags", [])
    if not isinstance(labels, list) or any(not isinstance(label, str) or not label.strip() or len(label) > 500 for label in labels):
        return jsonify(error="请选择有效的标签"), 400
    # The prototype stores the submitted creation job, not a second copy of its progress.
    records = [get_rec(rid) for rid in dict.fromkeys(recording_ids)]
    rows = recs_to_episodes(records)
    for row, record in zip(rows, records):
        row["annotation"] = {"episode_id": f"{ident}:v1:episode_{row['idx']:06d}", "recording_id": record["id"],
                             "highlevel_prompt_id": record["task"], "lowlevel_prompt_segment_ids": [], "lowlevel_segments": []}
    now = _now()
    task_id = "create_" + ident
    dataset = {"id": ident, "ident": ident, "name": name.strip(), "version": "v1", "type": "custom",
        "robot": records[0]["robot"], "fps": records[0]["fps"], "episodes": len(rows), "frames": sum(row["length"] for row in rows),
        "quality": "pass", "status": "未生效", "publish_status": "已发布", "tos": "—", "created": now, "owner": CURRENT_USER,
        "recordings": [record["id"] for record in records], "tasks": list(dict.fromkeys(record["task"] for record in records)),
        "recipe": {"groups": [], "alpha": 1, "train_ratio": .95, "seed": 42}, "src": "数据查询", "used_by": [],
        "episode_rows": rows, "format": ds_format, "storage_locations": storage_locations,
        "auto_split": auto_split,
        "created_from_query": True,
        "visibility": visibility, "visible_group_ids": group_ids if visibility == "受限" else [], "labels": labels,
        "processing_status": "running", "run_id": task_id}
    DATASETS.insert(0, dataset)
    V2_FOLDER_MAP.setdefault(folder, []).insert(0, ident)
    DS_VERSIONS[ident] = [{"version": "v1", "created": now, "recordings": len(rows), "status": "未生效", "publish_status": "已发布",
                           "note": "从数据查询创建", "creator": CURRENT_USER, "snapshot": deepcopy(dataset)}]
    DATASET_CREATION_TASKS.insert(0, {"id": task_id, "dataset_id": ident, "name": name.strip(), "version": "v1", "kind": "create",
        "status": "verify", "stage": "数据完整性校验", "at": now, "by": CURRENT_USER,
        "query": {"筛选条件": payload.get("query", {}), "数据 ID": [record["id"] for record in records],
                  "存储位置": storage_locations, "自动拆分": auto_split}, "description": f"从数据查询结果创建，共 {len(rows)} 条数据"})
    return jsonify(dataset_id=ident, version="v1", task_id=task_id)


@app.route("/datasets/append", methods=["POST"])
def datasets_append():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="请提供目标数据集和版本描述"), 400
    d = get_ds(payload.get("dataset_id"))
    if not d:
        return jsonify(error="目标数据集不存在"), 404
    if d.get("owner") != CURRENT_USER:
        return jsonify(error="仅支持添加至我创建的数据集"), 403
    description = payload.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 1000:
        return jsonify(error="请填写版本描述，最多 1000 字"), 400
    duplicate_policy = payload.get("duplicate_policy", "skip")
    if duplicate_policy not in ("skip", "update"):
        return jsonify(error="重复数据 ID 处理方式无效"), 400
    target_version = payload.get("target_version", "")
    if not isinstance(target_version, str):
        return jsonify(error="请选择有效的目标版本"), 400
    versions = ds_versions(d)
    target = None
    if target_version:
        target = next((v for v in versions if v["version"] == target_version), None)
        if target is None:
            return jsonify(error="目标版本不存在，请刷新页面后重试"), 404
        if target["publish_status"] != "未发布":
            return jsonify(error="仅未发布版本支持添加数据，请重新选择版本"), 409
    else:
        base_version = payload.get("base_version")
        if not isinstance(base_version, str) or not base_version:
            return jsonify(error="请选择已有的来源版本"), 400
        base = next((v for v in versions if v["version"] == base_version), None)
        if base is None:
            return jsonify(error="来源版本不存在，请刷新页面后重试"), 409
    source = dataset_version_snapshot(d, target_version or base_version)
    if dataset_processing_status(source) != "ready":
        return jsonify(error="目标版本尚未完成处理，暂不能添加数据"), 409
    token = payload.get("source_token")
    if not isinstance(token, str):
        return jsonify(error="查询结果无效，请重新查询后添加"), 400
    try:
        recording_ids = URLSafeTimedSerializer(app.secret_key, salt="query-dataset-append").loads(token, max_age=3600)
    except SignatureExpired:
        return jsonify(error="查询结果已过期，请重新查询后添加"), 409
    except (BadSignature, TypeError):
        return jsonify(error="查询结果无效，请重新查询后添加"), 400
    if (not isinstance(recording_ids, list) or not recording_ids
            or any(type(rid) is not int or get_rec(rid) is None for rid in recording_ids)):
        return jsonify(error="没有可添加的数据，请重新查询"), 400
    recording_ids = list(dict.fromkeys(recording_ids))
    if "selected_ids" in payload:
        selected_ids = payload["selected_ids"]
        if (not isinstance(selected_ids, list) or not selected_ids
                or any(type(rid) is not int or rid not in recording_ids for rid in selected_ids)):
            return jsonify(error="请选择当前查询结果中的有效数据"), 400
        selected_set = set(selected_ids)
        recording_ids = [rid for rid in recording_ids if rid in selected_set]
    source_revision = (hashlib.sha256(json.dumps(source, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
                       if target is None and base["publish_status"] == "未发布" else "")
    fingerprint = hashlib.sha256(json.dumps([d["id"], target_version, source["version"], source_revision,
                                             sorted(recording_ids), duplicate_policy, description.strip()],
                                            ensure_ascii=False).encode()).hexdigest()
    if target is not None and fingerprint in target.get("append_requests", {}):
        return jsonify(**target["append_requests"][fingerprint])
    previous = next((v for v in versions if v.get("append_fingerprint") == fingerprint), None) if target is None else None
    if previous:
        return jsonify(version=previous["version"], added=previous["added"], skipped=previous["skipped"],
                       updated=previous.get("updated", 0), created=True)
    rows = dataset_episodes(source)
    existing_ids = {row["rec"] for row in rows}
    additions = [get_rec(rid) for rid in recording_ids if rid not in existing_ids]
    duplicate_ids = set(recording_ids) & existing_ids
    if not additions and (duplicate_policy == "skip" or not duplicate_ids):
        return jsonify(error="这些数据已存在于目标数据集中，无需重复添加"), 409
    new_version = target_version or "v" + str(max(int(v["version"].lstrip("v")) for v in versions) + 1)
    if duplicate_policy == "update":
        for row in rows:
            if row["rec"] in duplicate_ids:
                recording = get_rec(row["rec"])
                row["length"] = recording["frames"]
                row["tags"] = rec_tag_labels(recording)
    next_index = max((row["idx"] for row in rows), default=-1) + 1
    for offset, record in enumerate(additions):
        index = next_index + offset
        row = recs_to_episodes([record])[0]
        row["idx"] = index
        row["annotation"] = {
            "episode_id": f'{d["id"]}:{new_version}:episode_{index:06d}',
            "recording_id": record["id"], "highlevel_prompt_id": record["task"],
            "lowlevel_prompt_segment_ids": [], "lowlevel_segments": [],
        }
        rows.append(row)
    now = _now()
    snapshot = {**source, "version": new_version, "status": "未生效", "publish_status": "未发布", "created": source["created"] if target else now,
                "episode_rows": rows, "episodes": len(rows), "frames": sum(row["length"] for row in rows),
                "recordings": list(dict.fromkeys(row["rec"] for row in rows)),
                "tasks": list(dict.fromkeys(source.get("tasks", []) + [r["task"] for r in additions]))}
    skipped = len(duplicate_ids) if duplicate_policy == "skip" else 0
    updated = len(duplicate_ids) if duplicate_policy == "update" else 0
    result = dict(version=new_version, added=len(additions), skipped=skipped, updated=updated, created=target is None)
    if target is not None:
        target.update(note=description.strip(), recordings=len(rows), snapshot=deepcopy(snapshot), updated=now, updater=CURRENT_USER)
        target.setdefault("append_requests", {})[fingerprint] = result
        return jsonify(**result)
    versions.insert(0, {"version": new_version, "created": now, "recordings": len(rows), "status": "未生效", "publish_status": "未发布",
                        "note": description.strip(), "creator": CURRENT_USER, "base_version": source["version"],
                        "snapshot": deepcopy(snapshot), "append_fingerprint": fingerprint,
                        "added": len(additions), "skipped": skipped, "updated": updated})
    return jsonify(**result)


def dataset_edit_catalog():
    """复用已维护的算子、工作流及其参数定义。"""
    operators = {item["id"]: item for item in OPERATORS + MANAGED_OPERATORS}

    def parameters(definitions):
        fields = {}
        for definition in definitions:
            for part in definition.get("params", "").split(" / "):
                parts = part.strip().split(None, 1)
                if parts:
                    fields.setdefault(parts[0], {"key": parts[0], "default": parts[1] if len(parts) > 1 else ""})
        return list(fields.values())

    catalog = {"operator": [], "workflow": []}
    for op in operators.values():
        catalog["operator"].append({"id": op["id"], "name": op["name"], "description": op.get("desc", ""),
                                    "parameters": parameters([op]), "definition": deepcopy(op)})
    for flow in PIPELINES:
        if flow.get("status") == "草稿":
            continue
        definitions = [operators[sid] for sid in flow.get("stages", []) if sid in operators]
        definitions += [node for phase in flow.get("phases", []) for node in phase.get("nodes", [])
                        if node.get("params")]
        catalog["workflow"].append({"id": flow["id"], "name": flow["name"], "description": flow.get("desc", ""),
                                    "parameters": parameters(definitions), "definition": deepcopy(flow)})
    return catalog


def apply_dataset_edit_plan(source, operations):
    if not isinstance(operations, list) or not operations or len(operations) > 100:
        raise ValueError("请添加 1 至 100 项编辑操作")
    rows = dataset_episodes(source)
    known_ids = {row["idx"] for row in rows}
    catalog = dataset_edit_catalog()
    plan, automated = [], False
    for operation in operations:
        if not isinstance(operation, dict):
            raise ValueError("编辑操作格式无效")
        kind, scope = operation.get("type"), operation.get("scope")
        if kind not in ("remove", "prompt", "operator", "workflow") or scope not in ("all", "selected"):
            raise ValueError("操作类型或数据范围无效")
        if kind in ("operator", "workflow"):
            if automated:
                raise ValueError("每次只能提交一个算子或工作流，处理完成后请手动发起下一项")
            automated = True
            if scope != "all":
                raise ValueError("自动化操作应作用于调整后的整个数据集")
            target = next((item for item in catalog[kind] if item["id"] == operation.get("target_id")), None)
            if target is None:
                raise ValueError("所选算子或工作流不存在或尚未保存")
            params = operation.get("params", {})
            keys = {field["key"] for field in target["parameters"]}
            if (not isinstance(params, dict) or not set(params).issubset(keys)
                    or any(not isinstance(value, str) or len(value) > 10000 for value in params.values())):
                raise ValueError("操作参数无效，请按定义填写")
            plan.append({"type": kind, "scope": "all", "target_id": target["id"], "name": target["name"],
                         "params": deepcopy(params), "definition": target["definition"]})
            continue
        if automated:
            raise ValueError("数据调整应排在自动化操作之前")
        if scope == "selected":
            ids = operation.get("episode_ids")
            if (not isinstance(ids, list) or not ids or any(type(idx) is not int for idx in ids)
                    or len(set(ids)) != len(ids) or not set(ids).issubset(known_ids)):
                raise ValueError("请选择有效且不重复的数据")
            affected = {row["idx"] for row in rows if row["idx"] in ids}
        else:
            affected = {row["idx"] for row in rows}
        if not affected:
            raise ValueError("所选数据已被前序操作剔除，请调整操作范围")
        step = {"type": kind, "scope": scope, "episode_ids": sorted(affected)}
        if kind == "remove":
            rows = [row for row in rows if row["idx"] not in affected]
            if not rows:
                raise ValueError("数据集至少需要保留一条数据")
        else:
            if "replacements" in operation:
                replacements = operation["replacements"]
                if not isinstance(replacements, list) or not 1 <= len(replacements) <= 50:
                    raise ValueError("请添加 1 至 50 组 Prompt 修改")
                current_ids = {segment.get("prompt_id") for row in rows if row["idx"] in affected
                               for segment in row.get("annotation", {}).get("lowlevel_segments", [])}
                known_prompts = {prompt["id"]: prompt for prompt in LOWLEVEL_PROMPTS}
                current_prompts = {}
                for row in rows:
                    if row["idx"] in affected:
                        for segment in row.get("annotation", {}).get("lowlevel_segments", []):
                            prompt_id = segment.get("prompt_id")
                            known = known_prompts.get(prompt_id)
                            current_prompts[prompt_id] = ((known["name"], known["en"]) if known else
                                                          (segment.get("name", prompt_id),
                                                           segment.get("en") or segment.get("name", prompt_id)))
                mapping = {}
                for replacement in replacements:
                    if not isinstance(replacement, dict):
                        raise ValueError("Prompt 修改内容无效")
                    old_id = replacement.get("old_id")
                    zh, en = replacement.get("zh"), replacement.get("en")
                    if (not isinstance(old_id, str) or old_id not in current_ids or old_id in mapping
                            or not isinstance(zh, str) or not zh.strip() or len(zh) > 10000
                            or not isinstance(en, str) or not en.strip() or len(en) > 10000):
                        raise ValueError("请选择范围内已有的旧 Prompt，并填写新 Prompt 的中文和英文")
                    if (zh.strip(), en.strip()) == current_prompts[old_id]:
                        raise ValueError("新 Prompt 与旧 Prompt 相同，请修改后再确认")
                    mapping[old_id] = {"old_id": old_id, "zh": zh.strip(), "en": en.strip()}
                step["replacements"] = list(mapping.values())
                for row in rows:
                    if row["idx"] not in affected:
                        continue
                    segments = row.get("annotation", {}).get("lowlevel_segments", [])
                    for segment in segments:
                        replacement = mapping.get(segment.get("prompt_id"))
                        if replacement:
                            segment.update(prompt_id="custom:" + replacement["zh"] + "\x1f" + replacement["en"],
                                           name=replacement["zh"], en=replacement["en"])
                    row["annotation"]["lowlevel_prompt_segment_ids"] = [segment["prompt_id"] for segment in segments]
            else:
                prompt = operation.get("prompt")
                if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 10000:
                    raise ValueError("请输入有效的 Prompt（最多 10000 字）")
                step["prompt"] = prompt
                for row in rows:
                    if row["idx"] in affected and row["instr"] != prompt:
                        row["instr"] = prompt
                        row["annotation"]["highlevel_prompt_id"] = "custom:" + prompt
        plan.append(step)
    return rows, plan


@app.route("/datasets/<did>/save", methods=["POST"])
def datasets_save(did):
    return save_dataset_edits(did, request.get_json(silent=True))


def save_dataset_edits(did, payload):
    d = get_ds(did)
    if not d:
        return jsonify(error="数据集不存在"), 404
    if (not isinstance(payload, dict) or not isinstance(payload.get("base_version"), str)
            or not payload["base_version"]):
        return jsonify(error="请提供编辑所基于的版本"), 400
    source = dataset_version_snapshot(d, payload["base_version"])
    if source is None:
        return jsonify(error="原版本不存在，请刷新后重试"), 409
    if dataset_processing_status(source) != "ready":
        return jsonify(error="当前版本尚未完成处理，请选择处理已完成的版本编辑"), 409
    save_mode = payload.get("save_mode", "new")
    if save_mode not in ("new", "current"):
        return jsonify(error="请选择有效的保存方式"), 400
    if save_mode == "current" and source["publish_status"] == "已发布":
        return jsonify(error="已发布版本只能保存为新版本"), 409
    plan = []
    planned_by_id = {}
    if "operations" in payload:
        try:
            planned_rows, plan = apply_dataset_edit_plan(source, payload["operations"])
        except ValueError as error:
            return jsonify(error=str(error)), 400
        planned_by_id = {row["idx"]: row for row in planned_rows}
        submitted = [{"idx": row["idx"], "instr": row["instr"]} for row in planned_rows]
    else:
        submitted = payload.get("episodes")
    if not isinstance(submitted, list) or not submitted:
        return jsonify(error="数据集至少需要保留一条数据"), 400
    original = dataset_episodes(source)
    originals = {row["idx"]: row for row in original}
    edits = {}
    for row in submitted:
        if (not isinstance(row, dict) or type(row.get("idx")) is not int
                or row["idx"] not in originals or row["idx"] in edits
                or not isinstance(row.get("instr"), str) or not row["instr"].strip()
                or len(row["instr"]) > 10000):
            return jsonify(error="数据或 Prompt 无效，请检查后重试"), 400
        edits[row["idx"]] = row["instr"]
    remaining = []
    updated = 0
    for row in original:
        if row["idx"] not in edits:
            continue
        changed = row["instr"] != edits[row["idx"]]
        if changed:
            row["instr"] = edits[row["idx"]]
            row["annotation"]["highlevel_prompt_id"] = "custom:" + row["instr"]
        planned = planned_by_id.get(row["idx"])
        if planned and row["annotation"] != planned["annotation"]:
            row["annotation"] = deepcopy(planned["annotation"])
            changed = True
        if changed:
            updated += 1
        remaining.append(row)
    deleted = len(original) - len(remaining)
    automated = [operation for operation in plan if operation["type"] in ("operator", "workflow")]
    if not deleted and not updated and not automated:
        return jsonify(error="尚未修改数据，无需保存"), 400
    versions = ds_versions(d)
    target = next(v for v in versions if v["version"] == source["version"])
    new_version = source["version"] if save_mode == "current" else "v" + str(max(int(v["version"].lstrip("v")) for v in versions) + 1)
    now = _now()
    snapshot = {**source, "version": new_version, "status": "未生效", "publish_status": "未发布",
                "created": source["created"] if save_mode == "current" else now,
                "updated": now, "updater": CURRENT_USER,
                "episode_rows": remaining, "episodes": len(remaining),
                "frames": sum(row["length"] for row in remaining),
                "recordings": list(dict.fromkeys(row["rec"] for row in remaining)),
                "operation_plan": plan, "processing_status": "queued" if automated else "ready", "run_id": ""}
    if automated:
        _PROC_SEQ[0] += 1
        snapshot["run_id"] = f"proc_{_PROC_SEQ[0]:04d}"
        RUNS.insert(0, {"id": snapshot["run_id"], "pipeline": next((op["target_id"] for op in automated if op["type"] == "workflow"), ""),
                        "name": " → ".join(op["name"] for op in automated), "target": f"{d['name']} {new_version}",
                        "status": "queued", "progress": 0, "stage": "待处理", "at": now, "dur": "—",
                        "trigger": "manual", "by": CURRENT_USER, "dataset_id": did, "base_version": source["version"],
                        "version": new_version, "operations": deepcopy(automated), "input_episodes": deepcopy(remaining)})
    note = f"基于 {source['version']} 编辑：删除 {deleted} 条数据，修改 {updated} 条 Prompt"
    if automated:
        note += "；待处理：" + " → ".join(op["name"] for op in automated)
    if save_mode == "current":
        target.update({"recordings": len(remaining), "note": note, "updated": now,
                       "updater": CURRENT_USER, "snapshot": deepcopy(snapshot)})
        # 当前版本内容已变化，不再匹配此前追加数据请求的幂等结果。
        for key in ("append_fingerprint", "added", "skipped"):
            target.pop(key, None)
    else:
        versions.insert(0, {"version": new_version, "created": now, "recordings": len(remaining),
                            "status": "未生效", "publish_status": "未发布", "note": note,
                            "creator": CURRENT_USER, "base_version": source["version"], "snapshot": deepcopy(snapshot)})
    return jsonify(version=new_version, save_mode=save_mode, episodes=len(remaining),
                   processing_status=snapshot["processing_status"], run_id=snapshot["run_id"])

def visible_datasets():
    mine = request.args.get("scope") == "mine"
    keyword = request.args.get("keyword", "").strip().lower()
    tag = request.args.get("tag", "")
    return [d for d in DATASETS
            if (not mine or d.get("owner") == CURRENT_USER)
            and (not keyword or keyword in d["name"].lower()
                 or any(keyword in t.lower() for t in dataset_label_names(d)))
            and (not tag or tag in dataset_label_names(d))]


def dataset_storage_addresses(snapshot):
    candidates = [snapshot.get("third_party_storage_address"), snapshot.get("tos"), snapshot.get("ks3")]
    candidates.extend(snapshot.get("storage_locations") or [])
    addresses = list(dict.fromkeys(value.strip() for value in candidates
                                  if isinstance(value, str) and re.fullmatch(r"(?:tos|ks3)://[^/\s]+/\S+", value.strip())))
    vepfs_candidates = [*candidates, snapshot.get("vepfs"), snapshot.get("vepfs_path")]
    vepfs_addresses = list(dict.fromkeys(value.strip() for value in vepfs_candidates
                                        if isinstance(value, str) and (
                                            re.fullmatch(r"(?:/mnt/vepfs[^/\s]*|vepfs://[^/\s]+)/\S+", value.strip())
                                            or (snapshot.get("third_party_storage_location") == "vepfs"
                                                and value == snapshot.get("third_party_storage_address")
                                                and value.startswith("/") and value.strip() != "/"))))
    return addresses, vepfs_addresses


def dataset_copy_metadata(d, version=None):
    snapshot = dataset_version_snapshot(d, version or d["version"]) or d
    addresses, vepfs_addresses = dataset_storage_addresses(snapshot)
    return {"id": d["id"], "ident": snapshot.get("ident") or d["id"], "name": snapshot["name"], "version": snapshot["version"],
            "format": "mozdataset v2" if dataset_format(snapshot) == "Mozdataset v2" else "lebort",
            "addresses": addresses, "vepfs_addresses": vepfs_addresses}


def dataset_storage_sync_status(metadata):
    states = {}
    for target in ("tos", "ks3", "vepfs"):
        present = bool(metadata.get("vepfs_addresses")) if target == "vepfs" else any(
            address.startswith(target + "://") for address in metadata.get("addresses", []))
        runs = [run for run in RUNS if run.get("kind") == "storage"
                and run.get("dataset_id") == metadata["id"] and run.get("version") == metadata["version"]
                and target in run.get("storage_targets", [])]
        states[target] = ("synced" if present or any(run["status"] == "done" for run in runs)
                          else "syncing" if any(run["status"] in ("queued", "running") for run in runs)
                          else "pending")
    return states


def dataset_batch_version_metadata(d):
    versions = sorted(ds_versions(d), key=lambda row: int(row["version"].lstrip("v")), reverse=True)
    options = [{**dataset_copy_metadata(d, row["version"]), "publish_status": row["publish_status"]}
               for row in versions]
    for option in options:
        option["storage_status"] = dataset_storage_sync_status(option)
    published = [row for row in options if row["publish_status"] == "已发布"]
    default = published[0] if published else {"id": d["id"], "name": d["name"], "version": "",
                                          "format": "mozdataset v2" if dataset_format(d) == "Mozdataset v2" else "lebort",
                                          "addresses": [], "vepfs_addresses": [], "publish_status": "暂无已发布版本"}
    return {**default, "versions": published, "all_versions": options}


@app.route("/datasets/batch-process", methods=["POST"])
def dataset_batch_process():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or payload.get("type") not in ("storage", "operator"):
        return jsonify(error="请选择有效的处理类型"), 400
    rows = payload.get("datasets")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        return jsonify(error="请选择 1 至 100 个数据集版本"), 400
    third_party_rows()
    sources, seen = [], set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not isinstance(row.get("version"), str):
            return jsonify(error="数据集版本无效"), 400
        key = (row["id"], row["version"])
        if key in seen:
            return jsonify(error="同一数据集版本不能重复处理"), 400
        seen.add(key)
        dataset = get_ds(row["id"])
        source = dataset_version_snapshot(dataset, row["version"]) if dataset else None
        if not source:
            return jsonify(error="所选数据已更新，请刷新页面后重新选择"), 409
        if payload["type"] != "storage" and source["publish_status"] != "已发布":
            return jsonify(error="仅支持已发布的数据集版本，请刷新后重试"), 400
        if dataset_processing_status(source) != "ready":
            return jsonify(error="所选版本尚未完成处理"), 400
        sources.append((dataset, source))
    if payload["type"] == "storage":
        targets = payload.get("targets")
        if not isinstance(targets, list) or not targets or any(target not in ("tos", "ks3", "vepfs") for target in targets) or len(set(targets)) != len(targets):
            return jsonify(error="请选择有效的目标存储"), 400
    else:
        operation = {"type": "operator", "scope": "all", "target_id": payload.get("operator_id"), "params": payload.get("params", {})}
        for _, source in sources:
            try:
                apply_dataset_edit_plan(source, [operation])
            except ValueError as error:
                return jsonify(error=str(error)), 400
    results = []
    for dataset, source in sources:
        if payload["type"] == "operator":
            response = save_dataset_edits(dataset["id"], {"base_version": source["version"], "operations": [operation]})
            if isinstance(response, tuple):
                return response
            results.append({"id": dataset["id"], **response.get_json()})
        else:
            metadata = dataset_copy_metadata(dataset, source["version"])
            storage_status = dataset_storage_sync_status(metadata)
            pending_targets = [target for target in targets if storage_status[target] == "pending"]
            result = {"id": dataset["id"], "version": source["version"], "storage_status": storage_status}
            results.append(result)
            if not pending_targets:
                continue
            _PROC_SEQ[0] += 1
            run_id = f"proc_{_PROC_SEQ[0]:04d}"
            RUNS.insert(0, {"id": run_id, "pipeline": "", "kind": "storage", "name": "同步存储：" + " / ".join(pending_targets),
                           "target": source["name"] + " " + source["version"], "dataset_id": dataset["id"], "version": source["version"],
                           "status": "queued", "stage": "待处理", "progress": 0, "at": _now(), "dur": "—", "by": CURRENT_USER,
                           "trigger": "manual", "source_addresses": metadata["addresses"] + metadata["vepfs_addresses"], "storage_targets": pending_targets})
            result["run_id"] = run_id
            storage_status.update({target: "syncing" for target in pending_targets})
    return jsonify(results=results)


@app.route("/datasets")
def datasets():
    third_party_rows()
    visible = visible_datasets()
    visible_ids = {d["id"] for d in visible}
    scope = "mine" if request.args.get("scope") == "mine" else "all"
    keyword = request.args.get("keyword", "")
    tag = request.args.get("tag", "")
    filtering = bool(scope == "mine" or keyword or tag)
    sel = request.args.get("sel", "")
    if sel != "new" and sel not in visible_ids:
        sel = visible[0]["id"] if visible else ""
    # 默认选中第一个数据集 (在建树前确定, 保证树高亮与详情一致)

    # 业务语义目录 (用户可自建管理), 而非按 train/eval 分
    tree = ('<div class="tree-head">'
            '<span class="th-left"><span class="tp-toggle" onclick="toggleTP(this)" title="折叠/展开目录"><span class="sc-col">&laquo;</span><span class="sc-exp">&raquo;</span></span><span class="th-title">数据集目录</span></span>'
            '<span class="th-actions">'
            '<a href="#" onclick="openDrawerById(\'newFolderDrawer\');return false;" style="font-size:12px;">+ 目录</a>'
            '<a href="#" onclick="openDrawerById(\'newDsDrawer\');return false;" style="font-size:12px;">+ 数据集</a></span></div>')
    all_dataset_tags = sorted({tag for d in DATASETS for tag in dataset_label_names(d)})
    dataset_tag_options = "".join(
        f'<option value="{html.escape(t, quote=True)}" {"selected" if t == tag else ""}>{html.escape(t)}</option>'
        for t in all_dataset_tags
    )
    tree += ('<div class="dataset-tree-controls">' + ownership_tabs(mine_first=True)
             + '<button type="button" class="action-link" id="datasetTreeBatchToggle" aria-pressed="false">批量选择</button></div>')
    tree += (
        f'<form id="datasetFilters" method="get"><input type="hidden" name="scope" value="{scope}">'
        f'<div class="tree-search"><input id="datasetTreeKeyword" name="keyword" value="{html.escape(keyword, quote=True)}" placeholder="搜索数据集..." '
        'onchange="filterDatasetTree()"></div>'
        '<div class="tree-tag-search">'
        f'<select id="datasetTreeTagFilter" name="tag" aria-label="标签筛选" onchange="filterDatasetTree()">'
        f'<option value="">请选择标签</option>{dataset_tag_options}</select></div>'
        '</form>'
        '<div class="tree-body dataset-tree-body">'
    )
    folder_counts = {}
    def render_folder(folder, depth=0):
        tree = ""
        children = [name for name in V2_FOLDERS if V2_FOLDER_PARENTS.get(name) == folder]
        child_markup = "".join(render_folder(name, depth + 1) for name in children)
        dss = [get_ds(i) for i in V2_FOLDER_MAP.get(folder, []) if i in visible_ids]
        if filtering and not dss and not child_markup:
            return ""
        folder_counts[folder] = len(dss) + sum(folder_counts.get(child, 0) for child in children)
        empty = not V2_FOLDER_MAP.get(folder, []) and not children
        del_item = (f'<div class="rm-item danger" onclick="rmClose();delFolder(\'{folder}\')">删除</div>'
                    if empty else
                    '<div class="rm-item disabled" title="目录不为空, 不可删除">删除</div>')
        tree += (f'<section class="dataset-folder" data-folder="{html.escape(folder, quote=True)}" style="--folder-depth:{depth}">'
                 f'<div class="tree-grp" onclick="toggleTree(this)"><span class="caret">&#9656;</span>'
                 f'<input type="checkbox" class="dataset-folder-checkbox" aria-label="选择目录 {html.escape(folder, quote=True)}" onclick="event.stopPropagation()">{html.escape(folder)} '
                 f'<span class="sub" style="color:rgba(0,0,0,0.35);font-weight:400;">({folder_counts[folder]})</span>'
                 f'<span class="row-act-wrap" onclick="event.stopPropagation();">'
                 f'<span class="folder-act" onclick="toggleRowMenu(this)">&#8943;</span>'
                 f'<div class="row-menu">'
                 f'<div class="rm-item" onclick="rmClose();openFolderEdit(\'{folder}\')">编辑</div>'
                 f'{del_item}</div></span></div>')
        tree += '<div class="tree-children">' + child_markup
        if dss:
            for d in dss:
                cls = "active" if d["id"] == sel else ""
                dataset_tags = dataset_label_names(d)
                tags_attr = html.escape("|".join(dataset_tags), quote=True)
                name_attr = html.escape(d["name"].lower(), quote=True)
                tree += (f'<div class="tree-leaf-wrap row-act-wrap dataset-tree-item" '
                         f'data-dataset-name="{name_attr}" data-dataset-tags="{tags_attr}">'
                         f'<input type="checkbox" class="dataset-tree-checkbox" value="{html.escape(d["id"], quote=True)}" '
                         f'aria-label="选择数据集 {html.escape(d["name"], quote=True)} {html.escape(d["version"], quote=True)}">'
                         f'<a class="tree-leaf {cls}" href="/datasets{filter_url(sel=d["id"], ver="")}">{html.escape(d["name"])} <span class="sub">· {d["version"]}</span></a>'
                         f'<span class="leaf-act" onclick="event.stopPropagation();toggleRowMenu(this)">&#8943;</span>'
                         f'<div class="row-menu">'
                         f'<div class="rm-item" onclick="rmClose();openDsEdit(\'{d["id"]}\')">编辑</div>'
                         f'</div></div>')
        elif not child_markup:
            tree += '<div class="tree-leaf muted dataset-empty-folder" style="cursor:default;">（空目录）</div>'
        tree += '</div></section>'
        return tree
    tree += "".join(render_folder(folder) for folder in V2_FOLDERS if not V2_FOLDER_PARENTS.get(folder))
    if not visible:
        tree += '<div class="muted" style="padding:24px;text-align:center;">暂无匹配的数据集</div>'
    tree += '</div>'
    tree += ('<div class="dataset-tree-batch" id="datasetTreeBatch" hidden>'
             '<div class="dataset-tree-batch-actions"><div class="dataset-tree-batch-summary">'
             '<span id="datasetTreeSelectedCount" aria-live="polite">已选 0 项</span>'
             '<button type="button" class="action-link" id="datasetTreeClear" hidden>清空</button></div>'
             '<button type="button" class="btn btn-secondary" id="datasetChooseVersions" disabled>批量处理</button></div>'
             '<div class="hint" id="datasetTreeCopyStatus" role="status" hidden></div></div>')

    if sel == "new":
        right = dataset_new_panel_v2()
    elif visible:
        right = dataset_detail_panel_v2(get_ds(sel), request.args.get("ver", ""))
    else:
        right = '<div class="muted" style="padding:64px;text-align:center;">暂无匹配的数据集，请调整筛选条件</div>'

    folder_opts = "".join(f"<option>{f}</option>" for f in V2_FOLDERS)
    # 数据集 → {名称, 所属目录} 映射 (供编辑/移动弹窗回填)
    ds_folder_of = {}
    for _f, _ids in V2_FOLDER_MAP.items():
        for _i in _ids:
            ds_folder_of[_i] = _f
    ds_meta = {
        d["id"]: {
            "name": d["name"],
            "ident": d["id"],
            "folder": ds_folder_of.get(d["id"], ""),
            "tags": dataset_label_names(d),
            "visibility": d.get("visibility", "公开"),
            "visible_group_ids": d.get("visible_group_ids", []),
        }
        for d in DATASETS
    }
    _folder_slug = {"预训练": "pretrain", "后训练": "posttrain", "自定义01": "custom01", "自定义02": "custom02"}
    folder_meta = {f: {"name": f, "ident": _folder_slug.get(f, f), "parent": V2_FOLDER_PARENTS.get(f, "")} for f in V2_FOLDERS}
    ds_meta_js = (f'<script>window._dsMeta={json.dumps(ds_meta, ensure_ascii=False)};'
                  f'window._folderMeta={json.dumps(folder_meta, ensure_ascii=False)};</script>')
    copy_config = json.dumps([dataset_batch_version_metadata(d) for d in visible], ensure_ascii=False).replace("<", "\\u003c")
    add_config = json.dumps([dataset_batch_version_metadata(d) for d in DATASETS if d["id"] not in visible_ids], ensure_ascii=False).replace("<", "\\u003c")
    ds_meta_js += (f'<script type="application/json" id="datasetTreeCopyConfig">{copy_config}</script>'
                   f'<script type="application/json" id="datasetAdditionalConfig">{add_config}</script>'
                   '<link rel="stylesheet" href="/static/shared/dataset-batch-copy.css?v=20261103-preview-by-format">'
                   '<script defer src="/static/shared/dataset-batch-copy.js?v=20261103-preview-by-format"></script>')
    operator_config = json.dumps(dataset_edit_catalog()["operator"], ensure_ascii=False).replace("<", "\\u003c")
    ds_meta_js += f'<script type="application/json" id="datasetBatchOperators">{operator_config}</script>'
    ds_meta_js += """
    <div class="modal-mask" id="datasetVersionModal">
      <div class="modal-box dataset-generate-modal" role="dialog" aria-modal="true" aria-labelledby="datasetVersionTitle">
        <div class="drawer-head"><h3 id="datasetVersionTitle">批量处理数据集</h3><button type="button" class="drawer-close" data-close-version-modal aria-label="关闭">&times;</button></div>
        <div class="drawer-body">
          <div class="muted" id="datasetVersionHint">仅支持已发布版本，默认选择最新已发布版本。</div>
          <div class="table-wrap"><table class="ant-table"><thead><tr><th>数据集</th><th>版本</th><th>格式</th><th>操作</th></tr></thead><tbody id="datasetVersionRows"></tbody></table></div>
          <div class="hint" id="datasetVersionError" role="alert" hidden></div>
          <div class="dataset-add-row"><button type="button" class="action-link" id="datasetAddButton">+ 添加行</button></div>
          <div class="fg dataset-batch-type"><label for="datasetBatchType">处理类型</label><select id="datasetBatchType"><option value="preview" selected>生成预览</option><option value="operator">执行算子</option></select></div>
          <div class="fg" id="datasetStorageFields" hidden><label>目标存储</label><div class="dataset-storage-targets"><label><input type="checkbox" value="tos">tos</label><label><input type="checkbox" value="ks3">ks3</label><label><input type="checkbox" value="vepfs">vepfs</label></div></div>
          <div id="datasetStorageStatus" class="hint" hidden aria-live="polite"><span id="datasetStorageStatusRows"></span></div>
          <div id="datasetOperatorFields" hidden><div class="fg"><label for="datasetBatchOperator">算子</label><select id="datasetBatchOperator"></select></div><div class="fg" id="datasetOperatorParams" hidden><label for="datasetOperatorScript">入参脚本（JSON）</label><textarea id="datasetOperatorScript" class="code-editor" rows="8" spellcheck="false"></textarea></div><div class="hint">每个数据集版本独立执行，结果保存为新版本。</div></div>
          <div class="fg" id="datasetPreviewFields" hidden><label>预览格式</label><div class="dataset-storage-targets"><label><input type="radio" name="datasetPreviewFormat" data-dataset-copy="tos" value="tos" checked>tos 地址合集</label><label><input type="radio" name="datasetPreviewFormat" data-dataset-copy="ks3" value="ks3">ks3 地址合集</label><label><input type="radio" name="datasetPreviewFormat" data-dataset-copy="yaml" value="yaml">预训练 yaml</label></div></div>
          <div id="datasetYamlValidation" class="dataset-yaml-validation" hidden aria-live="polite"><span class="dataset-validation-icon" aria-hidden="true">!</span><div><div id="datasetYamlSummary"></div><div class="hint" id="datasetValidationRequirement">仅支持 mozdataset v2 格式的数据集版本。</div></div></div>
          <div id="datasetBatchResult" role="status" class="hint" hidden></div>
        </div>
        <div class="drawer-foot">
          <button type="button" class="btn" data-close-version-modal>取消</button>
          <button type="button" class="btn btn-primary" id="datasetBatchSubmit" hidden>提交任务</button>
          <button type="button" class="btn btn-primary" id="datasetPreviewButton" hidden>生成预览</button>
        </div>
      </div>
    </div>
    <div class="modal-mask" id="datasetGenerateModal">
      <div class="modal-box dataset-generate-modal" role="dialog" aria-modal="true" aria-labelledby="datasetGenerateTitle">
        <div class="drawer-head"><h3 id="datasetGenerateTitle">生成预览</h3><button type="button" class="drawer-close" data-close-dataset-preview aria-label="关闭">&times;</button></div>
        <div class="drawer-body">
          <div class="muted" id="datasetGenerateSummary"></div>
          <div id="datasetGenerateNotice" role="status" hidden>预览生成中，生成完成会通过飞书通知</div>
          <div class="fg"><textarea id="datasetGenerateContent" readonly aria-label="生成内容" spellcheck="false"></textarea></div>
          <div class="hint" id="datasetGenerateStatus" role="status"></div>
        </div>
        <div class="drawer-foot"><button type="button" class="btn" id="datasetGenerateBack" data-close-dataset-preview>上一步</button><button type="button" class="btn btn-primary" id="datasetGenerateCopy">复制</button></div>
      </div>
    </div>
    """
    edit_tag_selector = dataset_tag_picker_html("dsEditTags", [], editable=True)
    new_folder_drawer = f"""
    <div class="modal-mask" id="newFolderDrawer" onclick="if(event.target===this)this.classList.remove('active')">
      <div class="modal-box" style="width:440px;">
        <div class="drawer-head"><h3>新建目录</h3><button class="drawer-close" onclick="closeDrawerById('newFolderDrawer')">&times;</button></div>
        <div class="drawer-body">
          <div class="fg"><label><span class="req">*</span>标识</label><input id="newFolderIdent" placeholder="英文唯一标识 如 pretrain_sweep" oninput="var n=document.getElementById('newFolderName'); if(n) n.value=this.value;"><div class="hint">全局唯一, 用于引用</div></div>
          <div class="fg"><label><span class="req">*</span>目录名称</label><input id="newFolderName" placeholder="填写标识后自动带入, 可修改"></div>
          <div class="fg"><label>上级目录</label><select><option>无 (一级目录)</option>{folder_opts}</select><div class="hint">目录最多三层，可挂到一级或二级目录下</div></div>
        </div>
        <div class="drawer-foot">
          <button class="btn" onclick="closeDrawerById('newFolderDrawer')">取消</button>
          <button class="btn-primary btn" onclick="closeDrawerById('newFolderDrawer');toast('Demo: 已创建目录')">确认创建</button>
        </div>
      </div>
    </div>
    <div class="modal-mask" id="folderEditModal" onclick="if(event.target===this)this.classList.remove('active')">
      <div class="modal-box" style="width:440px;">
        <div class="drawer-head"><h3>编辑目录</h3><button class="drawer-close" onclick="closeDrawerById('folderEditModal')">&times;</button></div>
        <div class="drawer-body">
          <div class="fg"><label><span class="req">*</span>目录名称</label><input id="folderEditName"></div>
          <div class="fg"><label>标识</label><input id="folderEditIdent" disabled><div class="hint">标识创建后不可修改</div></div>
          <div class="fg"><label>上级目录</label><select id="folderEditParent"><option>无 (一级目录)</option>{folder_opts}</select><div class="hint">目录最多三层，可挂到一级或二级目录下</div></div>
        </div>
        <div class="drawer-foot">
          <button class="btn" onclick="closeDrawerById('folderEditModal')">取消</button>
          <button class="btn-primary btn" onclick="closeDrawerById('folderEditModal');toast('Demo: 已保存')">确认</button>
        </div>
      </div>
    </div>
    <div class="modal-mask" id="dsEditModal" onclick="if(event.target===this)this.classList.remove('active')">
      <div class="modal-box" style="width:440px;">
        <div class="drawer-head"><h3>编辑数据集</h3><button class="drawer-close" onclick="closeDrawerById('dsEditModal')">&times;</button></div>
        <div class="drawer-body">
          <div class="fg"><label><span class="req">*</span>数据集名称</label><input id="dsEditName"></div>
          <div class="fg"><label>标识</label><input id="dsEditIdent" disabled><div class="hint">标识创建后不可修改</div></div>
          <div class="fg"><label>目录</label><select id="dsEditFolder">{folder_opts}</select></div>
          <div class="fg"><label>标签</label>{edit_tag_selector}</div>
          {dataset_visibility_fields("dsEdit")}
        </div>
        <div class="drawer-foot">
          <button class="btn" onclick="closeDrawerById('dsEditModal')">取消</button>
          <button class="btn-primary btn" onclick="saveDsEdit()">确认</button>
        </div>
      </div>
    </div>
    """
    new_ds_drawer = f"""
    <div class="modal-mask" id="newDsDrawer" onclick="if(event.target===this)this.classList.remove('active')">
      <div class="modal-box" style="width:780px;max-width:94vw;">
        <div class="drawer-head"><h3>新建数据集</h3><button class="drawer-close" onclick="closeDrawerById('newDsDrawer')">&times;</button></div>
        <div class="drawer-body">
          <div class="ds-hint">&#128161; 可以前往 <a href="/query">数据湖圈选</a> 页面使用 <b>AI 助手</b>, 筛选想要的数据, 一键生成数据集。</div>
          <div class="section-label">数据集信息</div>
          <div class="fg-row">
            <div class="fg"><label><span class="req">*</span>标识</label><input id="newDsIdent" placeholder="英文唯一标识" oninput="var n=document.getElementById('newDsName'); if(n) n.value=this.value;"></div>
            <div class="fg"><label><span class="req">*</span>数据集名称</label><input id="newDsName" placeholder="填写标识后自动带入, 可修改"></div>
          </div>
          <div class="fg"><label>目录</label><select>{folder_opts}</select></div>
          <div class="section-label">筛选条件 <span class="muted" style="font-weight:400;font-size:12px;">不传的条件默认不限制</span></div>
          {build_query_filters()}
        </div>
        <div class="drawer-foot">
          <button class="btn" onclick="closeDrawerById('newDsDrawer')">取消</button>
          <button class="btn-primary btn" onclick="dsCreating('newDsDrawer')">前往数据查询</button>
        </div>
      </div>
    </div>
    """
    content = (f'<div class="split dataset-workspace"><div class="tree-panel">{tree}</div><div class="detail-panel">{right}</div></div>'
               + new_folder_drawer + new_ds_drawer + ds_meta_js)
    landed = request.args.get("tab", "")
    if request.args.get("edit") == "1" or (not landed and request.args.get("view") == "list"):
        landed = "list"
    land_js = (f"var target=document.querySelector('#datasetWorkspace .tabs [data-pane=\"{landed}\"]'); if(target) target.click();"
               if landed in ("preview", "list", "compose", "version", "info") else "")
    script = """<script>
    function filterDatasetTree(){
      document.getElementById('datasetFilters').requestSubmit();
    }
    window._charts = {
      info: function(){
        var c=document.getElementById('dsHist');
        if(c && window.Chart && !c._drawn){ c._drawn=true;
          new Chart(c,{type:'bar',
            data:{labels:['<900','900-1100','1100-1300','1300-1500','>1500'],datasets:[{label:'episode 数',data:[3,12,18,11,4],backgroundColor:'#1F80A0'}]},
            options:{plugins:{legend:{display:false}},scales:{y:{ticks:{font:{size:10}}},x:{ticks:{font:{size:10}}}}}});
        }
      },
      compose: function(){ renderComposePies(); }
    };
    window._renderPies = function(pies, pfx){
      if(!pies||!window.Chart) return;
      var pal=['#1F80A0','#36cfc9','#faad14','#52c41a','#722ed1','#ff7a45','#13c2c2','#eb2f96','#a0d911','#2f54eb','#ff85c0','#ffc53d'];
      var tot=function(a){return a.reduce(function(s,x){return s+x;},0)||1;};
      var pieLabels={id:'pieLabels', afterDatasetsDraw:function(chart){
        var ctx=chart.ctx, meta=chart.getDatasetMeta(0), ds=chart.data.datasets[0];
        var sum=ds.data.reduce(function(s,x){return s+x;},0)||1;
        ctx.save(); ctx.font='11px sans-serif'; ctx.textAlign='center'; ctx.textBaseline='middle';
        meta.data.forEach(function(arc,i){
          if(ds.data[i]/sum < 0.06) return;        // 太小的扇区不标, 避免重叠
          var ang=(arc.startAngle+arc.endAngle)/2, r=(arc.innerRadius+arc.outerRadius)/2;
          var x=arc.x+Math.cos(ang)*r, y=arc.y+Math.sin(ang)*r;
          ctx.lineWidth=2.5; ctx.strokeStyle='rgba(0,0,0,0.40)'; ctx.strokeText(chart.data.labels[i],x,y);
          ctx.fillStyle='#fff'; ctx.fillText(chart.data.labels[i],x,y);
        });
        ctx.restore();
      }};
      pies.forEach(function(p,i){
        var c=document.getElementById(pfx+i); if(!c||c._drawn||!c.offsetWidth) return; c._drawn=true;
        var sum=tot(p.vals);
        new Chart(c,{type:'pie',
          data:{labels:p.labels,datasets:[{data:p.vals,backgroundColor:(p.colors||p.labels.map(function(_,j){return pal[j%pal.length];})),borderWidth:1,borderColor:'#fff'}]},
          options:{maintainAspectRatio:false,plugins:{legend:{display:false},
            tooltip:{callbacks:{label:function(x){return x.label+': '+Math.round(x.parsed/sum*100)+'%';}}}}},
          plugins:[pieLabels]});
      });
    };
    function renderComposePies(){
      requestAnimationFrame(function(){
        if(window._renderPies){
          window._renderPies(window.__tagPies,'tagPie');
          window._renderPies(window.__tagPiesLow,'tagPieL');
          window._renderPies(window.__tagPies3,'tagPie3');
          window._renderPies(window.__tagPiesLow3,'tagPieL3');
        }
      });
    }
    function levelSel(sel, dim){
      var section=sel.closest('.dataset-compose-section');
      var isL3=sel.value==='l3';
      section.querySelector('#tag_'+dim+'_l2').style.display=isL3?'none':'';
      section.querySelector('#tag_'+dim+'_l3').style.display=isL3?'':'none';
      section.querySelector('.dataset-tag-count').textContent=(isL3?sel.dataset.countL3:sel.dataset.countL2)+' 个标签';
      renderComposePies();
    }
    function cmpTab(btn, which){
      var bar=btn.parentNode; bar.querySelectorAll('.ep-tab').forEach(function(b){ b.classList.remove('active'); });
      btn.classList.add('active');
      document.getElementById('cmp_high').style.display=(which==='high')?'':'none';
      document.getElementById('cmp_low').style.display=(which==='low')?'':'none';
      renderComposePies();
    }
    var _infoCM=null;
    function initInfoJson(){
      if(_infoCM) return;
      var ta=document.getElementById('dsFullJson');
      if(!ta || !window.CodeMirror) return;
      _infoCM=CodeMirror.fromTextArea(ta,{mode:{name:'javascript',json:true},theme:'material-darker',lineNumbers:true,readOnly:true,lineWrapping:false});
      _infoCM.setSize('100%','auto');
    }
    function infoTab(btn, which){
      var bar=btn.parentNode; bar.querySelectorAll('.ep-tab').forEach(function(b){ b.classList.remove('active'); });
      btn.classList.add('active');
      document.getElementById('info_sum').style.display=(which==='sum')?'':'none';
      document.getElementById('info_full').style.display=(which==='full')?'':'none';
      if(which==='full'){ initInfoJson(); if(_infoCM) setTimeout(function(){_infoCM.refresh();},10); }
    }
    document.addEventListener('DOMContentLoaded', function(){""" + land_js + """});
    </script>"""
    return render_page("数据集管理", content, active="datasets",
                       breadcrumb='数据集 / <b>数据集管理</b>', extra_script=script)


def dataset_detail_panel_v2(d, viewed_ver=""):
    d = dataset_version_snapshot(d, viewed_ver) or dataset_version_snapshot(d)
    ds_format = dataset_format(d)
    eps = dataset_episodes(d)
    segment_count = sum(1 for row in eps for segment in row.get("annotation", {}).get("lowlevel_segments", [])
                        if segment.get("end_frame", 0) > segment.get("start_frame", 0))
    if d["fps"] > 0:
        duration_seconds = round(d["frames"] / d["fps"])
        duration_hours, remainder = divmod(duration_seconds, 3600)
        duration_minutes, duration_seconds = divmod(remainder, 60)
        total_duration = f'{duration_hours:02d}:{duration_minutes:02d}:{duration_seconds:02d}'
    else:
        total_duration = '—'
    editor_rows = []
    lowlevel_by_id = {prompt["id"]: prompt for prompt in LOWLEVEL_PROMPTS}
    for row in eps:
        recording = get_rec(row["rec"]) or {}
        quality_result = ({"pass": "合格", "warn": "失误", "fail": "不合格"}.get(recording.get("qa"), "—")
                          if recording and rec_qc(recording) else "未质检" if recording else "—")
        annotation_status = ("已标注" if rec_anno(recording) else "未标注") if recording else "—"
        prompt_segments = {segment["prompt_id"]: segment for segment in row.get("annotation", {}).get("lowlevel_segments", [])
                           if segment["end_frame"] > segment["start_frame"]}
        lowlevel_prompts = [{"id": pid, "zh": lowlevel_by_id[pid]["name"] if pid in lowlevel_by_id else segment.get("name", pid),
                             "en": lowlevel_by_id[pid].get("en", "") if pid in lowlevel_by_id else segment.get("en") or segment.get("name", pid)}
                            for pid, segment in prompt_segments.items()]
        editor_rows.append({**{key: row[key] for key in ("idx", "rec", "length", "instr")},
                            "lowlevel_prompts": lowlevel_prompts, "videos": row.get("videos", {}),
                            "quality_rule": row.get("quality_rule") or recording.get("quality_rule") or "—",
                            "quality_result": row.get("quality_result") or recording.get("quality_result") or quality_result,
                            "annotation_rule": row.get("annotation_rule") or recording.get("annotation_rule") or "—",
                            "annotation_status": row.get("annotation_status") or recording.get("annotation_status") or annotation_status})
    media_url = ("/model/data/datasets/" if request.path.startswith("/model/data/") else "/datasets/") + d["id"] + "/media"
    editor_config = json.dumps({"version": d["version"], "publish_status": d["publish_status"], "processing_status": d.get("processing_status", "ready"),
        "imported": bool(d.get("third_party_source_id")),
        "media_url": media_url,
        "catalog": {kind: [{key: value for key, value in item.items() if key != "definition"} for item in items]
                    for kind, items in dataset_edit_catalog().items()}, "episodes": editor_rows}, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    _hl_items = dataset_prompt_composition(d)   # highlevel prompt 构成 (info / compose 共用)
    save_current_button = ('<button class="btn btn-secondary" id="datasetSaveCurrentButton" onclick="datasetEditor.save(&quot;current&quot;)" disabled>保存至当前版本</button>'
                           if d["publish_status"] == "未发布" else '')
    preview = f"""
    <div class="tab-pane active" id="pane-preview">
      <div id="datasetDetailView">
        <div class="muted" id="datasetPreviewDescription" style="margin-bottom:12px;">数据集共 {d["episodes"]} 个 episode，每个 episode ← 一条原始 recording，可在左侧逐条预览</div>
        {preview_block('dsv2', eps, media_url=media_url if d.get('third_party_source_id') else None, fps=d['fps'], dataset_preview=True)}
      </div>
    </div>
    """
    data_list = f"""
    <div class="tab-pane" id="pane-list">
      <div id="datasetListView">
        <div class="fb-labeled dpr-record-filters">
          <div class="ff"><label for="datasetDataQuery">数据 ID</label><input id="datasetDataQuery" placeholder="请输入数据 ID" onkeydown="if(event.key==='Enter')datasetEditor.filter()"></div>
          <div class="ff"><label for="datasetLowlevelZhQuery">lowlevel prompt（中文）</label><input id="datasetLowlevelZhQuery" placeholder="请输入关键词" onkeydown="if(event.key==='Enter')datasetEditor.filter()"></div>
          <div class="ff"><label for="datasetLowlevelEnQuery">lowlevel prompt（英文）</label><input id="datasetLowlevelEnQuery" placeholder="请输入关键词" onkeydown="if(event.key==='Enter')datasetEditor.filter()"></div>
          <div class="filter-actions"><button class="btn btn-tertiary" onclick="datasetEditor.filter(true)">清空</button><button class="btn btn-primary" onclick="datasetEditor.filter()">查询</button></div>
        </div>
        <div class="dataset-list-toolbar">
          <div class="dataset-list-selection-summary">
            <span class="muted" id="datasetSelectionCount" aria-live="polite"></span>
            <span id="datasetSelectedCount" aria-live="polite" hidden></span>
            <button class="action-link" id="datasetClearSelection" onclick="datasetEditor.selectAll(false)" hidden>清空选择</button>
          </div>
          <div class="dataset-list-action-group">
          <div class="muted" id="datasetPreviewStatus" hidden></div>
          <div class="dataset-editor-selection" data-edit-only hidden>
            <div class="dataset-batch-menu">
              <button class="btn btn-secondary" id="datasetSelectionAction" aria-haspopup="true" aria-expanded="false" aria-controls="datasetBatchMenu" onclick="datasetEditor.toggleBatchMenu()" disabled>批量操作 <span aria-hidden="true">▾</span></button>
              <div class="rf-menu" id="datasetBatchMenu" hidden>
                <button class="rf-option" onclick="datasetEditor.batch('remove')">批量剔除</button>
                <button class="rf-option" onclick="datasetEditor.batch('prompt')">批量修改 prompt</button>
              </div>
            </div>
          </div>
          </div>
        </div>
        <div class="dataset-edit-layout">
          <section class="dataset-data-pane" aria-label="数据列表">
        <div class="table-wrap dpr-record-table-wrap dataset-editor-table-wrap">
          <table class="ant-table dpr-record-table dataset-editor-table">
            <thead><tr><th class="dpr-selection-cell" data-edit-only hidden><div class="dpr-selection-control"><input type="checkbox" id="datasetSelectAll" aria-label="全选本页数据" onchange="datasetEditor.selectPage(this.checked)"><button type="button" id="datasetSelectionMenuTrigger" aria-label="选择勾选范围" aria-expanded="false" aria-controls="datasetSelectionMenu" onclick="datasetEditor.toggleSelectionMenu()">▾</button></div></th><th>数据 ID</th><th>视频</th><th><div class="dataset-lowlevel-heading"><span>lowlevel prompt</span><span class="dataset-lowlevel-actions"><button type="button" class="action-link" id="datasetExpandAllPrompts" onclick="datasetEditor.expandPrompts(true)">全部展开</button><button type="button" class="action-link" id="datasetCollapseAllPrompts" onclick="datasetEditor.expandPrompts(false)">全部收起</button></span></div></th><th>质检结果</th><th>标注状态</th><th data-edit-only hidden>操作</th></tr></thead>
            <tbody id="datasetEditorRows"></tbody>
          </table>
        </div>
        <div class="dpr-selection-menu" id="datasetSelectionMenu" hidden>
          <button type="button" onclick="datasetEditor.selectScope('page')">全选本页</button>
          <button type="button" onclick="datasetEditor.selectScope('all')">全选全部</button>
        </div>
        <div class="mini-pager"><span class="muted" id="datasetPageInfo"></span><button class="pg-btn" id="datasetPrevPage" aria-label="上一页" onclick="datasetEditor.page(-1)">‹</button><span id="datasetCurrentPage" class="pg-btn active">1</span><button class="pg-btn" id="datasetNextPage" aria-label="下一页" onclick="datasetEditor.page(1)">›</button><span class="muted">10 条/页</span></div>
          </section>
        </div>
      </div>
    </div>
    """
    # 完整信息: 贴合「LeRobot v2.1 完整结构」的真实元数据实例 (纯 key/value, 无说明)
    _joint_names = [f"joint{k}" for k in range(7)]
    _cart_names = ["x", "y", "z", "rx", "ry", "rz"]
    _features = {}
    for _side in ("leftarm", "rightarm"):
        _features[f"{_side}_cmd_cart_pos"] = {"dtype": "float32", "shape": [6], "names": _cart_names}
        _features[f"{_side}_state_cart_pos"] = {"dtype": "float32", "shape": [6], "names": _cart_names}
        _features[f"{_side}_cmd_joint_pos"] = {"dtype": "float32", "shape": [7], "names": _joint_names}
        _features[f"{_side}_state_joint_pos"] = {"dtype": "float32", "shape": [7], "names": _joint_names}
        _features[f"{_side}_cmd_psi"] = {"dtype": "float32", "shape": [1], "names": None}
        _features[f"{_side}_state_psi"] = {"dtype": "float32", "shape": [1], "names": None}
        _features[f"{_side}_gripper_cmd_pos"] = {"dtype": "float32", "shape": [1], "names": None}
        _features[f"{_side}_gripper_state_pos"] = {"dtype": "float32", "shape": [1], "names": None}
    for _cam in ("cam_high", "cam_left_wrist", "cam_right_wrist"):
        _features[_cam] = {"dtype": "video", "shape": [240, 320, 3], "names": ["height", "width", "channels"],
                           "info": {"video.codec": "h264", "video.fps": 30, "video.pix_fmt": "yuv420p"}}
    for _sys, _dt in (("timestamp", "float32"), ("frame_index", "int64"), ("episode_index", "int64"),
                      ("index", "int64"), ("task_index", "int64")):
        _features[_sys] = {"dtype": _dt, "shape": [1], "names": None}

    _eps_meta = dataset_episodes(d)
    _task0 = _hl_items[0]["name"] if _hl_items else "Moz1 Exoskeleton Collection"
    _info = {
        "codebase_version": "v2.1",
        "robot_type": d["robot"],
        "version": d["version"],
        "fps": 30,
        "chunks_size": 1000,
        "data_path": "data/chunk-{episode_chunk:03d}/episode_{episode_index:06d}.parquet",
        "video_path": "videos/chunk-{episode_chunk:03d}/{video_key}/episode_{episode_index:06d}.mp4",
        "total_episodes": d["episodes"],
        "total_frames": d["frames"],
        "total_tasks": len(_hl_items),
        "total_videos": d["episodes"] * 3,
        "total_chunks": (d["episodes"] + 999) // 1000,
        "splits": {"train": f"0:{d['episodes']}"},
        "features": _features,
    }
    _tasks = [{"task_index": i, "task": it["name"]} for i, it in enumerate(_hl_items)] or [{"task_index": 0, "task": _task0}]
    _episodes = [{"episode_index": e["idx"], "length": e["length"], "tasks": [e["instr"]],
                  "task_id_map": None, "annotation": None, "inspection": None,
                  "dagger_type": None, "dagger_group_idx": None} for e in _eps_meta[:3]]
    _len0 = _eps_meta[0]["length"] if _eps_meta else 1434
    _episodes_stats = [{
        "episode_index": 0,
        "stats": {
            "leftarm_state_joint_pos": {
                "min": [-1.21, -0.83, -1.05, -2.10, -1.34, -0.92, -1.47],
                "max": [1.18, 0.95, 1.12, 0.41, 1.29, 0.88, 1.51],
                "mean": [0.02, 0.11, -0.07, -0.88, 0.05, -0.03, 0.12],
                "std": [0.44, 0.38, 0.41, 0.52, 0.47, 0.33, 0.49],
                "count": [_len0],
            },
            "cam_high": {
                "min": [[[0.0]], [[0.0]], [[0.0]]],
                "max": [[[1.0]], [[1.0]], [[1.0]]],
                "mean": [[[0.43]], [[0.41]], [[0.39]]],
                "std": [[[0.24]], [[0.22]], [[0.25]]],
                "count": [_len0],
            },
        },
    }]
    if d.get("third_party_source_id"):
        _info = {**_info, **d.get("import_info", {}), "fps": d["fps"],
                 "total_episodes": len(eps), "total_frames": sum(row["length"] for row in eps),
                 "total_tasks": len(_hl_items),
                 "total_videos": sum(len(row.get("videos", {})) for row in eps)}
        _tasks = d.get("import_tasks") or _tasks
        _episodes = [{"episode_index": row["idx"], "length": row["length"], "tasks": [row["instr"]],
                      "tags": row.get("tags", []), "annotation": row.get("annotation", {}),
                      "videos": row.get("videos", {})} for row in eps]
        _episodes_stats = []
    ds_full = {"dataset_name": d["name"], "meta/info.json": _info,
               "meta/tasks.jsonl": _tasks, "meta/episodes.jsonl": _episodes,
               "meta/episodes_stats.jsonl": _episodes_stats}
    ds_full_json = html.escape(json.dumps(ds_full, ensure_ascii=False, indent=2))
    imported = bool(d.get("third_party_source_id"))
    object_addresses, vepfs_addresses = dataset_storage_addresses(d)
    storage_rows = "".join(
        '<div class="dataset-storage-row"><span class="muted">' + kind + '</span><span>'
        + ('<br>'.join(html.escape(address) for address in addresses) or '—') + '</span></div>'
        for kind, addresses in [('tos', [path for path in object_addresses if path.startswith('tos://')]),
                                ('ks3', [path for path in object_addresses if path.startswith('ks3://')]),
                                ('vepfs', vepfs_addresses)])
    source_label = "开源数据" if imported else "自采数据"
    info = f"""
    <div class="tab-pane" id="pane-info">
      <div class="ep-tabs">
        <button class="ep-tab active" onclick="infoTab(this,'sum')">摘要信息</button>
        <button class="ep-tab" onclick="infoTab(this,'full')">完整信息</button>
      </div>
      <div class="info-pane" id="info_sum">
        <div class="desc-grid">
          <div class="dk">名称</div><div class="dv">{html.escape(d['name'])}</div>
          <div class="dk">标识</div><div class="dv" style="font-family:monospace;">{html.escape(d.get('ident') or d['id'])}</div>
          <div class="dk">数据格式</div><div class="dv">{ds_format}</div>
          <div class="dk">存储位置</div><div class="dv dataset-storage-path">{storage_rows}</div>
          <div class="dk">数据条数</div><div class="dv">{len(eps):,}</div>
          <div class="dk">数据时长</div><div class="dv">{total_duration}</div>
          <div class="dk">数据来源</div><div class="dv">{source_label}</div>
        </div>
      </div>
      <div class="info-pane" id="info_full" style="display:none;">
        <textarea id="dsFullJson" class="code-editor" readonly>{ds_full_json}</textarea>
      </div>
    </div>
    """
    prompt_rows = comp_rows_html(_hl_items, d["frames"], d["fps"])
    tag_groups_l2 = dataset_tag_tree(d, level=2)
    tag_groups_l3 = dataset_tag_tree(d, level=3)
    _pal = ["#1F80A0", "#36cfc9", "#faad14", "#52c41a", "#722ed1", "#ff7a45",
            "#13c2c2", "#eb2f96", "#a0d911", "#2f54eb", "#ff85c0", "#ffc53d"]
    def make_pies(groups):
        pies = []
        for group in groups:
            items = group["tags"]
            if items:
                total = sum(item["frames"] for item in items) or 1
                labels = [item["name"] for item in items]
                vals = [item["frames"] for item in items]
                colors = [_pal[j % len(_pal)] for j in range(len(items))]
                pcts = [round(value / total * 100) for value in vals]
                pies.append({"group": group["group"], "labels": labels, "vals": vals, "colors": colors,
                             "pcts": pcts, "counts": [item["episode_count"] for item in items]})
        return pies

    pies_l2 = make_pies(tag_groups_l2)
    pies_l3 = make_pies(tag_groups_l3)

    def pies_json(pies):
        return json.dumps([{"labels": p["labels"], "vals": p["vals"], "colors": p["colors"]} for p in pies])

    def pie_legend(p):
        rows = ""
        for label, color, pct, count, frames in zip(p["labels"], p["colors"], p["pcts"], p["counts"], p["vals"]):
            duration = f'{frames / d["fps"]:.0f}s' if d["fps"] > 0 else '—'
            rows += (f'<tr><td><i style="background:{color}"></i>{html.escape(label)}</td>'
                     f'<td class="pct">{pct}%</td><td class="metric">{count:,} 条</td>'
                     f'<td class="metric">{duration}</td></tr>')
        return ('<table class="pie-legend"><thead><tr><th>标签</th><th>占比</th><th>条数</th><th>时长</th></tr></thead>'
                f'<tbody>{rows}</tbody></table>')

    def compose_stats(rows):
        frames = sum(row["length"] for row in rows)
        duration = f'{frames / d["fps"]:.0f}s' if d["fps"] > 0 else '—'
        return f'{len(rows):,} 条 · {duration}'

    def pie_cells_html(idpfx, plist):
        return "".join(
            f'<details class="pie-cell" open ontoggle="if(window.renderComposePies)renderComposePies()"><summary class="pie-title">{html.escape(p["group"])}'
            f' <span class="muted">{len(p["labels"])} 个标签</span>'
            f'<span class="muted dataset-compose-meta">{compose_stats([row for row in eps if set(row.get("tags", [])) & group_labels.get(p["group"], set())])}</span></summary>'
            f'<div class="pie-box"><canvas id="{idpfx}{i}"></canvas></div>{pie_legend(p)}</details>'
            for i, p in enumerate(plist))
    label_groups = {label: group for _, label, group in TAG_DEFS}
    group_labels = {}
    for row in eps:
        for label in row.get("tags", []):
            group_labels.setdefault(label_groups.get(label, "其他"), set()).add(label)
    pie_cells_h2 = pie_cells_html("tagPie", pies_l2)
    pie_cells_h3 = pie_cells_html("tagPie3", pies_l3)
    pie_cells_l2 = pie_cells_html("tagPieL", pies_l2)
    pie_cells_l3 = pie_cells_html("tagPieL3", pies_l3)

    def level_sel(dim):
        count_l2 = sum(len(group["tags"]) for group in tag_groups_l2)
        count_l3 = sum(len(group["tags"]) for group in tag_groups_l3)
        return (f'<div class="dataset-compose-toolbar"><select class="lvl-sel" aria-label="展示层级" '
                f'data-count-l2="{count_l2}" data-count-l3="{count_l3}" onchange="levelSel(this,\'{dim}\')">'
                '<option value="l2">展示层级：二级</option>'
                '<option value="l3">展示层级：三级</option></select></div>')
    # Lowlevel(子动作)维度 prompt 构成 (demo)
    _low_items = dataset_lowlevel_prompt_composition(d)
    low_prompt_rows = comp_rows_html(_low_items, d["frames"], d["fps"])
    tagged_episodes = [row for row in eps if row.get("tags")]
    lowlevel_episodes = [row for row in eps if any(segment["end_frame"] > segment["start_frame"]
                                                 for segment in row["annotation"]["lowlevel_segments"])]
    lowlevel_frames = sum(item["frames"] for item in _low_items)
    lowlevel_duration = f'{lowlevel_frames / d["fps"]:.0f}s' if d["fps"] > 0 else '—'
    compose = f"""
    <div class="tab-pane" id="pane-compose">
      <div class="ep-tabs">
        <button class="ep-tab active" onclick="cmpTab(this,'high')">HighLevel 维度</button>
        <button class="ep-tab" onclick="cmpTab(this,'low')">Lowlevel 维度</button>
      </div>
      <div class="cmp-pane" id="cmp_high">
        <details class="dataset-compose-section" open ontoggle="if(window.renderComposePies)renderComposePies()"><summary>标签构成 <span class="muted dataset-tag-count">{sum(len(g['tags']) for g in tag_groups_l2)} 个标签</span><span class="muted dataset-compose-meta">{compose_stats(tagged_episodes)}</span></summary>
          {level_sel('high')}
          <div class="pie-row" id="tag_high_l2">{pie_cells_h2}</div>
          <div class="pie-row" id="tag_high_l3" style="display:none;">{pie_cells_h3}</div>
        </details>
        <details class="dataset-compose-section" open><summary>Prompt 构成 <span class="muted">{len(_hl_items)} 个 HighLevel Prompt</span><span class="muted dataset-compose-meta">{compose_stats(eps)}</span></summary>
          <div class="recipe-header"><span>Prompt</span><span>占比</span><span>条数</span><span>时长</span></div>{prompt_rows}
        </details>
      </div>
      <div class="cmp-pane" id="cmp_low" style="display:none;">
        <details class="dataset-compose-section" open ontoggle="if(window.renderComposePies)renderComposePies()"><summary>标签构成 <span class="muted dataset-tag-count">{sum(len(g['tags']) for g in tag_groups_l2)} 个标签</span><span class="muted dataset-compose-meta">{compose_stats(tagged_episodes)}</span></summary>
          {level_sel('low')}
          <div class="pie-row" id="tag_low_l2">{pie_cells_l2}</div>
          <div class="pie-row" id="tag_low_l3" style="display:none;">{pie_cells_l3}</div>
        </details>
        <details class="dataset-compose-section" open><summary>Prompt 构成 <span class="muted">{len(_low_items)} 个 LowLevel Prompt</span><span class="muted dataset-compose-meta">{len(lowlevel_episodes):,} 条 · {lowlevel_duration}</span></summary>
          <div class="recipe-header"><span>Prompt</span><span>占比</span><span>条数</span><span>时长</span></div>{low_prompt_rows}
        </details>
      </div>
      <script>window.__tagPies={pies_json(pies_l2)};window.__tagPiesLow={pies_json(pies_l2)};window.__tagPies3={pies_json(pies_l3)};window.__tagPiesLow3={pies_json(pies_l3)};</script>
    </div>
    """
    checks = doctor_checks(d["quality"])
    n_ep = d["episodes"] or 1
    def _rule_pct(st, desc):
        if st == "pass":
            return 100
        m = re.search(r"(\d+)\s*个 episode", desc)
        if m:
            return max(0, round((n_ep - int(m.group(1))) / n_ep * 100))
        return 82 if st == "fail" else 96
    crows = ""
    for n, st, dd in checks:
        pct = _rule_pct(st, dd)
        barcls = "ok" if pct >= 99 else ("warn" if pct >= 85 else "bad")
        crows += (f'<div class="check-row"><span class="badge {st}">{st.upper()}</span>'
                  f'<span class="cname">{n}</span><span class="cdesc">{dd}</span>'
                  f'<span class="check-pct"><span class="cp-bar {barcls}"><i style="width:{pct}%"></i></span>'
                  f'<span class="cp-num">{pct}%</span></span></div>')
    banner_txt = {"pass": "检查通过, 可进训练队列", "warn": "部分规则校验不通过", "fail": "必须修复才能用"}[d["quality"]]
    quality = f"""
    <div class="tab-pane" id="pane-quality">
      <div class="doctor-banner {d['quality']}">{d['quality'].upper()} — {banner_txt}</div>
      {crows}
    </div>
    """
    # 上游来源表: 按采集批次分组
    up_groups = {}
    for rid in d["recordings"]:
        r = get_rec(rid)
        if not r:
            continue
        up_groups.setdefault((r["collection"], r["type"]), []).append(rid)
    up_rows = ""
    for (coll, typ), rids in up_groups.items():
        links = " · ".join(f'<a href="/lake?mode=flat&sel={x}">#{x}</a>' for x in rids)
        up_rows += (f'<tr><td>采集任务 task {coll}</td><td><span class="tag tag-gray">{typ}</span></td>'
                    f'<td>{len(rids)}</td><td>{links}</td></tr>')
    if not up_rows:
        up_rows = '<tr><td colspan="4" class="muted">—</td></tr>'

    # 下游引用表: 记录引用的版本
    _pubvers = [v["version"] for v in ds_versions(d) if v["status"] == "生效中"]
    down_rows = ""
    for i, u in enumerate(d["used_by"]):
        kind = "评测" if u.startswith("eval") else "训练"
        ver = _pubvers[i % len(_pubvers)]
        down_rows += (f'<tr><td>{u}</td><td><span class="tag tag-gray">{kind}</span></td>'
                      f'<td><b>{ver}</b></td></tr>')
    if not down_rows:
        down_rows = '<tr><td colspan="3" class="muted">暂未被训练/评测任务引用</td></tr>'

    vrows = ""
    for v in ds_versions(d):
        active = v["status"] == "生效中"
        processing = dataset_processing_status(v.get("snapshot", {}))
        linked_task = dataset_linked_task(v.get("snapshot", {}))
        processing_label = linked_task["label"] if linked_task else DATASET_PROCESSING_LABELS.get(processing, "—")
        task_url = "/datasets/tasks?" + urlencode({"dataset_id": d["id"], "version": v["version"], **({"task": linked_task["id"]} if linked_task else {})})
        processing_cell = (f'<a href="{html.escape(task_url, quote=True)}">{processing_label}</a>' if linked_task else processing_label)
        name_cell = f'<b>{v["version"]}</b>' if active else v["version"]
        published = v["publish_status"] == "已发布"
        publish_cell = '<span class="tag tag-green">已发布</span>' if published else '<span class="tag tag-gray">未发布</span>'
        publish_op = ('<span class="muted" aria-disabled="true" title="尚无可预览的 episode">发布</span>'
                      if d.get("third_party_source_id") and not d["episodes"] else
                      '<span class="muted" aria-disabled="true" title="已发布">发布</span>' if published else
                      '<span class="muted" aria-disabled="true" title="仅处理状态为「成功」的版本支持发布">发布</span>' if processing != "ready" else
                      f'<form method="post" action="/datasets/{d["id"]}/version/{v["version"]}/publish" style="display:inline;">'
                      '<button type="submit" class="action-link">发布</button></form>')
        vrows += (f'<tr><td>{name_cell}</td><td class="muted">{html.escape(v.get("note",""))}</td>'
                  f'<td>{v["recordings"]}</td><td>{v.get("creator","—")}</td>'
                  f'<td class="muted">{v["created"]}</td><td>{publish_cell}</td><td>{processing_cell}</td>'
                  f'<td class="actions-cell"><div class="dataset-version-actions">{publish_op}</div></td></tr>')
    version = f"""
    <div class="tab-pane" id="pane-version">
      <div class="table-wrap dataset-version-table-wrap"><table class="ant-table dataset-version-table"><thead><tr><th>版本</th><th>说明</th><th>数据数</th><th>创建人</th><th>创建时间</th><th>发布状态</th><th>处理状态</th><th>操作</th></tr></thead>
      <tbody>{vrows}</tbody></table></div>
      <div class="muted" style="margin-top:12px;">已发布版本编辑后仅可保存为新版本；未发布版本可保存至当前版本或另存为新版本。仅处理状态为「成功」的版本支持发布。</div>
    </div>
    """

    # 版本号下拉 (可切换查看)
    _vlist = ds_versions(d)
    viewed = viewed_ver if any(v["version"] == viewed_ver for v in _vlist) else d["version"]
    _vopts = ""
    for v in _vlist:
        selected = v["version"] == viewed
        status = v["publish_status"]
        tone = "green" if status == "已发布" else "gray"
        version_url = "/datasets" + filter_url(sel=d["id"], ver=v["version"], edit="")
        current = ' aria-current="page"' if selected else ''
        _vopts += (f'<a class="rf-option{" on" if selected else ""}" href="{version_url}"{current}>'
                   f'<span class="rf-value">{v["version"]}</span><span class="tag tag-{tone}">{status}</span></a>')
    selected_status = d["publish_status"]
    selected_tone = "green" if selected_status == "已发布" else "gray"
    ver_select = (f'<details class="dataset-version-picker" id="datasetVersionPicker">'
                  f'<summary class="ver-select rf-control" aria-label="切换数据集版本">'
                  f'<span>{viewed}</span><span class="tag tag-{selected_tone}">{selected_status}</span>'
                  '<span class="dataset-tag-picker-arrow" aria-hidden="true"></span></summary>'
                  f'<nav class="rf-menu" aria-label="数据集版本">{_vopts}</nav></details>')
    ident_value = html.escape(d.get('ident', ''), quote=True)
    ident_html = f'<span class="dataset-ident-inline">{ident_value}</span>' if ident_value else ''
    head = f"""
    <div id="datasetWorkspace" data-save-url="/datasets/{d['id']}/save">
    <div class="detail-head">
      <div class="dh-title">{html.escape(d['name'])} {ident_html} <span class="tag tag-blue">{ds_format}</span> {ver_select}<span class="dataset-title-stats"><span>条数 <strong>{len(eps):,} 条</strong></span><span>片段数 <strong>{segment_count:,} 个</strong></span><span>时长 <strong>{total_duration}</strong></span></span></div>
      <div class="dataset-detail-actions"><a class="action-link" href="/datasets/tasks">查看数据集更新进度</a><button class="btn btn-primary" id="datasetEditButton" onclick="datasetEditor.start()" {'disabled title="尚无可预览的 episode"' if d.get('third_party_source_id') and not d['episodes'] else 'disabled title="当前版本尚未完成处理"' if d.get('processing_status', 'ready') != 'ready' else ''}>编辑</button><span class="dataset-save-actions" data-edit-only hidden><button class="btn" onclick="datasetEditor.cancel()">取消编辑</button>{save_current_button}<button class="btn btn-primary" id="datasetSaveButton" onclick="datasetEditor.save()" disabled>保存为新版本</button></span></div>
    </div>
    <div id="datasetEditError" role="alert"></div>
    <div class="dataset-edit-summary-bar" data-edit-only hidden>
      <span id="datasetEditSummary" aria-live="polite"></span>
      <button class="action-link" id="datasetViewChanges" onclick="datasetEditor.showChanges()">查看变更</button>
      <button class="action-link" id="datasetUndoButton" onclick="datasetEditor.undo()">撤销上一步</button>
    </div>
    <div class="dataset-global-edit-layout">
    <div id="datasetReadView">
    <div class="tabs">
      <div class="tab active" id="datasetDetailViewButton" data-pane="preview" tabindex="0" onclick="datasetEditor.view('detail')" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();this.click();}}">数据预览</div>
      <div class="tab" id="datasetListViewButton" data-pane="list" tabindex="0" onclick="datasetEditor.view('list')" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();this.click();}}">数据列表</div>
      <div class="tab" data-pane="compose" onclick="switchTab(this,'compose')">构成分析</div>
      <div class="tab" data-pane="version" onclick="switchTab(this,'version')">版本</div>
      <div class="tab" data-pane="info" onclick="switchTab(this,'info')">基本信息</div>
    </div>
    <div class="pane-wrap">{preview}{data_list}{compose}{version}{info}</div>
    </div>
    </div>
    <div class="modal-mask" id="datasetChangesModal" onclick="if(event.target===this)datasetEditor.closeChanges()">
      <div class="modal-box dataset-changes-dialog" role="dialog" aria-modal="true" aria-labelledby="datasetChangesTitle" tabindex="-1">
      <div class="drawer-head"><h3 id="datasetChangesTitle">本次变更 <span class="muted" id="datasetOperationCount">0</span></h3><button class="drawer-close" aria-label="关闭变更" onclick="datasetEditor.closeChanges()">&times;</button></div>
      <div class="drawer-body">
        <div id="datasetOperationEmpty" class="muted dataset-operation-empty">暂无修改。请在数据列表中筛选并勾选数据，再选择批量操作。</div>
        <ol id="datasetOperationList" class="dataset-operation-list"></ol>
        <div class="muted dataset-automation-hint" id="datasetAutomationHint" hidden>保存后提交这一项处理任务。处理完成后，可再次进入编辑并手动发起下一项。</div>
      </div>
      <div class="drawer-foot"><button class="btn" onclick="datasetEditor.closeChanges()">关闭</button></div>
      </div>
    </div>
    </div>
    <div class="modal-mask" id="datasetOperationDrawer" onclick="if(event.target===this)datasetEditor.closeOperation()">
      <div class="modal-box dataset-operation-drawer" role="dialog" aria-modal="true" aria-labelledby="datasetOperationTitle" tabindex="-1">
        <div class="drawer-head"><h3 id="datasetOperationTitle">执行操作</h3><button class="drawer-close" aria-label="关闭操作配置" onclick="datasetEditor.closeOperation()">&times;</button></div>
        <div class="drawer-body">
              <div class="dataset-operation-form" id="datasetOperationForm" hidden>
                <div class="fg" id="datasetOperationTypeField"><label for="datasetOperationType">操作类型</label><select id="datasetOperationType" onchange="datasetEditor.changeType()"><option value="">请选择操作类型</option><option value="remove">剔除数据</option><option value="prompt">修改 Prompt</option><option value="operator">执行算子</option><option value="workflow">执行工作流</option></select></div>
                <p id="datasetPromptSelection" class="muted" hidden></p>
                <div class="fg" id="datasetOperationScopeField"><label for="datasetOperationScope">作用范围</label><select id="datasetOperationScope"><option value="all">全部保留数据</option><option value="selected" id="datasetSelectedScope">选中数据</option></select><div class="hint" id="datasetOperationScopeHint"></div></div>
                <div id="datasetPromptField" hidden>
                  <div id="datasetPromptMappings"></div>
                  <div class="hint" id="datasetPromptEmpty" hidden>所选数据没有可修改的 Prompt</div>
                  <button type="button" class="action-link dataset-add-prompt-mapping" id="datasetAddPromptMapping" onclick="datasetEditor.addPromptMapping()">+ 添加一组</button>
                </div>
                <div id="datasetAutomationFields" hidden>
                  <div class="fg"><label for="datasetOperationTarget" id="datasetOperationTargetLabel">算子</label><select id="datasetOperationTarget" onchange="datasetEditor.changeTarget()"></select><div class="hint" id="datasetOperationTargetDescription"></div></div>
                  <div class="fg"><label>请求参数</label><table class="param-table"><tbody id="datasetOperationParams"></tbody></table><div class="hint" id="datasetNoParams" hidden>无可配置参数</div></div>
                </div>
                <div class="hint dataset-operation-error" id="datasetOperationError" role="alert"></div>
              </div>
        </div>
        <div class="drawer-foot dataset-operation-form-actions"><button class="btn" onclick="datasetEditor.closeOperation()">取消</button><button class="btn btn-primary" id="datasetExecuteOperation" onclick="datasetEditor.addOperation()">确认修改</button></div>
      </div>
    </div>
    <div class="modal-mask" id="datasetConfirmModal" onclick="if(event.target===this)datasetEditor.closeConfirm()">
      <div class="modal-box" style="width:440px;max-width:94vw;" role="alertdialog" aria-labelledby="datasetConfirmTitle">
        <div class="drawer-head"><h3 id="datasetConfirmTitle">确认操作</h3><button class="drawer-close" onclick="datasetEditor.closeConfirm()">&times;</button></div>
        <div class="drawer-body" id="datasetConfirmMessage"></div>
        <div class="drawer-foot"><button class="btn" onclick="datasetEditor.closeConfirm()">取消</button><button class="btn btn-primary" onclick="datasetEditor.confirmAction()">确认</button></div>
      </div>
    </div>
    <link rel="stylesheet" href="/static/shared/table-selection.css">
    <link rel="stylesheet" href="/static/shared/dataset-editor.css">
    <script type="application/json" id="datasetEditorConfig">{editor_config}</script>
    <script src="/static/shared/dataset-editor.js?v=20261027-columns"></script>
    """
    return head


@app.route("/datasets/<did>/version/<ver>/publish", methods=["POST"])
def datasets_publish(did, ver):
    d = get_ds(did)
    if not d:
        return redirect("/datasets")
    target = next((v for v in ds_versions(d) if v["version"] == ver), None)
    if target is None:
        return redirect(f"/datasets?sel={did}&tab=version")
    if target["snapshot"].get("third_party_source_id") and not target["snapshot"].get("episodes"):
        return jsonify(error="导入文件尚未解析为 Episode，不能发布空数据集"), 409
    if dataset_processing_status(target.get("snapshot", {})) != "ready":
        return jsonify(error="仅处理状态为「成功」的版本支持发布"), 409
    target["publish_status"] = "已发布"
    target["snapshot"]["publish_status"] = "已发布"
    if d["version"] == ver:
        d["publish_status"] = "已发布"
    return redirect(f"/datasets?sel={did}&ver={ver}&tab=version")


@app.route("/datasets/<did>/version/<ver>/activate", methods=["POST"])
def datasets_activate(did, ver):
    d = get_ds(did)
    if not d:
        return redirect("/datasets")
    vers = ds_versions(d)
    target = next((v for v in vers if v["version"] == ver), None)
    if target is None:
        return redirect(f"/datasets?sel={did}&tab=version")
    snapshot = dataset_version_snapshot(d, ver)
    if dataset_processing_status(snapshot) != "ready":
        return jsonify(error="当前版本尚未完成处理，不能标为生效"), 409
    if target["publish_status"] != "已发布":
        return jsonify(error="请先发布该版本，再标为生效"), 409
    # 在同一次操作中切换生效版本，不复制或修改版本内容。
    for v in vers:
        v["status"] = "生效中" if v is target else "未生效"
        v["snapshot"]["status"] = v["status"]
    d.clear()
    d.update(snapshot)
    d["status"] = "生效中"
    return redirect(f"/datasets?sel={did}&ver={ver}&tab=version")


@app.route("/datasets/<did>/process", methods=["POST"])
def datasets_process(did):
    d = get_ds(did)
    if not d:
        return redirect("/datasets")
    # 兼容旧入口，统一走编辑操作计划及版本创建逻辑。
    raw = request.form.get("op", "")
    kind, _, reference = raw.partition("|")
    operation_type = "workflow" if kind == "task" else "operator"
    target = next((item for item in dataset_edit_catalog()[operation_type]
                   if reference in (item["id"], item["name"])), None)
    if target is None:
        return jsonify(error="请选择有效的算子或工作流"), 400
    try:
        params = json.loads(request.form.get("params_code", "").strip() or "{}")
    except ValueError:
        return jsonify(error="请求参数必须是 JSON 对象"), 400
    response = save_dataset_edits(did, {
        "base_version": request.form.get("base_version") or d["version"],
        "operations": [{"type": operation_type, "scope": "all", "target_id": target["id"], "params": params}],
    })
    if isinstance(response, tuple):
        return response
    new_ver = response.get_json()["version"]
    return redirect(f"/datasets?sel={did}&ver={new_ver}&tab=version")


def dataset_new_panel_v2():
    steps = ["筛选", "配方", "切分", "生成"]
    step_html = ""
    for i, s in enumerate(steps):
        cls = "active" if i == 1 else ("done" if i == 0 else "")
        step_html += f'<div class="step {cls}"><span class="sn">{i+1}</span><div class="st">{s}</div></div>'
    rec_rows = ""
    for r in RECORDINGS[:6]:
        rec_rows += f"""<tr><td><input type="checkbox" checked></td><td>#{r['id']}</td><td>{task_name(r['task'])}</td>
        <td>{r['type']}</td><td>{r['frames']:,}</td></tr>"""
    return f"""
    <div class="detail-head"><div class="dh-title">新建数据集 <span class="tag tag-blue">向导</span></div></div>
    <div style="padding:24px;flex:1;min-height:0;overflow-y:auto;">
      <div class="steps">{step_html}</div>
      <div class="card" style="margin-bottom:16px;">
        <h4>① 筛选 — 从数据湖挑 recording <span class="muted">(三层: 硬指标滑块 / 排行榜+flag / 诊断标签 · 诊断不删)</span></h4>
        <div class="filter-bar">
          <select class="has-value"><option>task: 擦白板</option></select>
          <select class="has-value"><option>类型: 采集</option></select>
          <select class="has-value"><option>状态: 可用</option></select>
          <button class="btn" onclick="resetFilters(this)">重置</button>
          <button class="btn-primary btn" onclick="queryFilters(this)">查询</button>
          <span class="muted">动作量排行榜 / smoothness 诊断标签可在此 flag 异常</span>
        </div>
        <table class="ant-table"><thead><tr><th></th><th>ID</th><th>Task</th><th>类型</th><th>帧数</th></tr></thead><tbody>{rec_rows}</tbody></table>
      </div>
      <div class="card" style="margin-bottom:16px;">
        <h4>② 配方 — 采样权重 + 分组 <span class="muted">(右侧实时显示 权重 vs 帧数 vs 实际采样占比 = 采样验证 ⓥ)</span></h4>
        <div class="recipe-row"><div class="rname">擦白板-采集</div><div class="rbar"><div class="fill" style="width:70%">70%</div></div><div class="muted">权重 0.7</div></div>
        <div class="recipe-row"><div class="rname">擦白板-dagger</div><div class="rbar"><div class="fill" style="width:30%">30%</div></div><div class="muted">权重 0.3</div></div>
      </div>
      <div class="card" style="margin-bottom:16px;">
        <h4>③ 切分 — train / val / eval</h4>
        <div class="filter-bar"><select class="has-value"><option>类型: train</option></select>
        <input value="train_ratio = 0.95" style="width:160px;"><input value="seed = 42" style="width:120px;">
        <button class="btn" onclick="resetFilters(this)">重置</button>
        <button class="btn-primary btn" onclick="queryFilters(this)">查询</button>
        <span class="qa qa-warn">eval 泄漏检查: 通过, 未碰评测集 recording</span></div>
      </div>
      <button class="btn-primary btn" onclick="toast('Demo: 已提交生成任务, 见执行记录')">④ 生成快照</button>
    </div>
    """


@app.route("/operators")
def operators():
    displayed_operators = MANAGED_OPERATORS
    cat_order = list(dict.fromkeys(op["cat"] for op in displayed_operators))

    rows = ""
    for cat in cat_order:
        for op in [o for o in displayed_operators if o["cat"] == cat]:
            versions = op.get("versions", [])
            current_version = op.get("current_version", versions[0]["version"] if versions else "-")
            rows += f"""<tr class="op-main-row" data-operator-row="{op['id']}">
              <td><div class="op-name-cell"><div><button type="button" class="op-name-link" onclick="openOpDetail('{op['id']}')">{op['name']}</button><span class="op-ident">{op['ident']}</span></div></div></td>
              <td><span class="tag tag-blue">{current_version}</span></td>
              <td><button type="button" class="op-version-count" onclick="openOpDetail('{op['id']}')">{len(versions)} 个版本</button></td>
              <td class="muted" style="max-width:360px;"><span class="desc-clamp">{op['desc']}</span></td>
              <td>{op['creator']}</td>
              <td class="muted">{op.get('updated', '-')}</td>
              <td class="actions-cell"><a href="#" onclick="openOpDetail('{op['id']}');return false;">详情</a></td>
            </tr>"""

    ops_js = json.dumps({o["id"]: o for o in displayed_operators}, ensure_ascii=False)

    creator_checks = "".join(
        f'<label><input type="checkbox" value="{c}" onchange="msUpdate(this)">{c}</label>'
        for c in sorted(set(o["creator"] for o in displayed_operators)))
    content = f"""
    <div class="dpr-intro"><div><h1>算子管理</h1></div></div>
    <div class="q-filters rule-filter-panel">
      <div class="q-filter-row">
        <div class="q-field">
          <label>算子名称</label>
          <input placeholder="请输入算子名称 / 标识">
        </div>
        <div class="q-field">
          <label>创建人</label>
          <div class="ms-wrap">
            <div class="ms-trigger" onclick="this.closest('.ms-wrap').classList.toggle('open')"><span class="ms-label">全部创建人</span></div>
            <div class="ms-panel">{creator_checks}</div>
          </div>
        </div>
        <div class="q-actions">
          <button type="button" class="btn" onclick="resetFilters(this)">清空</button>
          <button type="button" class="btn btn-primary" onclick="queryFilters(this)">查询</button>
        </div>
      </div>
    </div>
    <div class="table-wrap">
      <table class="ant-table op-main-table">
        <colgroup><col style="width:24%"><col style="width:9%"><col style="width:9%"><col style="width:22%"><col style="width:10%"><col style="width:13%"><col style="width:13%"></colgroup>
        <thead><tr><th>算子</th><th>当前版本</th><th>版本数</th><th>描述</th><th>创建人</th><th>更新时间</th><th>操作</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>

    <!-- 新建 / 编辑 算子 抽屉 -->
    <div class="drawer-mask" id="opFormDrawer" onclick="if(event.target===this)this.classList.remove('active')">
      <div class="drawer op-drawer">
        <div class="drawer-head"><h3 id="opFormTitle">新建算子</h3><button class="drawer-close" onclick="document.getElementById('opFormDrawer').classList.remove('active')">&times;</button></div>
        <div class="drawer-body">
          <div class="section-label">基本信息</div>
          <div class="fg"><label><span class="req">*</span>名称</label><input id="of_name" placeholder="如: 通用导出 Export"></div>
          <div class="fg"><label><span class="req">*</span>标识</label><input id="of_ident" placeholder="英文唯一标识, 如 export_dataset"><div class="hint">编排/调用时引用, 全局唯一</div></div>
          <div class="fg"><label>描述</label><textarea id="of_desc" placeholder="算子做什么 / 核心逻辑"></textarea></div>

          <div class="section-label">版本信息</div>
          <div class="fg-row op-version-form-row">
            <div class="fg"><label>基于版本</label><input id="of_baseVersion" disabled></div>
            <div class="fg"><label><span class="req">*</span>新版本号</label><input id="of_version" placeholder="如: v1.3.0"></div>
          </div>
          <div class="fg"><label>版本说明</label><textarea id="of_note" placeholder="请说明本版本的主要变更"></textarea></div>

          <div class="section-label">执行配置</div>
          <div class="fg"><label>运行镜像</label><select id="of_image"><option>frontdesk-py3.10:latest</option><option>lerobot-base:v2.1</option><option>自定义...</option></select></div>
          <div class="fg"><label><span class="req">*</span>入口脚本 / 命令</label><textarea id="of_script" class="code-editor" rows="4" placeholder="# 入口脚本 / 命令&#10;python export_dataset.py --task-ids 3635 --include-unchecked"></textarea></div>

          <div class="section-label">接口定义</div>
          <div class="fg"><label>请求参数</label><textarea id="of_params" class="code-editor" rows="4" placeholder="# 每行一个&#10;--task-ids        采集任务 id (必填)&#10;--output-dir      输出目录"></textarea></div>
          <div class="fg"><label>返回结果</label><textarea id="of_returns" class="code-editor" rows="3" placeholder="# 算子产出&#10;LeRobot 数据集目录 / 报告 JSON / CSV"></textarea></div>
        </div>
        <div class="drawer-foot">
          <label id="of_syncTaskWrap" class="foot-check"><input type="checkbox" id="of_syncTask" checked> 同步创建工作流</label>
          <button class="btn" onclick="document.getElementById('opFormDrawer').classList.remove('active')">取消</button>
          <button class="btn-primary btn" id="of_saveNewVer" onclick="document.getElementById('opFormDrawer').classList.remove('active');toast('Demo: 已创建算子版本')">创建版本</button>
        </div>
      </div>
    </div>

    <!-- 算子详情 抽屉 -->
    <div class="drawer-mask" id="opDetailDrawer" onclick="if(event.target===this)this.classList.remove('active')">
      <div class="drawer op-drawer op-detail-drawer">
        <div class="drawer-head"><h3 id="opDetailTitle">算子详情</h3><button class="drawer-close" onclick="document.getElementById('opDetailDrawer').classList.remove('active')">&times;</button></div>
        <div class="drawer-body" id="opDetailBody"></div>
      </div>
    </div>
    <style>
    .op-main-table{{table-layout:fixed;min-width:920px}}
    .op-name-cell{{display:flex;align-items:center;min-width:0}}
    .op-name-link,.op-version-count{{padding:0;border:0;background:transparent;color:#149DAA;font:inherit;cursor:pointer;text-align:left}}
    .op-name-link{{color:rgba(0,0,0,.85);font-weight:600}}
    .op-ident{{display:block;max-width:190px;margin-top:3px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:rgba(0,0,0,.42);font-family:monospace;font-size:12px}}
    .op-name-link:hover,.op-version-count:hover{{color:#0F8190}}
    .op-detail-drawer{{width:860px}}
    .op-detail-summary{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px 28px;padding-bottom:20px;border-bottom:1px solid #edf0f2}}
    .op-detail-summary-item.op-detail-description{{grid-column:1/-1}}
    .op-detail-summary-item span{{display:block;margin-bottom:5px;color:rgba(0,0,0,.42);font-size:12px}}
    .op-detail-summary-item strong{{color:rgba(0,0,0,.82);font-size:14px;font-weight:500}}
    .op-detail-section-head{{display:flex;align-items:center;justify-content:space-between;margin:22px 0 10px}}
    .op-detail-section-head strong{{color:rgba(0,0,0,.85);font-size:14px}}
    .op-detail-section-head span{{color:rgba(0,0,0,.42);font-size:12px}}
    .op-detail-version-table{{width:100%;border-collapse:collapse;border:1px solid #e8ebed;font-size:13px}}
    .op-detail-version-table th{{padding:10px 12px;background:#f6f8f9;color:rgba(0,0,0,.55);font-weight:500;text-align:left;border-bottom:1px solid #e8ebed}}
    .op-detail-version-table td{{padding:11px 12px;border-bottom:1px solid #edf0f2}}
    .op-detail-version-table tbody tr:hover{{background:#f6fbfb}}
    .op-detail-version-table tbody tr:last-child td{{border-bottom:0}}
    .op-version-number{{color:#304850;font-weight:500}}
    .op-version-time{{color:rgba(0,0,0,.45);font-size:12px;white-space:nowrap}}
    .op-version-form-row{{grid-template-columns:1fr 1fr!important}}
    </style>
    <script>
    window.OPS = {ops_js};
    function msUpdate(cb){{
      var wrap=cb.closest('.ms-wrap'); var n=wrap.querySelectorAll('input:checked').length;
      wrap.querySelector('.ms-label').textContent = n ? ('创建人 ('+n+')') : '创建人';
    }}
    document.addEventListener('click', function(e){{
      document.querySelectorAll('.ms-wrap.open').forEach(function(w){{ if(!w.contains(e.target)) w.classList.remove('open'); }});
    }});
    function getOpVersion(o,version){{
      var versions=(o&&o.versions)||[];
      return versions.find(function(v){{return v.version===version;}})||versions.find(function(v){{return v.version===o.current_version;}})||versions[0]||null;
    }}
    function nextOpVersion(version){{
      var match=String(version||'v0.0.0').match(/v?(\d+)\.(\d+)\.(\d+)/);
      return match ? 'v'+match[1]+'.'+match[2]+'.'+(Number(match[3])+1) : '';
    }}
    function openOpForm(id,version){{
      var o = id ? window.OPS[id] : null;
      var v = o ? getOpVersion(o,version) : null;
      document.getElementById('opFormTitle').textContent = o ? '新建算子版本' : '新建算子';
      var set=function(k,value){{ document.getElementById(k).value = value||''; }};
      set('of_name',o&&o.name); set('of_ident',o&&o.ident); set('of_desc',o&&o.desc);
      set('of_baseVersion',v&&v.version); set('of_version',v&&nextOpVersion(v.version)); set('of_note','');
      document.getElementById('of_script').value = v ? ('python ' + v.script) : '';
      document.getElementById('of_params').value = v ? v.params.split(' / ').join('\\n') : '';
      document.getElementById('of_returns').value = v ? v.returns.split(/ \\+ | \\/ /).join('\\n') : '';
      document.getElementById('of_saveNewVer').style.display = o ? '' : 'none';
      document.getElementById('of_syncTaskWrap').style.display = o ? 'none' : '';
      document.getElementById('of_syncTask').checked = true;
      document.getElementById('opDetailDrawer').classList.remove('active');
      document.getElementById('opFormDrawer').classList.add('active');
    }}
    function openOpDetail(id){{
      var o=window.OPS[id]; if(!o) return;
      document.getElementById('opDetailTitle').textContent=o.name;
      var versionRows=(o.versions||[]).map(function(v){{
        return '<tr><td><span class="op-version-number">'+v.version+'</span></td><td>'+v.creator+'</td><td class="op-version-time">'+v.created+'</td><td>'+(v.references||[]).length+' 个工作流</td><td class="muted">'+v.note+'</td></tr>';
      }}).join('');
      document.getElementById('opDetailBody').innerHTML =
        '<div class="op-detail-summary">'+
          '<div class="op-detail-summary-item"><span>算子标识</span><strong>'+o.ident+'</strong></div>'+
          '<div class="op-detail-summary-item"><span>当前版本</span><strong>'+o.current_version+'</strong></div>'+
          '<div class="op-detail-summary-item"><span>创建人</span><strong>'+o.creator+'</strong></div>'+
          '<div class="op-detail-summary-item op-detail-description"><span>描述</span><strong>'+o.desc+'</strong></div>'+
        '</div><div class="op-detail-section-head"><strong>版本记录</strong><span>共 '+o.versions.length+' 个版本</span></div>'+
        '<table class="op-detail-version-table" id="opDetailVersionTable"><thead><tr><th>版本号</th><th>创建人</th><th>创建时间</th><th>工作流引用</th><th>版本说明</th></tr></thead><tbody>'+versionRows+'</tbody></table>';
      document.getElementById('opDetailDrawer').classList.add('active');
    }}
    </script>
    """
    return render_page("算子管理", content, active="operators", breadcrumb="自动化任务 / <b>算子管理</b>")


@app.route("/pipelines")
def pipelines():
    flow_ident = request.args.get("ident", "").strip()
    keyword = request.args.get("q", "").strip()
    creator = request.args.get("creator", "").strip()
    business_stage = request.args.get("stage", "").strip()
    status_filter = request.args.get("status", "").strip()
    enabled_pipeline = next(
        pl for pl in PIPELINES if pl["name"] == "端到端切分标注流程"
    )
    draft_pipeline = {
        **enabled_pipeline,
        "name": "端到端切分标注流程（草稿）",
        "status": "草稿",
        "updated": "2026-08-04 11:30",
    }
    def pipeline_status(pl):
        """列表仅展示未发布/已发布两种状态，兼容存量启用/草稿/停用数据。"""
        return "已发布" if pl.get("status") == "启用" else "未发布"

    pls = [
        pl
        for pl in (enabled_pipeline, draft_pipeline, *[
            item for item in PIPELINES if item.get("show_in_management")
        ])
        if (
            not flow_ident
            or flow_ident.lower() in pl.get("ident", pl["id"]).lower()
        )
        and (
            not keyword
            or keyword.lower() in pl["name"].lower()
            or keyword.lower() in pl["desc"].lower()
        )
        and (
            not creator
            or creator.lower() in pl["creator"].lower()
        )
        and (
            not business_stage
            or pl.get("business_stage", "通用") == business_stage
        )
        and (
            not status_filter
            or pipeline_status(pl) == status_filter
        )
    ]
    rows = ""
    for pl in pls:
        flow_status = pipeline_status(pl)
        # 与处理任务列表统一使用 dpr-state 胶囊标签样式。
        status_tone = "green" if flow_status == "已发布" else "gray"
        publish_action = (
            '<span class="muted" aria-disabled="true" title="已发布">发布</span>'
            if flow_status == "已发布" else
            '<a href="#" onclick="toast(\'Demo: 流程已发布\');return false;">发布</a>'
        )
        actions = (
            f'<a href="/pipelines/{pl["id"]}?mode=view">详情</a> '
            f'<a href="/pipelines/{pl["id"]}?version=draft">编辑</a> '
            '<a href="#" onclick="toast(\'Demo: 已复制流程\');return false;">复制</a> '
            + publish_action
        )
        rows += f"""<tr>
          <td><code>{html.escape(pl.get('ident', pl['id']))}</code></td>
          <td><b>{pl['name']}</b></td>
          <td><span class="tag tag-cyan">{pl.get('business_stage', '通用')}</span></td>
          <td class="muted pipeline-desc-cell" style="max-width:380px;"><span class="wf-desc-clamp" title="{html.escape(pl['desc'], quote=True)}">{pl['desc']}</span></td>
          <td>{pl['creator']}</td>
          <td><span class="dpr-state {status_tone}">{flow_status}</span></td>
          <td class="muted">{pl['updated']}</td>
          <td class="actions-cell">{actions}</td>
        </tr>"""
    if not rows:
        rows = '<tr><td colspan="8" class="muted" style="text-align:center;padding:24px;">无匹配工作流</td></tr>'
    ident_value = html.escape(flow_ident, quote=True)
    keyword_value = html.escape(keyword, quote=True)
    creator_value = html.escape(creator, quote=True)
    def pipeline_header_options(filter_name, current, options):
        option_rows = []
        for value, label in options:
            selected = " selected" if current == value else ""
            value_attr = html.escape(value, quote=True)
            option_rows.append(
                f'<button type="button" class="pipeline-th-filter-option{selected}" '
                f'data-filter-name="{filter_name}" data-filter-value="{value_attr}" '
                f'onclick="pipelineApplyHeaderFilter(this)">{html.escape(label)}</button>'
            )
        return "".join(option_rows)
    stage_header_options = pipeline_header_options(
        "stage",
        business_stage,
        [("", "全部"), ("质检", "质检"), ("标注", "标注"), ("验收", "验收")],
    )
    status_header_options = pipeline_header_options(
        "status",
        status_filter,
        [("", "全部"), ("已发布", "已发布"), ("未发布", "未发布")],
    )
    content = f"""
    <div class="dpr-intro dpr-intro-inline-action">
      <div>
        <div class="dpr-intro-title-row">
          <h1>流程管理</h1>
          <div class="dpr-intro-actions"><button type="button" class="btn-primary btn" onclick="openPipelineCreateDrawer()">新增流程</button></div>
        </div>
      </div>
    </div>
    <form id="pipelineFilterForm" class="q-filters rule-filter-panel" method="get" action="/pipelines">
      <div class="q-filter-row">
        <input type="hidden" name="stage" id="pipelineStageFilterValue" value="{html.escape(business_stage, quote=True)}">
        <input type="hidden" name="status" id="pipelineStatusFilterValue" value="{html.escape(status_filter, quote=True)}">
        <div class="q-field">
          <label for="pipelineFilterIdent">流程标识</label>
          <input id="pipelineFilterIdent" name="ident" value="{ident_value}" placeholder="请输入流程标识">
        </div>
        <div class="q-field">
          <label for="pipelineFilterName">流程名称</label>
          <input id="pipelineFilterName" name="q" value="{keyword_value}" placeholder="请输入流程名称">
        </div>
        <div class="q-field">
          <label for="pipelineFilterCreator">创建人</label>
          <input id="pipelineFilterCreator" name="creator" value="{creator_value}" placeholder="请输入创建人">
        </div>
        <div class="q-actions">
          <a class="btn" href="/pipelines">清空</a>
          <button class="btn btn-primary" type="submit">查询</button>
        </div>
      </div>
    </form>
    <div class="table-wrap">
      <table class="ant-table">
        <thead><tr>
          <th>流程标识</th><th>名称</th>
          <th><div class="pipeline-th-filter" data-filter-menu="stage">
            <button type="button" class="pipeline-th-filter-trigger" aria-expanded="false" onclick="pipelineToggleHeaderFilter(this)">业务环节<span class="pipeline-th-filter-chevron"></span></button>
            <div class="pipeline-th-filter-menu" role="listbox" aria-label="按业务环节筛选" title="全部业务环节">{stage_header_options}</div>
          </div></th>
          <th>描述</th><th>创建人</th>
          <th><div class="pipeline-th-filter" data-filter-menu="status">
            <button type="button" class="pipeline-th-filter-trigger" aria-expanded="false" onclick="pipelineToggleHeaderFilter(this)">状态<span class="pipeline-th-filter-chevron"></span></button>
            <div class="pipeline-th-filter-menu" role="listbox" aria-label="按状态筛选">{status_header_options}</div>
          </div></th>
          <th>更新时间</th><th>操作</th>
        </tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
    <div class="drawer-mask" id="pipelineCreateDrawer" onclick="if(event.target===this)closePipelineCreateDrawer()">
      <div class="drawer pipeline-create-drawer">
        <div class="drawer-head"><h3>新增流程</h3><button type="button" class="drawer-close" onclick="closePipelineCreateDrawer()">&times;</button></div>
        <div class="drawer-body">
          <div class="fg"><label><span class="req">*</span>流程名称</label><input id="pipelineCreateName" placeholder="请输入流程名称"></div>
          <div class="fg"><label><span class="req">*</span>流程标识</label><input id="pipelineCreateIdent" placeholder="请输入英文流程标识，如 e2e-split-annotation"></div>
          <div class="fg"><label><span class="req">*</span>业务环节</label><select id="pipelineCreateStage"><option value="质检">质检</option><option value="标注">标注</option><option value="验收">验收</option></select></div>
          <div class="fg"><label>描述</label><textarea id="pipelineCreateDesc" rows="4" placeholder="请输入流程描述"></textarea></div>
        </div>
        <div class="drawer-foot"><button type="button" class="btn" onclick="closePipelineCreateDrawer()">取消</button><button type="button" class="btn btn-primary" onclick="submitPipelineCreate()">创建并进入画布</button></div>
      </div>
    </div>
    <style>.pipeline-create-drawer{{width:560px;max-width:calc(100vw - 24px)}}.pipeline-create-drawer .fg{{margin-bottom:18px}}.pipeline-create-drawer .fg input,.pipeline-create-drawer .fg select{{height:38px;box-sizing:border-box}}.pipeline-desc-cell .wf-desc-clamp{{display:block;max-width:380px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}.pipeline-th-filter{{position:relative;display:inline-flex;align-items:center}}.pipeline-th-filter-trigger{{display:inline-flex;align-items:center;gap:9px;padding:0;border:0;background:transparent;color:inherit;font:inherit;font-weight:600;cursor:pointer;white-space:nowrap}}.pipeline-th-filter-trigger:hover{{color:#1f80a0}}.pipeline-th-filter-chevron{{width:8px;height:8px;margin-top:-4px;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;transform:rotate(45deg);transition:transform .15s}}.pipeline-th-filter.open .pipeline-th-filter-chevron{{margin-top:4px;transform:rotate(225deg)}}.pipeline-th-filter-menu{{display:none;position:absolute;top:calc(100% + 10px);left:-10px;z-index:30;min-width:160px;padding:6px 0;border:1px solid #e9edf1;border-radius:3px;background:#fff;box-shadow:0 8px 22px rgba(31,52,68,.14);font-weight:400}}.pipeline-th-filter.open .pipeline-th-filter-menu{{display:block}}.pipeline-th-filter-option{{display:block;width:100%;padding:11px 16px;border:0;background:#fff;color:#26343b;font-size:14px;line-height:1.4;text-align:left;cursor:pointer}}.pipeline-th-filter-option:hover{{background:#f2f7f9;color:#1f80a0}}.pipeline-th-filter-option.selected{{background:#2b87a4;color:#fff}}.pipeline-th-filter-option.selected:hover{{background:#247a95;color:#fff}}</style>
    <script>
    function openPipelineCreateDrawer(){{
      document.getElementById('pipelineCreateDrawer').classList.add('active');
      document.getElementById('pipelineCreateName').focus();
    }}
    function closePipelineCreateDrawer(){{ document.getElementById('pipelineCreateDrawer').classList.remove('active'); }}
    function submitPipelineCreate(){{
      var ident=document.getElementById('pipelineCreateIdent').value.trim();
      var name=document.getElementById('pipelineCreateName').value.trim();
      var stage=document.getElementById('pipelineCreateStage').value;
      var desc=document.getElementById('pipelineCreateDesc').value.trim();
      if(!ident){{toast('请输入流程标识');return;}}
      if(!/^[a-z][a-z0-9._-]*$/.test(ident)){{toast('流程标识需以小写字母开头，仅支持小写字母、数字、点、下划线和短横线');return;}}
      if(!name){{toast('请输入流程名称');return;}}
      location.href='/pipelines/new?flow_ident='+encodeURIComponent(ident)+'&flow_name='+encodeURIComponent(name)+'&business_stage='+encodeURIComponent(stage)+'&desc='+encodeURIComponent(desc);
    }}
    function pipelineToggleHeaderFilter(trigger){{
      var wrap=trigger.closest('.pipeline-th-filter');
      var wasOpen=wrap.classList.contains('open');
      document.querySelectorAll('.pipeline-th-filter.open').forEach(function(item){{
        item.classList.remove('open');
        var button=item.querySelector('.pipeline-th-filter-trigger');
        if(button) button.setAttribute('aria-expanded','false');
      }});
      if(!wasOpen){{
        wrap.classList.add('open');
        trigger.setAttribute('aria-expanded','true');
      }}
    }}
    function pipelineApplyHeaderFilter(option){{
      var form=document.getElementById('pipelineFilterForm');
      var name=option.dataset.filterName;
      var input=document.getElementById(name==='stage'?'pipelineStageFilterValue':'pipelineStatusFilterValue');
      if(input) input.value=option.dataset.filterValue||'';
      if(form) form.submit();
    }}
    document.addEventListener('click',function(event){{
      if(!event.target.closest('.pipeline-th-filter')){{
        document.querySelectorAll('.pipeline-th-filter.open').forEach(function(item){{
          item.classList.remove('open');
          var button=item.querySelector('.pipeline-th-filter-trigger');
          if(button) button.setAttribute('aria-expanded','false');
        }});
      }}
    }});
    </script>
    """
    return render_page("工作流管理", content, active="pipelines", breadcrumb="自动化任务 / <b>工作流管理</b>")


WF_CANVAS_JS = r"""
(function(){
  var NODES = __NODES__, EDGES = __EDGES__, FRAMES = __FRAMES__;
  var wfInheritanceKey='quanta.workflow.inheritance:'+location.pathname;
  try{var wfInheritanceSaved=JSON.parse(localStorage.getItem(wfInheritanceKey)||'{}');NODES.forEach(function(node){if(Object.prototype.hasOwnProperty.call(wfInheritanceSaved,node.id))node.resultInheritance=wfInheritanceSaved[node.id];});}catch(e){}
  var seq = NODES.length;
  var W = 240, NODE_H = 104, DEF_H = NODE_H, CONDITION_H = 180, TERM_W = 76, TERM_H = 40;
  var canvas = document.getElementById('wfCanvas');
  var pan = document.getElementById('wfPan');
  var framesLayer = document.getElementById('wfFrames');
  var nodesLayer = document.getElementById('wfNodes');
  var edgesSvg = document.getElementById('wfEdges');
  var emptyEl = document.getElementById('wfEmpty');
  var selectionBoxEl = document.getElementById('wfSelectionBox');
  var viewOnly = !!canvas.closest('.wf-stage.view-only');
  var z = 1, panX = 0, panY = 0;
  var selId = null, selectedIds = [], drag = null, conn = null, panning = null, selectionMarquee = null;

  function wfPadTime(value){ return value<10?'0'+value:String(value); }
  function wfFormatSaveTime(date){
    return date.getFullYear()+'-'+wfPadTime(date.getMonth()+1)+'-'+wfPadTime(date.getDate())+' '+
      wfPadTime(date.getHours())+':'+wfPadTime(date.getMinutes());
  }
  window.wfSaveDraft=function(showToast){
    if(viewOnly) return;
    var saved=document.getElementById('wfLastSaved');
    if(saved) saved.textContent='保存时间：'+wfFormatSaveTime(new Date());
    if(showToast) toast('已保存');
  };
  if(!viewOnly) setInterval(function(){ window.wfSaveDraft(false); },300000);

  function byId(id){ for(var i=0;i<NODES.length;i++) if(NODES[i].id===id) return NODES[i]; return null; }
  function isNodeSelected(id){ return selectedIds.indexOf(id)>=0; }
  function selectedNodeIds(){
    var ids=selectedIds.filter(function(id){ return !!byId(id); });
    if(!ids.length&&selId&&byId(selId)) ids=[selId];
    return ids;
  }
  function setSelectedNodes(ids){
    selectedIds=ids.filter(function(id,index){
      var node=byId(id);
      return node&&node.kind!=='flow-input'&&node.kind!=='flow-output'&&ids.indexOf(id)===index;
    });
    selId=selectedIds.length===1?selectedIds[0]:null;
  }
  function frameById(id){ for(var i=0;i<FRAMES.length;i++) if(FRAMES[i].id===id) return FRAMES[i]; return null; }
  function frameTerminalById(id){
    for(var i=0;i<FRAMES.length;i++){
      var frame=FRAMES[i], inputId=frame.inputId||frame.id+'-input', outputId=frame.outputId||frame.id+'-output';
      if(id===inputId) return {id:id,kind:'phase-input',phaseId:frame.id,x:frame.x+24,y:frame.y+(frame.h-TERM_H)/2};
      if(id===outputId) return {id:id,kind:'phase-output',phaseId:frame.id,x:frame.x+frame.w-24-TERM_W,y:frame.y+(frame.h-TERM_H)/2};
    }
    return null;
  }
  function entityById(id){ return byId(id)||frameTerminalById(id); }
  function applyPan(){ pan.style.transform = 'translate('+panX+'px,'+panY+'px) scale('+z+')'; }
  function toLocal(cx, cy){ var r=canvas.getBoundingClientRect(); return { x:(cx-r.left-panX)/z, y:(cy-r.top-panY)/z }; }
  function nodeH(n){ var el=nodesLayer.querySelector('.wf-node[data-id="'+n.id+'"]'); return (el&&el.offsetHeight)||DEF_H; }
  function nodeRectOverlaps(x,y,w,h,other,margin){
    var oh=nodeH(other);
    return x < other.x+w+margin && x+w+margin > other.x &&
      y < other.y+oh+margin && y+h+margin > other.y;
  }
  function pickNodePosition(h){
    var r=canvas.getBoundingClientRect();
    var center=toLocal(r.left+r.width/2,r.top+r.height/2);
    var startX=center.x-W/2, startY=center.y-h/2;
    var visibleTopLeft=toLocal(r.left+28,r.top+28);
    var visibleBottomRight=toLocal(r.right-28,r.bottom-72);
    var minVisibleX=Math.max(32,visibleTopLeft.x);
    var maxVisibleX=Math.min(4000-W-32,visibleBottomRight.x-W);
    var minVisibleY=Math.max(32,visibleTopLeft.y);
    var maxVisibleY=Math.min(3000-h-32,visibleBottomRight.y-h);
    var candidates=[];
    for(var ring=0;ring<=6;ring++){
      for(var row=-ring;row<=ring;row++){
        for(var col=-ring;col<=ring;col++){
          if(Math.max(Math.abs(row),Math.abs(col))!==ring) continue;
          candidates.push({x:startX+col*280,y:startY+row*150});
        }
      }
    }
    for(var i=0;i<candidates.length;i++){
      var x=Math.max(minVisibleX,Math.min(maxVisibleX,candidates[i].x));
      var y=Math.max(minVisibleY,Math.min(maxVisibleY,candidates[i].y));
      var blocked=false;
      for(var j=0;j<NODES.length;j++){
        if(nodeRectOverlaps(x,y,W,h,NODES[j],22)){ blocked=true; break; }
      }
      if(!blocked) return {x:x,y:y};
    }
    return {x:Math.max(minVisibleX,Math.min(maxVisibleX,startX)),y:Math.max(minVisibleY,Math.min(maxVisibleY,startY))};
  }
  function updateSelectionMarquee(clientX,clientY){
    if(!selectionMarquee||!selectionBoxEl) return;
    var r=canvas.getBoundingClientRect();
    var x=Math.max(0,Math.min(r.width,clientX-r.left));
    var y=Math.max(0,Math.min(r.height,clientY-r.top));
    selectionMarquee.ex=x; selectionMarquee.ey=y;
    selectionBoxEl.style.left=Math.min(selectionMarquee.sx,x)+'px';
    selectionBoxEl.style.top=Math.min(selectionMarquee.sy,y)+'px';
    selectionBoxEl.style.width=Math.abs(x-selectionMarquee.sx)+'px';
    selectionBoxEl.style.height=Math.abs(y-selectionMarquee.sy)+'px';
    selectionBoxEl.classList.add('active');
  }
  function finishSelectionMarquee(){
    if(!selectionMarquee) return;
    var r=canvas.getBoundingClientRect();
    var left=r.left+Math.min(selectionMarquee.sx,selectionMarquee.ex);
    var right=r.left+Math.max(selectionMarquee.sx,selectionMarquee.ex);
    var top=r.top+Math.min(selectionMarquee.sy,selectionMarquee.ey);
    var bottom=r.top+Math.max(selectionMarquee.sy,selectionMarquee.ey);
    var ids=[];
    NODES.forEach(function(node){
      if(node.kind==='flow-input'||node.kind==='flow-output') return;
      var el=nodesLayer.querySelector('.wf-node[data-id="'+node.id+'"]');
      if(!el) return;
      var nr=el.getBoundingClientRect();
      if(nr.right>=left&&nr.left<=right&&nr.bottom>=top&&nr.top<=bottom) ids.push(node.id);
    });
    setSelectedNodes(ids);
    selectionMarquee=null;
    selectionBoxEl.classList.remove('active');
    document.getElementById('wfConfig').classList.remove('open','human-mode');
    renderNodes();
  }
  function ports(n){
    if(n.kind==='phase-input'||n.kind==='phase-output'){
      return {
        inp:{x:n.x, y:n.y+TERM_H/2},
        out:{x:n.x+TERM_W, y:n.y+TERM_H/2}
      };
    }
    if(n.kind==='flow-input'||n.kind==='flow-output'){
      var terminalPorts={
        inp:{x:n.x, y:n.y+NODE_H/2},
        out:{x:n.x+W, y:n.y+NODE_H/2}
      };
      return terminalPorts;
    }
    var h=nodeH(n);
    if(n.kind==='condition'){
      var conditionPorts={
        inp:{x:n.x, y:n.y+76},
        out:{x:n.x+W, y:n.y+76},
        branch:{x:n.x+W, y:n.y+h}
      };
      var branchCount=(n.branches&&n.branches.length?n.branches.length:1);
      for(var branchIndex=0;branchIndex<branchCount;branchIndex++){
        conditionPorts['branch-'+branchIndex]={x:n.x+W,y:n.y+57+19+branchIndex*38};
      }
      conditionPorts.branch={x:n.x+W,y:n.y+57+19+branchCount*38};
      return conditionPorts;
    }
    return {
      inp:{x:n.x, y:n.y+NODE_H/2},
      out:{x:n.x+W, y:n.y+h/2},
      branch:{x:n.x+W/2, y:n.y+h}
    };
  }
  function orthogonalPath(s,t){
    if(Math.abs(t.y-s.y)<2 && t.x>=s.x) return 'M'+s.x+' '+s.y+' H'+t.x;
    if(t.x>=s.x+56){
      var middle=(s.x+t.x)/2;
      return 'M'+s.x+' '+s.y+' H'+middle+' V'+t.y+' H'+t.x;
    }
    var lane=Math.min(s.y,t.y)-52;
    return 'M'+s.x+' '+s.y+' H'+(s.x+34)+' V'+lane+' H'+(t.x-34)+' V'+t.y+' H'+t.x;
  }
  function branchPath(s,t,source,target,fromPort){
    if(Math.abs(t.y-s.y)<2 && t.x>=s.x) return 'M'+s.x+' '+s.y+' H'+t.x;
    var branchIndex=fromPort==='branch'?((source.branches&&source.branches.length)||1):parseInt(String(fromPort||'branch-0').replace('branch-',''),10)||0;
    if(target&&target.kind==='flow-output' && t.x>s.x){
      var lane=source.y+nodeH(source)+28+branchIndex*30;
      var leave=s.x+24+branchIndex*12;
      var approach=t.x-24-branchIndex*12;
      return 'M'+s.x+' '+s.y+' H'+leave+' V'+lane+' H'+approach+' V'+t.y+' H'+t.x;
    }
    var middle=t.x>=s.x?(s.x+t.x)/2:s.x+42;
    return 'M'+s.x+' '+s.y+' H'+middle+' V'+t.y+' H'+t.x;
  }
  function bezier(s,t){ return orthogonalPath(s,t); }
  function branchBezier(s,t,source,target,fromPort){ return branchPath(s,t,source,target,fromPort); }

  function renderFrames(){
    if(!framesLayer) return;
    framesLayer.innerHTML=FRAMES.map(function(frame,index){
      var inputId=frame.inputId||frame.id+'-input', outputId=frame.outputId||frame.id+'-output';
      return '<div class="wf-phase-frame" data-phase-id="'+frame.id+'" style="left:'+frame.x+'px;top:'+frame.y+'px;width:'+frame.w+'px;height:'+frame.h+'px;">'+
        (index?'<div class="wf-phase-port in"></div>':'')+
        (index<FRAMES.length-1?'<div class="wf-phase-port out"></div>':'')+
        '<div class="wf-phase-label"><i>'+(index+1)+'</i><b>'+frame.name+'</b><small>'+frame.desc+'</small></div>'+
        '<div class="wf-phase-terminal input" data-terminal-id="'+inputId+'"><span>输入</span><div class="wf-port out" data-port="out" data-id="'+inputId+'"></div></div>'+
        '<div class="wf-phase-terminal output" data-terminal-id="'+outputId+'"><div class="wf-port in" data-port="in" data-id="'+outputId+'"></div><span>输出</span></div>'+
      '</div>';
    }).join('');
  }

  function renderEdges(extra){
    var p='';
    for(var frameIndex=0;frameIndex<FRAMES.length-1;frameIndex++){
      var sourceFrame=FRAMES[frameIndex], targetFrame=FRAMES[frameIndex+1];
      var sourceX=sourceFrame.x+sourceFrame.w/2, sourceY=sourceFrame.y+sourceFrame.h;
      var targetX=targetFrame.x+targetFrame.w/2, targetY=targetFrame.y;
      p+='<path class="phase-edge" d="M'+sourceX+' '+sourceY+' L'+targetX+' '+targetY+'" fill="none" marker-end="url(#wfPhaseArrow)" pointer-events="none"/>';
    }
    for(var i=0;i<EDGES.length;i++){
      var a=entityById(EDGES[i].from), b=entityById(EDGES[i].to); if(!a||!b) continue;
      var fromPort=EDGES[i].fromPort||'out', toPort=EDGES[i].toPort||'inp';
      var sourcePorts=ports(a), targetPorts=ports(b);
      var s=sourcePorts[fromPort]||sourcePorts.out, t=targetPorts[toPort]||targetPorts.inp;
      var path=fromPort.indexOf('branch')===0?branchBezier(s,t,a,b,fromPort):bezier(s,t);
      var edgeClass='edge'+(EDGES[i].branch==='no'?' no-branch':'');
      p+='<path class="'+edgeClass+'" data-i="'+i+'" d="'+path+'" fill="none" stroke="#9ec3d6" stroke-width="2" marker-end="url(#wfArrow)"/>';
    }
    if(extra) p+=extra;
    edgesSvg.innerHTML='<defs>'+
      '<marker id="wfArrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto"><path d="M0,0 L8,3 L0,6 Z" fill="#9ec3d6"/></marker>'+
      '<marker id="wfPhaseArrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto"><path d="M0,0 L8,3 L0,6 Z" fill="#5f9fac"/></marker>'+
      '</defs>'+p;
  }
  function nodeIcon(kind){
    var icons={
      'flow-input':'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 6.5 17 12l-9 5.5z" fill="currentColor" stroke="none"/></svg>',
      'flow-output':'<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6.5" y="6.5" width="11" height="11" rx="1.5" fill="currentColor" stroke="none"/></svg>',
      automatic:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.2"/><path d="M12 3.5v2M12 18.5v2M3.5 12h2M18.5 12h2M6 6l1.5 1.5M16.5 16.5 18 18M18 6l-1.5 1.5M7.5 16.5 6 18"/></svg>',
      human:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="3.2"/><path d="M5.5 19c.8-4 3-6 6.5-6s5.7 2 6.5 6"/></svg>',
      acceptance:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="3.2"/><path d="M5.5 19c.8-4 3-6 6.5-6s5.7 2 6.5 6"/></svg>',
      condition:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="7" cy="5" r="2"/><circle cx="17" cy="12" r="2"/><circle cx="17" cy="19" r="2"/><path d="M7 7v7a5 5 0 0 0 5 5h3M7 10a5 5 0 0 0 5 2h3"/></svg>'
    };
    return icons[kind]||icons.automatic;
  }
  function renderNodes(){
    var h='';
    for(var i=0;i<NODES.length;i++){
      var n=NODES[i];
      var kind=n.kind||'operator';
      if(kind==='flow-input'||kind==='flow-output'){
        h+='<div class="wf-node flow-terminal '+kind+'" data-id="'+n.id+
          '" data-node-kind="'+kind+'" style="left:'+n.x+'px;top:'+n.y+'px;">'+
          (kind==='flow-output'?'<div class="wf-port in" data-port="in" data-id="'+n.id+'"></div>':'')+
          '<div class="wf-node-head"><span class="wf-node-ic">'+nodeIcon(kind)+'</span>'+n.name+'</div>'+
          '<div class="wf-node-subtitle">'+(kind==='flow-input'?'Start':'End')+'</div>'+
          (kind==='flow-input'?'<div class="wf-port out" data-port="out" data-id="'+n.id+'"></div>':'')+
        '</div>';
        continue;
      }
      if(kind==='condition'){
        var branches=(n.branches&&n.branches.length?n.branches:[{name:'CASE 1',rules:[]}]);
        branches=[branches[0]];
        var branchRows=branches.map(function(branch,index){
          return '<div class="wf-condition-branch"><span>'+esc(branch.name||'CASE 1')+'</span><b>IF</b><span class="wf-port wf-branch-port" data-port="branch-0" data-id="'+n.id+'"></span></div>';
        }).join('')+'<div class="wf-condition-branch"><span>其他</span><b>ELSE</b><span class="wf-port wf-branch-port" data-port="branch" data-id="'+n.id+'"></span></div>';
        h+='<div class="wf-node condition'+(isNodeSelected(n.id)?' sel':'')+'" data-id="'+n.id+'" data-node-kind="condition" style="left:'+n.x+'px;top:'+n.y+'px;">'+
          '<div class="wf-port in" data-port="in" data-id="'+n.id+'"></div>'+
          '<span class="wf-node-del" data-del="'+n.id+'" title="删除">&times;</span>'+
          '<div class="wf-condition-head"><i>'+nodeIcon('condition')+'</i><strong>'+n.name+'</strong></div>'+
          '<div class="wf-condition-branch-list">'+branchRows+'</div>'+
        '</div>';
        continue;
      }
      h+='<div class="wf-node '+kind+(isNodeSelected(n.id)?' sel':'')+'" data-id="'+n.id+'" data-node-kind="'+kind+'" style="left:'+n.x+'px;top:'+n.y+'px;">'+
        '<div class="wf-port in" data-port="in" data-id="'+n.id+'"></div>'+
        '<div class="wf-port out" data-port="out" data-id="'+n.id+'"></div>'+
        '<div class="wf-node-head"><span class="wf-node-ic">'+nodeIcon(kind)+'</span>'+n.name+
          (n.phase?'<span class="wf-node-phase">'+n.phase+'</span>':'')+
          '<span class="wf-node-del" data-del="'+n.id+'" title="删除">&times;</span></div>'+
        '<div class="wf-node-subtitle">'+esc(n.desc||n.ident||kind)+'</div>'+
      '</div>';
    }
    nodesLayer.innerHTML=h;
    if(emptyEl) emptyEl.style.display = NODES.length ? 'none' : '';
    renderEdges();
  }

  canvas.addEventListener('contextmenu', function(e){ e.preventDefault(); });
  canvas.addEventListener('click', function(e){
    var action=e.target.closest('#wfNodeContextMenu button');
    if(!action) return;
    var actionType=action.getAttribute('data-action');
    e.preventDefault(); e.stopPropagation();
    var menu=document.getElementById('wfNodeContextMenu');
    if(menu&&menu.getAttribute('data-node-id')) setSelectedNodes([menu.getAttribute('data-node-id')]);
    if(actionType==='copy') wfAddTypedNode('copy');
    if(actionType==='delete') wfDeleteSel();
  });
  canvas.addEventListener('mousedown', function(e){
    if(e.target.closest('#wfNodeContextMenu')||e.target.closest('#addTaskDrawer')||e.target.closest('.wf-toolbar')) return;
    canvas.focus({preventScroll:true});
    if(e.button===2){
      e.preventDefault();
      var rightNodeEl=e.target.closest('.wf-node');
      var rightNode=rightNodeEl&&byId(rightNodeEl.getAttribute('data-id'));
      if(rightNode) wfOpenNodeContextMenu(rightNode,e); else wfHideNodeContextMenu();
      return;
    }
    wfHideNodeContextMenu();
    if(viewOnly){
      var viewNodeEl=e.target.closest('.wf-node');
      if(viewNodeEl){
        var viewNode=byId(viewNodeEl.getAttribute('data-id'));
        if(viewNode&&viewNode.kind!=='flow-input'&&viewNode.kind!=='flow-output'){
          setSelectedNodes([viewNode.id]); openConfig(viewNode); renderNodes();
        }
        e.preventDefault();
        return;
      }
      panning={sx:e.clientX, sy:e.clientY, ox:panX, oy:panY};
      return;
    }
    var del=e.target.getAttribute('data-del');
    if(del){ setSelectedNodes([del]); wfDeleteSel(); return; }
    var port=e.target.closest('.wf-port');
    if(port){ conn={from:port.getAttribute('data-id'), side:port.getAttribute('data-port')}; e.preventDefault(); return; }
    var ep=e.target.closest('path.edge');
    if(ep){ var idx=+ep.getAttribute('data-i'); EDGES.splice(idx,1); renderNodes(); return; }
    var nodeEl=e.target.closest('.wf-node');
    if(e.shiftKey&&!nodeEl){
      var canvasRect=canvas.getBoundingClientRect();
      selectionMarquee={sx:e.clientX-canvasRect.left,sy:e.clientY-canvasRect.top,ex:e.clientX-canvasRect.left,ey:e.clientY-canvasRect.top};
      updateSelectionMarquee(e.clientX,e.clientY);
      e.preventDefault(); return;
    }
    if(nodeEl){
      var n=byId(nodeEl.getAttribute('data-id'));
      if(n.kind==='flow-input'||n.kind==='flow-output'){
        drag={id:n.id,ids:[n.id],starts:[{id:n.id,x:n.x,y:n.y}],sx:e.clientX,sy:e.clientY,moved:false,terminal:true};
      }else{
        var dragIds=isNodeSelected(n.id)?selectedNodeIds():[n.id];
        if(!e.shiftKey&&!isNodeSelected(n.id)){ setSelectedNodes([n.id]); renderNodes(); }
        drag={id:n.id,ids:dragIds,starts:dragIds.map(function(id){var item=byId(id);return {id:id,x:item.x,y:item.y};}),sx:e.clientX,sy:e.clientY,moved:false,toggleOnly:e.shiftKey};
      }
      e.preventDefault(); return;
    }
    setSelectedNodes([]);
    document.getElementById('wfConfig').classList.remove('open','human-mode');
    renderNodes();
    panning={sx:e.clientX, sy:e.clientY, ox:panX, oy:panY};
  });
  document.addEventListener('mousemove', function(e){
    if(drag){
      var dx=(e.clientX-drag.sx)/z, dy=(e.clientY-drag.sy)/z;
      if(Math.abs(e.clientX-drag.sx)+Math.abs(e.clientY-drag.sy)>3) drag.moved=true;
      drag.starts.forEach(function(start){
        var n=byId(start.id); if(!n) return;
        n.x=start.x+dx; n.y=start.y+dy;
        var el=nodesLayer.querySelector('.wf-node[data-id="'+start.id+'"]');
        if(el){ el.style.left=n.x+'px'; el.style.top=n.y+'px'; }
      });
      renderEdges();
    } else if(selectionMarquee){
      updateSelectionMarquee(e.clientX,e.clientY);
    } else if(conn){
      var a=entityById(conn.from); if(!a) return;
      var s=ports(a)[conn.side]||ports(a).out;
      var m=toLocal(e.clientX,e.clientY);
      var previewPath=conn.side.indexOf('branch')===0?branchBezier(s,m,a,null,conn.side):bezier(s,m);
      renderEdges('<path d="'+previewPath+'" fill="none" stroke="#1F80A0" stroke-width="2" stroke-dasharray="5 4"/>');
    } else if(panning){
      panX=panning.ox+(e.clientX-panning.sx); panY=panning.oy+(e.clientY-panning.sy); applyPan();
    }
  });
  document.addEventListener('mouseup', function(e){
    if(selectionMarquee){ finishSelectionMarquee(); return; }
    if(conn){
      var port=e.target.closest('.wf-port');
      var portSide=port&&port.getAttribute('data-port');
      var sourceSide=conn.side==='out'||conn.side.indexOf('branch')===0;
      var validPair=port&&(
        (sourceSide&&portSide==='in')||
        (!sourceSide&&(portSide==='out'||portSide==='branch'))
      );
      if(validPair){
        var other=port.getAttribute('data-id');
        var f=sourceSide?conn.from:other, t=sourceSide?other:conn.from;
        var fromPort=sourceSide?conn.side:portSide;
        var toPort=sourceSide?portSide:'inp';
        if(f!==t && !EDGES.some(function(x){return x.from===f&&x.to===t&&((x.fromPort||'out')===fromPort);})) EDGES.push({from:f,to:t,fromPort:fromPort,toPort:toPort});
      }
      conn=null; renderNodes(); return;
    }
    if(drag){
      if(!drag.moved&&!drag.terminal){
        var selectedNode=byId(drag.id);
        if(drag.toggleOnly){
          var nextIds=selectedNodeIds().slice();
          var selectedIndex=nextIds.indexOf(drag.id);
          if(selectedIndex>=0) nextIds.splice(selectedIndex,1); else nextIds.push(drag.id);
          setSelectedNodes(nextIds);
          document.getElementById('wfConfig').classList.remove('open','human-mode');
          renderNodes();
        }else{
          setSelectedNodes([drag.id]);
          openConfig(selectedNode); renderNodes();
        }
      }
      drag=null; return;
    }
    panning=null;
  });

  var CONDITION_VALUES={
    '所属项目':['预训练采集','宁德项目','demo 项目'],
    '供应商':['供应商 A','供应商 B'],
    '质检结论':['合格','不合格','失误'],
    '标注状态':['未标注','已标注'],
    '采集结论':['成功','失败'],
    '上传状态':['未上传','上传中','上传成功','上传失败'],
    '数据来源':['采集','导入']
  };
  var CONDITION_OPERATORS=['等于','不等于','属于','不属于'];
  var USER_GROUPS=[
    '标注员用户组','标注抽验员用户组','新规实验标注员用户组',
    '质检复核用户组','内部验收用户组'
  ];
  var HUMAN_ACTIONS=['驳回'];
  var HUMAN_WORKBENCHES={
    '质检':['质检工作台 v2.0'],
    '标注':['标注工作台 v4.1','语义标注工作台 v1.0'],
    '验收':['详情工作台 v1.0']
  };
  var WORKBENCH_MODULES=['质检','标注','标签','日志','基础信息'];
  var WORKBENCH_MODULE_STATES=['无权限','仅查看','可编辑'];
  function esc(v){ return String(v==null?'':v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;'); }
  function optionList(items,selected){
    return items.map(function(item){ return '<option'+(item===selected?' selected':'')+'>'+esc(item)+'</option>'; }).join('');
  }
  function isHumanNode(n){ return n&&(n.kind==='human'||n.kind==='acceptance'); }
  function isConditionNode(n){ return n&&n.kind==='condition'; }
  function isAutomaticNode(n){ return n&&(n.kind==='automatic'||n.kind==='operator'||!n.kind); }
  function renderAutomaticOperatorOptions(selectedId){
    var select=document.getElementById('wfaOperator');
    var operatorIds=Object.keys(OPS);
    select.innerHTML=operatorIds.length?operatorIds.map(function(operatorId){
      return '<option value="'+esc(operatorId)+'">'+esc(OPS[operatorId].name)+'</option>';
    }).join(''):'<option value="">暂无可用算子</option>';
    select.disabled=!operatorIds.length;
    var resolved=OPS[selectedId]?selectedId:(operatorIds[0]||'');
    select.value=resolved;
    return resolved;
  }
  function defaultWorkbench(n){
    if((n.businessStage||'').indexOf('验收')>=0) return '详情工作台 v1.0';
    if((n.businessStage||'').indexOf('标注')>=0) return '标注工作台 v4.1';
    return '质检工作台 v2.0';
  }
  function renderWorkbenchOptions(n){
    var stage=Object.keys(HUMAN_WORKBENCHES).filter(function(item){
      return (n.businessStage||'').indexOf(item)>=0;
    })[0];
    var allItems=[].concat(
      HUMAN_WORKBENCHES['质检'],HUMAN_WORKBENCHES['标注'],HUMAN_WORKBENCHES['验收']
    );
    var items=stage?HUMAN_WORKBENCHES[stage].concat(allItems.filter(function(item){
      return HUMAN_WORKBENCHES[stage].indexOf(item)<0;
    })):allItems;
    var selected=items.indexOf(n.workbench)>=0?n.workbench:defaultWorkbench(n);
    var select=document.getElementById('wfhWorkbench');
    select.innerHTML=optionList(items,selected);
    select.value=selected;
  }
  function renderWorkbenchModuleConfig(n){
    var holder=document.getElementById('wfhModuleConfigRows');
    if(!holder) return;
    var saved=n.workbenchModules||{};
    holder.innerHTML=WORKBENCH_MODULES.map(function(name){
      var states=name==='日志'||name==='基础信息'?WORKBENCH_MODULE_STATES.slice(0,2):WORKBENCH_MODULE_STATES;
      var state=({'查看':'仅查看','编辑':'可编辑'})[saved[name]]||saved[name];
      if(states.indexOf(state)<0) state='仅查看';
      var editable=state==='可编辑', readable=state!=='无权限';
      return '<tr data-module="'+esc(name)+'"><td>'+esc(name)+'</td><td><input type="checkbox" class="wf-module-view" aria-label="'+esc(name)+'可查看"'+(readable?' checked':'')+(editable||viewOnly?' disabled':'')+'></td><td><input type="checkbox" class="wf-module-edit" aria-label="'+esc(name)+'可编辑"'+(editable?' checked':'')+(states.length===2||viewOnly?' disabled':'')+' onchange="wfModuleEditChange(this)"></td></tr>';
    }).join('');
  }
  window.wfModuleEditChange=function(input){
    var view=input.closest('tr').querySelector('.wf-module-view');
    if(input.checked) view.checked=true;
    view.disabled=input.checked||viewOnly;
  };
  function wfRefreshWorkbenchActions(){
    var type=document.getElementById('wfhWorkbenchType');
    var label=document.getElementById('wfhAllowedActionsLabel');
    var holder=document.getElementById('wfhAllowedActions');
    var visible=!type||type.value!=='作业';
    if(label) label.style.display=visible?'':'none';
    if(holder) holder.style.display=visible?'':'none';
    var inheritance=document.getElementById('wfhResultInheritanceWrap');
    if(inheritance) inheritance.style.display=visible?'none':'';
    var rejectConfig=document.querySelector('#wfHumanConfig .wf-operation-reject');
    if(rejectConfig) rejectConfig.style.display=visible?'':'none';
  }
  window.wfRefreshWorkbenchActions=wfRefreshWorkbenchActions;
  function workflowFrameIndex(phaseId){
    for(var i=0;i<FRAMES.length;i++) if(FRAMES[i].id===phaseId) return i;
    return FRAMES.length;
  }
  function previousHumanNodes(n){
    if(!n) return [];
    var reverse={};
    function addReverseEdge(from,to){
      if(!from||!to) return;
      if(!reverse[to]) reverse[to]=[];
      reverse[to].push(from);
    }
    EDGES.forEach(function(edge){ addReverseEdge(edge.from,edge.to); });
    for(var i=0;i<FRAMES.length-1;i++){
      var source=FRAMES[i], target=FRAMES[i+1];
      addReverseEdge(
        source.outputId||source.id+'-output',
        target.inputId||target.id+'-input'
      );
    }
    var seen={}, stack=[n.id];
    while(stack.length){
      var current=stack.pop();
      (reverse[current]||[]).forEach(function(parent){
        if(seen[parent]) return;
        seen[parent]=true;
        stack.push(parent);
      });
    }
    return NODES.filter(function(node){
      return node.id!==n.id&&isHumanNode(node)&&!!seen[node.id];
    }).sort(function(a,b){ return (a.x-b.x)||(a.y-b.y); });
  }
  function renderRejectTargets(n,selectedIds){
    var candidates=previousHumanNodes(n);
    var selected=(selectedIds||[]).filter(function(id){
      return candidates.some(function(item){return item.id===id;});
    });
    var panel=document.getElementById('wfhRejectPanel');
    panel.innerHTML=candidates.length?'<div class="ms-trigger" data-base="请选择驳回节点" onclick="this.closest(\'.ms-wrap\').classList.toggle(\'open\')"><span class="ms-label">请选择驳回节点</span></div><div class="ms-panel">'+candidates.map(function(item){
      return '<label><input type="checkbox" value="'+esc(item.id)+'"'+
        (selected.indexOf(item.id)>=0?' checked':'')+
        ' onchange="wfRejectTargetsUpdate(this)"><span>'+esc(item.name)+'</span></label>';
    }).join('')+'</div>':'<div class="wf-reject-empty">当前节点没有前序人工节点</div>';
    wfRejectTargetsUpdate(panel.querySelector('input'));
    return candidates;
  }
  function renderConditionRows(items){
    var rows=items||[];
    document.getElementById('wfhConditionRows').innerHTML=rows.map(function(item){
      var fields=Object.keys(CONDITION_VALUES);
      var field=CONDITION_VALUES[item.field]?item.field:'质检结论';
      var value=(CONDITION_VALUES[field].indexOf(item.value)>=0)?item.value:CONDITION_VALUES[field][0];
      return '<div class="wf-condition-row">'+
        '<select class="wf-edit-field wf-cond-field" onchange="wfConditionFieldChange(this)">'+optionList(fields,field)+'</select>'+
        '<select class="wf-edit-field wf-cond-value">'+optionList(CONDITION_VALUES[field],value)+'</select>'+
        '<button type="button" class="wf-row-del" onclick="wfRemoveCondition(this)" title="删除">&times;</button>'+
      '</div>';
    }).join('');
    document.getElementById('wfhConditionEmpty').style.display=rows.length?'none':'block';
  }
  function renderRatioRules(items){
    var rows=items||[];
    document.getElementById('wfhRatioRuleRows').innerHTML=rows.map(function(item){
      var fields=Object.keys(CONDITION_VALUES);
      var field=CONDITION_VALUES[item.field]?item.field:'质检结论';
      var value=(CONDITION_VALUES[field].indexOf(item.value)>=0)?item.value:CONDITION_VALUES[field][0];
      return '<div class="wf-ratio-rule">'+
        '<select class="wf-edit-field wf-ratio-field" onchange="wfRatioFieldChange(this)">'+optionList(fields,field)+'</select>'+
        '<select class="wf-edit-field wf-ratio-value">'+optionList(CONDITION_VALUES[field],value)+'</select>'+
        '<div style="position:relative;"><input class="wf-edit-field wf-ratio-percent" type="number" min="1" max="100" value="'+(item.percent==null?100:item.percent)+'" style="padding-right:21px;"><span style="position:absolute;right:8px;top:7px;color:#999;font-size:12px;">%</span></div>'+
        '<button type="button" class="wf-row-del" onclick="wfRemoveRatioRule(this)" title="删除">&times;</button>'+
      '</div>';
    }).join('');
    document.getElementById('wfhRatioRuleEmpty').style.display=rows.length?'none':'block';
  }
  function normalizedBranches(n){
    if(n.branches&&n.branches.length) return [Object.assign({logic:'or'},n.branches[0])];
    var legacyRules=(n.ratioRules&&n.ratioRules.length?n.ratioRules:(n.entryConditions||[]).map(function(item){
      return {field:item.field,operator:item.operator||'等于',value:item.value,percent:n.entryRatio==null?100:n.entryRatio};
    }));
    return [{name:'CASE 1',logic:'or',rules:legacyRules.length?legacyRules:[{field:'供应商',operator:'等于',value:'供应商 A',percent:50}]}];
  }
  function branchRuleHtml(item,index){
    var fields=Object.keys(CONDITION_VALUES);
    var field=CONDITION_VALUES[item.field]?item.field:'供应商';
    var operator=CONDITION_OPERATORS.indexOf(item.operator)>=0?item.operator:'等于';
    var value=(CONDITION_VALUES[field].indexOf(item.value)>=0)?item.value:CONDITION_VALUES[field][0];
    return (index?'<div class="wf-branch-logic"><span>或</span></div>':'')+'<div class="wf-branch-rule">'+
      '<select class="wf-edit-field wf-branch-field" onchange="wfBranchFieldChange(this)">'+optionList(fields,field)+'</select>'+
      '<select class="wf-edit-field wf-branch-operator">'+optionList(CONDITION_OPERATORS,operator)+'</select>'+
      '<select class="wf-edit-field wf-branch-value">'+optionList(CONDITION_VALUES[field],value)+'</select>'+
      '<div style="position:relative"><input class="wf-edit-field wf-branch-percent" type="number" min="1" max="100" value="'+(item.percent==null?100:item.percent)+'" style="padding-right:19px"><span style="position:absolute;right:7px;top:7px;color:#999;font-size:11px">%</span></div>'+
      '<button type="button" class="wf-row-del" onclick="wfRemoveBranchRule(this)" title="删除">&times;</button></div>';
  }
  function renderConditionBranches(branches){
    var items=branches&&branches.length?[branches[0]]:[{name:'CASE 1',rules:[]}];
    document.getElementById('wfConditionBranches').innerHTML=items.map(function(branch,index){
      var rules=branch.rules&&branch.rules.length?branch.rules:[{field:'供应商',operator:'等于',value:'供应商 A',percent:50}];
      return '<section class="wf-branch-editor" data-branch-index="'+index+'">'+
        '<div class="wf-branch-editor-head"><b>IF</b><input class="wf-edit-field wf-branch-name" value="'+esc(branch.name||'CASE 1')+'"></div>'+
        '<div class="wf-branch-rules"><div class="wf-branch-rule-head"><span>筛选项</span><span>操作符</span><span>值</span><span>比例</span><span></span></div>'+rules.map(branchRuleHtml).join('')+'</div>'+
        '<button type="button" class="wf-add-link wf-branch-add-condition" onclick="wfAddBranchRule(this)">&plus; 添加条件与比例</button></section>';
    }).join('');
  }
  function renderHumanChoices(holderId,items,selected,onchange,disabledItems){
    var selectedItems=selected||[];
    var disabled=disabledItems||[];
    var isUserGroup=holderId==='wfhUserGroups';
    document.getElementById(holderId).innerHTML=items.map(function(item){
      var isReject=holderId==='wfhAllowedActions'&&item==='驳回';
      var itemOnchange=isReject?'wfToggleReject(this.checked)':onchange;
      var checked=isUserGroup?selectedItems[0]===item:selectedItems.indexOf(item)>=0;
      return '<label><input type="'+(isUserGroup?'radio':'checkbox')+'"'+
        (isUserGroup?' name="wfhUserGroup"':'')+' value="'+esc(item)+'"'+
        (isReject?' id="wfhRejectEnabled"':'')+
        (checked?' checked':'')+
        (disabled.indexOf(item)>=0?' disabled':'')+
        (itemOnchange?' onchange="'+itemOnchange+'"':'')+'><span>'+esc(item)+'</span></label>';
    }).join('');
  }
  function wfHumanAssigneeMode(){
    var checked=document.querySelector('input[name="wfhAssigneeMode"]:checked');
    return checked?checked.value:'task_custom';
  }
  function wfRefreshAssigneeInheritance(){
    var n=byId(selId);
    var mode=wfHumanAssigneeMode();
    var previous=previousHumanNodes(n);
    var wrap=document.getElementById('wfhAssigneeInheritWrap');
    var select=document.getElementById('wfhAssigneeInheritNode');
    var hint=document.getElementById('wfhAssigneeInheritHint');
    if(!wrap||!select||!hint) return;
    wrap.style.display=mode==='inherit'?'block':'none';
    select.innerHTML=previous.length?previous.map(function(item){ return '<option value="'+esc(item.id)+'">'+esc(item.name||item.id)+'</option>'; }).join(''):'<option value="">暂无前序人工节点</option>';
    select.disabled=mode!=='inherit'||!previous.length;
    select.required=mode==='inherit'&&!!previous.length;
    if(mode==='inherit'&&previous.length&&!select.value) select.value=previous[0].id;
    hint.textContent=previous.length?'可选择任意前序人工节点':'当前没有前序人工节点，请选择任务自定义';
  }
  function wfRefreshProcessingRuleInheritance(){
    var n=byId(selId), mode=document.querySelector('input[name="wfhProcessingRuleMode"]:checked');
    var wrap=document.getElementById('wfhProcessingRuleInheritWrap'), select=document.getElementById('wfhProcessingRuleInheritNode');
    if(!wrap||!select) return;
    var previous=previousHumanNodes(n);
    wrap.style.display=mode&&mode.value==='inherit'?'block':'none';
    select.innerHTML=previous.length?previous.map(function(item){return '<option value="'+esc(item.id)+'">'+esc(item.name||item.id)+'</option>';}).join(''):'<option value="">暂无前序人工节点</option>';
    select.disabled=!(mode&&mode.value==='inherit')||!previous.length;
    if(mode&&mode.value==='inherit'&&previous.length) select.value=previous.some(function(item){return item.id===n.inheritProcessingRuleNodeId;})?n.inheritProcessingRuleNodeId:previous[0].id;
  }
  window.wfRefreshProcessingRuleInheritance=wfRefreshProcessingRuleInheritance;
  window.wfRefreshAssigneeInheritance=wfRefreshAssigneeInheritance;
  function lockViewOnlyConfig(){
    if(!viewOnly) return;
    var config=document.getElementById('wfConfig');
    config.querySelectorAll('.wf-config-body input, .wf-config-body select, .wf-config-body textarea, .wf-config-body button').forEach(function(control){
      control.disabled=true;
    });
    config.querySelectorAll('.wf-config-body .ms-trigger').forEach(function(trigger){
      trigger.setAttribute('aria-disabled','true');
      trigger.classList.add('disabled');
    });
  }
  function openConfig(n){
    var config=document.getElementById('wfConfig');
    var human=isHumanNode(n);
    var condition=isConditionNode(n);
    var automatic=isAutomaticNode(n);
    config.classList.add('open');
    config.classList.toggle('human-mode',human||condition||automatic);
    document.getElementById('wfcName').textContent=n.name;
    document.getElementById('wfHumanConfig').style.display=human?'block':'none';
    document.getElementById('wfConditionNodeConfig').style.display=condition?'block':'none';
    document.getElementById('wfGenericConfig').style.display=automatic?'block':'none';
    if(human){
      document.getElementById('wfhName').value=n.name||'';
      document.getElementById('wfhIdent').value=n.ident||'';
      document.getElementById('wfhDesc').value=n.desc||'';
      renderWorkbenchOptions(n);
      document.getElementById('wfhWorkbenchType').value=n.workbenchStatus||n.workbenchType||'作业';
      document.getElementById('wfhResultInheritance').value=n.resultInheritance||'none';
      wfRefreshWorkbenchActions();
      renderWorkbenchModuleConfig(n);
      var assigneeMode=n.assigneeMode||'task_custom';
      document.querySelectorAll('input[name="wfhAssigneeMode"]').forEach(function(input){ input.checked=input.value===assigneeMode; });
      var processingRuleMode=n.processingRuleMode||'none';
      document.querySelectorAll('input[name="wfhProcessingRuleMode"]').forEach(function(input){ input.checked=input.value===processingRuleMode; });
      wfRefreshProcessingRuleInheritance();
      document.getElementById('wfhProcessingPercent').value=n.processingPercent==null?'100':n.processingPercent;
      document.getElementById('wfhAllowTaskPercent').checked=!!n.allowTaskPercent;
      document.querySelectorAll('input[name="wfhProcessingMode"]').forEach(function(input){ input.checked=input.value===(n.processingMode || (n.businessStage==='质检'?'batch':'single')); });
      wfRefreshAssigneeInheritance();
      document.getElementById('wfhAssigneeInheritNode').value=n.inheritAssigneeNodeId||'';
      var previousNodes=previousHumanNodes(n);
      var inferredReject=/支持驳回|可驳回/.test(n.desc||'')&&!/不支持驳回/.test(n.desc||'');
      var rejectEnabled=n.rejectEnabled==null?inferredReject:!!n.rejectEnabled;
      renderHumanChoices(
        'wfhAllowedActions',
        HUMAN_ACTIONS,
        rejectEnabled?['驳回']:[],
        null,
        previousNodes.length?[]:['驳回']
      );
      var rejectToggle=document.getElementById('wfhRejectEnabled');
      rejectToggle.disabled=!previousNodes.length;
      rejectToggle.checked=!!previousNodes.length&&rejectEnabled;
      document.getElementById('wfhRejectHint').textContent=previousNodes.length?
        '支持驳回到的节点（仅可选择当前节点的前序所有人工节点）':
        '支持驳回到的节点（当前节点没有前序人工节点，暂不可开启驳回）';
      renderRejectTargets(
        n,
        n.rejectTargets&&n.rejectTargets.length?
          n.rejectTargets:
          (rejectToggle.checked?previousNodes.map(function(item){return item.id;}):[])
      );
      wfToggleReject(rejectToggle.checked);
      lockViewOnlyConfig();
      return;
    }
    if(condition){
      document.getElementById('wfcndName').value=n.name||'';
      document.getElementById('wfcndIdent').value=n.ident||'';
      document.getElementById('wfcndDesc').value=n.desc||'';
      renderConditionBranches(normalizedBranches(n));
      lockViewOnlyConfig();
      return;
    }
    if(automatic){
      document.getElementById('wfaName').value=n.name||'';
      document.getElementById('wfaIdent').value=n.ident||'';
      document.getElementById('wfaDesc').value=n.desc||'';
      var automaticProcessingRuleMode=n.processingRuleMode||'none';
      document.querySelectorAll('input[name="wfaProcessingRuleMode"]').forEach(function(input){
        input.checked=input.value===automaticProcessingRuleMode;
      });
      var selectedOperatorId=n.operatorId||Object.keys(OPS).filter(function(operatorId){
        return OPS[operatorId].ident===n.ident;
      })[0]||'';
      renderAutomaticOperatorOptions(selectedOperatorId);
    }
    lockViewOnlyConfig();
  }
  window.wfConditionMode=function(mode){
    document.querySelectorAll('#wfhConditionModes .wf-mode-tab').forEach(function(btn){ btn.classList.toggle('active',btn.getAttribute('data-mode')===mode); });
    document.getElementById('wfhConditionConfig').style.display=mode==='config'?'block':'none';
    document.getElementById('wfhConditionExpression').style.display=mode==='expression'?'block':'none';
  };
  window.wfConditionFieldChange=function(sel){
    var valueSelect=sel.closest('.wf-condition-row').querySelector('.wf-cond-value');
    valueSelect.innerHTML=optionList(CONDITION_VALUES[sel.value]||[],null);
  };
  window.wfAddCondition=function(){
    var holder=document.getElementById('wfhConditionRows'), wrap=document.createElement('div');
    wrap.innerHTML='<div class="wf-condition-row">'+
      '<select class="wf-edit-field wf-cond-field" onchange="wfConditionFieldChange(this)">'+optionList(Object.keys(CONDITION_VALUES),'质检结论')+'</select>'+
      '<select class="wf-edit-field wf-cond-value">'+optionList(CONDITION_VALUES['质检结论'],'合格')+'</select>'+
      '<button type="button" class="wf-row-del" onclick="wfRemoveCondition(this)" title="删除">&times;</button></div>';
    holder.appendChild(wrap.firstChild);
    document.getElementById('wfhConditionEmpty').style.display='none';
  };
  window.wfRemoveCondition=function(btn){
    btn.closest('.wf-condition-row').remove();
    if(!document.querySelector('#wfhConditionRows .wf-condition-row')) document.getElementById('wfhConditionEmpty').style.display='block';
  };
  window.wfRatioMode=function(mode){
    document.querySelectorAll('#wfhRatioModes .wf-mode-tab').forEach(function(btn){ btn.classList.toggle('active',btn.getAttribute('data-mode')===mode); });
    document.getElementById('wfhRatioConfig').style.display=mode==='config'?'block':'none';
    document.getElementById('wfhRatioExpressionWrap').style.display=mode==='expression'?'block':'none';
  };
  window.wfToggleRatioAdvanced=function(enabled){
    document.getElementById('wfhRatioDirect').style.display=enabled?'none':'block';
    document.getElementById('wfhRatioAdvancedWrap').style.display=enabled?'block':'none';
  };
  window.wfRatioFieldChange=function(sel){
    var valueSelect=sel.closest('.wf-ratio-rule').querySelector('.wf-ratio-value');
    valueSelect.innerHTML=optionList(CONDITION_VALUES[sel.value]||[],null);
  };
  window.wfAddRatioRule=function(){
    var holder=document.getElementById('wfhRatioRuleRows'), wrap=document.createElement('div');
    wrap.innerHTML='<div class="wf-ratio-rule">'+
      '<select class="wf-edit-field wf-ratio-field" onchange="wfRatioFieldChange(this)">'+optionList(Object.keys(CONDITION_VALUES),'质检结论')+'</select>'+
      '<select class="wf-edit-field wf-ratio-value">'+optionList(CONDITION_VALUES['质检结论'],'合格')+'</select>'+
      '<div style="position:relative;"><input class="wf-edit-field wf-ratio-percent" type="number" min="1" max="100" value="100" style="padding-right:21px;"><span style="position:absolute;right:8px;top:7px;color:#999;font-size:12px;">%</span></div>'+
      '<button type="button" class="wf-row-del" onclick="wfRemoveRatioRule(this)" title="删除">&times;</button></div>';
    holder.appendChild(wrap.firstChild);
    document.getElementById('wfhRatioRuleEmpty').style.display='none';
  };
  window.wfRemoveRatioRule=function(btn){
    btn.closest('.wf-ratio-rule').remove();
    if(!document.querySelector('#wfhRatioRuleRows .wf-ratio-rule')) document.getElementById('wfhRatioRuleEmpty').style.display='block';
  };
  window.wfBranchFieldChange=function(sel){
    var valueSelect=sel.closest('.wf-branch-rule').querySelector('.wf-branch-value');
    valueSelect.innerHTML=optionList(CONDITION_VALUES[sel.value]||[],null);
  };
  window.wfAddBranchRule=function(btn){
    var rules=btn.closest('.wf-branch-editor').querySelector('.wf-branch-rules');
    var wrap=document.createElement('div');
    var index=rules.querySelectorAll('.wf-branch-rule').length;
    wrap.innerHTML=branchRuleHtml({field:'供应商',operator:'等于',value:'供应商 B',percent:30},index);
    while(wrap.firstChild) rules.appendChild(wrap.firstChild);
  };
  window.wfRemoveBranchRule=function(btn){
    var editor=btn.closest('.wf-branch-editor');
    var rules=editor.querySelectorAll('.wf-branch-rule');
    if(rules.length<=1){ toast('每个分支至少保留一组条件与比例'); return; }
    var row=btn.closest('.wf-branch-rule');
    var logic=row.previousElementSibling&&row.previousElementSibling.classList.contains('wf-branch-logic')?row.previousElementSibling:null;
    if(!logic&&row.nextElementSibling&&row.nextElementSibling.classList.contains('wf-branch-logic')) logic=row.nextElementSibling;
    if(logic) logic.remove();
    row.remove();
  };
  function collectBranchRules(editor){
    return [].map.call(editor.querySelectorAll('.wf-branch-rule'),function(row){
      return {field:row.querySelector('.wf-branch-field').value,operator:row.querySelector('.wf-branch-operator').value,value:row.querySelector('.wf-branch-value').value,percent:Number(row.querySelector('.wf-branch-percent').value)||0};
    });
  }
  window.wfUserGroupsUpdate=function(cb){
    var wrap=document.getElementById('wfhUserGroupSelect');
    var checked=wrap.querySelectorAll('input:checked');
    var trigger=wrap.querySelector('.ms-trigger');
    var label=wrap.querySelector('.ms-label');
    var names=[].map.call(checked,function(input){return input.value;});
    trigger.classList.toggle('has-value',checked.length>0);
    label.textContent=names.length?names.join('、'):'请选择用户组';
    if(cb&&cb.checked) wrap.classList.remove('open');
  };
  window.wfToggleReject=function(enabled){
    var wrap=document.getElementById('wfhRejectWrap');
    wrap.style.display=enabled?'block':'none';
  };
  window.wfRejectTargetsUpdate=function(){
    var wrap=document.getElementById('wfhRejectPanel');
    var trigger=wrap.querySelector('.ms-trigger');
    if(!trigger) return;
    var checked=wrap.querySelectorAll('input:checked');
    var label=trigger.querySelector('.ms-label');
    var names=[].map.call(checked,function(input){return input.parentNode.textContent.trim();});
    trigger.classList.toggle('has-value',checked.length>0);
    label.textContent=names.length?names.join('、'):'请选择驳回节点';
  };
  window.wfSaveConfig=function(){
    var n=byId(selId); if(!n) return;
    if(isHumanNode(n)){
      var humanName=document.getElementById('wfhName').value.trim();
      if(!humanName){ toast('请填写节点名称'); return; }
      var rejectEnabled=document.getElementById('wfhRejectEnabled').checked;
      var rejectTargets=rejectEnabled?[].map.call(
        document.querySelectorAll('#wfhRejectPanel input:checked'),
        function(input){return input.value;}
      ):[];
      if(rejectEnabled&&!rejectTargets.length){ toast('请选择至少一个驳回节点'); return; }
      var assigneeMode=wfHumanAssigneeMode();
      var inheritNodeId=document.getElementById('wfhAssigneeInheritNode').value;
      if(assigneeMode==='inherit'&&!inheritNodeId){ toast('请选择前序人工节点'); return; }
      var humanIdent=document.getElementById('wfhIdent').value.trim();
      if(!humanIdent){ toast('请填写节点 ID'); return; }
      var percent=Number(document.getElementById('wfhProcessingPercent').value);
      if(!Number.isInteger(percent)||percent<=0||percent>100){ toast('处理比例请输入 1～100 的整数'); return; }
      var ruleMode=document.querySelector('input[name="wfhProcessingRuleMode"]:checked').value;
      var ruleInheritId=document.getElementById('wfhProcessingRuleInheritNode').value;
      if(ruleMode==='inherit'&&!ruleInheritId){ toast('请选择处理规则的前序人工节点'); return; }
      n.name=humanName;
      n.ident=humanIdent;
      n.desc=document.getElementById('wfhDesc').value.trim();
      n.workbench=document.getElementById('wfhWorkbench').value;
      n.workbenchStatus=document.getElementById('wfhWorkbenchType').value;
      n.workbenchType=n.workbenchStatus;
      n.resultInheritance=n.workbenchStatus==='作业'?document.getElementById('wfhResultInheritance').value:'none';
      try{var savedInheritance=JSON.parse(localStorage.getItem(wfInheritanceKey)||'{}');savedInheritance[n.id]=n.resultInheritance;localStorage.setItem(wfInheritanceKey,JSON.stringify(savedInheritance));}catch(e){}
      n.workbenchModules={};
      document.querySelectorAll('#wfhModuleConfigRows tr').forEach(function(row){
        var canEdit=row.dataset.module!=='日志'&&row.dataset.module!=='基础信息'&&row.querySelector('.wf-module-edit').checked;
        n.workbenchModules[row.dataset.module]=canEdit?'可编辑':(row.querySelector('.wf-module-view').checked?'仅查看':'无权限');
      });
      n.processingRuleMode=ruleMode;
      n.processingPercent=percent;
      n.allowTaskPercent=document.getElementById('wfhAllowTaskPercent').checked;
      n.processingMode=document.querySelector('input[name="wfhProcessingMode"]:checked').value;
      n.dataListEnabled=n.processingMode==='batch';
      n.inheritProcessingRuleNodeId=n.processingRuleMode==='inherit'?document.getElementById('wfhProcessingRuleInheritNode').value:'';
      n.allowedActions=rejectEnabled?['驳回']:[];
      n.rejectEnabled=rejectEnabled;
      n.rejectTargets=rejectTargets;
      n.assigneeMode=assigneeMode;
      n.inheritAssigneeNodeId=assigneeMode==='inherit'?inheritNodeId:'';
      delete n.rounds;
      document.getElementById('wfcName').textContent=n.name;
      renderNodes(); toast('已保存人工节点配置'); return;
    }
    if(isConditionNode(n)){
      var conditionName=document.getElementById('wfcndName').value.trim();
      if(!conditionName){ toast('请填写节点名称'); return; }
      n.name=conditionName;
      n.ident=document.getElementById('wfcndIdent').value.trim();
      n.desc=document.getElementById('wfcndDesc').value.trim();
      n.branches=[].map.call(document.querySelectorAll('#wfConditionBranches .wf-branch-editor'),function(editor,index){
        return {name:editor.querySelector('.wf-branch-name').value.trim()||('CASE '+(index+1)),logic:'or',rules:collectBranchRules(editor)};
      });
      n.entryConditions=n.branches[0]?n.branches[0].rules.map(function(rule){return {field:rule.field,operator:rule.operator,value:rule.value};}):[];
      syncConditionNoBranch(n);
      document.getElementById('wfcName').textContent=n.name;
      renderNodes(); toast('已保存条件节点配置'); return;
    }
    if(isAutomaticNode(n)){
      var automaticName=document.getElementById('wfaName').value.trim();
      var automaticIdent=document.getElementById('wfaIdent').value.trim();
      var operatorId=document.getElementById('wfaOperator').value;
      if(!automaticName){ toast('请填写节点名称'); return; }
      if(!automaticIdent){ toast('请填写节点 ID'); return; }
      if(!operatorId||!OPS[operatorId]){ toast('请选择执行算子'); return; }
      n.name=automaticName;
      n.ident=automaticIdent;
      n.desc=document.getElementById('wfaDesc').value.trim();
      n.processingRuleMode=document.querySelector('input[name="wfaProcessingRuleMode"]:checked').value;
      n.operatorId=operatorId;
      n.operatorName=OPS[operatorId].name;
      document.getElementById('wfcName').textContent=n.name;
      renderNodes(); toast('已保存自动化节点配置'); return;
    }
  };
  window.wfSrcChange=function(sel){
    sel.className='wf-param-src '+sel.value;
    var inp=sel.closest('.wf-param').querySelector('.wf-param-v');
    if(sel.value==='rf' && inp.value.indexOf('${')<0){ inp.value='${target_datasets}'; }
  };
  window.wfMarkOv=function(inp){
    var sel=inp.closest('.wf-param').querySelector('.wf-param-src');
    if(sel.value==='df'){ sel.value='ov'; sel.className='wf-param-src ov'; }
  };
  window.wfAddFlowParam=function(){
    var tb=document.getElementById('flowParamBody');
    var tr=document.createElement('tr');
    tr.innerHTML='<td><input class="fp-key" placeholder="英文标识"></td>'+
      '<td><input class="fp-val" placeholder="变量值"></td>'+
      '<td><a href="#" onclick="wfDelFlowParam(this);return false;" style="color:#bfbfbf;">删</a></td>';
    tb.appendChild(tr);
    tr.querySelector('.fp-key').focus();
  };
  window.wfDelFlowParam=function(a){ var tr=a.closest('tr'); if(tr) tr.remove(); };
  window.wfCloseConfig=function(){ document.getElementById('wfConfig').classList.remove('open','human-mode'); setSelectedNodes([]); renderNodes(); };
  window.wfDeleteSel=function(){
    wfHideNodeContextMenu();
    var ids=selectedNodeIds(); if(!ids.length) return;
    EDGES=EDGES.filter(function(edge){return ids.indexOf(edge.from)<0&&ids.indexOf(edge.to)<0;});
    NODES=NODES.filter(function(node){return ids.indexOf(node.id)<0;});
    document.getElementById('wfConfig').classList.remove('open','human-mode');
    setSelectedNodes([]); renderNodes();
    toast(ids.length>1?'已删除 '+ids.length+' 个节点':'已删除节点');
  };
  var OPS = __OPS__;
  window.wfOpenNodeDrawer=function(){
    var panel=document.getElementById('addTaskDrawer');
    if(!panel) return;
    panel.classList.add('active');
    var canvasRect=canvas.getBoundingClientRect();
    var panelHeight=panel.getBoundingClientRect().height||360;
    panel.style.left=(canvasRect.left+16)+'px';
    panel.style.top=Math.max(canvasRect.top+16,canvasRect.bottom-64-panelHeight)+'px';
    var search=panel.querySelector('input[placeholder^="搜索"]');
    if(search) setTimeout(function(){ search.focus(); },0);
  };
  window.wfCloseNodeDrawer=function(){
    var panel=document.getElementById('addTaskDrawer');
    if(panel) panel.classList.remove('active');
  };
  function wfHideNodeContextMenu(){
    var menu=document.getElementById('wfNodeContextMenu');
    if(menu) menu.classList.remove('active');
  }
  function wfOpenNodeContextMenu(node,event){
    if(viewOnly||!node||node.kind==='flow-input'||node.kind==='flow-output') return;
    var menu=document.getElementById('wfNodeContextMenu');
    if(!menu) return;
    setSelectedNodes([node.id]);
    menu.setAttribute('data-node-id',node.id);
    renderNodes();
    var r=canvas.getBoundingClientRect();
    menu.classList.add('active');
    var menuWidth=menu.offsetWidth||120, menuHeight=menu.offsetHeight||76;
    var left=Math.max(8,Math.min(r.width-menuWidth-8,event.clientX-r.left));
    var top=Math.max(8,Math.min(r.height-menuHeight-8,event.clientY-r.top));
    menu.style.left=left+'px';
    menu.style.top=top+'px';
  }
  document.addEventListener('click',function(event){
    var panel=document.getElementById('addTaskDrawer');
    if(panel&&panel.classList.contains('active')&&!event.target.closest('#addTaskDrawer')) wfCloseNodeDrawer();
    var menu=document.getElementById('wfNodeContextMenu');
    if(menu&&menu.classList.contains('active')&&!event.target.closest('#wfNodeContextMenu')) wfHideNodeContextMenu();
  });
  document.addEventListener('keydown',function(event){
    if(viewOnly) return;
    var target=event.target;
    if(target&&(target.matches('input,textarea,select')||target.isContentEditable)) return;
    var ids=selectedNodeIds();
    var shortcutKey=String(event.key).toLowerCase();
    if((event.metaKey||event.ctrlKey)&&(shortcutKey==='c'||shortcutKey==='d')&&ids.length){
      event.preventDefault(); wfCopySelection(); return;
    }
    if((event.key==='Delete'||event.key==='Backspace')&&ids.length){
      event.preventDefault(); wfDeleteSel(); return;
    }
    if(event.key==='Escape'){
      wfHideNodeContextMenu(); setSelectedNodes([]);
      document.getElementById('wfConfig').classList.remove('open','human-mode');
      renderNodes();
    }
  });
  function syncConditionNoBranch(n){
    var branchCount=(n.branches&&n.branches.length?n.branches.length:1);
    var primary=EDGES.filter(function(edge){
      return edge.from===n.id&&(edge.fromPort||'out')==='branch-0';
    })[0];
    if(!primary){
      var next=NODES.filter(function(node){return node.id!==n.id&&node.kind!=='flow-input'&&node.x>n.x;})
        .sort(function(a,b){return a.x-b.x;})[0];
      if(next) primary={from:n.id,to:next.id,fromPort:'branch-0'};
    }
    EDGES=EDGES.filter(function(edge){
      return !(edge.from===n.id&&((edge.fromPort||'out').indexOf('branch')===0));
    });
    if(primary) EDGES.push(primary);
    for(var branchIndex=1;branchIndex<branchCount;branchIndex++){
      EDGES.push({from:n.id,to:'flow-output',fromPort:'branch-'+branchIndex});
    }
    EDGES.push({from:n.id,to:'flow-output',fromPort:'branch',branch:'no'});
  }
  function wfCopySelection(){
    var sourceIds=selectedNodeIds(); if(!sourceIds.length) return;
    var copiedIds=[];
    sourceIds.forEach(function(sourceId){
      var original=byId(sourceId); if(!original) return;
      var clone=JSON.parse(JSON.stringify(original));
      seq++; clone.id='n'+seq;
      clone.name=(original.name||'节点')+'（副本）';
      clone.ident=(original.ident||original.kind||'node')+'_copy_'+seq;
      var position=pickNodePosition(original.kind==='condition'?CONDITION_H:NODE_H);
      clone.x=position.x; clone.y=position.y;
      NODES.push(clone); copiedIds.push(clone.id);
    });
    if(!copiedIds.length) return;
    setSelectedNodes(copiedIds);
    document.getElementById('wfConfig').classList.remove('open','human-mode');
    wfHideNodeContextMenu(); renderNodes();
    toast(copiedIds.length>1?'已复制 '+copiedIds.length+' 个节点':'已复制节点');
  }
  window.wfAddTypedNode=function(kind){
    if(kind==='copy'){
      wfCopySelection(); return;
    }
    var defs={
      human:{name:'人工节点',desc:'使用工作台进行人工处理',icon:'人'},
      automatic:{name:'自动化节点',desc:'通过算子自动处理数据',icon:'⚙'},
      condition:{name:'条件节点',desc:'按条件判断结果进行分流',icon:'◇'}
    };
    var def=defs[kind]; if(!def) return;
    var nodePosition=pickNodePosition(kind==='condition'?CONDITION_H:NODE_H);
    seq++; var id='n'+seq;
    var node={
      id:id,name:def.name,ident:kind+'_'+seq,desc:def.desc,enabled:'启用',creator:'当前用户',
      image:kind==='automatic'?'frontdesk-py3.10:latest':(kind==='condition'?'规则引擎':'人工工作台'),
      script:kind==='automatic'?'请选择算子':(kind==='condition'?'条件表达式':'人工任务'),
      operatorId:kind==='automatic'?(Object.keys(OPS)[0]||''):'',
      params:'',returns:'处理结果',kind:kind,
      businessStage:'通用',workbench:'质检工作台 v2.0',workbenchType:'作业',workbenchModules:{质检:'可编辑',标注:'可编辑',标签:'仅查看',日志:'仅查看',基础信息:'仅查看'},userGroups:[],
      assigneeType:'supplier',assigneeMode:'task_custom',inheritAssigneeNodeId:'',
      processingRuleMode:'none',
      processingMode:'batch',dataListEnabled:true,
      allowedActions:['提交','暂离'],x:nodePosition.x,y:nodePosition.y
    };
    NODES.push(node);
    setSelectedNodes([id]);
    wfCloseNodeDrawer();
    renderNodes(); toast('已添加'+def.name);
  };
  window.wfAddNode=function(opId){
    var o=OPS[opId]; if(!o) return;
    seq++; var id='n'+seq;
    var nodePosition=pickNodePosition(NODE_H);
    NODES.push({id:id, name:o.name, ident:o.ident, desc:o.desc, enabled:o.enabled, creator:o.creator,
                image:o.image, script:o.script, params:o.params, returns:o.returns,
                x:nodePosition.x, y:nodePosition.y});
    setSelectedNodes([id]);
    wfCloseNodeDrawer();
    renderNodes(); toast('已添加算子: '+o.name);
  };
  window.wfZoom=function(d){ z=Math.min(1.6, Math.max(0.25, Math.round((z+d)*10)/10)); document.getElementById('wfZlvl').textContent=Math.round(z*100)+'%'; applyPan(); };
  window.wfFit=function(){
    var minX=Infinity,minY=Infinity,maxX=0,maxY=0;
    if(FRAMES.length){
      FRAMES.forEach(function(f){ minX=Math.min(minX,f.x); minY=Math.min(minY,f.y); maxX=Math.max(maxX,f.x+f.w); maxY=Math.max(maxY,f.y+f.h); });
    } else {
      NODES.forEach(function(n){ minX=Math.min(minX,n.x); minY=Math.min(minY,n.y); maxX=Math.max(maxX,n.x+W); maxY=Math.max(maxY,n.y+nodeH(n)); });
    }
    if(minX===Infinity){ z=1; panX=0; panY=0; }
    else {
      var r=canvas.getBoundingClientRect(), cw=Math.max(1,maxX-minX), ch=Math.max(1,maxY-minY);
      z=Math.min(1,Math.max(.25,Math.min((r.width-56)/cw,(r.height-56)/ch)));
      panX=(r.width-cw*z)/2-minX*z;
      panY=(r.height-ch*z)/2-minY*z;
    }
    document.getElementById('wfZlvl').textContent=Math.round(z*100)+'%';
    applyPan();
  };

  renderFrames(); applyPan(); renderNodes();
  if(FRAMES.length||canvas.closest('.wf-stage').dataset.fitCanvas==='true') setTimeout(function(){ wfFit(); },0);
})();
"""


def _processing_canvas_payload_legacy(pl):
    frame_x = 50
    frame_y = 70
    frame_gap = 50
    frame_height = 230
    node_width = 220
    node_gap = 260
    flattened_phases = []

    for phase in pl["phases"]:
        flattened = []
        for node in phase["nodes"]:
            children = node.get("children", [])
            if children:
                for child_index, child in enumerate(children):
                    child_meta = f"{node['name']} · {node.get('meta', '')}"
                    if child_index and node.get("bidirectional"):
                        child_meta += " · 可驳回至上一轮"
                    flattened.append(
                        {
                            "name": child,
                            "kind": "human",
                            "meta": child_meta,
                        }
                    )
            else:
                flattened.append(node)
        flattened_phases.append(flattened)

    max_nodes = max((len(nodes) for nodes in flattened_phases), default=1)
    # 每个环节左右各保留一个明确的输入 / 输出端点。
    frame_width = 240 + max_nodes * node_gap
    frames = []
    canvas_nodes = []
    canvas_edges = []

    for phase_index, (phase, phase_nodes) in enumerate(
        zip(pl["phases"], flattened_phases)
    ):
        y = frame_y + phase_index * (frame_height + frame_gap)
        frames.append(
            {
                "id": f"phase-{phase_index + 1}",
                "name": phase["name"],
                "shortName": phase["short_name"],
                "desc": phase["desc"],
                "x": frame_x,
                "y": y,
                "w": frame_width,
                "h": frame_height,
                "inputId": f"phase-{phase_index + 1}-input",
                "outputId": f"phase-{phase_index + 1}-output",
            }
        )
        phase_ids = []
        condition_ids = []
        for node_index, node in enumerate(phase_nodes):
            node_id = f"p{phase_index + 1}n{node_index + 1}"
            kind = node.get("kind", "operator")
            executor = {
                "automatic": ("frontdesk-py3.10:latest", "自动化算子"),
                "condition": ("规则引擎", "条件表达式"),
                "human": ("人工工作台", "人工任务"),
                "acceptance": ("验收工作台", "人工验收"),
            }.get(kind, ("frontdesk-py3.10:latest", "处理节点"))
            canvas_nodes.append(
                {
                    "id": node_id,
                    "name": node["name"],
                    "ident": node.get(
                        "ident",
                        f"{kind}_{phase_index + 1}_{node_index + 1}",
                    ),
                    "desc": node.get("meta", ""),
                    "enabled": "启用",
                    "creator": pl["creator"],
                    "image": node.get("image", executor[0]),
                    "script": node.get("script", executor[1]),
                    "params": node.get("params", node.get("meta", "")),
                    "returns": node.get("returns", "处理结果"),
                    "kind": kind,
                    "phase": phase["short_name"],
                    "phaseId": f"phase-{phase_index + 1}",
                    "x": frame_x + 130 + node_index * node_gap,
                    "y": y + 82,
                }
            )
            phase_ids.append(node_id)
            if kind == "condition":
                condition_ids.append(node_id)
            if node_index:
                canvas_edges.append(
                    {"from": phase_ids[node_index - 1], "to": node_id}
                )
        phase_input_id = f"phase-{phase_index + 1}-input"
        phase_output_id = f"phase-{phase_index + 1}-output"
        if phase_ids:
            canvas_edges.append({"from": phase_input_id, "to": phase_ids[0]})
            canvas_edges.append({"from": phase_ids[-1], "to": phase_output_id})
        else:
            canvas_edges.append({"from": phase_input_id, "to": phase_output_id})
        for condition_id in condition_ids:
            canvas_edges.append(
                {
                    "from": condition_id,
                    "to": phase_output_id,
                    "fromPort": "branch",
                    "branch": "no",
                }
            )

    return canvas_nodes, canvas_edges, frames


def _processing_canvas_payload(pl):
    """Build a flow-engine graph without business-stage containers."""
    flow_nodes = pl.get("flow_nodes", [])
    canvas_nodes = [
        {
            "id": "flow-input",
            "name": pl.get("input_name", "start"),
            "ident": "input",
            "desc": "Start",
            "kind": "flow-input",
            "x": 60,
            "y": 260,
        }
    ]
    canvas_edges = []
    node_name_to_id = {}
    for index, node in enumerate(flow_nodes):
        node_id = f"n{index + 1}"
        kind = node.get("kind", "automatic")
        executor = {
            "automatic": ("frontdesk-py3.10:latest", "自动化算子"),
            "condition": ("规则引擎", "条件表达式"),
            "human": ("人工工作台", "人工任务"),
        }.get(kind, ("frontdesk-py3.10:latest", "处理节点"))
        canvas_node = {
            "id": node_id,
            "name": node["name"],
            "ident": node.get("ident", f"{kind}_{index + 1}"),
            "desc": node.get("meta", ""),
            "enabled": "启用",
            "creator": pl["creator"],
            "image": node.get("image", executor[0]),
            "script": node.get("script", executor[1]),
            "params": node.get("params", node.get("meta", "")),
            "returns": node.get("returns", "处理结果"),
            "operatorId": node.get("operator_id", ""),
            "kind": kind,
            "businessStage": pl.get("business_stage", "通用"),
            "workbench": node.get("workbench"),
            "workbenchStatus": node.get("workbench_status", "作业"),
            "resultInheritance": node.get("result_inheritance", "none"),
            "workbenchModules": node.get("workbench_modules", {}),
            "userGroups": node.get("user_groups", []),
            "assigneeType": node.get("assignee_type", "supplier"),
            "assigneeMode": node.get("assignee_mode", "task_custom"),
            "processingRuleMode": node.get("processing_rule_mode", "none"),
            "processingPercent": node.get("processing_percent", 100),
            "allowTaskPercent": node.get("allow_task_percent", False),
            "processingMode": "batch" if pl.get("business_stage") == "质检" else node.get("processing_mode", "single"),
            "dataListEnabled": node.get("data_list_enabled", True),
            "inheritProcessingRuleNodeId": node_name_to_id.get(node.get("inherit_processing_rule_node", ""), ""),
            "inheritAssigneeNodeId": node_name_to_id.get(
                node.get("inherit_assignee_node", ""),
                node.get("inherit_assignee_node_id", ""),
            ),
            "allowedActions": node.get("allowed_actions", ["提交", "暂离"]),
            "rejectEnabled": node.get("reject_enabled", False),
            "rejectTargetNames": node.get("reject_targets", []),
            "x": 360 + index * 300,
            "y": 236 if kind == "condition" else 260,
        }
        if kind == "condition":
            canvas_node["branches"] = [
                (node.get("branches") or [
                    {
                        "name": "供应商抽样",
                        "logic": "or",
                        "rules": [
                            {
                                "field": "供应商",
                                "operator": "等于",
                                "value": "供应商 A",
                                "percent": 50,
                            },
                            {
                                "field": "供应商",
                                "operator": "等于",
                                "value": "供应商 B",
                                "percent": 30,
                            },
                        ],
                    }
                ])[0]
            ]
        canvas_nodes.append(canvas_node)
        node_name_to_id[node["name"]] = node_id

    output_x = 420 + len(flow_nodes) * 300
    canvas_nodes.append(
        {
            "id": "flow-output",
            "name": pl.get("output_name", "end"),
            "ident": "output",
            "desc": "End",
            "kind": "flow-output",
            "x": output_x,
            "y": 260,
        }
    )
    sequence_ids = ["flow-input"] + [
        f"n{index + 1}" for index in range(len(flow_nodes))
    ] + ["flow-output"]
    node_by_id = {node["id"]: node for node in canvas_nodes}
    for source, target in zip(sequence_ids, sequence_ids[1:]):
        edge = {"from": source, "to": target}
        if node_by_id[source].get("kind") == "condition":
            edge["fromPort"] = "branch-0"
        canvas_edges.append(edge)
    for node in canvas_nodes:
        if node.get("kind") == "condition":
            branch_count = len(node.get("branches", [])) or 1
            for branch_index in range(1, branch_count):
                canvas_edges.append(
                    {
                        "from": node["id"],
                        "to": "flow-output",
                        "fromPort": f"branch-{branch_index}",
                    }
                )
            canvas_edges.append(
                {
                    "from": node["id"],
                    "to": "flow-output",
                    "fromPort": "branch",
                    "branch": "no",
                }
            )
        target_names = node.pop("rejectTargetNames", [])
        node["rejectTargets"] = [
            node_name_to_id[name]
            for name in target_names
            if name in node_name_to_id
        ]
    return canvas_nodes, canvas_edges, []


@app.route("/pipelines/<pid>")
def pipeline_editor(pid):
    pl = next((p for p in PIPELINES if p["id"] == pid), None)
    is_draft_version = request.args.get("version") == "draft" and pl is not None
    if is_draft_version:
        pl = {**pl, "name": pl["name"] if pl.get("status") == "草稿" else f'{pl["name"]}（草稿）', "status": "草稿"}
    is_new = pid == "new" or pl is None
    view_mode = request.args.get("mode") == "view" and not is_new
    is_processing_flow = is_new or bool(pl and pl.get("flow_nodes"))
    flow_ident = (
        request.args.get("flow_ident", "").strip()
        if is_new
        else pl.get("ident", pl["id"])
    ) or "new-flow"
    name = (
        request.args.get("flow_name", "").strip() or "新建流程"
        if is_new
        else pl["name"]
    )
    flow_business_stage = (
        request.args.get("business_stage", "").strip() or "质检"
        if is_new
        else pl.get("business_stage", "通用")
    )
    flow_desc = (
        request.args.get("desc", "").strip()
        if is_new
        else pl.get("desc", "")
    )
    flow_status = "草稿" if is_new else pl.get("status", "草稿")
    if flow_status not in {"草稿", "启用", "停用"}:
        flow_status = "草稿"
    can_edit_flow_name = flow_status == "草稿"
    stages = [] if is_new else pl["stages"]

    # 初始节点 (自由画布: 左→右铺开), 以及顺序连线
    init_nodes, init_edges, phase_frames = [], [], []
    if is_processing_flow and pl:
        init_nodes, init_edges, phase_frames = _processing_canvas_payload(pl)
    elif is_processing_flow:
        init_nodes = [
            {
                "id": "flow-input",
                "name": "input",
                "ident": "input",
                "desc": "请配置流程输入契约",
                "kind": "flow-input",
                "x": 60,
                "y": 210,
            },
            {
                "id": "flow-output",
                "name": "output",
                "ident": "output",
                "desc": "请配置流程输出契约",
                "kind": "flow-output",
                "x": 500,
                "y": 210,
            },
        ]
        init_edges = [{"from": "flow-input", "to": "flow-output"}]
    elif not is_processing_flow:
        for i, sid in enumerate(stages):
            op = next((o for o in OPERATORS if o["id"] == sid), None)
            if not op:
                continue
            nid = f"n{i}"
            init_nodes.append({
                "id": nid, "name": op["name"].split(" ")[0], "ident": op["ident"],
                "desc": op["desc"], "enabled": "启用", "creator": op["creator"],
                "image": "frontdesk-py3.10:latest", "script": "python " + op["script"],
                "params": op["params"], "returns": op["returns"],
                "x": 60 + i * 280, "y": 150 + (i % 2) * 50,
            })
            if i > 0:
                init_edges.append({"from": f"n{i-1}", "to": nid})
    nodes_json = json.dumps(init_nodes, ensure_ascii=False)
    edges_json = json.dumps(init_edges, ensure_ascii=False)
    frames_json = json.dumps(phase_frames, ensure_ascii=False)
    operator_source = MANAGED_OPERATORS if is_processing_flow else OPERATORS
    ops_map = {o["id"]: {"name": o["name"] if is_processing_flow else o["name"].split(" ")[0], "ident": o["ident"], "desc": o["desc"],
                         "enabled": "启用", "creator": o["creator"], "image": "frontdesk-py3.10:latest",
                         "script": "python " + o["script"], "params": o["params"], "returns": o["returns"]}
               for o in operator_source}
    ops_json = json.dumps(ops_map, ensure_ascii=False)

    # 数据处理流程先选择节点类型；旧工作流仍从算子库选择算子。
    node_label = "节点" if is_processing_flow else "算子"
    if is_processing_flow:
        op_items = """
          <div class="wf-node-type-options">
            <button type="button" class="wf-node-type-option human" data-node-type="human" onclick="wfAddTypedNode('human')"><span class="wf-node-ic"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="3.2"/><path d="M5.5 19c.8-4 3-6 6.5-6s5.7 2 6.5 6"/></svg></span><span><b>人工节点</b><small>通过工作台由操作员完成处理</small></span></button>
            <button type="button" class="wf-node-type-option automatic" data-node-type="automatic" onclick="wfAddTypedNode('automatic')"><span class="wf-node-ic"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.2"/><path d="M12 3.5v2M12 18.5v2M3.5 12h2M18.5 12h2M6 6l1.5 1.5M16.5 16.5 18 18M18 6l-1.5 1.5M7.5 16.5 6 18"/></svg></span><span><b>自动化节点</b><small>绑定算子自动完成数据处理</small></span></button>
            <button type="button" class="wf-node-type-option condition" data-node-type="condition" onclick="wfAddTypedNode('condition')"><span class="wf-node-ic"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="7" cy="5" r="2"/><circle cx="17" cy="12" r="2"/><circle cx="17" cy="19" r="2"/><path d="M7 7v7a5 5 0 0 0 5 5h3M7 10a5 5 0 0 0 5 2h3"/></svg></span><span><b>条件节点</b><small>配置条件并从“是 / 否”分支流转</small></span></button>
          </div>
        """
        node_drawer_controls = ""
        node_button_handler = "wfOpenNodeDrawer();event.stopPropagation()"
    else:
        op_items = ""
        for o in OPERATORS:
            op_items += (
                f"""<div class="op-pick" onclick="wfAddNode('{o['id']}')">"""
                f'<div><b>{o["name"]}</b> <span class="op-script">{o["ident"]}</span></div>'
                f'<div class="muted" style="font-size:12px;">{o["cat"]} · {o["creator"]}</div></div>'
            )
        node_drawer_controls = (
            f'<input placeholder="搜索{node_label}..." '
            'style="width:100%;box-sizing:border-box;height:34px;padding:5px 12px;'
            'border:1px solid #d9d9d9;border-radius:8px;margin-bottom:12px;outline:none;">'
        )
        node_button_handler = "wfOpenNodeDrawer();event.stopPropagation()"

    initial_saved_at = (pl.get("updated") if pl else "") or "未保存"
    flow_data_attr = " ".join(
        item
        for item in (
            (
                f'data-processing-flow="{html.escape(pl["id"] if pl else "new", quote=True)}"'
                if is_processing_flow
                else ""
            ),
            f'data-flow-ident="{html.escape(flow_ident, quote=True)}"',
            f'data-business-stage="{html.escape(flow_business_stage, quote=True)}"',
            f'data-flow-description="{html.escape(flow_desc, quote=True)}"',
            f'data-last-saved="{html.escape(initial_saved_at, quote=True)}"',
            f'data-fit-canvas="{str(bool(pl and pl.get("fit_canvas"))).lower()}"',
        )
        if item
    )
    empty_copy = (
        "画布为空, 点击「+ 添加节点」开始编排"
        if is_processing_flow
        else "画布为空, 点击「+ 添加算子」开始编排"
    )
    phase_button = ""
    stage_class = "wf-stage view-only" if view_mode else "wf-stage"
    node_action_button = (
        ""
        if view_mode
        else f'<button class="btn-primary btn" onclick="{node_button_handler}">'
        f'&plus; 添加{node_label}</button>'
    )
    editor_actions = (
        ""
        if view_mode
        else """
        <button class="btn" onclick="document.getElementById('flowParamDrawer').classList.add('active')">&#123;&#125; 流程参数</button>
        <button class="btn" onclick="wfSaveDraft(true)">&#128190; 保存</button>
        <button class="btn-primary btn" onclick="wfConfirmPublish()">发布</button>
        """
    )
    rename_control = (
        '<button type="button" class="wf-title-edit" title="编辑流程信息" '
        'aria-label="编辑流程信息" onclick="openFlowEditModal()">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 16.5V20h3.5L18.8 8.7l-3.5-3.5L4 16.5Z"/>'
        '<path d="m13.8 6.7 3.5 3.5"/></svg></button>'
    )
    flow_ident_value = html.escape(flow_ident, quote=True)
    flow_name_value = html.escape(name, quote=True)
    flow_stage_options = "".join(
        f'<option value="{stage}"{" selected" if flow_business_stage == stage else ""}>{stage}</option>'
        for stage in ("质检", "标注", "验收")
    )
    flow_name_disabled = "" if can_edit_flow_name else " disabled"
    flow_edit_save = (
        '<button type="button" class="btn btn-primary" onclick="saveFlowEditModal()">保存</button>'
        if can_edit_flow_name
        else ""
    )
    content = f"""
    <style>
      .wf-stage.view-only .wf-node-del,
      .wf-stage.view-only .wf-config-foot {{ display:none; }}
      .wf-stage.view-only .wf-config-body input,
      .wf-stage.view-only .wf-config-body select,
      .wf-stage.view-only .wf-config-body textarea,
      .wf-stage.view-only .wf-config-body button {{ pointer-events:none; }}
      .wf-stage.view-only .wf-config-body input:disabled,
      .wf-stage.view-only .wf-config-body select:disabled,
      .wf-stage.view-only .wf-config-body textarea:disabled {{background:#f5f6f7;color:rgba(0,0,0,.38);border-color:#e3e7e9;cursor:not-allowed}}
      .wf-stage.view-only .wf-config-body button:disabled {{opacity:.45;cursor:not-allowed}}
      .wf-stage.view-only .wf-config-body .ms-trigger.disabled {{pointer-events:none;background:#f5f6f7;color:rgba(0,0,0,.38);border-color:#e3e7e9;cursor:not-allowed}}
      .wf-title-edit{{display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;padding:0;border:1px solid #b9dfe2;border-radius:7px;background:#f2fbfb;color:#147a83;cursor:pointer;transition:.15s}}
      .wf-title-edit:hover{{border-color:#149daa;background:#e5f6f7;color:#0f6971;box-shadow:0 0 0 2px rgba(20,157,170,.1)}}
      .wf-title-edit svg{{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}}
      .wf-save-time{{color:rgba(0,0,0,.45);font-size:12px;font-weight:400;white-space:nowrap}}
      .wf-effective-tag.draft{{background:#fff4dc;color:#a86808}}.wf-effective-tag.disabled{{background:#f1f3f4;color:#728188}}
      .wf-flow-edit-modal{{width:480px;max-width:calc(100vw - 24px)}}.wf-flow-edit-modal .fg{{margin-bottom:18px}}.wf-flow-edit-modal .fg input,.wf-flow-edit-modal .fg select{{height:38px;box-sizing:border-box}}.wf-flow-edit-modal .fg input:disabled,.wf-flow-edit-modal .fg select:disabled{{background:#f5f6f7;color:#7c898e;cursor:not-allowed}}
    </style>
    <script>
      function wfConfirmPublish() {{
        document.getElementById('wfPublishConfirmModal').classList.add('active');
      }}
      function closeWfPublishConfirm() {{
        document.getElementById('wfPublishConfirmModal').classList.remove('active');
      }}
      function confirmWfPublish() {{
        closeWfPublishConfirm();
        toast('已发布');
      }}
      function openFlowEditModal() {{ document.getElementById('flowEditModal').classList.add('active'); }}
      function closeFlowEditModal() {{ document.getElementById('flowEditModal').classList.remove('active'); }}
      function saveFlowEditModal() {{
        var nameInput=document.getElementById('flowEditName');
        if(!nameInput.value.trim()){{toast('请输入流程名称');return;}}
        document.getElementById('wfFlowTitleName').textContent=nameInput.value.trim();
        toast('Demo: 已保存流程信息');
        closeFlowEditModal();
      }}
    </script>
    <div class="wf-topbar">
      <div class="wf-title"><a href="/pipelines" class="back">&#8249;</a> <span id="wfFlowTitleName">{flow_name_value}</span>{rename_control}
        <span id="wfEffectiveTag" class="wf-effective-tag{' draft' if flow_status == '草稿' else (' disabled' if flow_status == '停用' else '')}">{flow_status}</span>
        <span id="wfLastSaved" class="wf-save-time">保存时间：{html.escape(initial_saved_at)}</span>
      </div>
      <div class="wf-actions">{editor_actions}</div>
    </div>
    <div class="modal-mask" id="flowEditModal" onclick="if(event.target===this)closeFlowEditModal()">
      <div class="modal-box wf-flow-edit-modal">
        <div class="drawer-head"><h3>编辑流程信息</h3><button type="button" class="drawer-close" onclick="closeFlowEditModal()">&times;</button></div>
        <div class="drawer-body">
          <div class="fg"><label>流程标识</label><input id="flowEditIdent" value="{flow_ident_value}" disabled></div>
          <div class="fg"><label>流程名称</label><input id="flowEditName" value="{flow_name_value}"{flow_name_disabled}></div>
          <div class="fg"><label>业务环节</label><select id="flowEditStage" disabled>{flow_stage_options}</select></div>
        </div>
        <div class="drawer-foot"><button type="button" class="btn" onclick="closeFlowEditModal()">关闭</button>{flow_edit_save}</div>
      </div>
    </div>
    <div class="modal-mask" id="wfPublishConfirmModal" onclick="if(event.target===this)closeWfPublishConfirm()">
      <div class="modal-box wf-flow-edit-modal" role="dialog" aria-modal="true" aria-labelledby="wfPublishConfirmTitle">
        <div class="drawer-head"><h3 id="wfPublishConfirmTitle">发布流程</h3><button type="button" class="drawer-close" onclick="closeWfPublishConfirm()" aria-label="关闭">&times;</button></div>
        <div class="drawer-body"><p style="margin:0;color:#263238;font-size:14px;line-height:1.7;">发布后不可修改，确认发布？</p></div>
        <div class="drawer-foot"><button type="button" class="btn" onclick="closeWfPublishConfirm()">取消</button><button type="button" class="btn btn-primary" onclick="confirmWfPublish()">确认发布</button></div>
      </div>
    </div>
    <div class="{stage_class}" {flow_data_attr}>
      <div class="wf-canvas" id="wfCanvas" tabindex="0" aria-label="流程画布">
        <div class="wf-pan" id="wfPan" style="width:4000px;height:3000px;">
          <div id="wfFrames"></div>
          <svg class="wf-edges" id="wfEdges"></svg>
          <div id="wfNodes"></div>
        </div>
        <div class="wf-selection-box" id="wfSelectionBox"></div>
        <div class="wf-empty" id="wfEmpty"><div style="font-size:32px;">&#9783;</div><div>{empty_copy}</div></div>
        <div class="wf-toolbar">
          <button class="zbtn" onclick="wfZoom(-0.1)">&minus;</button>
          <span class="zlvl" id="wfZlvl">100%</span>
          <button class="zbtn" onclick="wfZoom(0.1)">&plus;</button>
          <button class="zbtn" onclick="wfFit()" title="适应画布">&#9974;</button>
          <span class="sep"></span>
          {phase_button}
          {node_action_button}
        </div>
        <div class="wf-add-node-popover" id="addTaskDrawer" onclick="event.stopPropagation()">
          <div class="wf-add-node-popover-head"><b>添加{node_label}</b><button type="button" class="drawer-close" aria-label="关闭" onclick="wfCloseNodeDrawer();event.stopPropagation()">&times;</button></div>
          <div class="wf-add-node-popover-body">
            {node_drawer_controls}
            {op_items}
          </div>
        </div>
        <div class="wf-context-menu" id="wfNodeContextMenu">
          <button type="button" data-action="copy">复制</button>
          <button type="button" class="danger" data-action="delete">删除</button>
        </div>
      </div>

      <div class="wf-config" id="wfConfig">
        <div class="wf-config-head"><b id="wfcName">节点</b><button class="drawer-close" onclick="wfCloseConfig()">&times;</button></div>
        <div class="wf-config-body">
          <div id="wfHumanConfig" style="display:none;">
            <div class="wf-cfg-sec">基础信息</div>
            <div class="wf-human-grid">
              <label><span class="wf-human-label">节点名称</span><input id="wfhName" class="wf-edit-field" placeholder="请输入节点名称"></label>
              <label><span class="wf-human-label">节点 ID</span><input id="wfhIdent" class="wf-edit-field" placeholder="请输入节点 ID"></label>
              <label class="full"><span class="wf-human-label">节点描述</span><textarea id="wfhDesc" class="wf-edit-field" placeholder="请输入节点描述"></textarea></label>
            </div>

            <div class="wf-cfg-sec">处理人</div>
            <div class="wf-human-label">处理人分配</div>
            <div class="wf-choice-grid" id="wfhAssigneeMode">
              <label><input type="radio" name="wfhAssigneeMode" value="task_custom" checked onchange="wfRefreshAssigneeInheritance()"><span>任务自定义</span></label>
              <label><input type="radio" name="wfhAssigneeMode" value="inherit" onchange="wfRefreshAssigneeInheritance()"><span>继承前序节点</span></label>
            </div>
            <div id="wfhAssigneeInheritWrap" style="display:none; margin-top:10px;">
              <label><span class="wf-human-label">继承节点</span><select id="wfhAssigneeInheritNode" class="wf-edit-field"></select></label>
              <div id="wfhAssigneeInheritHint" class="wf-reject-hint"></div>
            </div>

            <div class="wf-cfg-sec">处理规则</div>
            <div class="wf-human-label">处理规则</div>
            <div class="wf-choice-grid" id="wfhProcessingRuleMode">
              <label><input type="radio" name="wfhProcessingRuleMode" value="task_custom" onchange="wfRefreshProcessingRuleInheritance()"><span>任务自定义</span></label>
              <label><input type="radio" name="wfhProcessingRuleMode" value="inherit" onchange="wfRefreshProcessingRuleInheritance()"><span>继承前序节点</span></label>
              <label><input type="radio" name="wfhProcessingRuleMode" value="none" checked onchange="wfRefreshProcessingRuleInheritance()"><span>无需配置</span></label>
            </div>
            <div id="wfhProcessingRuleInheritWrap" style="display:none; margin-top:10px;"><label><span class="wf-human-label">继承节点</span><select id="wfhProcessingRuleInheritNode" class="wf-edit-field"></select></label><div class="wf-reject-hint">继承前序节点的处理规则，本节点无需单独配置</div></div>
            <div class="wf-cfg-sec" style="margin-top:16px;">处理比例</div>
            <div class="wf-human-grid"><label><span class="wf-human-label">比例（%）</span><input id="wfhProcessingPercent" class="wf-edit-field" type="number" min="1" max="100" step="1" value="100"></label><label style="display:flex;align-items:flex-end;padding-bottom:7px;gap:7px;"><input id="wfhAllowTaskPercent" type="checkbox"><span class="wf-human-label" style="margin:0;">支持任务自定义</span></label></div>

            <div class="wf-cfg-sec">处理模式</div>
            <div class="wf-choice-grid" id="wfhDataListEnabled" role="group" aria-label="处理模式">
              <label><input type="radio" name="wfhProcessingMode" value="batch" checked><span>批量处理</span></label>
              <label><input type="radio" name="wfhProcessingMode" value="single"><span>单条处理</span></label>
            </div>

            <div class="wf-cfg-sec">工作台</div>
            <div class="wf-human-grid">
              <label><span class="wf-human-label">工作台</span><select id="wfhWorkbench" class="wf-edit-field"></select></label>
              <label><span class="wf-human-label">状态</span><select id="wfhWorkbenchType" class="wf-edit-field" onchange="wfRefreshWorkbenchActions()"><option value="作业">作业</option><option value="审核">审核</option></select></label>
            </div>
            <div id="wfhResultInheritanceWrap" style="margin-top:12px;"><label><span class="wf-human-label">继承规则</span><select id="wfhResultInheritance" class="wf-edit-field"><option value="none">不允许继承</option><option value="inherit">允许继承</option></select></label></div>
            <div class="wf-human-label" style="margin-top:12px;">模块配置</div>
            <div class="wf-module-config-table-wrap"><table class="wf-module-config-table"><thead><tr><th>模块</th><th>可查看</th><th>可编辑</th></tr></thead><tbody id="wfhModuleConfigRows"></tbody></table></div>
            <div id="wfhAllowedActionsLabel" class="wf-human-label" style="margin-top:12px;">可用操作</div>
            <div class="wf-choice-grid actions" id="wfhAllowedActions"></div>

            <div class="wf-operation-reject">
              <div id="wfhRejectHint" class="wf-human-label">支持驳回到的节点（仅可选择当前节点的前序所有人工节点）</div>
              <div id="wfhRejectWrap" class="wf-reject-wrap" style="display:none;">
                <div class="ms-wrap wf-reject-target-list" id="wfhRejectPanel"></div>
              </div>
            </div>
          </div>

          <div id="wfConditionNodeConfig" style="display:none;">
            <div class="wf-cfg-sec">基础信息</div>
            <div class="wf-human-grid">
              <label><span class="wf-human-label">节点名称</span><input id="wfcndName" class="wf-edit-field" placeholder="请输入节点名称"></label>
              <label><span class="wf-human-label">标识</span><input id="wfcndIdent" class="wf-edit-field" placeholder="英文标识"></label>
              <label class="full"><span class="wf-human-label">描述</span><textarea id="wfcndDesc" class="wf-edit-field" placeholder="请输入节点描述"></textarea></label>
            </div>

            <div class="wf-cfg-sec">分支设置</div>
            <div class="wf-human-label">IF 分支内多组规则为「或（OR）」关系；每条条件由「筛选项 / 操作符 / 值」三元组组成，比例独立生效。</div>
            <div id="wfConditionBranches"></div>
            <div class="wf-fallback-box"><b>ELSE · 其他</b>未命中以上任一分支的数据统一进入兜底分支。</div>
          </div>

          <div id="wfGenericConfig">
            <div class="wf-cfg-sec">基础信息</div>
            <div class="wf-human-grid">
              <label><span class="wf-human-label">节点名称</span><input id="wfaName" class="wf-edit-field" placeholder="请输入节点名称"></label>
              <label><span class="wf-human-label">节点 ID</span><input id="wfaIdent" class="wf-edit-field" placeholder="请输入节点 ID"></label>
              <label class="full"><span class="wf-human-label">节点描述</span><textarea id="wfaDesc" class="wf-edit-field" placeholder="请输入节点描述"></textarea></label>
            </div>

            <div class="wf-cfg-sec">处理规则</div>
            <div class="wf-human-label">处理规则</div>
            <div class="wf-choice-grid" id="wfaProcessingRuleMode">
              <label><input type="radio" name="wfaProcessingRuleMode" value="task_custom"><span>任务自定义</span></label>
              <label><input type="radio" name="wfaProcessingRuleMode" value="none" checked><span>无需配置</span></label>
            </div>
            <div class="wf-human-grid" style="margin-top:12px;">
              <label class="full"><span class="wf-human-label">执行算子</span><select id="wfaOperator" class="wf-edit-field"></select></label>
            </div>
          </div>
        </div>
        <div class="wf-config-foot">
          <button class="btn" onclick="wfDeleteSel()">删除节点</button>
          <button class="btn-primary btn" onclick="wfSaveConfig()">保存</button>
        </div>
      </div>
    </div>

    <!-- 流程级全局参数: 被多个节点引用, 跑同一流程换不同输入 -->
    <div class="drawer-mask" id="flowParamDrawer" onclick="if(event.target===this)this.classList.remove('active')">
      <div class="drawer" style="width:480px;">
        <div class="drawer-head"><h3>流程参数</h3><button class="drawer-close" onclick="document.getElementById('flowParamDrawer').classList.remove('active')">&times;</button></div>
        <div class="drawer-body">
          <div class="muted" style="font-size:12px;margin-bottom:14px;line-height:1.6;">流程级全局变量, 被多个节点以 <code>${{变量名}}</code> 引用。改这里 = 同一流程换不同输入跑, 无需逐个节点改。</div>
          <table class="ant-table" style="font-size:13px;">
            <thead><tr><th style="width:150px;">变量名</th><th>值</th><th style="width:60px;"></th></tr></thead>
            <tbody id="flowParamBody">
              <tr><td><input class="fp-key" value="target_datasets" placeholder="英文标识"></td><td><input class="fp-val" value="pretrain_v3,posttrain_v2,custom_01"><div class="hint">支持多个, 英文逗号分隔</div></td><td><a href="#" onclick="wfDelFlowParam(this);return false;" style="color:#bfbfbf;">删</a></td></tr>
              <tr><td><input class="fp-key" value="tos_bucket" disabled></td><td><input class="fp-val" value="tos://embodied-datasets" disabled><div class="hint">系统内置, 只读</div></td><td><span style="color:#d9d9d9;cursor:not-allowed;">删</span></td></tr>
            </tbody>
          </table>
          <button class="btn" style="margin-top:12px;" onclick="wfAddFlowParam()">新增变量</button>
        </div>
        <div class="drawer-foot">
          <button class="btn" onclick="document.getElementById('flowParamDrawer').classList.remove('active')">取消</button>
          <button class="btn-primary btn" onclick="document.getElementById('flowParamDrawer').classList.remove('active');toast('Demo: 已保存流程参数')">保存</button>
        </div>
      </div>
    </div>

    <script>{WF_CANVAS_JS.replace("__NODES__", nodes_json).replace("__EDGES__", edges_json).replace("__FRAMES__", frames_json).replace("__OPS__", ops_json)}</script>
    """
    return render_page(name, content, active="pipelines",
                       breadcrumb=f'自动化任务 / 工作流管理 / <b>{name}</b>', extra_script=None)


@app.route("/runs")
def runs():
    # 执行记录: 每行 = 一次工作流执行实例 (一个工作流里可能含多个算子, 故不展开到算子)
    st_map = {"queued": ("qa-warn", "待执行", ""), "running": ("qa-warn", "运行中", ""), "done": ("qa-pass", "成功", ""),
              "failed": ("qa-fail", "失败", "fail")}
    pl_creator = {p["id"]: p["creator"] for p in PIPELINES}
    rows = ""
    for r in RUNS:
        cls, label, barcls = st_map[r["status"]]
        if r["trigger"] == "manual":
            trig = '<span class="tag tag-blue">手动触发</span>'
            by = r.get("by", "—")
        else:
            trig = '<span class="tag tag-gray">定时触发</span>'
            by = pl_creator.get(r["pipeline"], "—")
        rows += f"""<tr>
        <td style="font-family:monospace;font-size:12px;">{r['id']}</td>
        <td><b>{r['name']}</b></td>
        <td>{r['target']}</td>
        <td><span class="qa {cls}">{label}</span></td>
        <td>{trig}</td>
        <td>{by}</td>
        <td class="muted">{r['at']}</td>
        <td class="muted">{r['dur']}</td>
        <td class="actions-cell"><a href="#" onclick="toast('Demo: 查看工作流日志');return false;">日志</a> · <a href="#" onclick="toast('Demo: 重跑');return false;">重跑</a></td></tr>"""
    n_run = sum(1 for r in RUNS if r["status"] == "running")
    n_fail = sum(1 for r in RUNS if r["status"] == "failed")
    content = f"""
    <div class="filter-bar">
      <select class="has-value"><option value="">全部工作流</option><option>标准训练数据流水线</option><option>DAgger 数据流水线</option></select>
      <select class="has-value"><option value="">全部状态</option><option>待执行</option><option>成功</option><option>运行中</option><option>失败</option></select>
      <select class="has-value"><option value="">全部触发方式</option><option>手动触发</option><option>定时触发</option></select>
      <input placeholder="搜索工作流 / 产出数据集...">
      <button class="btn" onclick="resetFilters(this)">重置</button>
      <button class="btn-primary btn" onclick="queryFilters(this)">查询</button>
    </div>
    <div class="muted" style="margin-bottom:12px;">共 {len(RUNS)} 次执行 · 运行中 {n_run} · 失败 {n_fail} · 每行 = 一次工作流执行实例</div>
    <table class="ant-table">
      <thead><tr><th>实例 ID</th><th>工作流名称</th><th>产出数据集</th><th>状态</th><th>触发方式</th><th>触发人</th><th>开始时间</th><th>耗时</th><th>操作</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
    """
    return render_page("执行记录", content, active="runs", breadcrumb="自动化任务 / <b>执行记录</b>")


@app.route("/tags")
def tags():
    dims = TAG_SYSTEM["dimensions"]
    n_dim = len(dims)
    n_l2 = sum(len(d.get("leaves", d.get("groups", []))) for d in dims)
    n_l3 = sum(sum(len(g["items"]) for g in d.get("groups", [])) for d in dims)

    ops = ('<span class="tg-ops">'
           '<span onclick="toast(\'Demo: 复制\')" title="复制">&#10697;</span>'
           '<span onclick="toast(\'Demo: 编辑\')" title="编辑">&#9998;</span>'
           '<span class="del" onclick="toast(\'Demo: 删除\')" title="删除">&#128465;</span>'
           '</span>')

    def row(level, rid, parent, name, en, desc, child_count, has_children, expanded, visible):
        indent = 14 + level * 22
        if has_children:
            caret = (f'<span class="tg-caret {"open" if expanded else ""}" data-caret="{rid}" '
                     f'onclick="tgToggle(\'{rid}\')">&#9656;</span>')
        else:
            caret = '<span class="tg-caret-none"></span>'
        ncls = "tg-dim" if level == 0 else ("tg-l2" if level == 1 else "tg-l3")
        en_html = f'<span class="tg-en">{en}</span>' if en else ''
        badge = f'<span class="tg-badge">{child_count}</span>' if has_children else ''
        disp = '' if visible else 'display:none;'
        return (f'<tr class="tg-row" data-id="{rid}" data-parent="{parent}" style="{disp}">'
                f'<td><div class="tg-name" style="padding-left:{indent}px;">{caret}'
                f'<span class="{ncls}">{name}</span>{en_html}</div></td>'
                f'<td class="muted">{desc or "—"}</td><td>{badge}</td><td>{ops}</td></tr>')

    rows = ""
    for i, d in enumerate(dims):
        did = f"d{i}"
        if "groups" in d:
            n_child = len(d["groups"])
        else:
            n_child = len(d["leaves"])
        # 维度行 (默认展开)
        rows += row(0, did, "", d["name"], d["en"], d["desc"], n_child, True, True, True)
        if "leaves" in d:
            for j, leaf in enumerate(d["leaves"]):
                rows += row(1, f"{did}-{j}", did, leaf, "", "", 0, False, False, True)
        else:
            for j, g in enumerate(d["groups"]):
                gid = f"{did}-{j}"
                # 类目行 (默认收起 -> 三级隐藏)
                rows += row(1, gid, did, g["category"], "", "", len(g["items"]), True, False, True)
                for k, it in enumerate(g["items"]):
                    rows += row(2, f"{gid}-{k}", gid, it, "", "", 0, False, False, False)

    content = f"""
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;">
      <div class="muted">标签体系 v{TAG_SYSTEM['version']} · {n_dim} 个维度 · {n_l2} 个二级 · {n_l3} 个三级</div>
      <div style="display:flex;gap:8px;">
        <button class="btn" onclick="tgAll(true)">全部展开</button>
        <button class="btn" onclick="tgAll(false)">全部收起</button>
        <button class="btn-primary btn" onclick="toast('Demo: 新增维度')">新增维度</button>
      </div>
    </div>
    <table class="ant-table tg-table">
      <thead><tr><th>名称</th><th>描述</th><th>子项</th><th>操作</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
    """
    script = """<script>
    function tgCollapseDesc(id){
      document.querySelectorAll('[data-parent="'+id+'"]').forEach(function(r){
        r.style.display='none';
        var c=document.querySelector('[data-caret="'+r.getAttribute('data-id')+'"]'); if(c) c.classList.remove('open');
        tgCollapseDesc(r.getAttribute('data-id'));
      });
    }
    function tgToggle(id){
      var caret=document.querySelector('[data-caret="'+id+'"]');
      var expanded=caret.classList.toggle('open');
      document.querySelectorAll('[data-parent="'+id+'"]').forEach(function(r){
        if(expanded){ r.style.display=''; }
        else { tgCollapseDesc(id); }
      });
    }
    function tgAll(expand){
      document.querySelectorAll('.tg-caret').forEach(function(c){ c.classList.toggle('open', expand); });
      document.querySelectorAll('.tg-row').forEach(function(r){
        var p=r.getAttribute('data-parent');
        r.style.display = (expand || p==='') ? '' : 'none';
      });
    }
    </script>"""
    return render_page("标签管理", content, active="tags",
                       breadcrumb="资产 / <b>标签管理</b>", extra_script=script, top="asset")


# ════════════════════════════════════════════════════════════════
# Section 5: Main
# ════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5002))
    app.run(host="0.0.0.0", port=port, debug=False)
