create sequence if not exists student_seq;
create table if not exists admins(id serial primary key, username text unique not null, password_hash text not null);
create table if not exists settings(key text primary key, value text not null);
create table if not exists students(id serial primary key,
 code text unique not null default 'SBC-'||lpad(nextval('student_seq')::text,4,'0'),
 name text not null, address text not null, mobile text not null, parent_mobile text not null,
 occupation text, class text not null, school text not null, coaching text not null,
 last_result text, dob date not null, admitted date not null, photo text,
 fee_total numeric(10,2) not null default 0 check(fee_total>=0));
create table if not exists attendance(student_id int references students on delete cascade, day date,
 status text not null check(status in('Present','Absent','Leave')), primary key(student_id,day));
create table if not exists payments(id serial primary key, student_id int not null references students on delete cascade,
 amount numeric(10,2) not null check(amount>0), paid_on date not null, method text not null);
create table if not exists exams(id serial primary key, name text not null, class text not null, day date not null);
create table if not exists marks(exam_id int references exams on delete cascade, student_id int references students on delete cascade,
 subject text, score numeric(6,2) not null, total numeric(6,2) not null check(total>0),
 check(score>=0 and score<=total), primary key(exam_id,student_id,subject));
alter table admins enable row level security; alter table settings enable row level security;
alter table students enable row level security; alter table attendance enable row level security;
alter table payments enable row level security; alter table exams enable row level security;
alter table marks enable row level security;
insert into settings values('name','SaiRaj BRILLIANT CLASSES'),('head','Prof. Avinash Moze Sir'),('contact','9890104698'),
('coaching','Regular Coaching,Personal Coaching'),
('classes',E'5th SSC: English, Marathi, Hindi, Maths, Science, Social Science\n5th CBSE: English, Hindi, Maths, EVS\n6th SSC: English, Marathi, Hindi, Maths, Science, Social Science\n6th CBSE: English, Hindi, Maths, Science, Social Science\n7th SSC: English, Marathi, Hindi, Maths, Science, Social Science\n7th CBSE: English, Hindi, Maths, Science, Social Science\n8th SSC: English, Marathi, Hindi, Maths, Science, Social Science\n8th CBSE: English, Hindi, Maths, Science, Social Science\n9th SSC: English, Marathi, Hindi, Maths, Science, Social Science\n9th CBSE: English, Hindi, Maths, Science, Social Science\n10th SSC: English, Marathi, Hindi, Maths, Science, Social Science\n10th CBSE: English, Hindi, Maths, Science, Social Science\n11th Science HSC: English, Physics, Chemistry, Maths, Biology\n12th Science HSC: English, Physics, Chemistry, Maths, Biology')
on conflict do nothing;
