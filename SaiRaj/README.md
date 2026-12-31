# SaiRaj BRILLIANT CLASSES: Student Management System

## Run on your PC
1. Extract the ZIP. 2. Double-click `start.bat`. 3. Create your admin account in the browser.
Python is needed once; start.bat opens the download page if it is missing.
Records and photos are kept in the `data` folder on this PC. Copy that folder regularly as your backup, and never delete it.

## Optional: cloud database (needed for phones)
Copy `.env.example` to `.env` and fill in `DATABASE_URL` (Supabase Session pooler), `SUPABASE_URL`,
`SUPABASE_SERVICE_KEY`, `ADMIN_PASSWORD` (8+) and `SECRET_KEY`. Records saved on the PC are not moved to the cloud automatically.

## Phone installation
Installing as an app needs an HTTPS web address, so `localhost` on your PC is not enough for phones.
Host it (for example on Render): upload the code to a **private** GitHub repository without `.env`,
create a Web Service, build command `pip install -r requirements.txt gunicorn`,
start command `gunicorn 'app:app'`. Add the `.env` values as environment variables, plus `HTTPS=1`.
Run `start.bat` once on your PC first so the database is set up.
- Android: open the address in Chrome > menu > Add to Home screen.
- iPhone: open in Safari > Share > Add to Home Screen.

## Android APK / Google Play (optional)
After hosting, enter the address in pwabuilder.com and package for Android. Publishing needs a Google Play
developer account (one-time US$25); new personal accounts must run a closed test first. You will also need
a privacy policy, since the app holds children's data.

## Backups
Settings > Download backup, weekly; keep it in a safe place. It holds the data as CSV, not the photos,
and there is no one-click restore. Do not rely on the Supabase free plan for backups.

## Testing checklist (try with a dummy student)
- [ ] Login, wrong password, logout
- [ ] Add, edit, search, filter, delete student; photo upload
- [ ] Attendance save and monthly report
- [ ] Payment, balance, receipt print
- [ ] Exam, marks, marksheet print
- [ ] Settings, password change, backup download
- [ ] Phone layout and Add to Home screen
