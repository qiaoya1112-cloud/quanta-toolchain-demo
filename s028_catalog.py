"""Versioned sample catalog and instruction matching for the S028 prototype."""
import re
from copy import deepcopy
from s028_addresses import address_fields

PROP_GROUPS = {
    '水果': ['苹果','香蕉','橙子','梨','葡萄','草莓','柠檬','桃子','西瓜','蓝莓'],
    '餐厨': ['碗','杯子','玻璃杯','餐盘','筷子','勺子','叉子','菜刀','砧板','炒锅','汤锅','锅铲','水壶','保鲜盒','沥水架','橱柜','防滑垫','托盘','隔板','位置标签','餐具篮','操作台','定位贴'],
    '清洁用品': ['抹布','海绵','洗洁精','清洁剂','扫把','簸箕','拖把','水桶','垃圾桶','垃圾袋','水槽','挂钩','收纳篮'],
    '家具家居': ['沙发','茶几','遥控器','抽屉','收纳盒','靠垫','衣架','衣杆','床头柜','台灯','书架','书桌','书挡','标签贴'],
    '办公文具': ['铅笔','签字笔','笔筒','橡皮','尺子','订书机','剪刀','胶带','办公用纸','文件','档案袋','文件柜','分类标签','打印机','书本'],
    '个护日用': ['牙刷','牙膏','漱口杯','毛巾','纸巾盒','梳子','洗手液','香皂','洗发水','吹风机'],
    '家电数码': ['电饭煲','微波炉','电磁炉','电风扇','吸尘器','手机','充电器','键盘','鼠标','耳机'],
}


CATEGORY_CODES = {'水果':'fruit','餐厨':'kitchenware','清洁用品':'cleaning_supplies','家具家居':'home_furniture','办公文具':'office_supplies','个护日用':'personal_care','家电数码':'electronics'}
ENGLISH_NAMES = [
    'apple banana orange pear grape strawberry lemon peach watermelon blueberry',
    'bowl cup glass plate chopsticks spoon fork kitchen_knife cutting_board wok stockpot spatula kettle food_container dish_rack kitchen_cabinet non_slip_mat tray shelf_divider position_label cutlery_basket countertop positioning_sticker',
    'cleaning_cloth sponge dish_soap cleaning_agent broom dustpan mop bucket trash_can trash_bag sink hook storage_basket',
    'sofa coffee_table remote_control drawer storage_box cushion clothes_hanger clothes_rail bedside_table desk_lamp bookshelf desk bookend label_sticker',
    'pencil pen pen_holder eraser ruler stapler scissors tape office_paper document file_bag filing_cabinet classification_label printer book',
    'toothbrush toothpaste rinse_cup towel tissue_box comb hand_soap soap shampoo hair_dryer',
    'rice_cooker microwave induction_cooker fan vacuum_cleaner phone charger keyboard mouse headphones',
]
PROP_CODES = {}
for names, codes in zip(PROP_GROUPS.values(), ENGLISH_NAMES):
    assert len(names) == len(codes.split())
    PROP_CODES.update(zip(names, codes.split()))


def migrate_identifiers(data):
    codes = data.setdefault('category_codes', {})
    for index, name in enumerate(data['categories'], 1):
        codes.setdefault(name, CATEGORY_CODES.get(name, f'category_{index:03}'))
    for prop in data['props']:
        prop.setdefault('code', PROP_CODES.get(prop['name'], 'prop_' + prop['id'].lower()))


def migrate_s028(data):
    if not data.get('catalog_v2'):
        for category, names in PROP_GROUPS.items():
            if category not in data['categories']: data['categories'].append(category)
            for name in names:
                if not any(p['name'] == name and p['category'] == category for p in data['props']):
                    ident = 'P' + str(max([int(p['id'][1:]) for p in data['props']] + [0]) + 1).zfill(3)
                    data['props'].append(dict(id=ident, category=category, name=name))
        # Enrich untouched fixture homes; edited and user-created inventories remain intact.
        for home in data['homes']:
            if home['id'] in ('H001','H004','H005') and home['props'] == ['P01','P03','P04'] and len(home.get('history', [])) == 1:
                names = PROP_GROUPS['餐厨']
                home['props'] += [p['id'] for p in data['props'] if p['name'] in names and p['id'] not in home['props']]
        data['catalog_v2'] = True
    if not data.get('workflow_samples_v3'):
        def next_id(items, prefix):
            return prefix + str(max([int(i['id'][len(prefix):]) for i in items] + [0])+1).zfill(3)
        source = next(h for h in data['homes'] if h['supplier_id']=='01')
        draft = deepcopy(source)
        draft.update(id=next_id(data['homes'],'H'),status='待审核',is_draft=True,reason='',task_limit=1,hour_limit=0,area='',address='上海市浦东新区 · 待完善地址',address_detail='',address_key='',workspaces=[],photos={},videos={},history=[dict(action='保存草稿',actor='供应商01',time='2026-10-20 09:00',reason='')])
        data['homes'].append(draft)
        completed_home = deepcopy(source)
        completed_home.update(id=next_id(data['homes'],'H'),address='上海市浦东新区 · 张江路128号（张江花园） · 6号楼302室',address_detail='6号楼302室',address_key='s028-demo-completed-home',area=60,hour_limit=2,task_limit=1,status='已通过',is_draft=False,reason='',history=[dict(action='通过',actor='管理员',time='2026-10-19 09:00',reason='')])
        completed_home.update(address_fields(completed_home))
        data['homes'].append(completed_home)
        task = dict(id=next_id(data['tasks'],'T'), name='家庭厨房采集（已达上限）',home_id=completed_home['id'],project='预训练',plan_type='无指令',plan_id='C01',self_check=False,supplier_id='01',hour_limit=2,enabled=False,priority='高',delivery_date='2026-10-25',status='已完成',created='2026-10-19 09:30')
        data['tasks'].append(task)
        for index in range(12):
            failed = index in (3,8)
            progress = '未开始' if failed else ['待处理','处理中','已归档'][index % 3]
            conclusion = ('不合格' if index==5 else '合格') if progress=='已归档' else '-'
            data['records'].append(dict(id=next_id(data['records'],'D'),task_id=task['id'],supplier_id='01',collector=['郭文静','李燕','刘立斌'][index%3],collected=f'2026-10-19 {10+index//6:02}:{index%6*10:02}',duration=600,result='无需自检',reason='',downstream='待质检',qc_progress=progress,final_result=conclusion,final_reason='夹爪超出画面' if conclusion=='不合格' else '',collection_result='失败' if failed else '成功',image='/static/annotation_workbench/assets/frame.png'))
        data['workflow_samples_v3'] = True
    if not data.get('history_samples_v4'):
        for home in data['homes']:
            rows = home.get('history', [])
            # Only replace the original one-entry fixtures, never recorded user workflows.
            if len(rows) != 1 or rows[0].get('time') != '2026-10-19 09:00': continue
            if rows[0].get('action') not in ('已通过','通过','待审核','审核中','已驳回'): continue
            if home.get('creator') == '管理员':
                rows[0]['action'] = '管理员创建并通过'
                continue
            def event(action, actor, time, reason=''):
                return dict(action=action, actor=actor, time=time, reason=reason)
            if home['status'] == '已通过':
                home['history'] = [event('提交审核','供应商01','2026-10-18 09:30'),event('驳回','管理员','2026-10-18 14:10','请补充厨房全景照片，并核对房源面积。'),event('重新提交','供应商01','2026-10-18 16:20'),event('通过','管理员','2026-10-19 09:00')]
            elif home['status'] == '已驳回':
                home['history'] = [event('提交审核','供应商01','2026-10-18 15:00'),event('驳回','管理员','2026-10-19 09:00',home.get('reason',''))]
            elif home['status'] in ('待审核','审核中') and not home.get('is_draft'):
                home['history'] = [event('提交审核','供应商01','2026-10-19 09:00')]
        data['history_samples_v4'] = True
    if not data.get('task_home_samples_v5'):
        from s028_addresses import PLACES
        source = next(h for h in data['homes'] if h['id']=='H001')
        for index, (place_id, area, supplier) in enumerate([('A006',85,'01'),('A007',76,'03'),('A008',98,'01'),('A010',130,'03'),('A011',100,'03'),('A012',88,'01')],1):
            place = next(p for p in PLACES if p['id']==place_id)
            home = deepcopy(source)
            ident = 'H' + str(max(int(h['id'][1:]) for h in data['homes'])+1).zfill(3)
            home.update(id=ident,name=place['name']+'采集房源',area=area,supplier_id=supplier,status='已通过',is_draft=False,task_limit=None if index==6 else 2 if index%2==0 else 1,reason='',creator='供应商',history=[dict(action='提交审核',actor='供应商'+supplier,time='2026-10-19 14:30',reason=''),dict(action='通过',actor='管理员',time='2026-10-20 09:00',reason='')])
            home.update(address_fields(dict(place,place_id=place_id,address_detail=f'{index}号楼{index}02室')))
            data['homes'].append(home)
        data['task_home_samples_v5'] = True
    migrate_identifiers(data)
    for home in data['homes']:
        home.pop('hour_limit', None)
        home.setdefault('name', (home.get('place_name') or home['id'])+'采集房源')
    for task in data['tasks']:
        task.setdefault('creator', '管理员')
        task.setdefault('enabled', True)
        task.setdefault('priority', '普通')
        task.setdefault('delivery_date', '2026-10-30' if task['created'].startswith('2026-10-19') else '')
    for task in data['tasks']:
        if sum(r['duration'] for r in data['records'] if r['task_id']==task['id']) >= task['hour_limit']*3600:
            task.update(enabled=False,status='已完成')
    tasks = {t['id']:t for t in data['tasks']}
    for record in data['records']:
        task = tasks[record['task_id']]
        record.setdefault('serial_no', 'SN-' + record['id'])
        record.setdefault('collection_result', '成功')
        if not task['self_check']:
            record['result'] = '无需自检'
            record['reason'] = ''
        elif record['result'] == '无需自检':
            record.update(result='待自检',reason='',downstream='待自检')
        record.setdefault('qc_progress', '已归档' if record['final_result'] in ('合格','不合格') else '待处理' if record['result'] in ('合格','无需自检') and record['collection_result']=='成功' else '未开始')


def instruction_matches(data, task, library=None, packages=None):
    from instruction_collection_demo import S026_MOCK_DATA
    library = library if library is not None else S026_MOCK_DATA['library']
    packages = packages if packages is not None else S026_MOCK_DATA['packages']
    if task['plan_type'] == '无指令': return []
    home = next(h for h in data['homes'] if h['id'] == task['home_id'])
    names = {p['name'] for p in data['props'] if p['id'] in home['props']}
    matches = {}
    for package in packages:
        if package['status'] != '上线' or package['scene'] != home['scene']: continue
        for key in package['keys']:
            ident, version = key.rsplit('-', 1)
            item = next((i for i in library if i['id'] == ident and i['status'] == '启用'), None)
            if not item or item['scene'] != home['scene'] or item['zone'] not in home['workspaces']: continue
            row = next((v for v in item['versions'] if v['version'] == version and v['status'] == '启用'), None)
            if not row: continue
            required = [p.strip() for p in re.split('[、,，]', row.get('props', '')) if p.strip()]
            if not required or not set(required) <= names: continue
            if key not in matches:
                matches[key] = dict(key=key,id=ident,name=item['name'],version=version,workspace=item['zone'],props=required,description=row.get('description',''),target_hours=min(float(row.get('target',1)),task['hour_limit']),packages=[])
            matches[key]['packages'].append(package['name'])
    return list(matches.values())
