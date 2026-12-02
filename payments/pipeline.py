"""Java fixture -> independently verified SQLite facts -> canonical synthetic dashboard."""
from collections import defaultdict, Counter
from pathlib import Path
import csv, json, sqlite3, subprocess, tempfile

ROOT=Path(__file__).resolve().parents[1]
MONEY=('requested','captured','refunded','disputed','settled')
SCHEMA='''
PRAGMA foreign_keys=ON;
CREATE TABLE payment(id TEXT PRIMARY KEY, merchant TEXT NOT NULL, channel TEXT NOT NULL, day TEXT NOT NULL, requested INTEGER NOT NULL CHECK(requested>0), captured INTEGER NOT NULL, refunded INTEGER NOT NULL, disputed INTEGER NOT NULL, settled INTEGER NOT NULL, state TEXT NOT NULL);
CREATE TABLE event(id TEXT PRIMARY KEY,payment_id TEXT NOT NULL REFERENCES payment(id),type TEXT NOT NULL,cents INTEGER NOT NULL CHECK(cents>=0),sequence INTEGER UNIQUE NOT NULL);
CREATE TABLE settlement(reference TEXT PRIMARY KEY,payment_id TEXT NOT NULL,amount_cents INTEGER NOT NULL CHECK(amount_cents>=0));
CREATE TABLE journal(event_id TEXT NOT NULL REFERENCES event(id),account TEXT NOT NULL,debit INTEGER NOT NULL,credit INTEGER NOT NULL,CHECK(debit>=0 AND credit>=0),PRIMARY KEY(event_id,account));
CREATE VIEW fact_payment AS SELECT *,captured-refunded-disputed AS net, captured-refunded-disputed-settled AS outstanding FROM payment;
CREATE VIEW settlement_totals AS SELECT payment_id,COUNT(*) AS records,SUM(amount_cents) AS actual FROM settlement GROUP BY payment_id;
CREATE VIEW daily AS SELECT day,merchant,channel,COUNT(*) attempts,SUM(state<>'DECLINED') approved,SUM(captured>0) captures,SUM(refunded>0) refunds,SUM(disputed>0) chargebacks,SUM(requested) requested,SUM(captured) captured,SUM(refunded) refunded,SUM(disputed) disputed,SUM(settled) settled,SUM(net) net,SUM(outstanding) outstanding FROM fact_payment GROUP BY day,merchant,channel;
'''

def generate(directory):
    directory=Path(directory);classes=directory/'classes';classes.mkdir(parents=True,exist_ok=True)
    subprocess.run(['javac','--release','17','-d',str(classes),*[str(p) for p in sorted((ROOT/'engine/src').glob('*.java'))]],check=True)
    subprocess.run(['java','-cp',str(classes),'Generate',str(directory)],check=True)

def rows(path):
    with path.open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))

def replay(payment,events):
    state='CREATED'; captured=refunded=disputed=settled=0
    for e in events:
        t=e['type'];v=int(e['cents']); net=captured-refunded-disputed
        valid=False
        if t in ('AUTHORIZE','DECLINE'):
            valid=state=='CREATED' and v==payment['requested'];state='AUTHORIZED' if t=='AUTHORIZE' else 'DECLINED'
        elif t=='CAPTURE':
            valid=state=='AUTHORIZED' and 0<v<=payment['requested'];captured=v;state='CAPTURED'
        elif t=='VOID':valid=state=='AUTHORIZED' and v==0;state='VOIDED'
        elif t=='REFUND':valid=state=='CAPTURED' and 0<v<=net;refunded+=v
        elif t=='CHARGEBACK':valid=state=='CAPTURED' and 0<v<=net;disputed+=v
        elif t=='SETTLE':valid=state=='CAPTURED' and v==net and v>=0;settled=v;state='SETTLED'
        if not valid:raise ValueError('Illegal event transition or amount')
    if not events or state=='CREATED':raise ValueError('Missing authorization outcome')
    return {'state':state,'captured':captured,'refunded':refunded,'disputed':disputed,'settled':settled}

def reconcile(payment,record_count,actual):
    if payment is None:return 'ORPHAN'
    if payment['state']!='SETTLED':return 'UNEXPECTED' if record_count else 'NOT_DUE'
    if not record_count:return 'MISSING'
    if record_count>1:return 'DUPLICATE'
    return 'MATCHED' if actual==payment['settled'] else 'AMOUNT_MISMATCH'

def build(directory):
    directory=Path(directory);con=sqlite3.connect(':memory:');con.row_factory=sqlite3.Row
    try:
        con.executescript(SCHEMA)
        ps=rows(directory/'payments.csv');es=rows(directory/'events.csv');ss=rows(directory/'settlements.csv')
        for p in ps:
            for k in MONEY:p[k]=int(p[k])
        if [int(e['sequence']) for e in es]!=list(range(1,len(es)+1)):raise ValueError('Event sequence not contiguous')
        grouped=defaultdict(list)
        for e in es:grouped[e['payment_id']].append(e)
        for p in ps:
            if any(p[k]!=v for k,v in replay(p,grouped[p['id']]).items()):raise ValueError('Event replay disagrees with engine')
        with con:
            con.executemany('INSERT INTO payment VALUES (:id,:merchant,:channel,:day,:requested,:captured,:refunded,:disputed,:settled,:state)',ps)
            con.executemany('INSERT INTO event VALUES (:id,:payment_id,:type,:cents,:sequence)',es)
            con.executemany('INSERT INTO settlement VALUES (:reference,:payment_id,:amount_cents)',ss)
            # Teaching ledger: captures create clearing asset and merchant liability;
            # refunds/chargebacks and expected settlements reverse those balances.
            for e in es:
                if e['type'] not in ('CAPTURE','REFUND','CHARGEBACK','SETTLE'):continue
                value=int(e['cents']);capture=e['type']=='CAPTURE'
                con.executemany('INSERT INTO journal VALUES (?,?,?,?)',[(e['id'],'Clearing asset',value if capture else 0,0 if capture else value),(e['id'],'Merchant payable',0 if capture else value,value if capture else 0)])
        payments=[dict(r) for r in con.execute('SELECT * FROM fact_payment ORDER BY id')]
        baseline=dict(con.execute('SELECT COUNT(*) attempts,SUM(state<>\'DECLINED\') approved,SUM(captured>0) captures,SUM(refunded>0) refunds,SUM(disputed>0) chargebacks,SUM(requested) requested,SUM(captured) captured,SUM(refunded) refunded,SUM(disputed) disputed,SUM(settled) settled,SUM(net) net,SUM(outstanding) outstanding FROM fact_payment').fetchone())
        daily=[dict(r) for r in con.execute('SELECT * FROM daily ORDER BY day,merchant,channel')]
        actuals={r['payment_id']:(r['records'],r['actual']) for r in con.execute('SELECT * FROM settlement_totals')}
        reconciliation=[]
        for p in payments:
            n,actual=actuals.pop(p['id'],(0,0));p['control']=reconcile(p,n,actual)
            if p['control']!='NOT_DUE':reconciliation.append({'id':p['id'],'merchant':p['merchant'],'day':p['day'],'expected':p['settled'],'actual':actual,'records':n,'control':p['control']})
        for pid,(n,actual) in sorted(actuals.items()):reconciliation.append({'id':pid,'merchant':'Unassigned','day':None,'expected':0,'actual':actual,'records':n,'control':'ORPHAN'})
        ledger=[dict(r) for r in con.execute('SELECT account,SUM(debit) debit,SUM(credit) credit FROM journal GROUP BY account ORDER BY account')]
        if con.execute('SELECT COUNT(*) FROM (SELECT event_id FROM journal GROUP BY event_id HAVING SUM(debit)<>SUM(credit))').fetchone()[0]:raise ValueError('Journal not balanced')
        baseline['events']=len(es);baseline['statement_records']=len(ss);baseline['statement_total']=sum(int(s['amount_cents']) for s in ss)
        baseline['exceptions']=sum(r['control']!='MATCHED' for r in reconciliation)
        result={'meta':{'mode':'synthetic demo','currency':'EUR','period':['2026-01-01','2026-03-31'],'seed':42,'ledger':'expected settlement journal, not actual bank postings'},'baseline':baseline,'daily':daily,'payments':payments,'reconciliation':reconciliation,'ledger':ledger,'event_counts':dict(sorted(Counter(e['type'] for e in es).items()))}
        validate(result);return result
    finally:con.close()

def validate(d):
    p=d['payments']; b=d['baseline']; rr=d['reconciliation']; daily=d['daily']; ledger=d['ledger']
    def ensure(ok,msg):
        if not ok:raise ValueError(msg)
    ensure(len(p)==b['attempts'] and len({r['id'] for r in p})==len(p),'Payment grain')
    ensure(all(0<=r['refunded']+r['disputed']<=r['captured']<=r['requested'] and 0<=r['settled']<=r['net'] and r['net']==r['captured']-r['refunded']-r['disputed'] and r['outstanding']==r['net']-r['settled'] for r in p),'Payment amount conservation')
    keys=(*MONEY,'net','outstanding')
    ensure(all(sum(r[k] for r in p)==b[k]==sum(r[k] for r in daily) for k in keys),'Monetary reconciliation')
    flags={'attempts':len(p),'approved':sum(r['state']!='DECLINED' for r in p),'captures':sum(r['captured']>0 for r in p),'refunds':sum(r['refunded']>0 for r in p),'chargebacks':sum(r['disputed']>0 for r in p)}
    ensure(all(v==b[k]==sum(r[k] for r in daily) for k,v in flags.items()),'Volume reconciliation')
    ensure(len({(r['day'],r['merchant'],r['channel']) for r in daily})==len(daily),'Daily grain')
    ensure(sum(r['actual'] for r in rr)==b['statement_total'] and sum(r['records'] for r in rr)==b['statement_records'] and sum(r['expected'] for r in rr)==b['settled'],'Settlement totals')
    ensure(len({r['id'] for r in rr})==len(rr) and sum(r['control']!='MATCHED' for r in rr)==b['exceptions'],'Exception grain')
    ensure(sum(r['debit'] for r in ledger)==sum(r['credit'] for r in ledger) and len(ledger)==2,'Ledger balanced')
    balances={r['account']:r['debit']-r['credit'] for r in ledger}
    ensure(balances=={'Clearing asset':b['outstanding'],'Merchant payable':-b['outstanding']},'Ledger ending balances')
    ensure(sum(d['event_counts'].values())==b['events'] and d['meta']['mode']=='synthetic demo','Event count and fixture type')
    return True

def canonical():
    with tempfile.TemporaryDirectory() as t:
        generate(t);return build(t)

def render(data,output):
    if data!=canonical():raise ValueError('Public export requires canonical synthetic data')
    validate(data);output=Path(output);output.mkdir(parents=True,exist_ok=True)
    payload=json.dumps(data,ensure_ascii=True,sort_keys=True,separators=(',',':'))
    (output/'snapshot.json').write_text(payload+'\n',encoding='utf-8')
    (output/'index.html').write_text((ROOT/'web/index.html').read_text().replace('/*__DATA__*/',payload.replace('<','\\u003c')),encoding='utf-8')
    for key in ('daily','reconciliation'):
        with (output/f'{key}.csv').open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=list(data[key][0]),lineterminator='\n');w.writeheader();w.writerows(data[key])

def main():
    d=canonical();render(d,ROOT/'docs');print(json.dumps(d['baseline'],indent=2))
if __name__=='__main__':main()
