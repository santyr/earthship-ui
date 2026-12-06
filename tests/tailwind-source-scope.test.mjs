import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, readFile, writeFile, symlink, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import postcss from 'postcss';
import tailwind from '@tailwindcss/postcss';

test('application styles include nested components and the entry, excluding unrelated evidence', async () => {
  const directory = await mkdtemp(join(tmpdir(), 'earthship-tailwind-scope-'));
  try {
    await mkdir(join(directory, 'src/nested'), { recursive: true });
    await mkdir(join(directory, 'artifacts'));
    await symlink(resolve('node_modules'), join(directory, 'node_modules'), 'dir');
    await writeFile(join(directory, 'src/nested/View.svelte'), '<div class="underline">App</div>');
    await writeFile(join(directory, 'index.html'), '<main class="italic"></main>');
    // Deliberately not gitignored: build inputs must not depend on the size or
    // contents of unrelated evidence in a dirty checkout or release workspace.
    await writeFile(join(directory, 'artifacts/report.html'), '<div class="uppercase"></div>');
    const source = await readFile(new URL('../src/app.css', import.meta.url), 'utf8');
    const result = await postcss([tailwind({ base: directory, optimize: false })])
      .process(source, { from: join(directory, 'src/app.css') });
    assert.match(result.css, /\.underline\s*\{/);
    assert.match(result.css, /\.italic\s*\{/);
    assert.doesNotMatch(result.css, /\.uppercase\s*\{/);
  } finally {
    await rm(directory, { recursive: true, force: true });
  }
});
