const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const vm = require('node:vm');

const source = fs.readFileSync('google_apps_script/Code.gs', 'utf8');
const currentUrl = 'https://seohyunjae1005.github.io/data/latest.json';
const legacyUrl = 'https://seohyunjae1005.github.io/Aiproject/data/latest.json';
const rawUrl = 'https://raw.githubusercontent.com/seohyunjae1005/seohyunjae1005.github.io/main/docs/data/latest.json';
const payload = {
  generated_at: '2026-12-02T01:00:00+00:00',
  articles: [{
    company: 'SK hynix', title: 'Official process news',
    url: 'https://news.skhynix.com/test-fixture',
    published_at: '2026-12-01T01:00:00+00:00',
    job_roles: ['공정기술·양산기술'], relevance: 'high',
  }],
};
function response(status, body = payload) {
  return { getResponseCode: () => status,
    getContentText: () => typeof body === 'string' ? body : JSON.stringify(body) };
}
function harness(respond, { legacy = false, email = 'owner@example.com', quota = 10 } = {}) {
  const calls = [], sent = [], warnings = [];
  const context = {
    console: { log() {}, warn: (message) => warnings.push(message) },
    UrlFetchApp: { fetch: (url) => { calls.push(url); return respond(url); } },
    Session: { getEffectiveUser: () => ({ getEmail: () => email }) },
    MailApp: { getRemainingDailyQuota: () => quota, sendEmail: (mail) => sent.push(mail) },
    Utilities: {
      DigestAlgorithm: { SHA_256: 'sha256' }, Charset: { UTF_8: 'utf8' },
      computeDigest: (_algorithm, text) => Array.from(crypto.createHash('sha256').update(text).digest()),
      formatDate: (date) => date.toISOString().slice(0, 10),
    },
  };
  // No SpreadsheetApp: a self-test must never inspect or email the latest subscriber.
  vm.createContext(context);
  vm.runInContext(legacy ? source.replace(currentUrl, legacyUrl) : source, context);
  return { context, calls, sent, warnings };
}

// Reproduce the production failure: the old /Aiproject URL returns 404.
{
  const h = harness((url) => response(url === legacyUrl ? 404 : 200), { legacy: true });
  assert.equal(h.context.fetchPublicPayload().articles.length, 1);
  assert.deepEqual(h.calls, [legacyUrl, currentUrl]);
  assert.equal(h.warnings.length, 1);
}
// Pages failure, invalid JSON, malformed payload and transport errors all use the raw copy.
for (const badResponse of [() => response(404), () => response(200, '<html>Error</html>'),
  () => response(200, { articles: [] }), () => { throw new Error('Connection reset'); }]) {
  const h = harness((url) => url === rawUrl ? response(200) : badResponse());
  assert.equal(h.context.fetchPublicPayload().articles.length, 1);
  assert.deepEqual(h.calls, [currentUrl, rawUrl]);
}
{
  const h = harness(() => response(200));
  assert.equal(h.context.fetchPublicPayload().articles.length, 1);
  assert.deepEqual(h.calls, [currentUrl]);
}
{
  const h = harness(() => response(200, { ...payload, articles: [] }));
  assert.equal(h.context.fetchPublicPayload().articles.length, 0);
  assert.deepEqual(h.calls, [currentUrl]);
}
{
  const h = harness(() => response(404));
  assert.throws(() => h.context.sendTestToSelf(), (error) =>
    error.message.includes(currentUrl) && error.message.includes(rawUrl) && error.message.includes('HTTP 404'));
  assert.equal(h.sent.length, 0);
}
{
  const h = harness(() => response(200));
  h.context.sendTestToSelf();
  assert.equal(h.sent.length, 1);
  assert.equal(h.sent[0].to, 'owner@example.com');
  assert.match(h.sent[0].subject, /^\[테스트\]/);
  assert.ok(h.sent[0].htmlBody.includes(payload.articles[0].url));
}
for (const options of [{ email: '' }, { quota: 0 }]) {
  const h = harness(() => response(200), options);
  assert.throws(() => h.context.sendTestToSelf());
  assert.equal(h.calls.length, 0);
  assert.equal(h.sent.length, 0);
}
{
  const h = harness(() => response(200, { ...payload, articles: [] }));
  assert.throws(() => h.context.sendTestToSelf(), /새 기사가 없습니다/);
  assert.equal(h.sent.length, 0);
}
{
  const h = harness(() => response(200));
  assert.throws(() => h.context.sendDailyDigest(), /다중 발송이 잠겨/);
  assert.equal(h.sent.length, 0);
}
console.log('Newsletter recovery and recipient isolation checks passed.');
