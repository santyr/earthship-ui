// @vitest-environment jsdom
import { cleanup, render } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { readFileSync } from 'node:fs';

vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));
import CompassRose from '../../src/lib/ui/CompassRose.svelte';
import { compassPresentation } from '../../src/lib/ui/compassPresentation.js';
afterEach(cleanup);

const compass = readFileSync('src/lib/ui/CompassRose.svelte', 'utf8');

describe('CompassRose semantic direction', () => {
  it('accepts a caller-provided accent for the needle and hub', () => {
    expect(compass).toMatch(/let\s*\{[^}]*accent\s*=\s*['"]#22c55e['"]/s);
    expect(compass).toMatch(/class="compass-needle"[^>]*fill=\{accent\}/s);
    expect(compass).toMatch(/class="compass-hub"[^>]*fill=\{accent\}/s);
  });

  it('does not imply North when direction is unavailable', () => {
    expect(compass).toMatch(/\{#if presentation\.hasHeading\}[\s\S]*class="compass-needle"/);
    expect(compass).toMatch(/\{#if presentation\.hasHeading\}[\s\S]*class="compass-hub"/);
  });

  it('renders prepared direction, calm, and accessibility labels', async () => {
    const direction = compassPresentation(90, 12);
    const view = render(CompassRose, { presentation: direction });
    expect(view.container.querySelector('svg[role="img"]').getAttribute('aria-label')).toBe(direction.ariaLabel);
    expect(view.container.querySelector('.compass-heading').textContent).toContain(direction.headingText);
    expect(view.container.querySelector('.compass-needle')).not.toBeNull();

    const calm = compassPresentation(null, 0);
    await view.rerender({ presentation: calm });
    expect(view.container.querySelector('svg[role="img"]').getAttribute('aria-label')).toBe(calm.ariaLabel);
    expect(view.container.querySelector('.compass-needle')).toBeNull();
  });

  it('renders a stronger but restrained instrument hierarchy', () => {
    expect(compass).toContain('class="compass-heading"');
    expect(compass).toContain('points="50,23 43.5,53 50,48 56.5,53"');
    expect(compass).toMatch(/\.dir-label\s*\{[^}]*font-size:\s*13px;[^}]*fill:\s*#d7dee6;/s);
    expect(compass).toMatch(/\.compass-speed\s*\{[^}]*font-size:\s*1\.8rem;/s);
  });
});
