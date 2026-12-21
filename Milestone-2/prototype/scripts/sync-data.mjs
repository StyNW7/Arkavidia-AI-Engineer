// Salin keluaran notebook M2 ke public/data agar prototype dapat berjalan tanpa backend (mode demo).
// Sumber: ../exports/demo_bundle.json, ../service/artifacts/corpus/chunks.jsonl, ../exports/audiencefit-types.ts
import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const m2 = resolve(here, '..', '..')
const out = resolve(here, '..', 'public', 'data')
mkdirSync(out, { recursive: true })

const bundle = resolve(m2, 'exports', 'demo_bundle.json')
const chunks = resolve(m2, 'service', 'artifacts', 'corpus', 'chunks.jsonl')
const types = resolve(m2, 'exports', 'audiencefit-types.ts')

if (!existsSync(bundle) || !existsSync(chunks)) {
  if (existsSync(resolve(out, 'demo_bundle.json'))) {
    console.log('[sync-data] Keluaran notebook tidak ditemukan; memakai salinan yang sudah ada di public/data.')
    process.exit(0)
  }
  console.error('[sync-data] Jalankan notebook M2 dulu: exports/demo_bundle.json belum ada.')
  process.exit(1)
}
copyFileSync(bundle, resolve(out, 'demo_bundle.json'))
const rows = readFileSync(chunks, 'utf-8').split(/\r?\n/).filter(Boolean).map((l) => JSON.parse(l))
writeFileSync(resolve(out, 'chunks.json'), JSON.stringify(rows))
if (existsSync(types)) copyFileSync(types, resolve(here, '..', 'src', 'lib', 'audiencefit-types.ts'))
const meta = JSON.parse(readFileSync(bundle, 'utf-8')).meta
console.log(`[sync-data] demo_bundle (${meta.created_utc}, index ${meta.index_version}) + ${rows.length} chunk disalin.`)
