from app.database import init_db
from app.knowledge import ingest_knowledge
if __name__ == "__main__":
    init_db()
    count=ingest_knowledge()
    print(f"Indexed {count} chunks into ChromaDB.")
