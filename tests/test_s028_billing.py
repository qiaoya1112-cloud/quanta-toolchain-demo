from copy import deepcopy
import base64
import io
import json
import re
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from PIL import Image, ImageDraw
from toolchain_demo import app
from s028 import state
from s028_billing import quality, signed_hash, build_bill, validate_tiers, migrate_billing


class BillingTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        app.config.update(TESTING=True,S028_DB=str(Path(self.tmp.name)/'billing.sqlite3'))
        self.client=app.test_client()
        self.client.get('/data/s028/pricing')
    def tearDown(self): self.tmp.cleanup()
    def post(self,action,**body): return self.client.post('/data/s028/billing/api/'+action,json=body)
    def data(self):
        with app.app_context(),state() as root: return json.loads(json.dumps(root['billing']))
    def identity(self,role='admin',supplier='01',reviewer=False):
        with self.client.session_transaction() as s:
            s['s028_role']=role;s['s028_supplier']=supplier
            s['s028_billing_actor']='settlement-reviewer' if reviewer else 'settlement-admin'
    def bill(self,id): return next(b for b in self.data()['bills'] if b['id']==id)
    def generate(self,**overrides):
        body=dict(project_ids=['PRJ-001'],supplier_ids=['01'],start_date='2026-10-01',end_date='2026-10-10');body.update(overrides)
        return self.post('bill-generate',**body)
    def signature(self,blank=False):
        im=Image.new('RGB',(600,180),'white')
        if not blank: ImageDraw.Draw(im).line([(20,100),(100,30),(140,110),(200,40)],fill='black',width=4)
        output=io.BytesIO();im.save(output,'PNG')
        return 'data:image/png;base64,'+base64.b64encode(output.getvalue()).decode()
    def payload(self,url):
        html=self.client.get(url).get_data(as_text=True)
        return json.loads(re.search(r'<script id="sbPayload"[^>]*>(.*?)</script>',html,re.S).group(1))
    def test_quality_threshold_and_no_factor(self):
        p=dict(quality_mode='first_pass',threshold='95')
        self.assertEqual(quality(100,5,p),(Decimal('.95'),Decimal(1)))
        self.assertEqual(quality(100,10,p),(Decimal('.9'),Decimal('.9')))
        self.assertEqual(quality(0,0,dict(quality_mode='none')),(None,Decimal(1)))
        for total,errors in [(0,0),(10,11),(10,-1)]:
            with self.assertRaises(ValueError): quality(total,errors,p)
    def test_amount_uses_full_quantity_and_policy_date_boundaries(self):
        with app.test_request_context('/'):
            data=self.data();member=data['memberships'][0]
            base=data['policies'][0].copy();base.update(price='7.1234',start_date='2026-10-01',end_date='2026-10-01')
            next_policy=base.copy();next_policy.update(id='NEXT',price='9.1234',start_date='2026-10-02',end_date='2026-10-02')
            data['policies']=[base,next_policy]
            rows=[dict(id='W1',membership_id=member['id'],supplier_id='01',project_id='PRJ-001',date='2026-10-01',seconds=600,fragments=100,errors=10,records=2),dict(id='W2',membership_id=member['id'],supplier_id='01',project_id='PRJ-001',date='2026-10-02',seconds=600,fragments=100,errors=5,records=2)]
            bill=build_bill(data,'01',['PRJ-001'],'2026-10-01','2026-10-02',rows)
            self.assertEqual([l['amount'] for l in bill['lines']],['1.10','1.41'])
            self.assertEqual([l['coefficient'] for l in bill['lines']],['0.925','0.925'])
            self.assertEqual(bill['base_amount'],'2.51')
            self.assertEqual(Decimal(bill['lines'][0]['quantity']),Decimal(600)/3600)
    def test_policy_overlap_boundary_immutable_and_history(self):
        p=self.data()['policies'][0]
        body={k:p[k] for k in ('project_id','supplier_id','membership_id','price','unit','quality_mode','tiers')}
        body.update(start_date='2026-10-31',end_date='2026-10-31')
        self.assertEqual(self.post('policy-create',**body).status_code,409)
        body.update(start_date='2027-01-01',end_date='2027-01-31',price='1.1234')
        r=self.post('policy-create',**body);self.assertEqual(r.status_code,200)
        self.assertEqual(self.post('policy-stop',id=r.json['id'],reason='').status_code,400)
        self.assertEqual(next(x for x in self.data()['policies'] if x['id']==r.json['id'])['status'],'启用')
        self.assertEqual(self.post('policy-stop',id=r.json['id'],reason='替换定价').status_code,200)
        self.assertEqual(self.post('policy-create',**body).status_code,200)
        self.assertEqual(self.post('policy-delete',id=p['id']).status_code,404)
        self.assertTrue(any(m['status']=='已退出' for m in self.data()['memberships']))
        body['tiers']=[dict(lower=1,upper=100,mode='rate')]
        self.assertEqual(self.post('policy-create',**body).status_code,400)
    def test_duplicate_and_atomic_generation(self):
        r=self.generate();self.assertEqual(r.status_code,200)
        self.assertEqual(self.generate(start_date='2026-10-10',end_date='2026-10-12').status_code,409)
        self.assertEqual(self.generate(start_date='2026-10-11',end_date='2026-10-12').status_code,200)
        count=len(self.data()['bills'])
        with app.app_context(),state() as root: root['billing']['work']=[w for w in root['billing']['work'] if w['supplier_id']!='02']
        self.assertEqual(self.generate(supplier_ids=['01','02'],start_date='2026-10-13',end_date='2026-10-14').status_code,400)
        self.assertEqual(len(self.data()['bills']),count)
    def test_fixed_reviewer_signature_lock_payment_and_logs(self):
        id=self.generate().json['ids'][0]
        self.assertEqual(self.post('bill-submit',id=id,subsidy='10',deduction='2',deduction_reason='返工').status_code,400)
        self.assertEqual(self.post('bill-submit',id=id,subsidy='10',subsidy_reason='补贴',deduction='2',deduction_reason='返工').status_code,200)
        self.assertEqual(self.post('bill-review',id=id,decision='通过',actor='settlement-reviewer').status_code,403)
        self.identity(reviewer=True)
        self.assertEqual(self.post('bill-review',id=id,decision='通过').status_code,200)
        self.identity('supplier','02');self.assertEqual(self.client.get('/data/s028/settlements/'+id).status_code,404)
        self.identity('supplier');self.assertEqual(self.post('bill-settle',id=id,receipt='x',paid_date='2026-10-22').status_code,403)
        self.assertEqual(self.post('bill-confirm',id=id,consent=True,signer_name='测试用户',signature=self.signature(True)).status_code,400)
        self.assertEqual(self.post('bill-confirm',id=id,consent=True,signer_name='测试用户',signature=self.signature()).status_code,200)
        b=self.bill(id);self.assertEqual(b['signature']['content_hash'],signed_hash(b))
        self.assertEqual((b['approval_status'],b['settlement_status']),('已通过','未结算'))
        self.identity();self.assertEqual(self.post('bill-adjust',id=id,subsidy=20,subsidy_reason='改动').status_code,409)
        self.assertEqual(self.post('bill-settle',id=id,receipt='PAY-TEST',paid_date='2026-10-22').status_code,200)
        self.assertEqual(self.post('bill-settle',id=id,receipt='PAY-TEST',paid_date='2026-10-22').status_code,409)
        self.assertEqual([l['action'] for l in self.bill(id)['logs']],['生成结算单','提交审核','审核通过','供应商签字确认','标记已结算'])
    def test_appeal_rejection_revision_and_supplier_visibility(self):
        self.identity('supplier');self.assertEqual(self.post('bill-appeal',id='B001',reason='').status_code,400)
        self.assertEqual(self.post('bill-appeal',id='B001',reason='补贴遗漏').status_code,200)
        self.identity(reviewer=True)
        self.assertEqual(self.post('bill-resolve',id='B001',decision='接受申诉',reason='需核对补贴').status_code,200)
        self.identity('supplier');p=self.payload('/data/s028/settlements/B001')
        self.assertEqual(p['selected']['approval_status'],'确认中');self.assertFalse(p['selected']['can_confirm'])
        self.identity();self.assertEqual(self.post('bill-submit',id='B001',subsidy='10',subsidy_reason='补发').status_code,200)
        self.identity(reviewer=True)
        self.assertEqual(self.post('bill-review',id='B001',decision='驳回',reason='').status_code,400)
        self.assertEqual(self.post('bill-review',id='B001',decision='驳回',reason='补充说明').status_code,200)
        self.assertEqual(self.post('bill-resolve',id='B002',decision='维持原结算',reason='核对无误').status_code,200)
        self.assertEqual(self.bill('B002')['approval_status'],'供应商确认中')
    def test_supplier_isolation_hidden_drafts_and_admin_only_routes(self):
        id=self.generate(supplier_ids=['02']).json['ids'][0]
        self.identity('supplier','02')
        self.assertEqual(self.client.get('/data/s028/pricing').status_code,403)
        self.assertEqual(self.client.post('/data/s028/billing/actor',data={'actor':'settlement-reviewer'}).status_code,403)
        self.assertEqual(self.client.get('/data/s028/settlements/'+id).status_code,404)
        self.assertEqual(self.post('bill-appeal',id='B001',reason='越权').status_code,404)
        self.assertEqual(self.generate().status_code,403)
        self.assertEqual(self.payload('/data/s028/settlements')['bills'],[])
        self.assertEqual(self.payload('/data/s028/settlements')['projects'],[])
        self.identity('supplier')
        p=self.payload('/data/s028/settlements');self.assertEqual(p['approval_states'],['确认中','申诉中','已通过'])
        self.assertTrue(all(b['supplier_id']=='01' for b in p['bills']))
    def test_snapshot_survives_policy_stop_and_missing_policy_fails(self):
        id=self.generate().json['ids'][0];before=self.bill(id)['lines'];pid=before[0]['policy']['id']
        self.assertEqual(self.post('policy-stop',id=pid,reason='切换策略').status_code,200)
        self.assertEqual(self.bill(id)['lines'],before)
        self.assertEqual(self.generate(start_date='2026-10-11',end_date='2026-10-12').status_code,400)

    def test_tier_coverage_boundaries_and_reward_coefficients(self):
        tiers=[dict(lower=98,upper=100,mode='fixed',coefficient=105),dict(lower=95,upper=98,mode='fixed',coefficient=100),dict(lower=0,upper=95,mode='rate')]
        policy=dict(quality_mode='first_pass',tiers=validate_tiers(tiers))
        for errors,coefficient in [(0,'1.05'),(2,'1.05'),(3,'1'),(5,'1'),(6,'.94'),(100,'0')]:
            self.assertEqual(quality(100,errors,policy)[1],Decimal(coefficient))
        for bad in [tiers[:-1],[dict(lower=0,upper=99,mode='rate')],[dict(lower=0,upper=50,mode='rate'),dict(lower=49,upper=100,mode='rate')],[dict(lower=0,upper=0,mode='rate')],[]]:
            with self.assertRaises(ValueError): validate_tiers(bad)
    def test_project_scoped_pricing_and_single_project_bills(self):
        p=self.data()['policies'][0]
        self.assertEqual(self.generate(project_ids=['PRJ-001','PRJ-002']).status_code,400)
        self.assertEqual(self.post('policy-create',project_id='PRJ-002',supplier_id=p['supplier_id'],membership_id=p['membership_id'],price=3,unit='小时',quality_mode='none',start_date='2027-01-01',end_date='2027-01-31').status_code,400)
        first=self.generate().json['ids'][0]
        second=self.generate(project_ids=['PRJ-002']).json['ids'][0]
        self.assertEqual(self.bill(first)['project_ids'],['PRJ-001'])
        self.assertEqual(self.bill(second)['project_ids'],['PRJ-002'])
        self.assertTrue(all(l['project_id']=='PRJ-001' for l in self.bill(first)['lines']))
    def test_person_breakdown_daily_reconciliation_and_extra_permissions(self):
        ident=self.generate().json['ids'][0];bill=self.bill(ident)
        persons=self.payload('/data/s028/settlements/'+ident)['selected']['people']
        self.assertGreaterEqual(len(persons),2)
        self.assertEqual(sum(Decimal(p['total_amount']) for p in persons),Decimal(bill['base_amount']))
        for line in bill['lines']:
            self.assertEqual(sum(Decimal(day['amount']) for day in line['daily']),Decimal(line['amount']))
            self.assertTrue(all(day['coefficient']==line['coefficient'] for day in line['daily']))
        who=persons[0]['id']
        self.assertEqual(self.post('person-extra',id=ident,worker_id=who,direction='加钱',amount='10',reason='').status_code,400)
        self.assertEqual(self.post('person-extra',id=ident,worker_id=who,direction='加钱',amount='10',reason='夜班').status_code,200)
        self.assertEqual(self.post('person-extra',id=ident,worker_id=who,direction='减钱',amount='3',reason='返工').status_code,200)
        self.assertEqual(self.bill(ident)['extra_amount'],'7.00')
        self.assertEqual(Decimal(self.bill(ident)['total_amount']),Decimal(bill['base_amount'])+7)
        self.assertEqual(self.post('person-extra',id=ident,worker_id='UNKNOWN',direction='加钱',amount='1',reason='x').status_code,404)
        self.post('bill-submit',id=ident)
        self.assertEqual(self.post('person-extra',id=ident,worker_id=who,direction='加钱',amount='1',reason='x').status_code,409)
        self.identity('supplier')
        self.assertEqual(self.post('person-extra',id='B001',worker_id=who,direction='加钱',amount='1',reason='x').status_code,403)
    def test_cycle_quality_is_reused_across_policy_periods(self):
        with app.test_request_context('/'):
            data=self.data();member=data['memberships'][0]
            p=data['policies'][0].copy();p.update(start_date='2026-10-01',end_date='2026-10-01',price='10',quality_mode='first_pass',tiers=validate_tiers([dict(lower=0,upper=95,mode='rate'),dict(lower=95,upper=100,mode='fixed',coefficient=100)]))
            p2=p.copy();p2.update(id='NEXT',start_date='2026-10-02',end_date='2026-10-02',price='20')
            data['policies']=[p,p2]
            rows=[dict(id='W1',membership_id=member['id'],supplier_id='01',project_id='PRJ-001',date='2026-10-01',seconds=3600,fragments=100,errors=0,records=2),dict(id='W2',membership_id=member['id'],supplier_id='01',project_id='PRJ-001',date='2026-10-02',seconds=3600,fragments=100,errors=20,records=2)]
            b=build_bill(data,'01',['PRJ-001'],'2026-10-01','2026-10-02',rows)
            self.assertEqual([l['coefficient'] for l in b['lines']],['0.9','0.9'])
            self.assertEqual([l['amount'] for l in b['lines']],['9.00','18.00'])

    def test_legacy_migration_splits_projects_retains_source_and_is_idempotent(self):
        with app.test_request_context('/'):
            data=self.data();mapping={m['id']:m['legacy_membership_id'] for m in data['memberships']}
            policy_mapping={p['id']:p['legacy_policy_id'] for p in data['policies']}
            first=build_bill(data,'01',['PRJ-001'],'2026-10-01','2026-10-10',[w for w in data['work'] if w['supplier_id']=='01' and w['project_id']=='PRJ-001' and '2026-10-01'<=w['date']<='2026-10-10'])
            second=build_bill(data,'01',['PRJ-002'],'2026-10-01','2026-10-10',[w for w in data['work'] if w['supplier_id']=='01' and w['project_id']=='PRJ-002' and '2026-10-01'<=w['date']<='2026-10-10'])
            old=deepcopy(first);old.update(id='B100',project_ids=['PRJ-001','PRJ-002'],lines=first['lines']+second['lines'],subsidy='11.01',subsidy_reason='补贴')
            old['base_amount']=str(Decimal(first['base_amount'])+Decimal(second['base_amount']));old['total_amount']=str(Decimal(old['base_amount'])+Decimal(old['subsidy']))
            for l in old['lines']:
                l['policy']['id']=policy_mapping[l['policy']['id']]
                l['policy']['threshold']='95';l['policy'].pop('tiers',None)
                for w in l['work_items']:
                    w['membership_id']=mapping[w['membership_id']];w.pop('worker_id',None);w.pop('worker_name',None)
            original=deepcopy(old)
            data['memberships']=[m for m in data['memberships'] if m['project_id']=='PRJ-001']
            for m in data['memberships']: m.pop('project_id')
            data['policies']=[p for p in data['policies'] if p['project_id']=='PRJ-001']
            for p in data['policies']: p.pop('project_id');p.pop('tiers');p['threshold']='95'
            for w in data['work']:
                w['membership_id']=mapping[w['membership_id']];w.pop('worker_id',None);w.pop('worker_name',None)
            signed=deepcopy(original);signed.update(id='B101',signature=dict(name='历史签署人',content_hash='original-proof'),approval_status='已通过')
            data['bills']=[old,deepcopy(signed)];data.pop('version',None)
            migrate_billing(data)
            self.assertEqual(data['legacy_bills'],[original,signed])
            self.assertEqual(len(data['bills']),3)
            current_signed=next(b for b in data['bills'] if b['id']=='B101')
            self.assertTrue(current_signed.pop('legacy_locked'));self.assertEqual(current_signed,signed);current_signed['legacy_locked']=True
            migrated=[b for b in data['bills'] if not b.get('legacy_locked')]
            self.assertTrue(all(len(b['project_ids'])==1 for b in migrated))
            self.assertEqual(sum(Decimal(b['subsidy']) for b in migrated),Decimal('11.01'))
            again=deepcopy(data);migrate_billing(data);self.assertEqual(data,again)


if __name__=='__main__': unittest.main()
