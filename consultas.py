"""Quem depende mais de jogar em casa? Pontos por jogo em casa e fora, em SQL.

Uso: python consultas.py
"""
import sqlite3

import pandas as pd

consulta = """
WITH por_time AS (
    -- cada jogo vira duas linhas, uma para cada time
    SELECT mandante AS time, 'casa' AS local,
           CASE resultado WHEN 'H' THEN 3 WHEN 'D' THEN 1 ELSE 0 END AS pontos
    FROM jogos
    UNION ALL
    SELECT visitante AS time, 'fora' AS local,
           CASE resultado WHEN 'A' THEN 3 WHEN 'D' THEN 1 ELSE 0 END AS pontos
    FROM jogos
)
SELECT time,
       COUNT(*) AS jogos,
       ROUND(AVG(CASE WHEN local = 'casa' THEN pontos END), 2) AS media_casa,
       ROUND(AVG(CASE WHEN local = 'fora' THEN pontos END), 2) AS media_fora,
       ROUND(AVG(CASE WHEN local = 'casa' THEN pontos END)
           - AVG(CASE WHEN local = 'fora' THEN pontos END), 2) AS diferenca
FROM por_time
GROUP BY time
HAVING COUNT(*) >= 190   -- pelo menos 5 temporadas
ORDER BY diferenca DESC;
"""

with sqlite3.connect("data/brasileirao.db") as con:
    print(pd.read_sql(consulta, con).to_string(index=False))
