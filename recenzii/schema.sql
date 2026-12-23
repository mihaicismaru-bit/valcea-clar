-- Notele și comentariile cititorilor din „Unde ieșim”. Rulabil de oricâte ori.
CREATE TABLE IF NOT EXISTS recenzii (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  local TEXT NOT NULL,
  dispozitiv TEXT NOT NULL,            -- cod aleator din browser; o singură recenzie pe local
  stele INTEGER NOT NULL CHECK (stele BETWEEN 1 AND 5),
  nume TEXT NOT NULL DEFAULT '',
  text TEXT NOT NULL DEFAULT '',
  stare TEXT NOT NULL DEFAULT 'fara_text' CHECK (stare IN ('fara_text', 'asteapta', 'aprobat', 'respins')),
  raspuns TEXT NOT NULL DEFAULT '',    -- răspunsul localului, trecut de redacție
  raportari INTEGER NOT NULL DEFAULT 0,
  ip TEXT,                             -- amprentă HMAC, niciodată adresa; se șterge după 30 de zile
  creat TEXT NOT NULL,
  UNIQUE (local, dispozitiv)
);
CREATE INDEX IF NOT EXISTS recenzii_local ON recenzii (local, stare);
CREATE INDEX IF NOT EXISTS recenzii_ip ON recenzii (ip, creat);
