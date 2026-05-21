# OthmanRes Desktop

CustomTkinter rewrite of the terrain reservation system.

## What is included

- Login and player registration
- Role-based dashboard for players and admins
- Terrain reservation with overlap checks
- Receipts
- Player management
- Admin account creation
- SQLite storage with optional import from the legacy Flask database

## Run

```bash
pip install -r requirements.txt
python main.py
```

## Notes

- The app seeds demo data on first launch if no legacy data is imported.
- If `../instance/database.db` exists and matches the old schema, the app imports its data automatically into the new SQLite store.

