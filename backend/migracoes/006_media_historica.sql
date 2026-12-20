-- 006: média histórica mensal de chuva (base 1975–2025, 51 anos) como tabela,
-- para consultas externas (ex.: projeto "Perguntar"). Mesmos valores de MEDIA_HIST no código.
-- Regra: anos fechados depois de 2025 entram na média ponderada (base × 51 + anos novos) ÷ (51 + n).
CREATE TABLE IF NOT EXISTS media_historica (
  mes        TINYINT      NOT NULL PRIMARY KEY,   -- 1..12
  mm         DECIMAL(7,2) NOT NULL,               -- média do mês 1975–2025
  ano_inicio SMALLINT     NOT NULL DEFAULT 1975,
  ano_fim    SMALLINT     NOT NULL DEFAULT 2025,
  n_anos     TINYINT      NOT NULL DEFAULT 51
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO media_historica (mes, mm) VALUES
  (1, 336.39), (2, 233.04), (3, 226.10), (4, 106.33), (5, 57.33), (6, 19.98),
  (7, 13.96), (8, 19.35), (9, 67.76), (10, 153.91), (11, 230.69), (12, 338.47);
