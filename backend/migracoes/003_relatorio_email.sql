-- 003: envio mensal da planilha pluviométrica por e-mail
CREATE TABLE IF NOT EXISTS config (
  chave          VARCHAR(50)  NOT NULL PRIMARY KEY,
  valor          TEXT         NULL,
  atualizado_em  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  atualizado_por VARCHAR(100) NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO config (chave, valor) VALUES
  ('email_destinatarios', 'donizete.quirino@araunah.com'),
  ('email_ativo', '1');

CREATE TABLE IF NOT EXISTS envios_relatorio (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  mes_ref       CHAR(7)      NOT NULL,              -- AAAA-MM do mês enviado
  enviado_em    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  destinatarios TEXT         NOT NULL,
  status        ENUM('ok','erro') NOT NULL,
  detalhe       TEXT         NULL,
  origem        VARCHAR(20)  NOT NULL,              -- automatico | manual
  enviado_por   VARCHAR(100) NULL,
  KEY ix_mes (mes_ref, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
