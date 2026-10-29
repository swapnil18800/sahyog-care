"""Real DB/API scheduling checks; temporary operational edits are restored."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
import uuid
from api.app.db import transaction

def check_scheduling(client,headers,passed):
    response=client.get('/directory');assert response.status_code==200
    directory=response.json();now=datetime.fromisoformat(directory['server_now'])
    assert abs((datetime.now(timezone.utc)-now).total_seconds())<20
    slots=[s for d in directory['items'] for s in d['slots']]
    assert slots and all(datetime.fromisoformat(s['starts_at'])>now+timedelta(minutes=14) for s in slots)
    assert all(d['slots'] for d in directory['items'])
    with transaction() as db:
        assert db.execute('select count(*) as n from care.clinical_cases').fetchone()['n']==4
        assert db.execute('select count(*) as n from care.pharmacy_catalog').fetchone()['n']==4
        assert db.execute('select count(*) as n from care.medical_records').fetchone()['n']==28
        assert db.execute("select count(*) as n from care.medical_records where source_version='mvp1.v1.3'").fetchone()['n']==24
        assert not db.execute("select has_function_privilege('anon','care.refresh_slots()','EXECUTE') as allowed").fetchone()['allowed']
        original=db.execute("select display_name from care.doctors where id='doctor-008'").fetchone()['display_name']
        db.execute("update care.doctors set display_name='Dr Sameer Kapoor' where id='doctor-008'")
    try:assert next(d for d in client.get('/directory').json()['items'] if d['id']=='doctor-008')['display_name']=='Dr Sameer Kapoor'
    finally:
        with transaction() as db:db.execute("update care.doctors set display_name=%s where id='doctor-008'",(original,))
    doctor_slot=next(s for s in slots if s['doctor_id']=='doctor-008')
    body={'patient_id':'patient-001','slot_id':doctor_slot['id'],'idempotency_key':str(uuid.uuid4())}
    with transaction() as db:
        schedules=db.execute("select id,active from care.doctor_schedules where doctor_id='doctor-008'").fetchall()
        db.execute("update care.doctor_schedules set active=false where doctor_id='doctor-008'")
    try:
        assert client.post('/bookings',headers=headers,json=body).status_code==409
        assert not next(d for d in client.get('/directory').json()['items'] if d['id']=='doctor-008')['slots']
        assert client.post('/bookings',headers=headers,json=body).status_code==409
    finally:
        with transaction() as db:
            for schedule in schedules:db.execute('update care.doctor_schedules set active=%s where id=%s',(schedule['active'],schedule['id']))
            db.execute('select care.refresh_slots()')
    assert next(d for d in client.get('/directory').json()['items'] if d['id']=='doctor-008')['slots']
    # Manual blocks survive automatic refresh and cannot be booked.
    with transaction() as db:db.execute("update care.slots set status='blocked',block_reason='operator_test' where id=%s",(doctor_slot['id'],))
    try:
        assert doctor_slot['id'] not in {s['id'] for d in client.get('/directory').json()['items'] for s in d['slots']}
        assert client.post('/bookings',headers=headers,json=body).status_code==409
    finally:
        with transaction() as db:db.execute("update care.slots set status='available',block_reason=null where id=%s",(doctor_slot['id'],))
    expired='slot-clock-check-'+uuid.uuid4().hex
    with transaction() as db:db.execute("insert into care.slots(id,doctor_id,clinic_id,starts_at,ends_at) values(%s,'doctor-001','clinic-001',clock_timestamp()-interval '2 hours',clock_timestamp()-interval '1 hour')",(expired,))
    try:assert client.post('/bookings',headers=headers,json={**body,'slot_id':expired}).status_code==409
    finally:
        with transaction() as db:db.execute('delete from care.slots where id=%s',(expired,))
    # Two distinct retry keys race for one currently available row: exactly one claim.
    latest=client.get('/directory').json();chosen=next(s for d in latest['items'] if d['id']=='doctor-008' for s in d['slots'])
    def claim(_):return client.post('/bookings',headers=headers,json={**body,'slot_id':chosen['id'],'idempotency_key':str(uuid.uuid4())})
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(claim,range(2)))
    assert sorted(r.status_code for r in results)==[200,409]
    assert chosen['id'] not in {s['id'] for d in client.get('/directory').json()['items'] for s in d['slots']}
    overlap='slot-overlap-check-'+uuid.uuid4().hex
    with transaction() as db:db.execute("insert into care.slots(id,doctor_id,clinic_id,starts_at,ends_at) values(%s,%s,%s,%s,%s)",(overlap,chosen['doctor_id'],chosen['clinic_id'],datetime.fromisoformat(chosen['starts_at'])+timedelta(minutes=5),datetime.fromisoformat(chosen['ends_at'])+timedelta(minutes=5)))
    try:
        assert client.post('/bookings',headers=headers,json={**body,'slot_id':overlap,'idempotency_key':str(uuid.uuid4())}).status_code==409
        assert overlap not in {s['id'] for d in client.get('/directory').json()['items'] for s in d['slots']}
    finally:
        with transaction() as db:db.execute('delete from care.slots where id=%s',(overlap,))
    case_doc=client.get('/documents/document-201/pages',headers=headers);assert case_doc.status_code==200
    answer=client.post('/questions',headers=headers,json={'document_id':'document-201','question':'What is the encounter status?'}).json()
    citation=answer['citations'][0]
    assert case_doc.json()['items'][0]['text'][citation['start']:citation['end']]==answer['answer']==citation['quote']
    passed('live DB clock, future slots, relational directory edits, schedule changes/restoration and persistent manual blocks')
    passed('expired-slot rejection, concurrent unique slot claim, overlapping-time denial and booked-slot disappearance from the directory')
    passed('exactly four clinical cases, four pharmacy entries and 28 patient records; new history citation resolves')
