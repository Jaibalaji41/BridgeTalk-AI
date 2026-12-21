const { withAndroidManifest } = require('expo/config-plugins');

/**
 * Enable Android cleartext HTTP/WS traffic ONLY for development builds or when
 * EXPO_PUBLIC_API_URL explicitly targets a local http:// server.
 * Production and HTTPS builds leave android:usesCleartextTraffic unset/false.
 */
module.exports = function withCleartextTraffic(config) {
  const appEnv = (process.env.EXPO_PUBLIC_APP_ENV || '').trim().toLowerCase();
  const easProfile = (process.env.EAS_BUILD_PROFILE || '').trim().toLowerCase();
  const apiUrl = (process.env.EXPO_PUBLIC_API_URL || '').trim().toLowerCase();

  const isProduction =
    easProfile === 'production' ||
    appEnv === 'production' ||
    (easProfile === 'preview' && apiUrl.startsWith('https://'));

  const needsLocalHttp = apiUrl.startsWith('http://');
  const allowCleartext = !isProduction && (easProfile === 'development' || needsLocalHttp);

  if (!allowCleartext) {
    return config;
  }

  return withAndroidManifest(config, (modConfig) => {
    const application = modConfig.modResults.manifest.application?.[0];
    if (application) {
      application.$['android:usesCleartextTraffic'] = 'true';
    }
    return modConfig;
  });
};
