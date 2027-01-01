import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');

test('OpenEvals cards distinguish pending, partial and fully graded pilots', () => {
  const { openevals } = JSON.parse(read('../../results/catalog.json'));
  const html = read('../dist/index.html').split('id="openevals"')[1].split('</section>')[0];
  const cards = new Map([...html.matchAll(/data-pilot="([^"]+)"[^>]*>([\s\S]*?)<\/article>/g)]
    .map(m => [m[1], m[2]]));
  assert.equal(cards.size, 3);
  for (const id of Object.keys(openevals)) assert.ok(cards.has(id));
  for (const [id, card] of cards) {
    const row = openevals[id];
    if (!row) {
      assert.match(card, /Awaiting verified results/);
      assert.doesNotMatch(card, /%|\/50 graded/);
      continue;
    }
    const values = Object.values(row.suites);
    const graded = values.reduce((n, v) => n + v.graded, 0);
    assert.ok(card.includes(graded + '/50 graded'));
    for (const { passed, graded } of values) {
      assert.ok(card.includes('<strong>' + (graded ? passed + '/' + graded : '—') + '</strong>'));
    }
    if (graded === 50) {
      const sum = values.reduce((n, s) => n + Number((100 * s.passed / s.graded).toFixed(1)), 0);
      assert.ok(card.includes((sum / 3).toFixed(2) + '%'));
    } else {
      assert.match(card, /Incomplete/);
      assert.doesNotMatch(card, /%/);
    }
  }
});
