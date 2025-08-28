from sqlalchemy import text, create_engine
from sqlalchemy.engine import Engine

class DB:
    def __init__(self, engine: Engine):
        self.engine = engine

    def table(self, name):
        return Query(self.engine, name)

    def raw(self, sql, params=None):
        with self.engine.connect() as conn:
            result = conn.execute(text(sql), params or {})
            return result.mappings().all() if result.returns_rows else None


class Query:
    def __init__(self, engine: Engine, table: str):
        self.engine = engine
        self.table = table
        self._select = "*"
        self._wheres = []
        self._group_by = ""
        self._order_by = ""
        self._limit = ""
        self._values = {}

    def select(self, *fields):
        self._select = ", ".join(fields) if fields else "*"
        return self

    def where(self, field, operator, value):
        self._wheres.append((field, operator, value))
        return self

    def and_where(self, field, operator, value):
        return self.where(field, operator, value)

    def group_by(self, *fields):
        self._group_by = f"GROUP BY {', '.join(fields)}"
        return self

    def order_by(self, field, direction="ASC"):
        self._order_by = f"ORDER BY {field} {direction}"
        return self

    def limit(self, count):
        self._limit = f"LIMIT {count}"
        return self

    def insert(self, data: dict):
        columns = ", ".join(data.keys())
        placeholders = ", ".join(f":{k}" for k in data.keys())
        sql = f"INSERT INTO {self.table} ({columns}) VALUES ({placeholders})"
        with self.engine.begin() as conn:
            conn.execute(text(sql), data)

    def update(self, data: dict):
        set_clause = ", ".join(f"{k} = :{k}" for k in data.keys())
        sql = f"UPDATE {self.table} SET {set_clause} {self._where_clause()}"
        with self.engine.begin() as conn:
            conn.execute(text(sql), {**data, **self._where_params()})

    def delete(self):
        sql = f"DELETE FROM {self.table} {self._where_clause()}"
        with self.engine.begin() as conn:
            conn.execute(text(sql), self._where_params())

    def get(self):
        sql = f"SELECT {self._select} FROM {self.table} {self._where_clause()} {self._group_by} {self._order_by} {self._limit}".strip()
        with self.engine.connect() as conn:
            result = conn.execute(text(sql), self._where_params())
            return result.mappings().all()

    def first(self):
        self.limit(1)
        rows = self.get()
        return rows[0] if rows else None

    def _where_clause(self):
        if not self._wheres:
            return ""
        clauses = [f"{f} {op} :{f}_{i}" for i, (f, op, v) in enumerate(self._wheres)]
        return "WHERE " + " AND ".join(clauses)

    def _where_params(self):
        return {f"{f}_{i}": v for i, (f, op, v) in enumerate(self._wheres)}