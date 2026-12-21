const { withAndroidManifest } = require('expo/config-plugins');

/**
 * Enable Android cleartext HTTP/WS traffic so development & internal preview APKs
 * can connect to a local LAN FastAPI server (e.g. http://192.168.x.x:8000).
 * Use HTTPS/WSS in production builds.
 */
module.exports = function withCleartextTraffic(config) {
  return withAndroidManifest(config, (modConfig) => {
    const application = modConfig.modResults.manifest.application?.[0];
    if (application) {
      application.$['android:usesCleartextTraffic'] = 'true';
    }
    return modConfig;
  });
};
