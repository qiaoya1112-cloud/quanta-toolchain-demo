"""S028 local product prototype: role-scoped collection lifecycle, persisted atomically."""
import base64
import copy
import secrets
from werkzeug.security import generate_password_hash
import json
import math
import sqlite3
import uuid
import re
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from s028_catalog import migrate_s028, instruction_matches
from s028_addresses import REGIONS, PLACES, address_fields, migrate_homes

from flask import abort, current_app, jsonify, redirect, render_template, request, session, send_from_directory

SCENES = {"家庭": ["厨房", "客厅", "卧室", "卫生间", "阳台"], "办公": ["工位", "会议室", "茶水间"], "商业": ["零售区", "仓储区"]}
SCENE_ATTRIBUTES = {"家庭": ["真实家庭", "民宿酒店", "人工搭建"], "办公": ["真实家庭", "搭建场景", "真实办公", "真实商业"], "商业": ["真实家庭", "搭建场景", "真实办公", "真实商业"]}
ATTRIBUTES = list(dict.fromkeys(value for values in SCENE_ATTRIBUTES.values() for value in values))
REASON = "请补充厨房全景照片，并核对房源面积。"


def seed():
    props = [{"id": "P01", "category": "水果", "name": "苹果"}, {"id": "P02", "category": "水果", "name": "香蕉"}, {"id": "P03", "category": "餐厨", "name": "碗"}, {"id": "P04", "category": "餐厨", "name": "杯子"}, {"id": "P05", "category": "清洁用品", "name": "抹布"}]
    homes = []
    for i, (address, area, status, supplier) in enumerate([
        ("上海市浦东新区 · 张江路128号2室", 90, "已通过", "01"),
        ("上海市徐汇区 · 漕溪路56号101室", 65, "待审核", "01"),
        ("杭州市余杭区 · 文一西路88号3室", 80, "已驳回", "01"),
        ("苏州市工业园区 · 星湖街168号", 120, "已通过", "03"),
    ], 1):
        homes.append(dict(id=f"H{i:03}", address=address, area=area, scene="家庭", workspaces=["厨房", "客厅"], attribute="真实家庭", photos={w: "/static/annotation_workbench/assets/frame.png" for w in ["厨房", "客厅"]}, props=["P01", "P03", "P04"], supplier_id=supplier, creator="供应商" if i < 4 else "管理员", status=status, hour_limit=area * .5, task_limit=1, reason=REASON if status == "已驳回" else "", history=[dict(action=status, actor="管理员", time="2026-10-19 09:00", reason=REASON if status == "已驳回" else "")]))
    tasks = [dict(id="T001", name="家庭厨房预训练采集", home_id="H001", project="预训练", plan_type="指令包", plan_id="C03", self_check=True, supplier_id="01", created="2026-10-19 09:00", status="采集中", hour_limit=45)]
    records = [dict(id=f"D{i:04}", task_id="T001", supplier_id="01", collector=["郭文静", "李燕", "刘立斌"][i % 3], collected="2026-10-19 10:30", duration=120 + i * 15, result=["待自检", "合格", "不合格"][i % 3], reason="画面遮挡" if i % 3 == 2 else "", downstream="待质检" if i % 3 == 1 else "待自检" if i % 3 == 0 else "未流转", final_result="不合格" if i == 4 else "合格" if i == 1 else "-", final_reason="夹爪超出画面" if i == 4 else "", image="/static/annotation_workbench/assets/frame.png") for i in range(1, 7)]
    extra = dict(homes[0], id="H005", address="上海市闵行区 · 莘松路66号2室", area=70, hour_limit=35, photos=dict(homes[0]["photos"]), history=list(homes[0]["history"]))
    homes.append(extra)
    tasks.append(dict(id="T002", name="家庭无指令探索采集", home_id="H005", project="预训练", plan_type="无指令", plan_id="C01", self_check=False, supplier_id="01", created="2026-10-19 09:20", status="采集中", hour_limit=35))
    records.append(dict(id="D0007", task_id="T002", supplier_id="01", collector="郭文静", collected="2026-10-19 11:00", duration=150, result="无需自检", reason="", downstream="待质检", final_result="-", final_reason="", image="/static/annotation_workbench/assets/frame.png"))
    return dict(homes=homes, props=props, categories=["水果", "餐厨", "清洁用品"], prop_requests=[], tasks=tasks, records=records, users=[dict(id="U01", name="郭文静", supplier_id="01", role="采集员", enabled=True), dict(id="U02", name="李燕", supplier_id="01", role="采集员", enabled=True)], plans=[dict(id="C01", name="家庭自由探索方案", type="无指令"), dict(id="C02", name="厨房单指令采集方案", type="指令"), dict(id="C03", name="家庭整理指令包方案", type="指令包")])


@contextmanager
def state():
    path = current_app.config.get("S028_DB", str(Path(current_app.instance_path) / "s028.sqlite3"))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path, timeout=15) as db:
        db.execute("CREATE TABLE IF NOT EXISTS product_state (id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT body FROM product_state WHERE id=1").fetchone()
        data = json.loads(row[0]) if row else seed()
        migrate_homes(data)
        migrate_s028(data)
        yield data
        db.execute("INSERT OR REPLACE INTO product_state VALUES (1, ?)", (json.dumps(data, ensure_ascii=False),))


def role():
    return session.get("s028_role", "admin")


def supplier_id():
    return session.get("s028_supplier", "01")


def require_admin():
    if role() != "admin":
        abort(403, description="仅管理员可以执行此操作")


def find(items, ident):
    item = next((x for x in items if x["id"] == ident), None)
    if item is None:
        abort(404)
    return item


def own(item):
    if role() == "supplier" and item["supplier_id"] != supplier_id():
        abort(403)


def new_id(items, prefix):
    return prefix + str(max([int(x["id"][len(prefix):]) for x in items] + [0]) + 1).zfill(3)


def number(value, label, integer=False):
    try:
        result = float(value)
        if not math.isfinite(result) or result <= 0 or (integer and not result.is_integer()):
            raise ValueError()
        return int(result) if integer else result
    except (ValueError, TypeError):
        raise ValueError(f"请输入有效的{label}")


def text(value, label, limit=500):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError(f"请填写{label}（最多{limit}字）")
    return value.strip()


def task_quota(body):
    return None if body.get('unlimited') else number(body.get('task_limit', 1), '可创建任务数', True)


def identifier(value, label):
    value = text(value, label, 64)
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}', value):
        raise ValueError(f'{label}需以英文字母开头，只能包含英文字母、数字和下划线')
    return value


def history(item, action, reason=""):
    item.setdefault("history", []).append(dict(action=action, actor="管理员" if role() == "admin" else "供应商01", time=datetime.now().strftime("%Y-%m-%d %H:%M"), reason=reason))


def media_directory():
    return Path(current_app.config.get('S028_MEDIA_DIR', Path(current_app.instance_path) / 's028-media'))


def valid_workspace_video(url):
    if not isinstance(url, str): return False
    match = re.fullmatch(r'/data/s028/media/([a-f0-9]{32}\.(?:mp4|mov|webm))', url)
    return bool(match and (media_directory() / match.group(1)).is_file())


PHOTO_LIMIT = 50


def encode_photo(photo):
    import io
    from PIL import Image

    if not photo:
        raise ValueError('请选择图片')
    raw = photo.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise ValueError('照片不能超过5MB')
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.width * image.height > 20000000:
                raise ValueError()
            image.thumbnail((1600, 1200))
            output = io.BytesIO()
            image.convert('RGB').save(output, format='JPEG', quality=85)
    except (OSError, ValueError, Image.DecompressionBombError):
        raise ValueError('请上传有效的JPG、PNG或WebP照片') from None
    return 'data:image/jpeg;base64,' + base64.b64encode(output.getvalue()).decode()


def home_body(body, data, previous=None):
    address = address_fields(body)
    if any(h.get("address_key") == address["address_key"] and h["id"] != (previous or {}).get("id") and not h.get("is_draft") for h in data["homes"]):
        raise ValueError("该地址已登记，请核对街道、小区及楼栋门牌，避免重复提交")
    area = number(body.get("area"), "房源面积（正整数）", integer=True)
    scene = body.get("scene")
    workspaces = body.get("workspaces")
    if scene not in SCENES or not isinstance(workspaces, list) or not workspaces or len(set(workspaces)) != len(workspaces) or not set(workspaces) <= set(SCENES[scene]):
        raise ValueError("请选择场景及对应工作区")
    if body.get("attribute") not in SCENE_ATTRIBUTES.get(scene, []) and not (previous and previous.get("scene") == scene and previous.get("attribute") == body.get("attribute")):
        raise ValueError("请选择附加属性")
    photos = body.get("photos", {})
    videos = body.get("videos", {})
    if not isinstance(photos, dict) or not isinstance(videos, dict):
        raise ValueError("工作区素材格式无效")
    for workspace in workspaces:
        images = photos.get(workspace)
        if not isinstance(images, list) or not 1 <= len(images) <= PHOTO_LIMIT or any(not isinstance(url, str) or not (url.startswith("data:image/") or url == "/static/annotation_workbench/assets/frame.png") for url in images):
            raise ValueError(f"请为{workspace}上传1–{PHOTO_LIMIT}张图片")
        video = videos.get(workspace)
        if not valid_workspace_video(video):
            raise ValueError(f"请为{workspace}上传1个视频")
    ids = body.get("props", [])
    if not isinstance(ids, list) or not set(ids) <= {p["id"] for p in data["props"]}:
        raise ValueError("请从道具池选择道具")
    count = task_quota(body) if role() == 'admin' else (previous['task_limit'] if previous else 1)
    owner = previous["supplier_id"] if previous else (body.get("supplier_id", "01") if role() == "admin" else supplier_id())
    if owner not in ("01", "03"):
        raise ValueError("请选择供应商")
    return dict(**address, area=area, scene=scene, workspaces=workspaces, attribute=body["attribute"], photos={w: photos[w] for w in workspaces}, videos={w: videos[w] for w in workspaces}, props=ids, supplier_id=owner, task_limit=count)


def navigation(view):
    """Role-specific navigation, reusing main's pages and local collection modules."""
    def entries(items):
        return [(path, title, "&#9638;") for path, title in items]

    if view == "supplier":
        groups = [
            ("采集业务", [("/data/collection-plans/assigned", "采集方案"), ("/data/s028/homes", "房源管理"), ("/data/post-training-collection?source=udas", "采集任务")]),
            ("工作台", [("/data/workbench-v2", "工作台")]),
            ("团队管理", [("/data/s028/users", "团队管理")]),
            ("结算管理", [("/data/s028/settlements", "结算管理")]),
        ]
    else:
        groups = [
            ("数据采集", [("/data/instruction-management", "指令管理"), ("/data/collection-plans", "方案管理"), ("/data/post-training-collection", "采集任务"), ("/data/s028/homes", "房源管理"), ("/data/s028/props", "道具管理")]),
            ("数据处理", [("/data/processing-tasks", "处理任务"), ("/data/allocations-v2", "分配管理"), ("/data/recordings", "数据管理")]),
            ("工作台", [("/data/workbench-v2", "工作台")]),
            ("工作流", [("/data/pipelines", "流程管理"), ("/data/operators", "算子管理")]),
            ("配置管理", [("/data/rules", "规则管理"), ("/data/workbench-management", "工作台管理")]),
            ("运营管理", [("/data/projects", "项目管理"), ("/data/user-groups", "用户组管理"), ("/data/suppliers", "供应商管理"), ("/data/permissions", "权限管理")]),
            ("结算管理", [("/data/s028/pricing", "单价管理"), ("/data/s028/settlements", "结算管理")]),
        ]
    return [(title, entries(items)) for title, items in groups]


def register_s028(app, render_page):
    @app.get('/data/s028')
    def s028_index():
        session['s028_enabled'] = True
        return redirect('/data/collection-plans/assigned' if role() == 'supplier' else '/data/instruction-management')

    @app.post('/data/s028/role')
    def s028_role():
        requested = request.form.get('role')
        if requested not in ('admin', 'supplier'):
            abort(400)
        session['s028_enabled'] = True
        session['s028_role'] = requested
        return redirect('/data/collection-plans/assigned' if role() == 'supplier' else '/data/instruction-management')

    @app.get('/data/s028/homes/new', defaults={'home_id': None})
    @app.get('/data/s028/homes/<home_id>/edit')
    def s028_home_editor(home_id):
        return s028_page('home-editor', home_id)

    @app.get('/data/s028/homes/<home_id>')
    def s028_home_detail(home_id):
        return s028_page('home-detail', home_id)

    @app.get('/data/s028/collection-tasks/<task_id>')
    def s028_task_detail(task_id):
        abort(404)

    @app.get('/data/s028/<page>')
    def s028_page(page, home_id=None, task_id=None):
        if page in ('tasks', 'self-check', 'task-detail'): abort(404)
        if page == 'plans':
            session['s028_enabled'] = True
            return redirect('/data/collection-plans/assigned')
        titles = dict(**{'home-editor': '编辑房源' if home_id else '创建房源'}, **{'home-detail':'房源详情'}, homes='房源管理', props='道具管理', tasks='采集任务', **{'self-check':'采集任务', 'task-detail':'采集任务详情'}, users='团队管理', plans='采集方案')
        if page not in titles:
            abort(404)
        if page in ('props', 'tasks'):
            require_admin()
        session['s028_enabled'] = True
        with state() as data:
            payload = dict(role=role(), supplier=supplier_id(), scenes=SCENES, attributes=ATTRIBUTES, scene_attributes=SCENE_ATTRIBUTES, regions=REGIONS, places=PLACES, **copy.deepcopy(data))
            if role() == 'supplier':
                for key in ('homes', 'tasks', 'records', 'users', 'prop_requests'):
                    payload[key] = [x for x in payload[key] if x['supplier_id'] == supplier_id()]
            from post_training_collection import database as collection_database
            with collection_database() as conn:
                linked = [json.loads(row['payload']) for row in conn.execute('SELECT payload FROM collection_tasks')]
            for linked_task in linked:
                if linked_task.get('home_id') and (role() == 'admin' or linked_task.get('supplier_id') == supplier_id()):
                    payload['tasks'].append(dict(id=linked_task['id'],home_id=linked_task['home_id'],supplier_id=linked_task['supplier_id'],self_check=linked_task.get('self_check',True)))
            payload['users'] = [{k: v for k, v in u.items() if k != 'password_hash'} for u in payload['users']]
            if role() != 'supplier':
                payload['homes'] = [h for h in payload['homes'] if h['status'] != '待审核']
        if page in ('self-check', 'tasks', 'task-detail'):
            from instruction_collection_demo import S026_MOCK_DATA
            payload['instruction_library'] = S026_MOCK_DATA['library']
            payload['instruction_packages'] = S026_MOCK_DATA['packages']
        if page == 'task-detail':
            task = next((t for t in payload['tasks'] if t['id'] == task_id), None)
            if task is None: abort(404)
            payload['selected_task'] = task
        if page == 'home-detail':
            item = next((h for h in payload['homes'] if h['id'] == home_id), None)
            if item is None: abort(404)
            payload['selected_home'] = item
        if page == 'home-editor':
            payload['editing_home'] = None
            if home_id:
                item = next((h for h in payload['homes'] if h['id'] == home_id), None)
                if item is None: abort(404)
                if item['status'] not in ('待审核', '已驳回'): abort(403)
                payload['editing_home'] = item
        return render_page(titles[page], render_template('s028/page.html', page=page, title=titles[page], payload=payload), module='data', active='/data/s028/'+('homes' if page in ('home-editor', 'home-detail') else 'self-check' if page == 'task-detail' and role() == 'supplier' else 'tasks' if page == 'task-detail' else page))

    @app.post('/data/s028/api/<action>')
    def s028_action(action):
        if action in ('task-create', 'task-toggle', 'demo-collect', 'record-check'):
            abort(404)
        credentials = None
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error='无效请求'), 400
        try:
            with state() as data:
                if action in ('home-save', 'home-draft'):
                    previous = find(data['homes'], body['id']) if body.get('id') else None
                    if previous:
                        own(previous)
                        if previous['status'] not in ('待审核', '已驳回'):
                            raise ValueError('仅待审核或已驳回房源可以编辑')
                        if previous['status'] == '已通过':
                            raise ValueError('已通过房源请在详情中调整采集限制')
                    draft = action == 'home-draft'
                    if draft:
                        if not isinstance(body.get('workspaces', []), list) or not isinstance(body.get('props', []), list) or not isinstance(body.get('photos', {}), dict) or not isinstance(body.get('videos', {}), dict):
                            raise ValueError('草稿内容格式无效')
                        values = address_fields(body, draft=True)
                        values.update(area=body.get('area') or '', scene=body.get('scene', '家庭'), attribute=body.get('attribute', ''),workspaces=body.get('workspaces', []),photos=body.get('photos', {}),videos=body.get('videos', {}),props=body.get('props', []),supplier_id=previous['supplier_id'] if previous else (body.get('supplier_id', '01') if role() == 'admin' else supplier_id()),task_limit=None if body.get('unlimited') else body.get('task_limit') or 1)
                    else:
                        values = home_body(body, data, previous)
                    home = previous or dict(id=new_id(data['homes'], 'H'), creator='管理员' if role() == 'admin' else '供应商', history=[])
                    home.update(values, status='待审核' if draft else '已通过' if role() == 'admin' else (previous['status'] if previous else '待审核'), reason=previous.get('reason', '') if previous and role() == 'supplier' else '', is_draft=draft)
                    history(home, '保存草稿' if draft else '管理员创建并通过' if role() == 'admin' else '编辑房源' if previous else '创建房源')
                    if not previous:
                        data['homes'].append(home)
                    return jsonify(id=home['id'])
                if action == 'home-submit':
                    home = find(data['homes'], body.get('id')); own(home)
                    if home['status'] not in ('待审核', '已驳回'): raise ValueError('当前状态不可提交审核')
                    values = home_body(home, data, home)
                    home.update(values, status='已通过' if role() == 'admin' else '审核中', is_draft=False, reason='')
                    history(home, '提交审核')
                elif action == 'home-delete':
                    home = find(data['homes'], body.get('id')); own(home)
                    if role() != 'supplier' or home['status'] != '待审核': raise ValueError('仅可删除待审核房源')
                    if any(t['home_id'] == home['id'] for t in data['tasks']): raise ValueError('房源有关联任务，无法删除')
                    data['homes'].remove(home)
                elif action == 'home-props-edit':
                    home = find(data['homes'], body.get('id')); own(home)
                    if role() != 'supplier' or home['status'] != '已通过': raise ValueError('仅可编辑已通过房源的道具')
                    props = body.get('props')
                    if not isinstance(props, list) or not set(props) <= {p['id'] for p in data['props']}: raise ValueError('请选择有效的道具')
                    home['props'] = props
                    history(home, '编辑道具')
                elif action == 'home-admin-edit':
                    require_admin()
                    home = find(data['homes'], body.get('id'))
                    if home['status'] != '已通过': raise ValueError('仅可编辑已通过房源')
                    count = task_quota(body)
                    used = sum(t['home_id'] == home['id'] for t in data['tasks'])
                    if count is not None and count < used:
                        raise ValueError('任务上限不能小于已创建任务数')
                    props = body.get('props')
                    if not isinstance(props, list) or not set(props) <= {p['id'] for p in data['props']}:
                        raise ValueError('请选择有效的道具')
                    home.update(task_limit=count, props=props)
                    history(home, '编辑房源配置和道具')
                elif action in ('home-review', 'home-limits'):
                    require_admin()
                    home = find(data['homes'], body.get('id'))
                    if action == 'home-limits':
                        if home['status'] != '已通过':
                            raise ValueError('仅可调整已通过房源的限制')
                    elif home['status'] != '审核中' or home.get('is_draft'):
                        raise ValueError('房源状态已变化，请刷新')
                    count = task_quota(body)
                    used = sum(t['home_id'] == home['id'] for t in data['tasks'])
                    if count is not None and count < used:
                        raise ValueError('任务上限不能小于已创建任务数')
                    if action == 'home-review' and 'props' in body:
                        props = body['props']
                        if not isinstance(props, list) or not set(props) <= {p['id'] for p in data['props']}: raise ValueError('请选择有效的道具')
                        home['props'] = props
                    home.update(task_limit=count)
                    if action == 'home-review':
                        decision = body.get('decision')
                        if decision not in ('通过', '驳回'):
                            raise ValueError('请选择审核结果')
                        reason = text(body.get('reason'), '驳回原因') if decision == '驳回' else ''
                        home.update(status='已通过' if decision == '通过' else '已驳回', reason=reason)
                        history(home, decision, reason)
                    else:
                        history(home, '调整采集限制')
                elif action == 'prop-save':
                    require_admin()
                    category = text(body.get('category'), '类型', 40)
                    name = text(body.get('name'), '道具名称', 40)
                    code = identifier(body.get('code'), '道具标识')
                    if any(p.get('code', '').lower()==code.lower() and p['id']!=body.get('id') for p in data['props']):
                        raise ValueError('道具标识已存在')
                    if category not in data['categories']:
                        raise ValueError('请选择已有类型')
                    if any(p['category']==category and p['name']==name and p['id']!=body.get('id') for p in data['props']):
                        raise ValueError('该道具已存在')
                    prop = find(data['props'], body['id']) if body.get('id') else dict(id=new_id(data['props'],'P'))
                    if body.get('id') and (prop['category'] != category or prop.get('code') != code):
                        raise ValueError('编辑道具只能修改名称')
                    prop.update(category=category, name=name, code=code)
                    if not body.get('id'):
                        data['props'].append(prop)
                elif action == 'prop-delete':
                    require_admin()
                    prop = find(data['props'], body.get('id'))
                    if any(prop['id'] in h['props'] for h in data['homes']):
                        raise ValueError('该道具已被房源使用，无法删除')
                    data['props'].remove(prop)
                elif action == 'category-save':
                    require_admin()
                    name = text(body.get('name'), '类型名称', 40)
                    previous = body.get('previous')
                    code = identifier(body.get('code'), '类型标识')
                    if previous and code != data['category_codes'].get(previous):
                        raise ValueError('类型标识不可修改')
                    if any(value.lower()==code.lower() and category!=previous for category,value in data['category_codes'].items()):
                        raise ValueError('类型标识已存在')
                    if name in data['categories'] and name != previous:
                        raise ValueError('类型已存在')
                    if previous:
                        if previous not in data['categories']:
                            raise ValueError('类型不存在')
                        data['categories'][data['categories'].index(previous)] = name
                        for prop in data['props']:
                            if prop['category'] == previous: prop['category'] = name
                    else: data['categories'].append(name)
                    if previous and previous != name: data['category_codes'].pop(previous, None)
                    data['category_codes'][name] = code
                elif action == 'category-delete':
                    require_admin()
                    name = body.get('name')
                    if any(p['category'] == name for p in data['props']):
                        raise ValueError('请先删除或移动该类型下的小类')
                    if name not in data['categories']: raise ValueError('类型不存在')
                    data['categories'].remove(name)
                    data['category_codes'].pop(name, None)
                elif action == 'prop-request':
                    category = text(body.get('category'), '类型', 40)
                    name = text(body.get('name'), '道具名称', 40)
                    if any(p['category']==category and p['name']==name for p in data['props']):
                        raise ValueError('道具已存在，请直接选择')
                    data['prop_requests'].append(dict(id=new_id(data['prop_requests'],'R'), category=category, name=name, supplier_id=supplier_id(), status='待处理'))
                elif action == 'prop-review':
                    require_admin()
                    item = find(data['prop_requests'],body.get('id'))
                    if item['status'] != '待处理': raise ValueError('该申请已处理')
                    if body.get('decision') == '通过':
                        if item['category'] not in data['categories']: data['categories'].append(item['category'])
                        if not any(p['category']==item['category'] and p['name']==item['name'] for p in data['props']):
                            data['props'].append(dict(id=new_id(data['props'],'P'),category=item['category'],name=item['name']))
                        item['status'] = '已通过'
                    elif body.get('decision') == '驳回':
                        item.update(status='已驳回', reason=text(body.get('reason'),'驳回原因'))
                    else: raise ValueError('无效审核结果')
                elif action == 'task-toggle':
                    task = find(data['tasks'], body.get('id')); own(task)
                    if not isinstance(body.get('enabled'), bool): raise ValueError('请选择任务状态')
                    if role() == 'supplier' and body['enabled']: abort(403, description='供应商只可停用任务')
                    if body['enabled'] and sum(r['duration'] for r in data['records'] if r['task_id']==task['id']) >= task['hour_limit']*3600:
                        raise ValueError('任务已达到采集时长上限，无法启用')
                    task['enabled'] = body['enabled']
                elif action == 'task-create':
                    require_admin()
                    ids = body.get('homes')
                    if not isinstance(ids,list) or not ids or len(ids)!=len(set(ids)):
                        raise ValueError('请选择房源，每个房源仅可选择一次')
                    if body.get('project') == '后训练': raise ValueError('后训练项目配置暂未开放')
                    if body.get('project') != '预训练': raise ValueError('请选择项目')
                    plan_type = body.get('plan_type')
                    if plan_type not in ('无指令', '指令', '指令包'): raise ValueError('请选择采集方案类型')
                    plan = find(data['plans'],body.get('plan_id')) if plan_type == '指令包' else None
                    if plan and plan['type'] != '指令包': raise ValueError('采集方案类型不匹配')
                    ratio = number(body.get('hour_ratio', 50), '采集时长上限比例')
                    if not isinstance(body.get('self_check'),bool): raise ValueError('请选择是否自检')
                    if body.get('priority', '普通') not in ('高', '普通', '低'): raise ValueError('请选择优先级')
                    delivery = body.get('delivery_date', '')
                    if delivery:
                        try: datetime.strptime(delivery, '%Y-%m-%d')
                        except (ValueError, TypeError): raise ValueError('请填写有效的预计交付日期')
                    homes = [find(data['homes'],i) for i in ids]
                    for home in homes:
                        count = sum(t['home_id']==home['id'] for t in data['tasks'])
                        if home['status'] != '已通过' or (home['task_limit'] is not None and count>=home['task_limit']):
                            raise ValueError(f"{home['id']}未通过审核或已达到可创建任务数上限")
                    hours_by_home = {home['id']: number(number(home['area'], '房源面积') * ratio / 100, '采集时长上限') for home in homes}
                    for home in homes:
                        task = dict(id=new_id(data['tasks'],'T'), name=f"{body['project']} · {home['address']}",home_id=home['id'],project=body['project'],plan_type=plan_type,plan_id=plan['id'] if plan else None,self_check=body['self_check'],supplier_id=home['supplier_id'],hour_limit=hours_by_home[home['id']],hour_ratio=ratio,creator='管理员',status='待采集',created=datetime.now().strftime('%Y-%m-%d %H:%M'))
                        task.update(enabled=True, priority=body.get('priority', '普通'), delivery_date=delivery)
                        data['tasks'].append(task)
                elif action == 'demo-collect':
                    require_admin()
                    task = find(data['tasks'],body.get('id'))
                    if not task.get('enabled', True): raise ValueError('任务已停用，不能继续采集')
                    matches = instruction_matches(data, task)
                    used_seconds = sum(r['duration'] for r in data['records'] if r['task_id']==task['id'])
                    if used_seconds + 180 > task['hour_limit'] * 3600:
                        raise ValueError('该任务已达到采集时长上限')
                    for index in range(3):
                        data['records'].append(dict(id=new_id(data['records'],'D'),task_id=task['id'],supplier_id=task['supplier_id'],collector='郭文静',collected=datetime.now().strftime('%Y-%m-%d %H:%M'),duration=60,instruction_key=matches[index % len(matches)]['key'] if matches else '',result='待自检' if task['self_check'] else '无需自检',reason='',downstream='待自检' if task['self_check'] else '待质检',final_result='-',final_reason='',image='/static/annotation_workbench/assets/frame.png'))
                    task['status'] = '采集中'
                elif action == 'record-check':
                    if role() != 'supplier': abort(403)
                    record = find(data['records'],body.get('id')); own(record)
                    task = find(data['tasks'],record['task_id'])
                    if not task['self_check']: raise ValueError('此任务无需自检')
                    if record.get('qc_progress') == '已归档': raise ValueError('已归档的数据不可自检')
                    if record.get('collection_result') == '失败': raise ValueError('采集失败的数据不可自检')
                    if record['result'] != '待自检': raise ValueError('数据已判定，请刷新')
                    result = body.get('result')
                    if result not in ('合格','不合格'): raise ValueError('请选择结论')
                    reason = ''
                    record.update(result=result, reason=reason, downstream='待质检' if result=='合格' else '未流转',qc_progress='待处理' if result=='合格' else '未开始')
                elif action in ('user-save', 'user-toggle'):
                    if role() != 'supplier': abort(403)
                    user = find(data['users'], body['id']) if body.get('id') else dict(id=new_id(data['users'], 'U'), supplier_id=supplier_id(), enabled=True)
                    own(user)
                    if action == 'user-toggle':
                        if type(body.get('enabled')) is not bool: raise ValueError('用户状态无效')
                        user['enabled'] = body['enabled']
                    else:
                        name = text(body.get('name'), '用户名', 40)
                        phone = text(body.get('phone'), '手机号', 11)
                        if not re.fullmatch(r'1[3-9]\d{9}', phone): raise ValueError('请输入有效的11位手机号')
                        if any(u.get('phone') == phone and u['id'] != user['id'] for u in data['users']): raise ValueError('该手机号已存在')
                        if body.get('role') not in ('管理员', '采集员', '作业员'): raise ValueError('请选择管理员、采集员或作业员')
                        user.update(name=name, phone=phone, role=body['role'])
                        if not body.get('id'):
                            password = secrets.token_urlsafe(12)
                            user['password_hash'] = generate_password_hash(password)
                            data['users'].append(user)
                            credentials = dict(account=phone, password=password)
                else: abort(404)
            return jsonify(ok=True, **({"credentials": credentials} if credentials else {}))
        except (ValueError, TypeError, KeyError) as error:
            return jsonify(error=str(error)), 400

    @app.get('/data/s028/photo-guide')
    def s028_photo_guide():
        return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>照片拍摄要求和示例</title><body></body></html>'

    @app.post('/data/s028/upload-video')
    def s028_upload_video():
        video = request.files.get('video')
        if not video: return jsonify(error='请选择视频'), 400
        raw = video.read(50 * 1024 * 1024 + 1)
        if len(raw) > 50 * 1024 * 1024: return jsonify(error='视频不能超过50MB'), 400
        # Accept supported media containers, never the uploaded filename or MIME alone.
        if len(raw) >= 24 and raw[4:8] == b'ftyp' and b'mdat' in raw and b'moov' in raw:
            suffix = '.mov' if raw[8:12] == b'qt  ' else '.mp4'
        elif raw.startswith(b'\x1aE\xdf\xa3') and b'webm' in raw[:128] and b'\x16\x54\xae\x6b' in raw:
            suffix = '.webm'
        else: return jsonify(error='请上传有效的MP4、MOV或WebM视频'), 400
        directory = media_directory()
        directory.mkdir(parents=True, exist_ok=True)
        name = uuid.uuid4().hex + suffix
        (directory / name).write_bytes(raw)
        return jsonify(url='/data/s028/media/' + name)

    @app.get('/data/s028/media/<name>')
    def s028_media(name):
        if not re.fullmatch(r'[a-f0-9]{32}\.(?:mp4|mov|webm)', name): abort(404)
        return send_from_directory(media_directory(), name, conditional=True)

    @app.post('/data/s028/upload')
    def s028_upload():
        try:
            return jsonify(url=encode_photo(request.files.get('photo')))
        except ValueError as error:
            return jsonify(error=str(error)), 400
