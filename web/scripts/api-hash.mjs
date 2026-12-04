// Notes which API description src/api/schema.d.ts was generated from (npm run api); a test checks it still is.
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
const hash = createHash('sha256').update(readFileSync('src/api/openapi.json')).digest('hex');
writeFileSync('src/api/schema.hash', hash + '\n');
