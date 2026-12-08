"""SQLite scopes release handles immediately, without relying on garbage collection."""
import sqlite3

import pytest

from gekko2.access_control import ActorContext, MembershipConflict, SQLiteMembershipStore, WorkspaceRole
from gekko2.config_store import ConfigVersionConflict, SQLiteConfigStore
from gekko2.event_store import SQLiteEventStore
from gekko2.models import WorkspaceConfig


@pytest.fixture
def tracked_connections(monkeypatch):
    original=sqlite3.connect
    opened=[]
    fail={"sql":None,"backup":False}

    class Connection(sqlite3.Connection):
        def execute(self,sql,*args,**kwargs):
            if sql==fail["sql"]:
                raise RuntimeError("Injected database operation failure")
            return super().execute(sql,*args,**kwargs)

        def backup(self,*args,**kwargs):
            if fail["backup"]:
                raise RuntimeError("Injected backup failure")
            return super().backup(*args,**kwargs)

    def connect(*args,**kwargs):
        kwargs["factory"]=Connection
        connection=original(*args,**kwargs)
        opened.append(connection)  # Keep every handle alive so GC cannot conceal a leak.
        return connection

    monkeypatch.setattr(sqlite3,"connect",connect)
    return opened,fail


def assert_closed(connections):
    assert connections
    for connection in connections:
        with pytest.raises(sqlite3.ProgrammingError,match="closed"):
            connection.execute("SELECT 1")


@pytest.mark.parametrize("kind",["configuration","membership"])
def test_read_write_and_conflict_paths_close_all_handles(tmp_path,tracked_connections,kind):
    opened,_=tracked_connections
    path=tmp_path/"workspace.db"
    if kind=="configuration":
        store=SQLiteConfigStore(path)
        assert_closed(opened)
        config=WorkspaceConfig("workspace",1)
        store.save(config)
        store.save(config)
        assert store.get("workspace",1)==config and store.latest("workspace")==config
        with pytest.raises(ConfigVersionConflict):
            store.save(WorkspaceConfig("workspace",3))
    else:
        store=SQLiteMembershipStore(path)
        assert_closed(opened)
        owner=ActorContext("owner")
        store.create_workspace("workspace",owner)
        store.create_workspace("workspace",owner)
        store.grant(owner,"workspace","viewer",WorkspaceRole.VIEWER)
        assert store.role_for(ActorContext("viewer"),"workspace")==WorkspaceRole.VIEWER
        store.remove(owner,"workspace","viewer")
        with pytest.raises(MembershipConflict):
            store.remove(owner,"workspace",owner.user_id)
    assert_closed(opened)
    path.unlink()  # In particular, Windows must permit deletion while store objects remain alive.


@pytest.mark.parametrize("kind",["configuration","membership"])
def test_exception_rolls_back_pending_writes_before_closing(tmp_path,tracked_connections,kind):
    opened,_=tracked_connections
    path=tmp_path/"rollback.db"
    store=SQLiteConfigStore(path) if kind=="configuration" else SQLiteMembershipStore(path)
    with pytest.raises(RuntimeError,match="Abort transaction"):
        with store._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if kind=="configuration":
                config=WorkspaceConfig("workspace",1)
                connection.execute("INSERT INTO workspace_configs VALUES (?,?,?,?)",
                                   ("workspace",1,config.created_at.isoformat(),store._encode(config)))
            else:
                connection.execute("INSERT INTO workspace_memberships VALUES (?,?,?)",("workspace","owner","owner"))
            raise RuntimeError("Abort transaction")
    assert_closed(opened)
    if kind=="configuration":
        with pytest.raises(KeyError):
            store.latest("workspace")
    else:
        assert store.role_for(ActorContext("owner"),"workspace") is None
    assert_closed(opened)
    path.unlink()


@pytest.mark.parametrize("fails",[False,True])
def test_backup_closes_source_and_destination_on_success_or_failure(tmp_path,tracked_connections,fails):
    opened,fail=tracked_connections
    source=tmp_path/"source.db";destination=tmp_path/"backup.db"
    store=SQLiteEventStore(source)
    store.append("stream","RECORDED",{"value":1},"event-1")
    fail["backup"]=fails
    if fails:
        with pytest.raises(RuntimeError,match="backup failure"):
            store.backup_to(destination)
    else:
        store.backup_to(destination)
        assert SQLiteEventStore(destination).find("event-1").payload=={"value":1}
    assert_closed(opened)
    source.unlink()
    if fails:
        assert not destination.exists()
    else:
        destination.unlink()


@pytest.mark.parametrize("fails",[False,True])
def test_nested_event_transaction_keeps_borrowed_connection_until_outer_exit(tmp_path,tracked_connections,fails):
    opened,_=tracked_connections
    store=SQLiteEventStore(tmp_path/"events.db")
    try:
        with store.transaction():
            outer=opened[-1];count=len(opened)
            with store.transaction():
                store.append("stream","RECORDED",{"value":1},"event-1")
                with store._connect() as borrowed:
                    assert borrowed is outer
                assert outer.execute("SELECT COUNT(*) FROM events").fetchone()[0]==1
            assert len(opened)==count
            assert outer.execute("SELECT 1").fetchone()[0]==1
            if fails:
                raise RuntimeError("Abort outer transaction")
    except RuntimeError:
        assert fails
    assert_closed(opened)
    assert store._transaction.get() is None
    assert (store.find("event-1") is None)==fails
    assert_closed(opened)


def test_event_connection_setup_failure_still_closes_handle(tmp_path,tracked_connections):
    opened,fail=tracked_connections
    fail["sql"]="PRAGMA journal_mode = DELETE"
    with pytest.raises(RuntimeError,match="database operation failure"):
        SQLiteEventStore(tmp_path/"setup-failure.db")
    assert_closed(opened)
