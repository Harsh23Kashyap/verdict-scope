// Authored DOM/network mocks only; no episode payload, browser or native call.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const path = require("node:path");

async function main() {
  const elements = new Map();
  const listeners = new Map();
  const element = (id) => {
    if (!elements.has(id)) {
      elements.set(id, {
        hidden: false,
        disabled: false,
        isContentEditable: false,
        textContent: "",
        setAttribute() {},
        classList: { add() {}, remove() {}, toggle() {} },
      });
    }
    return elements.get(id);
  };
  let requests = 0;
  let reloads = 0;
  let settleFirst;
  const document = {
    getElementById: element,
    querySelectorAll: () => [],
    documentElement: { dataset: {}, style: { getPropertyValue: () => "1" } },
    body: { dataset: {} },
    addEventListener(type, listener) {
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(listener);
    },
  };
  const context = {
    document,
    URLSearchParams,
    location: { search: "", reload: () => reloads++ },
    localStorage: { getItem: () => null },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    setTimeout,
    clearTimeout,
    fetch: () => {
      requests++;
      return requests === 1
        ? new Promise((resolve) => (settleFirst = resolve))
        : Promise.resolve({ ok: false });
    },
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, "app.js"), "utf8"), context);
  const retry = () => {
    const event = {
      target: { closest: (selector) => (selector === "#retry-data" ? {} : null) },
    };
    for (const listener of listeners.get("click")) listener(event);
  };
  assert.equal(requests, 1);
  retry();
  assert.equal(requests, 1, "An in-flight request must not be duplicated");
  settleFirst({ ok: false });
  await new Promise(setImmediate);
  assert.equal(element("data-error").hidden, false);
  retry();
  await new Promise(setImmediate);
  assert.equal(requests, 2, "Retry must make a fresh same-page request");
  assert.equal(reloads, 0, "Retry must not reset the page or fixture context");
  assert.equal(element("data-error").hidden, false);
  console.log(
    JSON.stringify({
      authored_requests: requests,
      in_flight_duplicate_prevented: true,
      reloads,
      second_failure_remains_visible: true,
      episode_or_model_outputs: 0,
      scope: "Mocked failure/retry behavior; actual successful native-browser recovery remains a separate check",
    }),
  );
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
