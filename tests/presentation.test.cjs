const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

test('presentation navigation stays in bounds and permits reading long slides', () => {
  const html = fs.readFileSync(path.join(__dirname, '../baitlock-presentation.html'), 'utf8');
  const element = () => ({ classList: { add() {}, remove() {} }, setAttribute() {}, addEventListener() {}, scrollTop: 0, clientHeight: 600, scrollHeight: 600 });
  const slides = Array.from(html.matchAll(/<section class="slide/g), element);
  const elements = { pager: { children: [], appendChild(button) { this.children.push(button); } }, current: {}, total: {} };
  const listeners = {};
  const context = vm.createContext({ document: {
    querySelectorAll: () => slides,
    getElementById: id => elements[id],
    createElement: element,
    addEventListener: (name, callback) => { listeners[name] = callback; },
  }, setTimeout: callback => callback() });
  vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1], context);
  assert.equal(elements.pager.children.length, slides.length);
  const current = () => vm.runInContext('current', context);
  const key = key => listeners.keydown({ key, preventDefault() {} });
  key('ArrowLeft');
  assert.equal(current(), 0);
  slides[0].scrollHeight = 1200;
  listeners.wheel({ deltaY: 100 });
  assert.equal(current(), 0, 'scroll inside a long slide before navigating');
  slides[0].scrollTop = 600;
  listeners.wheel({ deltaY: 100 });
  assert.equal(current(), 1);
  key('End');
  key('ArrowRight');
  assert.equal(current(), slides.length - 1);
  key('Home');
  assert.equal(current(), 0);
});
