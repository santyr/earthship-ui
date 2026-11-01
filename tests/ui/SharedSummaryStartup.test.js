// @vitest-environment jsdom
import {render,cleanup} from '@testing-library/svelte';
import {afterEach,beforeEach,it,expect,vi} from 'vitest';
vi.mock('svelte',async()=>import('../../node_modules/svelte/src/index-client.js'));
const calls=vi.hoisted(()=>({config:vi.fn(),init:vi.fn(),alerts:vi.fn(()=>()=>{}),start:vi.fn(),stop:vi.fn()}));
vi.mock('../../src/lib/config.js',()=>({loadConfig:calls.config}));
vi.mock('../../src/lib/openhab/index.js',async original=>({...await original(),initOpenhab:calls.init}));
vi.mock('../../src/lib/alerts/alertStore.js',async original=>({...await original(),startStalenessMonitor:calls.alerts}));
vi.mock('../../src/routes.js',async()=>{const {writable}=await import('svelte/store');return {currentRoute:writable('shared-summary')}});
vi.mock('../../src/lib/household/stateStore.js',async()=>{
 const {readable}=await import('svelte/store');
 return {householdState:readable(null,()=>{calls.start();return calls.stop}),householdStateClock:readable(0)};
});
import App from '../../src/App.svelte';
import {currentRoute} from '../../src/routes.js';
import {tick} from 'svelte';
beforeEach(()=>{vi.clearAllMocks();currentRoute.set('shared-summary')});
afterEach(()=>cleanup());
it('embedded startup owns one shared store and boots no telemetry, alerts or controls',()=>{
 const view=render(App);
 expect(view.container.textContent).toContain('Shared forecast unavailable or expired');
 expect(view.container.querySelector('nav,button,input,form')).toBeNull();
 expect(calls.config).not.toHaveBeenCalled();expect(calls.init).not.toHaveBeenCalled();expect(calls.alerts).not.toHaveBeenCalled();
 expect(calls.start).toHaveBeenCalledOnce();
 view.unmount();expect(calls.stop).toHaveBeenCalledOnce();
});

it('mounts normal startup when navigating away and cleans it up when returning',async()=>{
 const view=render(App);expect(calls.config).not.toHaveBeenCalled();
 currentRoute.set('startup-test');await tick();await Promise.resolve();
 expect(calls.config).toHaveBeenCalledOnce();expect(calls.init).toHaveBeenCalledOnce();
 currentRoute.set('shared-summary');await tick();
 expect(view.container.textContent).toContain('Shared forecast unavailable or expired');
 expect(view.container.querySelector('nav,button,input,form')).toBeNull();
});

it('weather embedding owns one read-only store and no operational transports',async()=>{
 currentRoute.set('shared-weather');const view=render(App);await tick();
 expect(view.container.textContent).toContain('Shared weather unavailable or expired');
 expect(view.container.querySelector('nav,button,input,form')).toBeNull();
 expect(calls.config).not.toHaveBeenCalled();expect(calls.init).not.toHaveBeenCalled();expect(calls.alerts).not.toHaveBeenCalled();
 expect(calls.start).toHaveBeenCalledOnce();view.unmount();expect(calls.stop).toHaveBeenCalledOnce();
});
