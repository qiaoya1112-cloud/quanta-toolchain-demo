"""Shared supplier ownership and house quotas for UDAS and local collection tasks."""
import json
from flask import abort, has_request_context
from s028 import role, supplier_id
from agent_collection import MODE as AGENT_MODE, plans as agent_plans

SUPPLIERS = [{'id': '01', 'name': '供应商01'}, {'id': '03', 'name': '供应商03'}]
MODES = ('自由采集', '指令采集', '指令包采集', AGENT_MODE)


def usage(catalog, conn, exclude=None):
    counts = {}
    for task in catalog['tasks']:
        key = task.get('home_id')
        counts[key] = counts.get(key, 0) + 1
    for row in conn.execute('SELECT payload FROM collection_tasks'):
        task = json.loads(row['payload'])
        if task.get('home_id') and task.get('id') != exclude:
            key = task['home_id']
            counts[key] = counts.get(key, 0) + 1
    return counts


def options(catalog, conn, exclude=None):
    counts = usage(catalog, conn, exclude)
    houses = []
    for home in catalog['homes']:
        if role() == 'supplier' and home['supplier_id'] != supplier_id():
            continue
        quota = home.get('task_limit', 1)
        if home['status'] != '已通过' or home.get('is_draft') or (quota is not None and counts.get(home['id'], 0) >= quota):
            continue
        houses.append({**{key: home[key] for key in ('id', 'supplier_id', 'address', 'area')}, 'quota_used': counts.get(home['id'], 0), 'quota_total': quota, 'quota_remaining': None if quota is None else quota-counts.get(home['id'],0)})
    from instruction_collection_demo import S026_MOCK_DATA
    plans = [dict(id=p['id'], name=p['name']) for p in S026_MOCK_DATA['projects'] if p['status'] == '上线']
    if role() == 'supplier':
        allowed = {p['projectId'] for p in S026_MOCK_DATA['supplierPlanAssignments'] if p['supplierId'] == 'SUP-DEMO-' + supplier_id().zfill(3)}
        plans = [p for p in plans if p['id'] in allowed]
    plans.extend(p for p in agent_plans(conn) if p['status'] == '上线' and (role() != 'supplier' or supplier_id() in p['suppliers']))
    return dict(homes=houses, suppliers=[s for s in SUPPLIERS if role() != 'supplier' or s['id'] == supplier_id()], plans=plans)


def validate(data, body, catalog, conn):
    errors = {}
    owner = body.get('supplier_id')
    if role() == 'supplier':
        if owner not in (None, '', supplier_id()):
            errors['supplier_id'] = '只能选择自己的供应商'
        owner = supplier_id()
    if owner not in {s['id'] for s in SUPPLIERS}:
        errors['supplier_id'] = '请先选择供应商'
    home = next((h for h in catalog['homes'] if h['id'] == body.get('home_id')), None)
    if not home or home.get('supplier_id') != owner:
        errors['home_id'] = '请选择该供应商的房源'
    elif home['status'] != '已通过' or home.get('is_draft'):
        errors['home_id'] = '只能选择审核通过的房源'
    elif home['task_limit'] is not None and usage(catalog, conn, body.get('_editing_task_id')).get(home['id'], 0) >= home['task_limit']:
        errors['home_id'] = '房源配额已用完，请重新选择'
    mode = body.get('mode') or '自由采集'
    if mode not in MODES:
        errors['mode'] = '请选择有效的采集模式'
    data.update(supplier_id=owner, home_id=body.get('home_id', ''), mode=mode)
    if home and 'home_id' not in errors:
        data['location'] = home['address']
        if role() == 'supplier' or body.get('expected_hours') in (None, ''):
            data['expected_hours'] = home['area'] * .5
            errors.pop('expected_hours', None)
    self_check = body.get('self_check', True)
    if type(self_check) is not bool:
        errors['self_check'] = '请选择是否自检'
    data['self_check'] = True if role() == 'supplier' else self_check
    data['plan_id'], data['plan_name'] = '', ''
    if mode in ('指令包采集', AGENT_MODE):
        plan = next((p for p in options(catalog, conn)['plans'] if p['id'] == body.get('plan_id')
                     and (p.get('mode') == AGENT_MODE) == (mode == AGENT_MODE)
                     and (mode != AGENT_MODE or not p['suppliers'] or owner in p['suppliers'])), None)
        if plan is None:
            errors['plan_id'] = '请选择可用的采集方案'
        else:
            data.update(plan_id=plan['id'], plan_name=plan['name'])
    return errors


def enforce_owner(task):
    if has_request_context() and role() == 'supplier' and (task.get('source') != 'udas' or task.get('supplier_id') != supplier_id()):
        abort(403, description='只能访问本供应商的采集任务')
