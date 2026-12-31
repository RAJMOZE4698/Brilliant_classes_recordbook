import sqlite3,types as pytypes,os,io,re,csv,uuid,secrets,zipfile,datetime as dt
from functools import wraps
import psycopg2,psycopg2.extras,requests
from flask import *
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash as hp, check_password_hash as cp
BASE=os.path.dirname(os.path.abspath(__file__)); load_dotenv(os.path.join(BASE,'.env'))
env=os.getenv
app=Flask(__name__)
app.config.update(SECRET_KEY=env('SECRET_KEY') or secrets.token_hex(32),MAX_CONTENT_LENGTH=3*1024*1024,
 SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=env('HTTPS')=='1')
LOCAL=not env('DATABASE_URL')   # no cloud settings: keep everything on this computer
DATA=env('DATA_DIR') or os.path.join(BASE,'data')
BAD=(psycopg2.DataError,psycopg2.IntegrityError,sqlite3.IntegrityError)
sqlite3.register_adapter(dt.date,str)
app.jinja_env.finalize=lambda v:f'{v:.2f}' if isinstance(v,float) else v
def db():
    if 'db' not in g and LOCAL:
        os.makedirs(os.path.join(DATA,'photos'),exist_ok=True)
        g.db=sqlite3.connect(os.path.join(DATA,'school.db'),timeout=15)
        g.db.row_factory=lambda c,r:{d[0]:v for d,v in zip(c.description,r)}
        g.db.execute('pragma foreign_keys=on')
    if 'db' not in g:
        g.db=psycopg2.connect(env('DATABASE_URL'),cursor_factory=psycopg2.extras.RealDictCursor)
    return g.db
@app.teardown_appcontext
def close(e):
    c=g.pop('db',None)
    if c:
        c.rollback() if e else c.commit(); c.close()
def q(sql,*a):
    if LOCAL:
        sql=sql.replace("%s::date+interval '1 month'","date(%s,'+1 month')").replace('%s','?').replace(' ilike ',' like ').replace(' for update','').replace('greatest(','max(')
    c=db().cursor(); c.execute(sql,a if LOCAL else a or None)
    return c.fetchall() if c.description else []
def one(sql,*a):
    r=q(sql,*a); return r[0] if r else None
def cfg(): return {r['key']:r['value'] for r in q('select * from settings')}
def classes(): return {l.split(':')[0].strip():[s.strip() for s in l.partition(':')[2].split(',') if s.strip()] for l in cfg()['classes'].splitlines() if l.strip()}
def types(): return [x.strip() for x in cfg()['coaching'].split(',') if x.strip()]
def today(): return (dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=5,minutes=30)).date()
def grade(p): return next(g_ for m,g_ in ((90,'A+'),(75,'A'),(60,'B'),(45,'C'),(35,'D'),(0,'F')) if p>=m)
def storage(method,path,**kw):
    if not env('SUPABASE_URL'):
        f=os.path.join(DATA,'photos',os.path.basename(path))
        if method=='POST':
            with open(f,'wb') as o: o.write(kw['data'])
        elif method=='DELETE' and os.path.exists(f): os.remove(f)
        data=b''
        if method=='GET' and os.path.exists(f):
            with open(f,'rb') as i: data=i.read()
        return pytypes.SimpleNamespace(ok=method!='GET' or bool(data),content=data,headers={'Content-Type':'image/png' if f.endswith('png') else 'image/jpeg'})
    key=env('SUPABASE_SERVICE_KEY'); h={'apikey':key,'Authorization':'Bearer '+key,**kw.pop('headers',{})}
    return requests.request(method,env('SUPABASE_URL').rstrip('/')+'/storage/v1/'+path,headers=h,timeout=20,**kw)
def init():
    with app.app_context():
        sql=open(os.path.join(BASE,'schema.sql'),encoding='utf-8').read()
        if LOCAL:
            sql='\n'.join(l for l in sql.splitlines() if not l.startswith(('create sequence','alter table')))
            sql=sql.replace('serial primary key','integer primary key autoincrement').replace("code text unique not null default 'SBC-'||lpad(nextval('student_seq')::text,4,'0')","code text unique").replace("E'","'").replace('\\n','\n')
            db().executescript(sql+"\ncreate trigger if not exists student_code after insert on students begin update students set code=printf('SBC-%04d',new.id) where id=new.id; end;")
        else: db().cursor().execute(sql)
        if not LOCAL and not one('select 1 from admins'):
            pw=env('ADMIN_PASSWORD','')
            if len(pw)<8: raise SystemExit('Set ADMIN_PASSWORD (8+ characters) in .env')
            q('insert into admins(username,password_hash) values(%s,%s)',env('ADMIN_USERNAME','admin'),hp(pw))
    if env('SUPABASE_URL'):
        r=storage('POST','bucket',json={'id':'photos','name':'photos','public':False})
        if r.status_code>=300 and 'exist' not in r.text.lower(): print('Photo bucket problem:',r.text)
@app.before_request
def guard():
    if request.endpoint in ('static','sw'): return
    session.setdefault('csrf',secrets.token_hex(16))
    if request.method=='POST' and request.form.get('csrf')!=session['csrf']: abort(400)
    if request.endpoint!='login' and not session.get('uid'): return redirect('/login')
@app.context_processor
def ctx(): return dict(inst=cfg(),today=today(),grade=grade)
def back(msg,url=None):
    flash(msg); return redirect(url or request.full_path)
@app.route('/sw.js')
def sw(): return app.send_static_file('sw.js')
@app.route('/login',methods=['GET','POST'])
def login():
    first=not one('select 1 from admins')
    if first and request.remote_addr!='127.0.0.1': abort(403)
    if first and request.method=='POST':
        name,pw=request.form['username'].strip(),request.form['password']
        if not name or len(pw)<8: flash('Enter a username and a password of 8+ characters')
        else:
            q('insert into admins(username,password_hash) values(%s,%s)',name,hp(pw)); flash('Account created. Please log in.'); return redirect('/login')
    elif request.method=='POST':
        u=one('select * from admins where username=%s',request.form['username'])
        if u and cp(u['password_hash'],request.form['password']):
            session.clear(); session['uid']=u['id']; return redirect('/')
        flash('Wrong username or password')
    return render_template('login.html',first=first)
@app.post('/logout')
def logout(): session.clear(); return redirect('/login')
@app.route('/')
def home():
    t=today()
    s=one("""select count(*) total,
     (select count(*) from attendance where day=%s and status='Present') present,
     (select count(*) from attendance where day=%s) marked,
     (select coalesce(sum(amount),0) from payments) paid,
     (select coalesce(sum(greatest(x.fee_total-coalesce((select sum(amount) from payments p where p.student_id=x.id),0),0)),0) from students x) pending
     from students""",t,t)
    return render_template('dash.html',s=s,
     types=q('select coaching k,count(*) n from students group by 1'),
     cls=q('select class k,count(*) n from students group by 1 order by length(class),class'),
     recent=q('select * from students order by admitted desc,id desc limit 6'),
     exams=q('select * from exams where day>=%s order by day limit 6',t))
@app.route('/students')
def students():
    a=request.args; where=['true']; p=[]
    if a.get('q'): where.append('(name ilike %s or code ilike %s or class ilike %s or mobile like %s)'); p+=['%'+a['q']+'%']*4
    for k in ('class','coaching'):
        if a.get(k): where.append(k+'=%s'); p.append(a[k])
    if a.get('recent'): where.append('admitted>=%s'); p.append(today()-dt.timedelta(days=30))
    rows=q('select * from students where '+' and '.join(where)+' order by '+('admitted desc' if a.get('recent') else 'name'),*p)
    return render_template('students.html',rows=rows,classes=classes(),types=types())
@app.route('/students/new',methods=['GET','POST'])
@app.route('/students/<int:i>/edit',methods=['GET','POST'])
def form(i=None):
    s=one('select * from students where id=%s',i) if i else {}
    if s is None: abort(404)
    if request.method=='POST':
        f=request.form; cols='name address mobile parent_mobile occupation class school coaching last_result dob admitted fee_total'.split()
        d={k:f.get(k,'').strip() for k in cols}; err=None
        if any(not d[k] for k in cols if k not in('occupation','last_result')): err='Fill all required fields'
        elif not all(re.fullmatch(r'[6-9]\d{9}',d[k]) for k in('mobile','parent_mobile')): err='Enter valid 10-digit mobile numbers'
        elif d['class'] not in classes() and d['class']!=s.get('class'): err='Invalid class'
        photo=request.files.get('photo')
        if not err:
            try: dt.date.fromisoformat(d['dob']); dt.date.fromisoformat(d['admitted']); float(d['fee_total'])
            except ValueError: err='Check dates and fee amount'
        if not err and photo and photo.filename:
            data=photo.read()
            kind='jpeg' if data[:3]==b'\xff\xd8\xff' else 'png' if data[:4]==b'\x89PNG' else None
            if not kind: err='Photo must be JPG or PNG'
            else:
                name=f'{uuid.uuid4().hex}.{kind}'
                r=storage('POST','object/photos/'+name,data=data,headers={'Content-Type':'image/'+kind})
                if r.ok: d['photo']=name
                else: err='Photo upload failed: check Supabase URL and service key'
        if not err:
            try:
                vals=list(d.values())
                if i: q('update students set '+','.join(k+'=%s' for k in d)+' where id=%s',*vals,i)
                else: i=one(f"insert into students({','.join(d)}) values({','.join(['%s']*len(d))}) returning id",*vals)['id']
                if d.get('photo') and s.get('photo'): storage('DELETE','object/photos/'+s['photo'])
                return back('Student saved',f'/students/{i}')
            except (psycopg2.DataError,): db().rollback(); err='Check dates and fee amount'
            except (psycopg2.IntegrityError,sqlite3.IntegrityError): db().rollback(); err='Fee cannot be negative'
        flash(err); s={**s,**d,'photo':s.get('photo')}
    return render_template('form.html',s=s,classes=classes(),types=types())
def student(i): return one('select * from students where id=%s',i) or abort(404)
def paid(i): return one('select coalesce(sum(amount),0) n from payments where student_id=%s',i)['n']
def results(i): return q('select e.id,e.name,e.day,sum(score) score,sum(total) total from marks m join exams e on e.id=m.exam_id where student_id=%s group by e.id order by e.day desc',i)
@app.route('/students/<int:i>')
def profile(i):
    return render_template('profile.html',s=student(i),paid=paid(i),results=results(i),
     payments=q('select * from payments where student_id=%s order by paid_on desc,id desc',i),
     att=q('select * from attendance where student_id=%s order by day desc',i))
@app.post('/students/<int:i>/delete')
def delete(i):
    s=student(i); q('delete from students where id=%s',i)
    if s['photo']: storage('DELETE','object/photos/'+s['photo'])
    return back('Student deleted','/students')
@app.route('/photo/<int:i>')
def photo(i):
    n=student(i)['photo'] or abort(404); r=storage('GET','object/authenticated/photos/'+n)
    if not r.ok: abort(404)
    return Response(r.content,mimetype=r.headers.get('Content-Type'),headers={'Cache-Control':'private,no-store'})
@app.route('/attendance',methods=['GET','POST'])
def attendance():
    cl=request.args.get('class',''); day=request.args.get('day') or str(today())
    month=request.args.get('month') or str(today())[:7]
    try: dt.date.fromisoformat(day); first=dt.date.fromisoformat(month+'-01')
    except ValueError: abort(400)
    if request.method=='POST':
        for s in q('select id from students where class=%s',cl):
            v=request.form.get(f"s{s['id']}")
            if v in('Present','Absent','Leave'):
                q('insert into attendance values(%s,%s,%s) on conflict(student_id,day) do update set status=excluded.status',s['id'],day,v)
        return back('Attendance saved')
    rows=q('select s.*,a.status from students s left join attendance a on a.student_id=s.id and a.day=%s where class=%s order by name',day,cl)
    rep=q("""select s.id,s.name,count(*) filter(where status='Present') p,count(*) filter(where status='Absent') a,
     count(*) filter(where status='Leave') l from students s join attendance t on t.student_id=s.id
     where class=%s and day>=%s and day<%s::date+interval '1 month' group by s.id order by name""",cl,first,first)
    return render_template('attendance.html',rows=rows,rep=rep,cl=cl,day=day,month=month,classes=classes())
@app.route('/fees',methods=['GET','POST'])
def fees():
    if request.method=='POST':
        f=request.form
        try: amt=round(float(f['amount']),2); sid=int(f['student']); d=dt.date.fromisoformat(f['paid_on'])
        except ValueError: return back('Check the payment details')
        s=one('select fee_total from students where id=%s for update',sid) or abort(404)
        due=float(s['fee_total']-paid(sid))
        if not 0<amt<=due: return back(f'Amount must be between 1 and the balance {due:.2f}')
        pid=one('insert into payments(student_id,amount,paid_on,method) values(%s,%s,%s,%s) returning id',sid,amt,d,f['method'])['id']
        return redirect(f'/receipt/{pid}')
    rows=q('select s.*,coalesce(sum(p.amount),0) paid from students s left join payments p on p.student_id=s.id group by s.id order by name')
    hist=q('select p.*,s.name from payments p join students s on s.id=student_id order by p.id desc limit 100')
    return render_template('fees.html',rows=rows,hist=hist)
@app.route('/receipt/<int:i>')
def receipt(i):
    p=one('select * from payments where id=%s',i) or abort(404); s=student(p['student_id'])
    upto=one('select sum(amount) n from payments where student_id=%s and id<=%s',s['id'],i)['n']
    return render_template('receipt.html',p=p,s=s,upto=upto)
@app.route('/exams',methods=['GET','POST'])
def exams():
    if request.method=='POST':
        f=request.form
        if not f['name'].strip() or not f['day']: return back('Enter exam name and date')
        q('insert into exams(name,class,day) values(%s,%s,%s)',f['name'].strip(),f['class'],f['day']); return back('Exam added')
    return render_template('exams.html',rows=q('select * from exams order by day desc'),classes=classes())
@app.route('/exams/<int:e>',methods=['GET','POST'])
def marks(e):
    ex=one('select * from exams where id=%s',e) or abort(404); subs=classes().get(ex['class'],[])
    sid=request.args.get('student',type=int)
    if sid and student(sid)['class']!=ex['class']: abort(400)
    if request.method=='POST' and sid:
        try:
            for n,sub in enumerate(subs):
                sc,tot=request.form.get(f'score{n}'),request.form.get(f'total{n}')
                q('delete from marks where exam_id=%s and student_id=%s and subject=%s',e,sid,sub)
                if sc and tot: q('insert into marks values(%s,%s,%s,%s,%s)',e,sid,sub,sc,tot)
        except BAD:
            db().rollback(); return back('Marks must be between 0 and the total')
        return back('Marks saved')
    old={r['subject']:r for r in q('select * from marks where exam_id=%s and student_id=%s',e,sid)}
    return render_template('marks.html',ex=ex,subs=subs,sid=sid,old=old,rows=q('select * from students where class=%s order by name',ex['class']))
@app.route('/marksheet/<int:e>/<int:i>')
def marksheet(e,i):
    rows=q('select * from marks where exam_id=%s and student_id=%s order by subject',e,i) or abort(404)
    return render_template('marksheet.html',rows=rows,s=student(i),ex=one('select * from exams where id=%s',e))
@app.route('/settings',methods=['GET','POST'])
def settings():
    if request.method=='POST':
        f=request.form
        if 'new' in f:
            u=one('select * from admins where id=%s',session['uid'])
            if not cp(u['password_hash'],f['old']) or len(f['new'])<8: return back('Wrong current password, or new one is under 8 characters')
            q('update admins set password_hash=%s where id=%s',hp(f['new']),u['id']); return back('Password changed')
        for k in('name','head','contact','coaching','classes'):
            if f.get(k,'').strip(): q('update settings set value=%s where key=%s',f[k].strip().replace('\r',''),k)
        return back('Settings saved')
    return render_template('settings.html')
@app.route('/export')
def export():
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for t in('students','attendance','payments','exams','marks','settings'):
            rows=q('select * from '+t); o=io.StringIO()
            if rows:
                w=csv.DictWriter(o,rows[0].keys()); w.writeheader()
                # stop spreadsheet programs running typed text as a formula
                w.writerows({k:("'"+v if isinstance(v,str) and v[:1] in '=+-@' else v) for k,v in r.items()} for r in rows)
            z.writestr(t+'.csv','\ufeff'+o.getvalue())
    b.seek(0); return send_file(b,as_attachment=True,download_name=f'backup-{today()}.zip')
if __name__=='__main__':
    init()
    from waitress import serve
    print('Open http://localhost:5000'); serve(app,host=env('HOST','0.0.0.0'),port=int(env('PORT',5000)))
