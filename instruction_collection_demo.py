"""Interactive, browser-local S026 instruction collection product demo.

The renderer intentionally has no Flask or production service dependency.  All
demo state lives in the browser's localStorage and can be reset from the page.
"""

import json
from flask import current_app, has_request_context, request

from agent_collection import MODE as AGENT_MODE


S026_MOCK_DATA = {
    "batches": [
        {
            "id": "UP260907001",
            "file": "家庭厨房指令_v3.xlsx",
            "count": 12,
            "status": "待审批",
            "operator": "演示算法员",
            "created": "2026-09-07 09:20:18",
            "errors": [],
        },
        {
            "id": "UP260906004",
            "file": "桌面整理补充指令.xlsx",
            "count": 8,
            "status": "校验不合格",
            "operator": "演示算法员",
            "created": "2026-09-06 16:42:09",
            "errors": [
                "第 3 行：工作区 ID 与名称不匹配",
                "第 7 行：同一指令版本内道具 ID 重复",
            ],
        },
        {
            "id": "UP260905002",
            "file": "客厅收纳指令.xlsx",
            "count": 7,
            "status": "已发起审批",
            "operator": "演示算法员",
            "created": "2026-09-05 11:08:31",
            "errors": [],
        },
        {
            "id": "UP260903001",
            "file": "书房收纳指令_v2.xlsx",
            "count": 2,
            "status": "已发起审批",
            "operator": "演示运营专员",
            "created": "2026-09-03 13:56:08",
            "errors": [],
        },
    ],
    "approvals": [
        {
            "id": "AP260905002",
            "batchId": "UP260905002",
            "status": "审批中",
            "result": "待生成",
            "initiator": "演示算法员",
            "initiatedAt": "2026-09-05 11:16:02",
            "approver": "—",
            "approvedAt": "—",
            "versions": [
                {"id": "100021", "instructionName": "玻璃杯入柜", "version": "V3", "name": "将玻璃杯放入上层橱柜", "description": "【初始状态】1 个空玻璃杯放在操作台，上层橱柜柜门打开，指定位置为空。【结束状态】玻璃杯平稳放在上层橱柜指定位置，柜门闭合，杯体无碰撞或倾倒。【时长上限】2.5分钟", "scene": "家庭", "zone": "厨房", "difficulty": 4, "image": "quanta-collect:2026.09", "target": 24, "props": "玻璃杯、橱柜", "decision": "审批合格", "reason": ""},
                {"id": "100036", "instructionName": "餐盘入架", "version": "V2", "name": "把餐盘放入沥水架", "description": "【初始状态】1 个餐盘平放在操作台，沥水架有空槽且放置稳定。【结束状态】餐盘竖直插入沥水架空槽并保持稳定，台面无遗留餐盘。【时长上限】2分钟", "scene": "家庭", "zone": "厨房", "difficulty": 3, "image": "quanta-collect:2026.09", "target": 36, "props": "餐盘、沥水架", "decision": "审批合格", "reason": ""},
                {"id": "100044", "instructionName": "遥控器收纳", "version": "V1", "name": "将遥控器收进抽屉", "description": "【初始状态】1 个遥控器放在茶几台面，抽屉闭合且指定收纳区域为空。【结束状态】遥控器平放在抽屉指定收纳区域，抽屉闭合，茶几台面清空。【时长上限】1.5分钟", "scene": "家庭", "zone": "客厅", "difficulty": 2, "image": "quanta-collect:2026.09", "target": 20, "props": "遥控器、抽屉", "decision": "审批合格", "reason": ""},
                {"id": "100045", "instructionName": "晾衣架归位", "version": "V1", "name": "将晾衣架挂回衣杆", "description": "【初始状态】1 个闲置晾衣架平放在阳台置物台，衣杆左侧区域为空。【结束状态】晾衣架挂稳在衣杆左侧区域，挂钩朝向一致，置物台无遗留衣架。【时长上限】1.5分钟", "scene": "家庭", "zone": "阳台", "difficulty": 2, "image": "quanta-collect:2026.09", "target": 18, "props": "晾衣架、衣杆", "decision": "审批合格", "reason": ""},
                {"id": "100046", "instructionName": "擦布悬挂", "version": "V1", "name": "将擦布挂在水槽挂钩", "description": "【初始状态】1 块擦布折叠放在水槽旁台面，水槽右侧挂钩空置。【结束状态】擦布展开并挂稳在水槽右侧挂钩上，不接触水槽底部。【时长上限】1.5分钟", "scene": "家庭", "zone": "厨房", "difficulty": 3, "image": "quanta-collect:2026.09", "target": 22, "props": "擦布、挂钩", "decision": "审批合格", "reason": ""},
                {"id": "100047", "instructionName": "书本上架", "version": "V2", "name": "将书本竖直放回书架", "description": "【初始状态】1 本合拢的书放在书桌上，书架指定位置有足够空位。【结束状态】书本竖直放入书架指定位置，书脊朝外并靠稳书挡，桌面无遗留书本。【时长上限】2分钟", "scene": "家庭", "zone": "书房", "difficulty": 3, "image": "quanta-collect:2026.09", "target": 30, "props": "书本、书架", "decision": "审批合格", "reason": ""},
                {"id": "100048", "instructionName": "靠垫摆放", "version": "V1", "name": "将靠垫摆放到沙发右侧", "description": "【初始状态】1 个靠垫平放在沙发座面，右侧扶手旁无其他物品。【结束状态】靠垫竖直靠稳在沙发右侧扶手旁，座面其余区域无散落靠垫。【时长上限】1分钟", "scene": "家庭", "zone": "客厅", "difficulty": 2, "image": "quanta-collect:2026.09", "target": 16, "props": "靠垫、沙发", "decision": "审批合格", "reason": ""},
            ],
        },
        {
            "id": "AP260903001",
            "batchId": "UP260903001",
            "status": "审批完成",
            "result": "部分合格",
            "initiator": "演示算法员",
            "initiatedAt": "2026-09-03 14:02:36",
            "approver": "演示审批员",
            "approvedAt": "2026-09-03 16:35:20",
            "versions": [
                {"id": "100008", "instructionName": "铅笔归位", "version": "V2", "name": "将铅笔放入笔筒", "description": "【初始状态】1 支铅笔平放在书桌台面，笔筒直立且有空位。【结束状态】铅笔插入笔筒并保持稳定，桌面无散落铅笔。【时长上限】1分钟", "scene": "家庭", "zone": "书房", "difficulty": 2, "image": "quanta-collect:2026.08", "target": 40, "props": "铅笔、笔筒", "decision": "审批合格", "reason": ""},
                {"id": "100013", "instructionName": "水杯摆放", "version": "V1", "name": "把水杯放到桌面", "description": "【初始状态】1 个空水杯放在桌面左侧，桌面指定区域为空且平整。【结束状态】水杯直立放稳在桌面指定区域内，无倾倒、无越出标记。【时长上限】1分钟", "scene": "家庭", "zone": "客厅", "difficulty": 3, "image": "quanta-collect:2026.08", "target": 18, "props": "水杯、桌子", "decision": "审批不合格", "reason": "初始或结束状态不明确"},
            ],
        },
    ],
    "library": [
        {"id": "100008", "name": "铅笔归位", "scene": "家庭", "zone": "书房", "status": "启用", "collected": 18.5, "target": 40, "logs": [{"type": "启用指令", "object": "", "operator": "系统", "time": "2026-08-06 09:18:32"}, {"type": "启用版本", "object": "V2", "operator": "系统", "time": "2026-08-06 09:18:30"}, {"type": "新建版本", "object": "V2", "operator": "演示算法员", "time": "2026-08-06 09:17:55"}, {"type": "停用版本", "object": "V1", "operator": "演示算法员", "time": "2026-08-05 17:42:11"}, {"type": "停用指令", "object": "", "operator": "演示算法员", "time": "2026-08-05 17:42:08"}, {"type": "新建指令", "object": "", "operator": "系统", "time": "2026-07-20 10:03:16"}], "versions": [{"version": "V2", "name": "铅笔归位标准动作", "description": "【初始状态】1 支铅笔平放在书桌台面，笔筒直立且有空位。【结束状态】铅笔插入笔筒并保持稳定，桌面无散落铅笔。【时长上限】1分钟", "image": "quanta-collect:2026.08", "status": "启用", "difficulty": 2, "target": 40, "collected": 18.5, "props": "铅笔、笔筒、书桌、收纳盒、标签贴、托盘"}]},
        {"id": "100021", "name": "玻璃杯入柜", "scene": "家庭", "zone": "厨房", "status": "启用", "collected": 6.2, "target": 24, "logs": [{"type": "启用版本", "object": "V3", "operator": "系统", "time": "2026-09-05 16:35:24"}, {"type": "新建版本", "object": "V3", "operator": "系统", "time": "2026-09-05 16:35:22"}, {"type": "新建指令", "object": "", "operator": "系统", "time": "2026-08-18 11:08:12"}], "versions": [{"version": "V2", "name": "玻璃杯入柜基础版", "description": "【初始状态】1 个空玻璃杯放在操作台，下层橱柜柜门打开，指定位置为空。【结束状态】玻璃杯平稳放在下层橱柜指定位置，柜门闭合，杯体无碰撞或倾倒。【时长上限】2分钟", "image": "quanta-collect:2026.08", "status": "停用", "difficulty": 3, "target": 12, "collected": 12, "props": "玻璃杯、橱柜、防滑垫、托盘、隔板、位置标签"}, {"version": "V3", "name": "玻璃杯入柜防碰撞版", "description": "【初始状态】1 个空玻璃杯放在操作台，上层橱柜柜门打开，指定位置为空。【结束状态】玻璃杯平稳放在上层橱柜指定位置，柜门闭合，杯体无碰撞或倾倒。【时长上限】2.5分钟", "image": "quanta-collect:2026.09", "status": "启用", "difficulty": 4, "target": 24, "collected": 6.2, "props": "玻璃杯、橱柜、防滑垫、托盘、隔板、位置标签"}]},
        {"id": "100031", "name": "抹布归位", "scene": "家庭", "zone": "厨房", "status": "停用", "collected": 34.2, "target": 30, "logs": [{"type": "停用指令", "object": "", "operator": "演示算法员", "time": "2026-09-04 18:20:09"}, {"type": "停用版本", "object": "V1", "operator": "演示算法员", "time": "2026-09-04 18:20:02"}, {"type": "新建指令", "object": "", "operator": "系统", "time": "2026-08-22 14:31:48"}], "versions": [{"version": "V1", "name": "抹布定点归位", "description": "【初始状态】1 块抹布散放在水槽左侧台面，右侧标记区域为空且干净。【结束状态】抹布展开并平铺在水槽右侧标记区域内，无折叠、无悬垂。【时长上限】1.5分钟", "image": "quanta-collect:2026.08", "status": "停用", "difficulty": 2, "target": 30, "collected": 34.2, "props": "抹布、水槽、挂钩、收纳篮、清洁剂、定位贴"}]},
        {"id": "100036", "name": "餐盘入架", "scene": "家庭", "zone": "厨房", "status": "启用", "collected": 9.8, "target": 36, "logs": [{"type": "启用指令", "object": "", "operator": "系统", "time": "2026-09-05 16:35:30"}, {"type": "启用版本", "object": "V2", "operator": "系统", "time": "2026-09-05 16:35:28"}, {"type": "新建指令", "object": "", "operator": "系统", "time": "2026-09-05 16:35:25"}], "versions": [{"version": "V2", "name": "餐盘竖直放入沥水架", "description": "【初始状态】1 个餐盘平放在操作台，沥水架有空槽且放置稳定。【结束状态】餐盘竖直插入沥水架空槽并保持稳定，台面无遗留餐盘。【时长上限】2分钟", "image": "quanta-collect:2026.09", "status": "启用", "difficulty": 3, "target": 36, "collected": 9.8, "props": "餐盘、沥水架、防滑垫、餐具篮、操作台、定位贴"}]},
        {"id": "100044", "name": "遥控器收纳", "scene": "家庭", "zone": "客厅", "status": "启用", "collected": 4.5, "target": 20, "logs": [], "versions": [{"version": "V1", "name": "遥控器抽屉收纳", "description": "【初始状态】1 个遥控器放在茶几台面，抽屉闭合且指定收纳区域为空。【结束状态】遥控器平放在抽屉指定收纳区域，抽屉闭合，茶几台面清空。【时长上限】1.5分钟", "image": "quanta-collect:2026.09", "status": "启用", "difficulty": 2, "target": 20, "collected": 4.5, "props": "遥控器、抽屉、收纳盒、茶几、定位贴、防滑垫"}]},
        {"id": "100047", "name": "书本上架", "scene": "家庭", "zone": "书房", "status": "启用", "collected": 8.0, "target": 30, "logs": [], "versions": [{"version": "V2", "name": "书本竖直放回书架", "description": "【初始状态】1 本合拢的书放在书桌上，书架指定位置有足够空位。【结束状态】书本竖直放入书架指定位置，书脊朝外并靠稳书挡，桌面无遗留书本。【时长上限】2分钟", "image": "quanta-collect:2026.09", "status": "启用", "difficulty": 3, "target": 30, "collected": 8.0, "props": "书本、书架、书挡、收纳篮、标签贴、防滑垫"}]},
        {"id": "100060", "name": "办公文具整理", "scene": "办公", "zone": "办公区", "status": "启用", "collected": 12.0, "target": 32, "logs": [], "versions": [{"version": "V1", "name": "办公文具分类归位", "description": "【初始状态】不少于3类办公用品（办公用纸、文件、档案袋等），同款每类不超过1件，散放在打印机旁台面上，文件柜抽屉拉开。【结束状态】所有办公用品全部归入文件柜，抽屉闭合，台面清空无散落物。【时长上限】2.5分钟", "image": "quanta-collect:2026.07", "status": "启用", "difficulty": 2, "target": 32, "collected": 12.0, "props": "办公用纸、文件、档案袋、打印机、文件柜、分类标签"}]},
    ],
    "projects": [
        {"id": "CP260001", "name": "家庭通用数据采集", "type": "指令包采集", "scene": "家庭", "status": "上线", "scheme": "V2", "threshold": 2, "instructionCount": 5, "packageCount": 2, "supplierCount": 2, "enabledSuppliers": 2, "creator": "演示方案管理员", "created": "2026-08-18 10:20:00"},
        {"id": "CP260002", "name": "家庭长尾动作补采", "type": "指令包采集", "scene": "家庭", "status": "待发布", "scheme": "—", "threshold": 1, "instructionCount": 0, "packageCount": 0, "supplierCount": 0, "enabledSuppliers": 0, "creator": "演示方案管理员", "created": "2026-09-02 15:08:00"},
        {"id": "CP260003", "name": "厨房清洁动作专项", "type": "指令包采集", "scene": "家庭", "status": "暂停", "scheme": "V1", "threshold": 2, "instructionCount": 1, "packageCount": 1, "supplierCount": 1, "enabledSuppliers": 0, "creator": "演示运营专员", "created": "2026-08-26 13:40:18"},
        {"id": "CP260004", "name": "办公桌面整理采集", "type": "指令包采集", "scene": "办公", "status": "下线", "scheme": "V1", "threshold": 2, "instructionCount": 1, "packageCount": 1, "supplierCount": 1, "enabledSuppliers": 1, "creator": "演示方案管理员", "created": "2026-07-15 09:32:41"},
    ],
    "schemes": [
        {"projectId": "CP260001", "version": "V2", "status": "上线", "skipLimit": 30, "perInstruction": 1, "perHouse": 3, "creator": "演示方案管理员", "created": "2026-08-27 09:42", "publisher": "演示方案管理员", "published": "2026-08-27 10:06"},
        {"projectId": "CP260001", "version": "V1", "status": "下线", "skipLimit": 20, "perInstruction": 1, "perHouse": 2, "creator": "演示方案管理员", "created": "2026-08-18 10:24", "publisher": "演示方案管理员", "published": "2026-08-18 11:10"},
        {"projectId": "CP260003", "version": "V1", "status": "上线", "skipLimit": 20, "perInstruction": 1, "perHouse": 2, "creator": "演示运营专员", "created": "2026-08-26 14:05", "publisher": "演示运营专员", "published": "2026-08-26 15:12"},
        {"projectId": "CP260004", "version": "V1", "status": "上线", "skipLimit": 15, "perInstruction": 1, "perHouse": 2, "creator": "演示方案管理员", "created": "2026-07-15 10:08", "publisher": "演示方案管理员", "published": "2026-07-15 11:26"},
    ],
    "projectInstructions": [
        {"projectId": "CP260001", "key": "100021-V3", "id": "100021", "version": "V3", "name": "玻璃杯入柜防碰撞版", "description": "【初始状态】1 个空玻璃杯放在操作台，上层橱柜柜门打开，指定位置为空。【结束状态】玻璃杯平稳放在上层橱柜指定位置，柜门闭合，杯体无碰撞或倾倒。【时长上限】2.5分钟", "scene": "家庭", "zone": "厨房", "props": "玻璃杯、橱柜、防滑垫、托盘、隔板、位置标签", "difficulty": 4, "status": "上线", "application": "启用", "target": 24, "collected": 6.2, "threshold": 2, "package": "CIP2609070001", "importer": "演示项目管理员", "importedAt": "2026-08-27 10:12:08"},
        {"projectId": "CP260001", "key": "100036-V2", "id": "100036", "version": "V2", "name": "餐盘竖直放入沥水架", "description": "【初始状态】1 个餐盘平放在操作台，沥水架有空槽且放置稳定。【结束状态】餐盘竖直插入沥水架空槽并保持稳定，台面无遗留餐盘。【时长上限】2分钟", "scene": "家庭", "zone": "厨房", "props": "餐盘、沥水架、防滑垫、餐具篮、操作台、定位贴", "difficulty": 3, "status": "上线", "application": "启用", "target": 36, "collected": 9.8, "threshold": 2, "package": "CIP2609070001", "importer": "演示项目管理员", "importedAt": "2026-08-27 10:14:32"},
        {"projectId": "CP260001", "key": "100008-V2", "id": "100008", "version": "V2", "name": "铅笔归位标准动作", "description": "【初始状态】1 支铅笔平放在书桌台面，笔筒直立且有空位。【结束状态】铅笔插入笔筒并保持稳定，桌面无散落铅笔。【时长上限】1分钟", "scene": "家庭", "zone": "书房", "props": "铅笔、笔筒、书桌、收纳盒、标签贴、托盘", "difficulty": 2, "status": "上线", "application": "启用", "target": 40, "collected": 18.5, "threshold": 2, "package": "CIP2609070002", "importer": "演示项目管理员", "importedAt": "2026-08-27 10:18:45"},
        {"projectId": "CP260001", "key": "100044-V1", "id": "100044", "version": "V1", "name": "遥控器抽屉收纳", "description": "【初始状态】1 个遥控器放在茶几台面，抽屉闭合且指定收纳区域为空。【结束状态】遥控器平放在抽屉指定收纳区域，抽屉闭合，茶几台面清空。【时长上限】1.5分钟", "scene": "家庭", "zone": "客厅", "props": "遥控器、抽屉、收纳盒、茶几、定位贴、防滑垫", "difficulty": 2, "status": "上线", "application": "启用", "target": 20, "collected": 4.5, "threshold": 2, "package": "", "importer": "演示运营专员", "importedAt": "2026-09-06 17:26:10"},
        {"projectId": "CP260001", "key": "100047-V2", "id": "100047", "version": "V2", "name": "书本竖直放回书架", "description": "【初始状态】1 本合拢的书放在书桌上，书架指定位置有足够空位。【结束状态】书本竖直放入书架指定位置，书脊朝外并靠稳书挡，桌面无遗留书本。【时长上限】2分钟", "scene": "家庭", "zone": "书房", "props": "书本、书架、书挡、收纳篮、标签贴、防滑垫", "difficulty": 3, "status": "上线", "application": "启用", "target": 30, "collected": 8.0, "threshold": 2, "package": "CIP2609070005", "importer": "演示项目管理员", "importedAt": "2026-09-06 18:02:18"},
        {"projectId": "CP260003", "key": "100031-V1", "id": "100031", "version": "V1", "name": "抹布定点归位", "description": "【初始状态】1 块抹布散放在水槽左侧台面，右侧标记区域为空且干净。【结束状态】抹布展开并平铺在水槽右侧标记区域内，无折叠、无悬垂。【时长上限】1.5分钟", "scene": "家庭", "zone": "厨房", "props": "抹布、水槽、挂钩、收纳篮、清洁剂、定位贴", "difficulty": 2, "status": "上线", "application": "启用", "target": 30, "collected": 34.2, "threshold": 2, "package": "CIP2608260001", "importer": "演示运营专员", "importedAt": "2026-08-26 15:16:20"},
        {"projectId": "CP260004", "key": "100008-V2", "id": "100008", "version": "V2", "name": "铅笔归位标准动作", "description": "【初始状态】1 支铅笔平放在书桌台面，笔筒直立且有空位。【结束状态】铅笔插入笔筒并保持稳定，桌面无散落铅笔。【时长上限】1分钟", "scene": "办公", "zone": "办公区", "props": "铅笔、笔筒、办公桌、收纳盒、标签贴、托盘", "difficulty": 2, "status": "上线", "application": "启用", "target": 40, "collected": 40, "threshold": 2, "package": "CIP2607150001", "importer": "演示项目管理员", "importedAt": "2026-07-15 11:28:05"},
    ],
    "packages": [
        {"id": "CIP2609070001", "name": "厨房餐具归位", "scene": "家庭", "zone": "厨房", "status": "上线", "keys": ["100021-V3", "100036-V2"], "creator": "演示项目管理员", "created": "2026-09-05 14:20:18", "updated": "2026-09-06 18:20"},
        {"id": "CIP2609070002", "name": "书房文具收纳", "scene": "家庭", "zone": "书房", "status": "下线", "keys": ["100008-V2"], "creator": "演示项目管理员", "created": "2026-09-05 15:08:42", "updated": "2026-09-06 16:35"},
        {"id": "CIP2609070003", "name": "厨房清洁用品归位", "scene": "家庭", "zone": "厨房", "status": "待发布", "keys": [], "creator": "演示运营专员", "created": "2026-09-07 09:10:22", "updated": "2026-09-07 09:10"},
        {"id": "CIP2609070004", "name": "客厅日常收纳", "scene": "家庭", "zone": "客厅", "status": "下线", "keys": ["100044-V1"], "creator": "演示运营专员", "created": "2026-09-06 11:35:09", "updated": "2026-09-06 15:20"},
        {"id": "CIP2609070005", "name": "书房书本归位", "scene": "家庭", "zone": "书房", "status": "上线", "keys": ["100047-V2"], "creator": "演示项目管理员", "created": "2026-09-06 18:05:20", "updated": "2026-09-06 18:05"},
        {"id": "CIP2609090001", "name": "家庭整理执行包", "scene": "家庭", "zone": "厨房", "status": "上线", "keys": ["100021-V3", "100036-V2", "100008-V2", "100044-V1", "100047-V2"], "creator": "演示方案管理员", "created": "2026-09-09 09:10:00", "updated": "2026-09-09 09:10"},
        {"id": "CIP2609090002", "name": "厨房清洁已完成包", "scene": "家庭", "zone": "厨房", "status": "上线", "keys": ["100021-V3"], "creator": "演示方案管理员", "created": "2026-09-09 08:20:00", "updated": "2026-09-09 08:20"},
        {"id": "CIP2608260001", "name": "厨房清洁用品归位", "scene": "家庭", "zone": "厨房", "status": "上线", "keys": ["100031-V1"], "creator": "演示运营专员", "created": "2026-08-26 15:20:12", "updated": "2026-08-26 15:20"},
        {"id": "CIP2607150001", "name": "办公文具整理", "scene": "办公", "zone": "办公区", "status": "上线", "keys": ["100060-V1"], "creator": "演示项目管理员", "created": "2026-07-15 11:30:06", "updated": "2026-07-15 11:30"},
    ],
    "projectPackages": [
        {"projectId": "CP260001", "packageId": "CIP2609070001", "name": "厨房餐具归位", "status": "上线", "offlineKeys": [], "versionOverrides": {}, "addedBy": "演示方案管理员", "addedAt": "2026-09-05 14:25:10"},
        {"projectId": "CP260001", "packageId": "CIP2609070005", "name": "书房书本归位", "status": "上线", "claimedBy": "其他采集员", "offlineKeys": [], "versionOverrides": {}, "addedBy": "演示方案管理员", "addedAt": "2026-09-06 18:08:12"},
        {"projectId": "CP260001", "packageId": "CIP2609090001", "name": "家庭整理执行包", "status": "上线", "offlineKeys": [], "versionOverrides": {}, "addedBy": "演示方案管理员", "addedAt": "2026-09-09 09:12:00"},
        {"projectId": "CP260001", "packageId": "CIP2609090002", "name": "厨房清洁已完成包", "status": "上线", "offlineKeys": [], "versionOverrides": {}, "addedBy": "演示方案管理员", "addedAt": "2026-09-09 08:22:00"},
        {"projectId": "CP260003", "packageId": "CIP2608260001", "name": "厨房清洁用品归位", "status": "暂停", "offlineKeys": [], "versionOverrides": {}, "addedBy": "演示运营专员", "addedAt": "2026-08-26 15:25:30"},
        {"projectId": "CP260004", "packageId": "CIP2607150001", "name": "办公文具整理", "status": "下线", "offlineKeys": [], "versionOverrides": {}, "addedBy": "演示方案管理员", "addedAt": "2026-07-15 11:35:08"},
    ],
    "supplierLibrary": [
        {"id": "SUP-DEMO-001", "name": "示例供应商甲", "valid": True},
        {"id": "SUP-DEMO-002", "name": "示例供应商乙", "valid": True},
        {"id": "SUP-DEMO-003", "name": "示例供应商丙", "valid": True},
        {"id": "SUP-DEMO-004", "name": "示例供应商丁", "valid": False},
    ],
    "suppliers": [
        {"projectId": "CP260001", "id": "SUP-DEMO-001", "name": "示例供应商甲", "status": "启用", "collectors": 18, "hours": 286.4, "tasks": 3, "lastClaim": "2026-09-07 08:54"},
        {"projectId": "CP260001", "id": "SUP-DEMO-002", "name": "示例供应商乙", "status": "启用", "collectors": 9, "hours": 142.8, "tasks": 2, "lastClaim": "2026-09-06 17:21"},
        {"projectId": "CP260003", "id": "SUP-DEMO-001", "name": "示例供应商甲", "status": "停用", "collectors": 8, "hours": 96.5, "tasks": 1, "lastClaim": "2026-09-01 16:12"},
        {"projectId": "CP260004", "id": "SUP-DEMO-002", "name": "示例供应商乙", "status": "启用", "collectors": 5, "hours": 80.0, "tasks": 1, "lastClaim": "2026-08-02 10:45"},
    ],
    "supplierPlanAssignments": [
        {"supplierId": "SUP-DEMO-001", "projectId": "CP260001", "assignedAt": "2026-08-18 11:30"},
        {"supplierId": "SUP-DEMO-001", "projectId": "CP260003", "assignedAt": "2026-08-26 15:30"},
        {"supplierId": "SUP-DEMO-001", "projectId": "CP260004", "assignedAt": "2026-07-15 11:40"},
    ],
    "edge": {
        "connected": False,
        "device": "MOCK-MOZ1-007",
        "task": "上海演示房源 07",
        "project": "家庭通用数据采集",
        "projectId": "CP260001",
        "activeProjectId": "CP260001",
        "activePackage": "CIP2609090001",
        "completedPackages": ["CP260001::CIP2609090002"],
        "instances": {
            "CP260001::CIP2609090001::100021-V3": {"packageId": "CIP2609090001", "status": "待采集", "collected": 0, "required": 5, "reason": ""},
            "CP260001::CIP2609090001::100036-V2": {"packageId": "CIP2609090001", "status": "采集中", "collected": 2, "required": 5, "reason": ""},
            "CP260001::CIP2609090001::100008-V2": {"packageId": "CIP2609090001", "status": "已跳过", "collected": 0, "required": 5, "reason": "房源缺少所需道具"},
            "CP260001::CIP2609090001::100044-V1": {"packageId": "CIP2609090001", "status": "已采满", "collected": 5, "required": 5, "reason": ""},
            "CP260001::CIP2609090001::100047-V2": {"packageId": "CIP2609090001", "status": "未采满", "collected": 3, "required": 5, "reason": "执行条件不安全"},
        },
    },
}


# Iteration is owned by an instruction; version records inherit it only in views.
for _instruction in S026_MOCK_DATA["library"]:
    _instruction["iteration"] = "目标态"

# Explicit submitted-history fixture, separate from currently claimable versions.
_history_instruction = next(item for item in S026_MOCK_DATA["library"] if item["id"] == "100021")
_history_version = next(item for item in _history_instruction["versions"] if item["version"] == "V2")
S026_MOCK_DATA["edge"]["submittedHistory"] = {
    "CP260001::CIP2609070001": [{
        "record": dict(_history_version, key="100021-V2", id="100021", instructionName="玻璃杯入柜", iteration="目标态"),
        "instance": {"status": "已采集", "collected": 5, "required": 5, "elapsedSeconds": 150, "reason": ""},
    }]
}


def _render_page(
    mode,
    title,
    description,
    header_actions="",
    instruction_section="library",
    header_lead="",
):
    tab_key = instruction_section if mode == "instructions" else ("packages" if mode == "package-list" else "")
    tabs = subnav = catalog = ""
    if tab_key:
        title = "指令管理"
        entries = [("library", "指令列表", "/data/instruction-management"), ("packages", "指令包列表", "/data/instruction-packages"), ("approvals", "指令审批", "/data/instruction-management/approval-tasks")]
        tabs = '<nav class="s026-management-tabs" role="tablist" aria-label="指令管理">' + "".join(
            '<a role="tab" aria-selected="' + str(key == tab_key).lower() + '" class="s026-management-tab' + (' active' if key == tab_key else '') + '" href="' + url + '">' + label + '</a>' for key, label, url in entries
        ) + '</nav>'
    if tab_key in ("library", "packages"):
        agent = _agent_mode()
        href = "/data/instruction-management" if tab_key == "library" else "/data/instruction-packages"
        label = "指令" if tab_key == "library" else "指令包"
        subnav = '<nav class="s026-management-tabs s026-management-subtabs" role="tablist" aria-label="' + label + '类型">' + "".join(
            f'<a role="tab" aria-selected="{str(active).lower()}" class="s026-management-tab{" active" if active else ""}" href="{url}">{name}</a>'
            for url, name, active in ((href, "标准化" + label, not agent), (href + "?agent=1", "Agent " + label, agent))
        ) + '</nav>'
        if agent:
            mode, header_actions = "agent-catalog", ""
            kind = "instructions" if tab_key == "library" else "packages"
            catalog = (
                '<link rel="stylesheet" href="/static/agent_collection/style.css">'
                f'<section class="s026-view-pane agent-panel s026-list-surface" data-pane="agent-catalog" '
                f'data-agent-page="{kind}" aria-live="polite">正在加载…</section>'
                '<script defer src="/static/agent_collection/app.js"></script>'
            )
    agent_task = mode == "edge" and has_request_context() and bool(request.args.get("task"))
    edge_view = request.args.get("view") if mode == "edge" and has_request_context() else None
    generation_page = edge_view in ("generate", "generate-photos")
    generation_title = "生成进度详情" if edge_view == "generate-photos" else "生成指令详情"
    agent_edge = ""
    if mode == "edge":
        kind = "edge-generation" if generation_page else "edge" if agent_task else "edge-queue"
        if generation_page:
            title = "端侧采集 / " + generation_title
        if edge_view == "generate-photos":
            kind = "edge-generation-photos"
        agent_edge = (
            '<link rel="stylesheet" href="/static/agent_collection/style.css">'
            f'<div class="agent-panel agent-edge-panel" data-agent-page="{kind}"></div>'
            '<script defer src="/static/agent_collection/app.js"></script>'
        )
    server_plans = []
    if (mode in ("plan-list", "plan-detail", "plan-strategies", "plan-suppliers")
            and has_request_context() and "COLLECTION_DEMO_DB" in current_app.config):
        from post_training_collection import database
        from agent_collection import plans
        from s028 import role

        if role() == "admin":
            with database() as conn:
                server_plans = plans(conn)
    mock_json = json.dumps(S026_MOCK_DATA, ensure_ascii=False).replace("</", "<\\/")
    return (
        _PAGE.replace("__S026_MOCK_DATA__", mock_json)
        .replace("__S026_PAGE_MODE__", mode)
        .replace("__S026_PAGE_TITLE__", title)
        .replace("__S026_PAGE_DESCRIPTION__", description)
        .replace("__S026_HEADER_ACTIONS__", header_actions)
        .replace("__S026_MANAGEMENT_TABS__", tabs + subnav)
        .replace("__S026_AGENT_CATALOG__", catalog)
        .replace("__S026_AGENT_EDGE__", agent_edge)
        .replace("__S026_EDGE_SCREEN_TITLE__", generation_title if generation_page else "指令包列表")
        .replace("__S026_STANDARD_EDGE_VISIBILITY__", "hidden" if agent_task or generation_page else "")
        .replace("__S026_AGENT_MODE__", AGENT_MODE)
        .replace("__S026_SERVER_PLANS__", json.dumps(server_plans, ensure_ascii=False).replace("</", "<\\/"))
        .replace("__S026_HEADER_LEAD__", header_lead)
        .replace("__S026_INSTRUCTION_SECTION__", instruction_section)
    )


def _agent_mode():
    return has_request_context() and request.args.get("agent") == "1"


def _instruction_actions():
    return """
    <nav class="s026-section-buttons" aria-label="指令管理页面">
      <a class="s026-section-button s026-section-primary" href="/data/instruction-management/approval-tasks">指令审批</a>
    </nav>
    """


def render_instruction_management():
    return _render_page(
        "instructions",
        "指令管理",
        "",
        "",
        "library",
    )


def render_instruction_approval_tasks():
    return _render_page(
        "instructions",
        "指令审批",
        "",
        '<button class="s026-btn primary s026-head-primary" type="button" onclick="s026OpenUpload()">上传指令表</button>',
        "approvals",
        "",
    )


def render_instruction_approval_detail():
    return _render_page(
        "approval-detail",
        "指令审批详情",
        "",
        '<button class="s026-btn primary s026-head-primary" id="s026StartApprovalHead" type="button" hidden>发起审批</button><button class="s026-btn primary s026-head-primary" id="s026CompleteApprovalHead" type="button" onclick="s026CompleteApproval()">完成审批</button>',
        "approvals",
        '<a class="s026-back-link" href="/data/instruction-management/approval-tasks">‹ 返回</a>',
    )


def render_collection_plans():
    return _render_page(
        "plan-list",
        "方案管理",
        "",
        '<button class="s026-btn primary s026-head-primary" type="button" onclick="s026OpenPlanCreate()">新建采集方案</button>',
    )


def render_supplier_collection_plans():
    return _render_page(
        "supplier-plan-list",
        "采集方案",
        "",
        "",
    )


def render_supplier_collection_plan_detail():
    return _render_page(
        "supplier-plan-detail",
        "采集方案详情",
        "",
        "",
        "library",
        '<a class="s026-back-link" href="/data/collection-plans/assigned">‹ 返回</a>',
    )


def render_instruction_packages():
    return _render_page(
        "package-list",
        "指令包管理",
        "",
        '<button class="s026-btn primary s026-head-primary" type="button" onclick="s026OpenPackageCreate()">创建指令包</button><button class="s026-btn s026-head-primary" type="button" onclick="s026OpenBatchPackages()">批量创建</button>',
    )


def render_instruction_package_detail():
    return _render_page(
        "package-detail",
        "指令包详情",
        "",
        '<button class="s026-btn" id="s026PackagePublishButton" type="button" onclick="s026RequestPackageStatus(s026ActivePackage,\'上线\',\'发布\')">发布</button>',
        "library",
        '<a class="s026-back-link" href="/data/instruction-packages">‹ 返回</a>',
    )


def render_collection_plan_detail():
    return _render_page(
        "plan-detail",
        "采集方案详情",
        "",
        '<div class="s026-detail-actions" id="s026PlanDetailActions"></div>',
        "library",
        '<a class="s026-back-link" href="/data/collection-plans">‹ 返回</a>',
    )


def render_collection_strategy_management():
    return _render_page(
        "plan-strategies",
        "采集方案详情",
        "",
        '<div class="s026-detail-actions" id="s026PlanDetailActions"></div>',
        "library",
        '<a class="s026-back-link" href="/data/collection-plans">‹ 返回</a>',
    )


def render_collection_supplier_management():
    return _render_page(
        "plan-suppliers",
        "采集方案详情",
        "",
        '<div class="s026-detail-actions" id="s026PlanDetailActions"></div>',
        "library",
        '<a class="s026-back-link" href="/data/collection-plans">‹ 返回</a>',
    )


def render_collection_plan_package_detail():
    return _render_page(
        "plan-package-detail",
        "指令包详情",
        "",
        "",
        "library",
        '<a class="s026-back-link" href="/data/collection-plans/detail?id=CP260001" id="s026BackToPlanFromPackage">‹ 返回</a>',
    )


def render_edge_collection_app():
    return _render_page(
        "edge",
        "端侧采集 / 指令包列表",
        "",
        '<a class="s026-btn" href="/data/collection-plans">返回采集方案</a>',
    )


def render_edge_collection_package_detail():
    return _render_page(
        "edge-package-detail",
        "端侧采集 / 指令包详情",
        "",
        '<a class="s026-btn" href="/data/edge-collection?project=CP260001" id="s026BackToEdgePackages">返回指令包列表</a>',
    )


def render_collection_projects():
    """Compatibility alias for the former collection-projects renderer."""
    return render_collection_plans()


def render_collection_project_detail():
    """Compatibility alias for the former collection-project detail renderer."""
    return render_collection_plan_detail()


def render_instruction_collection():
    """Compatibility alias for callers using the original renderer name."""
    return render_instruction_management()


_PAGE = r"""
<link rel="stylesheet" href="/static/shared/table-upload.css">
<style>
.s026{--ink:#20383f;--muted:#718188;--brand:#149daa;--brand-dark:#0f7e88;--line:#e1e8ea;--soft:#f5f8f9;--green:#2f8a68;--amber:#b87913;--red:#c6534b;color:var(--ink)}
.s026 *{box-sizing:border-box}.s026 button,.s026 input,.s026 select,.s026 textarea{font:inherit}.s026 button{cursor:pointer}.s026 button:disabled{cursor:not-allowed;opacity:.45}
.s026-head{display:flex;align-items:flex-start;justify-content:space-between;gap:20px;margin:0 0 18px}.s026-head-copy{min-width:0}.s026-head-title-row{display:flex;align-items:center;gap:18px}.s026-head h1{margin:0;font-size:24px;letter-spacing:-.3px}.s026-head p{margin:7px 0 0;color:var(--muted);font-size:13px}.s026-head-actions{display:flex;align-items:center;gap:9px}.s026-back-link{display:inline-flex;align-items:center;color:var(--brand);font-size:14px;text-decoration:none;white-space:nowrap}.s026-back-link:hover{color:var(--brand-dark)}.s026-demo-tools{position:fixed;right:22px;bottom:20px;z-index:2250;display:flex;align-items:center;gap:9px;padding:8px;border:1px solid rgba(206,217,220,.9);border-radius:9px;background:rgba(255,255,255,.96);box-shadow:0 8px 28px rgba(32,56,63,.14);backdrop-filter:blur(8px)}.s026-mock-badge{display:inline-flex;align-items:center;gap:6px;padding:7px 10px;border:1px solid #b7dddd;border-radius:999px;background:#f1fbfb;color:#16757d;font-size:11px;font-weight:650}.s026-mock-badge:before{content:"";width:7px;height:7px;border-radius:50%;background:#49b7a5}
.s026-section-buttons{display:flex;gap:7px}.s026-section-button{display:inline-flex;min-height:32px;align-items:center;padding:6px 12px;border:1px solid #ced9dc;border-radius:6px;background:#fff;color:#4b626a;font-size:12px;text-decoration:none;cursor:pointer}.s026-section-button:hover{border-color:#7abfc5;color:var(--brand-dark)}.s026-section-button.active{border-color:var(--brand);background:var(--brand);color:#fff}.s026-section-button.s026-section-primary{min-height:46px;padding:8px 25px;border-color:var(--brand);border-radius:12px;background:var(--brand);box-shadow:0 4px 12px rgba(20,157,170,.16);color:#fff;font-size:16px;font-weight:700}.s026-section-button.s026-section-primary:hover{border-color:var(--brand-dark);background:var(--brand-dark);color:#fff}.s026-head-primary{min-height:38px;padding:7px 17px;font-weight:650}
.s026-view-tabs,.s026-subtabs{display:flex;gap:22px;border-bottom:1px solid var(--line)}.s026-view-tabs{margin-bottom:18px}.s026-view-tab,.s026-subtab{position:relative;padding:0 2px 12px;border:0;background:none;color:var(--muted);font-size:13px}.s026-view-tab.active,.s026-subtab.active{color:var(--brand-dark);font-weight:650}.s026-view-tab.active:after,.s026-subtab.active:after{content:"";position:absolute;right:0;bottom:-1px;left:0;height:2px;background:var(--brand)}.s026-view-pane,.s026-subpane,.s026-project-pane{display:none}.s026-view-pane.active,.s026-subpane.active,.s026-project-pane.active{display:block}
.s026-flow{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;margin-bottom:18px}.s026-flow-step{position:relative;padding:12px 14px;border:1px solid var(--line);border-radius:8px;background:#fff}.s026-flow-step:not(:last-child):after{content:"›";position:absolute;right:-8px;top:50%;z-index:1;transform:translateY(-50%);width:15px;height:22px;background:#f7f9fa;color:#9aa8ac;text-align:center}.s026-flow-step b{display:block;margin-bottom:4px;font-size:12px}.s026-flow-step span{color:var(--muted);font-size:10.5px}.s026-flow-step.live{border-color:#92ced2;background:#f1fbfb}.s026-flow-step.live b{color:var(--brand-dark)}
.s026-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:14px 0 10px}.s026-toolbar h2{margin:0;font-size:16px}.s026-toolbar p{margin:4px 0 0;color:var(--muted);font-size:11px}.s026-toolbar-actions{display:flex;gap:8px}.s026-btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:32px;padding:6px 12px;border:1px solid #ced9dc;border-radius:6px;background:#fff;color:#4b626a;font-size:12px}.s026-btn:hover{border-color:#7abfc5;color:var(--brand-dark)}.s026-btn.primary{border-color:var(--brand);background:var(--brand);color:#fff}.s026-btn.primary:hover{background:var(--brand-dark)}.s026-btn.danger{border-color:#efc7c3;color:var(--red)}.s026-btn.link{min-height:0;padding:0;border:0;background:none;color:var(--brand-dark)}
.s026-filter{display:flex;align-items:flex-end;gap:10px;flex-wrap:wrap;margin-bottom:12px;padding:12px;border:1px solid var(--line);border-radius:8px;background:var(--soft)}.s026-field{display:flex;flex-direction:column;gap:5px;min-width:150px}.s026-field.grow{flex:1}.s026-field label{color:#687a80;font-size:10.5px}.s026-field input,.s026-field select,.s026-field textarea{width:100%;min-height:34px;padding:7px 9px;border:1px solid #d6e0e2;border-radius:6px;background:#fff;color:var(--ink);font-size:12px;outline:0}.s026-field textarea{min-height:82px;resize:vertical}.s026-field input:focus,.s026-field select:focus,.s026-field textarea:focus{border-color:#68bcc3;box-shadow:0 0 0 2px rgba(20,157,170,.1)}
.s026-btn.s026-head-primary{min-height:38px;padding:7px 17px;font-weight:650}
.s026-table-wrap{overflow:auto;border:1px solid var(--line);border-radius:8px;background:#fff}.s026-table{width:100%;min-width:900px;border-collapse:collapse}.s026-table th{padding:10px 12px;background:#f4f7f8;color:#687a80;font-size:11px;font-weight:600;text-align:left;white-space:nowrap}.s026-table td{padding:11px 12px;border-top:1px solid #edf1f2;color:#405960;font-size:12px;vertical-align:middle}.s026-table tr:hover td{background:#fbfdfd}.s026-actions{display:flex;gap:10px;white-space:nowrap}.s026-code{font:600 11px 'SF Mono',Menlo,monospace;color:#3e5961}.s026-name{font-weight:650;color:#263e46}.s026-small{display:block;margin-top:3px;color:#879399;font-size:10.5px}.s026-status{display:inline-flex;padding:3px 8px;border-radius:999px;background:#edf2f3;color:#64767c;font-size:10.5px;white-space:nowrap}.s026-status.green{background:#e8f6ef;color:var(--green)}.s026-status.amber{background:#fff4db;color:#a86600}.s026-status.red{background:#fdeceb;color:var(--red)}.s026-status.blue{background:#eaf4fb;color:#287ba0}.s026-progress{display:flex;align-items:center;gap:8px}.s026-progress-track{width:92px;height:6px;overflow:hidden;border-radius:99px;background:#e7edef}.s026-progress-track i{display:block;height:100%;border-radius:99px;background:var(--brand)}
.s026-list-surface{overflow:hidden;border:1px solid var(--line);border-radius:10px;background:#fff;box-shadow:0 1px 2px rgba(34,61,69,.03)}.s026-list-toolbar{margin:0;padding:18px 20px;border-bottom:1px solid var(--line);background:#fff}.s026-list-actionbar{justify-content:flex-end;padding-top:14px;padding-bottom:14px}.s026-list-toolbar h2{color:#263e46;font-size:17px}.s026-list-toolbar p{margin-top:5px;font-size:12px;line-height:1.55}.s026-list-eyebrow{display:block;margin-bottom:5px;color:var(--brand-dark);font-size:10px;font-weight:700;letter-spacing:.08em}.s026-filter-panel{display:grid;grid-template-columns:repeat(14,minmax(0,1fr));align-items:end;gap:12px;margin:0;padding:16px 20px;border:0;border-bottom:1px solid var(--line);border-radius:0;background:#f8fafb}.s026-filter-panel .s026-field{grid-column:span 2;min-width:0}.s026-filter-panel .s026-field.grow{grid-column:span 3}.s026-filter-panel .s026-field label{font-size:11px;font-weight:600}.s026-filter-panel .s026-field input,.s026-filter-panel .s026-field select{font-size:12px}.s026-filter-panel .s026-date-range{display:grid;grid-template-columns:minmax(118px,1fr) auto minmax(118px,1fr)}.s026-filter-actions{display:flex;align-items:center;justify-content:flex-end;align-self:end;grid-column:span 1;gap:8px}.s026-filter-actions .s026-btn{width:100%}.s026-filter-actions.s026-query-actions{grid-column:span 2}.s026-filter-actions.s026-query-actions .s026-btn{width:auto}.s026-result-panel{padding:16px 20px 20px}.s026-table-heading{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;margin:0 2px 10px}.s026-table-heading>div{display:flex;align-items:baseline;gap:10px}.s026-table-heading b{font-size:14px}.s026-table-heading span{color:var(--muted);font-size:11px}.s026-table-heading>span:last-child{display:inline-flex;align-items:center;gap:6px}.s026-table-heading>span:last-child:before{content:"";width:6px;height:6px;border-radius:50%;background:#65b8bf}.s026-list-surface .s026-table th{padding:12px 14px}.s026-list-surface .s026-table td{padding:13px 14px}.s026-list-notice{margin:14px 0 0}.s026-list-surface .s026-table-wrap{border-color:#dfe7e9}.s026-detail-surface{display:flex;flex-direction:column;gap:16px}.s026-detail-surface .s026-project-head{margin-bottom:0}.s026-detail-section{padding:16px;border:1px solid var(--line);border-radius:9px;background:#fff}.s026-section-title{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin-bottom:14px}.s026-section-title h3{margin:0;color:#263e46;font-size:15px}.s026-section-title p{margin:4px 0 0;color:var(--muted);font-size:11px}.s026-section-actions{display:flex;align-items:center;gap:10px}.s026-section-actions>span{color:var(--muted);font-size:11px;white-space:nowrap}.s026-detail-section .s026-field label{font-size:12px}.s026-detail-section .s026-field input{font-size:13px}
.s026-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-bottom:16px}.s026-kpi{padding:15px 16px;border:1px solid var(--line);border-radius:9px;background:#fff}.s026-kpi span{display:block;color:var(--muted);font-size:11px}.s026-kpi b{display:block;margin:7px 0 3px;font-size:22px}.s026-kpi small{color:#8a979c;font-size:10.5px}
.s026-project-shell{display:grid;grid-template-columns:240px minmax(0,1fr);gap:14px}.s026-project-list,.s026-project-main{border:1px solid var(--line);border-radius:9px;background:#fff}.s026-project-list{padding:10px}.s026-project-card{display:block;width:100%;margin:0 0 6px;padding:12px;border:1px solid transparent;border-radius:7px;background:transparent;text-align:left}.s026-project-card:hover{background:#f7fafb}.s026-project-card.active{border-color:#9ed2d5;background:#eef9f9}.s026-project-card b{display:block;margin-bottom:5px;color:#314b53;font-size:12px}.s026-project-card span{display:flex;align-items:center;justify-content:space-between;color:#849196;font-size:10.5px}.s026-project-main{min-width:0;padding:16px}.s026-project-head{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:16px}.s026-project-identity{display:flex;align-items:baseline;gap:12px;min-width:0;flex-wrap:wrap}.s026-project-head h2{margin:0;font-size:18px}.s026-project-head p{margin:0;color:var(--muted);font-size:11px}.s026-project-head-actions{display:flex;align-items:center;gap:8px}.s026-project-tabs{display:flex;gap:4px;overflow:auto;margin:0 -16px 16px;padding:0 16px 10px;border-bottom:1px solid var(--line)}.s026-project-tab{flex:none;padding:7px 11px;border:0;border-radius:6px;background:transparent;color:#65777d;font-size:11.5px}.s026-project-tab.active{background:#eaf7f7;color:var(--brand-dark);font-weight:650}
.s026-lifecycle{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px;margin:14px 0}.s026-lifecycle div{padding:11px 10px;border:1px solid var(--line);border-radius:7px;background:#fafcfc;color:#74848a;font-size:10.5px;text-align:center}.s026-lifecycle div.done{border-color:#a6d6cc;background:#edf8f4;color:#357c67}.s026-lifecycle div.current{border-color:#7dc2c8;background:#edfafa;color:#147984;font-weight:650}
.s026-package-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.s026-package-card{padding:14px;border:1px solid var(--line);border-radius:9px;background:#fff}.s026-package-card h3{margin:8px 0 5px;font-size:14px}.s026-package-card p{margin:0;color:var(--muted);font-size:11px;line-height:1.6}.s026-package-meta{display:flex;align-items:center;justify-content:space-between;margin-top:12px;padding-top:10px;border-top:1px solid #edf1f2}.s026-package-meta span{color:#7d8b90;font-size:10.5px}
.s026-device-bar{position:sticky;top:0;z-index:3;display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:14px;padding:12px 14px;border:1px solid var(--line);border-radius:8px;background:rgba(255,255,255,.96)}.s026-device-info{display:flex;align-items:center;gap:10px}.s026-device-dot{width:9px;height:9px;border-radius:50%;background:#b3bdc0}.s026-device-dot.connected{background:#38a87e;box-shadow:0 0 0 4px #e4f5ee}.s026-device-info b{display:block;font-size:12px}.s026-device-info span{display:block;margin-top:2px;color:var(--muted);font-size:10.5px}.s026-edge-layout{display:block}.s026-edge-packages,.s026-edge-work{min-width:0}.s026-edge-package{margin-bottom:10px;padding:14px;border:1px solid var(--line);border-radius:9px;background:#fff}.s026-edge-package.active{border-color:#79c0c6;box-shadow:0 0 0 2px rgba(20,157,170,.08)}.s026-edge-package-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}.s026-edge-package-head h3{margin:5px 0 2px;font-size:14px}.s026-edge-field{margin-top:12px}.s026-edge-field>b{color:#65777d;font-size:10.5px}.s026-props{display:flex;flex-wrap:wrap;gap:5px;margin:10px 0}.s026-prop{padding:3px 7px;border-radius:4px;background:#f0f4f5;color:#61747a;font-size:10.5px}.s026-edge-work{padding:15px;border:1px solid var(--line);border-radius:9px;background:#fff}.s026-edge-work h3{margin:4px 0;font-size:15px}.s026-edge-summary{display:flex;align-items:flex-start;justify-content:space-between;gap:10px;margin-bottom:12px}.s026-instance-list{display:flex;flex-direction:column;gap:8px;margin:12px 0}.s026-instance{display:grid;grid-template-columns:26px minmax(0,1fr) auto;gap:8px;align-items:start;padding:11px;border:1px solid #e7ecee;border-radius:7px;background:#fbfcfc}.s026-instance.current{border-color:#82c5ca;background:#f0fafa}.s026-instance-index{display:flex;width:22px;height:22px;align-items:center;justify-content:center;border-radius:50%;background:#edf2f3;color:#65777d;font-size:10px}.s026-instance b{display:block;font-size:11.5px}.s026-instance span{display:block;margin-top:3px;color:#71858c;font-size:10px;line-height:1.5}.s026-instance span.s026-field-caption{margin-top:8px;color:#97a5a9;font-size:9px}.s026-instance-copy p{margin:7px 0;color:#4f666e;font-size:11px;line-height:1.6}.s026-instance-copy p em{display:block;margin-bottom:2px;color:#97a5a9;font-size:9px;font-style:normal}.s026-instance-actions{display:flex;align-items:center;gap:6px;grid-column:2/-1}.s026-instance-progress{color:#62767d;font-size:10.5px}.s026-skip-reason{margin-top:7px;padding:7px 9px;border-radius:5px;background:#fff4db;color:#82580a;font-size:10px;line-height:1.5}.s026-skip-reason b{display:inline;margin-right:6px;font-size:10px}.s026-edge-submit{width:100%;margin-top:12px}.s026-edge-back{display:inline-flex;width:30px;height:30px;align-items:center;justify-content:center;border-radius:50%;color:#486068;font-size:18px}.s026-current-card{padding:14px;border-radius:8px;background:#f5f8f9}.s026-current-card h4{margin:0 0 7px;font-size:14px}.s026-current-card p{margin:0 0 10px;color:#5d7178;font-size:11.5px;line-height:1.65}.s026-current-actions{display:flex;gap:8px}.s026-empty{padding:32px 16px;color:#87959a;text-align:center;font-size:12px}
.s026-phone{width:min(430px,100%);margin:0 auto;padding:12px;border-radius:34px;background:#16292f;box-shadow:0 20px 50px rgba(25,48,55,.2)}.s026-phone-screen{position:relative;min-height:690px;overflow:hidden;border-radius:24px;background:#f4f7f8}.s026-phone-top{display:flex;align-items:center;justify-content:space-between;padding:15px 18px 12px;background:#fff;border-bottom:1px solid var(--line)}.s026-phone-top b{font-size:15px}.s026-phone-top span{color:var(--muted);font-size:10px}.s026-phone-body{padding:12px}.s026-phone .s026-device-bar{position:static}.s026-phone .s026-filter{display:grid;grid-template-columns:1fr 1fr}.s026-phone .s026-field{min-width:0}.s026-phone .s026-edge-layout{display:block}.s026-phone .s026-edge-work{margin-top:10px}.s026-phone .s026-toolbar{margin-top:4px}.s026-phone .s026-toolbar h2{font-size:15px}.s026-phone .s026-table{min-width:0}.s026-phone-modal-mask{position:absolute;inset:0;z-index:20;display:none;align-items:flex-end;background:rgba(18,35,41,.48);backdrop-filter:blur(2px)}.s026-phone-modal-mask.active{display:flex}.s026-phone-modal{width:100%;padding:18px;border-radius:20px 20px 0 0;background:#fff;box-shadow:0 -14px 34px rgba(16,38,44,.2)}.s026-phone-modal-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:16px}.s026-phone-modal-head h4{margin:0;font-size:15px}.s026-phone-modal-body{display:flex;flex-direction:column;gap:12px}.s026-phone-modal-foot{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:18px}.s026-phone-modal-foot .s026-btn{min-height:38px}.s026-phone-modal .s026-close{font-size:20px}
.s026-mask{position:fixed;inset:0;z-index:2400;display:none;align-items:center;justify-content:center;background:rgba(20,36,41,.44)}.s026-mask.active{display:flex}.s026-modal{width:min(760px,calc(100vw - 36px));max-height:86vh;overflow:hidden;border-radius:10px;background:#fff;box-shadow:0 18px 55px rgba(10,30,36,.2)}.s026-modal.wide{width:min(1060px,calc(100vw - 36px))}.s026-modal-head,.s026-modal-foot{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:15px 18px;border-bottom:1px solid var(--line)}.s026-modal-head h3{margin:0;font-size:16px}.s026-modal-body{max-height:calc(86vh - 126px);overflow:auto;padding:18px}.s026-modal-foot{justify-content:flex-end;border-top:1px solid var(--line);border-bottom:0}.s026-close{width:30px;height:30px;border:0;background:transparent;color:#7a898e;font-size:22px}.s026-form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.s026-notice{margin:10px 0;padding:10px 12px;border-left:3px solid var(--brand);background:#f1f9fa;color:#587078;font-size:11px;line-height:1.6}.s026-errors{margin:0;padding-left:20px;color:#a74d46;font-size:12px;line-height:1.9}.s026-radio-actions{display:flex;gap:6px}.s026-radio-actions button{padding:4px 8px;border:1px solid #d4dfe1;border-radius:5px;background:#fff;color:#65777d;font-size:10.5px}.s026-radio-actions button.active-pass{border-color:#78bea6;background:#e9f7f0;color:#277e60}.s026-radio-actions button.active-fail{border-color:#dfa5a0;background:#fceeed;color:#b84d45}.s026-drag{cursor:grab;color:#9aa7ab}.s026-inline-input{width:82px!important;min-height:28px!important;padding:4px 6px!important}
.s026-mask{position:fixed;inset:0;z-index:2400;display:none;align-items:center;justify-content:center;background:rgba(20,36,41,.44)}.s026-mask.active{display:flex}.s026-modal{width:min(760px,calc(100vw - 36px));max-height:86vh;overflow:hidden;border-radius:10px;background:#fff;box-shadow:0 18px 55px rgba(10,30,36,.2)}.s026-modal.wide{width:min(1060px,calc(100vw - 36px))}.s026-modal-head,.s026-modal-foot{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:15px 18px;border-bottom:1px solid var(--line)}.s026-modal-head h3{margin:0;font-size:16px}.s026-modal-body{max-height:calc(86vh - 126px);overflow:auto;padding:18px}.s026-modal-foot{justify-content:flex-end;border-top:1px solid var(--line);border-bottom:0}.s026-close{width:30px;height:30px;border:0;background:transparent;color:#7a898e;font-size:22px}.s026-form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.s026-notice{margin:10px 0;padding:10px 12px;border-left:3px solid var(--brand);background:#f1f9fa;color:#587078;font-size:11px;line-height:1.6}.s026-errors{margin:0;padding-left:20px;color:#a74d46;font-size:12px;line-height:1.9}.s026-radio-actions{display:flex;gap:6px}.s026-radio-actions button{padding:4px 8px;border:1px solid #d4dfe1;border-radius:5px;background:#fff;color:#65777d;font-size:10.5px}.s026-radio-actions button.active-pass{border-color:#78bea6;background:#e9f7f0;color:#277e60}.s026-radio-actions button.active-fail{border-color:#dfa5a0;background:#fceeed;color:#b84d45}.s026-drag{cursor:grab;color:#9aa7ab}.s026-inline-input{width:82px!important;min-height:28px!important;padding:4px 6px!important}.s026-approval-summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:12px 0 16px}.s026-summary-item{padding:12px;border:1px solid var(--line);border-radius:8px;background:#fff}.s026-summary-item span{display:block;color:var(--muted);font-size:10.5px}.s026-summary-item b{display:block;margin-top:5px;font-size:12px}.s026-approval-detail-table{min-width:1780px}.s026-reason-select{min-width:170px;padding:5px 7px;border:1px solid #d6e0e2;border-radius:5px;background:#fff;font-size:11px}.s026-fixed-actions th:last-child,.s026-fixed-actions td:last-child{position:sticky;right:0;z-index:2;min-width:118px;background:#fff;box-shadow:-8px 0 12px -12px rgba(34,61,69,.55)}.s026-fixed-actions th:last-child{z-index:3;background:#f4f7f8}.s026-fixed-actions tr:hover td:last-child{background:#fbfdfd}.s026-drawer-mask{position:fixed;inset:0;z-index:2380;display:flex;justify-content:flex-end;background:rgba(20,36,41,.32);opacity:0;pointer-events:none;transition:opacity .18s ease}.s026-drawer-mask.active{opacity:1;pointer-events:auto}.s026-drawer{display:flex;width:min(760px,calc(100vw - 42px));height:100%;flex-direction:column;background:#fff;box-shadow:-18px 0 45px rgba(10,30,36,.18);transform:translateX(100%);transition:transform .22s ease}.s026-drawer-mask.active .s026-drawer{transform:translateX(0)}.s026-drawer-head{display:flex;align-items:center;justify-content:space-between;gap:14px;padding:18px 20px;border-bottom:1px solid var(--line)}.s026-drawer-head h3{margin:0;font-size:17px}.s026-drawer-body{flex:1;overflow:auto;padding:20px;background:#f7f9fa}.s026-drawer-summary{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin-bottom:14px;padding:16px;border:1px solid var(--line);border-radius:8px;background:#fff}.s026-drawer-summary h4{margin:4px 0 5px;font-size:16px}.s026-drawer-summary p{margin:0;color:var(--muted);font-size:12px}.s026-version-list{display:flex;flex-direction:column;gap:12px}.s026-version-card{padding:16px;border:1px solid var(--line);border-radius:8px;background:#fff}.s026-version-card-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:14px}.s026-version-card-head h4{margin:3px 0 0;font-size:14px}.s026-version-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.s026-version-field{min-width:0}.s026-version-field.wide{grid-column:1/-1}.s026-version-field>span{display:block;margin-bottom:4px;color:#879399;font-size:11px}.s026-version-field>b,.s026-version-field>p{margin:0;color:#405960;font-size:12px;line-height:1.65;word-break:break-word}.s026-version-card-foot{display:flex;justify-content:flex-end;margin-top:14px;padding-top:12px;border-top:1px solid #edf1f2}
.s026-modal-heading{display:flex;min-width:0;align-items:center;gap:12px;flex-wrap:wrap}.s026-modal-head-actions{display:flex;align-items:center;gap:7px}.s026-modal-head-actions:empty{display:none}.s026-modal-head-actions .s026-btn{min-height:28px;padding:4px 9px;font-size:11px}
.s026-head p:empty{display:none}.s026-date-range{display:flex;align-items:center;gap:6px}.s026-date-range input{min-width:132px}.s026-date-range span{color:var(--muted);font-size:11px}.s026-detail-actions{display:flex;align-items:center;gap:8px}.s026-pagination{display:flex;align-items:center;justify-content:flex-end;gap:8px;padding:14px 2px;color:var(--muted);font-size:11px}.s026-pagination .s026-btn{min-width:32px;padding:4px 8px}.s026-progress{min-width:205px}.s026-progress-meta{display:flex;min-width:86px;flex-direction:column;gap:2px}.s026-progress-meta small{color:var(--muted);font-size:9.5px}.s026-progress.is-over .s026-progress-track i{background:var(--green)}.s026-progress.is-over .s026-progress-meta small{color:var(--green)}
.s026-project-detail{width:100%;padding:18px}.s026-project-link{border:0;background:none;color:var(--brand-dark);font-weight:650;padding:0;text-align:left}.s026-project-rule-list{margin:0;padding-left:18px;color:#587078;line-height:1.8}.s026-choice-list{border:1px solid var(--line);border-radius:8px}.s026-choice-row{display:flex;align-items:flex-start;gap:10px;padding:11px 12px;border-bottom:1px solid #edf1f2}.s026-choice-row:last-child{border-bottom:0}.s026-choice-row input{margin-top:3px}.s026-choice-content{min-width:0;flex:1}.s026-choice-content b{display:block;font-size:12px}.s026-choice-content span{display:block;margin-top:3px;color:var(--muted);font-size:10.5px;line-height:1.5}.s026-inline-edit{display:flex;gap:8px}.s026-inline-edit input{min-width:0;flex:1}.s026-package-select-state{min-width:54px;color:var(--brand-dark);font-size:11px;font-weight:650}.s026-package-select-state.imported{color:var(--muted)}
.s026-section-button.s026-section-primary{min-height:38px;padding:7px 18px;border-radius:9px;font-size:14px}.s026-btn.edge{border-color:#405f7b;background:#405f7b;color:#fff}.s026-btn.edge:hover{border-color:#2f4d68;background:#2f4d68;color:#fff}.s026-drawer{width:min(560px,calc(100vw - 42px))}.s026-drawer-heading{display:flex;min-width:0;align-items:center;gap:12px;flex-wrap:wrap}.s026-drawer-head-actions{display:flex;align-items:center;gap:7px}.s026-drawer-head-actions:empty{display:none}.s026-drawer-head-actions .s026-btn{min-height:28px;padding:4px 9px;font-size:11px}.s026-drawer-form{display:flex;min-height:calc(100vh - 78px);flex-direction:column}.s026-drawer-form-foot{display:flex;justify-content:flex-end;gap:8px;margin-top:auto;padding-top:18px}.s026-form-stack{display:flex;flex-direction:column;gap:14px}.s026-form-stack .s026-field{width:100%}.s026-limit-detail{display:grid;grid-template-columns:minmax(0,1fr) 118px;gap:8px;margin-top:8px}.s026-limit-unit{display:flex;min-height:34px;align-items:center;justify-content:center;padding:7px 9px;border:1px solid #d6e0e2;border-radius:6px;background:#f4f7f8;color:#65777d;font-size:11px}.s026-version-list{gap:10px}.s026-version-card{padding:14px}.s026-version-card-head{align-items:center;margin-bottom:12px}.s026-version-card-identity{display:flex;min-width:0;align-items:center;gap:8px}.s026-version-card-identity h4{overflow:hidden;margin:0;text-overflow:ellipsis;white-space:nowrap}.s026-version-card-actions{display:flex;align-items:center;gap:10px}.s026-version-details{display:flex;flex-direction:column;gap:12px}.s026-version-detail-block{padding-top:10px;border-top:1px solid #edf1f2}.s026-version-detail-block:first-child{padding-top:0;border-top:0}.s026-version-detail-block>span,.s026-version-meta-item>span{display:block;margin-bottom:5px;color:#879399;font-size:11px}.s026-version-detail-block>p,.s026-version-meta-item>b,.s026-version-meta-item>p{margin:0;color:#405960;font-size:12px;line-height:1.55;word-break:break-word}.s026-version-meta-row{display:grid;grid-template-columns:minmax(0,1fr) 90px;gap:14px}.s026-checkbox-cell{width:44px;text-align:center!important}.s026-bulk-bar{display:flex;align-items:center;justify-content:flex-end;gap:10px;margin:0 0 10px}.s026-bulk-bar span{color:var(--muted);font-size:11px}.s026-config-layout{display:grid;grid-template-columns:168px minmax(0,1fr);gap:16px;align-items:start}.s026-config-nav{display:flex;flex-direction:column;gap:8px;padding:12px;border:1px solid var(--line);border-radius:10px;background:#fff}.s026-config-nav button{display:flex;align-items:center;width:100%;padding:11px 12px;border:0;border-radius:7px;background:transparent;color:#65777d;text-align:left;font-size:12px}.s026-config-nav button.active{background:#eaf7f7;color:var(--brand-dark);font-weight:650}.s026-config-content-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:16px}.s026-config-content-head h2{margin:0;font-size:18px}.s026-config-content-head p{margin:4px 0 0;color:var(--muted);font-size:11px}.s026-config-title-row{display:flex;align-items:center;gap:8px}.s026-icon-btn{display:inline-flex;width:30px;height:30px;align-items:center;justify-content:center;border:1px solid #ccd9dc;border-radius:6px;background:#fff;color:var(--brand-dark);font-size:16px;line-height:1}.s026-icon-btn:hover{border-color:var(--brand);background:#eef9f9}.s026-import-search{margin-bottom:12px}
.s026-select-action{display:inline-flex;align-items:center;gap:5px}.s026-row-select{display:inline-flex;align-items:center;gap:4px;color:var(--brand-dark);font-size:11px}.s026-approval-result-cell,.s026-approval-action-cell{position:sticky;z-index:2;background:#fff}.s026-approval-result-cell{right:0;min-width:92px}.s026-approval-result-cell.has-actions{right:112px}.s026-approval-action-cell{right:0;min-width:112px}.s026-approval-detail-table th.s026-approval-result-cell,.s026-approval-detail-table th.s026-approval-action-cell{z-index:3;background:#f4f7f8}.s026-approval-detail-table tr:hover td.s026-approval-result-cell,.s026-approval-detail-table tr:hover td.s026-approval-action-cell{background:#fbfdfd}.s026-plan-package-status-cell,.s026-plan-package-dispatch-cell,.s026-plan-package-action-cell,.s026-plan-duration-cell,.s026-plan-threshold-cell,.s026-plan-operation-cell{position:sticky;z-index:2;background:#fff}.s026-plan-package-status-cell{right:282px;min-width:104px}.s026-plan-package-dispatch-cell{right:178px;min-width:104px}.s026-plan-package-action-cell{right:0;min-width:178px}.s026-plan-duration-cell{right:260px;min-width:235px}.s026-plan-threshold-cell{right:156px;min-width:104px}.s026-plan-operation-cell{right:0;min-width:156px}.s026-plan-package-table th.s026-plan-package-status-cell,.s026-plan-package-table th.s026-plan-package-dispatch-cell,.s026-plan-package-table th.s026-plan-package-action-cell,.s026-plan-control-table th.s026-plan-duration-cell,.s026-plan-control-table th.s026-plan-threshold-cell,.s026-plan-control-table th.s026-plan-operation-cell{z-index:3;background:#f4f7f8}.s026-plan-package-status-cell,.s026-plan-duration-cell{box-shadow:-8px 0 12px -12px rgba(34,61,69,.55)}.s026-plan-package-table tr:hover td.s026-plan-package-status-cell,.s026-plan-package-table tr:hover td.s026-plan-package-dispatch-cell,.s026-plan-package-table tr:hover td.s026-plan-package-action-cell,.s026-plan-control-table tr:hover td.s026-plan-duration-cell,.s026-plan-control-table tr:hover td.s026-plan-threshold-cell,.s026-plan-control-table tr:hover td.s026-plan-operation-cell{background:#fbfdfd}.s026-edge-zone-tabs{display:flex;gap:6px;overflow-x:auto;margin:0 0 12px;padding:2px 0 9px;border-bottom:1px solid var(--line);scrollbar-width:none}.s026-edge-prop-selected{box-sizing:border-box;display:flex;align-items:center;min-height:36px;padding:4px 8px;border:1px solid #dce5e8;border-radius:7px;background:#fff}.s026-edge-prop-selected[hidden],.s026-edge-prop-search[hidden]{display:none}.s026-edge-prop-chip{display:inline-flex;align-items:center;gap:7px;max-width:100%;padding:3px 7px;border:1px solid #b8dfe2;border-radius:4px;background:#eaf8f8;color:var(--brand-dark);font-size:12px}.s026-edge-prop-chip>span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.s026-edge-prop-chip button{flex:none;display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;padding:0;border:0;border-radius:3px;background:transparent;color:#60858c;font-size:16px;cursor:pointer}.s026-edge-prop-chip button:hover{background:#cfecee;color:var(--brand-dark)}.s026-edge-prop-chip button:focus-visible{outline:2px solid var(--brand)}.s026-edge-prop-picker{position:relative;margin-bottom:12px}.s026-edge-prop-options{position:absolute;top:calc(100% + 4px);left:0;right:0;z-index:10;max-height:180px;overflow:auto;padding:4px;border:1px solid #dce5e8;border-radius:7px;background:#fff;box-shadow:0 6px 18px #163c4520}.s026-edge-prop-options[hidden]{display:none}.s026-edge-prop-option{display:block;width:100%;padding:9px 10px;border:0;border-radius:4px;background:#fff;color:#29444c;text-align:left;font-size:12px;cursor:pointer}.s026-edge-prop-option:hover,.s026-edge-prop-option:focus{background:#eaf8f8;outline:none}.s026-edge-prop-no-match{padding:9px 10px;color:#84949a;font-size:12px}.s026-edge-prop-search{display:block;box-sizing:border-box;width:100%;min-width:0;height:36px;margin:0;padding:0 11px;border:1px solid #dce5e8;border-radius:7px;background:#fff;color:#29444c;font:inherit;font-size:12px}.s026-edge-prop-search:focus{outline:2px solid #9ed2d5;outline-offset:1px;border-color:var(--brand)}.s026-edge-zone-tab{flex:none;padding:7px 12px;border:1px solid transparent;border-radius:999px;background:transparent;color:#6b7e85;font-size:11px}.s026-edge-zone-tab.active{border-color:#9ed2d5;background:#eaf8f8;color:var(--brand-dark);font-weight:700}.s026-edge-package.completed{background:#f7f9f9;color:#879399}.s026-edge-identity-line{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.s026-edge-zone{padding:2px 7px;border-radius:999px;background:#eef5f6;color:#6b7e85;font-size:9.5px}.s026-edge-summary-meta{display:flex;align-items:center;gap:8px;margin-top:7px;color:#7a8c92;font-size:10px}.s026-edge-progress{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px;margin:0 0 14px}.s026-edge-progress div{padding:9px 4px;border:1px solid #e4ebed;border-radius:7px;background:#f8fafa;text-align:center}.s026-edge-progress span{display:block;color:#84949a;font-size:9px}.s026-edge-progress b{display:block;margin-top:5px;color:#29444c;font-size:16px}.s026-instance{grid-template-columns:24px minmax(0,1fr) auto;gap:9px;padding:12px;border-radius:8px}.s026-instance b{margin-top:3px;color:#243d45;font-size:12px;line-height:1.45}.s026-instance-id{display:flex!important;align-items:center;gap:6px;margin-bottom:6px!important}.s026-instance-copy p{margin:7px 0;font-size:10.5px;line-height:1.55}.s026-instance-meta{padding-top:7px;border-top:1px solid #edf1f2}.s026-instance-side{display:flex;min-width:54px;align-items:flex-end;flex-direction:column;gap:6px;text-align:right}.s026-instance-side>span:not(.s026-status){margin:0;color:#6d8087;font-size:9.5px}.s026-instance-side .s026-instance-count{color:var(--brand-dark)!important;font:700 12px 'SF Mono',Menlo,monospace!important}.s026-executed-data{margin-top:14px;padding-top:14px;border-top:1px solid var(--line)}.s026-executed-data h4{margin:0 0 9px;font-size:12px}.s026-executed-record{display:grid;grid-template-columns:1fr auto;gap:5px 12px;padding:10px;border:1px solid #e4ebed;border-radius:7px;background:#f8fafa}.s026-executed-copy{display:flex;min-width:0;flex-direction:column;gap:4px}.s026-executed-record b{font-size:11px}.s026-executed-record span{color:#7b8e94;font-size:9.5px}
.s026-version-meta-row{grid-template-columns:repeat(3,minmax(0,1fr))}.s026-plan-duration-cell{right:314px;min-width:124px;width:124px}.s026-plan-threshold-cell{right:104px;min-width:110px;width:110px}.s026-plan-operation-cell{min-width:104px;width:104px}.s026-plan-collected-cell{position:sticky;right:214px;z-index:2;background:#fff;min-width:100px;width:100px}.s026-plan-control-table th.s026-plan-collected-cell{z-index:3;background:#f4f7f8}.s026-plan-control-table tr:hover td.s026-plan-collected-cell{background:#fbfdfd}.s026-info-icon{display:inline-block;color:#78929c;cursor:help;font-size:12px;font-weight:400}.s026-info-icon:focus{outline:2px solid var(--brand);outline-offset:2px}.s026-plan-progress{display:flex;flex-direction:column;gap:5px;width:96px;min-width:96px}.s026-plan-progress b{font-size:12px;white-space:nowrap}.s026-plan-progress small{font-size:10px;color:#71868f;white-space:nowrap}.s026-plan-progress .s026-progress-track{width:96px}.s026-plan-progress.is-over small{color:#c47b24}
.s026-field input:disabled,.s026-field select:disabled{border-color:#e3e9eb;background:#f2f5f6;color:#9aa7ab}.s026-base-form{display:grid;grid-template-columns:minmax(220px,2fr) minmax(150px,1fr) minmax(150px,1fr) auto;gap:12px;align-items:end}.s026-base-form .s026-field{min-width:0}.s026-base-hint{margin:10px 0 0;color:var(--muted);font-size:11px}.s026-base-hint.warn{color:#a86600}.s026-drag.disabled{cursor:default;color:#c0c9cc}.s026-config-nav button:disabled{background:#f4f6f7;color:#aab5b8}.s026-edge-progress{grid-template-columns:repeat(6,minmax(0,1fr))}.s026-edge-progress button{padding:9px 4px;border:1px solid #e4ebed;border-radius:7px;background:#f8fafa;text-align:center}.s026-edge-progress button.active{border-color:#79c0c6;background:#eaf8f8;box-shadow:0 0 0 1px rgba(20,157,170,.08)}
.s026-toolbar>span{color:var(--muted);font-size:12px}
@media(max-width:1050px){.s026-flow{grid-template-columns:repeat(3,1fr)}.s026-kpis,.s026-approval-summary{grid-template-columns:repeat(2,1fr)}.s026-package-grid{grid-template-columns:repeat(2,1fr)}.s026-edge-layout{grid-template-columns:1fr}.s026-project-shell{grid-template-columns:1fr}.s026-project-list{display:flex;overflow:auto}.s026-project-card{flex:0 0 220px}.s026-filter-panel .s026-field,.s026-filter-panel .s026-field.grow{grid-column:span 4}.s026-filter-actions{grid-column:span 4;justify-content:flex-start}.s026-filter-actions .s026-btn{width:auto}}
@media(max-width:640px){.s026-head{flex-direction:column}.s026-head-actions{width:100%;align-items:flex-start;flex-wrap:wrap}.s026-head-title-row{gap:12px}.s026-demo-tools{right:12px;bottom:12px;max-width:calc(100vw - 24px);flex-wrap:wrap;justify-content:flex-end}.s026-flow,.s026-kpis,.s026-package-grid,.s026-form-grid,.s026-lifecycle,.s026-approval-summary,.s026-base-form{grid-template-columns:1fr}.s026-edge-progress{grid-template-columns:repeat(3,minmax(0,1fr))}.s026-section-buttons{width:100%;overflow:auto}.s026-section-button{flex:none}.s026-list-toolbar,.s026-result-panel{padding:14px}.s026-filter-panel{grid-template-columns:1fr;padding:14px}.s026-filter-panel .s026-field,.s026-filter-panel .s026-field.grow,.s026-filter-actions,.s026-filter-actions.s026-query-actions{grid-column:1}.s026-table-heading,.s026-section-title{align-items:flex-start;flex-direction:column;gap:6px}.s026-inline-edit{flex-direction:column}.s026-drawer{width:100%}.s026-version-grid{grid-template-columns:1fr}.s026-version-field.wide{grid-column:1}}
@media(max-width:900px){.s026-config-layout{grid-template-columns:1fr}.s026-config-nav{flex-direction:row;overflow:auto}.s026-config-nav button{width:auto;min-width:145px}}
.s026-subpane[data-instruction-pane="library"] .s026-query-actions{grid-column:-3/-1}
.s026-package-table-actions{display:flex;justify-content:flex-end;gap:8px;margin-top:-4px}.s026-package-table-actions .s026-btn{padding:5px 10px;font-size:12px;min-height:30px}
.s026-instruction-summary{display:flex;align-items:center;flex-wrap:wrap;gap:10px;padding:0 0 16px;color:#6d8087;font-size:12px}.s026-instruction-summary b{color:#243d45;font-size:15px}.s026-list-mode{padding:7px 30px 7px 10px;border:1px solid var(--line);border-radius:6px;background:#fff;color:var(--brand-dark);font:inherit}.s026-instance-state{display:flex;align-items:center;gap:7px;white-space:nowrap}.s026-instance-state .s026-instance-count{margin:0}.s026-instance-copy{grid-column:2/-1}.s026-instance-side{grid-column:3;grid-row:1}.s026-instance-id{padding-right:110px;min-height:24px}
@media(max-width:640px){.s026-subpane[data-instruction-pane="library"] .s026-query-actions{grid-column:1}}
.s026-table td.s026-description-cell{min-width:290px;max-width:390px;white-space:normal;line-height:1.7}.s026-btn[hidden]{display:none}
.s026-field[hidden]{display:none}.s026-reject-note{margin-top:14px}.s026-reject-note .s026-small{text-align:right}
.s026-reject-reasons{margin:0;padding:0;border:0}.s026-reject-reasons legend{margin-bottom:10px;color:#687a80;font-size:12px}.s026-reject-choices{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 16px}.s026-reject-choice{display:flex;align-items:flex-start;gap:7px;color:#405960;font-size:12px;line-height:1.6;cursor:pointer}.s026-reject-choice input{flex:none;margin-top:3px;accent-color:var(--brand)}.s026-reject-error{margin:8px 0 0;color:var(--red);font-size:12px}.s026-reject-error[hidden]{display:none}
.s026-approval-detail-table th:nth-child(11),.s026-approval-detail-table td:nth-child(11){width:180px;min-width:180px;max-width:180px;white-space:normal;overflow-wrap:anywhere;line-height:1.6}
.s026-package-list-table td:not(:nth-child(5)){white-space:nowrap}.s026-package-list-table td:nth-child(5){min-width:240px;line-height:1.7}
.s026-instance-details summary{display:block;position:relative;cursor:pointer;list-style:none;padding-inline-end:18px}
.s026-instance-details summary::-webkit-details-marker{display:none}
.s026-instance-details summary::after{content:"";position:absolute;inset-inline-end:2px;top:10px;width:7px;height:7px;border-right:2px solid #637d89;border-bottom:2px solid #637d89;transform:rotate(45deg)}
.s026-instance-details[open] summary::after{transform:rotate(225deg)}
.s026-instance-details summary:focus-visible{outline:2px solid #087c8e;outline-offset:3px;border-radius:4px}
.s026-edge-network-toast{position:absolute;z-index:20;bottom:72px;left:50%;transform:translateX(-50%);width:max-content;max-width:calc(100% - 32px);padding:10px 16px;border-radius:8px;background:#223943;color:#fff;font-size:13px;text-align:center;pointer-events:none;box-shadow:0 4px 16px #16343f33}
.s026-edge-network-toast[hidden]{display:none}
.s026-instance-references{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:6px 0;font-size:12px}
.s026-instance-references img{width:64px;height:48px;object-fit:cover;border-radius:4px}
.s026-instance-copy{grid-row:1}.s026-instance-copy>b{padding-right:65px}
.s026-base-form{grid-template-columns:2fr 1fr 1fr}
.s026-field input[aria-invalid="true"]{border-color:#cf5549}
.s026-connection-icons{display:flex;align-items:center;gap:5px;margin-right:auto}
.s026-connection-icon{display:inline-flex;align-items:center;justify-content:center;width:27px;height:30px;border:0;border-radius:5px;background:transparent;color:#b0bbc0;cursor:pointer}
.s026-connection-icon.connected{color:#119daa}
.s026-connection-icon:hover{background:#edf6f7}
.s026-connection-warning{padding:8px 12px;color:#9b641c;background:#fff4db;border-bottom:1px solid #f0dfb9;font-size:11px;line-height:1.5}
.s026-connection-warning[hidden]{display:none}
.s026-connection-detail p{display:flex;justify-content:space-between;align-items:center;gap:16px;margin:0 0 16px}.s026-connection-detail small{color:#84949b}
.s026-edge-network{margin-left:auto;padding:5px 8px;border:1px solid #aad7d4;border-radius:6px;background:#e8f5f4;color:#17685f;font:inherit;font-size:12px;cursor:pointer;white-space:nowrap}
.s026-edge-network[aria-pressed=false]{border-color:#e2ccbc;background:#fff2e6;color:#885028}
.s026-edge-network[hidden]{display:none}
.s026-phone-top{gap:8px}.s026-phone-top>b{white-space:nowrap}.s026-phone-top>span{margin-left:auto;white-space:nowrap}
.s026-edge-progress{grid-template-columns:repeat(5,minmax(0,1fr));gap:5px;margin-bottom:10px}
.s026-edge-progress button{padding:6px 3px;min-height:48px}.s026-edge-progress button b{margin-top:2px;font-size:15px}.s026-edge-progress button span{font-size:10px}
.s026-edge-progress button:disabled{cursor:default;opacity:.7}
.s026-instance.current{padding:15px;border:2px solid #149daa;background:#f1fbfb;box-shadow:0 4px 18px rgba(20,157,170,.12);margin:5px 0;gap:12px}
.s026-instance.current .s026-instance-copy,.s026-instance.current .s026-instance-side,.s026-instance.current .s026-instance-index{grid-row:2}
.s026-instance.current .s026-instance-copy p{font-size:12px;line-height:1.8}
.s026-collecting-banner{grid-column:1/-1;grid-row:1;display:flex;align-items:center;justify-content:space-between;margin:-15px -15px 2px;padding:9px 14px;background:#149daa;border-radius:5px 5px 0 0;color:#fff}
.s026-collecting-banner b{display:flex;align-items:center;gap:7px;margin:0;color:#fff;font-size:13px}.s026-collecting-banner i{width:6px;height:6px;background:#fff;border-radius:50%}
.s026-collecting-banner .s026-btn{min-height:26px;padding:3px 10px;color:#fff;background:transparent;border-color:rgba(255,255,255,.6)}
.s026-collection-progress{grid-column:2/-1;padding:10px 0 0}.s026-collection-progress-label{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:7px}
.s026-collection-progress-label b{font-size:14px;color:#087d88}.s026-collection-progress-label span{font-size:11px;margin:0}
.s026-collection-track{height:8px;background:#dcebee;border-radius:999px;overflow:hidden}.s026-collection-track i{display:block;height:100%;background:#149daa;border-radius:999px;transition:width .2s}
.s026-instance-actions small{font-size:10px;color:#799096}.s026-instance-actions small+.s026-btn{margin-left:auto}
.s026-executed-record+.s026-executed-record{margin-top:6px}
@media(max-width:640px){.s026-base-form{grid-template-columns:1fr}.s026-phone-top{padding:12px 10px}.s026-phone-top>b{font-size:13px}.s026-connection-icons{gap:2px}.s026-connection-icon{width:23px}}

.s026-instance{display:block}
.s026-instance-heading{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px 10px;margin-bottom:8px}
.s026-instance-heading .s026-instance-id{padding:0;min-height:20px;margin:0!important;gap:6px}
.s026-instance-heading .s026-instance-index{width:18px;height:18px;flex:none;font-size:9px;font-style:normal}
.s026-instance-copy>b{padding-right:0}
.s026-instance-actions{margin-top:12px}
.s026-instance.current .s026-collecting-banner{margin-bottom:12px}
.s026-app-connection-mask{align-items:flex-start;padding:72px 16px 16px;box-sizing:border-box}
.s026-app-connection-dialog{border-radius:18px;padding:18px;box-sizing:border-box;max-height:calc(100vh - 180px);overflow:auto;box-shadow:0 12px 36px rgba(16,38,44,.22)}
.s026-app-connection-dialog .s026-phone-modal-head{margin-bottom:8px}
.s026-app-connection-dialog .s026-phone-modal-body{gap:14px}
.s026-app-connection-symbol{display:flex;align-items:center;justify-content:center;width:52px;height:52px;margin:0 auto;border-radius:50%;background:#f0f4f5;color:#a9b6bc}
.s026-app-connection-symbol.connected{background:#e6f6f6;color:#149daa}
.s026-app-connection-symbol svg{width:28px;height:28px}
.s026-app-connection-dialog .s026-connection-detail{padding:12px;border-radius:10px;background:#f7f9fa;font-size:12px}
.s026-app-connection-dialog .s026-connection-detail p{margin:0;gap:10px}.s026-app-connection-dialog .s026-connection-detail p+p{margin-top:14px}
.s026-app-connection-note{text-align:center;font-size:10px;color:#84949b}
.s026-app-connection-dialog .s026-phone-modal-foot .s026-btn{border-radius:9px;min-height:42px}
.s026-management-tabs{display:flex;gap:28px;margin:0 0 18px;border-bottom:1px solid var(--line)}.s026-management-tab{display:block;padding:10px 2px 12px;border-bottom:2px solid transparent;color:#6b7e85;text-decoration:none;font-size:14px}.s026-management-tab:hover{color:var(--brand)}.s026-management-tab.active{border-bottom-color:var(--brand);color:var(--brand-dark);font-weight:650}
.s026-edge-packages[hidden]{display:none}
.s026-management-subtabs{gap:20px;margin-top:-8px;margin-bottom:16px}
.s026-management-subtabs .s026-management-tab{font-size:13px;padding:8px 2px}
.s026 [data-agent-hidden][hidden],.s026 [data-pane="plan-strategies"] [hidden],.s026 [data-pane="plan-suppliers"] [hidden]{display:none}
.s026[data-page-mode="agent-catalog"] .s026-demo-tools{display:none}

.s026 [data-pane="edge-package-detail"] .s026-phone-screen{display:flex;flex-direction:column;height:min(740px,80dvh);min-height:0}
.s026 [data-pane="edge-package-detail"] .s026-phone-body{flex:1;min-height:0;overflow:auto;background:#f2f6f7}
.s026-edge-work-footer:not(:empty){padding:10px 12px;border-top:1px solid var(--line);background:#fff}
.s026-edge-work-footer .s026-edge-submit{margin:0;width:100%}
.s026-edge-progress{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}
.s026-edge-progress button{min-width:0;border-radius:20px;padding:4px 8px;display:inline-flex;align-items:center;gap:4px}
.s026-edge-progress button b{font-size:inherit;margin:0}
.s026-instance-heading h3{margin:3px 0;font-size:14px}
.s026[data-page-mode="edge-package-detail"] .s026-instance{background:white}
.s026-capture-package{color:var(--brand-dark);margin:2px 0 12px;font-size:15px}
.s026-capture-card{padding:12px;background:white;border-radius:10px;margin-bottom:10px;border:1px solid var(--line)}
.s026-capture-card h4{margin:0 0 7px}.s026-capture-card p,.s026-capture-card dl{margin:0}
.s026-capture-card dl div{display:grid;grid-template-columns:99px 1fr;gap:8px;margin:6px 0}
.s026-capture-card dt{color:#59707b}.s026-capture-card dd{margin:0;overflow-wrap:anywhere}
.s026-capture-card .s026-btn{margin-left:8px}.s026-capture-count{font-size:22px;color:var(--brand-dark)}
</style>

<div class="s026" id="s026App" data-page-mode="__S026_PAGE_MODE__">
  <header class="s026-head">
    <div class="s026-head-copy"><div class="s026-head-title-row">__S026_HEADER_LEAD__<h1>__S026_PAGE_TITLE__</h1><span id="s026DetailStatus"></span></div><p>__S026_PAGE_DESCRIPTION__</p></div>
    <div class="s026-head-actions">__S026_HEADER_ACTIONS__</div>
  </header>
  __S026_MANAGEMENT_TABS__
  __S026_AGENT_CATALOG__
  <div class="s026-demo-tools"><span class="s026-mock-badge">本地 Mock 数据</span><button class="s026-btn" type="button" onclick="s026Reset()">重置演示数据</button></div>

  <section class="s026-view-pane active" data-pane="instructions">
    <div class="s026-subpane" data-instruction-pane="approvals">
      <div class="s026-list-surface">
        <div class="s026-filter s026-filter-panel"><div class="s026-field grow"><label>指令表 ID</label><input id="s026ApprovalBatchQuery" placeholder="输入指令表 ID"></div><div class="s026-field"><label>审批结果</label><select id="s026ApprovalResult"><option value="">全部审批结果</option><option>待生成</option><option>全部合格</option><option>部分合格</option><option>全部不合格</option></select></div><div class="s026-field"><label>状态</label><select id="s026ApprovalStatus"><option value="">全部状态</option><option>待审批</option><option>审批中</option><option>审批完成</option></select></div><div class="s026-filter-actions s026-query-actions"><button class="s026-btn primary" onclick="s026QueryApprovals()">查询</button><button class="s026-btn" onclick="s026ResetApprovalFilter()">重置</button></div></div>
               <div class="s026-result-panel"><div class="s026-table-wrap"><table class="s026-table s026-fixed-actions" style="min-width:1740px"><thead><tr><th>指令表 ID</th><th>指令版本总数</th><th>不合格数</th><th>审批结果</th><th>状态</th><th>审核人</th><th>审核时间</th><th>发布人</th><th>操作时间</th><th>上传人</th><th>上传时间</th><th>操作</th></tr></thead><tbody id="s026ApprovalRows"></tbody></table></div></div>
      </div>
    </div>
    <div class="s026-subpane" data-instruction-pane="library">
      <div class="s026-list-surface">
        <div class="s026-filter s026-filter-panel"><div class="s026-field grow"><label>指令 ID</label><input id="s026LibraryIdQuery" placeholder="输入指令 ID"></div><div class="s026-field grow"><label>指令名称</label><input id="s026LibraryNameQuery" placeholder="输入指令名称"></div><div class="s026-field"><label>指令迭代</label><input id="s026LibraryIteration" placeholder="输入指令迭代"></div><div class="s026-field"><label>场景</label><select id="s026LibraryScene"><option value="">全部场景</option><option>家庭</option><option>办公</option></select></div><div class="s026-field"><label>工作区</label><select id="s026LibraryZone"><option value="">全部工作区</option><option>厨房</option><option>客厅</option><option>书房</option></select></div><div class="s026-field"><label>状态</label><select id="s026LibraryStatus"><option value="">全部状态</option><option>启用</option><option>停用</option></select></div><div class="s026-filter-actions s026-query-actions"><button class="s026-btn primary" onclick="s026QueryLibrary()">查询</button><button class="s026-btn" onclick="s026ResetLibraryFilter()">重置</button></div></div>
        <div class="s026-result-panel"><div class="s026-table-wrap"><table class="s026-table s026-fixed-actions" style="min-width:1060px"><thead><tr><th>指令 ID</th><th>指令名称</th><th>指令迭代</th><th>场景</th><th>工作区</th><th>版本数</th><th>启用数</th><th>状态</th><th>操作</th></tr></thead><tbody id="s026LibraryRows"></tbody></table></div></div>
      </div>
    </div>
  </section>

  <section class="s026-view-pane" data-pane="approval-detail">
    <div id="s026ApprovalDetail"></div>
  </section>

    <section class="s026-view-pane" data-pane="plan-list">
    <div class="s026-list-surface">
      <div class="s026-filter s026-filter-panel"><div class="s026-field grow"><label>采集方案 ID</label><input id="s026PlanIdQuery" placeholder="输入采集方案 ID"></div><div class="s026-field grow"><label>采集方案名称</label><input id="s026PlanNameQuery" placeholder="输入采集方案名称"></div><div class="s026-field"><label>采集方案类型</label><select id="s026PlanType"><option value="">全部类型</option><option value="指令包采集">标准化指令包模式</option><option>__S026_AGENT_MODE__</option></select></div><div class="s026-field"><label>场景</label><select id="s026PlanScene"><option value="">全部场景</option><option>家庭</option><option>办公</option></select></div><div class="s026-field"><label>状态</label><select id="s026PlanStatusFilter"><option value="">全部状态</option><option>待发布</option><option>上线</option><option>暂停</option><option>下线</option></select></div><div class="s026-filter-actions s026-query-actions"><button class="s026-btn primary" onclick="s026QueryPlanList()">查询</button><button class="s026-btn" onclick="s026ResetPlanFilter()">重置</button></div></div>
      <div class="s026-result-panel"><div class="s026-table-wrap"><table class="s026-table s026-fixed-actions" style="min-width:1250px"><thead><tr><th>采集方案 ID</th><th>采集方案名称</th><th>采集方案类型</th><th>场景</th><th>状态</th><th>创建人及创建时间</th><th>操作</th></tr></thead><tbody id="s026PlanRows"></tbody></table></div></div>
    </div>
  </section>

  <section class="s026-view-pane" data-pane="supplier-plan-list">
    <div class="s026-list-surface">
      <div class="s026-filter s026-filter-panel"><div class="s026-field grow"><label>采集方案 ID</label><input id="s026SupplierPlanIdQuery" placeholder="输入采集方案 ID"></div><div class="s026-field grow"><label>采集方案名称</label><input id="s026SupplierPlanNameQuery" placeholder="输入采集方案名称"></div><div class="s026-field"><label>状态</label><select id="s026SupplierPlanStatus"><option value="">全部状态</option><option>上线</option><option>暂停</option><option>下线</option></select></div><div class="s026-filter-actions s026-query-actions"><button class="s026-btn primary" onclick="s026QuerySupplierPlans()">查询</button><button class="s026-btn" onclick="s026ResetSupplierPlanFilters()">重置</button></div></div>
      <div class="s026-result-panel"><div class="s026-table-wrap"><table class="s026-table s026-fixed-actions" style="min-width:900px"><thead><tr><th>采集方案 ID</th><th>采集方案名称</th><th>采集方案类型</th><th>场景</th><th>状态</th><th>操作</th></tr></thead><tbody id="s026SupplierPlanRows"></tbody></table></div></div>
    </div>
  </section>

  <section class="s026-view-pane" data-pane="supplier-plan-detail">
    <main class="s026-project-main"><div id="s026SupplierPlanPackages"></div></main>
  </section>

  <section class="s026-view-pane" data-pane="package-list">
    <div class="s026-list-surface">
      <div class="s026-filter s026-filter-panel"><div class="s026-field grow"><label>指令包 ID</label><input id="s026GlobalPackageIdQuery" placeholder="输入指令包 ID"></div><div class="s026-field grow"><label>指令包名称</label><input id="s026GlobalPackageNameQuery" placeholder="输入指令包名称"></div><div class="s026-field"><label>场景</label><select id="s026GlobalPackageScene"><option value="">全部场景</option><option>家庭</option><option>办公</option></select></div><div class="s026-field"><label>工作区</label><select id="s026GlobalPackageZone"><option value="">全部工作区</option><option>厨房</option><option>客厅</option><option>书房</option><option>办公区</option></select></div><div class="s026-field"><label>状态</label><select id="s026GlobalPackageStatus"><option value="">全部状态</option><option>待发布</option><option>上线</option><option>下线</option></select></div><div class="s026-filter-actions s026-query-actions"><button class="s026-btn primary" onclick="s026QueryPackageManagement()">查询</button><button class="s026-btn" onclick="s026ResetGlobalPackageFilters()">重置</button></div></div>
      <div class="s026-result-panel"><div class="s026-table-wrap"><table class="s026-table s026-fixed-actions s026-package-list-table" style="min-width:1100px"><thead><tr><th>指令包 ID</th><th>指令包名称</th><th>场景</th><th>工作区</th><th>道具</th><th>指令包状态</th><th>指令总数</th><th>操作</th></tr></thead><tbody id="s026GlobalPackageRows"></tbody></table></div></div>
    </div>
  </section>

  <section class="s026-view-pane" data-pane="package-detail">
    <main class="s026-project-main s026-detail-surface">
      <section class="s026-detail-section" id="s026PackageBase"><div class="s026-base-form"><div class="s026-field"><label>指令包名称</label><input id="s026PackageBaseName" oninput="s026AutoSavePackageBase()" maxlength="100" placeholder="必填，1 至 100 字符"></div><div class="s026-field"><label>场景</label><select id="s026PackageBaseScene" onchange="s026AutoSavePackageBase()"><option value="">请选择场景</option><option>家庭</option><option>办公</option></select></div><div class="s026-field"><label>工作区</label><select id="s026PackageBaseZone" onchange="s026AutoSavePackageBase()"><option value="">请选择工作区</option><option>厨房</option><option>客厅</option><option>书房</option><option>办公区</option></select></div></div></section>
      <div class="s026-filter"><div class="s026-field grow"><label>指令 ID</label><input id="s026PackageDetailIdQuery" placeholder="输入指令 ID"></div><div class="s026-field grow"><label>指令名称</label><input id="s026PackageDetailInstructionNameQuery" placeholder="输入指令名称"></div><div class="s026-field"><label>指令迭代</label><input id="s026PackageDetailIteration" placeholder="输入指令迭代"></div><div class="s026-field"><label>指令版本号</label><input id="s026PackageDetailVersionQuery" placeholder="如 V2"></div><div class="s026-field"><label>指令难度</label><select id="s026PackageDetailDifficulty"><option value="">全部难度</option><option value="1">1</option><option value="2">2</option><option value="3">3</option><option value="4">4</option><option value="5">5</option></select></div><div class="s026-field grow"><label>道具</label><input id="s026PackageDetailPropsQuery" placeholder="输入道具关键词"></div><button class="s026-btn primary" onclick="s026QueryPackageDetail()">查询</button><button class="s026-btn" onclick="s026ResetPackageDetailFilters()">重置</button></div>
      <div class="s026-package-table-actions"><button class="s026-btn" id="s026PackageReorderButton" type="button" onclick="s026TogglePackageReorder()">调整顺序</button><button class="s026-btn primary" id="s026PackageImportButton" type="button" onclick="s026OpenPackageImport()">导入指令</button></div>
      <div class="s026-table-wrap"><table class="s026-table s026-fixed-actions" style="min-width:1460px"><thead><tr><th>序号</th><th>指令 ID</th><th>指令名称</th><th>指令迭代</th><th>指令版本号</th><th>指令描述</th><th>指令难度</th><th>镜像</th><th>道具</th><th id="s026PackageVersionStatusHeader" hidden>状态</th><th>操作</th></tr></thead><tbody id="s026PackageDetailRows"></tbody></table></div>
    </main>
  </section>

  <section class="s026-view-pane" data-pane="plan-basic">
    <div class="s026-config-layout">
      <nav class="s026-config-nav" aria-label="采集方案配置"><button class="active" type="button" onclick="s026OpenPlanBasic()">基础信息</button><button class="s026PlanLockedNav" data-agent-hidden type="button" onclick="s026OpenPlanPackages()">指令包配置</button><button class="s026PlanLockedNav" type="button" onclick="s026OpenPlanStrategies()">策略配置</button><button class="s026PlanLockedNav" type="button" onclick="s026OpenPlanSuppliers()">供应商配置</button></nav>
      <main class="s026-project-main s026-project-detail"><div class="s026-config-content-head"><div><h2>基础信息</h2><p id="s026PlanBaseHelp">完成后可继续配置指令包、策略和供应商</p></div></div><div class="s026-base-form"><div class="s026-field"><label for="s026PlanBaseName">采集方案名称</label><input id="s026PlanBaseName" oninput="s026AutoSavePlanBase()" maxlength="100" placeholder="必填，1 至 100 字符，全平台唯一"></div><div class="s026-field"><label for="s026PlanBaseType">采集方案类型</label><select id="s026PlanBaseType" onchange="s026AutoSavePlanBase()"><option value="指令包采集">标准化指令包模式</option><option>__S026_AGENT_MODE__</option></select></div><div class="s026-field"><label for="s026PlanBaseScene">场景</label><select id="s026PlanBaseScene" onchange="s026AutoSavePlanBase()"><option value="">请选择场景</option><option>家庭</option><option>办公</option></select></div></div><button id="s026SaveAgentBase" class="s026-btn primary" type="button" data-agent-hidden hidden onclick="s026SaveAgentBase(this)">保存基础信息</button></main>
    </div>
  </section>

  <section class="s026-view-pane" data-pane="plan-detail">
    <div class="s026-config-layout">
      <nav class="s026-config-nav" aria-label="采集方案配置"><button type="button" onclick="s026OpenPlanBasic()">基础信息</button><button class="active s026PlanLockedNav" data-agent-hidden type="button" onclick="s026OpenPlanPackages()">指令包配置</button><button class="s026PlanLockedNav" type="button" onclick="s026OpenPlanStrategies()">策略配置</button><button class="s026PlanLockedNav" type="button" onclick="s026OpenPlanSuppliers()">供应商配置</button></nav>
      <main class="s026-project-main s026-project-detail"><div class="s026-config-content-head"><div class="s026-config-title-row"><h2 id="s026PlanConfigListTitle">指令包配置</h2><select class="s026-list-mode" id="s026PlanListToggle" aria-label="列表类型" onchange="s026TogglePlanListMode(this.value)"><option value="packages">指令包列表</option><option value="instructions">指令列表</option></select></div><button class="s026-btn primary" id="s026PlanPackageImportButton" onclick="s026OpenPlanPackageImport()">导入指令包</button></div><div id="s026PlanPackageView"><div class="s026-filter"><div class="s026-field"><label>工作区</label><select id="s026PlanPackageZone"><option value="">全部工作区</option><option>厨房</option><option>客厅</option><option>书房</option><option>办公区</option></select></div><div class="s026-field grow"><label>指令包 ID</label><input id="s026PlanPackageIdQuery" placeholder="输入指令包 ID"></div><div class="s026-field grow"><label>指令包名称</label><input id="s026PlanPackageNameQuery" placeholder="输入指令包名称"></div><div class="s026-field"><label>状态</label><select id="s026PlanPackageStatus"><option value="">全部状态</option><option>上线</option><option>暂停</option><option>下线</option></select></div><button class="s026-btn primary" onclick="s026QueryPlanPackages()">查询</button><button class="s026-btn" onclick="s026ResetPlanPackageFilters()">重置</button></div><div id="s026PlanPackageTable"></div></div><div id="s026PlanInstructionView" hidden><div class="s026-filter"><div class="s026-field grow"><label>指令 ID</label><input id="s026PlanInstructionIdQuery" placeholder="输入指令 ID"></div><div class="s026-field grow"><label>指令名称</label><input id="s026PlanInstructionNameQuery" placeholder="输入指令名称"></div><div class="s026-field"><label>指令迭代</label><input id="s026PlanInstructionIteration" placeholder="输入指令迭代关键词"></div><div class="s026-field"><label>指令版本号</label><input id="s026PlanInstructionVersionQuery" placeholder="如 V2"></div><div class="s026-field"><label>难度</label><select id="s026PlanInstructionDifficulty"><option value="">全部难度</option><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select></div><div class="s026-field grow"><label>道具</label><input id="s026PlanInstructionPropsQuery" placeholder="输入道具关键词"></div><div class="s026-field"><label>状态</label><select id="s026PlanInstructionStatus"><option value="">全部状态</option><option>上线</option><option>暂停</option><option>下线</option></select></div><button class="s026-btn primary" onclick="s026QueryPlanInstructions()">查询</button><button class="s026-btn" onclick="s026ResetPlanInstructionFilters()">重置</button></div><div id="s026PlanInstructionTable"></div></div></main>
    </div>
  </section>

  <section class="s026-view-pane" data-pane="plan-strategies">
    <div class="s026-config-layout">
      <nav class="s026-config-nav" aria-label="采集方案配置"><button type="button" onclick="s026OpenPlanBasic()">基础信息</button><button class="s026PlanLockedNav" data-agent-hidden type="button" onclick="s026OpenPlanPackages()">指令包配置</button><button class="active s026PlanLockedNav" type="button" onclick="s026OpenPlanStrategies()">策略配置</button><button class="s026PlanLockedNav" type="button" onclick="s026OpenPlanSuppliers()">供应商配置</button></nav>
      <main class="s026-project-main s026-project-detail"><div class="s026-config-content-head"><h2>策略配置</h2><button class="s026-btn primary" type="button" onclick="s026OpenStrategyCreate()">新建采集策略</button></div><div id="s026StrategyTable"></div></main>
    </div>
  </section>

  <section class="s026-view-pane" data-pane="plan-suppliers">
    <div class="s026-config-layout">
      <nav class="s026-config-nav" aria-label="采集方案配置"><button type="button" onclick="s026OpenPlanBasic()">基础信息</button><button class="s026PlanLockedNav" data-agent-hidden type="button" onclick="s026OpenPlanPackages()">指令包配置</button><button class="s026PlanLockedNav" type="button" onclick="s026OpenPlanStrategies()">策略配置</button><button class="active s026PlanLockedNav" type="button" onclick="s026OpenPlanSuppliers()">供应商配置</button></nav>
      <main class="s026-project-main s026-project-detail"><div class="s026-config-content-head"><h2>供应商配置</h2><button class="s026-btn primary" type="button" onclick="s026OpenSupplierImport()">导入供应商</button></div><div class="s026-filter"><div class="s026-field grow"><label>供应商名称</label><input id="s026SupplierNameQuery" placeholder="输入供应商名称"></div><button class="s026-btn primary" onclick="s026QueryPlanSuppliers()">查询</button><button class="s026-btn" onclick="s026ResetPlanSupplierFilters()">重置</button></div><div id="s026PlanSupplierTable"></div></main>
    </div>
  </section>

  <section class="s026-view-pane" data-pane="plan-package-detail">
    <main class="s026-project-main s026-project-detail">
      <div class="s026-table-wrap"><table class="s026-table s026-plan-control-table" style="min-width:1640px"><thead><tr><th>序号</th><th>指令 ID</th><th>指令名称</th><th>指令迭代</th><th>指令版本号</th><th>指令描述</th><th>难度</th><th>镜像</th><th>道具</th><th>指令版本状态</th><th class="s026-plan-duration-cell">采集进度 <span class="s026-info-icon" tabindex="0" data-s026-tip="目标采集时长/总已采集时长" aria-label="目标采集时长/总已采集时长">ⓘ</span></th><th class="s026-plan-collected-cell">采集时长 <span class="s026-info-icon" tabindex="0" data-s026-tip="本方案内的已采集时长" aria-label="本方案内的已采集时长">ⓘ</span></th><th class="s026-plan-threshold-cell">暂停阈值 <span class="s026-info-icon" tabindex="0" data-s026-tip="总采集时长达到暂停阈值时，该指令将暂停采集" aria-label="总采集时长达到暂停阈值时，该指令将暂停采集">ⓘ</span></th><th class="s026-plan-operation-cell">操作</th></tr></thead><tbody id="s026PlanPackageDetailRows"></tbody></table></div>
    </main>
  </section>

  <section class="s026-view-pane" data-pane="edge">
    <div class="s026-phone"><div class="s026-phone-screen">
      <div class="s026-phone-top"><b>__S026_EDGE_SCREEN_TITLE__</b><button type="button" class="s026-edge-network" id="s026EdgeNetwork" aria-pressed="true" onclick="s026ToggleEdgeNetwork()">网络已连接</button></div>
      <div class="s026-phone-body">
        <div id="s026EdgeAgentProgress" role="status" hidden></div>
        <section class="s026-edge-packages" __S026_STANDARD_EDGE_VISIBILITY__>
          <div class="s026-edge-zone-tabs" id="s026EdgeZoneTabs" aria-label="工作区"></div>
          <div class="s026-edge-tools">
            <div class="s026-edge-search-control">
              <div class="s026-edge-id-search">
                <input type="text" inputmode="numeric" id="s026EdgeIdSearch" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="s026EdgePropOptions" aria-label="指令包 ID" placeholder="输入指令包 ID" autocomplete="off">
                <input type="text" id="s026EdgePropSearch" role="combobox" aria-label="搜索道具名称" aria-autocomplete="list" aria-expanded="false" aria-controls="s026EdgePropOptions" placeholder="输入道具名称" autocomplete="off" hidden>
                <div id="s026EdgePropOptions" role="listbox" aria-label="匹配道具" hidden></div>
                <button type="button" id="s026EdgeClearId" aria-label="清空指令包 ID" hidden>×</button>
              </div>
              <select id="s026EdgeSearchType" aria-label="搜索类型"><option value="id">指令包 ID</option><option value="prop">道具</option></select>
            </div>
            <a id="s026EdgePhotoButton" class="s026-btn" href="/data/edge-collection?view=generate">生成指令</a>
          </div>
          <div id="s026EdgeActivePackages" aria-label="采集中的指令包" hidden></div>
          <div id="s026EdgePackages" aria-live="polite"></div>
          <nav id="s026EdgePagination" class="s026-edge-pagination" aria-label="指令包分页" hidden></nav>

        </section>
        __S026_AGENT_EDGE__
      </div>
    </div></div>
  </section>

  <section class="s026-view-pane" data-pane="edge-package-detail">
    <div class="s026-phone"><div class="s026-phone-screen">
      <div class="s026-phone-top"><a class="s026-edge-back" id="s026EdgeDetailBack" href="/data/edge-collection?project=CP260001">←</a><div class="s026-connection-icons" id="s026EdgeConnections"></div><b id="s026EdgeScreenTitle">指令包详情</b><span>在线采集</span></div><div class="s026-connection-warning" id="s026EdgeConnectionWarning" role="status" hidden></div>
      <div class="s026-phone-body">
        <section class="s026-edge-work" id="s026EdgeWork"></section>
      </div>
      <footer id="s026EdgeWorkFooter" class="s026-edge-work-footer"></footer>
      <div class="s026-phone-modal-mask s026-app-connection-mask" id="s026EdgeConnectionMask" onclick="s026CloseConnection(event)" aria-hidden="true">
        <section class="s026-phone-modal s026-app-connection-dialog" role="dialog" aria-modal="true" aria-labelledby="s026EdgeConnectionTitle" onclick="event.stopPropagation()">
          <div class="s026-phone-modal-head"><h4 id="s026EdgeConnectionTitle">蓝牙连接</h4><button class="s026-close" id="s026EdgeConnectionClose" type="button" aria-label="关闭连接弹窗" onclick="s026CloseConnection()">×</button></div>
          <div class="s026-phone-modal-body" id="s026EdgeConnectionBody"></div>
          <div class="s026-phone-modal-foot" id="s026EdgeConnectionFoot"></div>
        </section>
      </div>
      <div class="s026-phone-modal-mask" id="s026EdgeSkipMask" onclick="s026CloseEdgeSkip(event)" aria-hidden="true"><section class="s026-phone-modal" role="dialog" aria-modal="true" aria-labelledby="s026EdgeSkipTitle" onclick="event.stopPropagation()"><div class="s026-phone-modal-head"><h4 id="s026EdgeSkipTitle">跳过当前指令</h4><button class="s026-close" type="button" aria-label="关闭" onclick="s026CloseEdgeSkip()">×</button></div><div class="s026-phone-modal-body"><div class="s026-field"><label>跳过原因</label><select id="s026SkipReason"><option>房源缺少所需道具</option><option>当前工作区不适配</option><option>设备状态异常</option><option>执行条件不安全</option><option>其他</option></select></div><div class="s026-field"><label>补充说明</label><textarea id="s026SkipNote" maxlength="100" placeholder="选填，最多 100 字"></textarea></div></div><div class="s026-phone-modal-foot"><button class="s026-btn" type="button" onclick="s026CloseEdgeSkip()">取消</button><button class="s026-btn primary" type="button" onclick="s026ConfirmSkip()">确认跳过</button></div></section></div>
    </div></div>
  </section>
</div>

<div class="s026 s026-mask" id="s026ModalMask" onclick="s026CloseModal(event)"><div class="s026-modal" id="s026Modal" onclick="event.stopPropagation()"><div class="s026-modal-head"><div class="s026-modal-heading"><h3 id="s026ModalTitle"></h3><div class="s026-modal-head-actions" id="s026ModalHeadActions"></div></div><button class="s026-close" onclick="s026CloseModal()">×</button></div><div class="s026-modal-body" id="s026ModalBody"></div><div class="s026-modal-foot" id="s026ModalFoot"></div></div></div>
<div class="s026 s026-drawer-mask" id="s026DrawerMask" onclick="s026CloseDrawer(event)" aria-hidden="true"><aside class="s026-drawer" role="dialog" aria-modal="true" aria-labelledby="s026DrawerTitle" onclick="event.stopPropagation()"><div class="s026-drawer-head"><div class="s026-drawer-heading"><h3 id="s026DrawerTitle"></h3><div class="s026-drawer-head-actions" id="s026DrawerHeadActions"></div></div><button class="s026-close" id="s026DrawerClose" aria-label="关闭抽屉" onclick="s026CloseDrawer()">×</button></div><div class="s026-drawer-body" id="s026DrawerBody"></div></aside></div>

<script>
var S026_STORAGE_KEY='quanta.s026.mock.v13';
var S026_DEFAULT=__S026_MOCK_DATA__;
var S026_PAGE_MODE='__S026_PAGE_MODE__';
var S026_INSTRUCTION_SECTION='__S026_INSTRUCTION_SECTION__';
var S026_AGENT_MODE='__S026_AGENT_MODE__';
var s026ServerPlans=__S026_SERVER_PLANS__;
var s026State=s026Load();
s026MergeAgentPlans();
var s026PageParams=new URLSearchParams(window.location.search);
var s026RequestedProject=s026PageParams.get('plan')||(['plan-detail','plan-strategies','plan-suppliers'].indexOf(S026_PAGE_MODE)>=0?s026PageParams.get('id'):'');
var s026SelectedProject=(s026State.projects.find(function(item){return item.id===s026RequestedProject;})||s026State.projects[0]||{}).id;
var s026ActiveApproval='';
var s026ActivePackage='';
var s026DemoFile='';
var s026DemoFileStatus='empty';
var s026DemoFileError='';
var s026UploadTimer=null;
var s026DrawerTrigger=null;
var s026ApprovalDetailPage=1;
var s026ApprovalDetailPageSize=5;
var s026ApprovalDetailFilters={id:'',name:'',version:'',iteration:'',difficulty:'',props:'',scene:'',zone:'',decision:''};
var s026ApprovalFilters={batchQuery:'',result:'',status:''};
var s026LibraryFilters={idQuery:'',nameQuery:'',iteration:'',scene:'',zone:'',status:''};
var s026PackageManagementFilters={idQuery:'',nameQuery:'',scene:'',zone:'',status:''};
var s026PlanListFilters={idQuery:'',nameQuery:'',type:'',scene:'',status:''};
var s026SupplierPlanFilters={idQuery:'',nameQuery:'',status:''};
var s026SupplierCurrentId='SUP-DEMO-001';
var s026SupplierPlanFilters={idQuery:'',nameQuery:'',status:''};
var s026SupplierCurrentId='SUP-DEMO-001';
var s026PlanPackageFilters={zone:'',idQuery:'',nameQuery:'',status:''};
var s026PlanListMode='packages';
var s026PlanInstructionFilters={idQuery:'',versionQuery:'',nameQuery:'',iteration:'',difficulty:'',propsQuery:'',status:''};
var s026PackageDetailFilters={idQuery:'',versionQuery:'',instructionNameQuery:'',iteration:'',difficulty:'',propsQuery:''};
var s026SupplierFilters={nameQuery:''};
var s026EdgeZone='';
var s026EdgeIdQuery='',s026EdgeSelectedProp='',s026EdgeSearchType='id',s026EdgePage=1;
var s026EdgeIdMatches=[];

var s026EdgeSkipKey='';
var s026EdgeStatusFilter='';
var s026PackageReorderMode=false;
var s026PackageDraftOrder=[];
var s026PendingPackageBase=null;
var s026PendingPlanBase=null;

function s026PersistState(){try{localStorage.setItem(S026_STORAGE_KEY,JSON.stringify(Object.assign({},s026State,{projects:s026State.projects.filter(function(plan){return !plan.serverBacked;})})));}catch(error){toast('本地存储不可用，刷新后可能丢失修改');}}
function s026UpdatePackageBaseAvailability(){
  var item=s026ActivePackageRecord(),ready=s026PackageConfigured(item),button=document.getElementById('s026PackageImportButton'),publish=document.getElementById('s026PackagePublishButton'),reorder=document.getElementById('s026PackageReorderButton');
  if(button){button.disabled=!ready;button.title=ready?'':'请先填写完整基础信息';}
  if(publish)publish.disabled=!ready||!item.keys.length;
  if(reorder)reorder.disabled=!ready||item.keys.length<2;
}
function s026AutoSavePackageBase(){
  var item=s026ActivePackageRecord(),name=document.getElementById('s026PackageBaseName').value.trim(),scene=document.getElementById('s026PackageBaseScene').value,zone=document.getElementById('s026PackageBaseZone').value,published=s026PackagePublished(item);
  if(published){scene=item.scene;zone=item.zone;}
  if(item.keys.length&&((item.scene&&scene!==item.scene)||(item.zone&&zone!==item.zone))){s026SavePackageBase();return;}
  item.name=name;item.scene=scene;item.zone=zone;item.configured=!!(name&&name.length<=100&&scene&&zone);item.updated=s026Now();s026PersistState();s026UpdatePackageBaseAvailability();
}
function s026UpdatePlanBaseAvailability(ready){
  document.querySelectorAll('.s026PlanLockedNav').forEach(function(button){button.disabled=!ready;button.title=ready?'':'请先填写完整基础信息';});
  s026AgentConfigVisibility(s026CurrentProject());
  var importButton=document.getElementById('s026PlanPackageImportButton');if(importButton)importButton.disabled=!ready;
  var publish=document.querySelector('#s026PlanDetailActions button');if(publish&&s026CurrentProject().status==='待发布')publish.disabled=!ready;
}
function s026AutoSavePlanBase(){
  var plan=s026CurrentProject(),input=document.getElementById('s026PlanBaseName'),name=input.value.trim(),type=document.getElementById('s026PlanBaseType').value,scene=document.getElementById('s026PlanBaseScene').value,published=plan.status!=='待发布',duplicate=s026State.projects.some(function(item){return item!==plan&&item.name===name;});
  input.setCustomValidity(duplicate?'采集方案名称已存在':'');input.setAttribute('aria-invalid',duplicate?'true':'false');input.title=duplicate?'采集方案名称已存在':'';
  if(duplicate){s026UpdatePlanBaseAvailability(false);return;}
  if(published||plan.serverBacked){type=plan.type;scene=plan.scene;}
  if(plan.serverBacked){document.getElementById('s026SaveAgentBase').disabled=!name;return;}
  if(plan.scene&&(scene!==plan.scene||type!==plan.type)&&s026ProjectPackageIds(plan.id).length){s026SavePlanBase();return;}
  plan.name=name;plan.type=type;plan.scene=scene;plan.configured=!!(name&&name.length<=100&&type&&scene);s026PersistState();s026UpdatePlanBaseAvailability(plan.configured);
}
function s026CancelPackageBaseChange(){s026PendingPackageBase=null;s026CloseModal();s026RenderPackageDetail();}
function s026CancelPlanBaseChange(){s026PendingPlanBase=null;s026CloseModal();s026RenderPlanSurfaces();}
function s026PrepareEdgeWorkflow(state){
  var edge=state.edge;edge.wifiConnected=edge.wifiConnected!==false;edge.taskSnapshots=edge.taskSnapshots||{};
  edge.submittedHistory=edge.submittedHistory||s026Clone(S026_DEFAULT.edge.submittedHistory||{});
  var taskKey='CP260001::CIP2609090001';
  if(edge.workflowVersion!==2){
    var pkg=state.packages.find(function(item){return item.id==='CIP2609090001';}),statuses=['待采集','待采集','已跳过','已采满','未采满'],counts=[0,0,0,5,3];
    if(pkg){
      edge.taskSnapshots[taskKey]=pkg.keys.map(function(key,index){
        var split=key.lastIndexOf('-'),id=key.slice(0,split),versionNumber=key.slice(split+1),instruction=state.library.find(function(item){return item.id===id;}),version=instruction&&instruction.versions.find(function(item){return item.version===versionNumber;});if(!version)return null;
        var record=Object.assign({},version,{key:key,id:id,instructionName:instruction.name,iteration:instruction.iteration||'目标态',scene:instruction.scene,zone:instruction.zone,status:'上线',application:'启用'}),instanceKey=taskKey+'::'+key;
        edge.instances[instanceKey]={packageId:pkg.id,status:statuses[index]||'待采集',collected:counts[index]||0,required:5,elapsedSeconds:(counts[index]||0)*30,reason:index===2?'房源缺少所需道具':(index===4?'执行条件不安全':'')};return record;
      }).filter(Boolean);
      if(!edge.activePackage||edge.activePackage===pkg.id){edge.activePackage=pkg.id;edge.activeProjectId='CP260001';edge.completedPackages=edge.completedPackages.filter(function(key){return key!==taskKey;});}
    }
    edge.workflowVersion=2;
  }
  Object.keys(edge.instances).forEach(function(key){var instance=edge.instances[key];if(instance.elapsedSeconds==null)instance.elapsedSeconds=Number(instance.collected||0)*30;if((!edge.connected||!edge.wifiConnected)&&instance.status==='采集中')instance.status='待采集';});
  edge.completedPackages.forEach(function(taskKey){s026ArchiveEdgeTask(edge,taskKey);});
  return state;
}
function s026ArchiveEdgeTask(edge,taskKey){
  var history=edge.submittedHistory[taskKey]||[];
  (edge.taskSnapshots[taskKey]||[]).forEach(function(record){var instance=edge.instances[taskKey+'::'+record.key];if(!instance||['已采满','未采满','已采集'].indexOf(instance.status)<0)return;
    instance.status='已采集';var saved={record:s026Clone(record),instance:s026Clone(instance)},index=history.findIndex(function(row){return row.record.key===record.key;});if(index<0)history.push(saved);else history[index]=saved;
  });edge.submittedHistory[taskKey]=history;
}
var s026EdgeNetworkConnected=true;
try{s026EdgeNetworkConnected=localStorage.getItem('s026-edge-network')!=='offline';}catch(error){}
var s026EdgeNetworkToastTimer;
function s026RequireEdgeNetwork(){
  if(s026EdgeNetworkConnected)return true;
  var screen=document.querySelector('.s026-view-pane.active .s026-phone-screen');
  if(!screen)return false;
  var notice=screen.querySelector('.s026-edge-network-toast');
  if(!notice){
    notice=document.createElement('div');
    notice.className='s026-edge-network-toast';
    notice.setAttribute('role','status');
    screen.append(notice);
  }
  clearTimeout(s026EdgeNetworkToastTimer);
  notice.hidden=false;
  notice.textContent='请连接网络';
  s026EdgeNetworkToastTimer=setTimeout(function(){notice.hidden=true;},2400);
  return false;
}
function s026RenderEdgeNetwork(){
  var button=document.getElementById('s026EdgeNetwork');
  if(!button)return;
  button.hidden=S026_PAGE_MODE!=='edge'||s026PageParams.has('view')||s026PageParams.has('task');
  button.textContent=s026EdgeNetworkConnected?'网络已连接':'网络已断开';
  button.setAttribute('aria-pressed',String(s026EdgeNetworkConnected));
  button.title=s026EdgeNetworkConnected?'点击断开网络':'点击连接网络';
}
function s026ToggleEdgeNetwork(){
  s026EdgeNetworkConnected=!s026EdgeNetworkConnected;
  try{localStorage.setItem('s026-edge-network',s026EdgeNetworkConnected?'online':'offline');}catch(error){}
  s026RenderEdgeNetwork();
  s026RenderEdge();
}
document.addEventListener('click',function(event){
  var card=event.target.closest('.s026-instance');
  if(card&&!event.target.closest('summary,button,a,input,select,textarea,.s026-instance-copy')){
    var details=card.querySelector('.s026-instance-details');
    if(details)details.open=!details.open;
  }
  if(event.target.closest('[data-edge-network-required]')&&!s026RequireEdgeNetwork()){
    event.preventDefault();
    event.stopImmediatePropagation();
  }
},true);
function s026EdgeReady(){return !!(s026State.edge.connected&&s026State.edge.wifiConnected);}
function s026ConnectionIcon(kind){
  var path=kind==='bluetooth'?'<path d="M7 6l10 12-5 4V2l5 4L7 18"/>':'<path d="M2 8a16 16 0 0120 0M5 12a11 11 0 0114 0M8.5 16a5.5 5.5 0 017 0"/><circle cx="12" cy="20" r="1" fill="currentColor" stroke="none"/>';
  return '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+path+'</svg>';
}
function s026RenderConnections(){
  var edge=s026State.edge,icons=document.getElementById('s026EdgeConnections'),warning=document.getElementById('s026EdgeConnectionWarning');
  var project=s026EdgeProject(),packageId=s026PageParams.get('package')||edge.activePackage,active=packageId===edge.activePackage&&project.id===(edge.activeProjectId||edge.projectId);
  if(icons){icons.hidden=!active;icons.style.display=active?'':'none';}if(!active){if(icons)icons.innerHTML='';if(warning){warning.hidden=true;warning.textContent='';}s026CloseConnection();return;}
  if(icons)icons.innerHTML=['bluetooth','wifi'].map(function(kind){var on=kind==='bluetooth'?edge.connected:edge.wifiConnected,label=kind==='bluetooth'?'蓝牙':'设备 Wi-Fi';return '<button type="button" class="s026-connection-icon '+(on?'connected':'')+'" aria-label="'+label+'：'+(on?'已连接':'未连接')+'" title="'+label+'：'+(on?'已连接':'未连接')+'" onclick="s026OpenConnection(\''+kind+'\')">'+s026ConnectionIcon(kind)+'</button>';}).join('');
  if(warning){var missing=[];if(!edge.connected)missing.push('蓝牙');if(!edge.wifiConnected)missing.push('设备 Wi-Fi');warning.hidden=!missing.length;warning.textContent=missing.join('、')+'未连接，采集操作已暂停';}
}
function s026OpenConnection(kind){
  var bluetooth=kind==='bluetooth',on=bluetooth?s026State.edge.connected:s026State.edge.wifiConnected,label=bluetooth?'蓝牙':'设备 Wi-Fi',device=bluetooth?s026State.edge.device:'演示 Wi-Fi';
  var mask=document.getElementById('s026EdgeConnectionMask');if(!mask)return;
  mask.connectionKind=kind;document.getElementById('s026EdgeConnectionTitle').textContent=label+'连接';
  document.getElementById('s026EdgeConnectionBody').innerHTML='<div class="s026-app-connection-symbol '+(on?'connected':'')+'">'+s026ConnectionIcon(kind)+'</div><div class="s026-connection-detail"><p><span>连接状态</span>'+s026Status(on?'已连接':'未连接')+'</p><p><span>连接设备</span><b>'+s026Esc(device)+'</b></p></div><small class="s026-app-connection-note">本地模拟连接，仅供演示</small>';
  document.getElementById('s026EdgeConnectionFoot').innerHTML='<button class="s026-btn" type="button" onclick="s026CloseConnection()">取消</button><button class="s026-btn '+(on?'danger':'primary')+'" type="button" onclick="s026SetConnection(\''+kind+'\','+(!on)+')">'+(on?'断开连接':'连接')+'</button>';
  mask.classList.add('active');mask.setAttribute('aria-hidden','false');var close=document.getElementById('s026EdgeConnectionClose');if(close&&close.focus)close.focus();
}
function s026CloseConnection(event){
  if(event&&event.target!==event.currentTarget)return;var mask=document.getElementById('s026EdgeConnectionMask');if(!mask)return;
  mask.classList.remove('active');mask.setAttribute('aria-hidden','true');
}
function s026SetConnection(kind,connected){
  var edge=s026State.edge;if(kind==='bluetooth')edge.connected=connected;else if(kind==='wifi')edge.wifiConnected=connected;else return;
  if(!s026EdgeReady())Object.keys(edge.instances).forEach(function(key){var instance=edge.instances[key];if(instance.status==='采集中')instance.status='待采集';});
  s026CloseEdgeSkip();s026CloseConnection();s026Save();toast((kind==='bluetooth'?'蓝牙':'设备 Wi-Fi')+(connected?'已连接':'已断开，采集已退出'));
}
function s026ActiveEdgeInstance(key){
  var edge=s026State.edge,prefix=edge.activeProjectId+'::'+edge.activePackage+'::';return key&&key.indexOf(prefix)===0?edge.instances[key]:null;
}
function s026ExitCollection(key){
  if(!s026EdgeReady())return;var instance=s026ActiveEdgeInstance(key);if(!instance||instance.status!=='采集中')return;instance.status='待采集';s026Save();toast('已退出采集，已采集数据保留');
}
function s026DemoCollectOne(key){if(!s026RequireEdgeNetwork())return;
  if(!s026EdgeReady())return;var instance=s026ActiveEdgeInstance(key);if(!instance||instance.status!=='采集中'||instance.collected>=instance.required)return;
  instance.collected+=1;instance.lastSeconds=30;instance.elapsedSeconds=Number(instance.elapsedSeconds||0)+instance.lastSeconds;
  if(instance.collected>=instance.required)instance.status='已采满';
  s026Save();toast(instance.status==='已采满'?'已采满，请手动选择下一条指令':'演示：已采集 1 条，累计增加 30 秒');
}
function s026Elapsed(seconds){seconds=Math.max(0,Math.floor(Number(seconds)||0));return Math.floor(seconds/60)+'分'+String(seconds%60).padStart(2,'0')+'秒';}
function s026EdgeEntries(pkg,projectId,isActive){
  var records=isActive?s026EdgeTaskRecords(pkg,projectId):s026EdgePackageRecords(pkg,projectId).filter(function(record){return record.status!=='待发布';});
  if(!isActive)(s026State.edge.submittedHistory[projectId+'::'+pkg.id]||[]).forEach(function(row){if(!records.some(function(record){return record.key===row.record.key;}))records.push(row.record);});
  if(!isActive){s026EdgeTaskRecords(pkg,projectId).forEach(function(record){var instance=s026State.edge.instances[record.instanceKey];if(s026EdgeExecuted(instance)&&!records.some(function(item){return item.key===record.key;}))records.push(record);});records=records.map(function(record){return Object.assign({},record,{instanceKey:s026EdgeInstanceKey(pkg,record.key,projectId)});});}
  return records.map(function(record,index){return {record:record,index:index,instance:s026EdgeDisplayInstance(pkg,record,projectId,isActive)};}).sort(function(a,b){function rank(entry){return entry.instance.status==='采集中'?0:(entry.instance.status==='待采集'?1:2);}return rank(a)-rank(b)||a.index-b.index;});
}
function s026EdgeInstructionReferences(record){
  var references=Array.isArray(record.references)?record.references:['/static/agent_collection/photo-demo.jpg'];
  return references.map(function(url,index){return '<img loading="lazy" src="'+s026Esc(url)+'" alt="参考图 '+(index+1)+'">';}).join('')||'<span>暂无参考图</span>';
}
function s026RenderEdgeInstance(entry,isActive){
  var record=entry.record,instance=entry.instance,key=record.instanceKey;
  var disabled=!s026EdgeNetworkConnected||s026EdgeReady()?'':' disabled title="请先连接采集设备（蓝牙和设备 Wi-Fi）"';
  var canCollect=isActive&&['待采集','采集中'].includes(instance.status);
  var canWithdraw=isActive&&['已跳过','未采满'].includes(instance.status);
  var actions=canCollect?'<button class="s026-btn primary"'+disabled+' onclick="s026Collect(\''+key+'\')">'+(instance.status==='采集中'?'继续采集':'采集')+'</button><button class="s026-btn"'+disabled+' onclick="s026OpenSkip(\''+key+'\')">跳过</button>':
    canWithdraw?'<button class="s026-btn"'+disabled+' onclick="s026WithdrawInstance(\''+key+'\')">撤回</button>':'';
  return '<article id="s026Instance-'+encodeURIComponent(key)+'" class="s026-instance"><details class="s026-instance-details"><summary><div class="s026-instance-heading"><div><small class="s026-code">#'+s026Esc(record.id)+' · '+s026Esc(record.version)+'</small><h3>'+s026Esc(record.instructionName)+'</h3></div><div class="s026-instance-state"><span class="s026-instance-count">'+instance.collected+'/'+instance.required+'</span>'+s026Status(instance.status)+'</div></div>'+
    '<span class="s026-instance-meta">道具：'+s026Esc(record.props)+'</span></summary><div class="s026-instance-copy"><p>'+s026Esc(record.description)+'</p>'+
    '<div class="s026-instance-references"><b>参考图</b>'+s026EdgeInstructionReferences(record)+'</div></div></details>'+
    (instance.reason?'<div class="s026-skip-reason"><b>原因</b>'+s026Esc(instance.reason)+'</div>':'')+
    (actions?'<div class="s026-instance-actions">'+actions+'</div>':'')+'</article>';
}
function s026Clone(value){return JSON.parse(JSON.stringify(value));}
function s026NormalizeInstructionData(state){
  var defaults={};
  S026_DEFAULT.library.forEach(function(instruction){instruction.versions.forEach(function(version){defaults[instruction.id+'-'+version.version]=version;});});
  S026_DEFAULT.approvals.forEach(function(approval){approval.versions.forEach(function(version){if(!defaults[version.id+'-'+version.version])defaults[version.id+'-'+version.version]=version;});});
  function normalize(version,id){
    if(id==='100060'&&version.props==='铅笔、签字笔、笔筒、办公桌、收纳盒、标签贴')version.props='办公用纸、文件、档案袋、打印机、文件柜、分类标签';
    if(!version.description||version.description.indexOf('【初始状态】')!==0){var known=defaults[id+'-'+version.version];version.description=known?known.description:'【初始状态】'+(version.props||'所需道具')+'已放置在'+(version.zone||'指定工作区')+'，目标收纳位置为空。【结束状态】'+(version.description||version.name||'完成指定整理任务。')+'【时长上限】2.5分钟';}
  }
  state.library.forEach(function(instruction){if(!instruction.iteration)instruction.iteration='目标态';instruction.versions.forEach(function(version){normalize(version,instruction.id);});});
  state.approvals.forEach(function(approval){approval.versions.forEach(function(version){normalize(version,version.id);});});
  state.projectInstructions.forEach(function(version){normalize(version,version.id);});
  state.batches.forEach(function(batch){(batch.versions||[]).forEach(function(version){normalize(version,version.id);});});
  return state;
}
function s026PendingBatchVersions(batch){
  if(batch.versions&&batch.versions.length)return s026Clone(batch.versions).map(function(version){version.decision='待审批';version.reason='';return version;});
  var pool=[],seen={};
  function add(version){var key=version.id+'-'+version.version;if(seen[key])return;seen[key]=true;pool.push(Object.assign({},version,{decision:'待审批',reason:''}));}
  S026_DEFAULT.library.forEach(function(instruction){instruction.versions.forEach(function(version){add(Object.assign({},version,{id:instruction.id,instructionName:instruction.name,scene:instruction.scene,zone:instruction.zone,iteration:instruction.iteration}));});});
  S026_DEFAULT.approvals.forEach(function(approval){approval.versions.forEach(add);});
  return s026Clone(pool.slice(0,batch.count));
}
function s026Load(){try{var saved=localStorage.getItem(S026_STORAGE_KEY),state=saved?Object.assign(s026Clone(S026_DEFAULT),JSON.parse(saved)):s026Clone(S026_DEFAULT),demoPackages=['CIP2609090001','CIP2609090002'];demoPackages.forEach(function(id){if(!state.packages.some(function(item){return item.id===id;})){var item=S026_DEFAULT.packages.find(function(row){return row.id===id;});if(item)state.packages.push(s026Clone(item));}if(!state.projectPackages.some(function(item){return item.projectId==='CP260001'&&item.packageId===id;})){var reference=S026_DEFAULT.projectPackages.find(function(row){return row.projectId==='CP260001'&&row.packageId===id;});if(reference)state.projectPackages.push(s026Clone(reference));}});state.packages.forEach(function(item){if(item.status==='启用')item.status='上线';if(item.status==='停用')item.status='下线';if(item.configured==null)item.configured=!!(item.name&&item.scene&&item.zone);});state.projects.forEach(function(item){if(item.configured==null)item.configured=!!(item.name&&item.scene);});state.edge=Object.assign(s026Clone(S026_DEFAULT.edge),state.edge||{});state.edge.instances=Object.assign(s026Clone(S026_DEFAULT.edge.instances),state.edge.instances||{});state.edge.activeProjectId=state.edge.activeProjectId||state.edge.projectId||'CP260001';var activeDemoKey='CP260001::CIP2609090001';if(!state.edge.activePackage&&state.edge.completedPackages.indexOf(activeDemoKey)<0){state.edge.activePackage='CIP2609090001';state.edge.activeProjectId='CP260001';}var completedKey='CP260001::CIP2609090002';if(state.edge.completedPackages.indexOf(completedKey)<0)state.edge.completedPackages.push(completedKey);return s026PrepareEdgeWorkflow(s026NormalizeInstructionData(state));}catch(error){return s026PrepareEdgeWorkflow(s026NormalizeInstructionData(s026Clone(S026_DEFAULT)));}}
function s026Save(){s026SyncAllProjectMetrics();s026PersistState();s026RenderAll();}
function s026Reset(){s026State=s026PrepareEdgeWorkflow(s026Clone(S026_DEFAULT));s026MergeAgentPlans();s026SelectedProject=s026State.projects[0].id;s026Save();toast('已重置为本地演示数据');}
function s026Esc(value){return String(value==null?'':value).replace(/[&<>\"']/g,function(char){return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',"'":'&#39;'}[char];});}
function s026InstructionIteration(instruction){return instruction&&instruction.iteration||'目标态';}
function s026MirrorValue(version){return version&&version.image?1:0;}
function s026Status(value){var tone={'上线':'green','启用':'green','审批完成':'green','审批合格':'green','待审批':'blue','待发起审批':'blue','待校验':'blue','审批中':'amber','待发布':'amber','校验中':'amber','暂停':'amber','待领取':'blue','待采集':'blue','采集中':'blue','待提交':'amber','校验不合格':'red','审批不合格':'red','停用':'','下线':'','被占用':'','已发起审批':'green','已完成':'green','已提交':'green','已采集':'green','已采满':'green','未采满':'amber','已跳过':''}[value]||'';return '<span class="s026-status '+tone+'">'+s026Esc(value)+'</span>';}
function s026ApprovalDecisionStatus(value){return s026Status(value).replace('审批合格','合格').replace('审批不合格','不合格');}
function s026ApprovalDecisionStatus(value){var label=value==='审批合格'?'合格':(value==='审批不合格'?'不合格':value);return s026Status(value).replace(s026Esc(value),s026Esc(label));}
function s026ApprovalProps(version){var items=String(version.props||'').split(/[、,，]/).map(function(value){return value.trim();}).filter(Boolean),poolByZone={'厨房':['防滑垫','托盘','隔板','位置标签','操作台','收纳篮'],'客厅':['茶几','地毯','收纳盒','位置标签','托盘','软垫'],'书房':['书架','书挡','笔筒','标签贴','桌垫','收纳盒'],'阳台':['晾衣架','收纳筐','防滑垫','置物架','定位贴','清洁布']},pool=(poolByZone[version.zone]||['托盘','防滑垫','位置标签','收纳盒','定位贴','操作台']);pool.forEach(function(value){if(items.length<6&&items.indexOf(value)<0)items.push(value);});return items.slice(0,6).join('、');}
var s026TooltipAnchor=null;
function s026HideTooltip(){var tip=document.getElementById('s026HeaderTooltip');if(tip)tip.remove();if(s026TooltipAnchor)s026TooltipAnchor.removeAttribute('aria-describedby');s026TooltipAnchor=null;}
function s026TooltipTarget(target){var cell=target&&target.closest&&target.closest('th');return cell&&cell.querySelector('[data-s026-tip]');}
function s026ShowTooltip(anchor){
  if(!anchor||anchor===s026TooltipAnchor)return;s026HideTooltip();s026TooltipAnchor=anchor;
  var tip=document.createElement('div');tip.id='s026HeaderTooltip';tip.setAttribute('role','tooltip');tip.textContent=anchor.getAttribute('data-s026-tip');
  Object.assign(tip.style,{position:'fixed',zIndex:'10000',maxWidth:'280px',padding:'8px 12px',borderRadius:'6px',background:'#17313d',color:'#fff',fontSize:'12px',lineHeight:'1.6',boxShadow:'0 4px 16px #00152933',pointerEvents:'none'});
  document.body.appendChild(tip);anchor.setAttribute('aria-describedby',tip.id);var rect=anchor.getBoundingClientRect();
  tip.style.left=Math.max(8,Math.min(rect.left,window.innerWidth-tip.offsetWidth-8))+'px';tip.style.top=(rect.top>tip.offsetHeight+12?rect.top-tip.offsetHeight-8:rect.bottom+8)+'px';
}
document.addEventListener('mouseover',function(event){var anchor=s026TooltipTarget(event.target);if(anchor)s026ShowTooltip(anchor);});
document.addEventListener('mouseout',function(event){if(s026TooltipTarget(event.relatedTarget)!==s026TooltipAnchor)s026HideTooltip();});
document.addEventListener('focusin',function(event){var anchor=s026TooltipTarget(event.target);if(anchor)s026ShowTooltip(anchor);});
document.addEventListener('focusout',s026HideTooltip);
document.addEventListener('scroll',s026HideTooltip,true);
document.addEventListener('keydown',function(event){if(event.key==='Escape')s026HideTooltip();});
function s026PlanProgress(done,total){var percent=total?Math.min(100,Math.round(done/total*100)):0,over=done>total,delta=Math.abs(total-done).toFixed(1);return '<div class="s026-plan-progress '+(over?'is-over':'is-under')+'"><b>'+Number(done).toFixed(1)+'/'+Number(total)+'h</b><div class="s026-progress-track"><i style="width:'+percent+'%"></i></div><small>'+(over?'超目标 ':done===total?'已达目标 ': '距目标 ')+(done===total?'':delta+'h')+'</small></div>';}
function s026Progress(done,total){var percent=total?Math.min(100,Math.round(done/total*100)):0,over=done>total,remaining=Math.abs(total-done).toFixed(1);return '<div class="s026-progress '+(over?'is-over':'is-under')+'"><div class="s026-progress-track"><i style="width:'+percent+'%"></i></div><span class="s026-progress-meta"><b>'+s026Esc(Number(done).toFixed(1))+' / '+s026Esc(Number(total).toFixed(1))+' h</b><small>'+(over?'超出目标 '+remaining+' h':'距目标 '+remaining+' h')+'</small></span></div>';}
function s026ApplyPageMode(){var paneMode=S026_PAGE_MODE==='plan-detail'&&(s026PageParams.get('tab')==='basic'||s026IsAgentPlan(s026CurrentProject()))?'plan-basic':S026_PAGE_MODE;document.querySelectorAll('.s026-view-pane').forEach(function(pane){pane.classList.toggle('active',pane.dataset.pane===paneMode);});document.querySelectorAll('.s026-subpane').forEach(function(pane){pane.classList.toggle('active',pane.dataset.instructionPane===S026_INSTRUCTION_SECTION);});}
function s026SwitchProjectTab(button,pane){document.querySelectorAll('.s026-project-tab').forEach(function(item){item.classList.toggle('active',item===button);});document.querySelectorAll('.s026-project-pane').forEach(function(item){item.classList.toggle('active',item.dataset.projectPane===pane);});}
function s026Modal(title,body,foot,wide,headActions){document.getElementById('s026ModalTitle').textContent=title;document.getElementById('s026ModalHeadActions').innerHTML=headActions||'';document.getElementById('s026ModalBody').innerHTML=body;document.getElementById('s026ModalFoot').innerHTML=foot||'<button class="s026-btn" onclick="s026CloseModal()">关闭</button>';document.getElementById('s026Modal').classList.toggle('wide',!!wide);document.getElementById('s026ModalMask').classList.add('active');}
function s026CloseModal(event){
  if(event&&event.target!==event.currentTarget)return;
  if(s026PendingPackageBase){s026PendingPackageBase=null;s026RenderPackageDetail();}
  if(s026PendingPlanBase){s026PendingPlanBase=null;s026RenderPlanSurfaces();}
  document.getElementById('s026ModalMask').classList.remove('active');
}
function s026OpenDrawer(title,body,headActions){s026DrawerTrigger=document.activeElement;document.getElementById('s026DrawerTitle').textContent=title;document.getElementById('s026DrawerHeadActions').innerHTML=headActions||'';document.getElementById('s026DrawerBody').innerHTML=body;var mask=document.getElementById('s026DrawerMask');mask.classList.add('active');mask.setAttribute('aria-hidden','false');requestAnimationFrame(function(){document.getElementById('s026DrawerClose').focus();});}
function s026CloseDrawer(event){if(event&&event.target!==event.currentTarget)return;var mask=document.getElementById('s026DrawerMask');mask.classList.remove('active');mask.setAttribute('aria-hidden','true');if(s026DrawerTrigger&&s026DrawerTrigger.focus)s026DrawerTrigger.focus();}
document.addEventListener('keydown',function(event){if(event.key==='Escape'){s026CloseDrawer();s026CloseModal();s026CloseEdgeSkip();s026CloseConnection();}});

function s026RenderBatches(){if(!document.getElementById('s026BatchRows'))return;var idQuery=(document.getElementById('s026BatchIdQuery').value||'').trim().toLowerCase(),fileQuery=(document.getElementById('s026BatchFileQuery').value||'').trim().toLowerCase(),start=document.getElementById('s026BatchDateStart').value,end=document.getElementById('s026BatchDateEnd').value,status=document.getElementById('s026BatchStatus').value;var items=s026State.batches.filter(function(item){var day=item.created.slice(0,10);return (!idQuery||item.id.toLowerCase().indexOf(idQuery)>=0)&&(!fileQuery||item.file.toLowerCase().indexOf(fileQuery)>=0)&&(!start||day>=start)&&(!end||day<=end)&&(!status||item.status===status);});document.getElementById('s026BatchCount').textContent='共 '+items.length+' 条';document.getElementById('s026BatchRows').innerHTML=items.length?items.map(function(item){var actions=[];if(item.status==='待校验')actions.push('<button class="s026-btn link" onclick="s026RequestValidate(\''+item.id+'\',false)">校验</button>');if(item.status==='校验不合格')actions.push('<button class="s026-btn link" onclick="s026ShowBatchErrors(\''+item.id+'\')">查看错误</button><button class="s026-btn link" onclick="s026RequestValidate(\''+item.id+'\',true)">重新校验</button>');if(item.status==='待审批'||item.status==='待发起审批')actions.push('<button class="s026-btn link" onclick="s026RequestCreateApproval(\''+item.id+'\')">发起审批</button>');if(item.status==='待校验'||item.status==='校验不合格')actions.push('<button class="s026-btn link" onclick="s026RequestDeleteBatch(\''+item.id+'\')">删除</button>');return '<tr><td><span class="s026-code">'+s026PackageDisplayId(item.id)+'</span></td><td><span class="s026-name">'+s026Esc(item.file)+'</span></td><td>'+item.count+'</td><td>'+s026Esc(item.operator)+'</td><td>'+item.created+'</td><td>'+s026Status(item.status)+'</td><td><div class="s026-actions">'+(actions.join('')||'—')+'</div></td></tr>';}).join(''):'<tr><td colspan="7"><div class="s026-empty">没有匹配的指令表</div></td></tr>';}
function s026ResetBatchFilter(){document.getElementById('s026BatchIdQuery').value='';document.getElementById('s026BatchFileQuery').value='';document.getElementById('s026BatchDateStart').value='2026-08-09';document.getElementById('s026BatchDateEnd').value='2026-09-07';document.getElementById('s026BatchStatus').value='';s026RenderBatches();}
function s026OpenUpload(){
  s026DemoFile='';s026DemoFileStatus='empty';s026DemoFileError='';if(s026UploadTimer)clearTimeout(s026UploadTimer);
  var body='<div class="s026-upload-zone" id="s026UploadZone" ondragover="s026UploadDrag(event,true)" ondragleave="s026UploadDrag(event,false)" ondrop="s026DropUpload(event)"><b id="s026UploadFileName">上传指令表</b><span>支持 xlsx 格式，支持本地上传或拖拽上传；文件大小上限20M</span><input id="s026UploadInput" type="file" accept=".xlsx" onchange="s026ChooseFile(this)" hidden><div class="s026-upload-state" id="s026UploadState"></div><div><button class="s026-btn" onclick="document.getElementById(\'s026UploadInput\').click()">选择本地文件</button> <button class="s026-btn danger" id="s026UploadDelete" style="display:none" onclick="s026DeleteUploadFile()">删除文件</button></div></div><div class="s026-upload-error-detail" id="s026UploadErrorDetail"><code id="s026UploadErrorText"></code><button class="s026-btn" type="button" onclick="s026CopyUploadError()">复制错误</button></div>';
  var headActions='<button class="s026-btn" type="button" onclick="s026LoadCompliantDemoFile()">载入合规文件</button><button class="s026-btn danger" type="button" onclick="s026LoadInvalidDemoFile()">载入非法文件</button>';
  s026OpenDrawer('上传指令表','<div class="s026-drawer-form">'+body+'<div class="s026-drawer-form-foot"><button class="s026-btn" onclick="s026CloseDrawer()">取消</button><button class="s026-btn primary" id="s026UploadConfirm" disabled onclick="s026StartUpload()">确认</button></div></div>',headActions);s026RenderUploadState();
}
function s026UploadDrag(event,active){event.preventDefault();document.getElementById('s026UploadZone').classList.toggle('dragging',active);}
function s026DropUpload(event){event.preventDefault();s026UploadDrag(event,false);var file=event.dataTransfer&&event.dataTransfer.files&&event.dataTransfer.files[0];if(file)s026QueueUpload(file.name,file.size);}
function s026ChooseFile(input){if(input.files&&input.files[0])s026QueueUpload(input.files[0].name,input.files[0].size);}
function s026LoadCompliantDemoFile(){s026QueueUpload('S026_合规指令上传表.xlsx',1024*1024,false);}
function s026LoadInvalidDemoFile(){s026QueueUpload('S026_非法指令上传表.xlsx',1024*1024,true);}
function s026QueueUpload(name,size,forceInvalid){
  s026DemoFile=name;s026DemoFileStatus='uploading';s026DemoFileError='';s026RenderUploadState();if(s026UploadTimer)clearTimeout(s026UploadTimer);
  s026UploadTimer=setTimeout(function(){
    if(Number(size)>20*1024*1024){s026DemoFileStatus='upload-error';s026DemoFileError='文件大小超过20M上限，请压缩或拆分后重新上传。';s026RenderUploadState();return;}
    s026DemoFileStatus='validating';s026RenderUploadState();
    s026UploadTimer=setTimeout(function(){if(forceInvalid){s026DemoFileStatus='validation-error';s026DemoFileError='第 3 行：指令 ID 为空\n第 5 行：指令版本号 V0 格式不合法\n第 8 行：道具字段超过 200 字符';}else if(!/\.xlsx$/i.test(name)){s026DemoFileStatus='validation-error';s026DemoFileError='文件格式校验失败：仅支持 xlsx 格式。';}else{s026DemoFileStatus='success';}s026RenderUploadState();},650);
  },500);
}
function s026RenderUploadState(){
  var name=document.getElementById('s026UploadFileName'),state=document.getElementById('s026UploadState'),confirmButton=document.getElementById('s026UploadConfirm'),deleteButton=document.getElementById('s026UploadDelete'),errorDetail=document.getElementById('s026UploadErrorDetail'),errorText=document.getElementById('s026UploadErrorText');if(!name||!state)return;
  name.textContent=s026DemoFile||'上传指令表';
  var configs={empty:'',uploading:'<i class="s026-upload-icon spinning"></i><span>上传中</span>',validating:'<i class="s026-upload-icon spinning"></i><span>校验中</span>',success:'<i class="s026-upload-icon success">✓</i><span>上传成功</span>','upload-error':'<i class="s026-upload-icon error">!</i><span>上传失败</span>', 'validation-error':'<i class="s026-upload-icon error">!</i><span>上传失败</span><button class="s026-btn link" type="button" onclick="s026ToggleUploadError()">查看错误</button>'};
  state.innerHTML=configs[s026DemoFileStatus];confirmButton.disabled=s026DemoFileStatus!=='success';deleteButton.style.display=s026DemoFileStatus==='empty'?'none':'inline-flex';if(errorText)errorText.textContent=s026DemoFileError;if(errorDetail&&s026DemoFileStatus!=='validation-error')errorDetail.classList.remove('active');
}
function s026ToggleUploadError(){if(s026DemoFileStatus!=='validation-error')return;var detail=document.getElementById('s026UploadErrorDetail');if(detail)detail.classList.toggle('active');}
function s026CopyUploadError(){if(s026DemoFileStatus!=='validation-error')return;var value=s026DemoFileError||'上传失败';function copied(){toast('校验错误已复制');}function fallback(){var area=document.createElement('textarea');area.value=value;area.setAttribute('readonly','');area.style.position='fixed';area.style.opacity='0';document.body.appendChild(area);area.select();document.execCommand('copy');document.body.removeChild(area);copied();}if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(value).then(copied).catch(fallback);}else{fallback();}}
function s026DeleteUploadFile(){if(s026UploadTimer)clearTimeout(s026UploadTimer);s026DemoFile='';s026DemoFileStatus='empty';s026DemoFileError='';var input=document.getElementById('s026UploadInput');if(input)input.value='';s026RenderUploadState();}
function s026StartUpload(){if(s026DemoFileStatus!=='success')return;var id='UP260908'+String(s026State.batches.length+1).padStart(3,'0');s026State.batches.unshift({id:id,file:s026DemoFile,count:6,status:'待审批',operator:'当前演示用户',created:s026Now(),errors:[]});s026CloseDrawer();s026Save();toast('已生成在线指令表 '+id+'，当前状态为待审批');}
function s026RequestValidate(id,retry){s026Modal(retry?'确认重新校验':'确认校验','确认对上传批次 <b>'+s026Esc(id)+'</b> 执行系统校验？','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026ValidateBatch(\''+id+'\')">确认</button>');}
function s026ValidateBatch(id){var item=s026State.batches.find(function(row){return row.id===id;});if(!item)return;s026CloseModal();item.status='校验中';s026Save();setTimeout(function(){item.status='待发起审批';item.errors=[];s026Save();toast('系统校验合格，可发起审批');},350);}
function s026ShowBatchErrors(id){var item=s026State.batches.find(function(row){return row.id===id;});s026Modal('校验错误 '+id,'<ul class="s026-errors">'+item.errors.map(function(error){return '<li>'+s026Esc(error)+'</li>';}).join('')+'</ul><div class="s026-notice">请在本地 XLSX 中修正后重新选择文件；演示模式可直接执行“重新校验”。</div>');}
function s026RequestDeleteBatch(id){s026Modal('确认删除','删除后无法恢复上传批次 <b>'+s026Esc(id)+'</b>，是否继续？','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn danger" onclick="s026DeleteBatch(\''+id+'\')">确认删除</button>');}
function s026DeleteBatch(id){var item=s026State.batches.find(function(row){return row.id===id;});if(!item||['待校验','校验不合格','待审批','待发起审批'].indexOf(item.status)<0)return;s026State.batches=s026State.batches.filter(function(row){return row.id!==id;});s026CloseModal();s026Save();toast('已删除上传批次');}
function s026RequestCreateApproval(batchId){s026Modal('确认发起审批','发起后该指令表将不能删除，确认生成审批任务？','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026CreateApproval(\''+batchId+'\')">确认</button>');}
function s026CreateApproval(batchId){var batch=s026State.batches.find(function(item){return item.id===batchId;});if(!batch||s026State.approvals.some(function(item){return item.batchId===batchId;})||['待审批','待发起审批'].indexOf(batch.status)<0)return;var versions=s026PendingBatchVersions(batch);batch.versions=s026Clone(versions);batch.status='已发起审批';var id='AP260907'+String(s026State.approvals.length+1).padStart(3,'0');s026State.approvals.unshift({id:id,batchId:batchId,status:'审批中',result:'待生成',initiator:'当前演示用户',initiatedAt:s026Now(),approver:'—',approvedAt:'—',versions:versions.map(function(version){return Object.assign({},version,{decision:'审批合格',reason:''});})});s026CloseModal();s026Save();window.location.href='/data/instruction-management/approval-detail?id='+encodeURIComponent(id)+'&mode=approve';}

function s026QueryApprovals(){s026ApprovalFilters={batchQuery:(document.getElementById('s026ApprovalBatchQuery').value||'').trim().toLowerCase(),result:document.getElementById('s026ApprovalResult').value,status:document.getElementById('s026ApprovalStatus').value};s026RenderApprovals();}
function s026ApprovalListItems(){var rows=[];s026State.batches.forEach(function(batch){var approval=s026State.approvals.find(function(item){return item.batchId===batch.id;});if(approval){rows.push({batch:batch,approval:approval,status:approval.status,result:approval.result});}else if(batch.status==='待审批'||batch.status==='待发起审批'){rows.push({batch:batch,approval:null,status:'待审批',result:'—'});}});s026State.approvals.forEach(function(approval){if(rows.some(function(row){return row.approval===approval;}))return;rows.push({batch:{id:approval.batchId,count:approval.versions.length,operator:'—',created:'—',file:'—'},approval:approval,status:approval.status,result:approval.result});});return rows;}
function s026RenderApprovals(){var batchQuery=s026ApprovalFilters.batchQuery,result=s026ApprovalFilters.result,status=s026ApprovalFilters.status,items=s026ApprovalListItems().filter(function(row){return (!batchQuery||row.batch.id.toLowerCase().indexOf(batchQuery)>=0)&&(!result||row.result===result)&&(!status||row.status===status);});document.getElementById('s026ApprovalRows').innerHTML=items.length?items.map(function(row){var batch=row.batch,item=row.approval,bad=item?item.versions.filter(function(version){return version.decision==='审批不合格';}).length:0,actions='',total=item?item.versions.length:batch.count;if(item){var base='/data/instruction-management/approval-detail?id='+encodeURIComponent(item.id);actions='<a class="s026-btn link" href="'+base+'&mode=view">查看</a>';if(item.status==='审批中')actions+='<a class="s026-btn link" href="'+base+'&mode=approve">审批</a>';}else{actions='<button class="s026-btn link" onclick="s026ShowPendingBatch(\''+batch.id+'\')">查看</button><button class="s026-btn link" onclick="s026RequestDeleteBatch(\''+batch.id+'\')">删除</button><button class="s026-btn link" onclick="s026RequestCreateApproval(\''+batch.id+'\')">发起审批</button>';}return '<tr><td><span class="s026-code">'+batch.id+'</span></td><td>'+total+'</td><td>'+bad+'</td><td>'+(item?s026Status(row.result):'—')+'</td><td>'+s026Status(row.status)+'</td><td>'+s026Esc(item?item.approver:'—')+'</td><td>'+s026Esc(item?item.approvedAt:'—')+'</td><td>'+s026Esc(item?item.initiator:'—')+'</td><td>'+s026Esc(item?item.initiatedAt:'—')+'</td><td>'+s026Esc(batch.operator||'—')+'</td><td>'+s026Esc(batch.created||'—')+'</td><td><div class="s026-actions">'+actions+'</div></td></tr>';}).join(''):'<tr><td colspan="12"><div class="s026-empty">没有匹配的审批任务</div></td></tr>';}
function s026ShowPendingBatch(id){window.location.href='/data/instruction-management/approval-detail?batch='+encodeURIComponent(id);}
function s026ResetApprovalFilter(){document.getElementById('s026ApprovalBatchQuery').value='';document.getElementById('s026ApprovalResult').value='';document.getElementById('s026ApprovalStatus').value='';s026ApprovalFilters={batchQuery:'',result:'',status:''};s026RenderApprovals();}
var S026_REJECT_REASONS=['指令关键要素不完整','指令描述有不清晰或存在歧义','指令名称和描述不一致','道具要求不合理','场景或工作区不适配','指令无法执行','设备操作不便','单一动作操作时长过短','其他'];
function s026RejectValues(version){
  if(Array.isArray(version.rejectionReasons))return {reasons:version.rejectionReasons.slice(),note:version.rejectionNote||''};
  var reason=version.reason||'';if(!reason)return {reasons:[],note:''};
  if(S026_REJECT_REASONS.indexOf(reason)>=0)return {reasons:[reason],note:''};
  return {reasons:['其他'],note:reason.indexOf('其他：')===0?reason.slice(3):reason};
}
function s026Selected(value,current){return value===current?' selected':'';}
function s026RenderApprovalDetail(){
  var params=new URLSearchParams(window.location.search),batchId=params.get('batch'),batch=s026State.batches.find(function(row){return row.id===batchId;}),id=params.get('id'),mode=params.get('mode')||'view',item=batch?s026State.approvals.find(function(row){return row.batchId===batch.id;}):s026State.approvals.find(function(row){return row.id===id;}),pending=!!(batch&&!item&&['待审批','待发起审批'].indexOf(batch.status)>=0);if(pending)item={id:batch.id,status:'待审批',versions:s026PendingBatchVersions(batch)};if(!item&&!id&&!batchId)item=s026State.approvals[0];if(!item){document.getElementById('s026ApprovalDetail').innerHTML='<div class="s026-empty">指令表或审批任务不存在</div>';var missingHead=document.getElementById('s026CompleteApprovalHead');if(missingHead)missingHead.style.display='none';return;}var editable=mode==='approve'&&item.status==='审批中';s026ActiveApproval=pending?'':item.id;var startButton=document.getElementById('s026StartApprovalHead');if(startButton){startButton.hidden=!pending;startButton.onclick=pending?function(){s026RequestCreateApproval(batch.id);}:null;}if(S026_PAGE_MODE==='approval-detail')document.getElementById('s026DetailStatus').innerHTML=s026Status(item.status);
  var filtered=item.versions.map(function(version,index){return {version:version,index:index};}).filter(function(entry){var version=entry.version,filters=s026ApprovalDetailFilters;return (!filters.id||version.id.toLowerCase().indexOf(filters.id)>=0)&&(!filters.name||version.instructionName.toLowerCase().indexOf(filters.name)>=0)&&(!filters.version||version.version.toLowerCase().indexOf(filters.version)>=0)&&(!filters.iteration||s026InstructionIteration(version).indexOf(filters.iteration.trim())>=0)&&(!filters.difficulty||String(version.difficulty)===filters.difficulty)&&(!filters.props||version.props.toLowerCase().indexOf(filters.props)>=0)&&(!filters.scene||version.scene===filters.scene)&&(!filters.zone||version.zone===filters.zone)&&(!filters.decision||version.decision===filters.decision);}),pageCount=Math.max(1,Math.ceil(filtered.length/s026ApprovalDetailPageSize));s026ApprovalDetailPage=Math.min(s026ApprovalDetailPage,pageCount);
  var pageItems=filtered.slice((s026ApprovalDetailPage-1)*s026ApprovalDetailPageSize,s026ApprovalDetailPage*s026ApprovalDetailPageSize),rows=pageItems.map(function(entry){var version=entry.version,index=entry.index,reason=s026Esc(version.reason||'—'),resultClass='s026-approval-result-cell'+(editable?' has-actions':''),actionCell=editable?'<td class="s026-approval-action-cell"><div class="s026-radio-actions">'+(version.decision==='审批不合格'?'<button class="active-pass" onclick="s026SetDecision('+index+',\'审批合格\')">合格</button>':'<button class="active-fail" onclick="s026OpenReject('+index+')">不合格</button>')+'</div></td>':'';return '<tr><td><span class="s026-code">'+version.id+'</span></td><td>'+s026Esc(version.instructionName)+'</td><td>'+s026Esc(s026InstructionIteration(version))+'</td><td>'+s026Esc(version.scene)+'</td><td>'+s026Esc(version.zone)+'</td><td><span class="s026-code">'+version.version+'</span></td><td class="s026-description-cell">'+s026Esc(version.description)+'</td><td>'+version.difficulty+'</td><td><span class="s026-code">'+s026MirrorValue(version)+'</span></td><td>'+version.target+' h</td><td>'+s026Esc(s026ApprovalProps(version))+'</td><td>'+reason+'</td><td class="'+resultClass+'">'+s026ApprovalDecisionStatus(version.decision)+'</td>'+actionCell+'</tr>';}).join('')||'<tr><td colspan="'+(editable?14:13)+'"><div class="s026-empty">没有匹配的指令版本</div></td></tr>';
  var filters=s026ApprovalDetailFilters,filterHtml='<div class="s026-filter"><div class="s026-field grow"><label>指令 ID</label><input id="s026ApprovalDetailId" value="'+s026Esc(filters.id)+'" placeholder="输入指令 ID"></div><div class="s026-field grow"><label>指令名称</label><input id="s026ApprovalDetailName" value="'+s026Esc(filters.name)+'" placeholder="输入指令名称"></div><div class="s026-field"><label>指令迭代</label><input id="s026ApprovalDetailIteration" value="'+s026Esc(filters.iteration)+'" placeholder="输入指令迭代"></div><div class="s026-field"><label>指令版本号</label><input id="s026ApprovalDetailVersion" value="'+s026Esc(filters.version)+'" placeholder="如 V2"></div><div class="s026-field"><label>难度</label><select id="s026ApprovalDetailDifficulty"><option value="">全部难度</option><option'+s026Selected('1',filters.difficulty)+'>1</option><option'+s026Selected('2',filters.difficulty)+'>2</option><option'+s026Selected('3',filters.difficulty)+'>3</option><option'+s026Selected('4',filters.difficulty)+'>4</option><option'+s026Selected('5',filters.difficulty)+'>5</option></select></div><div class="s026-field grow"><label>道具</label><input id="s026ApprovalDetailProps" value="'+s026Esc(filters.props)+'" placeholder="输入道具关键词"></div><div class="s026-field"><label>场景</label><select id="s026ApprovalDetailScene"><option value="">全部场景</option><option'+s026Selected('家庭',filters.scene)+'>家庭</option><option'+s026Selected('办公',filters.scene)+'>办公</option></select></div><div class="s026-field"><label>工作区</label><select id="s026ApprovalDetailZone"><option value="">全部工作区</option><option'+s026Selected('厨房',filters.zone)+'>厨房</option><option'+s026Selected('客厅',filters.zone)+'>客厅</option><option'+s026Selected('书房',filters.zone)+'>书房</option><option'+s026Selected('阳台',filters.zone)+'>阳台</option></select></div><div class="s026-field"><label>审批结果</label><select id="s026ApprovalDetailDecision">'+(pending?'<option value="待审批">待审批</option>':'<option value="">全部审批结果</option><option value="审批合格"'+s026Selected('审批合格',filters.decision)+'>合格</option><option value="审批不合格"'+s026Selected('审批不合格',filters.decision)+'>不合格</option>')+'</select></div><button class="s026-btn primary" onclick="s026ApplyApprovalDetailFilters()">查询</button><button class="s026-btn" onclick="s026ResetApprovalDetailFilters()">重置</button></div>';
  var pagination='<div class="s026-pagination"><span>共 '+filtered.length+' 条</span><button class="s026-btn" '+(s026ApprovalDetailPage<=1?'disabled':'')+' onclick="s026ChangeApprovalDetailPage('+(s026ApprovalDetailPage-1)+')">‹</button><span>'+s026ApprovalDetailPage+' / '+pageCount+'</span><button class="s026-btn" '+(s026ApprovalDetailPage>=pageCount?'disabled':'')+' onclick="s026ChangeApprovalDetailPage('+(s026ApprovalDetailPage+1)+')">›</button></div>',completeButton=document.getElementById('s026CompleteApprovalHead'),resultHead='<th class="s026-approval-result-cell'+(editable?' has-actions':'')+'">审批结果</th>',actionHead=editable?'<th class="s026-approval-action-cell">操作</th>':'';if(completeButton)completeButton.style.display=editable?'inline-flex':'none';document.getElementById('s026ApprovalDetail').innerHTML=filterHtml+'<div class="s026-table-wrap"><table class="s026-table s026-approval-detail-table"><thead><tr><th>指令 ID</th><th>指令名称</th><th>指令迭代</th><th>场景</th><th>工作区</th><th>指令版本号</th><th>指令描述</th><th>难度</th><th>镜像</th><th>目标采集时长</th><th>道具</th><th>不合格原因</th>'+resultHead+actionHead+'</tr></thead><tbody>'+rows+'</tbody></table></div>'+pagination;
}
function s026ApplyApprovalDetailFilters(){s026ApprovalDetailFilters={id:(document.getElementById('s026ApprovalDetailId').value||'').trim().toLowerCase(),name:(document.getElementById('s026ApprovalDetailName').value||'').trim().toLowerCase(),version:(document.getElementById('s026ApprovalDetailVersion').value||'').trim().toLowerCase(),iteration:document.getElementById('s026ApprovalDetailIteration').value,difficulty:document.getElementById('s026ApprovalDetailDifficulty').value,props:(document.getElementById('s026ApprovalDetailProps').value||'').trim().toLowerCase(),scene:document.getElementById('s026ApprovalDetailScene').value,zone:document.getElementById('s026ApprovalDetailZone').value,decision:document.getElementById('s026ApprovalDetailDecision').value};s026ApprovalDetailPage=1;s026RenderApprovalDetail();}
function s026ResetApprovalDetailFilters(){s026ApprovalDetailFilters={id:'',name:'',version:'',iteration:'',difficulty:'',props:'',scene:'',zone:'',decision:''};s026ApprovalDetailPage=1;s026RenderApprovalDetail();}
function s026ChangeApprovalDetailPage(page){s026ApprovalDetailPage=Math.max(1,page);s026RenderApprovalDetail();}
function s026SetDecision(index,decision){var item=s026State.approvals.find(function(row){return row.id===s026ActiveApproval;}),version=item.versions[index];version.decision=decision;version.reason='';version.rejectionReasons=[];version.rejectionNote='';s026Save();}
function s026OpenReject(index){
  var item=s026State.approvals.find(function(row){return row.id===s026ActiveApproval;}),values=s026RejectValues(item.versions[index]),choices=S026_REJECT_REASONS.map(function(reason){return '<label class="s026-reject-choice"><input class="s026-reject-reason" type="checkbox" value="'+s026Esc(reason)+'"'+(values.reasons.indexOf(reason)>=0?' checked':'')+' onchange="s026UpdateRejectSelection()"><span>'+s026Esc(reason)+'</span></label>';}).join('');
  s026Modal('选择不合格原因','<fieldset class="s026-reject-reasons" aria-describedby="s026RejectError"><legend>不合格原因（必填，可多选）</legend><div class="s026-reject-choices">'+choices+'</div><p class="s026-reject-error" id="s026RejectError" role="alert" hidden>请至少选择一个不合格原因</p></fieldset><div class="s026-field s026-reject-note" id="s026RejectNoteField"><label for="s026RejectNote">自定义说明（选填）</label><textarea id="s026RejectNote" maxlength="50" placeholder="选填，最多 50 字" aria-describedby="s026RejectNoteCount" oninput="s026UpdateRejectNoteCount()">'+s026Esc(values.note)+'</textarea><small class="s026-small" id="s026RejectNoteCount">'+Array.from(values.note).length+' / 50</small></div>','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026ConfirmReject('+index+')">确认</button>');
}
function s026UpdateRejectSelection(){document.getElementById('s026RejectError').hidden=document.querySelectorAll('.s026-reject-reason:checked').length>0;}
function s026UpdateRejectNoteCount(){document.getElementById('s026RejectNoteCount').textContent=Array.from(document.getElementById('s026RejectNote').value).length+' / 50';}
function s026ConfirmReject(index){
  var selected=Array.from(document.querySelectorAll('.s026-reject-reason:checked')).map(function(box){return box.value;}),reasons=S026_REJECT_REASONS.filter(function(reason){return selected.indexOf(reason)>=0;}),note=document.getElementById('s026RejectNote').value.trim();
  if(!reasons.length){document.getElementById('s026RejectError').hidden=false;toast('请至少选择一个不合格原因');return;}if(Array.from(note).length>50){toast('自定义说明最多 50 字');return;}
  var item=s026State.approvals.find(function(row){return row.id===s026ActiveApproval;}),version=item.versions[index];version.decision='审批不合格';version.rejectionReasons=reasons;version.rejectionNote=note;version.reason=reasons.concat(note?[note]:[]).join('；');s026CloseModal();s026Save();
}
function s026CompleteApproval(){var item=s026State.approvals.find(function(row){return row.id===s026ActiveApproval;}),bad=0;item.versions.forEach(function(version){if(version.decision==='审批不合格'){bad+=1;if(!version.reason)version.reason='其他';return;}version.decision='审批合格';version.reason='';var existing=s026State.library.find(function(record){return record.id===version.id;}),record={version:version.version,name:version.name,description:version.description,image:version.image,status:'启用',difficulty:version.difficulty,target:version.target||24,collected:0,props:version.props};if(!existing){existing={id:version.id,name:version.instructionName||version.name,iteration:s026InstructionIteration(version),scene:version.scene,zone:version.zone,status:'启用',collected:0,target:version.target||24,logs:[],versions:[record]};s026State.library.unshift(existing);s026AppendLibraryLog(existing,'新建指令','', '系统');s026AppendLibraryLog(existing,'新建版本',version.version,'系统');s026AppendLibraryLog(existing,'启用版本',version.version,'系统');s026AppendLibraryLog(existing,'启用指令','', '系统');}else if(!existing.versions.some(function(saved){return saved.version===version.version;})){existing.versions.push(record);s026AppendLibraryLog(existing,'新建版本',version.version,'系统');s026AppendLibraryLog(existing,'启用版本',version.version,'系统');}});item.status='审批完成';item.result=bad===0?'全部合格':(bad===item.versions.length?'全部不合格':'部分合格');item.approver='当前演示审批员';item.approvedAt=s026Now();s026Save();window.location.href='/data/instruction-management/approval-tasks';}

function s026QueryLibrary(){s026LibraryFilters={idQuery:(document.getElementById('s026LibraryIdQuery').value||'').trim().toLowerCase(),nameQuery:(document.getElementById('s026LibraryNameQuery').value||'').trim().toLowerCase(),iteration:document.getElementById('s026LibraryIteration').value,scene:document.getElementById('s026LibraryScene').value,zone:document.getElementById('s026LibraryZone').value,status:document.getElementById('s026LibraryStatus').value};s026RenderLibrary();}
function s026RenderLibrary(){var idQuery=s026LibraryFilters.idQuery,nameQuery=s026LibraryFilters.nameQuery,iteration=s026LibraryFilters.iteration,scene=s026LibraryFilters.scene,zone=s026LibraryFilters.zone,status=s026LibraryFilters.status;var items=s026State.library.filter(function(item){return (!idQuery||item.id.toLowerCase().indexOf(idQuery)>=0)&&(!nameQuery||item.name.toLowerCase().indexOf(nameQuery)>=0)&&(!iteration||s026InstructionIteration(item).toLowerCase().indexOf(iteration.trim().toLowerCase())>=0)&&(!scene||item.scene===scene)&&(!zone||item.zone===zone)&&(!status||item.status===status);});document.getElementById('s026LibraryRows').innerHTML=items.length?items.map(function(item){var enabled=item.versions.filter(function(version){return version.status==='启用';}).length;return '<tr><td><span class="s026-code">'+s026PackageDisplayId(item.id)+'</span></td><td><span class="s026-name">'+s026Esc(item.name)+'</span></td><td>'+s026Esc(s026InstructionIteration(item))+'</td><td>'+s026Esc(item.scene)+'</td><td>'+s026Esc(item.zone)+'</td><td>'+item.versions.length+'</td><td>'+enabled+'</td><td>'+s026Status(item.status)+'</td><td><div class="s026-actions"><button class="s026-btn link" onclick="s026OpenLibrary(\''+item.id+'\')">详情</button><button class="s026-btn link" onclick="s026ToggleLibrary(\''+item.id+'\')">'+(item.status==='启用'?'停用':'启用')+'</button></div></td></tr>';}).join(''):'<tr><td colspan="9"><div class="s026-empty">没有匹配的指令</div></td></tr>';}
function s026ResetLibraryFilter(){document.getElementById('s026LibraryIdQuery').value='';document.getElementById('s026LibraryNameQuery').value='';document.getElementById('s026LibraryIteration').value='';document.getElementById('s026LibraryScene').value='';document.getElementById('s026LibraryZone').value='';document.getElementById('s026LibraryStatus').value='';s026LibraryFilters={idQuery:'',nameQuery:'',iteration:'',scene:'',zone:'',status:''};s026RenderLibrary();}
function s026Now(){var now=new Date(),pad=function(value){return String(value).padStart(2,'0');};return now.getFullYear()+'-'+pad(now.getMonth()+1)+'-'+pad(now.getDate())+' '+pad(now.getHours())+':'+pad(now.getMinutes())+':'+pad(now.getSeconds());}
function s026AppendLibraryLog(item,type,object,operator){if(!item.logs)item.logs=[];item.logs.unshift({type:type,object:object||'',operator:operator||'当前演示用户',time:s026Now()});}
function s026ToggleLibrary(id){var item=s026State.library.find(function(row){return row.id===id;}),next=item.status==='启用'?'停用':'启用';item.status=next;s026AppendLibraryLog(item,next+'指令','');s026Save();toast('指令状态已更新，仅影响后续导入');}
function s026OpenLibrary(id){
  var item=s026State.library.find(function(row){return row.id===id;});if(!item)return;
  var cards=item.versions.map(function(version,index){return '<article class="s026-version-card"><div class="s026-version-card-head"><div class="s026-version-card-identity">'+s026Status(version.status)+'<span class="s026-code">'+s026Esc(version.version)+'</span></div><div class="s026-version-card-actions"><button class="s026-btn link" onclick="s026ToggleLibraryVersion(\''+id+'\','+index+')">'+(version.status==='启用'?'停用':'启用')+'</button></div></div><div class="s026-version-details"><div class="s026-version-detail-block"><span>指令描述</span><p>'+s026Esc(version.description||'—')+'</p></div><div class="s026-version-detail-block s026-version-meta-row"><div class="s026-version-meta-item"><span>镜像</span><b class="s026-code">'+s026MirrorValue(version)+'</b></div><div class="s026-version-meta-item"><span>难度</span><b>'+s026Esc(version.difficulty)+'</b></div></div><div class="s026-version-detail-block"><span>道具</span><p>'+s026Esc(version.props||'—')+'</p></div><div class="s026-version-detail-block"><span>采集进度</span>'+s026Progress(version.collected,version.target)+'</div></div></article>';}).join('');
  s026OpenDrawer('指令详情','<div class="s026-version-list">'+cards+'</div>');
}
function s026ToggleLibraryVersion(id,index){var item=s026State.library.find(function(row){return row.id===id;}),version=item.versions[index],next=version.status==='启用'?'停用':'启用';version.status=next;s026AppendLibraryLog(item,next+'版本',version.version);s026Save();s026OpenLibrary(id);}

function s026CurrentProject(){return s026State.projects.find(function(item){return item.id===s026SelectedProject;})||s026State.projects[0];}
function s026SyncProjectMetrics(project){if(!project)return;var onlineScheme=s026State.schemes.find(function(item){return item.projectId===project.id&&item.status==='上线';});project.scheme=onlineScheme?onlineScheme.version:'—';project.instructionCount=s026State.projectInstructions.filter(function(item){return item.projectId===project.id&&item.status==='上线';}).length;var packageIds=s026ProjectPackageIds(project.id);project.packageCount=s026State.packages.filter(function(item){return packageIds.indexOf(item.id)>=0&&item.status==='上线';}).length;var suppliers=s026State.suppliers.filter(function(item){return item.projectId===project.id;});project.supplierCount=suppliers.length;project.enabledSuppliers=suppliers.filter(function(item){return item.status==='启用';}).length;}
function s026SyncAllProjectMetrics(){s026State.projects.forEach(s026SyncProjectMetrics);}
function s026ProjectActions(project){var actions=[];if(project.status==='待发布'){actions.push('<button class="s026-btn link" onclick="s026RequestProjectStatus(\''+project.id+'\',\'上线\',\'发布\')">发布</button>');actions.push('<button class="s026-btn link" onclick="s026RequestProjectDelete(\''+project.id+'\')">删除</button>');}if(project.status==='下线')actions.push('<button class="s026-btn link" onclick="s026RequestProjectStatus(\''+project.id+'\',\'上线\',\'上线\')">上线</button>');if(project.status==='暂停'||project.status==='上线')actions.push('<button class="s026-btn link" onclick="s026RequestProjectStatus(\''+project.id+'\',\'下线\',\'下线\')">下线</button>');return actions.join('')||'—';}
function s026RenderProjectList(){var idQuery=(document.getElementById('s026ProjectIdQuery').value||'').trim().toLowerCase(),nameQuery=(document.getElementById('s026ProjectNameQuery').value||'').trim().toLowerCase(),scene=document.getElementById('s026ProjectScene').value,status=document.getElementById('s026ProjectStatusFilter').value;var items=s026State.projects.filter(function(project){s026SyncProjectMetrics(project);return (!idQuery||project.id.toLowerCase().indexOf(idQuery)>=0)&&(!nameQuery||project.name.toLowerCase().indexOf(nameQuery)>=0)&&(!scene||project.scene===scene)&&(!status||project.status===status);});document.getElementById('s026ProjectRows').innerHTML=items.length?items.map(function(project){return '<tr><td><button class="s026-project-link s026-code" onclick="s026OpenProjectDetail(\''+project.id+'\')">'+project.id+'</button></td><td><button class="s026-project-link" onclick="s026OpenProjectDetail(\''+project.id+'\')">'+s026Esc(project.name)+'</button></td><td>'+s026Esc(project.scene||'—')+'</td><td>'+s026Status(project.status)+'</td><td><span class="s026-code">'+s026Esc(project.scheme||'—')+'</span></td><td>'+project.instructionCount+'</td><td>'+project.packageCount+'</td><td>'+project.enabledSuppliers+' / '+project.supplierCount+'</td><td>'+s026Esc(project.creator||'系统')+'<span class="s026-small">'+project.created+'</span></td><td><div class="s026-actions">'+s026ProjectActions(project)+'</div></td></tr>';}).join(''):'<tr><td colspan="10"><div class="s026-empty">没有匹配的采集项目</div></td></tr>';}
function s026ResetProjectFilter(){document.getElementById('s026ProjectIdQuery').value='';document.getElementById('s026ProjectNameQuery').value='';document.getElementById('s026ProjectScene').value='';document.getElementById('s026ProjectStatusFilter').value='';s026RenderProjectList();}
function s026OpenProjectDetail(id){window.location.href='/data/collection-projects/detail?id='+encodeURIComponent(id);}
function s026RenderProjects(){var project=s026CurrentProject();if(!project)return;s026SyncProjectMetrics(project);if(S026_PAGE_MODE==='project-detail')document.querySelector('.s026-head h1').textContent='采集项目 / '+project.name;document.getElementById('s026ProjectTitle').textContent=project.name;document.getElementById('s026ProjectMeta').textContent=project.id+' · '+(project.scene||'—')+' · '+(project.creator||'系统')+' 创建于 '+project.created;document.getElementById('s026ProjectStatus').innerHTML=s026Status(project.status);var edgeButton=document.getElementById('s026ProjectEdgeButton'),hasActive=s026ProjectPackageIds(project.id).indexOf(s026State.edge.activePackage)>=0;edgeButton.disabled=project.status==='下线'&&!hasActive;edgeButton.title=project.status==='下线'&&!hasActive?'下线项目不可关联新任务':'';s026RenderSchemes();s026RenderProjectInstructions();s026RenderProjectPackages();s026RenderSuppliers();s026RenderMonitor();}
function s026OpenEdgeApp(){var project=s026CurrentProject(),hasActive=!!s026State.edge.activePackage&&s026State.edge.projectId===project.id&&s026ProjectPackageIds(project.id).indexOf(s026State.edge.activePackage)>=0;if(project.status==='下线'&&!hasActive){toast('下线项目不可关联新任务');return;}window.location.href='/data/edge-collection?project='+encodeURIComponent(s026SelectedProject);}
function s026OpenProjectCreate(){s026Modal('新建采集项目','<div class="s026-form-grid"><div class="s026-field"><label>场景</label><select id="s026NewProjectScene"><option value="">请选择场景</option><option>家庭</option><option>办公</option></select></div><div class="s026-field"><label>采集项目名称</label><input id="s026NewProjectName" maxlength="100" placeholder="必填，1 至 100 字符，全平台唯一"></div></div>','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026CreateProject()">创建</button>');}
function s026CreateProject(){var name=document.getElementById('s026NewProjectName').value.trim(),scene=document.getElementById('s026NewProjectScene').value;if(!scene){toast('请选择场景');return;}if(!name){toast('请输入采集项目名称');return;}if(name.length>100){toast('采集项目名称不能超过 100 字符');return;}if(s026State.projects.some(function(item){return item.name===name;})){toast('采集项目名称已存在');return;}var maxNumber=Math.max.apply(null,s026State.projects.map(function(item){return Number(item.id.replace(/^CP26/,''))||0;})),id='CP26'+String(maxNumber+1).padStart(4,'0');s026State.projects.unshift({id:id,name:name,scene:scene,status:'待发布',scheme:'—',threshold:2,instructionCount:0,packageCount:0,supplierCount:0,enabledSuppliers:0,creator:'当前演示用户',created:s026Now()});s026SelectedProject=id;s026CloseModal();s026Save();toast('采集项目已创建');}
function s026RequestProjectStatus(id,next,label){s026Modal('确认'+label,'确认将采集项目 <b>'+s026Esc(id)+'</b> '+label+'？','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026SetProjectStatus(\''+id+'\',\''+next+'\',\''+label+'\')">确认'+label+'</button>');}
function s026SetProjectStatus(id,next,label){var project=s026State.projects.find(function(item){return item.id===id;});if(!project)return;project.status=next;s026CloseModal();s026Save();toast('采集项目已'+label);}
function s026RequestProjectDelete(id){s026Modal('确认删除','仅待发布项目支持删除。确认删除采集项目 <b>'+s026Esc(id)+'</b>？','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn danger" onclick="s026DeleteProject(\''+id+'\')">确认删除</button>');}
function s026DeleteProject(id){var project=s026State.projects.find(function(item){return item.id===id;});if(!project||project.status!=='待发布')return;s026State.projects=s026State.projects.filter(function(item){return item.id!==id;});s026State.schemes=s026State.schemes.filter(function(item){return item.projectId!==id;});s026State.projectInstructions=s026State.projectInstructions.filter(function(item){return item.projectId!==id;});s026State.projectPackages=s026State.projectPackages.filter(function(item){return item.projectId!==id;});s026State.suppliers=s026State.suppliers.filter(function(item){return item.projectId!==id;});s026SelectedProject=(s026State.projects[0]||{}).id;s026CloseModal();s026Save();toast('待发布采集项目已删除');}

function s026SchemeForm(item){return '<div class="s026-form-grid"><div class="s026-field"><label>方案版本</label><input value="'+s026Esc(item.version)+'" disabled></div><div class="s026-field"><label>每日允许跳过次数</label><input id="s026SchemeSkipLimit" type="number" min="0" step="1" value="'+item.skipLimit+'"></div><div class="s026-field"><label>单条指令采集条数</label><input id="s026SchemePerInstruction" type="number" min="1" step="1" value="'+item.perInstruction+'"></div><div class="s026-field"><label>单房源重复采集次数</label><input id="s026SchemePerHouse" type="number" min="1" step="1" value="'+item.perHouse+'"></div></div>';}
function s026ReadSchemeConfig(){var skip=Number(document.getElementById('s026SchemeSkipLimit').value),perInstruction=Number(document.getElementById('s026SchemePerInstruction').value),perHouse=Number(document.getElementById('s026SchemePerHouse').value);if(!Number.isInteger(skip)||skip<0||!Number.isInteger(perInstruction)||perInstruction<1||!Number.isInteger(perHouse)||perHouse<1){toast('请填写有效的方案配置');return null;}return {skipLimit:skip,perInstruction:perInstruction,perHouse:perHouse};}
function s026RenderSchemes(){var projectId=s026CurrentProject().id,rows=s026State.schemes.filter(function(item){return item.projectId===projectId;}).map(function(item){var actions=[];if(item.status==='待发布')actions.push('<button class="s026-btn link" onclick="s026OpenSchemeEdit(\''+item.version+'\')">编辑</button><button class="s026-btn link" onclick="s026PublishScheme(\''+item.version+'\')">发布</button><button class="s026-btn link" onclick="s026DeleteScheme(\''+item.version+'\')">删除</button>');if(item.status==='下线')actions.push('<button class="s026-btn link" onclick="s026SetSchemeStatus(\''+item.version+'\',\'上线\')">上线</button>');if(item.status==='上线')actions.push('<button class="s026-btn link" onclick="s026SetSchemeStatus(\''+item.version+'\',\'下线\')">下线</button>');return '<tr><td><span class="s026-code">'+item.version+'</span></td><td>'+s026Status(item.status)+'</td><td>每日跳过 '+item.skipLimit+' 次 · 单条 '+item.perInstruction+' 条 · 单房源 '+item.perHouse+' 次</td><td>'+item.created+'</td><td>'+(item.published||'—')+'</td><td><div class="s026-actions">'+actions.join('')+'</div></td></tr>';}).join('');document.getElementById('s026SchemeTable').innerHTML='<div class="s026-table-wrap"><table class="s026-table"><thead><tr><th>方案版本</th><th>状态</th><th>方案配置</th><th>创建时间</th><th>发布时间</th><th>操作</th></tr></thead><tbody>'+(rows||'<tr><td colspan="6"><div class="s026-empty">当前项目尚无采集方案</div></td></tr>')+'</tbody></table></div>';}
function s026OpenSchemeCreate(){var projectId=s026CurrentProject().id,schemes=s026State.schemes.filter(function(item){return item.projectId===projectId;});if(schemes.some(function(item){return item.status==='待发布';})){toast('已有待发布方案，无法重复创建');return;}var next=schemes.length?Math.max.apply(null,schemes.map(function(item){return Number(item.version.slice(1));}))+1:1,draft={version:'V'+next,skipLimit:30,perInstruction:1,perHouse:3};s026Modal('新建采集方案',s026SchemeForm(draft),'<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026CreateScheme(\''+draft.version+'\')">创建</button>');}
function s026CreateScheme(version){var config=s026ReadSchemeConfig();if(!config)return;s026State.schemes.unshift({projectId:s026CurrentProject().id,version:version,status:'待发布',skipLimit:config.skipLimit,perInstruction:config.perInstruction,perHouse:config.perHouse,created:s026Now(),published:''});s026CloseModal();s026Save();toast('已创建 '+version+' 待发布方案');}
function s026OpenSchemeEdit(version){var item=s026State.schemes.find(function(row){return row.projectId===s026CurrentProject().id&&row.version===version;});if(!item||item.status!=='待发布')return;s026Modal('编辑采集方案 '+version,s026SchemeForm(item),'<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026SaveScheme(\''+version+'\')">保存</button>');}
function s026SaveScheme(version){var config=s026ReadSchemeConfig(),item=s026State.schemes.find(function(row){return row.projectId===s026CurrentProject().id&&row.version===version;});if(!config||!item||item.status!=='待发布')return;item.skipLimit=config.skipLimit;item.perInstruction=config.perInstruction;item.perHouse=config.perHouse;s026CloseModal();s026Save();toast('方案配置已保存');}
function s026PublishScheme(version){s026SetSchemeStatus(version,'上线');toast('方案已发布；未领取实例将刷新为新版本');}
function s026SetSchemeStatus(version,next){var projectId=s026CurrentProject().id,target=s026State.schemes.find(function(item){return item.projectId===projectId&&item.version===version;});if(!target)return;if(next==='上线')s026State.schemes.forEach(function(item){if(item.projectId===projectId&&item.status==='上线')item.status='下线';});target.status=next;if(next==='上线')target.published=s026Now();var project=s026CurrentProject();if(project.status==='待发布'&&next==='上线')project.status='上线';s026Save();}
function s026DeleteScheme(version){var projectId=s026CurrentProject().id,target=s026State.schemes.find(function(item){return item.projectId===projectId&&item.version===version;});if(!target||target.status!=='待发布')return;s026State.schemes=s026State.schemes.filter(function(item){return item.projectId!==projectId||item.version!==version;});s026Save();toast('待发布方案已删除');}

function s026RenderProjectInstructions(){var projectId=s026CurrentProject().id,zone=document.getElementById('s026ProjectInstructionZone').value,idQuery=(document.getElementById('s026ProjectInstructionId').value||'').trim().toLowerCase(),versionQuery=(document.getElementById('s026ProjectInstructionVersion').value||'').trim().toLowerCase(),descriptionQuery=(document.getElementById('s026ProjectInstructionDescription').value||'').trim().toLowerCase(),status=document.getElementById('s026ProjectInstructionStatus').value,items=s026State.projectInstructions.filter(function(item){return item.projectId===projectId&&(!zone||item.zone===zone)&&(!idQuery||item.id.toLowerCase().indexOf(idQuery)>=0)&&(!versionQuery||item.version.toLowerCase().indexOf(versionQuery)>=0)&&(!descriptionQuery||(item.description||'').toLowerCase().indexOf(descriptionQuery)>=0)&&(!status||item.status===status);});var rows=items.map(function(item){return '<tr><td>'+s026Esc(item.zone)+'</td><td><span class="s026-code">'+item.id+' '+item.version+'</span><span class="s026-small s026-name">'+s026Esc(item.name)+'</span></td><td>'+s026Esc(item.description||'—')+'</td><td>'+s026Esc(item.props)+'</td><td>'+s026Esc(item.difficulty||'—')+'</td><td>'+s026Status(item.status)+'</td><td><input class="s026-inline-input" type="number" min="0.1" step="0.1" value="'+item.target+'" onchange="s026UpdateProjectInstructionNumber(\''+item.key+'\',\'target\',this.value)"> h</td><td>'+s026Progress(item.collected,item.target)+'</td><td><input class="s026-inline-input" type="number" min="0" step="0.5" value="'+item.threshold+'" onchange="s026UpdateProjectInstructionNumber(\''+item.key+'\',\'threshold\',this.value)"> h</td><td>'+s026Esc(s026ProjectInstructionPackageNames(projectId,item.key))+'</td><td>'+s026Esc(item.importer||'系统')+'</td><td>'+s026Esc(item.importedAt||'—')+'</td><td><button class="s026-btn link" onclick="s026ToggleProjectInstruction(\''+item.key+'\')">'+(item.status==='下线'?'上线':'下线')+'</button></td></tr>';}).join('');document.getElementById('s026ProjectInstructionTable').innerHTML='<div class="s026-table-wrap"><table class="s026-table" style="min-width:2200px"><thead><tr><th>工作区</th><th>采集指令版本</th><th>指令描述</th><th>道具</th><th>难度</th><th>状态</th><th>目标采集时长</th><th>采集进度</th><th>暂停阈值</th><th>所属指令包</th><th>导入人</th><th>导入时间</th><th>操作</th></tr></thead><tbody>'+(rows||'<tr><td colspan="13"><div class="s026-empty">没有匹配的采集指令</div></td></tr>')+'</tbody></table></div>';}
function s026ResetProjectInstructionFilters(){document.getElementById('s026ProjectInstructionZone').value='';document.getElementById('s026ProjectInstructionId').value='';document.getElementById('s026ProjectInstructionVersion').value='';document.getElementById('s026ProjectInstructionDescription').value='';document.getElementById('s026ProjectInstructionStatus').value='';s026RenderProjectInstructions();}
function s026UpdateProjectInstructionNumber(key,field,value){var projectId=s026CurrentProject().id,item=s026State.projectInstructions.find(function(row){return row.projectId===projectId&&row.key===key;}),number=Number(value);if(!item||!Number.isFinite(number)||(field==='target'&&number<=0)||(field==='threshold'&&number<0)){toast('请输入有效数值');s026RenderProjectInstructions();return;}item[field]=number;s026Save();toast(field==='target'?'目标采集时长已更新':'暂停阈值已更新');}
function s026ToggleProjectInstruction(key){var projectId=s026CurrentProject().id,item=s026State.projectInstructions.find(function(row){return row.projectId===projectId&&row.key===key;});item.status=item.status==='下线'?'上线':'下线';s026Save();}
function s026OpenImportInstructions(){var projectId=s026CurrentProject().id,imported=s026State.projectInstructions.filter(function(item){return item.projectId===projectId;}).map(function(item){return item.key;}),choices=[];s026State.library.forEach(function(item){item.versions.forEach(function(version){var key=item.id+'-'+version.version,disabled=item.status!=='启用'||version.status!=='启用'||imported.indexOf(key)>=0;choices.push('<label class="s026-choice-row s026-import-row" data-zone="'+s026Esc(item.zone)+'" data-id="'+s026Esc(item.id)+'" data-name="'+s026Esc(item.name)+'" data-version="'+s026Esc(version.version)+'"><input class="s026-import-choice" type="checkbox" value="'+key+'" '+(disabled?'disabled':'')+'><span class="s026-choice-content"><b>'+item.id+' '+version.version+' · '+s026Esc(item.name)+'</b><span>指令迭代：'+s026InstructionIteration()+' · 指令描述：'+s026Esc(version.description||'—')+'</span><span>'+item.scene+' / '+item.zone+' · 道具：'+s026Esc(version.props)+'</span></span>'+(imported.indexOf(key)>=0?s026Status('已导入'):s026Status(version.status))+'</label>');});});var filters='<div class="s026-filter"><div class="s026-field"><label>工作区</label><select id="s026ImportZone"><option value="">全部工作区</option><option>厨房</option><option>客厅</option><option>书房</option><option>办公区</option></select></div><div class="s026-field grow"><label>指令 ID</label><input id="s026ImportId" placeholder="输入指令 ID"></div><div class="s026-field grow"><label>指令名称</label><input id="s026ImportName" placeholder="输入指令名称"></div><div class="s026-field"><label>指令版本号</label><input id="s026ImportVersion" placeholder="如 V2"></div><button class="s026-btn primary" onclick="s026FilterImport()">查询</button><button class="s026-btn" onclick="s026ResetImportFilters()">重置</button></div>';s026Modal('导入指令版本',filters+'<div id="s026ImportChoices" class="s026-choice-list">'+choices.join('')+'</div>','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026ImportInstructions()">导入所选</button>',true);}
function s026FilterImport(){var zone=document.getElementById('s026ImportZone').value,idQuery=(document.getElementById('s026ImportId').value||'').trim().toLowerCase(),nameQuery=(document.getElementById('s026ImportName').value||'').trim().toLowerCase(),versionQuery=(document.getElementById('s026ImportVersion').value||'').trim().toLowerCase();document.querySelectorAll('.s026-import-row').forEach(function(row){var show=(!zone||row.dataset.zone===zone)&&(!idQuery||row.dataset.id.toLowerCase().indexOf(idQuery)>=0)&&(!nameQuery||row.dataset.name.toLowerCase().indexOf(nameQuery)>=0)&&(!versionQuery||row.dataset.version.toLowerCase().indexOf(versionQuery)>=0);row.style.display=show?'flex':'none';});}
function s026ResetImportFilters(){document.getElementById('s026ImportZone').value='';document.getElementById('s026ImportId').value='';document.getElementById('s026ImportName').value='';document.getElementById('s026ImportVersion').value='';s026FilterImport();}
function s026ImportInstructions(){var keys=Array.from(document.querySelectorAll('.s026-import-choice:checked')).map(function(box){return box.value;}),project=s026CurrentProject();if(!keys.length){toast('请至少选择一个可导入版本');return;}keys.forEach(function(key){var parts=key.split('-'),id=parts[0],version=parts.slice(1).join('-'),instruction=s026State.library.find(function(item){return item.id===id;}),record=instruction.versions.find(function(item){return item.version===version;});s026State.projectInstructions.push({projectId:project.id,key:key,id:id,version:version,name:record.name,description:record.description,scene:instruction.scene,zone:instruction.zone,props:record.props,difficulty:record.difficulty,status:'上线',application:'启用',target:record.target,collected:0,threshold:project.threshold,package:'',importer:'当前演示用户',importedAt:s026Now()});});s026CloseModal();s026Save();toast('已导入 '+keys.length+' 个采集指令版本');}

var s026DraggedIndex=-1;

function s026LibraryVersionRecord(key){
  var split=key.lastIndexOf('-'),id=key.slice(0,split),versionNumber=key.slice(split+1),instruction=s026State.library.find(function(item){return item.id===id;}),version=instruction&&instruction.versions.find(function(item){return item.version===versionNumber;});
  if(!instruction||!version)return null;
  return {key:key,id:id,version:version.version,instructionName:instruction.name,iteration:s026InstructionIteration(instruction),name:version.name,description:version.description||'—',difficulty:version.difficulty||'—',props:version.props||'—',scene:instruction.scene,zone:instruction.zone,status:instruction.status==='启用'&&version.status==='启用'?'启用':'停用',target:version.target||24,collected:version.collected||0,mirror:s026MirrorValue(version)};
}
function s026ProjectPackageIds(projectId){return s026State.projectPackages.filter(function(item){return item.projectId===projectId;}).map(function(item){return item.packageId;});}
function s026ProjectInstructionPackageNames(projectId,key){var owner=s026PlanPackageOwner(projectId,key);return owner?owner.packageId:'未编入';}
function s026PackageActions(item){
  var actions=[];
  if(item.status==='待发布'){
    actions.push('<button class="s026-btn link" onclick="s026RequestPackageStatus(\''+item.id+'\',\'上线\',\'发布\')">发布</button>');
    actions.push('<button class="s026-btn link" onclick="s026RequestPackageDelete(\''+item.id+'\')">删除</button>');
  }
  if(item.status==='下线')actions.push('<button class="s026-btn link" onclick="s026RequestPackageStatus(\''+item.id+'\',\'上线\',\'上线\')">上线</button>');
  if(item.status==='上线')actions.push('<button class="s026-btn link" onclick="s026RequestPackageStatus(\''+item.id+'\',\'下线\',\'下线\')">下线</button>');
  return actions.join('');
}
function s026PackageDisplayId(id){return String(id||'').replace(/^CIP/,'');}
function s026QueryPackageManagement(){s026PackageManagementFilters={idQuery:(document.getElementById('s026GlobalPackageIdQuery').value||'').trim().toLowerCase(),nameQuery:(document.getElementById('s026GlobalPackageNameQuery').value||'').trim().toLowerCase(),scene:document.getElementById('s026GlobalPackageScene').value,zone:document.getElementById('s026GlobalPackageZone').value,status:document.getElementById('s026GlobalPackageStatus').value};s026RenderPackageManagement();}
function s026RenderPackageManagement(){
  var idQuery=s026PackageManagementFilters.idQuery,nameQuery=s026PackageManagementFilters.nameQuery,scene=s026PackageManagementFilters.scene,zone=s026PackageManagementFilters.zone,status=s026PackageManagementFilters.status;
  var items=s026State.packages.filter(function(item){return (!idQuery||item.id.toLowerCase().indexOf(idQuery)>=0)&&(!nameQuery||item.name.toLowerCase().indexOf(nameQuery)>=0)&&(!scene||item.scene===scene)&&(!zone||item.zone===zone)&&(!status||item.status===status);});
  document.getElementById('s026GlobalPackageRows').innerHTML=items.length?items.map(function(item){return '<tr><td><button class="s026-project-link s026-code" onclick="s026OpenPackageDetail(\''+item.id+'\')">'+s026PackageDisplayId(item.id)+'</button></td><td><button class="s026-project-link s026-name" onclick="s026OpenPackageDetail(\''+item.id+'\')">'+s026Esc(item.name||'待填写')+'</button></td><td>'+s026Esc(item.scene||'—')+'</td><td>'+s026Esc(item.zone||'—')+'</td><td>'+s026Esc(s026PackageProps(item))+'</td><td>'+s026Status(item.status)+'</td><td>'+item.keys.length+'</td><td><div class="s026-actions">'+s026PackageActions(item)+'</div></td></tr>';}).join(''):'<tr><td colspan="8"><div class="s026-empty">没有匹配的指令包</div></td></tr>';
}
function s026ResetGlobalPackageFilters(){
  document.getElementById('s026GlobalPackageIdQuery').value='';document.getElementById('s026GlobalPackageNameQuery').value='';document.getElementById('s026GlobalPackageScene').value='';document.getElementById('s026GlobalPackageZone').value='';document.getElementById('s026GlobalPackageStatus').value='';s026PackageManagementFilters={idQuery:'',nameQuery:'',scene:'',zone:'',status:''};s026RenderPackageManagement();
}
function s026OpenPackageCreate(){s026CreatePackage();}
function s026CreatePackage(){
  var prefix='CIP260908',numbers=s026State.packages.filter(function(item){return item.id.indexOf(prefix)===0;}).map(function(item){return Number(item.id.slice(prefix.length))||0;}),next=numbers.length?Math.max.apply(null,numbers)+1:1,id=prefix+String(next).padStart(4,'0'),now=s026Now();
  s026State.packages.unshift({id:id,name:'',scene:'',zone:'',status:'待发布',configured:false,keys:[],creator:'当前演示用户',created:now,updated:now});
  s026Save();window.location.href='/data/instruction-packages/detail?id='+encodeURIComponent(id);
}
function s026OpenPackageDetail(id){window.location.href='/data/instruction-packages/detail?id='+encodeURIComponent(id);}
function s026ActivePackageRecord(){var requested=S026_PAGE_MODE==='package-detail'?new URLSearchParams(window.location.search).get('id'):'';var id=requested||s026ActivePackage||(s026State.packages[0]||{}).id;s026ActivePackage=id;return s026State.packages.find(function(item){return item.id===id;})||s026State.packages[0];}
function s026PackageConfigured(item){return !!(item&&item.configured!==false&&item.name&&item.scene&&item.zone);}
function s026PackagePublished(item){return !!(item&&item.status!=='待发布');}
function s026PackageVersionOffline(item,key){return !!(item&&(item.offlineKeys||[]).indexOf(key)>=0);}
function s026PackageVersionPending(item,key){return !!(item&&(item.pendingKeys||[]).indexOf(key)>=0);}
function s026PackageVersionState(item,key){return s026PackageVersionPending(item,key)?'待发布':(s026PackageVersionOffline(item,key)?'下线':'上线');}
function s026PackageProps(item){var props=[];(item.keys||[]).forEach(function(key){if(s026PackageVersionOffline(item,key))return;var record=s026LibraryVersionRecord(key);if(!record)return;String(record.props||'').split(/[、，,；;\n]/).forEach(function(value){value=value.trim();if(value&&value!=='—'&&props.indexOf(value)<0)props.push(value);});});return props.join('、')||'—';}
function s026TogglePackageVersion(key){var item=s026ActivePackageRecord();if(!s026PackagePublished(item)||item.keys.indexOf(key)<0||s026PackageVersionPending(item,key)||s026PackageReorderMode)return;var offline=s026PackageVersionOffline(item,key);item.offlineKeys=(item.offlineKeys||[]).filter(function(value){return value!==key;});if(!offline)item.offlineKeys.push(key);item.updated=s026Now();s026Save();toast(offline?'指令版本已上线':'指令版本已下线');}
function s026PublishPackageVersion(key){var item=s026ActivePackageRecord();if(!s026PackagePublished(item)||item.keys.indexOf(key)<0||!s026PackageVersionPending(item,key)||s026PackageReorderMode)return;item.pendingKeys=item.pendingKeys.filter(function(value){return value!==key;});item.offlineKeys=(item.offlineKeys||[]).filter(function(value){return value!==key;});item.updated=s026Now();s026Save();toast('指令版本已发布');}
function s026PackageVersionActions(item,key){
  var disabled=s026PackageReorderMode?' disabled':'',pending=s026PackageVersionPending(item,key),published=s026PackagePublished(item);
  function button(action,label){return '<button class="s026-btn link"'+disabled+' onclick="'+action+'(\''+key+'\')">'+label+'</button>';}
  if(!published)return button('s026RemoveFromPackage','删除');
  if(pending)return button('s026PublishPackageVersion','发布')+button('s026RemoveFromPackage','删除');
  return button('s026TogglePackageVersion',s026PackageVersionOffline(item,key)?'上线':'下线');
}
function s026RenderPackageDetail(){
  var item=s026ActivePackageRecord();if(!item)return;
  if(S026_PAGE_MODE==='package-detail'){document.querySelector('.s026-head h1').textContent='指令包详情';document.querySelector('.s026-head p').textContent='';document.getElementById('s026DetailStatus').innerHTML=s026Status(item.status);}
  var configured=s026PackageConfigured(item),published=s026PackagePublished(item),nameInput=document.getElementById('s026PackageBaseName'),sceneInput=document.getElementById('s026PackageBaseScene'),zoneInput=document.getElementById('s026PackageBaseZone');
  var statusHeader=document.getElementById('s026PackageVersionStatusHeader');if(statusHeader)statusHeader.hidden=!published;
  if(nameInput){nameInput.value=item.name||'';sceneInput.value=item.scene||'';zoneInput.value=item.zone||'';sceneInput.disabled=published;zoneInput.disabled=published;}
  var publishButton=document.getElementById('s026PackagePublishButton');if(publishButton){publishButton.style.display=item.status==='待发布'?'inline-flex':'none';publishButton.disabled=!configured||!item.keys.length;}
  var importButton=document.getElementById('s026PackageImportButton');if(importButton){importButton.disabled=!configured;importButton.title=configured?'':'请先填写完整基础信息';}
  var reorderButton=document.getElementById('s026PackageReorderButton');if(reorderButton){reorderButton.textContent=s026PackageReorderMode?'保存':'调整顺序';reorderButton.disabled=!configured||item.keys.length<2;}
  var order=s026PackageReorderMode?s026PackageDraftOrder:item.keys,filters=s026PackageDetailFilters,rows=order.map(function(key,index){return {key:key,index:index,record:s026LibraryVersionRecord(key)};}).filter(function(entry){var record=entry.record;if(!record)return false;return (!filters.idQuery||record.id.toLowerCase().indexOf(filters.idQuery)>=0)&&(!filters.versionQuery||record.version.toLowerCase().indexOf(filters.versionQuery)>=0)&&(!filters.instructionNameQuery||record.instructionName.toLowerCase().indexOf(filters.instructionNameQuery)>=0)&&(!filters.iteration||record.iteration.indexOf(filters.iteration.trim())>=0)&&(!filters.difficulty||String(record.difficulty)===filters.difficulty)&&(!filters.propsQuery||record.props.toLowerCase().indexOf(filters.propsQuery)>=0);}).map(function(entry){var key=entry.key,index=entry.index,record=entry.record,drag=s026PackageReorderMode?' draggable="true" ondragstart="s026DragStart('+index+')" ondragover="event.preventDefault()" ondrop="s026Drop('+index+')"':'';return '<tr'+drag+'><td class="s026-drag '+(s026PackageReorderMode?'':'disabled')+'">'+(s026PackageReorderMode?'⋮⋮ ':'')+(index+1)+'</td><td><span class="s026-code">'+record.id+'</span></td><td><span class="s026-name">'+s026Esc(record.instructionName)+'</span></td><td>'+record.iteration+'</td><td><span class="s026-code">'+record.version+'</span></td><td class="s026-description-cell">'+s026Esc(record.description)+'</td><td>'+s026Esc(record.difficulty)+'</td><td>'+s026Esc(record.mirror)+'</td><td>'+s026Esc(record.props)+'</td>'+(published?'<td>'+s026Status(s026PackageVersionState(item,key))+'</td>':'')+'<td><div class="s026-actions">'+s026PackageVersionActions(item,key)+'</div></td></tr>';}).join('');
  document.getElementById('s026PackageDetailRows').innerHTML=rows||'<tr><td colspan="'+(published?11:10)+'"><div class="s026-empty">尚未导入指令版本</div></td></tr>';
}
function s026SavePackageBase(){var item=s026ActivePackageRecord(),name=document.getElementById('s026PackageBaseName').value.trim(),scene=document.getElementById('s026PackageBaseScene').value,zone=document.getElementById('s026PackageBaseZone').value,published=s026PackagePublished(item);if(!name||name.length>100){toast('请输入 1 至 100 字符的指令包名称');return;}if(!published&&(!scene||!zone)){toast('请选择场景和工作区');return;}if(published){scene=item.scene;zone=item.zone;}var values={name:name,scene:scene,zone:zone},scopeChanged=item.scene&&item.zone&&(item.scene!==scene||item.zone!==zone);if(scopeChanged&&item.keys.length){s026PendingPackageBase=values;s026Modal('更改指令包范围','修改场景或工作区后，已导入的 <b>'+item.keys.length+'</b> 条指令将被删除。是否继续？','<button class="s026-btn" onclick="s026CancelPackageBaseChange()">取消</button><button class="s026-btn danger" onclick="s026ConfirmPackageBaseChange()">删除并保存</button>');return;}s026ApplyPackageBase(values,false);}
function s026ApplyPackageBase(values,clearKeys){var item=s026ActivePackageRecord();item.name=values.name;item.scene=values.scene;item.zone=values.zone;item.configured=true;if(clearKeys)item.keys=[];item.updated=s026Now();s026PackageReorderMode=false;s026PackageDraftOrder=[];s026CloseModal();s026Save();toast(clearKeys?'基础信息已保存，已导入指令已删除':'基础信息已保存');}
function s026ConfirmPackageBaseChange(){if(!s026PendingPackageBase)return;var values=s026PendingPackageBase;s026PendingPackageBase=null;s026ApplyPackageBase(values,true);}
function s026QueryPackageDetail(){s026PackageDetailFilters={idQuery:(document.getElementById('s026PackageDetailIdQuery').value||'').trim().toLowerCase(),versionQuery:(document.getElementById('s026PackageDetailVersionQuery').value||'').trim().toLowerCase(),instructionNameQuery:(document.getElementById('s026PackageDetailInstructionNameQuery').value||'').trim().toLowerCase(),iteration:document.getElementById('s026PackageDetailIteration').value,difficulty:document.getElementById('s026PackageDetailDifficulty').value,propsQuery:(document.getElementById('s026PackageDetailPropsQuery').value||'').trim().toLowerCase()};s026RenderPackageDetail();}
function s026ResetPackageDetailFilters(){document.getElementById('s026PackageDetailIdQuery').value='';document.getElementById('s026PackageDetailVersionQuery').value='';document.getElementById('s026PackageDetailInstructionNameQuery').value='';document.getElementById('s026PackageDetailIteration').value='';document.getElementById('s026PackageDetailDifficulty').value='';document.getElementById('s026PackageDetailPropsQuery').value='';s026PackageDetailFilters={idQuery:'',versionQuery:'',instructionNameQuery:'',iteration:'',difficulty:'',propsQuery:''};s026RenderPackageDetail();}
function s026OpenPackageRename(){var item=s026ActivePackageRecord();s026Modal('编辑指令包名称','<div class="s026-field"><label>指令包名称</label><input id="s026PackageDetailName" maxlength="100" value="'+s026Esc(item.name)+'"></div>','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026SavePackageName()">保存</button>');}
function s026SavePackageName(){var item=s026ActivePackageRecord(),name=document.getElementById('s026PackageDetailName').value.trim();if(!name||name.length>100){toast('请输入 1 至 100 字符的指令包名称');return;}item.name=name;item.updated=s026Now();s026CloseModal();s026Save();toast('指令包名称已保存');}
function s026OpenPackageImport(){
  var item=s026ActivePackageRecord(),rows=[];if(!s026PackageConfigured(item)){toast('请先填写完整基础信息');return;}
  s026State.library.filter(function(instruction){return instruction.scene===item.scene&&instruction.zone===item.zone;}).forEach(function(instruction){instruction.versions.forEach(function(version){var key=instruction.id+'-'+version.version,imported=item.keys.indexOf(key)>=0;rows.push('<tr class="s026-package-candidate" data-id="'+instruction.id+'" data-version="'+s026Esc(version.version)+'" data-name="'+s026Esc(instruction.name)+'" data-iteration="'+s026Esc(s026InstructionIteration(instruction))+'" data-difficulty="'+s026Esc(version.difficulty)+'" data-props="'+s026Esc(version.props)+'"><td><label><input class="s026-package-choice" type="checkbox" value="'+key+'" '+(imported?'disabled':'')+' onchange="s026TogglePackageCandidate(this)"> <span class="s026-package-select-state'+(imported?' imported':'')+'">'+(imported?'已导入':'选中')+'</span></label></td><td><span class="s026-code">'+instruction.id+'</span></td><td>'+s026Esc(instruction.name)+'</td><td>'+s026Esc(s026InstructionIteration(instruction))+'</td><td><span class="s026-code">'+s026Esc(version.version)+'</span></td><td class="s026-description-cell">'+s026Esc(version.description||'—')+'</td><td>'+s026Esc(version.difficulty||'—')+'</td><td>'+s026Esc(version.props||'—')+'</td></tr>');});});
  var filters='<div class="s026-filter"><div class="s026-field grow"><label>道具</label><input id="s026PackageCandidateProps" placeholder="输入道具关键词"></div><div class="s026-field grow"><label>指令 ID</label><input id="s026PackageCandidateId" placeholder="输入指令 ID"></div><div class="s026-field grow"><label>指令名称</label><input id="s026PackageCandidateName" placeholder="输入指令名称"></div><div class="s026-field"><label>指令迭代</label><input id="s026PackageCandidateIteration" placeholder="输入指令迭代"></div><div class="s026-field"><label>指令版本号</label><input id="s026PackageCandidateVersion" placeholder="如 V2"></div><div class="s026-field"><label>难度</label><select id="s026PackageCandidateDifficulty"><option value="">全部难度</option><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select></div><button class="s026-btn primary" onclick="s026FilterPackageCandidates()">查询</button><button class="s026-btn" onclick="s026ResetPackageCandidateFilters()">重置</button></div>';
  s026Modal('导入指令',filters+'<div class="s026-table-wrap"><table class="s026-table" style="min-width:1250px"><thead><tr><th>操作</th><th>指令 ID</th><th>指令名称</th><th>指令迭代</th><th>指令版本号</th><th>指令描述</th><th>指令难度</th><th>道具</th></tr></thead><tbody id="s026PackageCandidates">'+(rows.join('')||'<tr><td colspan="8"><div class="s026-empty">当前场景与工作区暂无可导入版本</div></td></tr>')+'</tbody></table></div>','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026ImportPackageVersions()">导入</button>',true);
}
function s026TogglePackageCandidate(box){var label=box.parentNode.querySelector('.s026-package-select-state');label.textContent=box.checked?'取消选中':'选中';}
function s026FilterPackageCandidates(){var idQuery=(document.getElementById('s026PackageCandidateId').value||'').trim().toLowerCase(),versionQuery=(document.getElementById('s026PackageCandidateVersion').value||'').trim().toLowerCase(),nameQuery=(document.getElementById('s026PackageCandidateName').value||'').trim().toLowerCase(),iteration=document.getElementById('s026PackageCandidateIteration').value,difficulty=document.getElementById('s026PackageCandidateDifficulty').value,propsQuery=(document.getElementById('s026PackageCandidateProps').value||'').trim().toLowerCase();document.querySelectorAll('.s026-package-candidate').forEach(function(row){var show=(!idQuery||row.dataset.id.toLowerCase().indexOf(idQuery)>=0)&&(!versionQuery||row.dataset.version.toLowerCase().indexOf(versionQuery)>=0)&&(!nameQuery||row.dataset.name.toLowerCase().indexOf(nameQuery)>=0)&&(!iteration||row.dataset.iteration.indexOf(iteration.trim())>=0)&&(!difficulty||row.dataset.difficulty===difficulty)&&(!propsQuery||row.dataset.props.toLowerCase().indexOf(propsQuery)>=0);row.style.display=show?'table-row':'none';});}
function s026ResetPackageCandidateFilters(){document.getElementById('s026PackageCandidateId').value='';document.getElementById('s026PackageCandidateVersion').value='';document.getElementById('s026PackageCandidateName').value='';document.getElementById('s026PackageCandidateIteration').value='';document.getElementById('s026PackageCandidateDifficulty').value='';document.getElementById('s026PackageCandidateProps').value='';s026FilterPackageCandidates();}
function s026ImportPackageVersions(){var item=s026ActivePackageRecord(),keys=Array.from(document.querySelectorAll('.s026-package-choice:checked')).map(function(box){return box.value;});if(!keys.length){toast('请至少选中一个指令版本');return;}item.pendingKeys=item.pendingKeys||[];keys.forEach(function(key){if(item.keys.indexOf(key)<0){item.keys.push(key);item.pendingKeys.push(key);}});item.updated=s026Now();s026CloseModal();s026Save();toast('已导入 '+keys.length+' 个指令版本');}
function s026DragStart(index){s026DraggedIndex=index;}
function s026Drop(index){if(!s026PackageReorderMode||s026DraggedIndex<0||s026DraggedIndex===index)return;var moved=s026PackageDraftOrder.splice(s026DraggedIndex,1)[0];s026PackageDraftOrder.splice(index,0,moved);s026DraggedIndex=-1;s026RenderPackageDetail();}
function s026TogglePackageReorder(){var item=s026ActivePackageRecord();if(!s026PackageReorderMode){if(item.keys.length<2)return;s026PackageReorderMode=true;s026PackageDraftOrder=item.keys.slice();s026PackageDetailFilters={idQuery:'',versionQuery:'',instructionNameQuery:'',iteration:'',difficulty:'',propsQuery:''};s026ResetPackageDetailFilters();toast('已开启拖拽排序');return;}item.keys=s026PackageDraftOrder.slice();item.updated=s026Now();s026PackageReorderMode=false;s026PackageDraftOrder=[];s026Save();toast('指令顺序已保存');}
function s026RemoveFromPackage(key){var item=s026ActivePackageRecord();if(!item)return;if(s026PackagePublished(item)&&!s026PackageVersionPending(item,key)){toast('已发布的指令版本只能上下线，不能删除');return;}if(s026PackageReorderMode)return;item.keys=item.keys.filter(function(value){return value!==key;});item.offlineKeys=(item.offlineKeys||[]).filter(function(value){return value!==key;});item.pendingKeys=(item.pendingKeys||[]).filter(function(value){return value!==key;});item.updated=s026Now();s026Save();toast('已从指令包删除该版本');}
function s026RequestPackageStatus(id,next,label){var item=s026State.packages.find(function(row){return row.id===id;});if(!item)return;if(next==='上线'&&item.status==='待发布'&&!s026PackageConfigured(item)){toast('发布前请先填写完整基础信息');return;}if(next==='上线'&&item.status==='待发布'&&!item.keys.length){toast('发布前至少导入一条指令版本');return;}s026Modal('确认'+label,'确认将指令包 <b>'+s026Esc(id)+'</b> '+label+'？','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026SetPackageStatus(\''+id+'\',\''+next+'\',\''+label+'\')">确认'+label+'</button>');}
function s026SetPackageStatus(id,next,label){var item=s026State.packages.find(function(row){return row.id===id;});if(!item)return;if(item.status==='待发布'&&next==='上线'){item.pendingKeys=[];item.offlineKeys=[];}item.status=next;item.updated=s026Now();s026CloseModal();s026Save();toast('指令包已'+label);}
function s026RequestPackageDelete(id){s026Modal('确认删除','仅待发布指令包支持删除。确认删除 <b>'+s026Esc(id)+'</b>？','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn danger" onclick="s026DeletePackage(\''+id+'\')">确认删除</button>');}
function s026DeletePackage(id){var item=s026State.packages.find(function(row){return row.id===id;});if(!item||item.status!=='待发布')return;s026State.packages=s026State.packages.filter(function(row){return row.id!==id;});s026State.projectPackages=s026State.projectPackages.filter(function(row){return row.packageId!==id;});s026CloseModal();s026Save();window.location.href='/data/instruction-packages';}
function s026RenderProjectPackages(){
  var project=s026CurrentProject(),references=s026State.projectPackages.filter(function(item){return item.projectId===project.id;});
  var rows=references.map(function(reference){var item=s026State.packages.find(function(pkg){return pkg.id===reference.packageId;});if(!item)return '';return '<tr><td><span class="s026-code">'+s026PackageDisplayId(item.id)+'</span></td><td><span class="s026-name">'+s026Esc(item.name)+'</span></td><td>'+s026Esc(item.scene)+'</td><td>'+s026Esc(item.zone)+'</td><td>'+s026Status(item.status)+'</td><td>'+item.keys.length+'</td><td>'+s026Esc(reference.addedBy)+'<span class="s026-small">'+s026Esc(reference.addedAt)+'</span></td><td><div class="s026-actions"><button class="s026-btn link" onclick="s026OpenPackageDetail(\''+item.id+'\')">详情</button><button class="s026-btn link" onclick="s026RemoveProjectPackageReference(\''+item.id+'\')">解除引用</button></div></td></tr>';}).join('');
  document.getElementById('s026ProjectPackageTable').innerHTML='<div class="s026-table-wrap"><table class="s026-table" style="min-width:1250px"><thead><tr><th>指令包 ID</th><th>指令包名称</th><th>场景</th><th>工作区</th><th>状态</th><th>指令总数</th><th>引用人及引用时间</th><th>操作</th></tr></thead><tbody>'+(rows||'<tr><td colspan="8"><div class="s026-empty">当前项目尚未引用指令包</div></td></tr>')+'</tbody></table></div>';
}
function s026OpenProjectPackageReference(){
  var project=s026CurrentProject(),referenced=s026ProjectPackageIds(project.id),rows=s026State.packages.filter(function(item){return item.status==='上线'&&item.scene===project.scene;}).map(function(item){var imported=referenced.indexOf(item.id)>=0,overlap=s026PlanPackageOverlap(project.id,item),blocked=!imported&&overlap.length>0;return '<label class="s026-choice-row s026-project-package-candidate" data-id="'+item.id+'" data-name="'+s026Esc(item.name)+'" data-zone="'+s026Esc(item.zone)+'"><input class="s026-project-package-choice" type="checkbox" value="'+item.id+'" '+(imported||blocked?'disabled':'')+'><span class="s026-choice-content"><b>'+item.id+' · '+s026Esc(item.name)+'</b><span>'+s026Esc(item.scene)+' / '+s026Esc(item.zone)+' · '+item.keys.length+' 条指令版本'+(blocked?' · 指令版本已归属其他指令包':'')+'</span></span>'+s026Status(imported?'已引用':(blocked?'版本已归属':item.status))+'</label>';}).join('');
  var filters='<div class="s026-filter"><div class="s026-field grow"><label>指令包 ID</label><input id="s026ProjectPackageCandidateId" placeholder="输入指令包 ID"></div><div class="s026-field grow"><label>指令包名称</label><input id="s026ProjectPackageCandidateName" placeholder="输入指令包名称"></div><div class="s026-field"><label>工作区</label><select id="s026ProjectPackageCandidateZone"><option value="">全部工作区</option><option>厨房</option><option>客厅</option><option>书房</option><option>办公区</option></select></div><button class="s026-btn primary" onclick="s026FilterProjectPackageCandidates()">查询</button><button class="s026-btn" onclick="s026ResetProjectPackageCandidates()">重置</button></div>';
  s026Modal('引用指令包',filters+'<div class="s026-choice-list">'+(rows||'<div class="s026-empty">暂无可引用的启用指令包</div>')+'</div>','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026AddProjectPackageReferences()">确认引用</button>',true);
}
function s026FilterProjectPackageCandidates(){var idQuery=(document.getElementById('s026ProjectPackageCandidateId').value||'').trim().toLowerCase(),nameQuery=(document.getElementById('s026ProjectPackageCandidateName').value||'').trim().toLowerCase(),zone=document.getElementById('s026ProjectPackageCandidateZone').value;document.querySelectorAll('.s026-project-package-candidate').forEach(function(row){row.style.display=(!idQuery||row.dataset.id.toLowerCase().indexOf(idQuery)>=0)&&(!nameQuery||row.dataset.name.toLowerCase().indexOf(nameQuery)>=0)&&(!zone||row.dataset.zone===zone)?'flex':'none';});}
function s026ResetProjectPackageCandidates(){document.getElementById('s026ProjectPackageCandidateId').value='';document.getElementById('s026ProjectPackageCandidateName').value='';document.getElementById('s026ProjectPackageCandidateZone').value='';s026FilterProjectPackageCandidates();}
function s026AddProjectPackageReferences(){var project=s026CurrentProject(),ids=Array.from(document.querySelectorAll('.s026-project-package-choice:checked')).map(function(box){return box.value;}),added=0;ids.forEach(function(id){var item=s026State.packages.find(function(pkg){return pkg.id===id;});if(item&&!s026PlanReference(project.id,id)&&!s026PlanPackageOverlap(project.id,item).length){s026State.projectPackages.push({projectId:project.id,packageId:id,addedBy:'当前演示用户',addedAt:s026Now()});added+=1;}});if(!ids.length){toast('请至少选择一个指令包');return;}if(!added){toast('所选指令包包含已归属其他指令包的版本');return;}s026CloseModal();s026Save();toast('已引用 '+added+' 个指令包');}
function s026RemoveProjectPackageReference(id){var project=s026CurrentProject();s026State.projectPackages=s026State.projectPackages.filter(function(item){return item.projectId!==project.id||item.packageId!==id;});s026Save();toast('已解除指令包引用');}

function s026PlanReference(projectId,packageId){return s026State.projectPackages.find(function(item){return item.projectId===projectId&&item.packageId===packageId;});}
function s026PlanPackageOwner(projectId,key){return s026State.projectPackages.find(function(reference){if(reference.projectId!==projectId)return false;var item=s026State.packages.find(function(pkg){return pkg.id===reference.packageId;});return !!item&&item.keys.indexOf(key)>=0;})||null;}
function s026PlanPackageOverlap(projectId,item){var keys=[];if(!item)return keys;s026State.projectPackages.filter(function(reference){return reference.projectId===projectId&&reference.packageId!==item.id;}).forEach(function(reference){var other=s026State.packages.find(function(pkg){return pkg.id===reference.packageId;});if(!other)return;item.keys.forEach(function(key){if(other.keys.indexOf(key)>=0&&keys.indexOf(key)<0)keys.push(key);});});return keys;}
function s026PlanPackageRecord(projectId,key){
  var record=s026State.projectInstructions.find(function(item){return item.projectId===projectId&&item.key===key;}),libraryRecord=s026LibraryVersionRecord(key);
  // Project records own local hours; library records hold totals, never less than local hours.
  if(record)return Object.assign({},libraryRecord||{},record,{planCollected:Number(record.collected||0),collected:Math.max(Number(record.collected||0),Number(libraryRecord&&libraryRecord.collected||0)),instructionName:(libraryRecord&&libraryRecord.instructionName)||record.instructionName||'—',iteration:libraryRecord?libraryRecord.iteration:s026InstructionIteration(record)});
  if(!libraryRecord)return null;
  return Object.assign({},libraryRecord,{planCollected:0,status:libraryRecord.status==='启用'?'上线':'下线',application:'启用',threshold:libraryRecord.target});
}
function s026PlanThresholdValue(record){return Math.max(Number(record&&record.threshold||0),Number(record&&record.collected||0));}
function s026EnsurePlanPackageRecord(projectId,key){var record=s026State.projectInstructions.find(function(item){return item.projectId===projectId&&item.key===key;});if(record)return record;var source=s026PlanPackageRecord(projectId,key);if(!source)return null;record=Object.assign({},source,{projectId:projectId,key:key,collected:source.planCollected,threshold:s026PlanThresholdValue(source),package:'',importer:'当前演示用户',importedAt:s026Now()});s026State.projectInstructions.push(record);return record;}
function s026PlanVersionState(projectId,packageId,key){
  var reference=s026PlanReference(projectId,packageId),record=s026PlanPackageRecord(projectId,key);if(!reference||!record)return '下线';
  var owner=s026PlanPackageOwner(projectId,key);if(owner&&owner.packageId!==packageId)return '下线';
  var sourcePackage=s026State.packages.find(function(item){return item.id===packageId;});if(s026PackageVersionPending(sourcePackage,key))return '待发布';if(s026PackageVersionOffline(sourcePackage,key))return '下线';
  reference.offlineKeys=reference.offlineKeys||[];reference.versionOverrides=reference.versionOverrides||{};
  if(reference.versionOverrides[key])return reference.versionOverrides[key];
  if(reference.offlineKeys.indexOf(key)>=0||record.status==='下线'||record.application==='停用')return '下线';
  if(Number(record.target)>0&&Number(record.collected)>=Number(record.target))return '暂停';
  return '上线';
}
function s026SyncPlanPackage(reference){
  var item=s026State.packages.find(function(pkg){return pkg.id===reference.packageId;});if(!item)return;
  if(!reference.status||reference.status==='待发布')reference.status='上线';
  if(reference.status==='上线'&&!s026PlanPackageKeys(reference,item).some(function(key){return s026PlanVersionState(reference.projectId,item.id,key)==='上线';}))reference.status='暂停';
}
function s026SyncProjectMetrics(project){
  if(!project)return;var onlineStrategy=s026State.schemes.find(function(item){return item.projectId===project.id&&item.status==='上线';});project.scheme=onlineStrategy?onlineStrategy.version:'—';
  var references=s026State.projectPackages.filter(function(item){return item.projectId===project.id;});references.forEach(s026SyncPlanPackage);project.packageCount=references.filter(function(item){return item.status==='上线';}).length;
  var suppliers=s026State.suppliers.filter(function(item){return item.projectId===project.id;});project.supplierCount=suppliers.length;project.enabledSuppliers=suppliers.filter(function(item){return item.status==='启用';}).length;
}
function s026SyncAllProjectMetrics(){s026State.projects.forEach(s026SyncProjectMetrics);}
function s026PlanActions(plan){var actions=[];if(plan.status==='待发布'){actions.push('<button class="s026-btn link" onclick="s026RequestPlanStatus(\''+plan.id+'\',\'上线\',\'发布\')">发布</button>');if(!plan.serverBacked)actions.push('<button class="s026-btn link" onclick="s026RequestPlanDelete(\''+plan.id+'\')">删除</button>');}if(plan.status==='下线')actions.push('<button class="s026-btn link" onclick="s026RequestPlanStatus(\''+plan.id+'\',\'上线\',\'上线\')">上线</button>');if(plan.status==='暂停'||plan.status==='上线')actions.push('<button class="s026-btn link" onclick="s026RequestPlanStatus(\''+plan.id+'\',\'下线\',\'下线\')">下线</button>');return actions.join('')||'—';}
function s026PlanDetailActionButtons(plan){if(plan.status==='待发布')return '<button class="s026-btn primary" onclick="s026RequestPlanStatus(\''+plan.id+'\',\'上线\',\'发布\')">发布</button>';if(plan.status==='下线')return '<button class="s026-btn primary" onclick="s026RequestPlanStatus(\''+plan.id+'\',\'上线\',\'上线\')">上线</button>';if(plan.status==='暂停'||plan.status==='上线')return '<button class="s026-btn danger" onclick="s026RequestPlanStatus(\''+plan.id+'\',\'下线\',\'下线\')">下线</button>';return '';}
function s026QueryPlanList(){s026PlanListFilters={idQuery:(document.getElementById('s026PlanIdQuery').value||'').trim().toLowerCase(),nameQuery:(document.getElementById('s026PlanNameQuery').value||'').trim().toLowerCase(),type:document.getElementById('s026PlanType').value,scene:document.getElementById('s026PlanScene').value,status:document.getElementById('s026PlanStatusFilter').value};s026RenderPlanList();}
function s026RenderPlanList(){
  var idQuery=s026PlanListFilters.idQuery,nameQuery=s026PlanListFilters.nameQuery,type=s026PlanListFilters.type,scene=s026PlanListFilters.scene,status=s026PlanListFilters.status;
  var items=s026State.projects.filter(function(plan){s026SyncProjectMetrics(plan);return (!idQuery||plan.id.toLowerCase().indexOf(idQuery)>=0)&&(!nameQuery||plan.name.toLowerCase().indexOf(nameQuery)>=0)&&(!type||(plan.type||'指令包采集')===type)&&(!scene||plan.scene===scene)&&(!status||plan.status===status);});
  document.getElementById('s026PlanRows').innerHTML=items.length?items.map(function(plan){return '<tr><td><button class="s026-project-link s026-code" onclick="s026OpenPlanDetail(\''+plan.id+'\')">'+plan.id+'</button></td><td><button class="s026-project-link" onclick="s026OpenPlanDetail(\''+plan.id+'\')">'+s026Esc(plan.name)+'</button></td><td>'+s026Esc(!plan.type||plan.type==='指令包采集'?'标准化指令包模式':plan.type)+'</td><td>'+s026Esc(plan.scene)+'</td><td>'+s026Status(plan.status)+'</td><td>'+s026Esc(plan.creator||'系统')+'<span class="s026-small">'+s026Esc(plan.created)+'</span></td><td><div class="s026-actions">'+s026PlanActions(plan)+'</div></td></tr>';}).join(''):'<tr><td colspan="7"><div class="s026-empty">没有匹配的采集方案</div></td></tr>';
}
function s026ResetPlanFilter(){document.getElementById('s026PlanIdQuery').value='';document.getElementById('s026PlanNameQuery').value='';document.getElementById('s026PlanType').value='';document.getElementById('s026PlanScene').value='';document.getElementById('s026PlanStatusFilter').value='';s026PlanListFilters={idQuery:'',nameQuery:'',type:'',scene:'',status:''};s026RenderPlanList();}
function s026SupplierAssignedPlans(){var assignments=s026State.supplierPlanAssignments||[];return assignments.filter(function(item){return item.supplierId===s026SupplierCurrentId;}).map(function(assignment){var plan=s026State.projects.find(function(item){return item.id===assignment.projectId;});return plan&&['上线','暂停','下线'].indexOf(plan.status)>=0?{plan:plan,assignment:assignment}:null;}).filter(Boolean);}
function s026QuerySupplierPlans(){s026SupplierPlanFilters={idQuery:(document.getElementById('s026SupplierPlanIdQuery').value||'').trim().toLowerCase(),nameQuery:(document.getElementById('s026SupplierPlanNameQuery').value||'').trim().toLowerCase(),status:document.getElementById('s026SupplierPlanStatus').value};s026RenderSupplierPlans();}
function s026ResetSupplierPlanFilters(){document.getElementById('s026SupplierPlanIdQuery').value='';document.getElementById('s026SupplierPlanNameQuery').value='';document.getElementById('s026SupplierPlanStatus').value='';s026SupplierPlanFilters={idQuery:'',nameQuery:'',status:''};s026RenderSupplierPlans();}
function s026OpenSupplierPlanDetail(id){window.location.href='/data/collection-plans/assigned/detail?id='+encodeURIComponent(id);}
function s026RenderSupplierPlans(){var body=document.getElementById('s026SupplierPlanRows');if(!body)return;var filters=s026SupplierPlanFilters,items=s026SupplierAssignedPlans().filter(function(row){var plan=row.plan;return (!filters.idQuery||plan.id.toLowerCase().indexOf(filters.idQuery)>=0)&&(!filters.nameQuery||plan.name.toLowerCase().indexOf(filters.nameQuery)>=0)&&(!filters.status||plan.status===filters.status);});body.innerHTML=items.length?items.map(function(row){var plan=row.plan;return '<tr><td><span class="s026-code">'+plan.id+'</span></td><td><span class="s026-name">'+s026Esc(plan.name)+'</span></td><td>'+s026Esc(!plan.type||plan.type==='指令包采集'?'标准化指令包模式':plan.type)+'</td><td>'+s026Esc(plan.scene)+'</td><td>'+s026Status(plan.status)+'</td><td><button class="s026-btn link" onclick="s026OpenSupplierPlanDetail(\''+plan.id+'\')">查看</button></td></tr>';}).join(''):'<tr><td colspan="6"><div class="s026-empty">暂无已分配的采集方案</div></td></tr>';}
function s026RenderSupplierPlanDetail(){var container=document.getElementById('s026SupplierPlanPackages');if(!container)return;var planId=s026PageParams.get('id'),assigned=s026SupplierAssignedPlans().find(function(row){return row.plan.id===planId;});if(!assigned){container.innerHTML='<div class="s026-empty">该采集方案未分配给当前供应商</div>';return;}var plan=assigned.plan,refs=s026State.projectPackages.filter(function(item){return item.projectId===plan.id&&['上线','暂停','下线'].indexOf(item.status)>=0;}),rows=refs.map(function(reference){var item=s026State.packages.find(function(pkg){return pkg.id===reference.packageId;});if(!item)return '';var counts=s026PlanPackageCounts(reference,item);return '<tr><td><span class="s026-code">'+s026PackageDisplayId(item.id)+'</span></td><td><span class="s026-name">'+s026Esc(s026PlanPackageDisplayName(reference,item))+'</span></td><td>'+s026Esc(item.zone)+'</td><td>'+s026Status(reference.status)+'</td><td>'+counts.total+'</td><td>'+s026Esc(s026PlanPackageProps(item))+'</td></tr>';}).join('');container.innerHTML='<div class="s026-table-wrap"><table class="s026-table" style="min-width:960px"><thead><tr><th>指令包 ID</th><th>指令包名称</th><th>工作区</th><th>状态</th><th>指令数</th><th>道具</th></tr></thead><tbody>'+(rows||'<tr><td colspan="6"><div class="s026-empty">暂无可查看的指令包</div></td></tr>')+'</tbody></table></div>';}
function s026IsAgentPlan(plan){return plan?.type===S026_AGENT_MODE;}
function s026MergeAgentPlans(){
  var mapped=s026ServerPlans.map(function(plan){return {
    id:plan.id,name:plan.name,type:S026_AGENT_MODE,scene:plan.scene,status:plan.status,
    agentTarget:plan.target,agentSuppliers:plan.suppliers,configured:true,serverBacked:true
  };});
  var serverIds=new Set(mapped.map(function(plan){return plan.id;}));
  s026ServerPlans.forEach(function(plan){
    s026State.schemes=s026State.schemes.filter(function(row){return row.projectId!==plan.id;});
    var schemes=plan.strategies||[{version:'V1',status:'上线',perInstruction:plan.target,skipLimit:'无限制',perHouse:1}];
    schemes.forEach(function(row){s026State.schemes.push(Object.assign({projectId:plan.id},row));});
    s026State.suppliers=s026State.suppliers.filter(function(row){return row.projectId!==plan.id;});
    plan.suppliers.forEach(function(id){
      var supplier=s026State.supplierLibrary.find(function(row){return row.id==='SUP-DEMO-0'+id;});
      if(supplier)s026State.suppliers.push({projectId:plan.id,id:supplier.id,name:supplier.name,status:'启用'});
    });
  });
  s026State.projects=s026State.projects.filter(function(plan){return !plan.serverBacked&&!serverIds.has(plan.id);}).concat(mapped);
}
function s026AgentConfigVisibility(plan){
  var agent=s026IsAgentPlan(plan);
  document.querySelectorAll('[data-agent-hidden]').forEach(function(element){element.hidden=agent;});
  var help=document.getElementById('s026PlanBaseHelp');
  help.textContent=agent?'完成后可继续配置策略和供应商':'完成后可继续配置指令包、策略和供应商';
  document.getElementById('s026SaveAgentBase').hidden=!plan.serverBacked;

}
async function s026CommitAgentPlan(plan, changes, button){
  if(button?.disabled)return false;
  if(button)button.disabled=true;
  var strategies=s026State.schemes.filter(function(row){return row.projectId===plan.id;});
  var online=strategies.find(function(row){return row.status==='上线';});
  var suppliers=s026State.suppliers.filter(function(row){return row.projectId===plan.id;}).map(function(row){return row.id.slice(-2);});
  var body=Object.assign({
    id:plan.serverBacked?plan.id:undefined,name:plan.name,scene:plan.scene,
    target:online?.perInstruction||plan.agentTarget||1,suppliers:suppliers,strategies:strategies,status:plan.status
  },changes);
  try{
    var response=await fetch('/api/post-training-collection/agent/plans',{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)
    });
    var data=await response.json();
    if(!response.ok)throw Error(data.error||'采集方案保存失败');
    var saved=data.plan, oldId=plan.id;
    Object.assign(plan,{id:saved.id,name:saved.name,scene:saved.scene,status:saved.status,
      agentTarget:saved.target,agentSuppliers:saved.suppliers,serverBacked:true});
    s026ServerPlans=[saved].concat(s026ServerPlans.filter(function(item){return item.id!==saved.id;}));
    if(oldId!==saved.id){
      [s026State.schemes,s026State.suppliers,s026State.supplierPlanAssignments||[]].forEach(function(rows){
        rows.forEach(function(row){if(row.projectId===oldId)row.projectId=saved.id;});
      });
    }
    if(s026SelectedProject===oldId)s026SelectedProject=saved.id;
    if(oldId!==saved.id&&s026PageParams.get('id')===oldId){
      s026PageParams.set('id',saved.id);
      history.replaceState(null,'',location.pathname+'?'+s026PageParams.toString()+location.hash);
    }
    return true;
  }catch(error){toast(error.message);return false;}
  finally{if(button)button.disabled=false;}
}
async function s026SaveAgentBase(button){
  var plan=s026CurrentProject(),input=document.getElementById('s026PlanBaseName');
  if(!input.reportValidity()||!input.value.trim())return;
  if(await s026CommitAgentPlan(plan,{name:input.value.trim()},button)){
    s026Save();toast('基础信息已保存');
  }
}
function s026PlanConfigSnapshot(keys){
  return Object.fromEntries(keys.map(function(key){return [key,s026Clone(s026State[key]||[])];}));
}
async function s026SyncPlanConfig(snapshot){
  var plan=s026CurrentProject();
  if(!plan.serverBacked || await s026CommitAgentPlan(plan,{},null))return true;
  Object.assign(s026State,snapshot);
  s026RenderPlanSurfaces();
  return false;
}
function s026OpenPlanCreate(){s026CreatePlan();}
function s026CreatePlan(){var maxNumber=Math.max.apply(null,s026State.projects.map(function(item){return Number(item.id.replace(/^CP26/,''))||0;})),id='CP26'+String(maxNumber+1).padStart(4,'0');s026State.projects.unshift({id:id,name:'',type:'指令包采集',scene:'',status:'待发布',configured:false,scheme:'—',packageCount:0,supplierCount:0,enabledSuppliers:0,creator:'当前演示用户',created:s026Now()});s026SelectedProject=id;s026Save();window.location.href='/data/collection-plans/detail?id='+encodeURIComponent(id)+'&tab=basic';}
function s026OpenPlanDetail(id){window.location.href='/data/collection-plans/detail?id='+encodeURIComponent(id);}
function s026PlanConfigured(plan){return !!(plan&&plan.configured!==false&&plan.name&&plan.scene);}
function s026RequestPlanStatus(id,next,label){var plan=s026State.projects.find(function(item){return item.id===id;});if(next==='上线'&&plan&&!s026PlanConfigured(plan)){toast('发布前请先填写完整基础信息');return;}if(next==='上线'&&s026IsAgentPlan(plan)&&!s026State.schemes.some(function(row){return row.projectId===plan.id&&row.status==='上线';})){toast('请先发布采集策略');return;}s026Modal('确认'+label,'确认将采集方案 <b>'+s026Esc(id)+'</b> '+label+'？','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026SetPlanStatus(\''+id+'\',\''+next+'\',\''+label+'\')">确认'+label+'</button>');}
async function s026SetPlanStatus(id,next,label){var plan=s026State.projects.find(function(item){return item.id===id;});if(!plan)return;
  if(s026IsAgentPlan(plan)){
    var button=document.querySelector('#s026ModalFoot .primary');
    if(!await s026CommitAgentPlan(plan,{status:next},button))return;
  }else plan.status=next;
  s026CloseModal();s026Save();toast('采集方案已'+label);
}
function s026RequestPlanDelete(id){s026Modal('确认删除','仅待发布采集方案支持删除。确认删除 <b>'+s026Esc(id)+'</b>？','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn danger" onclick="s026DeletePlan(\''+id+'\')">确认删除</button>');}
function s026DeletePlan(id){var plan=s026State.projects.find(function(item){return item.id===id;});if(!plan||plan.serverBacked||plan.status!=='待发布')return;s026State.projects=s026State.projects.filter(function(item){return item.id!==id;});s026State.schemes=s026State.schemes.filter(function(item){return item.projectId!==id;});s026State.projectInstructions=s026State.projectInstructions.filter(function(item){return item.projectId!==id;});s026State.projectPackages=s026State.projectPackages.filter(function(item){return item.projectId!==id;});s026State.suppliers=s026State.suppliers.filter(function(item){return item.projectId!==id;});s026SelectedProject=(s026State.projects[0]||{}).id;s026CloseModal();s026Save();toast('待发布采集方案已删除');}
function s026RenderPlanSurfaces(){
  var plan=s026CurrentProject();if(!plan)return;s026SyncProjectMetrics(plan);
  if(['plan-detail','plan-strategies','plan-suppliers'].indexOf(S026_PAGE_MODE)>=0){document.querySelector('.s026-head h1').textContent='采集方案详情';document.querySelector('.s026-head p').textContent='';document.getElementById('s026DetailStatus').innerHTML=s026Status(plan.status);}
  s026AgentConfigVisibility(plan);
  var detailActions=document.getElementById('s026PlanDetailActions');if(detailActions)detailActions.innerHTML=s026PlanDetailActionButtons(plan);
  var configured=s026PlanConfigured(plan),published=plan.status!=='待发布',nameInput=document.getElementById('s026PlanBaseName'),typeInput=document.getElementById('s026PlanBaseType'),sceneInput=document.getElementById('s026PlanBaseScene');if(nameInput){nameInput.value=plan.name||'';typeInput.value=plan.type||'指令包采集';sceneInput.querySelector('[data-agent-scene]')?.remove();if(plan.scene&&!Array.from(sceneInput.options).some(function(option){return option.value===plan.scene;})){var sceneOption=new Option(plan.scene,plan.scene);sceneOption.dataset.agentScene='';sceneInput.add(sceneOption);}sceneInput.value=plan.scene||'';typeInput.disabled=published||plan.serverBacked;sceneInput.disabled=published||plan.serverBacked;}
  document.querySelectorAll('.s026PlanLockedNav').forEach(function(button){button.disabled=!configured;button.title=configured?'':'请先填写完整基础信息';});
  ['s026BackToPlanFromStrategy','s026BackToPlanFromSupplier','s026BackToPlanFromPackage'].forEach(function(id){var link=document.getElementById(id);if(link)link.href='/data/collection-plans/detail?id='+encodeURIComponent(plan.id);});
  s026RenderPlanPackages();s026RenderPlanInstructions();s026RenderPlanListMode();s026RenderStrategies();s026RenderPlanSuppliers();s026RenderPlanPackageDetail();
}
function s026OpenPlanBasic(){window.location.href='/data/collection-plans/detail?id='+encodeURIComponent(s026CurrentProject().id)+'&tab=basic';}
function s026RequirePlanConfigured(){if(s026PlanConfigured(s026CurrentProject()))return true;toast('请先填写完整基础信息');return false;}
function s026OpenPlanPackages(){if(s026IsAgentPlan(s026CurrentProject())||!s026RequirePlanConfigured())return;window.location.href='/data/collection-plans/detail?id='+encodeURIComponent(s026CurrentProject().id);}
function s026OpenPlanStrategies(){if(!s026RequirePlanConfigured())return;window.location.href='/data/collection-plans/strategies?id='+encodeURIComponent(s026CurrentProject().id);}
function s026OpenPlanSuppliers(){if(!s026RequirePlanConfigured())return;window.location.href='/data/collection-plans/suppliers?id='+encodeURIComponent(s026CurrentProject().id);}
function s026SavePlanBase(){var plan=s026CurrentProject(),name=document.getElementById('s026PlanBaseName').value.trim(),type=document.getElementById('s026PlanBaseType').value,scene=document.getElementById('s026PlanBaseScene').value,published=plan.status!=='待发布';if(!name||name.length>100){toast('请输入 1 至 100 字符的采集方案名称');return;}if(s026State.projects.some(function(item){return item!==plan&&item.name===name;})){toast('采集方案名称已存在');return;}if(!published&&!scene){toast('请选择采集方案场景');return;}if(published){type=plan.type;scene=plan.scene;}var values={name:name,type:type,scene:scene},scopeChanged=plan.scene&&(plan.scene!==scene||plan.type!==type),packageCount=s026ProjectPackageIds(plan.id).length;if(scopeChanged&&packageCount){s026PendingPlanBase=values;s026Modal('更改采集方案范围','修改场景或类型后，已导入的 <b>'+packageCount+'</b> 个指令包将被删除。是否继续？','<button class="s026-btn" onclick="s026CancelPlanBaseChange()">取消</button><button class="s026-btn danger" onclick="s026ConfirmPlanBaseChange()">删除并保存</button>');return;}s026ApplyPlanBase(values,false);}
function s026ApplyPlanBase(values,clearPackages){var plan=s026CurrentProject();plan.name=values.name;plan.type=values.type;plan.scene=values.scene;plan.configured=true;if(clearPackages){s026State.projectPackages=s026State.projectPackages.filter(function(item){return item.projectId!==plan.id;});s026State.projectInstructions=s026State.projectInstructions.filter(function(item){return item.projectId!==plan.id;});}s026CloseModal();s026Save();toast(clearPackages?'基础信息已保存，已导入指令包已删除':'基础信息已保存');}
function s026ConfirmPlanBaseChange(){if(!s026PendingPlanBase)return;var values=s026PendingPlanBase;s026PendingPlanBase=null;s026ApplyPlanBase(values,true);}
function s026OpenEdgeApp(){var plan=s026CurrentProject(),hasActive=!!s026State.edge.activePackage&&s026State.edge.activeProjectId===plan.id&&s026ProjectPackageIds(plan.id).indexOf(s026State.edge.activePackage)>=0;if(plan.status==='下线'&&!hasActive){toast('下线采集方案不可关联新任务');return;}window.location.href='/data/edge-collection?project='+encodeURIComponent(plan.id);}

function s026PlanPackageDisplayName(reference,item){return reference.name||item.name;}
function s026PlanPackageKeys(reference,item){var ordered=(reference.order||[]).filter(function(key){return item.keys.indexOf(key)>=0;});item.keys.forEach(function(key){if(ordered.indexOf(key)<0)ordered.push(key);});reference.order=ordered;return ordered.filter(function(key){var owner=s026PlanPackageOwner(reference.projectId,key);return !owner||owner===reference;});}
function s026PlanPackageProps(item){return s026PackageProps(item);}
function s026PlanPackageCounts(reference,item){var keys=s026PlanPackageKeys(reference,item),enabled=keys.filter(function(key){var record=s026PlanPackageRecord(reference.projectId,key);return record&&record.application!=='停用'&&record.status!=='下线';}).length,dispatchable=reference.status==='上线'?keys.filter(function(key){return s026PlanVersionState(reference.projectId,item.id,key)==='上线';}).length:0;return {total:keys.length,enabled:enabled,dispatchable:dispatchable};}
function s026PlanPackageActions(reference,item){var actions=[];if(reference.status==='待发布'){actions.push('<button class="s026-btn link" onclick="s026RequestPlanPackageStatus(\''+item.id+'\',\'上线\',\'发布\')">发布</button>');actions.push('<button class="s026-btn link" onclick="s026DeletePlanPackage(\''+item.id+'\')">删除</button>');}if(reference.status==='下线')actions.push('<button class="s026-btn link" onclick="s026RequestPlanPackageStatus(\''+item.id+'\',\'上线\',\'上线\')">上线</button>');if(reference.status==='暂停'||reference.status==='上线')actions.push('<button class="s026-btn link" onclick="s026RequestPlanPackageStatus(\''+item.id+'\',\'下线\',\'下线\')">下线</button>');actions.push('<button class="s026-btn link" onclick="s026OpenPlanPackageDetail(\''+item.id+'\')">详情</button>');return actions.join('');}
function s026TogglePlanListMode(mode){s026PlanListMode=mode==='instructions'?'instructions':'packages';s026RenderPlanListMode();}
function s026RenderPlanListMode(){
  var instructionMode=s026PlanListMode==='instructions',packageView=document.getElementById('s026PlanPackageView'),instructionView=document.getElementById('s026PlanInstructionView'),title=document.getElementById('s026PlanConfigListTitle'),toggle=document.getElementById('s026PlanListToggle'),importButton=document.getElementById('s026PlanPackageImportButton');if(!packageView||!instructionView)return;
  packageView.hidden=instructionMode;instructionView.hidden=!instructionMode;
  if(title)title.textContent='指令包配置';
  if(toggle)toggle.value=s026PlanListMode;
  if(importButton)importButton.style.display='inline-flex';
}
function s026QueryPlanInstructions(){s026PlanInstructionFilters={idQuery:(document.getElementById('s026PlanInstructionIdQuery').value||'').trim().toLowerCase(),versionQuery:(document.getElementById('s026PlanInstructionVersionQuery').value||'').trim().toLowerCase(),nameQuery:(document.getElementById('s026PlanInstructionNameQuery').value||'').trim().toLowerCase(),iteration:document.getElementById('s026PlanInstructionIteration').value,difficulty:document.getElementById('s026PlanInstructionDifficulty').value,propsQuery:(document.getElementById('s026PlanInstructionPropsQuery').value||'').trim().toLowerCase(),status:document.getElementById('s026PlanInstructionStatus').value};s026RenderPlanInstructions();}
function s026ResetPlanInstructionFilters(){document.getElementById('s026PlanInstructionIdQuery').value='';document.getElementById('s026PlanInstructionVersionQuery').value='';document.getElementById('s026PlanInstructionNameQuery').value='';document.getElementById('s026PlanInstructionIteration').value='';document.getElementById('s026PlanInstructionDifficulty').value='';document.getElementById('s026PlanInstructionPropsQuery').value='';document.getElementById('s026PlanInstructionStatus').value='';s026PlanInstructionFilters={idQuery:'',versionQuery:'',nameQuery:'',iteration:'',difficulty:'',propsQuery:'',status:''};s026RenderPlanInstructions();}
function s026CollectPlanInstructionVersions(){
  var plan=s026CurrentProject(),grouped={};
  s026State.projectPackages.filter(function(reference){return reference.projectId===plan.id&&reference.status!=='待发布';}).forEach(function(reference){var item=s026State.packages.find(function(pkg){return pkg.id===reference.packageId;});if(!item)return;s026PlanPackageKeys(reference,item).forEach(function(key){var record=s026PlanPackageRecord(plan.id,key);if(!record)return;var state=reference.status==='上线'?s026PlanVersionState(plan.id,item.id,key):(reference.status==='暂停'?'暂停':'下线'),packageName=s026PlanPackageDisplayName(reference,item);grouped[key]={key:key,id:record.id,version:record.version,instructionName:record.instructionName,iteration:record.iteration||s026InstructionIteration(),description:record.description||'—',difficulty:record.difficulty,mirror:record.mirror,props:record.props,status:state,packageId:item.id,packageName:packageName,target:Number(record.target||0),collected:Number(record.collected||0),planCollected:Number(record.planCollected||0),threshold:s026PlanThresholdValue(record)};});});
  return Object.keys(grouped).map(function(key){return grouped[key];});
}
function s026RenderPlanInstructions(){var table=document.getElementById('s026PlanInstructionTable');if(!table)return;var filters=s026PlanInstructionFilters,items=s026CollectPlanInstructionVersions().filter(function(item){return (!filters.idQuery||item.id.toLowerCase().indexOf(filters.idQuery)>=0)&&(!filters.versionQuery||item.version.toLowerCase().indexOf(filters.versionQuery)>=0)&&(!filters.nameQuery||item.instructionName.toLowerCase().indexOf(filters.nameQuery)>=0)&&(!filters.iteration||item.iteration.toLowerCase().indexOf(filters.iteration.trim().toLowerCase())>=0)&&(!filters.difficulty||String(item.difficulty)===filters.difficulty)&&(!filters.propsQuery||item.props.toLowerCase().indexOf(filters.propsQuery)>=0)&&(!filters.status||item.status===filters.status);}),rows=items.map(function(item){return '<tr><td><span class="s026-code">'+s026PackageDisplayId(item.id)+'</span></td><td><span class="s026-name">'+s026Esc(item.instructionName)+'</span></td><td>'+s026Esc(item.iteration)+'</td><td><span class="s026-code">'+s026Esc(item.version)+'</span></td><td class="s026-description-cell">'+s026Esc(item.description)+'</td><td>'+s026Esc(item.difficulty)+'</td><td>'+s026Esc(item.mirror)+'</td><td>'+s026Esc(item.props)+'</td><td>'+s026Status(item.status)+'</td><td>'+s026Esc(item.packageName)+'</td><td class="s026-plan-duration-cell">'+s026PlanProgress(item.collected,item.target)+'</td><td class="s026-plan-collected-cell">'+item.planCollected.toFixed(1)+' h</td><td class="s026-plan-threshold-cell">'+item.threshold.toFixed(1)+' h</td><td class="s026-plan-operation-cell"><div class="s026-actions"><button class="s026-btn link" onclick="s026OpenThresholdAdjust(\''+item.packageId+'\',\''+item.key+'\')">阈值调整</button></div></td></tr>';}).join('');table.innerHTML='<div class="s026-table-wrap"><table class="s026-table s026-plan-control-table" style="min-width:1840px"><thead><tr><th>指令 ID</th><th>指令名称</th><th>指令迭代</th><th>指令版本号</th><th>指令描述</th><th>难度</th><th>镜像</th><th>道具</th><th>状态</th><th>来源指令包</th><th class="s026-plan-duration-cell">采集进度 <span class="s026-info-icon" tabindex="0" data-s026-tip="目标采集时长/总已采集时长" aria-label="目标采集时长/总已采集时长">ⓘ</span></th><th class="s026-plan-collected-cell">采集时长 <span class="s026-info-icon" tabindex="0" data-s026-tip="本方案内的已采集时长" aria-label="本方案内的已采集时长">ⓘ</span></th><th class="s026-plan-threshold-cell">暂停阈值 <span class="s026-info-icon" tabindex="0" data-s026-tip="总采集时长达到暂停阈值时，该指令将暂停采集" aria-label="总采集时长达到暂停阈值时，该指令将暂停采集">ⓘ</span></th><th class="s026-plan-operation-cell">操作</th></tr></thead><tbody>'+(rows||'<tr><td colspan="14"><div class="s026-empty">没有匹配的指令版本</div></td></tr>')+'</tbody></table></div>';}
function s026QueryPlanPackages(){s026PlanPackageFilters={status:document.getElementById('s026PlanPackageStatus').value,zone:document.getElementById('s026PlanPackageZone').value,idQuery:(document.getElementById('s026PlanPackageIdQuery').value||'').trim().toLowerCase(),nameQuery:(document.getElementById('s026PlanPackageNameQuery').value||'').trim().toLowerCase()};s026RenderPlanPackages();}
function s026RenderPlanPackages(){
  var plan=s026CurrentProject(),zone=s026PlanPackageFilters.zone,idQuery=s026PlanPackageFilters.idQuery,nameQuery=s026PlanPackageFilters.nameQuery,references=s026State.projectPackages.filter(function(item){return item.projectId===plan.id;});references.forEach(s026SyncPlanPackage);
  var rows=references.map(function(reference){var item=s026State.packages.find(function(pkg){return pkg.id===reference.packageId;});if(!item)return '';var name=s026PlanPackageDisplayName(reference,item);if((s026PlanPackageFilters.status&&reference.status!==s026PlanPackageFilters.status)||(zone&&item.zone!==zone)||(idQuery&&item.id.toLowerCase().indexOf(idQuery)<0)||(nameQuery&&name.toLowerCase().indexOf(nameQuery)<0))return '';var counts=s026PlanPackageCounts(reference,item);return '<tr><td><span class="s026-code">'+s026PackageDisplayId(item.id)+'</span></td><td><span class="s026-name">'+s026Esc(name)+'</span></td><td>'+s026Esc(item.zone)+'</td><td>'+s026Esc(s026PlanPackageProps(item))+'</td><td>'+counts.total+'</td><td class="s026-plan-package-status-cell">'+s026Status(reference.status)+'</td><td class="s026-plan-package-dispatch-cell">'+counts.dispatchable+'</td><td class="s026-plan-package-action-cell"><div class="s026-actions">'+s026PlanPackageActions(reference,item)+'</div></td></tr>';}).join('');
  document.getElementById('s026PlanPackageTable').innerHTML='<div class="s026-table-wrap"><table class="s026-table s026-plan-package-table" style="min-width:1500px"><thead><tr><th>指令包 ID</th><th>指令包名称</th><th>工作区</th><th>道具</th><th>指令总数</th><th class="s026-plan-package-status-cell">状态</th><th class="s026-plan-package-dispatch-cell">可下发数</th><th class="s026-plan-package-action-cell">操作</th></tr></thead><tbody>'+(rows||'<tr><td colspan="8"><div class="s026-empty">没有匹配的指令包</div></td></tr>')+'</tbody></table></div>';
}
function s026ResetPlanPackageFilters(){document.getElementById('s026PlanPackageStatus').value='';document.getElementById('s026PlanPackageZone').value='';document.getElementById('s026PlanPackageIdQuery').value='';document.getElementById('s026PlanPackageNameQuery').value='';s026PlanPackageFilters={zone:'',idQuery:'',nameQuery:'',status:''};s026RenderPlanPackages();}
function s026OpenPlanPackageImport(){
  var plan=s026CurrentProject(),imported=s026ProjectPackageIds(plan.id),rows=s026State.packages.filter(function(item){return item.scene===plan.scene&&item.status==='上线';}).map(function(item){var exists=imported.indexOf(item.id)>=0,overlap=s026PlanPackageOverlap(plan.id,item),blocked=!exists&&overlap.length>0,label=exists||blocked?'已导入':'可导入',detail=exists?' · 当前方案已导入该指令包，无法重复导入':(blocked?' · 包含 '+overlap.length+' 条重复指令版本，无法导入':'');return '<label class="s026-choice-row s026-plan-package-candidate" data-zone="'+s026Esc(item.zone)+'" data-id="'+item.id+'" data-name="'+s026Esc(item.name)+'"><input class="s026-plan-package-choice" type="checkbox" value="'+item.id+'" '+(exists||blocked?'disabled':'')+'><span class="s026-choice-content"><b>'+s026PackageDisplayId(item.id)+' · '+s026Esc(item.name)+'</b><span>'+s026Esc(item.zone)+' · '+item.keys.length+' 条指令版本 · 道具：'+s026Esc(s026PlanPackageProps(item))+detail+'</span></span>'+s026Status(label)+'</label>';}).join('');
  var filters='<div class="s026-filter"><div class="s026-field"><label>工作区</label><select id="s026PlanPackageCandidateZone"><option value="">全部工作区</option><option>厨房</option><option>客厅</option><option>书房</option><option>办公区</option></select></div><div class="s026-field grow"><label>指令包 ID</label><input id="s026PlanPackageCandidateId" placeholder="输入指令包 ID"></div><div class="s026-field grow"><label>指令包名称</label><input id="s026PlanPackageCandidateName" placeholder="输入指令包名称"></div><button class="s026-btn primary" onclick="s026FilterPlanPackageCandidates()">查询</button><button class="s026-btn" onclick="s026ResetPlanPackageCandidates()">重置</button></div>';
  s026Modal('导入指令包',filters+'<div class="s026-choice-list">'+(rows||'<div class="s026-empty">当前场景暂无可导入指令包</div>')+'</div>','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026ImportPlanPackages()">导入</button>',true);
}
function s026FilterPlanPackageCandidates(){var zone=document.getElementById('s026PlanPackageCandidateZone').value,idQuery=(document.getElementById('s026PlanPackageCandidateId').value||'').trim().toLowerCase(),nameQuery=(document.getElementById('s026PlanPackageCandidateName').value||'').trim().toLowerCase();document.querySelectorAll('.s026-plan-package-candidate').forEach(function(row){row.style.display=(!zone||row.dataset.zone===zone)&&(!idQuery||row.dataset.id.toLowerCase().indexOf(idQuery)>=0)&&(!nameQuery||row.dataset.name.toLowerCase().indexOf(nameQuery)>=0)?'flex':'none';});}
function s026ResetPlanPackageCandidates(){document.getElementById('s026PlanPackageCandidateZone').value='';document.getElementById('s026PlanPackageCandidateId').value='';document.getElementById('s026PlanPackageCandidateName').value='';s026FilterPlanPackageCandidates();}
function s026ImportPlanPackages(){
  var plan=s026CurrentProject(),ids=Array.from(document.querySelectorAll('.s026-plan-package-choice:checked')).map(function(box){return box.value;}),added=0,duplicatePackages=0,duplicateInstructions=0;
  if(!ids.length){toast('请至少选择一个指令包');return;}
  ids.forEach(function(id){if(s026PlanReference(plan.id,id)){duplicatePackages+=1;return;}var item=s026State.packages.find(function(pkg){return pkg.id===id;});if(!item||item.scene!==plan.scene||item.status!=='上线')return;if(s026PlanPackageOverlap(plan.id,item).length){duplicateInstructions+=1;return;}s026State.projectPackages.push({projectId:plan.id,packageId:id,name:item.name,status:'上线',order:item.keys.slice(),offlineKeys:[],versionOverrides:{},addedBy:'当前演示用户',addedAt:s026Now()});added+=1;});
  var blocked=[];if(duplicatePackages)blocked.push(duplicatePackages+' 个指令包重复');if(duplicateInstructions)blocked.push(duplicateInstructions+' 个指令包存在指令重复');
  if(!added){toast(blocked.length?blocked.join('，')+'，无法导入':'暂无可导入的指令包');return;}
  s026CloseModal();s026Save();toast('已导入 '+added+' 个指令包'+(blocked.length?'；'+blocked.join('，')+'，未导入':''));
}
function s026RequestPlanPackageStatus(packageId,next,label){var plan=s026CurrentProject(),reference=s026PlanReference(plan.id,packageId);if(!reference)return;s026Modal('确认'+label,'确认将指令包 <b>'+s026Esc(packageId)+'</b> '+label+'？','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026SetPlanPackageStatus(\''+packageId+'\',\''+next+'\',\''+label+'\')">确认'+label+'</button>');}
function s026SetPlanPackageStatus(packageId,next,label){var plan=s026CurrentProject(),reference=s026PlanReference(plan.id,packageId),target=s026State.packages.find(function(item){return item.id===packageId;});if(!reference||!target)return;if(next==='上线')reference.offlineKeys=[];reference.status=next;s026CloseModal();s026Save();toast('指令包已'+label);}
function s026DeletePlanPackage(packageId){var plan=s026CurrentProject(),reference=s026PlanReference(plan.id,packageId);if(!reference||reference.status!=='待发布')return;s026State.projectPackages=s026State.projectPackages.filter(function(item){return item!==reference;});s026Save();toast('待发布指令包已删除');}
function s026OpenPlanPackageRename(packageId){var plan=s026CurrentProject(),reference=s026PlanReference(plan.id,packageId),item=s026State.packages.find(function(pkg){return pkg.id===packageId;});s026Modal('编辑指令包名称','<div class="s026-field"><label>指令包名称</label><input id="s026PlanPackageRename" maxlength="100" value="'+s026Esc(s026PlanPackageDisplayName(reference,item))+'"></div>','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026SavePlanPackageName(\''+packageId+'\')">保存</button>');}
function s026SavePlanPackageName(packageId){var reference=s026PlanReference(s026CurrentProject().id,packageId),name=document.getElementById('s026PlanPackageRename').value.trim();if(!name||name.length>100){toast('请输入 1 至 100 字符的指令包名称');return;}reference.name=name;s026CloseModal();s026Save();toast('指令包名称已更新');}
function s026OpenPlanPackageDetail(packageId){window.location.href='/data/collection-plans/package-detail?plan='+encodeURIComponent(s026CurrentProject().id)+'&package='+encodeURIComponent(packageId);}
function s026RenderPlanPackageDetail(){
  var plan=s026CurrentProject(),packageId=s026PageParams.get('package')||((s026State.projectPackages.find(function(item){return item.projectId===plan.id;})||{}).packageId),reference=s026PlanReference(plan.id,packageId),item=s026State.packages.find(function(pkg){return pkg.id===packageId;});if(!reference||!item)return;
  var rows=s026PlanPackageKeys(reference,item).map(function(key,index){var record=s026PlanPackageRecord(plan.id,key);if(!record)return '';var state=s026PlanVersionState(plan.id,item.id,key),target=Number(record.target||0),collected=Number(record.collected||0),threshold=s026PlanThresholdValue(record);return '<tr><td>'+(index+1)+'</td><td><span class="s026-code">'+record.id+'</span></td><td><span class="s026-name">'+s026Esc(record.instructionName)+'</span></td><td>'+s026Esc(record.iteration||s026InstructionIteration())+'</td><td><span class="s026-code">'+record.version+'</span></td><td class="s026-description-cell">'+s026Esc(record.description||'—')+'</td><td>'+s026Esc(record.difficulty||'—')+'</td><td>'+s026Esc(record.mirror)+'</td><td>'+s026Esc(record.props||'—')+'</td><td>'+s026Status(state)+'</td><td class="s026-plan-duration-cell">'+s026PlanProgress(collected,target)+'</td><td class="s026-plan-collected-cell">'+Number(record.planCollected||0).toFixed(1)+' h</td><td class="s026-plan-threshold-cell">'+threshold.toFixed(1)+' h</td><td class="s026-plan-operation-cell"><div class="s026-actions"><button class="s026-btn link" onclick="s026OpenThresholdAdjust(\''+item.id+'\',\''+key+'\')">阈值调整</button></div></td></tr>';}).join('');document.getElementById('s026PlanPackageDetailRows').innerHTML=rows||'<tr><td colspan="14"><div class="s026-empty">指令包内暂无指令版本</div></td></tr>';
}
function s026OpenThresholdAdjust(packageId,key){var plan=s026CurrentProject(),record=s026PlanPackageRecord(plan.id,key);if(!record||s026PlanPackageOwner(plan.id,key)!==s026PlanReference(plan.id,packageId))return;var collected=Number(record.collected||0),threshold=s026PlanThresholdValue(record);s026Modal('阈值调整','<div class="s026-field"><label>暂停阈值（小时）</label><input id="s026ThresholdValue" type="number" inputmode="decimal" min="'+collected+'" step="0.1" value="'+threshold.toFixed(1)+'" aria-describedby="s026ThresholdHint"><small class="s026-small" id="s026ThresholdHint">阈值不能小于 '+collected+' 小时（总已采集时长）；达到阈值后，指令自动暂停。</small></div>','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026SaveThreshold(\''+packageId+'\',\''+key+'\')">保存</button>');}
function s026SaveThreshold(packageId,key){var plan=s026CurrentProject(),source=s026PlanPackageRecord(plan.id,key),value=Number(document.getElementById('s026ThresholdValue').value),collected=Number(source&&source.collected||0);if(!source||!Number.isFinite(value)||value<collected){toast('暂停阈值不能小于已采集时长 '+collected.toFixed(1)+' h');return;}var record=s026EnsurePlanPackageRecord(plan.id,key);record.threshold=value;s026CloseModal();s026Save();toast('暂停阈值已更新');}

function s026StrategyLimitField(id,label,value,unit){var fixed=id==='s026StrategyInstruction',unlimited=!fixed&&(value==='无上限'||value==='无限制'),numberValue=unlimited?1:(Number(value)||1);return '<div class="s026-field"><label>'+label+'</label><select id="'+id+'Mode" onchange="s026ToggleStrategyLimit(\''+id+'\')">'+(fixed?'':'<option value="unlimited" '+(unlimited?'selected':'')+'>无限制</option>')+'<option value="limit" '+(!unlimited?'selected':'')+'>指定次数</option></select><div class="s026-limit-detail" id="'+id+'Detail" '+(unlimited?'hidden':'')+'><input id="'+id+'Value" type="number" inputmode="numeric" min="1" max="9999" step="1" value="'+numberValue+'"><span class="s026-limit-unit">'+unit+'</span></div></div>';}
function s026StrategyForm(item){return '<div class="s026-form-stack"><div class="s026-field"><label>版本号</label><input value="'+s026Esc(item.version)+'" disabled></div>'+s026StrategyLimitField('s026StrategySkip','跳过次数',item.skipLimit,'每人每天')+s026StrategyLimitField('s026StrategyInstruction','单条指令采集条数',item.perInstruction,'条 / 指令')+s026StrategyLimitField('s026StrategyHouse','单任务相同指令执行次数',(Number(item.perHouse)||1),'次 / 任务')+'</div>';}
function s026ToggleStrategyLimit(id){var mode=document.getElementById(id+'Mode'),detail=document.getElementById(id+'Detail');detail.hidden=mode.value==='unlimited';}
function s026ReadStrategyLimit(id){var mode=document.getElementById(id+'Mode').value,value=Number(document.getElementById(id+'Value').value);if(mode==='unlimited'&&id!=='s026StrategyInstruction')return '无限制';if(!Number.isInteger(value)||value<1||value>9999)return null;return value;}
function s026ReadStrategyConfig(){var skip=s026ReadStrategyLimit('s026StrategySkip'),instruction=s026ReadStrategyLimit('s026StrategyInstruction'),house=s026ReadStrategyLimit('s026StrategyHouse');if(skip===null||instruction===null||house===null){toast('指定次数须为 1 至 9999 的正整数');return null;}return {skipLimit:skip,perInstruction:instruction,perHouse:house};}
function s026StrategyConfigText(item){return '跳过 '+item.skipLimit+' / 每人每天 · 单条采集 '+item.perInstruction+' · 单任务相同指令 '+item.perHouse;}
function s026RenderStrategies(){var plan=s026CurrentProject(),rows=s026State.schemes.filter(function(item){return item.projectId===plan.id;}).map(function(item){var actions=[];if(item.status==='待发布')actions.push('<button class="s026-btn link" onclick="s026OpenStrategyEdit(\''+item.version+'\')">编辑</button><button class="s026-btn link" onclick="s026RequestStrategyPublish(\''+item.version+'\')">发布</button><button class="s026-btn link" onclick="s026DeleteStrategy(\''+item.version+'\')">删除</button>');if(item.status==='下线')actions.push('<button class="s026-btn link" onclick="s026RequestStrategyPublish(\''+item.version+'\')">上线</button>');if(item.status==='上线')actions.push('<button class="s026-btn link" onclick="s026SetStrategyStatus(\''+item.version+'\',\'下线\')">下线</button>');return '<tr><td><span class="s026-code">'+item.version+'</span></td><td>'+s026Status(item.status)+'</td><td>'+s026Esc(s026StrategyConfigText(item))+'</td><td>'+s026Esc(item.creator||'系统')+'<span class="s026-small">'+s026Esc(item.created)+'</span></td><td>'+s026Esc(item.publisher||'—')+'<span class="s026-small">'+s026Esc(item.published||'—')+'</span></td><td><div class="s026-actions">'+actions.join('')+'</div></td></tr>';}).join('');document.getElementById('s026StrategyTable').innerHTML='<div class="s026-table-wrap"><table class="s026-table s026-fixed-actions" style="min-width:1250px"><thead><tr><th>版本号</th><th>状态</th><th>策略配置</th><th>创建人及创建时间</th><th>发布人及发布时间</th><th>操作</th></tr></thead><tbody>'+(rows||'<tr><td colspan="6"><div class="s026-empty">当前采集方案尚无采集策略</div></td></tr>')+'</tbody></table></div>';}
function s026OpenStrategyCreate(){var plan=s026CurrentProject();if(s026State.schemes.some(function(item){return item.projectId===plan.id&&item.status==='待发布';})){toast('当前采集方案已有待发布策略');return;}var versions=s026State.schemes.filter(function(item){return item.projectId===plan.id;}).map(function(item){return Number(item.version.slice(1))||0;}),next=versions.length?Math.max.apply(null,versions)+1:1,item={version:'V'+next,skipLimit:'无限制',perInstruction:1,perHouse:1};s026OpenDrawer('新建采集策略','<div class="s026-drawer-form">'+s026StrategyForm(item)+'<div class="s026-drawer-form-foot"><button class="s026-btn" onclick="s026CloseDrawer()">取消</button><button class="s026-btn primary" onclick="s026CreateStrategy(\''+item.version+'\')">创建</button></div></div>');}
async function s026CreateStrategy(version){var snapshot=s026PlanConfigSnapshot(['schemes']);var config=s026ReadStrategyConfig();if(!config)return;s026State.schemes.push({projectId:s026CurrentProject().id,version:version,status:'待发布',skipLimit:config.skipLimit,perInstruction:config.perInstruction,perHouse:config.perHouse,creator:'当前演示用户',created:s026Now(),publisher:'—',published:'—'});if(!await s026SyncPlanConfig(snapshot))return;s026CloseDrawer();s026Save();toast('待发布采集策略已创建');}
function s026OpenStrategyEdit(version){var item=s026State.schemes.find(function(row){return row.projectId===s026CurrentProject().id&&row.version===version;});if(!item||item.status!=='待发布')return;s026OpenDrawer('编辑采集策略 '+version,'<div class="s026-drawer-form">'+s026StrategyForm(item)+'<div class="s026-drawer-form-foot"><button class="s026-btn" onclick="s026CloseDrawer()">取消</button><button class="s026-btn primary" onclick="s026SaveStrategy(\''+version+'\')">保存</button></div></div>');}
async function s026SaveStrategy(version){var snapshot=s026PlanConfigSnapshot(['schemes']);var config=s026ReadStrategyConfig(),item=s026State.schemes.find(function(row){return row.projectId===s026CurrentProject().id&&row.version===version;});if(!config||!item)return;item.skipLimit=config.skipLimit;item.perInstruction=config.perInstruction;item.perHouse=config.perHouse;if(!await s026SyncPlanConfig(snapshot))return;s026CloseDrawer();s026Save();toast('采集策略已保存');}
function s026RequestStrategyPublish(version){var plan=s026CurrentProject(),online=s026State.schemes.find(function(item){return item.projectId===plan.id&&item.status==='上线'&&item.version!==version;}),warning=online?'<div class="s026-notice">当前 '+online.version+' 已上线，确认后将自动下线。</div>':'';s026Modal('确认上线策略','确认上线采集策略 <b>'+s026Esc(version)+'</b>？'+warning,'<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn primary" onclick="s026SetStrategyStatus(\''+version+'\',\'上线\')">确认上线</button>');}
async function s026SetStrategyStatus(version,next){var snapshot=s026PlanConfigSnapshot(['schemes']);var plan=s026CurrentProject(),target=s026State.schemes.find(function(item){return item.projectId===plan.id&&item.version===version;});if(!target)return;if(next==='上线'){s026State.schemes.forEach(function(item){if(item.projectId===plan.id&&item.status==='上线')item.status='下线';});target.publisher='当前演示用户';target.published=s026Now();}target.status=next;if(!await s026SyncPlanConfig(snapshot))return;s026CloseModal();s026Save();toast('采集策略已'+next);}
async function s026DeleteStrategy(version){var snapshot=s026PlanConfigSnapshot(['schemes']);var plan=s026CurrentProject(),item=s026State.schemes.find(function(row){return row.projectId===plan.id&&row.version===version;});if(!item||item.status!=='待发布')return;s026State.schemes=s026State.schemes.filter(function(row){return row!==item;});if(!await s026SyncPlanConfig(snapshot))return;s026Save();toast('待发布采集策略已删除');}

function s026QueryPlanSuppliers(){s026SupplierFilters={nameQuery:(document.getElementById('s026SupplierNameQuery').value||'').trim().toLowerCase()};s026RenderPlanSuppliers();}
function s026ResetPlanSupplierFilters(){document.getElementById('s026SupplierNameQuery').value='';s026SupplierFilters={nameQuery:''};s026RenderPlanSuppliers();}
function s026RenderPlanSuppliers(){
  var plan=s026CurrentProject(),nameQuery=s026SupplierFilters.nameQuery;
  var rows=s026State.suppliers.filter(function(item){return item.projectId===plan.id&&(!nameQuery||item.name.toLowerCase().indexOf(nameQuery)>=0);}).map(function(item){return '<tr><td><span class="s026-code">'+s026PackageDisplayId(item.id)+'</span></td><td><span class="s026-name">'+s026Esc(item.name)+'</span></td><td><button class="s026-btn link" onclick="s026RequestDeletePlanSupplier(\''+item.id+'\')">删除</button></td></tr>';}).join('');
  document.getElementById('s026PlanSupplierTable').innerHTML='<div class="s026-table-wrap"><table class="s026-table"><thead><tr><th>供应商 ID</th><th>供应商名称</th><th>操作</th></tr></thead><tbody>'+(rows||'<tr><td colspan="3"><div class="s026-empty">没有匹配的供应商</div></td></tr>')+'</tbody></table></div>';
}
function s026OpenSupplierImport(){
  var plan=s026CurrentProject(),imported=s026State.suppliers.filter(function(item){return item.projectId===plan.id;}).map(function(item){return item.id;});
  var rows=s026State.supplierLibrary.filter(function(item){return item.valid&&(!s026IsAgentPlan(plan)||['SUP-DEMO-001','SUP-DEMO-003'].includes(item.id));}).map(function(item){var exists=imported.indexOf(item.id)>=0,duplicate=exists,duplicateNote=duplicate?'<span>重复供应商，不可导入</span>':'';return '<label class="s026-choice-row s026-supplier-candidate" data-name="'+s026Esc(item.name)+'"><input class="s026-supplier-choice" type="checkbox" value="'+item.id+'" '+(duplicate?'disabled':'')+'><span class="s026-choice-content"><b>'+item.id+' · '+s026Esc(item.name)+'</b>'+duplicateNote+'</span>'+s026Status(duplicate?'已导入':'可导入')+'</label>';}).join('');
  var search='<div class="s026-filter"><div class="s026-field grow"><label>供应商名称</label><input id="s026SupplierCandidateName" placeholder="输入供应商名称"></div><button class="s026-btn primary" onclick="s026FilterSupplierCandidates()">查询</button><button class="s026-btn" onclick="s026ResetSupplierCandidates()">重置</button></div>';
  s026OpenDrawer('导入供应商','<div class="s026-drawer-form">'+search+'<div class="s026-choice-list">'+rows+'</div><div class="s026-drawer-form-foot"><button class="s026-btn" onclick="s026CloseDrawer()">取消</button><button class="s026-btn primary" onclick="s026ImportPlanSuppliers()">确认导入</button></div></div>');
}
function s026FilterSupplierCandidates(){var nameQuery=(document.getElementById('s026SupplierCandidateName').value||'').trim().toLowerCase();document.querySelectorAll('.s026-supplier-candidate').forEach(function(row){row.style.display=!nameQuery||row.dataset.name.toLowerCase().indexOf(nameQuery)>=0?'flex':'none';});}
function s026ResetSupplierCandidates(){document.getElementById('s026SupplierCandidateName').value='';s026FilterSupplierCandidates();}
async function s026ImportPlanSuppliers(){var snapshot=s026PlanConfigSnapshot(['suppliers','supplierPlanAssignments']);var plan=s026CurrentProject(),ids=Array.from(document.querySelectorAll('.s026-supplier-choice:checked')).map(function(box){return box.value;});if(!ids.length){toast('请至少选择一个有效供应商');return;}ids.forEach(function(id){var library=s026State.supplierLibrary.find(function(item){return item.id===id;}),exists=s026State.suppliers.some(function(item){return item.projectId===plan.id&&item.id===id;});if(library&&library.valid&&!exists){s026State.suppliers.push({projectId:plan.id,id:id,name:library.name,status:'启用',collectors:0,tasks:0,hours:0,lastClaim:'—'});s026State.supplierPlanAssignments=s026State.supplierPlanAssignments||[];if(!s026State.supplierPlanAssignments.some(function(row){return row.projectId===plan.id&&row.supplierId===id;}))s026State.supplierPlanAssignments.push({projectId:plan.id,supplierId:id,assignedAt:s026Now()});}});if(!await s026SyncPlanConfig(snapshot))return;s026CloseDrawer();s026Save();toast('供应商已导入并默认启用');}
function s026RequestDeletePlanSupplier(id){var plan=s026CurrentProject(),item=s026State.suppliers.find(function(row){return row.projectId===plan.id&&row.id===id;});if(!item)return;s026Modal('删除供应商','确认从当前方案删除供应商 <b>'+s026Esc(item.name)+'</b>？仅解除方案关联，可重新导入。','<button class="s026-btn" onclick="s026CloseModal()">取消</button><button class="s026-btn danger" onclick="s026DeletePlanSupplier(\''+plan.id+'\',\''+id+'\')">删除</button>');}
async function s026DeletePlanSupplier(projectId,id){var snapshot=s026PlanConfigSnapshot(['suppliers','supplierPlanAssignments']);if(projectId!==s026CurrentProject().id)return;var exists=s026State.suppliers.some(function(row){return row.projectId===projectId&&row.id===id;});if(!exists)return;s026State.suppliers=s026State.suppliers.filter(function(row){return row.projectId!==projectId||row.id!==id;});s026State.supplierPlanAssignments=(s026State.supplierPlanAssignments||[]).filter(function(row){return row.projectId!==projectId||row.supplierId!==id;});if(!await s026SyncPlanConfig(snapshot))return;s026CloseModal();s026Save();toast('已从当前方案删除供应商，可重新导入');}

function s026RenderSuppliers(){var projectId=s026CurrentProject().id,items=s026State.suppliers.filter(function(item){return item.projectId===projectId;}),rows=items.map(function(item){return '<tr><td><span class="s026-code">'+s026PackageDisplayId(item.id)+'</span></td><td><span class="s026-name">'+item.name+'</span></td><td>'+s026Status(item.status)+'</td><td>'+item.collectors+'</td><td>'+item.hours.toFixed(1)+' h</td><td>'+item.tasks+'</td><td>'+item.lastClaim+'</td><td><button class="s026-btn link" onclick="s026ToggleSupplier(\''+item.id+'\')">'+(item.status==='启用'?'停用':'启用')+'</button></td></tr>';}).join('');document.getElementById('s026SupplierTable').innerHTML='<div class="s026-table-wrap"><table class="s026-table"><thead><tr><th>供应商 ID</th><th>名称</th><th>项目内状态</th><th>采集员</th><th>原始采集时长</th><th>任务数</th><th>最近领取</th><th>操作</th></tr></thead><tbody>'+(rows||'<tr><td colspan="8"><div class="s026-empty">当前项目尚未添加供应商</div></td></tr>')+'</tbody></table></div>';}
function s026AddSupplier(){var project=s026CurrentProject();if(s026State.suppliers.some(function(item){return item.projectId===project.id&&item.id==='SUP-DEMO-003';})){toast('示例供应商丙已在当前项目中');return;}s026State.suppliers.push({projectId:project.id,id:'SUP-DEMO-003',name:'示例供应商丙',status:'启用',collectors:0,hours:0,tasks:0,lastClaim:'—'});project.supplierCount+=1;project.enabledSuppliers+=1;s026Save();toast('已从本地供应商库添加示例供应商丙');}
function s026ToggleSupplier(id){var project=s026CurrentProject(),item=s026State.suppliers.find(function(row){return row.projectId===project.id&&row.id===id;});item.status=item.status==='启用'?'停用':'启用';project.enabledSuppliers=s026State.suppliers.filter(function(row){return row.projectId===project.id&&row.status==='启用';}).length;s026Save();toast(item.status==='停用'?'已停用，不能领取新指令包':'已启用供应商');}
function s026EdgeProject(){var requested=s026PageParams.get('project'),edge=s026State.edge,project=s026State.projects.find(function(item){return item.id===requested;})||s026State.projects.find(function(item){return item.name===edge.project;})||s026State.projects[0];edge.project=project.name;edge.projectId=project.id;return project;}
function s026EdgeListUrl(projectId){return '/data/edge-collection?project='+encodeURIComponent(projectId||s026State.edge.projectId||'CP260001');}
function s026EdgeDetailUrl(projectId,packageId){return '/data/edge-collection/package-detail?project='+encodeURIComponent(projectId||s026State.edge.projectId||'CP260001')+'&package='+encodeURIComponent(packageId);}
function s026OpenEdgePackageDetail(id){if(!s026RequireEdgeNetwork())return;var item=s026State.packages.find(function(row){return row.id===id;});if(!item){toast('未找到该指令包');return;}if(s026EdgePackageStatus(item,s026State.edge.projectId)==='已完成'){toast('已完成的指令包不可查看');return;}window.location.href=s026EdgeDetailUrl(s026State.edge.projectId,id);}
function s026ShowEdgePackageList(){window.location.href=s026EdgeListUrl(s026State.edge.projectId);}
function s026ReleasePackage(){s026ShowEdgePackageList();}
function s026EdgeAvailablePackages(){
  var project=s026EdgeProject();
  return s026State.packages.filter(function(item){
    var ref=s026PlanReference(project.id,item.id),status=s026EdgePackageStatus(item,project.id);
    return ref&&(!s026EdgeZone||item.zone===s026EdgeZone)&&((project.status==='上线'&&ref.status==='上线')||status==='采集中'||status==='已完成');
  });
}
function s026RenderEdgePropOptions(){
  var query=document.getElementById('s026EdgePropSearch').value.trim().toLowerCase(),project=s026EdgeProject();
  var props=new Set(window.CollectionAgent?.edgeProps(s026EdgeZone)||[]);
  if(s026EdgeSelectedProp)props.add(s026EdgeSelectedProp);
  s026EdgeAvailablePackages().forEach(item=>s026EdgePackageProps(item,project.id).forEach(prop=>props.add(prop)));
  var list=document.getElementById('s026EdgePropOptions');
  list.hidden=!query;
  document.getElementById('s026EdgePropSearch').setAttribute('aria-expanded',String(!!query));
  list.innerHTML=[...props].filter(prop=>prop.toLowerCase().includes(query)).sort().map(prop=>
    '<button type="button" role="option" class="s026-edge-prop-choice" data-edge-prop="'+s026Esc(prop)+'" aria-selected="'+(s026EdgeSelectedProp===prop)+'">'+s026Esc(prop)+'</button>').join('')||'<p>暂无匹配道具</p>';
}
function s026SetEdgeZone(zone){s026EdgeZone=zone;s026EdgePage=1;s026RenderEdge();}
function s026BindEdgeSearch(){
  var input=document.getElementById('s026EdgeIdSearch');
  if(S026_PAGE_MODE!=='edge'||s026PageParams.has('view')||s026PageParams.has('task'))return;
  var key='s026EdgeSearch:'+s026EdgeProject().id;
  var list=document.getElementById('s026EdgePropOptions'),search=document.getElementById('s026EdgePropSearch');
  try{
    var saved=JSON.parse(sessionStorage.getItem(key));
    if(saved){
      s026EdgeIdQuery=input.value=saved.id||'';
      s026EdgeSelectedProp=search.value=saved.prop??saved.props?.[0]??'';
      s026EdgeZone=saved.zone||'';
      s026EdgePage=Math.max(1,Math.floor(Number(saved.page)||1));
      s026EdgeSearchType=saved.type==='prop'||(!saved.type&&s026EdgeSelectedProp)?'prop':'id';
      var restore=()=>requestAnimationFrame(()=>window.scrollTo(0,saved.scroll||0));
      restore();
      window.addEventListener('s026-edge-packages-loaded',restore,{once:true});
    }
  }catch(error){}
  var linkedPackage=s026PageParams.get('package_id');
  if(linkedPackage){
    s026EdgeIdQuery=input.value=linkedPackage.trim().toLowerCase();
    s026EdgeSelectedProp=search.value='';
    s026EdgeZone='';
    s026EdgePage=1;
    s026EdgeSearchType='id';
  }
  window.addEventListener('pagehide',()=>{
    try{sessionStorage.setItem(key,JSON.stringify({id:s026EdgeIdQuery,prop:s026EdgeSelectedProp,type:s026EdgeSearchType,zone:s026EdgeZone,page:s026EdgePage,scroll:window.scrollY}));}catch(error){}
  });
  function activeInput(){return s026EdgeSearchType==='prop'?search:input;}
  function close(){
    list.hidden=true;
    activeInput().setAttribute('aria-expanded','false');
  }
  function showSuggestions(){
    if(!activeInput().value.trim()){close();return;}
    if(s026EdgeSearchType==='prop'){s026RenderEdgePropOptions();return;}
    var cards=s026EdgeIdMatches;
    list.innerHTML=cards.map(card=>'<button type="button" class="s026-edge-prop-choice" role="option" aria-selected="false" data-edge-id="'+
      s026Esc(card.id)+'">'+s026Esc(card.id)+' · '+s026Esc(card.name)+'</button>').join('')||'<p>暂无匹配指令包</p>';
    list.hidden=false;
    input.setAttribute('aria-expanded','true');
  }
  input.oninput=()=>{
    s026EdgeIdQuery=input.value.trim().toLowerCase();
    s026EdgePage=1;
    s026RenderEdge();
    showSuggestions();
  };
  search.oninput=()=>{
    s026EdgeSelectedProp='';
    s026EdgePage=1;
    s026RenderEdge();
    showSuggestions();
  };
  document.getElementById('s026EdgeSearchType').onchange=event=>{
    close();
    s026EdgeSearchType=event.target.value;
    s026EdgePage=1;
    list.setAttribute('aria-label',s026EdgeSearchType==='prop'?'匹配道具':'匹配指令包');
    s026RenderEdge();
    activeInput().focus();
  };
  document.getElementById('s026EdgeClearId').onclick=()=>{
    var field=activeInput();
    field.value='';
    field.oninput();
    field.focus();
  };
  function choose(choice){
    if(s026EdgeSearchType==='prop')s026EdgeSelectedProp=search.value=choice.dataset.edgeProp;
    else{
      input.value=choice.dataset.edgeId;
      s026EdgeIdQuery=input.value.toLowerCase();
    }
    s026EdgePage=1;
    s026RenderEdge();
    activeInput().focus();
    close();
  }
  list.setAttribute('aria-label',s026EdgeSearchType==='prop'?'匹配道具':'匹配指令包');
  var optionSelector='[data-edge-prop],[data-edge-id]';
  list.onmousedown=event=>{if(event.target.closest(optionSelector))event.preventDefault();};
  list.onclick=event=>{var choice=event.target.closest(optionSelector);if(choice)choose(choice);};
  input.closest('.s026-edge-id-search').addEventListener('focusout',event=>{
    if(!event.currentTarget.contains(event.relatedTarget))close();
  });
  input.closest('.s026-edge-id-search').addEventListener('keydown',event=>{
    var field=activeInput();
    if(event.key==='Escape'){field.focus();close();return;}
    if(event.key==='ArrowDown'&&event.target===field&&list.hidden)showSuggestions();
    if(list.hidden||!['ArrowDown','ArrowUp','Enter'].includes(event.key))return;
    if(event.key==='Enter'&&event.target!==field)return;
    event.preventDefault();
    var choices=[...list.querySelectorAll(optionSelector)],index=choices.indexOf(event.target);
    if(event.key==='Enter'){if(choices[0])choose(choices[0]);return;}
    (choices[index+(event.key==='ArrowDown'?1:-1)]||field).focus();
  });
  window.addEventListener('s026-edge-packages-loaded',()=>{if(!list.hidden)showSuggestions();},{once:true});
}
function s026ConnectDevice(){s026SetConnection('bluetooth',true);}
function s026SetEdgeStatusFilter(status){if(!s026EdgeReady())return;s026EdgeStatusFilter=status;s026RenderEdgeWork();}
function s026Collect(key){if(!s026RequireEdgeNetwork())return;
  if(!s026EdgeReady()){toast('请先连接采集设备（蓝牙和设备 Wi-Fi）');return;}var instance=s026ActiveEdgeInstance(key);if(!instance||['待采集','采集中'].indexOf(instance.status)<0)return;
  Object.keys(s026State.edge.instances).forEach(function(other){if(other!==key&&s026State.edge.instances[other].status==='采集中')s026State.edge.instances[other].status='待采集';});
  instance.status='采集中';instance.reason='';s026PersistState();
  var edge=s026State.edge;window.location.href=s026EdgeDetailUrl(edge.activeProjectId,edge.activePackage)+'&instruction='+encodeURIComponent(key);
}
function s026OpenSkip(key){if(!s026RequireEdgeNetwork())return;
  if(!s026EdgeReady()){toast('请先连接采集设备（蓝牙和设备 Wi-Fi）');return;}var instance=s026ActiveEdgeInstance(key);if(!instance||['待采集','采集中'].indexOf(instance.status)<0)return;
  var mask=document.getElementById('s026EdgeSkipMask'),reason=document.getElementById('s026SkipReason'),note=document.getElementById('s026SkipNote');if(!mask)return;s026EdgeSkipKey=key;if(reason)reason.selectedIndex=0;if(note)note.value='';mask.classList.add('active');mask.setAttribute('aria-hidden','false');requestAnimationFrame(function(){if(reason)reason.focus();});
}
function s026CloseEdgeSkip(event){if(event&&event.target!==event.currentTarget)return;var mask=document.getElementById('s026EdgeSkipMask');if(mask){mask.classList.remove('active');mask.setAttribute('aria-hidden','true');}s026EdgeSkipKey='';}
function s026ConfirmSkip(key){if(!s026RequireEdgeNetwork())return;
  if(!s026EdgeReady()){s026CloseEdgeSkip();toast('请先连接采集设备（蓝牙和设备 Wi-Fi）');return;}key=key||s026EdgeSkipKey;var instance=s026ActiveEdgeInstance(key),reason=document.getElementById('s026SkipReason').value,note=document.getElementById('s026SkipNote').value.trim();if(!instance||['待采集','采集中'].indexOf(instance.status)<0)return;
  instance.status=instance.collected>0?'未采满':'已跳过';instance.reason=reason+(note?'：'+note:'');s026CloseEdgeSkip();s026Save();toast('已记录跳过结果，请手动选择下一条指令');
}
function s026WithdrawInstance(key){
  if(!s026EdgeReady())return;var instance=s026ActiveEdgeInstance(key);if(!instance||['已跳过','未采满'].indexOf(instance.status)<0)return;instance.status='待采集';instance.reason='';s026Save();toast('已撤回，已采集数据保留');
}
function s026EdgeInstanceKey(item,key,projectId){return (projectId||s026State.edge.projectId)+'::'+item.id+'::'+key;}
function s026EdgeCompletedKey(projectId,packageId){return projectId+'::'+packageId;}
function s026EdgePackageRecords(item,projectId){var reference=s026PlanReference(projectId,item.id),keys=reference?s026PlanPackageKeys(reference,item):[];return keys.map(function(key){var record=s026PlanPackageRecord(projectId,key);if(!record)return null;var result=Object.assign({},record);result.status=s026PlanVersionState(projectId,item.id,key);return result;}).filter(Boolean);}
function s026EdgeExecuted(instance){return !!instance&&['已采满','已跳过','未采满','已执行','已采集'].indexOf(instance.status)>=0;}
function s026EdgeClaimableRecords(item,projectId){return s026EdgePackageRecords(item,projectId).filter(function(record){return record.status==='上线'&&record.application==='启用'&&!s026EdgeExecuted(s026EdgeDisplayInstance(item,record,projectId,false));});}
function s026EdgePackageProps(item,projectId){var props=[],active=s026EdgePackageStatus(item,projectId)==='采集中',records=active?s026EdgeTaskRecords(item,projectId).filter(function(record){return !s026EdgeExecuted(s026State.edge.instances[record.instanceKey]);}):s026EdgeClaimableRecords(item,projectId);records.forEach(function(record){String(record.props||'').split('、').forEach(function(prop){prop=prop.trim();if(prop&&prop!=='—'&&props.indexOf(prop)<0)props.push(prop);});});return props;}
function s026EdgeTaskRecords(item,projectId){
  var edge=s026State.edge,records=edge.taskSnapshots[projectId+'::'+item.id]||s026EdgePackageRecords(item,projectId);
  return records.map(function(record){return Object.assign({},record,{instanceKey:s026EdgeInstanceKey(item,record.key,projectId)});}).filter(function(record){var instance=edge.instances[record.instanceKey];return instance&&instance.packageId===item.id;});
}
function s026EdgePackageStatus(item,projectId){var edge=s026State.edge,planId=projectId||edge.projectId;if(edge.completedPackages.indexOf(s026EdgeCompletedKey(planId,item.id))>=0)return '已完成';if(edge.activePackage===item.id&&edge.activeProjectId===planId)return '采集中';var reference=s026PlanReference(planId,item.id);if(reference&&reference.claimedBy)return '被占用';return reference&&reference.status==='上线'?'待领取':'不可领取';}
function s026EdgeActiveSummaries(){
  var edge=s026State.edge,projectId=edge.activeProjectId;
  var item=s026State.packages.find(pkg=>pkg.id===edge.activePackage);
  var summaries=window.CollectionAgent?.activeEdgePackages()||[];
  if(item&&s026EdgePackageStatus(item,projectId)==='采集中'){
    var activeRecord=s026EdgeTaskRecords(item,projectId).find(record=>edge.instances[record.instanceKey]?.status==='采集中');
    var url=s026EdgeDetailUrl(projectId,item.id);
    if(activeRecord)url+='&instruction='+encodeURIComponent(activeRecord.instanceKey);
    summaries.unshift({id:s026PackageDisplayId(item.id),name:item.name,url:url});
  }
  var panel=document.getElementById('s026EdgeActivePackages');
  panel.hidden=!summaries.length;
  panel.innerHTML=summaries.map(item=>'<a class="s026-edge-active-summary" data-edge-network-required href="'+s026Esc(item.url)+'"><span class="s026-edge-active-copy">'+
    '<span class="s026-edge-active-id"><span>采集中</span><span class="s026-code">'+s026Esc(item.id)+'</span></span>'+
    '<strong title="'+s026Esc(item.name)+'">'+s026Esc(item.name)+'</strong></span><span class="s026-edge-resume">继续采集 ›</span></a>').join('');
  return summaries;
}
function s026RenderEdge(){
  var edge=s026State.edge,edgeProject=s026EdgeProject(),edgeProjectId=edgeProject.id,canOffer=edgeProject.status==='上线',zones=['','厨房','卧室','客厅','卫生间','书房'],tabs=document.getElementById('s026EdgeZoneTabs');
  if(tabs)tabs.innerHTML=zones.map(function(zone){return '<button class="s026-edge-zone-tab '+(s026EdgeZone===zone?'active':'')+'" type="button" onclick="s026SetEdgeZone(\''+zone+'\')">'+(zone||'全部')+'</button>';}).join('');
  var active=s026EdgeActiveSummaries();
  var isProp=s026EdgeSearchType==='prop';
  var available=s026EdgeAvailablePackages(),query=isProp?'':s026EdgeIdQuery,prop=isProp?s026EdgeSelectedProp:'';
  var packages=available.filter(item=>s026PackageDisplayId(item.id).toLowerCase().includes(query)&&(!prop||s026EdgePackageProps(item,edgeProjectId).includes(prop)));
  packages.sort(function(a,b){var rank={'采集中':0,'待领取':1,'被占用':2,'已完成':3,'不可领取':4};return rank[s026EdgePackageStatus(a,edgeProjectId)]-rank[s026EdgePackageStatus(b,edgeProjectId)];});
  var agent=window.CollectionAgent?.filterEdgePackages(s026EdgeZone,prop,query);
  var list=document.getElementById('s026EdgePackages');
  var clear=document.getElementById('s026EdgeClearId'),propInput=document.getElementById('s026EdgePropSearch');
  document.getElementById('s026EdgeSearchType').value=s026EdgeSearchType;
  document.getElementById('s026EdgeIdSearch').hidden=isProp;
  clear.hidden=!(isProp?propInput.value:query);
  clear.setAttribute('aria-label',isProp?'清空道具筛选':'清空指令包 ID');
  propInput.hidden=!isProp;
  var cards=document.createElement('template');
  cards.innerHTML=packages.map(function(item){
    var status=s026EdgePackageStatus(item,edgeProjectId),records=s026EdgeClaimableRecords(item,edgeProjectId),available=status==='已完成'?0:records.length,actions='';
    if(status==='采集中')actions='<button class="s026-btn primary" onclick="s026OpenEdgePackageDetail(\''+item.id+'\')">采集</button>';else if(status==='待领取')actions='<button class="s026-btn" onclick="s026OpenEdgePackageDetail(\''+item.id+'\')">查看</button><button class="s026-btn primary" '+(edge.activePackage&&s026EdgeNetworkConnected?'disabled':'')+' onclick="s026ClaimPackage(\''+item.id+'\')">领取</button>';
    var packageProps=s026EdgePackageProps(item,edgeProjectId),props=packageProps.map(function(prop){return '<span class="s026-prop">'+s026Esc(prop)+'</span>';}).join('');
    return '<article data-package-id="'+s026PackageDisplayId(item.id)+'" class="s026-edge-package '+(status==='采集中'?'active ':'')+(status==='已完成'?'completed':'')+'"><div class="s026-edge-package-head"><div><div class="s026-edge-identity-line"><span class="s026-code">'+s026PackageDisplayId(item.id)+'</span><span class="s026-edge-zone">'+s026Esc(item.zone)+'</span></div><h3>'+s026Esc(item.name)+'</h3></div>'+s026Status(status)+'</div>'+(status==='已完成'?'':'<div class="s026-edge-field"><b>道具（'+packageProps.length+'）</b><div class="s026-props">'+props+'</div></div>')+'<div class="s026-package-meta">'+(status==='待领取'?'<span>可采集指令数 <b>'+available+'</b></span>':'<span></span>')+'<div class="s026-actions">'+actions+'</div></div></article>';
  }).join('');
  var all=[...cards.content.children,...(agent||[])];
  if(query)all.sort((a,b)=>Number(b.dataset.packageId.toLowerCase()===query)-Number(a.dataset.packageId.toLowerCase()===query));
  s026EdgeIdMatches=all.map(card=>({id:card.dataset.packageId,name:card.querySelector('h3').textContent}));
  active.forEach(item=>{
    if(item.id.toLowerCase().includes(query)&&!s026EdgeIdMatches.some(match=>match.id===item.id))s026EdgeIdMatches.push(item);
  });
  if(query)s026EdgeIdMatches.sort((a,b)=>Number(b.id.toLowerCase()===query)-Number(a.id.toLowerCase()===query));
  var activeIds=new Set(active.map(item=>item.id));
  var normal=all.filter(card=>!activeIds.has(card.dataset.packageId));
  var pageSize=10,totalPages=Math.max(1,Math.ceil(normal.length/pageSize));
  s026EdgePage=Math.min(s026EdgePage,totalPages);
  list.replaceChildren(...normal.slice((s026EdgePage-1)*pageSize,s026EdgePage*pageSize));
  if(!all.length&&!active.some(item=>query&&item.id.toLowerCase().includes(query))){
    list.innerHTML='<div class="s026-empty">'+(query||prop?'未找到匹配的指令包':(canOffer?'当前工作区暂无指令包':'采集方案已暂停或下线'))+'</div>';
  }
  var nav=document.getElementById('s026EdgePagination');
  nav.hidden=totalPages===1;
  nav.innerHTML='<button type="button" class="s026-btn" data-page-step="-1" '+(s026EdgePage===1?'disabled':'')+'>上一页</button>'+
    '<span aria-live="polite">'+s026EdgePage+' / '+totalPages+'</span>'+
    '<button type="button" class="s026-btn" data-page-step="1" '+(s026EdgePage===totalPages?'disabled':'')+'>下一页</button>';
  nav.onclick=event=>{
    var button=event.target.closest('[data-page-step]');
    if(!button||button.disabled)return;
    var step=Number(button.dataset.pageStep);
    s026EdgePage+=step;
    s026RenderEdge();
    (nav.querySelector('[data-page-step="'+step+'"]:not(:disabled)')||nav.querySelector('button:not(:disabled)'))?.focus({preventScroll:true});
  };
}
function s026ClaimPackage(id){if(!s026RequireEdgeNetwork())return;
  var edge=s026State.edge;if(edge.activePackage){toast('当前已有执行中的指令包');return;}
  var item=s026State.packages.find(function(row){return row.id===id;}),plan=s026State.projects.find(function(row){return row.id===edge.projectId;}),reference=plan&&s026PlanReference(plan.id,id);if(!item||!plan||!reference||reference.status!=='上线'||reference.claimedBy){toast('当前指令包不可领取');return;}
  var records=s026EdgeClaimableRecords(item,plan.id);if(plan.status!=='上线'||!records.length){toast('当前指令包没有可领取的指令版本');return;}
  var executed=s026EdgeEntries(item,plan.id,false).filter(function(entry){return s026EdgeExecuted(edge.instances[entry.record.instanceKey]);}).map(function(entry){return entry.record;});
  edge.activePackage=id;edge.activeProjectId=plan.id;edge.taskSnapshots[plan.id+'::'+id]=s026Clone(records.concat(executed));records.forEach(function(record){edge.instances[s026EdgeInstanceKey(item,record.key,plan.id)]={packageId:id,status:'待采集',collected:0,required:5,elapsedSeconds:0,reason:''};});s026Save();window.location.href=s026EdgeDetailUrl(plan.id,id);
}
function s026EdgeDisplayInstance(item,record,projectId,isActive){var instance=s026State.edge.instances[s026EdgeInstanceKey(item,record.key,projectId)];var history=(s026State.edge.submittedHistory[projectId+'::'+item.id]||[]).find(function(row){return row.record.key===record.key;});if(!isActive&&history)return history.instance;if(instance&&(isActive||s026EdgeExecuted(instance)))return instance;return {status:record.status==='上线'?'待领取':(record.status==='暂停'&&Number(record.collected)>=Number(record.target)?'已执行':record.status),collected:0,required:5,reason:''};}
function s026FinishInstruction(key,projectId,packageId){
  var instance=s026ActiveEdgeInstance(key);
  if(instance&&instance.status==='采集中'){instance.status='待采集';s026PersistState();}
  window.location.href=s026EdgeDetailUrl(projectId,packageId);
}
function s026RenderCapture(project,pkg,entry,footer){
  var record=entry.record,instance=entry.instance,key=record.instanceKey,ready=s026EdgeReady();
  var recording=instance.status==='采集中';
  footer.innerHTML='<button class="s026-btn s026-edge-submit" onclick="s026FinishInstruction(\''+key+'\',\''+project.id+'\',\''+pkg.id+'\')">完成</button>';
  return '<h3 class="s026-capture-package">'+s026Esc(project.name)+' / '+s026Esc(pkg.name)+'</h3>'+
    '<section class="s026-capture-card"><h4>录制状态</h4>'+s026Status(recording?'采集中':instance.status)+
    (ready&&recording?'<button class="s026-btn primary" onclick="s026DemoCollectOne(\''+key+'\')">采集一条（演示）</button>':'')+'</section>'+
    '<section class="s026-capture-card"><h4>指令版本信息</h4><dl><div><dt>指令版本</dt><dd>#'+s026Esc(record.id)+' · '+s026Esc(record.version)+'</dd></div><div><dt>名称</dt><dd>'+s026Esc(record.instructionName)+'</dd></div><div><dt>道具</dt><dd>'+s026Esc(record.props)+'</dd></div><div><dt>描述</dt><dd>'+s026Esc(record.description)+'</dd></div></dl></section>'+
    '<section class="s026-capture-card"><h4>采集进度</h4><strong class="s026-capture-count">'+instance.collected+' / '+instance.required+'</strong></section>'+
    '<section class="s026-capture-card"><h4>统计数据</h4><dl><div><dt>有效采集时长</dt><dd>'+s026Elapsed(instance.elapsedSeconds)+'</dd></div><div><dt>上一条时长</dt><dd>'+s026Elapsed(instance.lastSeconds)+'</dd></div></dl></section>'+
    '<section class="s026-capture-card"><h4>数据路径</h4><p>演示采集 / '+s026Esc(project.id)+' / '+s026Esc(pkg.id)+'</p></section>';
}
function s026RenderEdgeWork(){
  s026RenderConnections();var edge=s026State.edge,project=s026EdgeProject(),requestedPackage=s026PageParams.get('package')||edge.activePackage,pkg=s026State.packages.find(function(item){return item.id===requestedPackage;}),workPane=document.getElementById('s026EdgeWork'),backUrl=s026EdgeListUrl(project.id),back=document.getElementById('s026EdgeDetailBack'),headerBack=document.getElementById('s026BackToEdgePackages');
  var screenTitle=document.getElementById('s026EdgeScreenTitle'),workFooter=document.getElementById('s026EdgeWorkFooter');
  workFooter.replaceChildren();
  var captureKey=S026_PAGE_MODE==='edge-package-detail'?s026PageParams.get('instruction'):null;
  screenTitle.textContent=captureKey?'采集详情':'指令包详情';
  if(S026_PAGE_MODE==='edge-package-detail')document.querySelector('.s026-head h1').textContent=captureKey?'端侧采集 / 采集详情':'端侧采集 / 指令包详情';
  if(captureKey&&pkg)backUrl=s026EdgeDetailUrl(project.id,pkg.id);
  if(back)back.href=backUrl;
  if(headerBack){headerBack.href=backUrl;headerBack.textContent=captureKey?'返回指令包详情':'返回指令包列表';}
  if(!pkg||!s026PlanReference(project.id,pkg.id)){workPane.innerHTML='<div class="s026-empty">未找到该任务指令包</div>';return;}
  var packageStatus=s026EdgePackageStatus(pkg,project.id),isActive=packageStatus==='采集中';
  var entries=s026EdgeEntries(pkg,project.id,isActive),ready=s026EdgeReady(),unfinished=entries.some(function(entry){return ['待采集','采集中'].indexOf(entry.instance.status)>=0;}),statuses=['','待采集','已跳过','已采满','未采满'];
  if(captureKey){
    var entry=entries.find(function(item){return item.record.instanceKey===captureKey;});
    if(entry&&isActive&&back)back.onclick=function(event){event.preventDefault();s026FinishInstruction(captureKey,project.id,pkg.id);};
    if(entry&&isActive&&headerBack)headerBack.onclick=back.onclick;
    workPane.innerHTML=entry&&isActive?s026RenderCapture(project,pkg,entry,workFooter):'<div class="s026-empty">该指令当前不可采集</div>';
    return;
  }
  var progress=isActive?'<div class="s026-edge-progress">'+statuses.map(function(status){var count=status?entries.filter(function(entry){return entry.instance.status===status;}).length:entries.length;return '<button type="button" '+(ready?'':'disabled')+' class="'+(s026EdgeStatusFilter===status?'active':'')+'" onclick="s026SetEdgeStatusFilter(\''+status+'\')"><span>'+(status||'全部')+'</span><b>'+count+'</b></button>';}).join('')+'</div>':'';
  var visible=isActive&&s026EdgeStatusFilter?entries.filter(function(entry){return entry.instance.status===s026EdgeStatusFilter;}):entries,rows=visible.map(function(entry){return s026RenderEdgeInstance(entry,isActive);}).join('');
  var footer=isActive?'<button class="s026-btn primary s026-edge-submit" '+(s026EdgeNetworkConnected&&(unfinished||!ready)?'disabled':'')+' onclick="s026FinishPackage()">提交指令包</button>':(packageStatus==='待领取'?'<button class="s026-btn primary s026-edge-submit" '+(edge.activePackage&&s026EdgeNetworkConnected?'disabled':'')+' onclick="s026ClaimPackage(\''+pkg.id+'\')">领取指令包</button>':'');
  workPane.innerHTML='<div class="s026-edge-summary"><div><div class="s026-edge-identity-line"><span class="s026-code">'+s026PackageDisplayId(pkg.id)+'</span><span class="s026-edge-zone">'+s026Esc(pkg.zone)+'</span></div><h3>'+s026Esc(pkg.name)+'</h3></div>'+s026Status(packageStatus)+'</div>'+progress+'<div class="s026-instance-list">'+(rows||'<div class="s026-empty">当前状态暂无指令</div>')+'</div>';
  workFooter.innerHTML=footer;
}
function s026FinishPackage(){if(!s026RequireEdgeNetwork())return;
  var edge=s026State.edge;if(!s026EdgeReady()){toast('请先连接采集设备（蓝牙和设备 Wi-Fi）');return;}var id=edge.activePackage,projectId=edge.activeProjectId||edge.projectId,pkg=s026State.packages.find(function(item){return item.id===id;});if(!pkg)return;
  if(s026EdgeTaskRecords(pkg,projectId).some(function(record){return ['待采集','采集中'].indexOf(edge.instances[record.instanceKey].status)>=0;})){toast('仍有待采集或采集中的指令，暂不可提交');return;}
  var key=s026EdgeCompletedKey(projectId,id);s026ArchiveEdgeTask(edge,key);if(edge.completedPackages.indexOf(key)<0)edge.completedPackages.push(key);edge.activePackage='';s026Save();toast('指令包已提交');window.location.href=s026EdgeListUrl(projectId);
}
function s026RenderMonitor(){var project=s026CurrentProject(),referenced=s026ProjectPackageIds(project.id),activePackage=s026State.edge.activeProjectId===project.id?s026State.packages.find(function(item){return item.id===s026State.edge.activePackage&&referenced.indexOf(item.id)>=0;}):null,completed=s026State.edge.completedPackages.filter(function(key){var parts=key.split('::');return parts[0]===project.id&&referenced.indexOf(parts[1])>=0;}).length,active=activePackage?1:0,hours=project.id==='CP260001'?'429.2':'0.0';document.getElementById('s026Monitor').innerHTML='<div class="s026-kpis"><div class="s026-kpi"><span>原始采集时长</span><b>'+hours+' h</b><small>仅本地演示口径</small></div><div class="s026-kpi"><span>指令包执行中</span><b>'+active+'</b><small>当前浏览器状态</small></div><div class="s026-kpi"><span>已完成指令包</span><b>'+completed+'</b><small>当前浏览器状态</small></div><div class="s026-kpi"><span>设备连接率</span><b>'+(s026State.edge.connected&&project.id==='CP260001'?'100%':'0%')+'</b><small>演示设备 1 台</small></div></div><div class="s026-notice">监控维度、刷新频率、异常口径与导出要求尚未在方案中定义，因此本阶段不推断生产统计规则。</div>';}

function s026RenderAll(){s026RenderBatches();s026RenderApprovals();s026RenderApprovalDetail();s026RenderLibrary();s026RenderPlanList();s026RenderSupplierPlans();s026RenderSupplierPlanDetail();s026RenderPackageManagement();s026RenderPackageDetail();s026RenderPlanSurfaces();s026RenderEdge();s026RenderEdgeWork();s026ApplyPageMode();}
s026BindEdgeSearch();s026RenderAll();s026RenderEdgeNetwork();
</script>
<script src="/static/instruction_management/batch-packages.js"></script>
"""
