// Знімок схем у PNG: node kursova/diagrams/render.mjs
import { open, sleep } from '../../tools/shot.mjs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
for (const [name, w, h] of [['architektura', 1600, 900], ['khid_llm', 1400, 1340]]) {
  const p = await open('file:///' + join(here, name + '.html').replace(/\\/g, '/'), { width: w, height: h, scale: 1.5 });
  await sleep(500);
  await p.shot(join(here, '..', 'img', name + '.png'));
  await p.close();
}
