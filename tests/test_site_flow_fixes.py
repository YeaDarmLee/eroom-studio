"""Every test uses create_app('testing'): SQLite only, scheduler/SMS disabled."""
import json
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

from app import create_app
from app.extensions import db
from app.models import Branch, Room, User, Contract
from app.models.request import Request
from app.models.coupon import Coupon
from app.models.branch import RoomImage, BranchImage
from app.models.sms import SmsTemplate, SmsLog
from app.services.auth_service import AuthService
from app.utils.sms_service import sms_service


class SiteFlowFixesTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app('testing')
        self.context = self.app.app_context()
        self.context.push()
        self.assertEqual(db.engine.url.get_backend_name(), 'sqlite')
        db.create_all()
        self.files = tempfile.TemporaryDirectory(prefix='site-flow-', dir=Path(__file__).parent)
        self.app.config['UPLOAD_FOLDER'] = self.files.name
        self.client = self.app.test_client()
        self.user = User(name='테스트', email='tenant@example.test', phone='01011112222')
        self.admin = User(name='관리자', email='admin@example.test', role='admin')
        self.branch = Branch(name='테스트점')
        db.session.add_all([self.user, self.admin, self.branch]); db.session.flush()
        self.room = Room(branch_id=self.branch.id, name='101', price=500000, deposit=300000, status='available')
        self.hourly = Room(branch_id=self.branch.id, name='시간제', room_type='time_based', price=10000, deposit=0, status='available')
        db.session.add_all([self.room, self.hourly]); db.session.commit()
        self.u = {'Authorization': 'Bearer ' + AuthService.generate_token(self.user.id)}
        self.a = {'Authorization': 'Bearer ' + AuthService.generate_token(self.admin.id)}
        self.no_provider = patch.object(sms_service, '_get_provider', side_effect=AssertionError('External SMS forbidden'))
        self.provider = self.no_provider.start()

    def tearDown(self):
        self.no_provider.stop()
        db.session.remove(); db.drop_all(); self.context.pop(); self.files.cleanup()

    def contract(self, **kwargs):
        data = dict(user_id=self.user.id, room_id=self.room.id, start_date=date(2026,12,1),
                    end_date=date(2027,1,31), months=2, price=500000, deposit=300000, status='active', payment_day=1)
        data.update(kwargs)
        c = Contract(**data); db.session.add(c); db.session.commit(); return c

    def apply(self, **kwargs):
        data = dict(room_id=self.room.id, start_date='2026-12-01', months=2)
        data.update(kwargs)
        return self.client.post('/api/contracts', headers=self.u, json=data)

    def coupon(self, **kwargs):
        data = dict(code='FLOW', discount_type='fixed', discount_value=10000, discount_cycle='monthly',
                    valid_from=date(2026,1,1), valid_until=date(2030,1,1), used_count=0)
        data.update(kwargs)
        c=Coupon(**data);db.session.add(c);db.session.commit();return c

    def test_local_and_test_ignore_production_url_and_block_delivery(self):
        with patch.dict(os.environ, {'DATABASE_URL':'mysql://production-must-never-be-used/db'}):
            isolated = create_app('testing')
            with isolated.app_context():
                self.assertEqual(db.engine.url.get_backend_name(), 'sqlite')
                self.assertFalse(isolated.config['SMS_ENABLED'])
                self.assertFalse(isolated.config['SCHEDULER_ENABLED'])
        with self.assertRaises(RuntimeError):
            create_app('testing', {'SQLALCHEMY_DATABASE_URI':'mysql://forbidden/db'})
        self.assertTrue(sms_service.send_sms(1, 'TEST', {})[0])
        self.provider.assert_not_called()

    def test_mock_login_is_unavailable(self):
        for path in ('mock-login','mock-admin-login'):
            self.assertEqual(self.client.post('/api/auth/'+path).status_code,404)

    def test_business_signup_and_signature_freeze_the_contract_identity(self):
        signup = dict(name='대표자', email='business@example.test', phone='01099998888',
                      password='test-password', business_name='테스트 상호')
        response = self.client.post('/api/auth/email-register', json=signup)
        self.assertEqual(response.status_code, 400)
        response = self.client.post('/api/auth/email-register', json={
            **signup, 'registration_number': '1234567890'
        })
        self.assertEqual(response.status_code, 201)
        account = response.json
        headers = {'Authorization': 'Bearer ' + account['access_token']}
        contract = self.contract(user_id=account['user']['id'], status='waiting_signature')
        path = f'/api/contracts/{contract.id}'
        view = self.client.get(path + '/view?mode=sign', headers=headers).json
        self.assertEqual(view['business_details'], ['테스트 상호', '123-45-67890'])
        self.assertIn('사업장 주소', view['html'])
        self.assertNotIn('signatureForm.birth_date', view['html'])

        payload = {'signature_data': 'data:image/png;base64,TEST', 'address': '테스트 사업장 주소'}
        self.assertEqual(self.client.post(path + '/sign', headers=headers, json=payload).status_code, 409)
        payload['business_details'] = view['business_details']
        self.assertEqual(self.client.post(path + '/sign', headers=headers, json=payload).status_code, 200)
        self.assertIsNone(contract.user_birth_date_snapshot)
        self.assertEqual(self.client.put('/api/auth/profile', headers=headers, json={
            'business_name': '새 상호', 'registration_number': '111-22-33333'
        }).status_code, 200)
        html = self.client.get(path + '/view', headers=headers).json['html']
        self.assertIn('테스트 상호', html)
        self.assertIn('123-45-67890', html)
        self.assertIn('테스트 사업장 주소', html)
        self.assertNotIn('새 상호', html)

    def test_lessor_address_freezes_at_signing_only(self):
        self.branch.owner_address = '구 주소'
        signed = self.contract(status='waiting_signature')
        pending = self.contract(status='waiting_signature', room_id=self.hourly.id, start_date=date(2026,12,1), end_date=date(2026,12,1), start_time='09:00', end_time='12:00')
        payload = {'signature_data': 'data:image/png;base64,TEST', 'address': '주소', 'birth_date': '19900101'}
        self.assertEqual(self.client.post(f'/api/contracts/{signed.id}/sign', headers=self.u, json=payload).status_code, 200)
        self.branch.owner_address = '새 주소'; db.session.commit()
        view = lambda c: self.client.get(f'/api/contracts/{c.id}/view', headers=self.u).json['html']
        self.assertIn('구 주소', view(signed)); self.assertNotIn('새 주소', view(signed))
        self.assertIn('새 주소', view(pending)); self.assertNotIn('구 주소', view(pending))
        self.assertEqual(self.client.put(f'/admin/api/contracts/{signed.id}', headers=self.a, json={'invalidate_signature': True}).status_code, 200)
        self.assertIsNone(signed.owner_address_snapshot)
        self.assertIn('새 주소', view(signed))

    def test_admin_business_conversion_updates_pending_contracts(self):
        signed = self.contract(signed_at=datetime.now(timezone.utc))
        pending = self.contract(status='waiting_signature')
        user_path = f'/admin/api/users/{self.user.id}'
        response = self.client.put(user_path, headers=self.a, json={
            'business_name': '변경 상호', 'registration_number': '123-45-67890'
        })
        self.assertEqual(response.status_code, 200)
        pending_view = self.client.get(f'/api/contracts/{pending.id}/view?mode=sign', headers=self.u).json
        self.assertEqual(pending_view['business_details'], ['변경 상호', '123-45-67890'])
        signed_view = self.client.get(f'/api/contracts/{signed.id}/view', headers=self.u).json['html']
        self.assertIn('생년월일', signed_view)
        self.assertNotIn('변경 상호', signed_view)

    def test_contract_claim_requires_admin_verification(self):
        c=self.contract(user_id=None,temp_user_phone='01099998888')
        r=self.client.post('/api/auth/email-register',json=dict(name='신규',email='new@example.test',phone='01099998888',password='test-password'))
        self.assertEqual(r.status_code,201)
        self.assertIsNone(c.user_id)
        req=Request.query.filter_by(type='account_link').first()
        path=f'/admin/api/requests/{req.id}/status'
        self.assertEqual(self.client.put(path,headers=self.a,json={'status':'done'}).status_code,400)
        self.assertEqual(self.client.put(path,headers=self.a,json={'status':'done','identity_verified':True}).status_code,200)
        self.assertEqual(c.user_id,r.json['user']['id'])

    def test_placeholder_registration_and_verified_transfer(self):
        legacy=User(email='temp_old@example.test',phone='01099998888');db.session.add(legacy);db.session.commit()
        c=self.contract(user_id=legacy.id)
        r=self.client.post('/api/auth/email-register',json=dict(name='실제',email='real@example.test',phone=legacy.phone,password='test-password'))
        self.assertEqual(r.status_code,201)
        self.assertEqual(c.user_id,legacy.id)
        req=Request.query.filter_by(type='account_link').first()
        approved=self.client.put(f'/admin/api/requests/{req.id}/status',headers=self.a,json={'status':'done','identity_verified':True})
        self.assertEqual(approved.status_code,200)
        self.assertEqual(c.user_id,r.json['user']['id'])
        self.assertIsNone(legacy.phone)
        self.assertEqual(db.session.get(User,c.user_id).phone,'01099998888')

    def test_coupon_count_lists_and_validation(self):
        coupon=self.coupon()
        r=self.apply(coupon_code=coupon.code)
        self.assertEqual(r.status_code,201)
        self.assertEqual(coupon.used_count,1)
        for path,headers in [('/api/contracts',self.u),('/admin/api/contracts',self.a),(f'/admin/api/contracts/{r.json["id"]}',self.a)]:
            self.assertEqual(self.client.get(path,headers=headers).status_code,200)

    def test_invalid_coupon_is_not_consumed(self):
        c=self.coupon(min_months=12)
        self.assertEqual(self.apply(coupon_code=c.code).status_code,400)
        self.assertEqual(c.used_count,0)
        self.assertEqual(Contract.query.count(),0)

    def test_large_discount_never_creates_negative_rent(self):
        c=self.coupon(discount_value=900000)
        r=self.apply(coupon_code=c.code)
        self.assertEqual(r.status_code,201)
        self.assertGreaterEqual(r.json['price'],0)
        self.assertGreaterEqual(r.json['initial_payment'],0)

    def test_invalid_periods_return_client_error(self):
        for months in (-1,0,True,'bad',1.5):
            self.assertEqual(self.apply(months=months).status_code,400)
        self.assertEqual(Contract.query.count(),0)

    def test_pending_termination_blocks_overlap_and_reserves_room(self):
        self.contract(status='terminate_requested',termination_effective_date=date(2027,1,10))
        self.assertEqual(self.apply().status_code,409)
        self.assertEqual(Contract.query.count(),1)

    def test_new_application_updates_public_room_status(self):
        self.assertEqual(self.apply().status_code,201)
        self.assertEqual(self.client.get(f'/api/public/rooms/{self.room.id}').json['status'],'reserved')

    def test_admin_contract_application_time_survives_approval(self):
        application = self.apply()
        self.assertEqual(application.status_code, 201)
        contract = db.session.get(Contract, application.json['id'])
        contract.status = 'active'
        manual = self.contract()

        response = self.client.get('/admin/api/contracts', headers=self.a)
        self.assertEqual(response.status_code, 200)
        contracts = {row['id']: row for row in response.json}
        self.assertEqual(contracts[contract.id]['status'], 'active')
        self.assertEqual(
            contracts[contract.id]['applied_at'],
            contract.consented_at.replace(tzinfo=timezone.utc).isoformat(),
        )
        self.assertIsNone(contracts[manual.id]['applied_at'])

    def test_hourly_price_derived_from_times_and_all_snapshots_agree(self):
        r=self.apply(room_id=self.hourly.id,start_time='09:00',end_time='12:00',hours=0)
        self.assertEqual(r.status_code,201)
        self.assertEqual(r.json['price'],30000)
        self.assertEqual(r.json['initial_payment'],30000)
        c=db.session.get(Contract,r.json['id'])
        self.assertEqual(json.loads(c.discount_details)['first_month_rent'],30000)
        self.assertEqual(self.hourly.status,'available')
        self.assertEqual(self.apply(room_id=self.hourly.id,start_time='12:00',end_time='13:00').status_code,201)
        self.assertEqual(self.apply(room_id=self.hourly.id,start_time='12:00',end_time='09:00').status_code,400)

    def test_signature_waiting_is_visible_in_timeline_and_blocks_booking(self):
        self.contract(room_id=self.hourly.id,start_date=date(2026,12,1),end_date=date(2026,12,1),start_time='09:00',end_time='12:00',status='waiting_signature')
        self.assertEqual(len(self.client.get(f'/api/public/rooms/{self.hourly.id}/reservations?date=2026-12-01').json),1)
        self.assertEqual(self.apply(room_id=self.hourly.id,start_time='10:00',end_time='11:00').status_code,409)

    def test_extension_approval_is_idempotent(self):
        c=self.contract()
        req=Request(user_id=self.user.id,contract_id=c.id,type='extension',status='submitted',details=json.dumps({'extension_months':1}))
        db.session.add(req);db.session.commit()
        path=f'/admin/api/requests/{req.id}/status'
        self.assertEqual(self.client.put(path,headers=self.a,json={'status':'done'}).status_code,200)
        end=c.end_date
        self.assertEqual(self.client.put(path,headers=self.a,json={'status':'done','admin_response':'답변 수정'}).status_code,200)
        self.assertEqual(c.end_date,end)

    def test_extension_cannot_overlap_following_contract(self):
        c=self.contract()
        self.contract(start_date=date(2027,2,1),end_date=date(2027,3,31),status='approved')
        req=Request(user_id=self.user.id,contract_id=c.id,type='extension',status='submitted',details=json.dumps({'extension_months':1}))
        db.session.add(req);db.session.commit()
        self.assertEqual(self.client.put(f'/admin/api/requests/{req.id}/status',headers=self.a,json={'status':'done'}).status_code,409)
        self.assertEqual(c.end_date,date(2027,1,31))

    def test_unmapped_create_and_inquiry_context(self):
        r=self.client.post('/admin/api/contracts/unmapped',headers=self.a,json={'room_id':self.room.id,'temp_user_phone':'01099998888','start_date':'2026-12-01','end_date':'2027-01-31'})
        self.assertEqual(r.status_code,201)
        self.assertEqual(self.room.status,'occupied')
        self.client.post('/api/requests',headers=self.u,json={'type':'inquiry','details':{'room_id':self.room.id,'message':'문의'}})
        row=self.client.get('/admin/api/requests',headers=self.a).json[0]
        self.assertEqual(row['room_name'],'101')
        self.assertEqual(row['branch_id'],self.branch.id)

    def test_rent_includes_pending_termination_and_monthly_discount(self):
        c=self.contract(status='terminate_requested',termination_effective_date=date(2026,12,31))
        self.client.post(f'/admin/api/contracts/{c.id}/custom-discounts',headers=self.a,json={'target_month':'2026-12','amount':100000,'reason':'테스트'})
        rows=self.client.get('/admin/api/rent-management-contracts?month=2026-12',headers=self.a).json
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['price'],400000)
        self.assertEqual(self.client.get('/admin/api/rent-management-contracts?month=2027-03',headers=self.a).json,[])

    def test_rent_lists_use_one_query_for_contracts_and_monthly_discounts(self):
        from sqlalchemy import event
        from app.models.custom_discount import CustomDiscount

        contracts = [self.contract() for _ in range(20)]
        discounted_id = contracts[0].id
        db.session.add_all([
            CustomDiscount(contract_id=discounted_id, target_month='2026-12', amount=100000, reason='12월 할인'),
            CustomDiscount(contract_id=discounted_id, target_month='2027-01', amount=300000, reason='1월 할인'),
        ])
        db.session.commit()
        statements = []

        def record_statement(connection, cursor, statement, parameters, context, executemany):
            statements.append(statement)

        event.listen(db.engine, 'before_cursor_execute', record_statement)
        try:
            for endpoint in ('rent-management-contracts', 'monthly-payments'):
                with self.subTest(endpoint=endpoint):
                    db.session.expire_all()
                    statements.clear()
                    response = self.client.get(f'/admin/api/{endpoint}?month=2026-12', headers=self.a)
                    self.assertEqual(response.status_code, 200)
                    rows = response.json if endpoint == 'rent-management-contracts' else response.json['day1']
                    self.assertEqual(len(rows), 20)
                    prices = {row['id']: row['price'] for row in rows}
                    self.assertEqual(prices.pop(discounted_id), 400000)
                    self.assertEqual(set(prices.values()), {500000})
                    rent_queries = [sql for sql in statements if 'FROM contracts' in sql]
                    self.assertEqual(len(rent_queries), 1)
                    self.assertIn('JOIN custom_discounts', rent_queries[0])
                    self.assertLessEqual(len(statements), 2)  # Includes administrator lookup.
        finally:
            event.remove(db.engine, 'before_cursor_execute', record_statement)

    def test_rent_payment_history_records_only_changes_and_preserves_legacy_checks(self):
        contract = self.contract(paid_months=json.dumps(['2026-12']))
        detail_url = f'/admin/api/contracts/{contract.id}'
        detail = self.client.get(detail_url, headers=self.a).json
        self.assertEqual(detail['legacy_paid_months'], ['2026-12'])
        self.assertEqual(detail['rent_payment_history'], [])
        self.assertEqual(self.client.get(detail_url, headers=self.u).status_code, 403)

        other_admin = User(name='두 번째 관리자', role='admin')
        db.session.add(other_admin)
        db.session.commit()
        other_headers = {'Authorization': 'Bearer ' + AuthService.generate_token(other_admin.id)}
        payment_url = detail_url + '/rent-payment'
        self.assertEqual(self.client.post(payment_url, headers=self.a, json={
            'month': '2027-02', 'is_paid': True,
        }).status_code, 400)
        for is_paid, headers, expected in (
            (True, self.a, ['2026-12', '2027-01']),
            (True, other_headers, ['2026-12', '2027-01']),
            (False, other_headers, ['2026-12']),
        ):
            response = self.client.post(payment_url, headers=headers, json={
                'month': '2027-01', 'is_paid': is_paid,
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json['paid_months'], expected)

        self.admin.name = '변경된 관리자 이름'
        db.session.commit()
        detail = self.client.get(detail_url, headers=self.a).json
        self.assertEqual(detail['legacy_paid_months'], ['2026-12'])
        entries = detail['rent_payment_history']
        self.assertEqual(
            [(entry['month'], entry['is_paid'], entry['admin_id'], entry['admin_name']) for entry in entries],
            [('2027-01', False, other_admin.id, '두 번째 관리자'), ('2027-01', True, self.admin.id, '관리자')],
        )
        self.assertTrue(all(datetime.fromisoformat(entry['changed_at']).utcoffset() == timedelta(0) for entry in entries))

    def test_legacy_terminated_contract_is_not_billable(self):
        c = self.contract(status='terminated', end_date=date(2099, 12, 31),
                          paid_months=['2026-12'])
        for month in ('2026-12', '2027-01'):
            rows = self.client.get('/admin/api/rent-management-contracts?month=' + month, headers=self.a)
            self.assertEqual(rows.json, [])
            grouped = self.client.get('/admin/api/monthly-payments?month=' + month, headers=self.a).json
            self.assertFalse(any(grouped.values()))
        with patch.object(sms_service, 'send_sms') as send:
            response = self.client.post('/admin/api/sms/manual', headers=self.a, json={
                'contract_id': c.id, 'type': 'PAYMENT_OVERDUE_STAGE1', 'target_month': '2026-12'})
            self.assertEqual(response.status_code, 400)
            send.assert_not_called()
        response = self.client.post(f'/admin/api/contracts/{c.id}/rent-payment', headers=self.a,
                                    json={'month': '2026-12', 'is_paid': False})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(c.paid_months, ['2026-12'])

    def test_dated_termination_preserves_rent_history(self):
        for end, effective in ((date(2027, 1, 10), None),
                               (date(2099, 12, 31), date(2027, 1, 10))):
            with self.subTest(end=end, effective=effective):
                c = self.contract(status='terminated', end_date=end, termination_effective_date=effective)
                for month in ('2026-12', '2027-01'):
                    rows = self.client.get('/admin/api/rent-management-contracts?month=' + month, headers=self.a).json
                    self.assertIn(c.id, [row['id'] for row in rows])
                    grouped = self.client.get('/admin/api/monthly-payments?month=' + month, headers=self.a).json
                    self.assertIn(c.id, [row['id'] for group in grouped.values() for row in group])
                rows = self.client.get('/admin/api/rent-management-contracts?month=2027-02', headers=self.a).json
                self.assertNotIn(c.id, [row['id'] for row in rows])

    def test_end_month_billed_only_if_due_day_is_on_or_before_end(self):
        # Rent is prepaid: due day after the end date means the last rent was due the month before.
        early = self.contract(start_date=date(2026, 7, 15), end_date=date(2026, 11, 11),
                              payment_day=15, status='terminated', termination_effective_date=date(2026, 11, 11))
        late = self.contract(start_date=date(2026, 7, 1), end_date=date(2026, 11, 11),
                             payment_day=5, status='terminated', termination_effective_date=date(2026, 11, 11))
        def ids(month):
            return [r['id'] for r in self.client.get('/admin/api/rent-management-contracts?month=' + month, headers=self.a).json]
        self.assertNotIn(early.id, ids('2026-11')); self.assertIn(early.id, ids('2026-10'))
        self.assertIn(late.id, ids('2026-11'))
        response = self.client.post(f'/admin/api/contracts/{early.id}/rent-payment', headers=self.a,
                                    json={'month': '2026-11', 'is_paid': True})
        self.assertEqual(response.status_code, 400)

    def test_active_indefinite_contract_remains_billable(self):
        c = self.contract(end_date=date(2099, 12, 31), is_indefinite=True)
        rows = self.client.get('/admin/api/rent-management-contracts?month=2027-02', headers=self.a).json
        self.assertEqual([row['id'] for row in rows], [c.id])

    def test_missing_phone_is_logged_and_retryable(self):
        c = self.contract()
        db.session.add(SmsTemplate(type='TEST', title='테스트', content='안내', is_active=True))
        db.session.commit()
        provider = Mock()
        provider.send.return_value = 'retry-success'
        with patch.dict(self.app.config, {'SMS_ENABLED': True}):
            success, message = sms_service.send_sms(c.id, 'TEST', {'user_phone': '   '})
            self.assertFalse(success)
            self.assertIn('전화번호', message)
            self.assertEqual(SmsLog.query.one().status, 'FAILED')
            self.provider.assert_not_called()
            with patch.object(sms_service, '_get_provider', return_value=(provider, 'TEST')):
                self.assertTrue(sms_service.send_sms(c.id, 'TEST', {'user_phone': self.user.phone})[0])
        self.assertEqual(SmsLog.query.count(), 1)
        self.assertEqual(SmsLog.query.one().status, 'SENT(TEST)')

    def test_history_deletes_return_clear_client_errors(self):
        c=self.contract(status='terminated')
        self.assertEqual(self.client.delete(f'/admin/api/rooms/{self.room.id}',headers=self.a).status_code,400)
        self.assertEqual(self.client.delete(f'/admin/api/users/{self.user.id}',headers=self.a).status_code,409)
        self.assertEqual(self.client.delete(f'/admin/api/branches/{self.branch.id}?force=true',headers=self.a).status_code,409)
        self.assertIsNotNone(db.session.get(Contract,c.id))

    def test_image_names_unique_and_main_reference_repaired(self):
        for _ in range(2):
            self.assertEqual(self.client.post(f'/admin/api/rooms/{self.room.id}/images',headers=self.a,data={'images':(BytesIO(b'fixture'),'same.png')}).status_code,201)
        images=RoomImage.query.all();self.assertNotEqual(images[0].image_url,images[1].image_url)
        self.client.delete(f'/admin/api/rooms/{self.room.id}/images/{images[0].id}',headers=self.a)
        self.assertTrue((Path(self.files.name)/Path(images[1].image_url).name).exists() or (Path(self.files.name)/'rooms'/Path(images[1].image_url).name).exists())
        self.client.post(f'/admin/api/branches/{self.branch.id}/images',headers=self.a,data={'images':(BytesIO(b'fixture'),'main.png')})
        image=BranchImage.query.first()
        self.client.delete(f'/admin/api/branches/{self.branch.id}/images/{image.id}',headers=self.a)
        self.assertIsNone(self.branch.image_url)

    def test_active_contract_cannot_reject_signature(self):
        c=self.contract()
        self.assertEqual(self.client.post(f'/api/contracts/{c.id}/reject',headers=self.u,json={'reason':'테스트'}).status_code,409)
        self.assertEqual(c.status,'active')

    def test_legacy_entries_redirect_and_orphan_extension_rejected(self):
        for path in ('/onboarding/link','/requests/new','/admin/rent-management'):
            r=self.client.get(path,headers=self.a);self.assertEqual(r.status_code,302)
        r=self.client.post('/api/requests',headers=self.u,json={'type':'extension','details':{'months':1}})
        self.assertEqual(r.status_code,400)

    def test_failed_sms_can_retry_without_duplicate_log(self):
        c=self.contract()
        db.session.add(SmsTemplate(type='TEST',title='테스트',content='안내',is_active=True));db.session.commit()
        provider=Mock();provider.send.side_effect=[RuntimeError('isolated failure'),'success-id']
        with patch.dict(self.app.config,{'SMS_ENABLED':True}),patch.object(sms_service,'_get_provider',return_value=(provider,'TEST')):
            results=[sms_service.send_sms(c.id,'TEST',{'user_phone':self.user.phone}) for _ in range(3)]
        self.assertFalse(results[0][0]);self.assertTrue(results[1][0]);self.assertTrue(results[2][0])
        self.assertEqual(provider.send.call_count,2);self.assertEqual(SmsLog.query.count(),1)

    def test_manual_rent_sms_uses_selected_month(self):
        c=self.contract()
        with patch.object(sms_service,'send_sms',return_value=(True,'isolated mock')) as send:
            r=self.client.post('/admin/api/sms/manual',headers=self.a,json={'contract_id':c.id,'type':'PAYMENT_OVERDUE_STAGE1','target_month':'2026-12'})
            self.assertEqual(r.status_code,200)
            self.assertEqual(send.call_args.kwargs['context']['month_key'],'2026-12')
            self.assertEqual(send.call_args.kwargs['context']['due_date'],'2026-12-01')
            self.assertEqual(self.client.post('/admin/api/sms/manual',headers=self.a,json={'contract_id':c.id,'type':'PAYMENT_OVERDUE_STAGE1','target_month':'2027-03'}).status_code,400)
            self.assertEqual(send.call_count,1)

    def test_expiry_preserves_following_reservation(self):
        from app.tasks import terminate_expired_contracts
        today=datetime.now(timezone(timedelta(hours=9))).date()
        self.contract(start_date=today-timedelta(days=60),end_date=today-timedelta(days=1))
        self.contract(start_date=today+timedelta(days=10),end_date=today+timedelta(days=70),status='waiting_signature')
        self.room.status='occupied';db.session.commit()
        terminate_expired_contracts(self.app)
        self.assertEqual(self.room.status,'reserved')


class MigrationIsolationTest(unittest.TestCase):
    def test_legacy_upgrade_keeps_data_and_adds_current_schema(self):
        from flask_migrate import upgrade
        from sqlalchemy import inspect, text
        app=create_app('testing')
        with app.app_context():
            self.assertEqual(db.engine.url.get_backend_name(),'sqlite')
            directory=str(Path(__file__).resolve().parents[1]/'migrations')
            upgrade(directory=directory,revision='7626f8865d63')
            db.session.execute(text("INSERT INTO users (id,name) VALUES (1,'legacy')"))
            db.session.execute(text("INSERT INTO branches (id,name) VALUES (1,'legacy')"))
            db.session.execute(text("INSERT INTO rooms (id,branch_id,name) VALUES (1,1,'101')"))
            db.session.execute(text("INSERT INTO contracts (id,user_id,room_id,start_date,end_date,total_price) VALUES (1,1,1,'2026-12-01','2027-01-31',500000)"))
            db.session.commit()
            upgrade(directory=directory)
            self.assertEqual(db.session.execute(text('SELECT price,total_price FROM contracts WHERE id=1')).one(),(500000,500000))
            self.assertTrue(set(db.metadata.tables).issubset(inspect(db.engine).get_table_names()))
            self.assertTrue(inspect(db.engine).get_columns('contracts')[1]['nullable'])
            db.session.remove(); db.drop_all()
