import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://otto:otto@localhost:5432/otto_test")
os.environ.setdefault("AUTH0_DOMAIN", "example.auth0.com")
os.environ.setdefault("AUTH0_AUDIENCE", "https://api.example.com")
os.environ.setdefault("AUTH0_MGMT_CLIENT_ID", "client-id")
os.environ.setdefault("AUTH0_MGMT_CLIENT_SECRET", "client-secret")
os.environ.setdefault("AUTH0_ROLE_ID_ADMIN", "role-admin")
os.environ.setdefault("AUTH0_ROLE_ID_EDITOR", "role-editor")
os.environ.setdefault("AUTH0_ROLE_ID_VIEWER", "role-viewer")
os.environ.setdefault("INTERNAL_SYNC_SECRET", "sync-secret")
