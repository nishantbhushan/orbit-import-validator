from __future__ import annotations

import re

import oracledb

from orbit_import_prep.models import ExistingObject, ObjectKey, OracleConnectionInfo
from orbit_import_prep.repositories.base import ObjectRepository


class OracleObjectRepository(ObjectRepository):
    _client_initialized = False

    def __init__(self, connection_info: OracleConnectionInfo) -> None:
        self.connection_info = connection_info

    def _connect(self) -> oracledb.Connection:
        self._initialize_client_mode()
        dsn = self._build_dsn()
        return oracledb.connect(
            user=self.connection_info.username,
            password=self.connection_info.password,
            dsn=dsn,
        )

    def _initialize_client_mode(self) -> None:
        if OracleObjectRepository._client_initialized:
            return

        if self.connection_info.oracle_client_lib_dir:
            oracledb.init_oracle_client(lib_dir=self.connection_info.oracle_client_lib_dir)

        OracleObjectRepository._client_initialized = True

    def _build_dsn(self) -> str:
        if self.connection_info.service_name:
            return oracledb.makedsn(
                self.connection_info.host,
                self.connection_info.port,
                service_name=self.connection_info.service_name,
            )
        if self.connection_info.sid:
            return oracledb.makedsn(
                self.connection_info.host,
                self.connection_info.port,
                sid=self.connection_info.sid,
            )
        raise ValueError("Either service_name or sid must be provided")

    def _chunk(self, object_keys: list[ObjectKey]) -> list[list[ObjectKey]]:
        size = 500
        return [object_keys[index : index + size] for index in range(0, len(object_keys), size)]

    def _normalized_schema(self) -> str:
        schema = self.connection_info.schema_name.strip()
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_$#]*", schema):
            raise ValueError(f"Invalid Oracle schema name: {schema}")
        return schema.upper()

    def _build_lookup_sql(self, chunk: list[ObjectKey]) -> tuple[str, dict[str, str]]:
        key_rows = []
        binds: dict[str, str] = {}

        for index, item in enumerate(chunk, start=1):
            obj_key_bind = f"obj_key_{index}"
            key_rows.append(f"select :{obj_key_bind} as obj_key from dual")
            binds[obj_key_bind] = item.raw_value or item.comparison_key

        schema = self._normalized_schema()
        input_rows_sql = "\nunion all\n".join(key_rows)
        localized_name_cte = f"""
localized_names as (
    select
        f.meta_object_id,
        max(f.property_value) as object_name
    from {schema}.orb_localizedstring_flat f
    where upper(f.property_key) = 'NAME'
    group by f.meta_object_id
),"""

        sql = f"""
with input_keys as (
{input_rows_sql}
),
{localized_name_cte}
object_tree (id, parent_id, obj_type, obj_key, root_obj_key, hierarchy_path) as (
    select
        o.id,
        o.parent_id,
        o.obj_type,
        o.obj_key,
        o.obj_key as root_obj_key,
        to_char(o.obj_type) || ':' || coalesce(ln.object_name, o.obj_key) || ' (' || o.obj_key || ')' as hierarchy_path
    from {schema}.orb_meta_object o
    left join localized_names ln
        on ln.meta_object_id = o.id
    where o.obj_type = 1

    union all

    select
        c.id,
        c.parent_id,
        c.obj_type,
        c.obj_key,
        t.root_obj_key,
        t.hierarchy_path || ' > ' || to_char(c.obj_type) || ':' ||
        coalesce(cln.object_name, c.obj_key) || ' (' || c.obj_key || ')' as hierarchy_path
    from {schema}.orb_meta_object c
    join object_tree t
        on c.parent_id = t.id
    left join localized_names cln
        on cln.meta_object_id = c.id
)
select distinct
    t.id,
    t.parent_id,
    t.obj_type,
    t.obj_key,
    t.root_obj_key,
    ln.object_name as object_name,
    t.hierarchy_path
from object_tree t
join input_keys i
    on upper(t.obj_key) = upper(i.obj_key)
left join localized_names ln
    on ln.meta_object_id = t.id
"""
        return sql, binds

    def find_existing_objects(self, object_keys: list[ObjectKey]) -> list[ExistingObject]:
        if not object_keys:
            return []

        found: dict[str, ExistingObject] = {}
        requested = {item.comparison_key: item for item in object_keys}
        with self._connect() as connection:
            cursor = connection.cursor()
            cursor.arraysize = 1000
            for chunk in self._chunk(object_keys):
                sql, binds = self._build_lookup_sql(chunk)
                cursor.execute(sql, binds)
                for database_id, parent_id, database_obj_type, obj_key, root_obj_key, object_name, hierarchy_path in cursor:
                    match = requested.get(str(obj_key).strip().upper())
                    if match is None:
                        continue
                    found[match.comparison_key] = ExistingObject(
                        object_key=match,
                        database_id=str(database_id) if database_id is not None else None,
                        parent_id=str(parent_id) if parent_id is not None else None,
                        database_obj_type=str(database_obj_type) if database_obj_type is not None else None,
                        database_root_obj_key=str(root_obj_key).strip() if root_obj_key is not None else None,
                        database_name=str(object_name).strip() if object_name is not None else None,
                        database_hierarchy=self._split_hierarchy_path(hierarchy_path),
                    )
        return list(found.values())

    @staticmethod
    def _split_hierarchy_path(hierarchy_path: str | None) -> list[str]:
        if not hierarchy_path:
            return []
        return [part.strip() for part in str(hierarchy_path).split(">")]
