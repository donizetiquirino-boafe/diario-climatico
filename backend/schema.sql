-- Diário Climático — schema MariaDB
CREATE TABLE IF NOT EXISTS leituras (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  data          DATE         NOT NULL,
  turno         VARCHAR(10)  NOT NULL,          -- manha | tarde | noite
  temp          DECIMAL(5,2) NULL,              -- termômetro seco
  temp_umida    DECIMAL(5,2) NULL,
  umidade       DECIMAL(5,2) NULL,
  temp_max      DECIMAL(5,2) NULL,
  temp_min      DECIMAL(5,2) NULL,
  observacao    TEXT         NULL,
  atualizado_em DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_data_turno (data, turno),
  KEY ix_data (data)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS chuvas (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  data          DATE         NOT NULL,
  hora          VARCHAR(5)   NOT NULL,
  mm            DECIMAL(7,2) NOT NULL,
  obs           TEXT         NULL,
  firestore_id  VARCHAR(40)  NULL,              -- id original no Firebase (re-importação sem duplicar)
  criado_em     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  atualizado_em DATETIME     NULL ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_firestore (firestore_id),
  KEY ix_data (data)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS login_falhas (
  ip        VARCHAR(45) NOT NULL,
  quando    DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY ix_ip_quando (ip, quando)
) ENGINE=InnoDB;
