/**
 * Export Shopee Affiliate cookies to JSON for use with batch_link.py
 *
 * Usage:
 *   1. Open Chrome DevTools on https://affiliate.shopee.co.th (any page)
 *   2. Paste this entire script into the Console tab and press Enter
 *   3. A .shopee_session.json file will download automatically
 *
 * Then move the file to the project root:
 *   mv ~/Downloads/.shopee_session.json /path/to/stp-aff-post/.shopee_session.json
 */

(function exportCookies() {
  const cookieObj = {};
  document.cookie.split(';').forEach(pair => {
    const idx = pair.indexOf('=');
    if (idx < 0) return;
    const name = pair.slice(0, idx).trim();
    const value = pair.slice(idx + 1).trim();
    cookieObj[name] = value;
  });

  const json = JSON.stringify(cookieObj, null, 2);
  const blob = new Blob([json], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = '.shopee_session.json';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);

  console.log('Exported', Object.keys(cookieObj).length, 'cookies');
  console.log('Keys:', Object.keys(cookieObj).join(', '));
})();
