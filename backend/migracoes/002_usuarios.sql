-- 002: cadastro de usuários + auditoria (quem lançou / quem alterou)
CREATE TABLE IF NOT EXISTS usuarios (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  usuario       VARCHAR(40)  NOT NULL,
  nome          VARCHAR(100) NOT NULL,
  senha_hash    VARCHAR(255) NOT NULL,
  perfil        ENUM('admin','operador') NOT NULL DEFAULT 'operador',
  ativo         TINYINT(1)   NOT NULL DEFAULT 1,
  criado_em     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  ultimo_acesso DATETIME     NULL,
  UNIQUE KEY uk_usuario (usuario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE leituras
  ADD COLUMN IF NOT EXISTS criado_por   VARCHAR(100) NULL,
  ADD COLUMN IF NOT EXISTS alterado_por VARCHAR(100) NULL;

ALTER TABLE chuvas
  ADD COLUMN IF NOT EXISTS criado_por   VARCHAR(100) NULL,
  ADD COLUMN IF NOT EXISTS alterado_por VARCHAR(100) NULL;
