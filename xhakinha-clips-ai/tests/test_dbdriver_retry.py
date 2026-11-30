"""Turso derruba stream ocioso e desfaz a transação: o driver reconecta e repete uma vez."""
from xhakinha.dbdriver import LibsqlConn

MSG = ('Hrana: `stream error: `Error { message: "SQLite error: interactive transaction was '
       'rolled back because the stream was idle for too long; retry the transaction" }`')


class _Cur:
    def __init__(self, rows=None, desc=None, rowcount=1):
        self._rows, self.description, self.rowcount, self.lastrowid = rows or [], desc, rowcount, 7

    def fetchall(self):
        return self._rows


class _Conn:
    def __init__(self, fail_on_commit=False, fail_on_exec=False):
        self.fail_on_commit, self.fail_on_exec = fail_on_commit, fail_on_exec
        self.executed, self.commits, self.closed = [], 0, False

    def execute(self, sql, args=()):
        if self.fail_on_exec:
            raise ValueError(MSG)
        self.executed.append(sql)
        return _Cur([(1,)], [("n",)]) if sql.lstrip().lower().startswith("select") else _Cur()

    def commit(self):
        if self.fail_on_commit:
            raise ValueError(MSG)
        self.commits += 1

    def rollback(self):
        pass

    def close(self):
        self.closed = True


class _Mod:
    def __init__(self, conns):
        self.conns = list(conns)
        self.opened = 0

    def connect(self, url, auth_token=None):
        self.opened += 1
        return self.conns.pop(0)


def test_escrita_reconecta_e_repete_quando_o_stream_ocioso_foi_derrubado():
    ruim, bom = _Conn(fail_on_exec=True), _Conn()
    mod = _Mod([ruim, bom])
    con = LibsqlConn("libsql://x", "t", module=mod)
    cur = con.execute("UPDATE jobs SET status='done' WHERE id=?", (1,))
    assert mod.opened == 2 and ruim.closed
    assert cur.rowcount == 1 and bom.commits == 1


def test_falha_no_commit_por_transacao_desfeita_repete_a_escrita():
    ruim, bom = _Conn(fail_on_commit=True), _Conn()
    mod = _Mod([ruim, bom])
    con = LibsqlConn("libsql://x", "t", module=mod)
    con.execute("INSERT INTO events(level) VALUES(?)", ("info",))
    assert bom.executed and bom.commits == 1


def test_outro_erro_nao_e_repetido():
    class Boom(_Conn):
        def execute(self, sql, args=()):
            raise ValueError("SQLite error: UNIQUE constraint failed")
    mod = _Mod([Boom(), _Conn()])
    con = LibsqlConn("libsql://x", "t", module=mod)
    try:
        con.execute("INSERT INTO t VALUES(1)")
    except ValueError as e:
        assert "UNIQUE" in str(e)
    else:
        raise AssertionError("deveria propagar")
    assert mod.opened == 1


def test_repete_apenas_uma_vez():
    mod = _Mod([_Conn(fail_on_exec=True), _Conn(fail_on_exec=True)])
    con = LibsqlConn("libsql://x", "t", module=mod)
    try:
        con.execute("UPDATE t SET a=1")
    except ValueError:
        pass
    else:
        raise AssertionError("segunda falha deve propagar")
    assert mod.opened == 2
