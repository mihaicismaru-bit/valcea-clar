// D1 pe SQLite-ul din Node: pentru teste și pentru previzualizarea locală, fără cont Cloudflare.
import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';

export function d1Local() {
  const db = new DatabaseSync(':memory:');
  db.exec(readFileSync(new URL('./schema.sql', import.meta.url), 'utf8'));
  return {
    prepare(sql) {
      let valori = [];
      const instructiune = {
        bind(...v) { valori = v; return instructiune; },
        async all() { return { results: db.prepare(sql).all(...valori).map((r) => ({ ...r })) }; },
        async first() { return db.prepare(sql).get(...valori) ?? null; },
        async run() { return { meta: { changes: Number(db.prepare(sql).run(...valori).changes) } }; },
      };
      return instructiune;
    },
  };
}
