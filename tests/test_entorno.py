import sys

import duckdb


def test_version_de_python():
    assert sys.version_info[:2] == (3, 13)


def test_duckdb_escribe_y_lee_parquet(tmp_path):
    """Datos sintéticos: el código conserva el cero inicial y el nulo se mantiene."""
    ruta = str(tmp_path / "prueba.parquet")
    filas = [("01012100", 1500.25), ("74031100", -10.5), (None, 3.0)]
    with duckdb.connect() as con:
        con.execute("CREATE TABLE prueba (codigo VARCHAR, fob DOUBLE)")
        con.executemany("INSERT INTO prueba VALUES (?, ?)", filas)
        con.table("prueba").write_parquet(ruta)
        leidas = con.read_parquet(ruta).order("codigo NULLS LAST").fetchall()
    assert leidas == filas
