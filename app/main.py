"""JEE Study API — professional FastAPI backend for JEE Main preparation.

Features: 54-unit syllabus, topic progress, spaced revision, mock tests,
mistake log, readiness analytics, SQLite persistence, strict validation.
"""
from __future__ import annotations
import sqlite3, os
from contextlib import contextmanager
from datetime import date, timedelta
from enum import Enum
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

DB_PATH = Path(os.getenv("JEE_API_DB", "jee_study.db"))
SYLLABUS = {
 "Physics": ["Units and Measurements","Kinematics","Laws of Motion","Work, Energy and Power","Rotational Motion","Gravitation","Properties of Solids and Liquids","Thermodynamics","Kinetic Theory of Gases","Oscillations and Waves","Electrostatics","Current Electricity","Magnetic Effects of Current and Magnetism","Electromagnetic Induction and Alternating Currents","Electromagnetic Waves","Optics","Dual Nature of Matter and Radiation","Atoms and Nuclei","Electronic Devices","Experimental Skills"],
 "Chemistry": ["Some Basic Concepts in Chemistry","Atomic Structure","Chemical Bonding and Molecular Structure","Chemical Thermodynamics","Solutions","Equilibrium","Redox Reactions and Electrochemistry","Chemical Kinetics","Classification of Elements and Periodicity in Properties","p-Block Elements","d- and f-Block Elements","Coordination Compounds","Purification and Characterisation of Organic Compounds","Some Basic Principles of Organic Chemistry","Hydrocarbons","Organic Compounds Containing Halogens","Organic Compounds Containing Oxygen","Organic Compounds Containing Nitrogen","Biomolecules","Principles Related to Practical Chemistry"],
 "Maths": ["Sets, Relations and Functions","Complex Numbers and Quadratic Equations","Matrices and Determinants","Permutations and Combinations","Binomial Theorem and Its Simple Applications","Sequence and Series","Limit, Continuity and Differentiability","Integral Calculus","Differential Equations","Co-ordinate Geometry","Three-Dimensional Geometry","Vector Algebra","Statistics and Probability","Trigonometry"],
}
INTERVALS = {1:1,2:2,3:4,4:7,5:14}

class Status(str, Enum):
    not_started="not_started"; in_progress="in_progress"; revised="revised"; weak="weak"

class TopicUpdate(BaseModel):
    status: Optional[Status]=None
    confidence: Optional[int]=Field(default=None, ge=1, le=5)
    pyq_count: Optional[int]=Field(default=None, ge=0, le=10000)
    notes: Optional[str]=Field(default=None, max_length=500)

class MockCreate(BaseModel):
    physics: int=Field(ge=-25, le=100); chemistry: int=Field(ge=-25, le=100); maths: int=Field(ge=-25, le=100)
    taken_on: date=Field(default_factory=date.today)

class MistakeCreate(BaseModel):
    subject: str=Field(min_length=1, max_length=40)
    error_type: str=Field(min_length=1, max_length=60)
    description: str=Field(min_length=1, max_length=500)

@contextmanager
def db():
    conn=sqlite3.connect(DB_PATH); conn.row_factory=sqlite3.Row
    try:
        yield conn; conn.commit()
    finally:
        conn.close()

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS topics(id INTEGER PRIMARY KEY, subject TEXT, unit INTEGER, name TEXT,
          status TEXT DEFAULT 'not_started', confidence INTEGER DEFAULT 3, pyq_count INTEGER DEFAULT 0,
          notes TEXT DEFAULT '', revisions INTEGER DEFAULT 0, last_revised TEXT, due_date TEXT,
          UNIQUE(subject, unit));
        CREATE TABLE IF NOT EXISTS mocks(id INTEGER PRIMARY KEY, physics INTEGER, chemistry INTEGER,
          maths INTEGER, total INTEGER, taken_on TEXT);
        CREATE TABLE IF NOT EXISTS mistakes(id INTEGER PRIMARY KEY, subject TEXT, error_type TEXT,
          description TEXT, fixed INTEGER DEFAULT 0, created_on TEXT);
        CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY, subject TEXT, minutes INTEGER,
          topic TEXT DEFAULT '', studied_on TEXT);
        """)
        for subject, units in SYLLABUS.items():
            for i, name in enumerate(units, 1):
                c.execute("INSERT OR IGNORE INTO topics(subject,unit,name) VALUES(?,?,?)",(subject,i,name))

app=FastAPI(title="JEE Study API", version="2.0.0",
    description="Backend for JEE Main revision: syllabus, spaced revision, mocks, mistakes, readiness analytics.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
init_db()

@app.get("/health", tags=["system"])
def health(): return {"status":"ok","service":"jee-study-api","version":"2.0.0"}

@app.get("/syllabus", tags=["syllabus"])
def syllabus():
    return {"exam":"JEE Main Paper 1","total_units":54,
            "subjects":{k:{"units":len(v),"topics":v} for k,v in SYLLABUS.items()}}

@app.get("/topics", tags=["topics"])
def list_topics(subject: Optional[str]=None, status: Optional[Status]=None,
                due_only: bool=False, search: Optional[str]=Query(default=None, max_length=80)):
    q="SELECT * FROM topics WHERE 1=1"; args=[]
    if subject: q+=" AND subject=?"; args.append(subject)
    if status: q+=" AND status=?"; args.append(status.value)
    if due_only: q+=" AND due_date IS NOT NULL AND due_date<=?"; args.append(date.today().isoformat())
    if search: q+=" AND name LIKE ?"; args.append(f"%{search}%")
    q+=" ORDER BY subject, unit"
    with db() as c: return [dict(r) for r in c.execute(q,args)]

@app.patch("/topics/{topic_id}", tags=["topics"])
def update_topic(topic_id:int, payload:TopicUpdate):
    with db() as c:
        row=c.execute("SELECT * FROM topics WHERE id=?",(topic_id,)).fetchone()
        if not row: raise HTTPException(404,"Topic not found")
        data=dict(row)
        for k,v in payload.model_dump(exclude_none=True).items():
            data[k]=v.value if isinstance(v,Status) else v
        if payload.status in (Status.revised, Status.weak) or payload.confidence:
            data["revisions"]=row["revisions"]+1
            data["last_revised"]=date.today().isoformat()
            conf=data["confidence"]
            data["due_date"]=(date.today()+timedelta(days=INTERVALS[conf])).isoformat()
        c.execute("""UPDATE topics SET status=?,confidence=?,pyq_count=?,notes=?,revisions=?,
                     last_revised=?,due_date=? WHERE id=?""",
                  (data["status"],data["confidence"],data["pyq_count"],data["notes"],
                   data["revisions"],data["last_revised"],data["due_date"],topic_id))
        return dict(c.execute("SELECT * FROM topics WHERE id=?",(topic_id,)).fetchone())

@app.post("/mocks", status_code=201, tags=["mocks"])
def create_mock(payload:MockCreate):
    total=payload.physics+payload.chemistry+payload.maths
    with db() as c:
        cur=c.execute("INSERT INTO mocks(physics,chemistry,maths,total,taken_on) VALUES(?,?,?,?,?)",
                      (payload.physics,payload.chemistry,payload.maths,total,payload.taken_on.isoformat()))
        return dict(c.execute("SELECT * FROM mocks WHERE id=?",(cur.lastrowid,)).fetchone())

@app.get("/mocks", tags=["mocks"])
def list_mocks():
    with db() as c: return [dict(r) for r in c.execute("SELECT * FROM mocks ORDER BY taken_on DESC, id DESC")]

@app.post("/mistakes", status_code=201, tags=["mistakes"])
def create_mistake(payload:MistakeCreate):
    with db() as c:
        cur=c.execute("INSERT INTO mistakes(subject,error_type,description,created_on) VALUES(?,?,?,?)",
                      (payload.subject,payload.error_type,payload.description,date.today().isoformat()))
        return dict(c.execute("SELECT * FROM mistakes WHERE id=?",(cur.lastrowid,)).fetchone())

@app.get("/mistakes", tags=["mistakes"])
def list_mistakes(fixed: Optional[bool]=None):
    q="SELECT * FROM mistakes"; args=[]
    if fixed is not None: q+=" WHERE fixed=?"; args.append(int(fixed))
    q+=" ORDER BY id DESC"
    with db() as c: return [dict(r) for r in c.execute(q,args)]

@app.patch("/mistakes/{mistake_id}/toggle", tags=["mistakes"])
def toggle_mistake(mistake_id:int):
    with db() as c:
        row=c.execute("SELECT * FROM mistakes WHERE id=?",(mistake_id,)).fetchone()
        if not row: raise HTTPException(404,"Mistake not found")
        c.execute("UPDATE mistakes SET fixed=? WHERE id=?",(0 if row["fixed"] else 1, mistake_id))
        return dict(c.execute("SELECT * FROM mistakes WHERE id=?",(mistake_id,)).fetchone())

@app.get("/analytics/readiness", tags=["analytics"])
def readiness(target:int=Query(default=220, ge=0, le=300)):
    with db() as c:
        topics=[dict(r) for r in c.execute("SELECT * FROM topics")]
        mocks=[dict(r) for r in c.execute("SELECT * FROM mocks ORDER BY taken_on, id")]
        open_mistakes=c.execute("SELECT COUNT(*) FROM mistakes WHERE fixed=0").fetchone()[0]
    revised=sum(1 for t in topics if t["status"]=="revised")
    weak=sum(1 for t in topics if t["status"]=="weak")
    due=sum(1 for t in topics if t["due_date"] and t["due_date"]<=date.today().isoformat())
    syllabus_pct=round(revised/54*100,1)
    latest=mocks[-1]["total"] if mocks else None
    mock_pct=round(latest/300*100,1) if latest is not None else 0
    score=round(syllabus_pct*0.6+mock_pct*0.4,1)
    subjects={}
    for s in SYLLABUS:
        rows=[t for t in topics if t["subject"]==s]
        subjects[s]={"revised":sum(1 for t in rows if t["status"]=="revised"),"total":len(rows)}
    return {"readiness_score":score,"syllabus_percent":syllabus_pct,"revised_units":revised,
            "total_units":54,"weak_units":weak,"due_today":due,
            "total_pyqs":sum(t["pyq_count"] for t in topics),
            "latest_mock":latest,"target":target,
            "gap_to_target":(target-latest) if latest is not None else None,
            "best_mock":max((m["total"] for m in mocks),default=None),
            "open_mistakes":open_mistakes,"subjects":subjects}

class SessionCreate(BaseModel):
    subject: str=Field(min_length=1, max_length=40)
    minutes: int=Field(ge=1, le=1440)
    topic: str=Field(default="", max_length=120)
    studied_on: date=Field(default_factory=date.today)

@app.post("/sessions", status_code=201, tags=["sessions"])
def create_session(payload:SessionCreate):
    with db() as c:
        cur=c.execute("INSERT INTO sessions(subject,minutes,topic,studied_on) VALUES(?,?,?,?)",
                      (payload.subject,payload.minutes,payload.topic,payload.studied_on.isoformat()))
        return dict(c.execute("SELECT * FROM sessions WHERE id=?",(cur.lastrowid,)).fetchone())

@app.get("/sessions", tags=["sessions"])
def list_sessions(limit:int=Query(default=50, ge=1, le=500)):
    with db() as c:
        rows=[dict(r) for r in c.execute("SELECT * FROM sessions ORDER BY studied_on DESC,id DESC LIMIT ?",(limit,))]
        total=c.execute("SELECT COALESCE(SUM(minutes),0) FROM sessions").fetchone()[0]
    return {"total_minutes":total,"total_hours":round(total/60,2),"sessions":rows}

@app.get("/export", tags=["system"])
def export_all():
    """Full JSON backup of topics, mocks, mistakes and sessions."""
    with db() as c:
        return {t:[dict(r) for r in c.execute(f"SELECT * FROM {t}")]
                for t in ("topics","mocks","mistakes","sessions")}

@app.get("/analytics/weekly-plan", tags=["analytics"])
def weekly_plan(days:int=Query(default=7, ge=1, le=30), per_day:int=Query(default=6, ge=1, le=20)):
    """Deterministic revision plan: due/weak first, then lowest confidence."""
    with db() as c:
        topics=[dict(r) for r in c.execute("SELECT * FROM topics")]
    def rank(t):
        due = 0 if (t["due_date"] and t["due_date"]<=date.today().isoformat()) else 1
        weak = 0 if t["status"]=="weak" else 1
        return (due, weak, t["confidence"], t["revisions"])
    ordered=sorted([t for t in topics if t["status"]!="revised" or t["due_date"]], key=rank)
    plan=[]
    for d in range(days):
        chunk=ordered[d*per_day:(d+1)*per_day]
        plan.append({"date":(date.today()+timedelta(days=d)).isoformat(),
                     "topics":[{"id":t["id"],"subject":t["subject"],"name":t["name"],
                                "confidence":t["confidence"],"status":t["status"]} for t in chunk]})
    return {"days":days,"per_day":per_day,"plan":plan}
