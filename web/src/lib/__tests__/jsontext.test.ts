import { describe, expect, it } from 'vitest';
import { laidOut } from '../jsontext';

describe('laidOut', () => {
  it('lays JSON on lines without touching a value: 1.0 stays 1.0, strings keep their commas and braces', () => {
    const t = laidOut('{"3":{"inputs":{"cfg":1.0,"seed":5,"text":"a, {b}: \\"c\\"","list":[],"o":{}}}}');
    expect(t).toContain('"cfg": 1.0');
    expect(t).toContain('"text": "a, {b}: \\"c\\""');
    expect(t).toContain('"list": []');
    expect(JSON.parse(t)).toEqual(JSON.parse('{"3":{"inputs":{"cfg":1.0,"seed":5,"text":"a, {b}: \\"c\\"","list":[],"o":{}}}}'));
  });
});
