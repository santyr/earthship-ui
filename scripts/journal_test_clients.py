"""Match the disposable PostgreSQL 16 server used by the journal tests."""
from pathlib import Path
import subprocess


def use_disposable_clients(backend, monkeypatch):
    # An unversioned pg_restore can emit SET commands unknown to this server.
    # Preserve the production environment builder and all connection parameters.
    bindir = Path('/usr/lib/postgresql/16/bin')
    for tool in ('pg_dump', 'pg_restore'):
        version = subprocess.check_output([bindir / tool, '--version'], text=True)
        assert version.startswith(f'{tool} (PostgreSQL) 16.')
    original = backend.postgres_env

    def client_env(params):
        env = original(params)
        return {**env, 'PATH': f"{bindir}:{env['PATH']}"}

    monkeypatch.setattr(backend, 'postgres_env', client_env)
