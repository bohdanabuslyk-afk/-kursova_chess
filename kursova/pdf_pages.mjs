// Знімки сторінок PDF для перевірки: node kursova/pdf_pages.mjs файл.pdf папка 1,2,3
import { open, sleep } from '../tools/shot.mjs';
const [pdf, out, list] = process.argv.slice(2);
for (const n of list.split(',').map(Number)) {
  const p = await open(`file:///${pdf.replace(/\\/g, '/')}#page=${n}&zoom=page-fit&toolbar=0`, { width: 760, height: 1060 });
  await sleep(2500);
  await p.shot(`${out}/p${String(n).padStart(2, '0')}.png`);
  await p.close();
}
