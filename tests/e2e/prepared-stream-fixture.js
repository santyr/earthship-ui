export async function installPreparedStream(page, initial) {
  await page.addInitScript(initialScopes => {
    const NativeEventSource = window.EventSource;
    const active = new Set();
    const published = new Map(Object.entries(initialScopes).map(([scope, data]) => [scope, { data, revision: 1 }]));
    function snapshot(scope) {
      const { data, revision, status = data === null ? 'unavailable' : 'available' } = published.get(scope) ?? { data: null, revision: 1 };
      return { schema: 'earthship-presentation/v1', scope, epoch: 'fixture-server', revision, status, data };
    }
    function send(source, type, data) {
      source.dispatchEvent(new MessageEvent(type, { data: JSON.stringify(data) }));
    }

    window.EventSource = class extends EventTarget {
      constructor(url, options) {
        super();
        const parsed = new URL(url, location.origin);
        if (!parsed.pathname.startsWith('/api/presentation/v1/')) return new NativeEventSource(url, options);
        const single = parsed.pathname.match(/\/v1\/([^/]+)\/events$/)?.[1];
        this.scopes = (parsed.searchParams.get('scopes') ?? single ?? '').split(',').filter(Boolean);
        active.add(this);
        queueMicrotask(() => {
          if (!active.has(this) || window.fixtureHoldReplay) return;
          const first = this.scopes.map(snapshot);
          if (parsed.searchParams.get('batch') === '1') send(this, 'presentation-batch', first);
          else for (const row of first) send(this, 'presentation', row);
        });
      }
      close() { active.delete(this); }
    };

    window.fixtureResumeReplay = () => {
      window.fixtureHoldReplay = false;
      for (const source of active) {
        for (const scope of source.scopes) send(source, "presentation", snapshot(scope));
      }
      return active.size;
    };
    window.fixturePresentationScopes = () => [...active].flatMap(source => source.scopes);
    window.replayFixturePresentation = (scope, data, revision) => {
      for (const source of active) {
        if (source.scopes.includes(scope)) send(source, 'presentation', { ...snapshot(scope), data, revision });
      }
    };

    window.invalidateFixturePresentation = scope => {
      for (const source of [...active]) {
        if (source.scopes.includes(scope)) send(source, 'presentation', { scope });
      }
      return active.size;
    };

    window.publishFixturePresentation = (scope, data, status) => {
      published.set(scope, { data, status, revision: (published.get(scope)?.revision ?? 1) + 1 });
      for (const source of active) {
        if (source.scopes.includes(scope)) send(source, 'presentation', snapshot(scope));
      }
    };
  }, initial);
}

export async function publishPreparedScope(page, scope, data, status) {
  await page.evaluate(({ scope, data, status }) => window.publishFixturePresentation(scope, data, status), { scope, data, status });
}
