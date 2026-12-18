# AutoMind 2.0 — Capstone Project 2

AutoMind 2.0 extends the Capstone-1 RAG vehicle assistant into a vehicle-care platform with a digital garage, service history, maintenance reminders, OBD-II code explanations, chat history, owner-manual ingestion and vehicle lookups.

## Capstone-2 additions
- **Digital Garage:** add and manage multiple vehicles with make, model, year, fuel, transmission, mileage and market.
- **Service History:** record service date, odometer, work performed, workshop and cost; optionally create a follow-up reminder.
- **Maintenance Reminders:** create, complete and delete date/km-based reminders.
- **RAG Assistant:** retrieves from the bundled maintenance knowledge and uploaded text-readable owner manuals, then generates grounded answers with source filenames.
- **OBD-II Helper:** provides basic descriptions for common trouble codes and safe diagnostic caveats.
- **Dashboard & Chat History:** summarizes garage activity and stores prior AI questions.
- **Vehicle utilities:** NHTSA recall lookup and VIN decoding (US-oriented coverage; not authoritative for India-market vehicles).
- **Safety and input validation:** API validation, file-size checks, safe upload filenames and explicit automotive safety boundaries.

## Stack
Python 3.10+, FastAPI, SQLite, ChromaDB, OpenAI embeddings/chat completions, vanilla HTML/CSS/JavaScript.

## Run on macOS/Linux
```bash
cd AutoMind-Capstone2
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```
Add your own OpenAI API key to `.env`. Never commit or share this file.

Index the included knowledge and start the server:
```bash
python -m scripts.ingest
uvicorn app.main:app --reload
```
Open `http://127.0.0.1:8000`; API docs are at `/docs`.

## Run on Windows PowerShell
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python -m scripts.ingest
uvicorn app.main:app --reload
```

## Configuration
`OPENAI_API_KEY` is required for RAG chat and embedding/indexing. Garage, service history, reminders, dashboard, OBD helper and API docs run without an OpenAI key. SQLite database is created automatically at `data/automind.db`; ChromaDB is stored at `chroma_db/`.

## Main API routes
| Method | Route | Purpose |
|---|---|---|
| GET | `/api/health` | Health/configuration status |
| GET/POST | `/api/vehicles` | List/add vehicles |
| DELETE | `/api/vehicles/{id}` | Delete vehicle and related records |
| GET/POST | `/api/services` | List/add service history |
| DELETE | `/api/services/{id}` | Delete a service entry |
| GET/POST | `/api/reminders` | List/add reminders |
| PATCH | `/api/reminders/{id}/complete` | Toggle reminder completion |
| POST | `/api/ask` | RAG-powered assistant |
| GET | `/api/history` | Previous AI conversations |
| GET | `/api/obd/{code}` | OBD-II code explanation |
| POST | `/api/upload` | Upload a text-readable PDF manual |
| POST | `/api/ingest` | Re-index knowledge documents |
| POST | `/api/recalls` | NHTSA US recall lookup |
| GET | `/api/vin/{vin}` | NHTSA vPIC VIN decoder |
| GET | `/api/maintenance-guide` | General maintenance checklist |

## Demo flow
1. Add a vehicle to the garage.
2. Add a service record and set a next due date or kilometre value.
3. Add a reminder and mark it completed.
4. Try OBD-II codes such as `P0301`, `P0420`, or `P0171`.
5. Ask the assistant a maintenance question after indexing the knowledge base.
6. Upload a text-readable owner's manual for vehicle-specific source retrieval.

## Important limitations
- The bundled knowledge is general educational material, not a vehicle-specific maintenance schedule. Use the exact manual for specifications and intervals.
- OpenAI API usage may incur charges. A valid API key and enabled billing/credits are needed for chat and embeddings.
- NHTSA recalls and vPIC are US datasets and may not cover India-market models. Verify India-market recalls with the manufacturer/importer.
- OBD-II descriptions are informational, not a diagnosis. A trouble code alone does not identify a failed component.
- This is an academic prototype, not a certified automotive diagnostic or workshop-management system. For safety-critical faults, stop safely and contact qualified assistance.

## Project structure
```text
AutoMind-Capstone2/
├── app/                  # FastAPI routes, SQLite and RAG logic
├── data/knowledge/       # Bundled and uploaded knowledge documents
├── frontend/             # Responsive single-page application
├── scripts/              # Indexing utility
├── uploads/              # Upload staging directory
├── requirements.txt
└── .env.example
```
