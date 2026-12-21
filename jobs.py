"""Persistent local practice jobs. One service and one worker per database."""
from contextlib import contextmanager
import secrets
import sqlite3
import time


class Busy(Exception):
    pass


class Queue:
    def __init__(self, path, mode):
        self.path, self.mode = path, mode
        with self.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, mode TEXT, problem TEXT, author TEXT,
                method TEXT, code TEXT, state TEXT, created INTEGER,
                ms REAL, error REAL, message TEXT)""")
            if 'reference_ms' not in {r['name'] for r in db.execute('PRAGMA table_info(jobs)')}:
                db.execute('ALTER TABLE jobs ADD COLUMN reference_ms REAL')
            db.execute("CREATE INDEX IF NOT EXISTS pending ON jobs(mode,state,created)")

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def recover(self):
        with self.connection() as db:
            db.execute("""UPDATE jobs SET state='failed', message='Interrupted. Review and resubmit.',
                       code=NULL WHERE mode=? AND state IN ('queued','running')""", (self.mode,))

    def enqueue(self, key, author, method, code):
        job = secrets.token_hex(16)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            count = db.execute("""SELECT count(*) FROM jobs WHERE mode=?
                               AND state IN ('queued','running')""", (self.mode,)).fetchone()[0]
            if self.mode=='modal':
                if count:
                    raise Busy('One practice job at a time.')
                since = time.time_ns()-86400*10**9
                attempts = db.execute('SELECT count(*) FROM jobs WHERE mode=? AND created>=?',
                                      (self.mode,since)).fetchone()[0]
                if attempts>=10:
                    raise Busy('Limit of 10 practice attempts per 24 hours on this installation.')
            if count >= 8:
                raise Busy('Queue full. Retry after another job finishes.')
            db.execute("""INSERT INTO jobs(id,mode,problem,author,method,code,state,created)
                       VALUES(?,?,?,?,?,?,'queued',?)""",
                       (job,self.mode,key,author,method,code,time.time_ns()))
        return dict(id=job,state='queued')

    def read(self, job=None):
        with self.connection() as db:
            sql = 'SELECT id,problem,method,author,state,created,ms,error,message,reference_ms,reference_ms/ms AS speedup FROM jobs WHERE mode=?'
            if job is None:
                return [dict(r) for r in db.execute(sql+' ORDER BY created DESC LIMIT 30',(self.mode,))]
            row = db.execute(sql+' AND id=?',(self.mode,job)).fetchone()
            return dict(row) if row else None

    def process(self, benchmark):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""SELECT * FROM jobs WHERE mode=? AND state='queued'
                             ORDER BY created,rowid LIMIT 1""",(self.mode,)).fetchone()
            if not row:
                return False
            db.execute("UPDATE jobs SET state='running' WHERE id=?",(row['id'],))
        try:
            result = benchmark(row['problem'],row['code'],self.mode)
            ms,error = result[:2]
            ref_ms = result[2] if self.mode=='modal' else None
            with self.connection() as db:
                if self.mode!='modal':
                    db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,CURRENT_TIMESTAMP)',
                           (self.mode,row['problem'],row['author'],row['method'],row['code'],ms,error))
                db.execute("""UPDATE jobs SET state='accepted',code=NULL,ms=?,error=?,reference_ms=?
                           WHERE id=?""",(ms,error,ref_ms,row['id']))
        except Exception as exc:
            with self.connection() as db:
                db.execute("UPDATE jobs SET state='failed',code=NULL,message=? WHERE id=?",
                           (str(exc)[:240],row['id']))
        return True

    def work(self, benchmark):
        while True:
            if not self.process(benchmark):
                time.sleep(.2)
