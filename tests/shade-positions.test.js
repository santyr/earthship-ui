import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { SHADE_SLOTS, shadePreviewEnabled } from '../src/lib/shades/catalog.js';

const load = name => readFileSync(new URL('../openhab/' + name, import.meta.url), 'utf8');
const inventory = JSON.parse(load('shade-observation-inventory.json'));
const manifest = JSON.parse(load('file-config/ownership.json'));
const lines = load('file-config/items/shade-positions.items.example').split('\n')
  .map(s => s.trim()).filter(s => s && !s.startsWith('//'));
const group = 'gShadePositions';
const item = n => 'Shade_' + String(n).padStart(2, '0') + '_Position';
const rooms = { kitchen: 'Kitchen', living: 'Living room', bathroom: 'Bathroom', bedroom: 'Bedroom' };

describe('feedback-only shade position slots', () => {
  it('keeps the 26 logical slots, room boundaries and sensor labels in agreement', () => {
    expect(lines).toHaveLength(27);
    expect(lines[0]).toBe('Group gShadePositions "Shade position readings"');
    expect(inventory.slots).toHaveLength(26);
    expect(SHADE_SLOTS).toHaveLength(26);
    for (const [i, slot] of inventory.slots.entries()) {
      const n = i + 1;
      expect(slot.shade_id).toBe('shade-' + n);
      expect(SHADE_SLOTS[i]).toMatchObject({ number: n, room: slot.zone });
      const label = rooms[slot.zone] + ' shade ' + String(n).padStart(2, '0');
      expect(lines[n]).toBe('Number ' + item(n) + ' "' + label + ' [%.0f %% closed]" (gShadePositions) '
        + '{ autoupdate="false", stateDescription="" [readOnly=true, min=0, max=100, step=1] }');
    }
  });
  it('keeps all suggested readings outside the deployed ownership list', () => {
    const names = [group, ...SHADE_SLOTS.map(s => item(s.number))];
    const rows = manifest.resources.filter(r => r.kind === 'item' && names.includes(r.id));
    expect(rows).toEqual([]);
    expect(lines.join(' ')).not.toMatch(/Rollershutter|command|channel|75%/i);
  });
  it('keeps an uncommissioned installation unmapped', () => {
    expect(inventory.automatic_actuation).toBe(false);
    expect(inventory.slots.every(s => !s.commissioned && s.device_mapping === null)).toBe(true);
    expect(shadePreviewEnabled(SHADE_SLOTS)).toBe(true);
  });
});
