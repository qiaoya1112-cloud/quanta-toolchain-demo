"""Supplier pricing and audited settlements for the local S028 prototype."""
import base64
import hashlib
import io
import json
from collections import defaultdict
from copy import deepcopy
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from flask import abort, current_app, jsonify, redirect, render_template, request, session
from PIL import Image, ImageChops
from s028 import role, supplier_id, require_admin, state, find, text, new_id

ADMIN_STATES = ['待发起','审批中','已驳回','供应商确认中','申诉中','已通过']
UNITS = ['小时','分钟','条','片段']
SUPPLIERS = [dict(id='01',name='光轮智能',platform_id='SUP-001'),dict(id='02',name='供应商 A',platform_id='SUP-002'),dict(id='03',name='千寻数据',platform_id='SUP-003')]
CENT = Decimal('0.01')


class Conflict(ValueError): pass


def now(): return datetime.now(ZoneInfo('Asia/Shanghai')).strftime('%Y-%m-%d %H:%M:%S')
def reviewer_id(): return current_app.config.get('S028_SETTLEMENT_REVIEWER_ID','settlement-reviewer')
def actor_id(): return session.get('s028_billing_actor','settlement-admin') if role()=='admin' else 'supplier:'+supplier_id()
def actor_name(): return '结算审核员' if actor_id()==reviewer_id() else '管理员' if role()=='admin' else '供应商'+supplier_id()
def is_reviewer(): return role()=='admin' and actor_id()==reviewer_id()


def decimal(value,label,places=None,positive=False):
    if isinstance(value,bool): raise ValueError('请填写有效的'+label)
    try:
        result=Decimal(str(value))
        if not result.is_finite() or result<0 or result>Decimal('1000000000000') or positive and result==0: raise ValueError()
        if places is not None and result!=result.quantize(Decimal(1).scaleb(-places)): raise ValueError()
        return result
    except (InvalidOperation, ValueError, TypeError): raise ValueError('请填写有效的'+label)


def money(value): return format(Decimal(value).quantize(CENT,rounding=ROUND_HALF_UP),'.2f')
def day(value,label='日期'):
    try: return date.fromisoformat(value).isoformat()
    except (ValueError,TypeError): raise ValueError('请选择有效的'+label)
def period(body):
    start,end=day(body.get('start_date'),'开始日期'),day(body.get('end_date'),'结束日期')
    if start>end: raise ValueError('结束日期不能早于开始日期')
    return start,end

def overlap(a,b,c,d): return a<=d and c<=b


def log(item,action,old=None,reason='',details=None,actor=None,at=None):
    item.setdefault('logs',[]).append(dict(sequence=len(item.get('logs',[]))+1,time=at or now(),actor=actor or actor_name(),actor_id=actor_id() if actor is None else 'demo-system',role=role() if actor is None else 'system',action=action,from_status=old,to_status=item.get('approval_status',item.get('status')),reason=reason,details=details or {}))


def validate_tiers(rows):
    if not isinstance(rows,list) or not 1<=len(rows)<=20: raise ValueError('请配置1–20个一次通过率区间')
    result=[]
    for row in rows:
        low=decimal(row.get('lower'),'区间下限',2);high=decimal(row.get('upper'),'区间上限',2)
        if not low<high<=100: raise ValueError('通过率区间必须满足 0% ≤ 下限 < 上限 ≤ 100%')
        mode=row.get('mode')
        if mode not in ('fixed','rate'): raise ValueError('请选择区间结算方式')
        coefficient=decimal(row.get('coefficient'),'结算系数（%）',2) if mode=='fixed' else None
        if coefficient is not None and coefficient>1000: raise ValueError('结算系数不能超过1000%')
        result.append(dict(lower=str(low),upper=str(high),mode=mode,coefficient=str(coefficient) if coefficient is not None else None))
    result.sort(key=lambda r:Decimal(r['lower']))
    cursor=Decimal(0)
    for row in result:
        if Decimal(row['lower'])!=cursor: raise ValueError('通过率区间必须完整覆盖0%–100%，不能留空或重叠')
        cursor=Decimal(row['upper'])
    if cursor!=100: raise ValueError('通过率区间必须完整覆盖0%–100%，不能留空或重叠')
    return result


def legacy_tiers(policy):
    threshold=Decimal(policy.get('threshold') or '95')
    rows=[]
    if threshold>0: rows.append(dict(lower='0',upper=str(threshold),mode='rate',coefficient=None))
    if threshold<100: rows.append(dict(lower=str(threshold),upper='100',mode='fixed',coefficient='100'))
    return rows


def quality(total,errors,policy):
    total,errors=int(total),int(errors)
    if total<0 or errors<0 or errors>total: raise ValueError('错误片段数或总片段数无效')
    rate=(Decimal(total-errors)/Decimal(total)) if total else None
    if policy['quality_mode']=='none': return rate,Decimal(1)
    if rate is None: raise ValueError('一次通过率缺少总片段数，无法生成结算单')
    # Existing frozen threshold-only snapshots retain their original meaning.
    if not policy.get('tiers'):
        return rate,Decimal(1) if rate>=Decimal(policy['threshold'])/100 else rate
    for tier in validate_tiers(policy['tiers']):
        low,high=Decimal(tier['lower'])/100,Decimal(tier['upper'])/100
        if low<=rate<high or rate==1 and high==1:
            return rate,rate if tier['mode']=='rate' else Decimal(tier['coefficient'])/100
    raise ValueError('通过率没有对应的结算区间')


def quantity(work,unit):
    if unit=='小时': return Decimal(work['seconds'])/3600
    if unit=='分钟': return Decimal(work['seconds'])/60
    if unit=='条': return Decimal(work['records'])
    return Decimal(work['fragments'])


def policy_create(data,body):
    supplier=find(data['suppliers'],body.get('supplier_id'))
    member=find(data['memberships'],body.get('membership_id'))
    if member['supplier_id']!=supplier['id']: raise ValueError('供应商与流程节点不匹配')
    project=find(data['projects'],body.get('project_id'))
    if member['project_id']!=project['id']: raise ValueError('项目与供应商流程节点不匹配')
    start,end=period(body)
    price=decimal(body.get('price'),'单价（最多4位小数）',4,True)
    unit=body.get('unit')
    if unit not in UNITS: raise ValueError('请选择计费单位')
    mode=body.get('quality_mode','none')
    if mode not in ('none','first_pass'): raise ValueError('请选择质量系数')
    tiers=validate_tiers(body.get('tiers')) if mode=='first_pass' else []
    if any(p['project_id']==project['id'] and p['supplier_id']==supplier['id'] and p['membership_id']==member['id'] and p['status']=='启用' and overlap(start,end,p['start_date'],p['end_date']) for p in data['policies']):
        raise Conflict('该项目、供应商节点存在启用策略覆盖所选日期，请调整时间范围或先停用旧策略')
    policy=dict(id=new_id(data['policies'],'P'),project_id=project['id'],supplier_id=supplier['id'],membership_id=member['id'],flow_id=member['flow_id'],node_id=member['node_id'],price=str(price),unit=unit,quality_mode=mode,tiers=tiers,start_date=start,end_date=end,status='启用',created_at=now(),created_by=actor_name(),logs=[])
    log(policy,'确认启用定价策略')
    data['policies'].append(policy)
    return policy


def staff(work):
    return work.get('worker_id','legacy-worker-'+work['supplier_id']),work.get('worker_name','历史人员')


def calculate_lines(data,supplier,project_id,works,snapshots=None):
    groups=defaultdict(list);period_counts=defaultdict(lambda:[0,0])
    for work in works:
        worker_id,_=staff(work)
        counts=period_counts[(worker_id,work['membership_id'])]
        counts[0]+=work['fragments'];counts[1]+=work['errors']
        if snapshots is not None:
            policy=snapshots[work['id']]
        else:
            candidates=[p for p in data['policies'] if p['project_id']==project_id and p['supplier_id']==supplier and p['membership_id']==work['membership_id'] and p['status']=='启用' and p['start_date']<=work['date']<=p['end_date']]
            if len(candidates)!=1:
                member=find(data['memberships'],work['membership_id'])
                raise ValueError(f"供应商{supplier} · {member['flow_name']} / {member['node_name']} · {work['date']}缺少唯一有效定价，请先配置单价")
            policy=candidates[0]
        groups[(worker_id,work['membership_id'],policy['id'])].append((work,policy))
    lines=[]
    for (worker_id,membership_id,policy_id),pairs in groups.items():
        policy=pairs[0][1];rows=sorted([w for w,_ in pairs],key=lambda w:(w['date'],w['id']))
        member=find(data['memberships'],membership_id)
        total,errors=period_counts[(worker_id,membership_id)]
        rate,coefficient=quality(total,errors,policy)
        amount_quantity=sum((quantity(r,policy['unit']) for r in rows),Decimal(0))
        base=amount_quantity*Decimal(policy['price'])
        daily_groups=defaultdict(list)
        for work in rows: daily_groups[work['date']].append(work)
        daily=[];cumulative=Decimal(0);previous=Decimal(0)
        for work_date,day_rows in sorted(daily_groups.items()):
            qty=sum((quantity(w,policy['unit']) for w in day_rows),Decimal(0))
            cumulative+=qty*Decimal(policy['price'])*coefficient
            rounded=Decimal(money(cumulative))
            daily.append(dict(date=work_date,quantity=str(qty),unit=policy['unit'],unit_price=policy['price'],coefficient=str(coefficient),amount=money(rounded-previous),fragments=sum(w['fragments'] for w in day_rows),errors=sum(w['errors'] for w in day_rows),work_ids=[w['id'] for w in day_rows]))
            previous=rounded
        lines.append(dict(id='L'+str(len(lines)+1).zfill(3),project_id=project_id,worker_id=worker_id,worker_name=staff(rows[0])[1],flow_id=member['flow_id'],flow_name=member['flow_name'],node_id=member['node_id'],node_name=member['node_name'],membership_status=member['status'],policy=deepcopy(policy),quantity=str(amount_quantity),unit=policy['unit'],unit_price=policy['price'],fragments=total,errors=errors,first_pass_rate=format(rate*100,'.4f') if rate is not None else None,coefficient=str(coefficient),base_amount=money(base),amount=money(base*coefficient),work_items=deepcopy(rows),daily=daily))
    return lines


def recalculate(bill):
    extra=sum((Decimal(a['amount'])*(1 if a['direction']=='加钱' else -1) for a in bill.get('person_adjustments',[])),Decimal(0))
    total=Decimal(bill['base_amount'])+extra+Decimal(bill['subsidy'])-Decimal(bill['deduction'])
    if total<0: raise ValueError('调整后应付金额不能为负数')
    bill.update(extra_amount=money(extra),total_amount=money(total))


def people(bill):
    rows={}
    for line in bill['lines']:
        ident=line.get('worker_id','legacy-worker-'+bill['supplier_id'])
        person=rows.setdefault(ident,dict(id=ident,name=line.get('worker_name','历史人员'),lines=[],adjustments=[],base_amount=Decimal(0),extra_amount=Decimal(0)))
        person['lines'].append(line);person['base_amount']+=Decimal(line['amount'])
    for extra in bill.get('person_adjustments',[]):
        person=rows.get(extra['worker_id'])
        if person:
            person['adjustments'].append(extra)
            person['extra_amount']+=Decimal(extra['amount'])*(1 if extra['direction']=='加钱' else -1)
    for person in rows.values():
        person['total_amount']=money(person['base_amount']+person['extra_amount'])
        person['base_amount']=money(person['base_amount']);person['extra_amount']=money(person['extra_amount'])
    return sorted(rows.values(),key=lambda person:person['id'])


def build_bill(data,supplier,projects,start,end,works):
    if len(projects)!=1: raise ValueError('每张结算单必须选择一个具体项目')
    lines=calculate_lines(data,supplier,projects[0],works)
    bill=dict(id=new_id(data['bills'],'B'),supplier_id=supplier,project_id=projects[0],project_ids=list(projects),start_date=start,end_date=end,lines=lines,base_amount=money(sum((Decimal(l['amount']) for l in lines),Decimal(0))),person_adjustments=[],extra_amount='0.00',subsidy='0.00',subsidy_reason='',deduction='0.00',deduction_reason='',approval_status='待发起',settlement_status='未结算',supplier_visible=False,signature=None,appeals=[],created_at=now(),created_by=actor_name(),revision=1,logs=[])
    recalculate(bill);log(bill,'生成结算单',details=dict(project_id=projects[0],start_date=start,end_date=end))
    return bill


def generate(data,body):
    start,end=period(body)
    projects=[body['project_id']] if body.get('project_id') else body.get('project_ids');suppliers=body.get('supplier_ids')
    if not isinstance(projects,list) or len(projects)!=1 or len(projects)!=len(set(projects)) or not set(projects)<={p['id'] for p in data['projects']}: raise ValueError('请选择项目')
    if not isinstance(suppliers,list) or not suppliers or len(suppliers)!=len(set(suppliers)) or not set(suppliers)<={s['id'] for s in data['suppliers']}: raise ValueError('请选择供应商')
    for bill in data['bills']:
        if bill['supplier_id'] in suppliers and set(bill['project_ids'])&set(projects) and overlap(start,end,bill['start_date'],bill['end_date']):
            raise Conflict(f"供应商{bill['supplier_id']}的项目及时间范围已生成结算单（{bill['id']}），无法重复生成，请处理原结算单")
    created=[]
    for supplier in suppliers:
        rows=[w for w in data['work'] if w['supplier_id']==supplier and w['project_id'] in projects and start<=w['date']<=end]
        if not rows: raise ValueError('供应商'+supplier+'在筛选范围内没有可结算工作量')
        bill=build_bill(data,supplier,projects,start,end,rows)
        # IDs remain distinct before the all-or-nothing transaction commits.
        data['bills'].append(bill);created.append(bill)
    return created


def adjustments(bill,body):
    subsidy=decimal(body.get('subsidy',0),'补贴金额（最多2位小数）',2)
    deduction=decimal(body.get('deduction',0),'扣款金额（最多2位小数）',2)
    subsidy_reason=text(body.get('subsidy_reason'),'补贴原因') if subsidy else ''
    deduction_reason=text(body.get('deduction_reason'),'扣款原因') if deduction else ''
    total=Decimal(bill['base_amount'])+Decimal(bill.get('extra_amount','0'))+subsidy-deduction
    if total<0: raise ValueError('扣款后应付金额不能为负数')
    bill.update(subsidy=money(subsidy),subsidy_reason=subsidy_reason,deduction=money(deduction),deduction_reason=deduction_reason,total_amount=money(total))
    bill['revision']+=1


def signature_image(value):
    if not isinstance(value,str) or not value.startswith('data:image/png;base64,') or len(value)>700000: raise ValueError('请完成手写签字')
    try:
        raw=base64.b64decode(value.split(',',1)[1],validate=True)
        with Image.open(io.BytesIO(raw)) as im:
            if im.format!='PNG' or im.width*im.height>2000000 or min(im.size)<40: raise ValueError()
            white=Image.new('RGBA',im.size,'white');white.alpha_composite(im.convert('RGBA'));im=white.convert('RGB')
            bbox=ImageChops.difference(im,Image.new('RGB',im.size,'white')).getbbox()
            if bbox is None or bbox[2]-bbox[0]<8 or bbox[3]-bbox[1]<4: raise ValueError()
            output=io.BytesIO();im.save(output,format='PNG')
        return 'data:image/png;base64,'+base64.b64encode(output.getvalue()).decode()
    except Exception: raise ValueError('请完成有效的手写签字，不能提交空白画布')


def signed_hash(bill):
    fields={k:bill[k] for k in ('id','supplier_id','project_ids','start_date','end_date','lines','base_amount','subsidy','subsidy_reason','deduction','deduction_reason','total_amount','revision')}
    if 'person_adjustments' in bill: fields['person_adjustments']=bill['person_adjustments']
    return hashlib.sha256(json.dumps(fields,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def act(data,action,body):
    if action=='policy-create':
        require_admin();return dict(id=policy_create(data,body)['id'])
    if action=='policy-stop':
        require_admin();policy=find(data['policies'],body.get('id'))
        if policy['status']!='启用': raise Conflict('定价策略已停用，请刷新')
        policy['status']='停用';log(policy,'停用定价策略',old='启用',reason=text(body.get('reason'),'停用原因'))
        return {}
    if action=='bill-generate':
        require_admin();return dict(ids=[b['id'] for b in generate(data,body)])
    bill=find(data['bills'],body.get('id'))
    if role()=='supplier' and (bill['supplier_id']!=supplier_id() or not bill['supplier_visible']): abort(404)
    old=bill['approval_status']
    if bill.get('legacy_locked'): raise Conflict('历史已签署结算单只读，请查看原始凭证')
    if action=='person-extra':
        require_admin()
        if old not in ('待发起','已驳回'): raise Conflict('当前审批状态不可调整额外费用')
        person=find(people(bill),body.get('worker_id'))
        direction=body.get('direction')
        if direction not in ('加钱','减钱'): raise ValueError('请选择加钱或减钱')
        amount=decimal(body.get('amount'),'额外费用（最多2位小数）',2,True)
        if Decimal(person['total_amount'])+(amount if direction=='加钱' else -amount)<0: raise ValueError('该人员调整后费用不能为负数')
        extra=dict(id='E'+str(len(bill.get('person_adjustments',[]))+1).zfill(3),worker_id=person['id'],worker_name=person['name'],direction=direction,amount=money(amount),reason=text(body.get('reason'),'额外费用原因'),time=now(),actor=actor_name())
        bill.setdefault('person_adjustments',[]).append(extra);recalculate(bill);bill['revision']+=1
        log(bill,'调整人员额外费用',old,extra['reason'],details=deepcopy(extra))
        return dict(id=bill['id'])
    if action in ('bill-adjust','bill-submit'):
        require_admin()
        if old not in ('待发起','已驳回'): raise Conflict('当前审批状态不可修改或提交')
        before={k:bill[k] for k in ('subsidy','deduction','total_amount')}
        adjustments(bill,body)
        if action=='bill-submit': bill['approval_status']='审批中'
        log(bill,'提交审核' if action=='bill-submit' else '调整补贴与扣款',old,details=dict(before=before,after={k:bill[k] for k in ('subsidy','subsidy_reason','deduction','deduction_reason','total_amount')}))
    elif action=='bill-review':
        if not is_reviewer(): abort(403,description='仅固定结算审核员可以审核')
        if old!='审批中': raise Conflict('结算单已处理，请刷新')
        decision=body.get('decision')
        if decision not in ('通过','驳回'): raise ValueError('请选择审核结果')
        reason=text(body.get('reason'),'驳回原因') if decision=='驳回' else str(body.get('reason','')).strip()[:500]
        bill['approval_status']='供应商确认中' if decision=='通过' else '已驳回'
        if decision=='通过': bill['supplier_visible']=True
        log(bill,'审核'+decision,old,reason)
    elif action=='bill-appeal':
        if role()!='supplier': abort(403)
        if old!='供应商确认中': raise Conflict('当前状态不可申诉')
        reason=text(body.get('reason'),'申诉原因')
        bill['appeals'].append(dict(reason=reason,created_at=now(),created_by=actor_name(),resolution=None))
        bill['approval_status']='申诉中';log(bill,'供应商申诉',old,reason)
    elif action=='bill-resolve':
        if not is_reviewer(): abort(403,description='仅固定结算审核员可以处理申诉')
        if old!='申诉中': raise Conflict('当前状态无待处理申诉')
        decision=body.get('decision')
        if decision not in ('接受申诉','维持原结算'): raise ValueError('请选择申诉处理结果')
        reason=text(body.get('reason'),'处理意见')
        bill['approval_status']='已驳回' if decision=='接受申诉' else '供应商确认中'
        bill['appeals'][-1]['resolution']=dict(decision=decision,reason=reason,time=now(),actor=actor_name())
        log(bill,decision,old,reason)
    elif action=='bill-confirm':
        if role()!='supplier': abort(403)
        if old!='供应商确认中': raise Conflict('当前状态不可确认')
        if not body.get('consent') is True: raise ValueError('请确认已核对结算金额并同意签字确认')
        name=text(body.get('signer_name'),'签署人姓名',60);image=signature_image(body.get('signature'))
        bill['signature']=dict(name=name,image=image,time=now(),content_hash=signed_hash(bill))
        bill['approval_status']='已通过';log(bill,'供应商签字确认',old,details=dict(signer_name=name,content_hash=bill['signature']['content_hash']))
    elif action=='bill-settle':
        require_admin()
        if old!='已通过' or bill['settlement_status']!='未结算': raise Conflict('仅已通过且未结算的结算单可以标记已结算')
        receipt=text(body.get('receipt'),'结算凭证编号',100);paid_date=day(body.get('paid_date'),'结算日期')
        bill.update(settlement_status='已结算',receipt=receipt,paid_date=paid_date)
        log(bill,'标记已结算',old,details=dict(receipt=receipt,paid_date=paid_date,amount=bill['total_amount']))
    else: abort(404)
    return dict(id=bill['id'])


def migrate_catalog(data):
    if all('project_id' in m for m in data['memberships']): return
    old_members=deepcopy(data['memberships']);old_policies=deepcopy(data['policies'])
    members=[];policies=[];mapping={};policy_map={}
    # Retain original IDs for the first project; allocate distinct IDs elsewhere.
    member_number=max(int(m['id'][1:]) for m in old_members)
    policy_number=max(int(p['id'][1:]) for p in old_policies)
    for index,project in enumerate(data['projects']):
        for original in old_members:
            member=deepcopy(original)
            if index:
                member_number+=1;member['id']='M'+str(member_number).zfill(3)
            member['project_id']=project['id'];member['legacy_membership_id']=original['id']
            mapping[(project['id'],original['id'])]=member['id'];members.append(member)
        for original in old_policies:
            policy=deepcopy(original)
            if index:
                policy_number+=1;policy['id']='P'+str(policy_number).zfill(3)
            policy.update(project_id=project['id'],membership_id=mapping[(project['id'],original['membership_id'])],legacy_policy_id=original['id'],tiers=legacy_tiers(original) if original['quality_mode']=='first_pass' else [])
            for key in ('threshold','reward_enabled','reward_threshold','reward_multiplier'): policy.pop(key,None)
            policy_map[(project['id'],original['id'])]=policy['id'];policies.append(policy)
    data['memberships']=members;data['policies']=policies
    for work in data['work']:
        work['membership_id']=mapping[(work['project_id'],work['membership_id'])]
        attach_worker(work)


def attach_worker(work):
    if work.get('worker_id'): return
    number=(date.fromisoformat(work['date']).toordinal()//3+int(work['membership_id'][1:]))%3
    names={'01':['李燕','刘立斌','郭文静'],'02':['张晨','陈雨','王林'],'03':['赵明','周宁','孙悦']}
    work.update(worker_id='S'+work['supplier_id']+'-U'+str(number+1).zfill(2),worker_name=names.get(work['supplier_id'],['人员一','人员二','人员三'])[number])


def migrate_billing(data):
    if data.get('version',1)>=2: return
    migrate_catalog(data)
    work_by_id={w['id']:w for w in data['work']}
    old_bills=deepcopy(data['bills']);data['legacy_bills']=deepcopy(old_bills)
    # Keep signed records byte-for-byte financially intact and read-only.
    for old in old_bills:
        original=find(data['bills'],old['id'])
        if old.get('signature'):
            original['legacy_locked']=True;continue
        project_ids=sorted({line['project_id'] for line in old['lines']})
        children=[]
        for index,project_id in enumerate(project_ids):
            snapshots={};works=[]
            for line in old['lines']:
                if line['project_id']!=project_id: continue
                policy=deepcopy(line['policy'])
                target=next(p for p in data['policies'] if p['project_id']==project_id and p['legacy_policy_id']==policy['id'])
                policy.update(id=target['id'],project_id=project_id,membership_id=target['membership_id'],tiers=legacy_tiers(policy) if policy['quality_mode']=='first_pass' else [])
                for row in line['work_items']:
                    work=deepcopy(row)
                    work['membership_id']=work_by_id[row['id']]['membership_id'];attach_worker(work)
                    snapshots[work['id']]=policy;works.append(work)
            child=deepcopy(old)
            child.update(project_id=project_id,project_ids=[project_id],lines=calculate_lines(data,old['supplier_id'],project_id,works,snapshots),person_adjustments=[],extra_amount='0.00',migrated_from=old['id'])
            child['base_amount']=money(sum((Decimal(l['amount']) for l in child['lines']),Decimal(0)))
            if index:
                child['id']=new_id(data['bills'],'B');data['bills'].append(child)
            else:
                original.clear();original.update(child);child=original
            children.append(child)
        denominator=sum((Decimal(c['base_amount']) for c in children),Decimal(0))
        for key in ('subsidy','deduction'):
            remainder=Decimal(old[key])
            for index,child in enumerate(children):
                allocated=remainder if index==len(children)-1 else Decimal(money(Decimal(old[key])*Decimal(child['base_amount'])/denominator)) if denominator else Decimal(0)
                child[key]=money(allocated);remainder-=allocated
        for child in children:
            recalculate(child)
            if not child.get('sample') and child['approval_status'] not in ('待发起','已驳回'):
                child['approval_status']='待发起';child['supplier_visible']=False
            log(child,'按项目拆分并生成人员明细',old['approval_status'],details=dict(original_bill=old['id'],original_amount=old['total_amount'],project_id=child['project_id'],original_snapshot_retained=True),actor='演示数据迁移')
    data['version']=2


def init_billing(root):
    if 'billing' in root:
        migrate_billing(root['billing']);return root['billing']
    from data_platform_refactor import PROCESSING_FLOWS, PROJECT_MANAGEMENT_ITEMS
    data=dict(suppliers=deepcopy(SUPPLIERS),projects=[dict(id=p['id'],name=p['name']) for p in PROJECT_MANAGEMENT_ITEMS],memberships=[],policies=[],work=[],bills=[])
    flows=[dict(id='flow.pretraining.quality@1',name='预训练数据质检流程',version='v1',human_nodes=['采集质检','质检验收'])]+[f for f in PROCESSING_FLOWS if f['human_nodes']]
    for supplier in SUPPLIERS:
        chosen=flows if supplier['id']=='01' else [f for f in flows if f.get('stage')=='标注'] if supplier['id']=='02' else [f for f in flows if f.get('stage')!='标注' or f['id']=='flow.annotation.e2e-review@2']
        for flow in chosen:
            for index,node in enumerate(flow['human_nodes']):
                if node=='内部验收': continue
                exited=supplier['id']=='03' and flow['id']=='flow.annotation.e2e-review@2'
                member=dict(id='M'+str(len(data['memberships'])+1).zfill(3),supplier_id=supplier['id'],flow_id=flow['id'],flow_name=flow['name'],flow_version=flow['version'],node_id=flow['id']+'::'+str(index),node_name=node,status='已退出' if exited else '参与中',joined_at='2026-09-01',exited_at='2026-10-15' if exited else None)
                data['memberships'].append(member)
                price=Decimal(50+index*10+int(supplier['id'])*5)
                policy=dict(id=new_id(data['policies'],'P'),supplier_id=supplier['id'],membership_id=member['id'],flow_id=member['flow_id'],node_id=member['node_id'],price=str(price),unit='小时' if index%2==0 else '片段',quality_mode='first_pass' if index%2==0 else 'none',threshold='95' if index%2==0 else None,start_date='2026-09-01',end_date='2026-10-31' if len(data['policies'])==0 else '2026-12-31',status='启用',reward_enabled=False,reward_threshold='98',reward_multiplier='1.1',created_at='2026-09-01 09:00:00',created_by='管理员',logs=[])
                log(policy,'确认启用定价策略',actor='管理员',at='2026-09-01 09:00:00');data['policies'].append(policy)
                if len(data['policies'])==1:
                    future=deepcopy(policy);future.update(id='P002',price='60',start_date='2026-11-01',end_date='2026-12-31',logs=[])
                    log(future,'确认启用定价策略',actor='管理员',at='2026-09-01 09:05:00');data['policies'].append(future)
                for offset in range(27):
                    day_value=(date(2026,9,25)+timedelta(days=offset)).isoformat()
                    if exited and day_value>member['exited_at']: continue
                    fragments=80+index*10;errors=[2,5,8][(offset+index)%3]
                    data['work'].append(dict(id='W'+str(len(data['work'])+1).zfill(5),supplier_id=supplier['id'],membership_id=member['id'],project_id='PRJ-001' if offset%3 else 'PRJ-002',date=day_value,seconds=3600+index*600,records=12+index,fragments=fragments,errors=errors))
    root['billing']=data
    migrate_catalog(data)
    data['version']=2
    # Seed visible examples outside the default October generation range.
    for start,end,target in [('2026-09-25','2026-09-26','供应商确认中'),('2026-09-27','2026-09-28','申诉中')]:
        bill=generate(data,dict(project_ids=['PRJ-001'],supplier_ids=['01'],start_date=start,end_date=end))[0]
        bill['sample']=True;bill['logs']=[]
        bill.update(created_at=start+' 18:00:00',created_by='管理员')
        log(bill,'生成结算单',actor='管理员',at=start+' 18:00:00')
        bill['approval_status']='审批中';log(bill,'提交审核','待发起',actor='管理员',at=end+' 09:00:00')
        bill.update(approval_status='供应商确认中',supplier_visible=True);log(bill,'审核通过','审批中',actor='结算审核员',at=end+' 10:00:00')
        if target=='申诉中':
            reason='请核对本期质量系数与补贴金额。';bill['approval_status']='申诉中'
            bill['appeals'].append(dict(reason=reason,created_at=end+' 11:00:00',created_by='供应商01',resolution=None))
            log(bill,'供应商申诉','供应商确认中',reason,actor='供应商01',at=end+' 11:00:00')
    return data


def visible_bill(bill):
    copy=deepcopy(bill)
    copy['people']=people(bill)
    if role()=='supplier':
        copy['can_confirm']=bill['approval_status']=='供应商确认中'
        copy['approval_status']={'申诉中':'申诉中','已通过':'已通过'}.get(bill['approval_status'],'确认中')
    return copy


def register_billing(app,render_page):
    @app.get('/data/s028/pricing')
    def s028_pricing():
        require_admin();return billing_page('pricing')

    @app.get('/data/s028/settlements')
    def s028_settlements(): return billing_page('settlements')

    @app.get('/data/s028/settlements/<bill_id>')
    def s028_settlement_detail(bill_id): return billing_page('settlement-detail',bill_id)

    def billing_page(page,bill_id=None):
        session['s028_enabled']=True
        with state() as root:
            data=init_billing(root)
            bills=data['bills'] if role()=='admin' else [b for b in data['bills'] if b['supplier_id']==supplier_id() and b['supplier_visible']]
            selected=find(bills,bill_id) if bill_id else None
            payload=dict(role=role(),supplier_id=supplier_id(),actor=actor_name(),is_reviewer=is_reviewer(),reviewer_id=reviewer_id(),suppliers=data['suppliers'] if role()=='admin' else [s for s in data['suppliers'] if s['id']==supplier_id()],projects=data['projects'] if role()=='admin' else [p for p in data['projects'] if any(p['id'] in b['project_ids'] for b in bills)],units=UNITS,approval_states=ADMIN_STATES if role()=='admin' else ['确认中','申诉中','已通过'],bills=[{k:v for k,v in visible_bill(b).items() if k not in ('lines','logs','signature','appeals','people')} for b in bills] if page=='settlements' else [],selected=visible_bill(selected) if selected else None)
            if role()=='admin' and page=='pricing': payload.update(memberships=data['memberships'],policies=data['policies'])
        title='单价管理' if page=='pricing' else '结算单详情' if selected else '结算管理'
        return render_page(title,render_template('s028/billing.html',page=page,title=title,payload=payload),module='data',active='/data/s028/pricing' if page=='pricing' else '/data/s028/settlements')

    @app.post('/data/s028/billing/actor')
    def s028_billing_actor():
        require_admin();actor=request.form.get('actor')
        if actor not in ('settlement-admin',reviewer_id()): abort(400)
        session['s028_billing_actor']=actor
        return redirect('/data/s028/settlements')

    @app.post('/data/s028/billing/api/<action>')
    def s028_billing_action(action):
        body=request.get_json(silent=True)
        if not isinstance(body,dict): return jsonify(error='无效请求'),400
        try:
            with state() as root:
                result=act(init_billing(root),action,body)
            return jsonify(ok=True,**result)
        except Conflict as error: return jsonify(error=str(error)),409
        except (ValueError,KeyError,TypeError,InvalidOperation) as error: return jsonify(error=str(error)),400
