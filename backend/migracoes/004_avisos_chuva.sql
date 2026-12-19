-- 004: aviso a cada novo apontamento de chuva (e-mail; WhatsApp no futuro)
CREATE TABLE IF NOT EXISTS eventos_chuva (
  id       INT AUTO_INCREMENT PRIMARY KEY,
  quando   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  acao     ENUM('novo','alterado','excluido') NOT NULL,
  data     DATE         NOT NULL,              -- dia da chuva
  hora     VARCHAR(5)   NULL,
  mm       DECIMAL(7,2) NULL,
  mm_antes DECIMAL(7,2) NULL,                  -- valor anterior (alterado / excluído)
  por      VARCHAR(100) NULL,
  avisado  TINYINT(1)   NOT NULL DEFAULT 0,
  KEY ix_pendente (avisado, quando)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO config (chave, valor) VALUES ('aviso_ativo', '1');
