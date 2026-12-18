from pathlib import Path
from datetime import date
import io, json, re, sqlite3
import requests
from fastapi import FastAPI, HTTPException, UploadFile, File, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from openai import OpenAI
from pypdf import PdfReader
from app.config import OPENAI_API_KEY, CHAT_MODEL
from app.database import init_db, connect, rowdict
from app.knowledge import retrieve, ingest_knowledge
from app.vehicle_data import get_recalls, decode_vin

ROOT = Path(__file__).resolve().parents[1]
UPLOAD_DIR = ROOT / "uploads"
KNOWLEDGE_DIR = ROOT / "data" / "knowledge"
UPLOAD_DIR.mkdir(exist_ok=True)
init_db()
app = FastAPI(title="AutoMind 2.0 | Intelligent Vehicle Care Platform", version="2.0.0",
 description="RAG assistant, digital garage, service history, maintenance reminders and vehicle utilities.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["GET","POST","PATCH","DELETE"], allow_headers=["*"])

class VehicleIn(BaseModel):
    nickname: str = Field(min_length=1, max_length=60)
    make: str = Field(min_length=1, max_length=60)
    model: str = Field(min_length=1, max_length=60)
    year: int = Field(ge=1950, le=2100)
    fuel: str = ""
    transmission: str = ""
    mileage: int = Field(default=0, ge=0)
    market: str = "India"
    registration: str = ""
class ServiceIn(BaseModel):
    vehicle_id: int
    service_date: str
    odometer: int = Field(ge=0)
    category: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=2, max_length=1000)
    cost: float = Field(default=0, ge=0)
    workshop: str = ""
    next_due_date: str = ""
    next_due_km: int = Field(default=0, ge=0)
class ReminderIn(BaseModel):
    vehicle_id: int
    title: str = Field(min_length=2, max_length=120)
    due_date: str = ""
    due_km: int = Field(default=0, ge=0)
    notes: str = ""
class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1500)
    vehicle_id: int | None = None
    vehicle: str | None = None
class RecallRequest(BaseModel):
    make: str = Field(min_length=1, max_length=60)
    model: str = Field(min_length=1, max_length=60)
    year: int = Field(ge=1950, le=2100)

def require_vehicle(vehicle_id):
    with connect() as db:
        row = db.execute("SELECT * FROM vehicles WHERE id=?", (vehicle_id,)).fetchone()
    if not row: raise HTTPException(404, "Vehicle not found")
    return dict(row)

@app.get("/api/health")
def health():
    with connect() as db:
        count = db.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]
    return {"status":"healthy", "service":"AutoMind 2.0", "garage_vehicles":count, "openai_configured":bool(OPENAI_API_KEY)}

@app.get("/api/dashboard")
def dashboard():
    with connect() as db:
        vehicles=db.execute("SELECT * FROM vehicles ORDER BY created_at DESC").fetchall()
        services=db.execute("SELECT COUNT(*) FROM service_records").fetchone()[0]
        reminders=db.execute("SELECT COUNT(*) FROM reminders WHERE completed=0").fetchone()[0]
        upcoming=db.execute("SELECT r.*,v.nickname,v.make,v.model FROM reminders r JOIN vehicles v ON v.id=r.vehicle_id WHERE r.completed=0 ORDER BY CASE WHEN r.due_date='' THEN 1 ELSE 0 END,r.due_date LIMIT 6").fetchall()
    return {"vehicles":[dict(x) for x in vehicles],"vehicle_count":len(vehicles),"service_count":services,"open_reminders":reminders,"upcoming_reminders":[dict(x) for x in upcoming]}

@app.get("/api/vehicles")
def list_vehicles():
    with connect() as db: return [dict(x) for x in db.execute("SELECT * FROM vehicles ORDER BY id DESC").fetchall()]
@app.post("/api/vehicles")
def add_vehicle(v: VehicleIn):
    with connect() as db:
        cur=db.execute("INSERT INTO vehicles(nickname,make,model,year,fuel,transmission,mileage,market,registration) VALUES(?,?,?,?,?,?,?,?,?)", tuple(v.model_dump().values()))
        return dict(db.execute("SELECT * FROM vehicles WHERE id=?",(cur.lastrowid,)).fetchone())
@app.delete("/api/vehicles/{vehicle_id}")
def delete_vehicle(vehicle_id:int):
    with connect() as db:
        cur=db.execute("DELETE FROM vehicles WHERE id=?",(vehicle_id,))
        if not cur.rowcount: raise HTTPException(404,"Vehicle not found")
    return {"status":"deleted","id":vehicle_id}

@app.get("/api/services")
def list_services(vehicle_id:int|None=Query(default=None)):
    with connect() as db:
        if vehicle_id: rows=db.execute("SELECT s.*,v.nickname FROM service_records s JOIN vehicles v ON v.id=s.vehicle_id WHERE vehicle_id=? ORDER BY service_date DESC",(vehicle_id,)).fetchall()
        else: rows=db.execute("SELECT s.*,v.nickname FROM service_records s JOIN vehicles v ON v.id=s.vehicle_id ORDER BY service_date DESC").fetchall()
    return [dict(x) for x in rows]
@app.post("/api/services")
def add_service(s:ServiceIn):
    require_vehicle(s.vehicle_id)
    with connect() as db:
        cur=db.execute("INSERT INTO service_records(vehicle_id,service_date,odometer,category,description,cost,workshop,next_due_date,next_due_km) VALUES(?,?,?,?,?,?,?,?,?)",tuple(s.model_dump().values()))
        if s.next_due_date or s.next_due_km:
            db.execute("INSERT INTO reminders(vehicle_id,title,due_date,due_km,notes) VALUES(?,?,?,?,?)",(s.vehicle_id,f"Follow-up: {s.category}",s.next_due_date,s.next_due_km,s.description))
        return dict(db.execute("SELECT * FROM service_records WHERE id=?",(cur.lastrowid,)).fetchone())
@app.delete("/api/services/{record_id}")
def delete_service(record_id:int):
    with connect() as db:
        cur=db.execute("DELETE FROM service_records WHERE id=?",(record_id,))
        if not cur.rowcount: raise HTTPException(404,"Service record not found")
    return {"status":"deleted"}

@app.get("/api/reminders")
def list_reminders(vehicle_id:int|None=Query(default=None)):
    with connect() as db:
        sql="SELECT r.*,v.nickname,v.make,v.model FROM reminders r JOIN vehicles v ON v.id=r.vehicle_id"
        rows=db.execute(sql+ (" WHERE r.vehicle_id=?" if vehicle_id else "")+" ORDER BY r.completed,r.due_date",(vehicle_id,) if vehicle_id else ()).fetchall()
    return [dict(x) for x in rows]
@app.post("/api/reminders")
def add_reminder(r:ReminderIn):
    require_vehicle(r.vehicle_id)
    with connect() as db:
        cur=db.execute("INSERT INTO reminders(vehicle_id,title,due_date,due_km,notes) VALUES(?,?,?,?,?)",tuple(r.model_dump().values()))
        return dict(db.execute("SELECT * FROM reminders WHERE id=?",(cur.lastrowid,)).fetchone())
@app.patch("/api/reminders/{reminder_id}/complete")
def complete_reminder(reminder_id:int):
    with connect() as db:
        cur=db.execute("UPDATE reminders SET completed=1-completed WHERE id=?",(reminder_id,))
        if not cur.rowcount: raise HTTPException(404,"Reminder not found")
        return dict(db.execute("SELECT * FROM reminders WHERE id=?",(reminder_id,)).fetchone())
@app.delete("/api/reminders/{reminder_id}")
def delete_reminder(reminder_id:int):
    with connect() as db:
        cur=db.execute("DELETE FROM reminders WHERE id=?",(reminder_id,))
        if not cur.rowcount: raise HTTPException(404,"Reminder not found")
    return {"status":"deleted"}

@app.post("/api/ask")
def ask(request:AskRequest):
    if not OPENAI_API_KEY: raise HTTPException(503,"OpenAI API key is not configured. Add it to .env to use AI chat.")
    vehicle_context=request.vehicle or "Not provided"
    if request.vehicle_id:
        v=require_vehicle(request.vehicle_id)
        vehicle_context=f"{v['year']} {v['make']} {v['model']}; fuel={v['fuel']}; transmission={v['transmission']}; mileage={v['mileage']} km; market={v['market']}"
    try:
        passages=retrieve(request.question,top_k=5)
        context="\n\n".join(f"[Source: {p['source']}]\n{p['text']}" for p in passages) or "No matching local knowledge passages were found."
        system="""You are AutoMind 2.0, an automotive maintenance information assistant. Use retrieved context and clearly distinguish sourced facts from general educational guidance. If context does not support a specific fact, say so and direct the user to the exact owner's manual or authorized service professional. Never invent service intervals, fluid specifications, torque values, fuse ratings, repair procedures, prices, or recall status. Ask for vehicle details when material. For brakes, steering, tyres, airbags, fuel leaks, overheating, oil-pressure warnings or EV high-voltage systems, advise stopping safely and getting qualified help; do not guide risky DIY repair. Never diagnose with certainty. Include a short Sources section naming retrieved files. Mention NHTSA coverage is US-oriented and may not cover India-market vehicles when relevant. This is not a substitute for a mechanic."""
        client=OpenAI(api_key=OPENAI_API_KEY)
        response=client.chat.completions.create(model=CHAT_MODEL,temperature=0.2,messages=[{"role":"system","content":system},{"role":"user","content":f"Vehicle: {vehicle_context}\nQuestion: {request.question}\nRetrieved knowledge:\n{context}"}])
        answer=response.choices[0].message.content or "I could not generate an answer."
        sources=sorted({p['source'] for p in passages})
        with connect() as db: db.execute("INSERT INTO chat_history(vehicle_id,question,answer,sources) VALUES(?,?,?,?)",(request.vehicle_id,request.question,answer,json.dumps(sources)))
        return {"answer":answer,"sources":sources,"retrieved_chunks":len(passages)}
    except HTTPException: raise
    except Exception as exc: raise HTTPException(500,f"Could not answer: {str(exc)}")
@app.get("/api/history")
def history(vehicle_id:int|None=None,limit:int=Query(30,ge=1,le=100)):
    with connect() as db:
        sql="SELECT * FROM chat_history"; params=[]
        if vehicle_id: sql+=" WHERE vehicle_id=?";params.append(vehicle_id)
        rows=db.execute(sql+" ORDER BY id DESC LIMIT ?",(*params,limit)).fetchall()
    return [{**dict(x),"sources":json.loads(x['sources'] or '[]')} for x in rows]

@app.post("/api/recalls")
def recalls(request:RecallRequest):
    try:
        results=get_recalls(request.make,request.model,request.year)
        return {"region":"United States (NHTSA data)","count":len(results),"recalls":results}
    except requests.RequestException: raise HTTPException(502,"NHTSA recall service is unavailable. Check the manufacturer's India website as well.")
@app.get("/api/vin/{vin}")
def vin_lookup(vin:str,model_year:int|None=None):
    try: return {"vin":vin,"decoded":decode_vin(vin,model_year)}
    except requests.RequestException: raise HTTPException(502,"VIN decoding service is unavailable")
    except ValueError as exc: raise HTTPException(400,str(exc))

@app.post("/api/ingest")
def ingest():
    try: return {"status":"completed","chunks_indexed":ingest_knowledge()}
    except Exception as exc: raise HTTPException(500,str(exc))
@app.post("/api/upload")
async def upload_manual(file:UploadFile=File(...)):
    if not file.filename or Path(file.filename).suffix.lower()!='.pdf': raise HTTPException(400,"Upload a PDF owner's manual")
    raw=await file.read()
    if len(raw)>15*1024*1024: raise HTTPException(413,"PDF must be 15 MB or smaller")
    try:
        reader=PdfReader(io.BytesIO(raw)); text="\n".join(p.extract_text() or "" for p in reader.pages)
        if len(text.strip())<100: raise ValueError("No readable text found. Scanned PDFs need OCR before upload.")
        safe=re.sub(r'[^A-Za-z0-9._-]+','_',Path(file.filename).name)[:100]
        dest=KNOWLEDGE_DIR/f"manual_{safe}.md"
        dest.write_text(f"# Owner manual: {safe}\n\n{text}",encoding='utf-8')
        return {"status":"uploaded","filename":safe,"chunks_indexed":ingest_knowledge()}
    except Exception as exc: raise HTTPException(400,f"Could not process PDF: {exc}")

@app.get("/api/obd/{code}")
def explain_obd(code:str):
    code=code.upper().strip()
    if not re.fullmatch(r'[PBCU][0-9A-F]{4}',code): raise HTTPException(400,"Enter a valid five-character OBD-II code, e.g. P0301")
    known={"P0300":("Random/multiple cylinder misfire detected","Misfire can cause rough running and may damage emissions components."),"P0301":("Cylinder 1 misfire detected","Possible causes vary and require vehicle-specific diagnosis."),"P0420":("Catalyst system efficiency below threshold (Bank 1)","The code does not prove the catalytic converter itself has failed."),"P0171":("System too lean (Bank 1)","Possible causes include intake leaks, fuel delivery issues or sensor faults."),"P0128":("Coolant thermostat temperature below regulating temperature","Check cooling-system operation with a qualified technician."),"P0455":("EVAP system large leak detected","Fuel cap/EVAP system issues are possible; inspect according to the owner's manual.")}
    title,notes=known.get(code,("OBD-II diagnostic trouble code","This code description is generic. Exact meaning and diagnostic procedure may vary by manufacturer."))
    return {"code":code,"title":title,"explanation":notes,"caution":"A trouble code is a diagnostic clue, not a confirmed diagnosis. If the check-engine light flashes, the vehicle runs severely rough, overheats, or has a safety-critical symptom, stop safely and seek professional assistance."}

@app.get("/api/maintenance-guide")
def maintenance_guide():
    return {"items":[{"task":"Engine oil and filter","guidance":"Follow the exact owner's manual interval and approved oil specification."},{"task":"Tyres","guidance":"Check cold pressure against the vehicle label; inspect for cuts, bulges and uneven wear."},{"task":"Brakes","guidance":"Treat warning lights, grinding, vibration or reduced braking as urgent inspection needs."},{"task":"Coolant","guidance":"Never open a hot pressurized cooling system. Follow the vehicle-specific coolant specification."},{"task":"Battery","guidance":"Investigate slow cranking, dim lights or repeated discharge; modern vehicles may need battery registration."},{"task":"Lights and wipers","guidance":"Check operation and condition before long trips."}],"note":"General checklist only; it does not prescribe service intervals."}

app.mount("/",StaticFiles(directory=str(ROOT/"frontend"),html=True),name="frontend")
