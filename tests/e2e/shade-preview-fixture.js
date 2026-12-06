import { createShadePreviewState, shadePreviewPlugin } from '../../src/lib/shades/previewServer.js';
import { emptyShadeInstallation } from '../../src/lib/shades/installation.js';
import { createShadeScreenPresentation } from '../../src/server/shades/screenPresentation.js';
import { createPresentationSnapshots } from '../../src/server/presentation/snapshots.js';
import { createPresentationHttp } from '../../src/server/presentation/http.js';

export function shadePreviewFixture(server) {
  const scopes = ['shades', 'clock', 'astronomy', 'connection-status', 'telemetry-alerts', 'household-advice-header', 'shade-observations'];
  const state = createShadePreviewState();
  const prepare = createShadeScreenPresentation();
  const installationRaw = emptyShadeInstallation();
  const snapshots = createPresentationSnapshots({maxScopes:scopes.length});
  const http = createPresentationHttp({snapshots, scopes});
  const refresh = () => snapshots.publish('shades', prepare({
    installationRaw, previewPositions:state.read().positions, previewConnected:true,
  }));
  refresh();
  const unsubscribe = state.subscribe(refresh);
  const timer = setInterval(refresh, 5000);
  timer.unref();
  server.middlewares.use(http.middleware);
  shadePreviewPlugin({state}).configureServer(server);
  server.httpServer.once('close', () => {
    clearInterval(timer);
    unsubscribe();
    http.close();
    snapshots.close();
  });
}
